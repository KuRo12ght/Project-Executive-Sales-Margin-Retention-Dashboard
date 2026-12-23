"""Verify dashboard data.js payload schema and parity with SQLite warehouse."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_JS = ROOT / "dashboard" / "data.js"
DB_PATH = ROOT / "data" / "warehouse" / "kopinusa_dw.sqlite"
INDEX_HTML = ROOT / "dashboard" / "index.html"


def _load_data_js() -> dict:
    text = DATA_JS.read_text(encoding="utf-8")
    prefix = "window.KOPINUSA_DATA = "
    assert text.startswith(prefix), "data.js must define window.KOPINUSA_DATA"
    raw = text[len(prefix):].rstrip().rstrip(";")
    return json.loads(raw)


def test_dashboard_payload_structure() -> None:
    payload = _load_data_js()
    for key in ("meta", "dimensions", "monthly_cube", "product_cube", "cohorts", "retention_summary", "rfm_cube", "hourly_profile", "dq"):
        assert key in payload, f"Missing key '{key}' in dashboard/data.js"
    assert len(payload["dimensions"]["branches"]) == 5
    assert len(payload["dimensions"]["channels"]) == 3
    assert len(payload["dimensions"]["months"]) == 12
    assert set(payload["cohorts"].keys()) == {"ALL", "CH-DINE", "CH-APP", "CH-B2B"}


def test_dashboard_cube_matches_sqlite_warehouse() -> None:
    payload = _load_data_js()
    cube_net = sum(r["net_sales"] for r in payload["monthly_cube"])
    cube_cm = sum(r["cm"] for r in payload["monthly_cube"])
    cube_orders = sum(r["completed_orders"] for r in payload["monthly_cube"])

    conn = sqlite3.connect(DB_PATH)
    try:
        dw_net, dw_cm, dw_orders = conn.execute(
            "SELECT SUM(net_sales_idr), SUM(contribution_margin_idr), SUM(completed_orders) FROM vw_monthly_executive_kpi"
        ).fetchone()
    finally:
        conn.close()

    assert cube_net == dw_net
    assert cube_cm == dw_cm
    assert cube_orders == dw_orders


def test_dashboard_product_cube_matches_warehouse() -> None:
    payload = _load_data_js()
    p_net = sum(r["net_sales"] for r in payload["product_cube"])
    p_gp = sum(r["gross_profit"] for r in payload["product_cube"])

    conn = sqlite3.connect(DB_PATH)
    try:
        dw_net, dw_gp = conn.execute(
            "SELECT SUM(net_sales_idr), SUM(gross_profit_idr) FROM vw_product_margin_kpi"
        ).fetchone()
    finally:
        conn.close()

    assert p_net == dw_net
    assert p_gp == dw_gp


def test_dashboard_html_assets_exist() -> None:
    assert INDEX_HTML.exists()
    html = INDEX_HTML.read_text(encoding="utf-8")
    assert "data.js" in html
    assert "app.js" in html
    assert "styles.css" in html
    assert (ROOT / "dashboard" / "app.js").exists()
    assert (ROOT / "dashboard" / "styles.css").exists()
