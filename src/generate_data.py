"""Reproducible synthetic raw data generator for KopiNusa Roastery (FY 2025).

Generates raw CSV files under data/raw/ representing source extracts across:
- 5 retail/roastery branches across Indonesia
- 3 sales channels (Dine-In/Takeaway, Delivery App, B2B & Online Subs)
- 18 SKUs across 4 product categories
- ~20,000 raw order headers and ~39,000+ raw order line items

Intentional data quality anomalies are injected into raw extracts to simulate
real-world POS/aggregator sync issues and validate the ETL pipeline:
- Duplicate order_id rows (POS retry)
- Inconsistent casing & trailing spaces on branch/channel fields
- Mixed date formats (YYYY-MM-DD, DD/MM/YYYY, ISO timestamps)
- Missing customer_id values (anonymous walk-ins / unmapped guest checkouts)
- Missing unit_cogs values on select raw order items (backfilled from product master)
- Invalid discount (>100%) and negative/zero unit prices (quarantined by ETL)
- Cancelled and refunded orders (segregated from completed revenue)
"""

from __future__ import annotations

import csv
import datetime as dt
import math
import random
from pathlib import Path

SEED = 2025042
START_DATE = dt.date(2025, 1, 1)
END_DATE = dt.date(2025, 12, 31)

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"

BRANCHES = [
    {
        "branch_id": "BR-01",
        "branch_name": "Senopati Flagship",
        "city": "Jakarta Selatan",
        "region": "Jabodetabek",
        "branch_format": "Flagship Cafe",
        "open_date": "2022-03-15",
        "monthly_opex_idr": 52_000_000,
        "daily_base_orders": 22.0,
        "channel_weights": {"CH-DINE": 0.46, "CH-APP": 0.32, "CH-B2B": 0.22},
        "aov_mult": 1.12,
    },
    {
        "branch_id": "BR-02",
        "branch_name": "Dago Heritage",
        "city": "Bandung",
        "region": "West Java",
        "branch_format": "Heritage Cafe",
        "open_date": "2022-09-01",
        "monthly_opex_idr": 31_000_000,
        "daily_base_orders": 15.0,
        "channel_weights": {"CH-DINE": 0.56, "CH-APP": 0.26, "CH-B2B": 0.18},
        "aov_mult": 0.96,
    },
    {
        "branch_id": "BR-03",
        "branch_name": "Tunjungan Corner",
        "city": "Surabaya",
        "region": "East Java",
        "branch_format": "Urban High-Traffic",
        "open_date": "2023-02-10",
        "monthly_opex_idr": 38_000_000,
        "daily_base_orders": 16.0,
        "channel_weights": {"CH-DINE": 0.24, "CH-APP": 0.64, "CH-B2B": 0.12},
        "aov_mult": 0.98,
    },
    {
        "branch_id": "BR-04",
        "branch_name": "Prawirotaman Brew",
        "city": "Yogyakarta",
        "region": "Central Java",
        "branch_format": "Community Hub",
        "open_date": "2023-08-20",
        "monthly_opex_idr": 21_000_000,
        "daily_base_orders": 11.0,
        "channel_weights": {"CH-DINE": 0.62, "CH-APP": 0.21, "CH-B2B": 0.17},
        "aov_mult": 0.88,
    },
    {
        "branch_id": "BR-05",
        "branch_name": "Canggu Roastery Lab",
        "city": "Bali",
        "region": "Bali & Nusa Tenggara",
        "branch_format": "Destination Roastery",
        "open_date": "2024-01-12",
        "monthly_opex_idr": 44_000_000,
        "daily_base_orders": 13.5,
        "channel_weights": {"CH-DINE": 0.48, "CH-APP": 0.16, "CH-B2B": 0.36},
        "aov_mult": 1.25,
    },
]

CHANNELS = [
    {
        "channel_id": "CH-DINE",
        "channel_name": "Dine-In / Takeaway",
        "channel_group": "Direct Retail",
        "commission_rate": 0.00,
        "payment_fee_rate": 0.012,
        "packaging_cost_idr": 1500,
        "settlement_days": 1,
    },
    {
        "channel_id": "CH-APP",
        "channel_name": "Delivery App",
        "channel_group": "3P Aggregator",
        "commission_rate": 0.20,
        "payment_fee_rate": 0.00,
        "packaging_cost_idr": 4500,
        "settlement_days": 5,
    },
    {
        "channel_id": "CH-B2B",
        "channel_name": "B2B & Online Subs",
        "channel_group": "Direct Digital & Wholesale",
        "commission_rate": 0.00,
        "payment_fee_rate": 0.020,
        "packaging_cost_idr": 6500,
        "settlement_days": 14,
    },
]

