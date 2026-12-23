"""End-to-end ETL Pipeline for KopiNusa Roastery (FY 2025).

Extract -> Standardize & Validate -> Transform (Star Schema) -> Load (SQLite DW)
-> Export processed CSVs, DQ audit report, and pre-aggregated dashboard payload.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
WAREHOUSE_DIR = ROOT_DIR / "data" / "warehouse"
DB_PATH = WAREHOUSE_DIR / "kopinusa_dw.sqlite"
SQL_DIR = ROOT_DIR / "sql"
DASHBOARD_DATA_JS = ROOT_DIR / "dashboard" / "data.js"

CHANNEL_ALIASES = {
    "CH-DINE": "CH-DINE",
    "CHDINE": "CH-DINE",
    "DINE_IN": "CH-DINE",
    "DINE-IN": "CH-DINE",
    "DINE IN": "CH-DINE",
    "CH-APP": "CH-APP",
    "CHAPP": "CH-APP",
    "DELIVERY APP": "CH-APP",
    "DELIVERY_APP": "CH-APP",
    "APP": "CH-APP",
    "CH-B2B": "CH-B2B",
    "CHB2B": "CH-B2B",
    "B2B_SUBS": "CH-B2B",
    "B2B": "CH-B2B",
}

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTH_SHORTS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_date(raw_val: str) -> dt.date | None:
    """Parse mixed date formats: YYYY-MM-DD, DD/MM/YYYY, or ISO datetime strings."""
    if not raw_val:
        return None
    s = raw_val.strip()
    if not s or s.upper() in ("N/A", "NULL", "NONE"):
        return None
    if "T" in s:
        s = s.split("T", 1)[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def normalize_branch_id(raw_val: str) -> str:
    """Trim whitespace, uppercase, and restore hyphen format BR-XX."""
    s = re.sub(r"\s+", "", (raw_val or "").strip().upper())
    m = re.fullmatch(r"BR(\d{2})", s)
    if m:
        return f"BR-{m.group(1)}"
    return s


def normalize_channel_id(raw_val: str) -> str:
    """Trim, collapse whitespace, uppercase, and map known channel aliases."""
    s = re.sub(r"\s+", " ", (raw_val or "").strip().upper())
    return CHANNEL_ALIASES.get(s, s)


def normalize_loyalty_tier(raw_val: str) -> str:
    s = (raw_val or "").strip().title()
    return s if s in ("Platinum", "Gold", "Silver", "Bronze") else "Bronze"


def build_dim_date(start: dt.date = dt.date(2025, 1, 1), end: dt.date = dt.date(2025, 12, 31)) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    cur = start
    while cur <= end:
        q = (cur.month - 1) // 3 + 1
        dow = cur.isoweekday()
        rows.append(
            {
                "date_key": int(cur.strftime("%Y%m%d")),
                "full_date": cur.isoformat(),
                "year_num": cur.year,
                "quarter_num": q,
                "quarter_label": f"{cur.year}-Q{q}",
                "month_num": cur.month,
                "month_label": cur.strftime("%Y-%m"),
                "month_short": MONTH_SHORTS[cur.month - 1],
                "day_of_month": cur.day,
                "day_of_week": dow,
                "day_name": DAY_NAMES[dow - 1],
                "is_weekend": 1 if dow >= 6 else 0,
            }
        )
        cur += dt.timedelta(days=1)
    return rows


def transform_dataset(raw_dir: Path = RAW_DIR) -> dict[str, Any]:
    """Run cleaning, standardization, deduplication, validation, and Star Schema transforms."""
    run_ts = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    dq_log: list[dict[str, Any]] = []

    def log_dq(entity: str, rule_code: str, severity: str, count: int, desc: str) -> None:
        if count > 0:
            dq_log.append(
                {
                    "run_timestamp": run_ts,
                    "entity_name": entity,
                    "rule_code": rule_code,
                    "severity": severity,
                    "record_count": count,
                    "description": desc,
                }
            )

    # 1. Load Dimensions
    branches_raw = read_csv(raw_dir / "branches.csv")
    dim_branch = [
        {
            "branch_id": normalize_branch_id(r["branch_id"]),
            "branch_name": r["branch_name"].strip(),
            "city": r["city"].strip(),
            "region": r["region"].strip(),
            "branch_format": r["branch_format"].strip(),
            "open_date": r["open_date"].strip(),
            "monthly_opex_idr": int(r["monthly_opex_idr"]),
        }
        for r in branches_raw
    ]
    valid_branches = {b["branch_id"] for b in dim_branch}

    channels_raw = read_csv(raw_dir / "channels.csv")
    dim_channel = [
        {
            "channel_id": normalize_channel_id(r["channel_id"]),
            "channel_name": r["channel_name"].strip(),
            "channel_group": r["channel_group"].strip(),
            "commission_rate": float(r["commission_rate"]),
            "payment_fee_rate": float(r["payment_fee_rate"]),
            "packaging_cost_idr": int(r["packaging_cost_idr"]),
            "settlement_days": int(r["settlement_days"]),
        }
        for r in channels_raw
    ]
    channel_map = {c["channel_id"]: c for c in dim_channel}

    products_raw = read_csv(raw_dir / "products.csv")
    dim_product = [
        {
            "sku": r["sku"].strip().upper(),
            "product_name": r["product_name"].strip(),
            "category": r["category"].strip(),
            "unit_price_idr": int(r["unit_price_idr"]),
            "unit_cogs_idr": int(r["unit_cogs_idr"]),
            "is_hero": int(r["is_hero"]),
        }
        for r in products_raw
    ]
    product_map = {p["sku"]: p for p in dim_product}

    dim_date = build_dim_date()
    valid_dates = {d["full_date"]: d["date_key"] for d in dim_date}

    # 2. Clean Customers + Add GUEST-ANON sentinel row
    customers_raw = read_csv(raw_dir / "customers.csv")
    dim_customer: list[dict[str, Any]] = [
        {
            "customer_id": "GUEST-ANON",
            "signup_date": None,
            "cohort_month": None,
            "home_branch_id": None,
            "acquisition_channel_id": None,
            "customer_segment": "Walk-in / Guest",
            "loyalty_tier": "None",
            "is_b2b": 0,
            "is_guest": 1,
        }
    ]
    seen_customers: set[str] = set()
    tier_std_count = 0
    for r in customers_raw:
        cid = r["customer_id"].strip().upper()
        if not cid or cid in seen_customers:
            continue
        seen_customers.add(cid)
        sdate = parse_date(r["signup_date"])
        raw_tier = r["loyalty_tier"]
        clean_tier = normalize_loyalty_tier(raw_tier)
        if raw_tier != clean_tier:
            tier_std_count += 1
        dim_customer.append(
            {
                "customer_id": cid,
                "signup_date": sdate.isoformat() if sdate else None,
                "cohort_month": sdate.strftime("%Y-%m") if sdate else None,
                "home_branch_id": normalize_branch_id(r["home_branch_id"]),
                "acquisition_channel_id": normalize_channel_id(r["acquisition_channel_id"]),
                "customer_segment": r["customer_segment"].strip(),
                "loyalty_tier": clean_tier,
                "is_b2b": int(r["is_b2b"]),
                "is_guest": 0,
            }
        )
    log_dq("dim_customer", "STD_LOYALTY_TIER", "INFO", tier_std_count, "Trimmed and title-cased inconsistent loyalty_tier values.")

    # 3. Clean & Deduplicate Orders
    orders_raw = read_csv(raw_dir / "orders_raw.csv")
    seen_orders: set[str] = set()
    quarantined_orders: list[dict[str, Any]] = []
    clean_order_headers: dict[str, dict[str, Any]] = {}

    dup_order_cnt = 0
    bad_date_cnt = 0
    bad_branch_cnt = 0
    bad_channel_cnt = 0
    std_branch_cnt = 0
    std_channel_cnt = 0
    std_date_cnt = 0
    guest_mapped_cnt = 0

    for r in orders_raw:
        oid = (r.get("order_id") or "").strip().upper()
        if not oid:
            quarantined_orders.append({**r, "quarantine_reason": "MISSING_ORDER_ID"})
            continue
        if oid in seen_orders:
            dup_order_cnt += 1
            quarantined_orders.append({**r, "quarantine_reason": "DUPLICATE_ORDER_ID"})
            continue
        seen_orders.add(oid)

        raw_date = r.get("order_date", "")
        parsed = parse_date(raw_date)
        if not parsed or parsed.isoformat() not in valid_dates:
            bad_date_cnt += 1
            quarantined_orders.append({**r, "quarantine_reason": "INVALID_OR_OUT_OF_RANGE_DATE"})
            continue
        if raw_date.strip() != parsed.isoformat():
            std_date_cnt += 1

        raw_br = r.get("branch_id", "")
        br_id = normalize_branch_id(raw_br)
        if br_id not in valid_branches:
            bad_branch_cnt += 1
            quarantined_orders.append({**r, "quarantine_reason": "UNKNOWN_BRANCH_ID"})
            continue
        if raw_br != br_id:
            std_branch_cnt += 1

        raw_ch = r.get("channel_id", "")
        ch_id = normalize_channel_id(raw_ch)
        if ch_id not in channel_map:
            bad_channel_cnt += 1
            quarantined_orders.append({**r, "quarantine_reason": "UNKNOWN_CHANNEL_ID"})
            continue
        if raw_ch != ch_id:
            std_channel_cnt += 1

        raw_cid = (r.get("customer_id") or "").strip().upper()
        if not raw_cid or raw_cid not in seen_customers:
            cid = "GUEST-ANON"
            guest_mapped_cnt += 1
        else:
            cid = raw_cid

        status = (r.get("order_status") or "COMPLETED").strip().upper()
        if status not in ("COMPLETED", "CANCELLED", "REFUNDED"):
            status = "COMPLETED"

        try:
            hour = int(r.get("order_hour", 12))
            hour = max(0, min(23, hour))
        except ValueError:
            hour = 12

        promo = (r.get("promo_code") or "NONE").strip().upper() or "NONE"

        clean_order_headers[oid] = {
            "order_id": oid,
            "date_key": valid_dates[parsed.isoformat()],
            "order_date": parsed.isoformat(),
            "order_month": parsed.strftime("%Y-%m"),
            "order_hour": hour,
            "branch_id": br_id,
            "channel_id": ch_id,
            "customer_id": cid,
            "order_status": status,
            "payment_method": (r.get("payment_method") or "Unknown").strip(),
            "promo_code": promo,
            "is_completed": 1 if status == "COMPLETED" else 0,
        }

    log_dq("fact_orders", "DEDUP_ORDER_ID", "QUARANTINE", dup_order_cnt, "Removed duplicate order_id rows from POS retry extracts.")
    log_dq("fact_orders", "INVALID_DATE", "QUARANTINE", bad_date_cnt, "Quarantined orders with unparseable or out-of-range dates.")
    log_dq("fact_orders", "UNKNOWN_BRANCH", "QUARANTINE", bad_branch_cnt, "Quarantined orders referencing unknown branch codes.")
    log_dq("fact_orders", "UNKNOWN_CHANNEL", "QUARANTINE", bad_channel_cnt, "Quarantined orders referencing unknown channel codes.")
    log_dq("fact_orders", "STD_DATE_FORMAT", "INFO", std_date_cnt, "Standardized mixed DD/MM/YYYY and ISO timestamp strings to YYYY-MM-DD.")
    log_dq("fact_orders", "STD_BRANCH_ID", "INFO", std_branch_cnt, "Normalized whitespace, casing, and hyphenation on branch_id.")
    log_dq("fact_orders", "STD_CHANNEL_ID", "INFO", std_channel_cnt, "Mapped channel aliases and casing to canonical channel_id.")
    log_dq("fact_orders", "MAP_GUEST_ANON", "WARNING", guest_mapped_cnt, "Mapped blank/unlinked customer_id to GUEST-ANON (excluded from retention cohorts).")

    # 4. Clean & Deduplicate Order Items
    items_raw = read_csv(raw_dir / "order_items_raw.csv")
    seen_items: set[str] = set()
    quarantined_items: list[dict[str, Any]] = []
    fact_order_items: list[dict[str, Any]] = []
    items_by_order: dict[str, list[dict[str, Any]]] = defaultdict(list)

    dup_item_cnt = 0
    orphan_item_cnt = 0
    bad_sku_cnt = 0
    bad_numeric_cnt = 0
    bad_discount_cnt = 0
    imputed_cogs_cnt = 0

    for r in items_raw:
        iid = (r.get("order_item_id") or "").strip().upper()
        if not iid:
            quarantined_items.append({**r, "quarantine_reason": "MISSING_ITEM_ID"})
            continue
        if iid in seen_items:
            dup_item_cnt += 1
            quarantined_items.append({**r, "quarantine_reason": "DUPLICATE_ORDER_ITEM_ID"})
            continue
        seen_items.add(iid)

        oid = (r.get("order_id") or "").strip().upper()
        if oid not in clean_order_headers:
            orphan_item_cnt += 1
            quarantined_items.append({**r, "quarantine_reason": "ORPHAN_ORDER_ID"})
            continue

        sku = (r.get("sku") or "").strip().upper()
        if sku not in product_map:
            bad_sku_cnt += 1
            quarantined_items.append({**r, "quarantine_reason": "UNKNOWN_SKU"})
            continue

        try:
            qty = int(r["quantity"])
            unit_price = int(r["unit_price_idr"])
            line_disc = int(r["line_discount_idr"])
        except (ValueError, KeyError):
            bad_numeric_cnt += 1
            quarantined_items.append({**r, "quarantine_reason": "NON_NUMERIC_AMOUNT"})
            continue

        if qty <= 0 or unit_price <= 0 or line_disc < 0:
            bad_numeric_cnt += 1
            quarantined_items.append({**r, "quarantine_reason": "INVALID_QTY_PRICE_OR_DISCOUNT"})
            continue

        line_gross = qty * unit_price
        if line_disc > line_gross:
            bad_discount_cnt += 1
            quarantined_items.append({**r, "quarantine_reason": "DISCOUNT_EXCEEDS_GROSS"})
            continue

        raw_cogs = (r.get("unit_cogs_idr") or "").strip()
        if raw_cogs == "":
            unit_cogs = product_map[sku]["unit_cogs_idr"]
            cogs_imputed = 1
            imputed_cogs_cnt += 1
        else:
            try:
                unit_cogs = int(raw_cogs)
                if unit_cogs < 0:
                    unit_cogs = product_map[sku]["unit_cogs_idr"]
                    cogs_imputed = 1
                    imputed_cogs_cnt += 1
                else:
                    cogs_imputed = 0
            except ValueError:
                unit_cogs = product_map[sku]["unit_cogs_idr"]
                cogs_imputed = 1
                imputed_cogs_cnt += 1

        oh = clean_order_headers[oid]
        line_net = line_gross - line_disc
        line_cogs = qty * unit_cogs
        line_gp = line_net - line_cogs

        row = {
            "order_item_id": iid,
            "order_id": oid,
            "date_key": oh["date_key"],
            "order_month": oh["order_month"],
            "branch_id": oh["branch_id"],
            "channel_id": oh["channel_id"],
            "sku": sku,
            "quantity": qty,
            "unit_price_idr": unit_price,
            "unit_cogs_idr": unit_cogs,
            "cogs_was_imputed": cogs_imputed,
            "line_gross_idr": line_gross,
            "line_discount_idr": line_disc,
            "line_net_idr": line_net,
            "line_cogs_idr": line_cogs,
            "line_gp_idr": line_gp,
            "is_completed": oh["is_completed"],
        }
        fact_order_items.append(row)
        items_by_order[oid].append(row)

    log_dq("fact_order_items", "DEDUP_ITEM_ID", "QUARANTINE", dup_item_cnt, "Removed duplicate order_item_id records.")
    log_dq("fact_order_items", "ORPHAN_ORDER_ID", "QUARANTINE", orphan_item_cnt, "Quarantined line items whose order_id was missing or quarantined.")
    log_dq("fact_order_items", "UNKNOWN_SKU", "QUARANTINE", bad_sku_cnt, "Quarantined line items referencing unknown SKUs.")
    log_dq("fact_order_items", "INVALID_QTY_PRICE", "QUARANTINE", bad_numeric_cnt, "Quarantined line items with non-positive qty/price or invalid numbers.")
    log_dq("fact_order_items", "DISCOUNT_GT_GROSS", "QUARANTINE", bad_discount_cnt, "Quarantined line items where discount exceeded gross line value.")
    log_dq("fact_order_items", "IMPUTED_UNIT_COGS", "WARNING", imputed_cogs_cnt, "Backfilled missing/invalid unit_cogs_idr from dim_product master cost.")

    # 5. Roll up Orders Fact with Unit Economics Waterfall
    fact_orders: list[dict[str, Any]] = []
    empty_order_cnt = 0
    for oid, oh in sorted(clean_order_headers.items()):
        lines = items_by_order.get(oid, [])
        if not lines:
            empty_order_cnt += 1
            quarantined_orders.append({**oh, "quarantine_reason": "NO_VALID_LINE_ITEMS"})
            continue

        ch = channel_map[oh["channel_id"]]
        gross = sum(x["line_gross_idr"] for x in lines)
        disc = sum(x["line_discount_idr"] for x in lines)
        net = sum(x["line_net_idr"] for x in lines)
        cogs = sum(x["line_cogs_idr"] for x in lines)
        gp = net - cogs

        # Channel variable costs
        comm_fee = int(round(net * ch["commission_rate"]))
        pay_fee = int(round(net * ch["payment_fee_rate"]))
        pack_cost = int(ch["packaging_cost_idr"])
        cm = gp - comm_fee - pay_fee - pack_cost

        fact_orders.append(
            {
                **oh,
                "is_promo": 1 if disc > 0 else 0,
                "item_count": len(lines),
                "total_qty": sum(x["quantity"] for x in lines),
                "gross_sales_idr": gross,
                "discount_idr": disc,
                "net_sales_idr": net,
                "cogs_idr": cogs,
                "gross_profit_idr": gp,
                "commission_fee_idr": comm_fee,
                "payment_fee_idr": pay_fee,
                "packaging_cost_idr": pack_cost,
                "contribution_margin_idr": cm,
            }
        )

    log_dq("fact_orders", "EMPTY_ORDER_NO_ITEMS", "QUARANTINE", empty_order_cnt, "Quarantined order headers left with zero valid line items.")

    # Sort items cleanly for deterministic exports
    fact_order_items.sort(key=lambda x: x["order_item_id"])

    return {
        "dim_date": dim_date,
        "dim_branch": dim_branch,
        "dim_channel": dim_channel,
        "dim_product": dim_product,
        "dim_customer": dim_customer,
        "fact_orders": fact_orders,
        "fact_order_items": fact_order_items,
        "etl_dq_log": dq_log,
        "quarantined_orders": quarantined_orders,
        "quarantined_items": quarantined_items,
        "raw_counts": {
            "orders_raw": len(orders_raw),
            "order_items_raw": len(items_raw),
            "customers_raw": len(customers_raw),
        },
        "run_timestamp": run_ts,
    }


def load_warehouse(data: dict[str, Any], db_path: Path = DB_PATH) -> None:
    """Create SQLite Star Schema warehouse, load tables, and build KPI views."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        ddl = (SQL_DIR / "01_schema_ddl.sql").read_text(encoding="utf-8")
        conn.executescript(ddl)

        def bulk_insert(table: str, cols: list[str], rows: list[dict[str, Any]]) -> None:
            placeholders = ", ".join(["?"] * len(cols))
            sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
            conn.executemany(sql, [[r[c] for c in cols] for r in rows])

        bulk_insert("dim_date", list(data["dim_date"][0].keys()), data["dim_date"])
        bulk_insert("dim_branch", list(data["dim_branch"][0].keys()), data["dim_branch"])
        bulk_insert("dim_channel", list(data["dim_channel"][0].keys()), data["dim_channel"])
        bulk_insert("dim_product", list(data["dim_product"][0].keys()), data["dim_product"])
        bulk_insert("dim_customer", list(data["dim_customer"][0].keys()), data["dim_customer"])
        bulk_insert("fact_orders", list(data["fact_orders"][0].keys()), data["fact_orders"])
        bulk_insert("fact_order_items", list(data["fact_order_items"][0].keys()), data["fact_order_items"])
        bulk_insert(
            "etl_dq_log",
            ["run_timestamp", "entity_name", "rule_code", "severity", "record_count", "description"],
            data["etl_dq_log"],
        )

        views_sql = (SQL_DIR / "02_kpi_views.sql").read_text(encoding="utf-8")
        conn.executescript(views_sql)
        conn.commit()
    finally:
        conn.close()


