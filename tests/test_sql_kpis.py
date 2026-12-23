"""Automated verification tests for SQLite Star Schema integrity & executive SQL KPIs."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.sql_runner import load_named_queries, run_all_queries

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "warehouse" / "kopinusa_dw.sqlite"


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def test_foreign_key_integrity_clean() -> None:
    conn = _conn()
    try:
        violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
        assert violations == [], f"Foreign key violations detected: {violations[:5]}"
    finally:
        conn.close()


def test_expected_dimensions_loaded() -> None:
    conn = _conn()
    try:
        assert conn.execute("SELECT COUNT(*) FROM dim_branch").fetchone()[0] == 5
        assert conn.execute("SELECT COUNT(*) FROM dim_channel").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM dim_product").fetchone()[0] == 18
        assert conn.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0] == 365
    finally:
        conn.close()


def test_order_totals_reconcile_with_order_items() -> None:
    conn = _conn()
    try:
        f_gross, f_disc, f_net, f_cogs = conn.execute(
            "SELECT SUM(gross_sales_idr), SUM(discount_idr), SUM(net_sales_idr), SUM(cogs_idr) FROM fact_orders"
        ).fetchone()
        i_gross, i_disc, i_net, i_cogs = conn.execute(
            "SELECT SUM(line_gross_idr), SUM(line_discount_idr), SUM(line_net_idr), SUM(line_cogs_idr) FROM fact_order_items"
        ).fetchone()
        assert (f_gross, f_disc, f_net, f_cogs) == (i_gross, i_disc, i_net, i_cogs)
    finally:
        conn.close()


def test_branch_channel_reconciles_with_monthly_view() -> None:
    conn = _conn()
    try:
        m_net, m_cm, m_orders = conn.execute(
            "SELECT SUM(net_sales_idr), SUM(contribution_margin_idr), SUM(completed_orders) FROM vw_monthly_executive_kpi"
        ).fetchone()
        bc_net, bc_cm, bc_orders = conn.execute(
            "SELECT SUM(net_sales_idr), SUM(contribution_margin_idr), SUM(completed_orders) FROM vw_branch_channel_kpi"
        ).fetchone()
        assert (m_net, m_cm, m_orders) == (bc_net, bc_cm, bc_orders)
    finally:
        conn.close()


def test_cohort_retention_bounds_and_no_guest_leak() -> None:
    conn = _conn()
    try:
        # No anonymous guests inside cohort activity
        guests = conn.execute(
            "SELECT COUNT(*) FROM vw_customer_monthly_activity WHERE customer_id = 'GUEST-ANON'"
        ).fetchone()[0]
        assert guests == 0

        # M0 must always be 100%, and every retention rate must sit within [0, 100]
        m0_bad = conn.execute(
            "SELECT COUNT(*) FROM vw_cohort_retention WHERE month_index = 0 AND retention_pct != 100.0"
        ).fetchone()[0]
        assert m0_bad == 0

        out_of_bounds = conn.execute(
            "SELECT COUNT(*) FROM vw_cohort_retention WHERE retention_pct < 0 OR retention_pct > 100"
        ).fetchone()[0]
        assert out_of_bounds == 0
    finally:
        conn.close()


def test_all_named_executive_queries_execute_cleanly() -> None:
    queries = load_named_queries()
    assert len(queries) >= 8
    results = run_all_queries(DB_PATH)
    for name, rows in results.items():
        assert len(rows) > 0, f"Named query '{name}' returned zero rows."


def test_embedded_business_insights_hold() -> None:
    """Delivery App has lowest CM% due to 20% commission + heavy promos; B2B beats App on M3 retention."""
    results = run_all_queries(DB_PATH)
    ch = {r["channel_id"]: r for r in results["channel_unit_economics_bridge"]}
    assert ch["CH-APP"]["cm_pct"] < ch["CH-DINE"]["cm_pct"]
    assert ch["CH-APP"]["cm_pct"] < ch["CH-B2B"]["cm_pct"]

    ret = {r["channel_id"]: r for r in results["retention_by_acquisition_channel"]}
    assert ret["CH-B2B"]["m3_retention_pct"] > ret["CH-APP"]["m3_retention_pct"]
    assert ret["CH-DINE"]["m3_retention_pct"] > ret["CH-APP"]["m3_retention_pct"]