PRODUCTS = [
    # Specialty Beverages
    {"sku": "BEV-001", "product_name": "Es Kopi Susu Nusa", "category": "Beverage", "unit_price_idr": 28000, "unit_cogs_idr": 8200, "is_hero": 1},
    {"sku": "BEV-002", "product_name": "Pour Over V60 Single Origin", "category": "Beverage", "unit_price_idr": 42000, "unit_cogs_idr": 11500, "is_hero": 1},
    {"sku": "BEV-003", "product_name": "Matcha Oat Latte", "category": "Beverage", "unit_price_idr": 45000, "unit_cogs_idr": 16800, "is_hero": 0},
    {"sku": "BEV-004", "product_name": "Cold Brew Citrus Tonic", "category": "Beverage", "unit_price_idr": 38000, "unit_cogs_idr": 10200, "is_hero": 0},
    {"sku": "BEV-005", "product_name": "Flat White Double Shot", "category": "Beverage", "unit_price_idr": 36000, "unit_cogs_idr": 10600, "is_hero": 0},
    {"sku": "BEV-006", "product_name": "Iced Americano Nusantara", "category": "Beverage", "unit_price_idr": 25000, "unit_cogs_idr": 5400, "is_hero": 0},
    # Roasted Beans
    {"sku": "BNS-001", "product_name": "Gayo Highland Beans 250g", "category": "Roasted Beans", "unit_price_idr": 98000, "unit_cogs_idr": 42000, "is_hero": 1},
    {"sku": "BNS-002", "product_name": "Toraja Sapan Beans 250g", "category": "Roasted Beans", "unit_price_idr": 105000, "unit_cogs_idr": 46000, "is_hero": 0},
    {"sku": "BNS-003", "product_name": "Kintamani Honey Beans 250g", "category": "Roasted Beans", "unit_price_idr": 102000, "unit_cogs_idr": 44000, "is_hero": 0},
    {"sku": "BNS-004", "product_name": "Flores Bajawa Beans 250g", "category": "Roasted Beans", "unit_price_idr": 95000, "unit_cogs_idr": 41000, "is_hero": 0},
    {"sku": "BNS-005", "product_name": "House Blend Espresso 1kg", "category": "Roasted Beans", "unit_price_idr": 285000, "unit_cogs_idr": 128000, "is_hero": 1},
    # Artisan Bakery / Food
    {"sku": "FOD-001", "product_name": "Butter Croissant Artisan", "category": "Bakery & Food", "unit_price_idr": 32000, "unit_cogs_idr": 13500, "is_hero": 0},
    {"sku": "FOD-002", "product_name": "Almond Pain au Chocolat", "category": "Bakery & Food", "unit_price_idr": 38000, "unit_cogs_idr": 16200, "is_hero": 0},
    {"sku": "FOD-003", "product_name": "Espresso Banana Bread", "category": "Bakery & Food", "unit_price_idr": 29000, "unit_cogs_idr": 11000, "is_hero": 0},
    {"sku": "FOD-004", "product_name": "Smoked Beef Quiche", "category": "Bakery & Food", "unit_price_idr": 46000, "unit_cogs_idr": 20500, "is_hero": 0},
    # RTD & Merchandise
    {"sku": "RTD-001", "product_name": "RTD Cold Brew Bottle 1L", "category": "RTD & Merch", "unit_price_idr": 89000, "unit_cogs_idr": 31000, "is_hero": 1},
    {"sku": "MRC-001", "product_name": "KopiNusa Ceramic Tumbler 350ml", "category": "RTD & Merch", "unit_price_idr": 165000, "unit_cogs_idr": 72000, "is_hero": 0},
    {"sku": "MRC-002", "product_name": "V60 Starter Dripper Kit", "category": "RTD & Merch", "unit_price_idr": 245000, "unit_cogs_idr": 118000, "is_hero": 0},
]