def query_dicts(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def export_dashboard_payload(data: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, Any]:
    """Query SQLite DW views to build a compact, filterable JSON payload for the interactive dashboard."""
    conn = sqlite3.connect(db_path)
    try:
        branches = query_dicts(conn, "SELECT * FROM dim_branch ORDER BY branch_id")
        channels = query_dicts(conn, "SELECT * FROM dim_channel ORDER BY channel_id")
        products = query_dicts(conn, "SELECT * FROM dim_product ORDER BY sku")

        # Multi-dimensional cube: Month x Branch x Channel x PromoFlag (tiny: 12*5*3*2 = 360 rows!)
        # Enables exact live recalculation of ALL executive KPIs, waterfall, charts, & promo slices client-side!
        monthly_cube = query_dicts(
            conn,
            """
            SELECT
                f.order_month AS month,
                d.quarter_label AS quarter,
                f.branch_id,
                f.channel_id,
                f.is_promo,
                COUNT(*) AS total_orders,
                SUM(f.is_completed) AS completed_orders,
                SUM(CASE WHEN f.order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_orders,
                SUM(CASE WHEN f.order_status = 'REFUNDED' THEN 1 ELSE 0 END) AS refunded_orders,
                SUM(CASE WHEN f.is_completed = 1 THEN f.total_qty ELSE 0 END) AS units_sold,
                SUM(CASE WHEN f.is_completed = 1 THEN f.gross_sales_idr ELSE 0 END) AS gross_sales,
                SUM(CASE WHEN f.is_completed = 1 THEN f.discount_idr ELSE 0 END) AS discount,
                SUM(CASE WHEN f.is_completed = 1 THEN f.net_sales_idr ELSE 0 END) AS net_sales,
                SUM(CASE WHEN f.is_completed = 1 THEN f.cogs_idr ELSE 0 END) AS cogs,
                SUM(CASE WHEN f.is_completed = 1 THEN f.gross_profit_idr ELSE 0 END) AS gross_profit,
                SUM(CASE WHEN f.is_completed = 1 THEN f.commission_fee_idr ELSE 0 END) AS commission_fee,
                SUM(CASE WHEN f.is_completed = 1 THEN f.payment_fee_idr ELSE 0 END) AS payment_fee,
                SUM(CASE WHEN f.is_completed = 1 THEN f.packaging_cost_idr ELSE 0 END) AS packaging_cost,
                SUM(CASE WHEN f.is_completed = 1 THEN f.contribution_margin_idr ELSE 0 END) AS cm
            FROM fact_orders f
            JOIN dim_date d ON f.date_key = d.date_key
            GROUP BY f.order_month, d.quarter_label, f.branch_id, f.channel_id, f.is_promo
            ORDER BY f.order_month, f.branch_id, f.channel_id, f.is_promo
            """,
        )

        # Product cube aggregated by Branch x Channel x SKU (5*3*18 = max 270 rows!)
        product_cube = query_dicts(
            conn,
            """
            SELECT
                i.branch_id,
                i.channel_id,
                p.sku,
                p.product_name,
                p.category,
                p.is_hero,
                SUM(i.quantity) AS units,
                COUNT(DISTINCT i.order_id) AS orders,
                SUM(i.line_gross_idr) AS gross_sales,
                SUM(i.line_discount_idr) AS discount,
                SUM(i.line_net_idr) AS net_sales,
                SUM(i.line_cogs_idr) AS cogs,
                SUM(i.line_gp_idr) AS gross_profit
            FROM fact_order_items i
            JOIN dim_product p ON i.sku = p.sku
            WHERE i.is_completed = 1
            GROUP BY i.branch_id, i.channel_id, p.sku, p.product_name, p.category, p.is_hero
            """,
        )

        # Cohort Retention matrices: ALL + by acquisition channel
        def get_cohort_matrix(channel_filter: str | None = None) -> list[dict[str, Any]]:
            where_clause = "WHERE a.acquisition_channel_id = ?" if channel_filter else ""
            params = (channel_filter,) if channel_filter else ()
            return query_dicts(
                conn,
                f"""
                WITH filtered AS (
                    SELECT a.customer_id, a.cohort_month, a.month_index, a.net_sales_idr
                    FROM vw_customer_monthly_activity a
                    {where_clause}
                ),
                sizes AS (
                    SELECT cohort_month, COUNT(DISTINCT customer_id) AS cohort_size
                    FROM filtered
                    WHERE month_index = 0
                    GROUP BY cohort_month
                ),
                m0_ids AS (
                    SELECT DISTINCT customer_id FROM filtered WHERE month_index = 0
                ),
                active AS (
                    SELECT
                        f.cohort_month,
                        f.month_index,
                        COUNT(DISTINCT f.customer_id) AS active_customers,
                        SUM(f.net_sales_idr) AS cohort_net_sales
                    FROM filtered f
                    JOIN m0_ids m0 ON f.customer_id = m0.customer_id
                    WHERE f.month_index >= 0
                    GROUP BY f.cohort_month, f.month_index
                )
                SELECT
                    a.cohort_month,
                    s.cohort_size,
                    a.month_index,
                    a.active_customers,
                    ROUND(100.0 * a.active_customers / NULLIF(s.cohort_size, 0), 1) AS retention_pct,
                    a.cohort_net_sales
                FROM active a
                JOIN sizes s ON a.cohort_month = s.cohort_month
                ORDER BY a.cohort_month, a.month_index
                """,
                params,
            )

        cohorts = {
            "ALL": get_cohort_matrix(None),
            "CH-DINE": get_cohort_matrix("CH-DINE"),
            "CH-APP": get_cohort_matrix("CH-APP"),
            "CH-B2B": get_cohort_matrix("CH-B2B"),
        }

        # Retention summary by acquisition channel
        retention_summary = query_dicts(
            conn,
            """
            WITH base AS (
                SELECT c.acquisition_channel_id AS channel_id, ch.channel_name, a.customer_id, a.month_index
                FROM vw_customer_monthly_activity a
                JOIN dim_customer c ON a.customer_id = c.customer_id
                JOIN dim_channel ch ON c.acquisition_channel_id = ch.channel_id
            ),
            m0 AS (SELECT DISTINCT customer_id FROM base WHERE month_index = 0),
            denom AS (
                SELECT b.channel_id, b.channel_name,
                       COUNT(DISTINCT b.customer_id) AS acquired,
                       COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-11' THEN b.customer_id END) AS elig_m1,
                       COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-10' THEN b.customer_id END) AS elig_m2,
                       COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-09' THEN b.customer_id END) AS elig_m3,
                       COUNT(DISTINCT CASE WHEN c.cohort_month <= '2025-06' THEN b.customer_id END) AS elig_m6
                FROM base b JOIN dim_customer c ON b.customer_id = c.customer_id
                WHERE b.month_index = 0
                GROUP BY b.channel_id, b.channel_name
            ),
            ret AS (
                SELECT b.channel_id,
                       COUNT(DISTINCT CASE WHEN b.month_index = 1 THEN b.customer_id END) AS r_m1,
                       COUNT(DISTINCT CASE WHEN b.month_index = 2 THEN b.customer_id END) AS r_m2,
                       COUNT(DISTINCT CASE WHEN b.month_index = 3 THEN b.customer_id END) AS r_m3,
                       COUNT(DISTINCT CASE WHEN b.month_index = 6 THEN b.customer_id END) AS r_m6
                FROM base b JOIN m0 ON b.customer_id = m0.customer_id
                GROUP BY b.channel_id
            )
            SELECT d.channel_id, d.channel_name, d.acquired,
                   ROUND(100.0 * r.r_m1 / NULLIF(d.elig_m1, 0), 1) AS m1_pct,
                   ROUND(100.0 * r.r_m2 / NULLIF(d.elig_m2, 0), 1) AS m2_pct,
                   ROUND(100.0 * r.r_m3 / NULLIF(d.elig_m3, 0), 1) AS m3_pct,
                   ROUND(100.0 * r.r_m6 / NULLIF(d.elig_m6, 0), 1) AS m6_pct
            FROM denom d JOIN ret r ON d.channel_id = r.channel_id
            ORDER BY d.channel_id
            """,
        )

        # RFM Summary (overall + by branch/channel cube!)
        rfm_summary = query_dicts(
            conn,
            """
            SELECT
                rfm_segment,
                home_branch_id AS branch_id,
                acquisition_channel_id AS channel_id,
                COUNT(*) AS customer_count,
                SUM(recency_days) AS sum_recency,
                SUM(frequency_orders) AS sum_frequency,
                SUM(monetary_net_sales_idr) AS total_net_sales,
                SUM(lifetime_cm_idr) AS total_cm
            FROM vw_customer_rfm
            GROUP BY rfm_segment, home_branch_id, acquisition_channel_id
            """,
        )

        # Hour-of-day demand profile
        hourly_profile = query_dicts(
            conn,
            """
            SELECT
                branch_id,
                channel_id,
                order_hour,
                COUNT(*) AS orders,
                SUM(net_sales_idr) AS net_sales
            FROM fact_orders
            WHERE is_completed = 1
            GROUP BY branch_id, channel_id, order_hour
            ORDER BY order_hour
            """,
        )

        dq_logs = query_dicts(conn, "SELECT * FROM etl_dq_log ORDER BY severity DESC, record_count DESC")
        dq_totals = {
            "raw_orders": data["raw_counts"]["orders_raw"],
            "raw_items": data["raw_counts"]["order_items_raw"],
            "raw_customers": data["raw_counts"]["customers_raw"],
            "loaded_orders": len(data["fact_orders"]),
            "loaded_items": len(data["fact_order_items"]),
            "loaded_customers": len(data["dim_customer"]) - 1,
            "quarantined_orders": len(data["quarantined_orders"]),
            "quarantined_items": len(data["quarantined_items"]),
            "completed_orders": sum(1 for o in data["fact_orders"] if o["is_completed"] == 1),
            "guest_orders": sum(1 for o in data["fact_orders"] if o["customer_id"] == "GUEST-ANON"),
            "identified_orders": sum(1 for o in data["fact_orders"] if o["customer_id"] != "GUEST-ANON"),
        }

        payload = {
            "meta": {
                "brand": "KopiNusa Roastery",
                "fiscal_year": "FY 2025",
                "date_range": "2025-01-01 to 2025-12-31",
                "currency": "IDR",
                "generated_at": data["run_timestamp"],
                "branches_count": len(branches),
                "channels_count": len(channels),
                "skus_count": len(products),
            },
            "dimensions": {
                "branches": branches,
                "channels": channels,
                "products": products,
                "months": [f"2025-{m:02d}" for m in range(1, 13)],
            },
            "monthly_cube": monthly_cube,
            "product_cube": product_cube,
            "cohorts": cohorts,
            "retention_summary": retention_summary,
            "rfm_cube": rfm_summary,
            "hourly_profile": hourly_profile,
            "dq": {
                "summary": dq_totals,
                "logs": dq_logs,
            },
        }
    finally:
        conn.close()

    # Save JSON and JS wrapper (zero-CORS for file:// viewing)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    json_str = json.dumps(payload, separators=(",", ":"))
    (PROCESSED_DIR / "dashboard_data.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    DASHBOARD_DATA_JS.parent.mkdir(parents=True, exist_ok=True)
    DASHBOARD_DATA_JS.write_text(f"window.KOPINUSA_DATA = {json_str};\n", encoding="utf-8")
    return payload


def export_processed_csvs(data: dict[str, Any]) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for table in ("dim_date", "dim_branch", "dim_channel", "dim_product", "dim_customer", "fact_orders", "fact_order_items"):
        rows = data[table]
        if rows:
            write_csv(PROCESSED_DIR / f"{table}.csv", list(rows[0].keys()), rows)
    if data["quarantined_orders"]:
        all_keys = sorted({k for r in data["quarantined_orders"] for k in r.keys()})
        write_csv(PROCESSED_DIR / "quarantine_orders.csv", all_keys, data["quarantined_orders"])
    if data["quarantined_items"]:
        all_keys = sorted({k for r in data["quarantined_items"] for k in r.keys()})
        write_csv(PROCESSED_DIR / "quarantine_order_items.csv", all_keys, data["quarantined_items"])

    dq_report = {
        "run_timestamp": data["run_timestamp"],
        "raw_counts": data["raw_counts"],
        "loaded_counts": {
            "fact_orders": len(data["fact_orders"]),
            "fact_order_items": len(data["fact_order_items"]),
            "dim_customer_identified": len(data["dim_customer"]) - 1,
        },
        "quarantined_counts": {
            "orders": len(data["quarantined_orders"]),
            "order_items": len(data["quarantined_items"]),
        },
        "rules": data["etl_dq_log"],
    }
    (PROCESSED_DIR / "dq_report.json").write_text(json.dumps(dq_report, indent=2), encoding="utf-8")


def run_pipeline() -> dict[str, Any]:
    data = transform_dataset(RAW_DIR)
    load_warehouse(data, DB_PATH)
    export_processed_csvs(data)
    payload = export_dashboard_payload(data, DB_PATH)
    return {"data": data, "payload": payload}


if __name__ == "__main__":
    result = run_pipeline()
    d = result["data"]
    print(
        f"ETL Complete | Raw Orders: {d['raw_counts']['orders_raw']} -> Loaded: {len(d['fact_orders'])} "
        f"(Quarantined: {len(d['quarantined_orders'])}) | "
        f"Raw Items: {d['raw_counts']['order_items_raw']} -> Loaded: {len(d['fact_order_items'])} "
        f"(Quarantined: {len(d['quarantined_items'])})"
    )
    print(f"DW saved to: {DB_PATH}")
    print(f"Dashboard payload saved to: {DASHBOARD_DATA_JS}")
