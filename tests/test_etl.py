"""Unit and integration tests for KopiNusa ETL pipeline transformations."""

from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

import pytest

from src.etl_pipeline import (
    DB_PATH,
    normalize_branch_id,
    normalize_channel_id,
    normalize_loyalty_tier,
    parse_date,
    transform_dataset,
)


class TestStandardizationHelpers:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("2025-03-14", dt.date(2025, 3, 14)),
            ("14/03/2025", dt.date(2025, 3, 14)),
            ("2025-03-14T18:45:00", dt.date(2025, 3, 14)),
            ("  2025/12/31  ", dt.date(2025, 12, 31)),
            ("2025-13-45", None),
            ("N/A", None),
            ("", None),
        ],
    )
    def test_parse_date(self, raw: str, expected: dt.date | None) -> None:
        assert parse_date(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("BR-01", "BR-01"),
            ("  br-02 ", "BR-02"),
            ("br03", "BR-03"),
            ("BR 05", "BR-05"),
        ],
    )
    def test_normalize_branch_id(self, raw: str, expected: str) -> None:
        assert normalize_branch_id(raw) == expected

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("CH-DINE", "CH-DINE"),
            ("dine_in", "CH-DINE"),
            ("  delivery app ", "CH-APP"),
            ("ch-app  ", "CH-APP"),
            ("b2b_subs", "CH-B2B"),
            ("B2B", "CH-B2B"),
        ],
    )
    def test_normalize_channel_id(self, raw: str, expected: str) -> None:
        assert normalize_channel_id(raw) == expected

    def test_normalize_loyalty_tier(self) -> None:
        assert normalize_loyalty_tier("  gold ") == "Gold"
        assert normalize_loyalty_tier("PLATINUM") == "Platinum"
        assert normalize_loyalty_tier("unknown") == "Bronze"


class TestETLOutputsAndDQ:
    def test_transform_deduplicates_and_quarantines(self) -> None:
        result = transform_dataset()
        order_ids = [o["order_id"] for o in result["fact_orders"]]
        item_ids = [i["order_item_id"] for i in result["fact_order_items"]]

        # Primary key uniqueness guaranteed after dedup
        assert len(order_ids) == len(set(order_ids))
        assert len(item_ids) == len(set(item_ids))

        # Intentional raw anomalies must be quarantined and logged
        assert len(result["quarantined_orders"]) > 0
        assert len(result["quarantined_items"]) > 0

        reasons_orders = {q["quarantine_reason"] for q in result["quarantined_orders"]}
        assert "DUPLICATE_ORDER_ID" in reasons_orders
        assert "INVALID_OR_OUT_OF_RANGE_DATE" in reasons_orders
        assert "UNKNOWN_BRANCH_ID" in reasons_orders

        reasons_items = {q["quarantine_reason"] for q in result["quarantined_items"]}
        assert "DUPLICATE_ORDER_ITEM_ID" in reasons_items
        assert "ORPHAN_ORDER_ID" in reasons_items
        assert "DISCOUNT_EXCEEDS_GROSS" in reasons_items
        assert "INVALID_QTY_PRICE_OR_DISCOUNT" in reasons_items

    def test_cogs_imputation_and_guest_mapping(self) -> None:
        result = transform_dataset()
        imputed = [i for i in result["fact_order_items"] if i["cogs_was_imputed"] == 1]
        assert len(imputed) > 0
        assert all(i["unit_cogs_idr"] > 0 for i in imputed)

        guest_orders = [o for o in result["fact_orders"] if o["customer_id"] == "GUEST-ANON"]
        assert len(guest_orders) > 0
        assert any(c["customer_id"] == "GUEST-ANON" and c["is_guest"] == 1 for c in result["dim_customer"])

    def test_warehouse_margin_waterfall_math(self) -> None:
        assert DB_PATH.exists(), "SQLite DW must exist; run ETL first."
        conn = sqlite3.connect(DB_PATH)
        try:
            bad = conn.execute(
                """
                SELECT COUNT(*) FROM fact_orders
                WHERE net_sales_idr != gross_sales_idr - discount_idr
                   OR gross_profit_idr != net_sales_idr - cogs_idr
                   OR contribution_margin_idr != gross_profit_idr - commission_fee_idr - payment_fee_idr - packaging_cost_idr
                """
            ).fetchone()[0]
            assert bad == 0
        finally:
            conn.close()

    def test_quarantine_csvs_exported(self) -> None:
        processed = Path(__file__).resolve().parent.parent / "data" / "processed"
        assert (processed / "quarantine_orders.csv").exists()
        assert (processed / "quarantine_order_items.csv").exists()
        assert (processed / "dq_report.json").exists()