# Monthly seasonality multipliers reflecting Indonesian coffee retail FY 2025
# Ramadan/Lebaran fell in March 2025 -> slight dip in Dine-In daytime, boost in Delivery & B2B hampers
MONTH_SEASONALITY = {
    1: {"CH-DINE": 0.94, "CH-APP": 0.88, "CH-B2B": 0.90},
    2: {"CH-DINE": 0.97, "CH-APP": 0.92, "CH-B2B": 0.95},
    3: {"CH-DINE": 0.82, "CH-APP": 1.18, "CH-B2B": 1.24},  # Ramadan & Eid hampers
    4: {"CH-DINE": 0.98, "CH-APP": 0.98, "CH-B2B": 0.96},
    5: {"CH-DINE": 1.02, "CH-APP": 1.04, "CH-B2B": 1.00},
    6: {"CH-DINE": 1.08, "CH-APP": 1.06, "CH-B2B": 1.04},  # Mid-year school holiday
    7: {"CH-DINE": 1.05, "CH-APP": 1.10, "CH-B2B": 1.07},
    8: {"CH-DINE": 1.04, "CH-APP": 1.16, "CH-B2B": 1.10},  # Promo kemerdekaan
    9: {"CH-DINE": 1.00, "CH-APP": 1.20, "CH-B2B": 1.14},
    10: {"CH-DINE": 1.06, "CH-APP": 1.26, "CH-B2B": 1.18},
    11: {"CH-DINE": 1.09, "CH-APP": 1.32, "CH-B2B": 1.24},
    12: {"CH-DINE": 1.18, "CH-APP": 1.42, "CH-B2B": 1.36},  # Year-end peak + holiday beans
}

PAYMENT_METHODS = {
    "CH-DINE": [("QRIS", 0.56), ("Cash", 0.16), ("Debit/Credit", 0.28)],
    "CH-APP": [("GoPay", 0.42), ("OVO", 0.26), ("ShopeePay", 0.22), ("Card-in-App", 0.10)],
    "CH-B2B": [("Bank Transfer / VA", 0.65), ("Corporate Invoice", 0.25), ("QRIS", 0.10)],
}


def weighted_choice(rng: random.Random, options: list[tuple[str, float]]) -> str:
    total = sum(w for _, w in options)
    r = rng.random() * total
    acc = 0.0
    for val, w in options:
        acc += w
        if r <= acc:
            return val
    return options[-1][0]


def pick_items_for_channel(rng: random.Random, channel_id: str) -> list[tuple[dict, int]]:
    by_cat: dict[str, list[dict]] = {}
    for p in PRODUCTS:
        by_cat.setdefault(p["category"], []).append(p)

    items: list[tuple[dict, int]] = []
    if channel_id == "CH-B2B":
        # Bulk roasted beans & RTD 1L focus
        n_lines = rng.choices([1, 2, 3], weights=[0.42, 0.40, 0.18])[0]
        pool = by_cat["Roasted Beans"] + [p for p in by_cat["RTD & Merch"] if p["sku"] == "RTD-001"]
        chosen = rng.sample(pool, k=min(n_lines, len(pool)))
        for prod in chosen:
            if prod["sku"] == "BNS-005":
                qty = rng.choices([2, 3, 5, 8], weights=[0.35, 0.35, 0.20, 0.10])[0]
            elif prod["category"] == "Roasted Beans":
                qty = rng.choices([2, 3, 4, 6], weights=[0.40, 0.30, 0.20, 0.10])[0]
            else:
                qty = rng.choices([2, 3, 4], weights=[0.45, 0.35, 0.20])[0]
            items.append((prod, qty))
        if rng.random() < 0.12:
            items.append((rng.choice(by_cat["RTD & Merch"][1:]), 1))
    elif channel_id == "CH-APP":
        # Beverage heavy, lower bakery/merch attach
        n_lines = rng.choices([1, 2, 3], weights=[0.46, 0.38, 0.16])[0]
        bevs = rng.sample(by_cat["Beverage"], k=min(n_lines, len(by_cat["Beverage"])))
        for prod in bevs:
            qty = rng.choices([1, 2, 3], weights=[0.62, 0.30, 0.08])[0]
            items.append((prod, qty))
        if rng.random() < 0.24:
            items.append((rng.choice(by_cat["Bakery & Food"]), rng.choices([1, 2], weights=[0.80, 0.20])[0]))
        if rng.random() < 0.08:
            items.append((by_cat["RTD & Merch"][0], 1))
    else:
        # Dine-In: strong coffee + bakery attach + occasional retail bean/merch pickup
        n_bevs = rng.choices([1, 2, 3], weights=[0.48, 0.36, 0.16])[0]
        for prod in rng.sample(by_cat["Beverage"], k=n_bevs):
            qty = rng.choices([1, 2], weights=[0.74, 0.26])[0]
            items.append((prod, qty))
        if rng.random() < 0.44:
            items.append((rng.choice(by_cat["Bakery & Food"]), rng.choices([1, 2], weights=[0.76, 0.24])[0]))
        if rng.random() < 0.13:
            items.append((rng.choice(by_cat["Roasted Beans"][:4]), 1))
        if rng.random() < 0.05:
            items.append((rng.choice(by_cat["RTD & Merch"]), 1))
    return items


def messy_date_str(rng: random.Random, d: dt.date, hour: int, minute: int) -> str:
    roll = rng.random()
    if roll < 0.06:
        return d.strftime("%d/%m/%Y")
    if roll < 0.11:
        return f"{d.isoformat()}T{hour:02d}:{minute:02d}:00"
    return d.isoformat()


def messy_branch_str(rng: random.Random, branch_id: str) -> str:
    roll = rng.random()
    if roll < 0.04:
        return f"  {branch_id.lower()} "
    if roll < 0.06:
        return branch_id.replace("-", "").lower()
    return branch_id


def messy_channel_str(rng: random.Random, channel_id: str) -> str:
    roll = rng.random()
    if roll < 0.04:
        return f"{channel_id.lower()}  "
    if roll < 0.065:
        alias = {
            "CH-DINE": "dine_in",
            "CH-APP": "delivery app",
            "CH-B2B": "b2b_subs",
        }
        return alias[channel_id]
    return channel_id


def build_customer_pool(rng: random.Random) -> list[dict]:
    """Create customers with explicit acquisition month, branch, channel & retention behavior."""
    customers: list[dict] = []
    # Monthly acquisition targets (~3,600 total identifiable customers over FY 2025)
    # Plus carry-over base acquired in Jan 2025 so cohorts span Jan..Dec 2025
    monthly_new_by_branch = {
        "BR-01": 78,
        "BR-02": 58,
        "BR-03": 68,
        "BR-04": 44,
        "BR-05": 52,
    }
    cid_seq = 1
    for month in range(1, 13):
        last_day = (dt.date(2025, month, 28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        for br in BRANCHES:
            base_n = monthly_new_by_branch[br["branch_id"]]
            # Mild H2 growth in customer acquisition
            n = round(base_n * (0.92 + 0.025 * month) * rng.uniform(0.92, 1.08))
            for _ in range(n):
                acq_day = rng.randint(1, last_day.day)
                acq_date = dt.date(2025, month, acq_day)
                ch = weighted_choice(rng, list(br["channel_weights"].items()))
                # Customer loyalty propensity driven by acquisition channel & branch
                # B2B and Dine-In retain much better than promo-driven Delivery App
                if ch == "CH-B2B":
                    segment = rng.choices(["Wholesale Cafe", "Office Pantry", "Home Subscriber"], weights=[0.28, 0.24, 0.48])[0]
                    churn_prob_per_month = rng.uniform(0.08, 0.16)
                    repeat_lambda = rng.uniform(0.9, 1.7)
                    discount_sensitivity = rng.uniform(0.00, 0.08)
                elif ch == "CH-DINE":
                    segment = rng.choices(["Regular Commuter", "Specialty Enthusiast", "Casual Member"], weights=[0.40, 0.26, 0.34])[0]
                    churn_prob_per_month = rng.uniform(0.18, 0.32)
                    repeat_lambda = rng.uniform(1.0, 2.2)
                    discount_sensitivity = rng.uniform(0.03, 0.12)
                else:
                    segment = rng.choices(["Promo Hunter", "Convenience Buyer", "Regular Delivery"], weights=[0.52, 0.30, 0.18])[0]
                    churn_prob_per_month = rng.uniform(0.36, 0.56)
                    repeat_lambda = rng.uniform(0.6, 1.3)
                    discount_sensitivity = rng.uniform(0.15, 0.32)

                customers.append(
                    {
                        "customer_id": f"CUST-{cid_seq:05d}",
                        "signup_date": acq_date.isoformat(),
                        "home_branch_id": br["branch_id"],
                        "acquisition_channel_id": ch,
                        "customer_segment": segment,
                        "loyalty_tier": (
                            "Platinum" if segment in ("Wholesale Cafe", "Specialty Enthusiast") and rng.random() < 0.35
                            else "Gold" if ch in ("CH-B2B", "CH-DINE") and rng.random() < 0.30
                            else "Silver" if rng.random() < 0.45
                            else "Bronze"
                        ),
                        "is_b2b": 1 if ch == "CH-B2B" else 0,
                        "_acq_date": acq_date,
                        "_churn_p": churn_prob_per_month,
                        "_repeat_lambda": repeat_lambda,
                        "_disc_base": discount_sensitivity,
                    }
                )
                cid_seq += 1
    return customers


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_all(seed: int = SEED) -> dict[str, int]:
    rng = random.Random(seed)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Master Reference Tables
    branch_rows = [
        {k: v for k, v in b.items() if k not in ("daily_base_orders", "channel_weights", "aov_mult")}
        for b in BRANCHES
    ]
    write_csv(
        RAW_DIR / "branches.csv",
        ["branch_id", "branch_name", "city", "region", "branch_format", "open_date", "monthly_opex_idr"],
        branch_rows,
    )
    write_csv(
        RAW_DIR / "channels.csv",
        ["channel_id", "channel_name", "channel_group", "commission_rate", "payment_fee_rate", "packaging_cost_idr", "settlement_days"],
        CHANNELS,
    )
    write_csv(
        RAW_DIR / "products.csv",
        ["sku", "product_name", "category", "unit_price_idr", "unit_cogs_idr", "is_hero"],
        PRODUCTS,
    )

    # 2. Customers
    customers = build_customer_pool(rng)
    customer_rows = [
        {k: v for k, v in c.items() if not k.startswith("_")}
        for c in customers
    ]
    # Add small casing inconsistency in raw customers loyalty_tier for ETL standardization test
    for idx in rng.sample(range(len(customer_rows)), k=min(80, len(customer_rows))):
        customer_rows[idx]["loyalty_tier"] = f"  {customer_rows[idx]['loyalty_tier'].lower()} "

    write_csv(
        RAW_DIR / "customers.csv",
        ["customer_id", "signup_date", "home_branch_id", "acquisition_channel_id", "customer_segment", "loyalty_tier", "is_b2b"],
        customer_rows,
    )

    # 3. Orders & Order Items generated via customer lifecycle + anonymous walk-ins
    orders_raw: list[dict] = []
    items_raw: list[dict] = []
    branch_map = {b["branch_id"]: b for b in BRANCHES}
    order_seq = 1
    item_seq = 1

    def emit_order(
        order_date: dt.date,
        branch_id: str,
        channel_id: str,
        customer_id: str,
        base_disc: float,
        force_guest_blank: bool = False,
    ) -> None:
        nonlocal order_seq, item_seq
        order_id = f"ORD-2025-{order_seq:06d}"
        order_seq += 1

        # Time of day distribution
        if channel_id == "CH-B2B":
            hour = rng.randint(9, 17)
        elif order_date.month == 3:  # Ramadan evening shift
            hour = rng.choices([15, 17, 18, 19, 20, 21], weights=[0.10, 0.16, 0.22, 0.24, 0.18, 0.10])[0]
        else:
            hour = rng.choices([8, 9, 10, 12, 13, 15, 16, 18, 19, 20], weights=[0.10, 0.12, 0.08, 0.14, 0.12, 0.12, 0.10, 0.08, 0.08, 0.06])[0]
        minute = rng.randint(0, 59)

        # Status: mostly COMPLETED, small realistic share of CANCELLED / REFUNDED
        cancel_rate = 0.048 if channel_id == "CH-APP" else 0.015 if channel_id == "CH-DINE" else 0.018
        refund_rate = 0.022 if channel_id == "CH-APP" else 0.008 if channel_id == "CH-DINE" else 0.012
        st_roll = rng.random()
        if st_roll < cancel_rate:
            status = "CANCELLED"
        elif st_roll < cancel_rate + refund_rate:
            status = "REFUNDED"
        else:
            status = "COMPLETED"

        # Discount logic — Delivery App uses aggressive voucher promos
        if channel_id == "CH-APP":
            promo_code = weighted_choice(rng, [("NONE", 0.22), ("HEMATAPP20", 0.30), ("PAYDAY30", 0.24), ("FLASH35", 0.14), ("FREEONGKIR15", 0.10)])
            disc_map = {"NONE": 0.0, "HEMATAPP20": 0.20, "PAYDAY30": 0.28, "FLASH35": 0.33, "FREEONGKIR15": 0.15}
            disc_rate = 0.0 if promo_code == "NONE" else min(0.40, max(0.05, disc_map[promo_code] + rng.uniform(-0.03, 0.03)))
        elif channel_id == "CH-B2B":
            promo_code = weighted_choice(rng, [("NONE", 0.58), ("SUBS10", 0.28), ("BULK12", 0.14)])
            disc_map = {"NONE": 0.0, "SUBS10": 0.08, "BULK12": 0.12}
            disc_rate = 0.0 if promo_code == "NONE" else max(0.04, disc_map[promo_code] + rng.uniform(-0.01, 0.02))
        else:
            promo_code = weighted_choice(rng, [("NONE", 0.66), ("MEMBER10", 0.22), ("BUNDLE15", 0.12)])
            disc_map = {"NONE": 0.0, "MEMBER10": 0.08, "BUNDLE15": 0.13}
            disc_rate = 0.0 if promo_code == "NONE" else max(0.04, disc_map[promo_code] + rng.uniform(-0.01, 0.02))

        if status == "CANCELLED":
            promo_code = promo_code or "NONE"

        payment_method = weighted_choice(rng, PAYMENT_METHODS[channel_id])
        selected_items = pick_items_for_channel(rng, channel_id)
        aov_mult = branch_map[branch_id]["aov_mult"]

        # Branch pricing nuance: Bali Roastery Lab commands slightly higher retail price on beverages/food
        price_factor = 1.12 if branch_id == "BR-05" else (1.05 if branch_id == "BR-01" else 1.00)

        for prod, qty in selected_items:
            unit_price = int(round((prod["unit_price_idr"] * price_factor) / 500.0) * 500)
            unit_cogs = prod["unit_cogs_idr"]
            line_gross = unit_price * qty
            line_disc = int(round((line_gross * disc_rate) / 100.0) * 100)
            items_raw.append(
                {
                    "order_item_id": f"ITM-{item_seq:07d}",
                    "order_id": order_id,
                    "sku": prod["sku"],
                    "quantity": qty,
                    "unit_price_idr": unit_price,
                    "unit_cogs_idr": "" if rng.random() < 0.015 else unit_cogs,  # Inject 1.5% missing COGS
                    "line_discount_idr": line_disc,
                }
            )
            item_seq += 1

        orders_raw.append(
            {
                "order_id": order_id,
                "order_date": messy_date_str(rng, order_date, hour, minute),
                "order_hour": hour,
                "branch_id": messy_branch_str(rng, branch_id),
                "channel_id": messy_channel_str(rng, channel_id),
                "customer_id": "" if force_guest_blank else customer_id,
                "order_status": status,
                "payment_method": payment_method,
                "promo_code": promo_code,
            }
        )

    # 3a. Identifiable customer lifecycle orders (creates authentic cohort retention curves!)
    for c in customers:
        acq: dt.date = c["_acq_date"]
        br_id = c["home_branch_id"]
        ch_id = c["acquisition_channel_id"]
        # Always generate first order on signup date
        emit_order(acq, br_id, ch_id, c["customer_id"], c["_disc_base"])

        # Subsequent active months with probabilistic churn + seasonality
        active = True
        for month in range(acq.month + 1, 13):
            if not active:
                break
            # Retain or churn?
            if rng.random() < c["_churn_p"]:
                active = False
                # Small chance of reactivation later in Dec peak
                if month <= 10 and rng.random() < 0.14:
                    active = True
                continue
            last_day = (dt.date(2025, month, 28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
            season = MONTH_SEASONALITY[month][ch_id]
            n_orders = max(1, int(round(rng.expovariate(1.0 / max(0.5, c["_repeat_lambda"] * season * 0.72)))))
            n_orders = min(n_orders, 5)
            for _ in range(n_orders):
                day = rng.randint(1, last_day.day)
                order_branch = br_id if rng.random() < 0.88 else rng.choice([b["branch_id"] for b in BRANCHES])
                order_ch = ch_id if rng.random() < 0.86 else weighted_choice(rng, list(branch_map[order_branch]["channel_weights"].items()))
                emit_order(dt.date(2025, month, day), order_branch, order_ch, c["customer_id"], c["_disc_base"])

    # 3b. Anonymous walk-in / unlinked guest orders (~38% of retail traffic)
    cur = START_DATE
    while cur <= END_DATE:
        weekend_mult = 1.24 if cur.weekday() >= 5 else 1.0
        for br in BRANCHES:
            month_season = MONTH_SEASONALITY[cur.month]["CH-DINE"]
            base_guest = max(1.0, br["daily_base_orders"] * 0.25 * weekend_mult * month_season)
            n_guest = max(0, int(round(rng.gauss(base_guest, max(0.8, base_guest * 0.25)))))
            for _ in range(n_guest):
                ch = weighted_choice(rng, [("CH-DINE", 0.56), ("CH-APP", 0.39), ("CH-B2B", 0.05)])
                emit_order(cur, br["branch_id"], ch, "", 0.05, force_guest_blank=True)
        cur += dt.timedelta(days=1)

    # 4. Inject Intentional Data Quality Anomalies into raw extracts
    # 4a. Duplicate order headers (POS sync retry: ~1.1% duplicates)
    dup_count = max(120, int(len(orders_raw) * 0.011))
    dup_orders = [dict(o) for o in rng.sample(orders_raw, k=dup_count)]
    orders_raw.extend(dup_orders)

    # 4b. Duplicate order items (~0.6%)
    dup_item_count = max(150, int(len(items_raw) * 0.006))
    dup_items = [dict(it) for it in rng.sample(items_raw, k=dup_item_count)]
    items_raw.extend(dup_items)

    # 4c. Corrupt numeric rows (negative/zero price, excessive discount > gross)
    bad_item_indices = rng.sample(range(len(items_raw)), k=36)
    for i, idx in enumerate(bad_item_indices):
        if i < 14:
            items_raw[idx]["unit_price_idr"] = -15000
        elif i < 24:
            items_raw[idx]["quantity"] = 0
        else:
            items_raw[idx]["line_discount_idr"] = int(items_raw[idx]["unit_price_idr"]) * max(1, int(items_raw[idx]["quantity"])) + 25000

    # 4d. Orphan item referencing non-existent order_id
    for k in range(1, 13):
        items_raw.append(
            {
                "order_item_id": f"ITM-ORPHAN-{k:04d}",
                "order_id": f"ORD-GHOST-{k:05d}",
                "sku": "BEV-001",
                "quantity": 1,
                "unit_price_idr": 28000,
                "unit_cogs_idr": 8200,
                "line_discount_idr": 0,
            }
        )

    # 4e. Corrupt orders with unparseable date or unknown branch
    for k in range(1, 9):
        orders_raw.append(
            {
                "order_id": f"ORD-BADDATE-{k:04d}",
                "order_date": "2025-13-45" if k <= 4 else "N/A",
                "order_hour": 10,
                "branch_id": "BR-01",
                "channel_id": "CH-DINE",
                "customer_id": "",
                "order_status": "COMPLETED",
                "payment_method": "QRIS",
                "promo_code": "NONE",
            }
        )
    for k in range(1, 7):
        orders_raw.append(
            {
                "order_id": f"ORD-BADBR-{k:04d}",
                "order_date": "2025-06-15",
                "order_hour": 14,
                "branch_id": "BR-99",
                "channel_id": "CH-APP",
                "customer_id": "",
                "order_status": "COMPLETED",
                "payment_method": "GoPay",
                "promo_code": "NONE",
            }
        )

    # Shuffle lightly to mirror unsorted extract exports
    rng.shuffle(orders_raw)
    rng.shuffle(items_raw)

    write_csv(
        RAW_DIR / "orders_raw.csv",
        ["order_id", "order_date", "order_hour", "branch_id", "channel_id", "customer_id", "order_status", "payment_method", "promo_code"],
        orders_raw,
    )
    write_csv(
        RAW_DIR / "order_items_raw.csv",
        ["order_item_id", "order_id", "sku", "quantity", "unit_price_idr", "unit_cogs_idr", "line_discount_idr"],
        items_raw,
    )

    return {
        "branches": len(branch_rows),
        "channels": len(CHANNELS),
        "products": len(PRODUCTS),
        "customers": len(customer_rows),
        "orders_raw": len(orders_raw),
        "order_items_raw": len(items_raw),
    }


if __name__ == "__main__":
    stats = generate_all()
    print("Generated KopiNusa raw dataset:", stats)
