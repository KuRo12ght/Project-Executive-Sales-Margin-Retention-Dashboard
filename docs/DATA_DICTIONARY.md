# Data Dictionary & Lineage Specification
## KopiNusa Roastery Data Warehouse (`data/warehouse/kopinusa_dw.sqlite`)

| Attribute | Details |
| :--- | :--- |
| **Schema Pattern** | Star Schema (Kimball Dimensional Modeling) |
| **Grain — `fact_orders`** | 1 row per unique validated order (`order_id`) |
| **Grain — `fact_order_items`** | 1 row per unique validated order line item (`order_item_id`) |
| **Currency & Timezone** | Indonesian Rupiah (`IDR`, stored as integer) · Dates standardized to `YYYY-MM-DD` (WIB) |
| **DDL Source** | [`sql/01_schema_ddl.sql`](../sql/01_schema_ddl.sql) |
| **ETL Source** | [`src/etl_pipeline.py`](../src/etl_pipeline.py) |

---

## 1. Data Lineage Overview

```text
data/raw/*.csv (Messy Source Extracts)
  ├── branches.csv, channels.csv, products.csv   (Master Data)
  ├── customers.csv                              (CRM / Loyalty)
  ├── orders_raw.csv                             (POS / Aggregator / B2B Headers)
  └── order_items_raw.csv                        (POS / Aggregator / B2B Line Items)
            │
            ▼  src/etl_pipeline.py
  [Standardize · Deduplicate · Validate · Impute Missing COGS · Map GUEST-ANON]
            │
   ┌────────┴──────────────────────────────────────────────┐
   ▼                                                       ▼
data/processed/quarantine_*.csv                  data/warehouse/kopinusa_dw.sqlite
data/processed/dq_report.json                      ├── Dimensions (dim_*)
                                                   ├── Facts (fact_*)
                                                   ├── Audit Log (etl_dq_log)
                                                   └── Semantic Views (vw_*)
                                                             │
                                                             ▼
                                                   dashboard/data.js (window.KOPINUSA_DATA)
                                                             │
                                                             ▼
                                                   dashboard/index.html + app.js
```

---

## 2. Dimension Tables

### `dim_date` — Calendar Dimension (365 rows, FY 2025)
| Column | Type | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- |
| `date_key` | INTEGER | No | PK | Surrogate integer key `YYYYMMDD` |
| `full_date` | TEXT | No | UNIQUE | ISO calendar date `YYYY-MM-DD` |
| `year_num` | INTEGER | No | — | Calendar year (`2025`) |
| `quarter_num` | INTEGER | No | — | Quarter index `1..4` |
| `quarter_label` | TEXT | No | — | Display label (`2025-Q1`..`2025-Q4`) |
| `month_num` | INTEGER | No | — | Month number `1..12` |
| `month_label` | TEXT | No | — | Year-month key `YYYY-MM` |
| `month_short` | TEXT | No | — | Abbreviated month (`Jan`..`Dec`) |
| `day_of_month` | INTEGER | No | — | Day `1..31` |
| `day_of_week` | INTEGER | No | — | ISO weekday `1=Mon`..`7=Sun` |
| `day_name` | TEXT | No | — | Short day name (`Mon`..`Sun`) |
| `is_weekend` | INTEGER | No | `IN (0,1)` | `1` for Saturday/Sunday, else `0` |

### `dim_branch` — Store / Roastery Network (5 rows)
| Column | Type | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- |
| `branch_id` | TEXT | No | PK | Canonical code `BR-01`..`BR-05` |
| `branch_name` | TEXT | No | — | Store name (e.g., `Senopati Flagship`) |
| `city` | TEXT | No | — | City location |
| `region` | TEXT | No | — | Operational region |
| `branch_format` | TEXT | No | — | Concept format (Flagship, Heritage, Urban, Community, Roastery Lab) |
| `open_date` | TEXT | No | — | Store launch date (`YYYY-MM-DD`) |
| `monthly_opex_idr` | INTEGER | No | `>= 0` | Monthly fixed opex proxy (rent, utilities, base store payroll) |

### `dim_channel` — Sales Channel & Variable Cost Rules (3 rows)
| Column | Type | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- |
| `channel_id` | TEXT | No | PK | Canonical code (`CH-DINE`, `CH-APP`, `CH-B2B`) |
| `channel_name` | TEXT | No | — | Display name |
| `channel_group` | TEXT | No | — | Strategic grouping (Direct Retail, 3P Aggregator, Direct Digital & Wholesale) |
| `commission_rate` | REAL | No | `[0, 1)` | Aggregator commission % on net sales (`0.20` for `CH-APP`) |
| `payment_fee_rate` | REAL | No | `[0, 1)` | Payment gateway / QRIS / EDC fee % on net sales |
| `packaging_cost_idr` | INTEGER | No | `>= 0` | Average variable packaging cost per order |
| `settlement_days` | INTEGER | No | `>= 0` | Cash settlement cycle in days (D+1, D+5, D+14) |

### `dim_product` — Product & Menu Master (18 SKUs)
| Column | Type | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- |
| `sku` | TEXT | No | PK | Unique product identifier (e.g., `BEV-001`, `BNS-005`) |
| `product_name` | TEXT | No | — | Product display title |
| `category` | TEXT | No | — | One of `Beverage`, `Roasted Beans`, `Bakery & Food`, `RTD & Merch` |
| `unit_price_idr` | INTEGER | No | `> 0` | Standard base list price before branch multiplier |
| `unit_cogs_idr` | INTEGER | No | `>= 0` | Standard unit COGS (also used for missing-COGS backfill) |
| `is_hero` | INTEGER | No | `IN (0,1)` | `1` for flagship hero SKUs |

### `dim_customer` — Pseudonymized Customer Master (+ `GUEST-ANON` sentinel)
| Column | Type | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- |
| `customer_id` | TEXT | No | PK | `CUST-XXXXX` or sentinel `GUEST-ANON` |
| `signup_date` | TEXT | Yes | — | First acquisition date (`NULL` for guest) |
| `cohort_month` | TEXT | Yes | — | Acquisition cohort `YYYY-MM` (`NULL` for guest) |
| `home_branch_id` | TEXT | Yes | FK → `dim_branch` | Primary acquisition branch |
| `acquisition_channel_id` | TEXT | Yes | FK → `dim_channel` | First acquisition channel |
| `customer_segment` | TEXT | No | — | Behavioral persona (e.g., Wholesale Cafe, Promo Hunter, Regular Commuter) |
| `loyalty_tier` | TEXT | No | — | Standardized `Platinum` / `Gold` / `Silver` / `Bronze` / `None` |
| `is_b2b` | INTEGER | No | `IN (0,1)` | `1` if acquired via `CH-B2B` |
| `is_guest` | INTEGER | No | `IN (0,1)` | `1` only for `GUEST-ANON` sentinel row |

---

## 3. Fact & Audit Tables

### `fact_orders` — Order-Level Revenue & Contribution Margin Fact
| Column | Type | Key / Rule | Description |
| :--- | :--- | :--- | :--- |
| `order_id` | TEXT | PK | Unique deduplicated order ID |
| `date_key` | INTEGER | FK → `dim_date` | Standardized transaction date key |
| `order_date` | TEXT | — | ISO date `YYYY-MM-DD` |
| `order_month` | TEXT | Indexed | Year-month `YYYY-MM` |
| `order_hour` | INTEGER | `0..23` | Hour of transaction |
| `branch_id` | TEXT | FK → `dim_branch` | Standardized branch code |
| `channel_id` | TEXT | FK → `dim_channel` | Standardized channel code |
| `customer_id` | TEXT | FK → `dim_customer` | Customer ID or `GUEST-ANON` |
| `order_status` | TEXT | CHECK enum | `COMPLETED`, `CANCELLED`, or `REFUNDED` |
| `payment_method` | TEXT | — | QRIS, Cash, GoPay, OVO, Bank Transfer / VA, etc. |
| `promo_code` | TEXT | — | Voucher code or `NONE` |
| `is_promo` | INTEGER | `IN (0,1)` | `1` if `discount_idr > 0` |
| `item_count` | INTEGER | `>= 0` | Distinct SKU line count on order |
| `total_qty` | INTEGER | `>= 0` | Total item units on order |
| `gross_sales_idr` | INTEGER | `>= 0` | Sum of line gross values |
| `discount_idr` | INTEGER | `>= 0` | Sum of line discounts |
| `net_sales_idr` | INTEGER | `gross − discount` | Net order revenue |
| `cogs_idr` | INTEGER | `>= 0` | Sum of line COGS |
| `gross_profit_idr` | INTEGER | `net − cogs` | Order gross profit |
| `commission_fee_idr` | INTEGER | `round(net × comm_rate)` | Platform commission cost |
| `payment_fee_idr` | INTEGER | `round(net × pay_rate)` | Payment processing fee |
| `packaging_cost_idr` | INTEGER | from `dim_channel` | Channel packaging cost per order |
| `contribution_margin_idr` | INTEGER | `gp − comm − pay − pack` | Net variable contribution profit |
| `is_completed` | INTEGER | `IN (0,1)` | `1` if `order_status = 'COMPLETED'` |

### `fact_order_items` — Line-Item Fact
| Column | Type | Key / Rule | Description |
| :--- | :--- | :--- | :--- |
| `order_item_id` | TEXT | PK | Unique deduplicated item line ID |
| `order_id` | TEXT | FK → `fact_orders` | Parent order reference |
| `date_key` | INTEGER | FK → `dim_date` | Order date key |
| `order_month` | TEXT | Indexed | Year-month `YYYY-MM` |
| `branch_id` | TEXT | FK → `dim_branch` | Branch code |
| `channel_id` | TEXT | FK → `dim_channel` | Channel code |
| `sku` | TEXT | FK → `dim_product` | Product SKU |
| `quantity` | INTEGER | `> 0` | Units ordered |
| `unit_price_idr` | INTEGER | `> 0` | Applied unit selling price |
| `unit_cogs_idr` | INTEGER | `>= 0` | Applied unit COGS |
| `cogs_was_imputed` | INTEGER | `IN (0,1)` | `1` if backfilled from `dim_product` |
| `line_gross_idr` | INTEGER | `qty × unit_price` | Gross line sales |
| `line_discount_idr` | INTEGER | `0..line_gross` | Line discount |
| `line_net_idr` | INTEGER | `gross − discount` | Net line sales |
| `line_cogs_idr` | INTEGER | `qty × unit_cogs` | Line COGS |
| `line_gp_idr` | INTEGER | `net − cogs` | Line gross profit |
| `is_completed` | INTEGER | `IN (0,1)` | Mirrors parent order completion |

### `etl_dq_log` — Data Quality Audit Table
| Column | Type | Description |
| :--- | :--- | :--- |
| `dq_id` | INTEGER (PK) | Auto-increment audit event ID |
| `run_timestamp` | TEXT | UTC ISO timestamp of ETL execution |
| `entity_name` | TEXT | Target table impacted (`fact_orders`, `fact_order_items`, `dim_customer`) |
| `rule_code` | TEXT | Standardized rule identifier (e.g., `DEDUP_ORDER_ID`, `IMPUTED_UNIT_COGS`) |
| `severity` | TEXT | `INFO` (standardized), `WARNING` (imputed/mapped), or `QUARANTINE` (rejected) |
| `record_count` | INTEGER | Number of records affected |
| `description` | TEXT | Human-readable rule summary |

---

## 4. Semantic Views (`sql/02_kpi_views.sql`)

| View Name | Purpose |
| :--- | :--- |
| `vw_daily_sales_kpi` | Daily × Branch × Channel completed revenue, orders, cancels/refunds, and margin waterfall |
| `vw_monthly_executive_kpi` | Monthly executive rollup with Discount %, Gross Margin %, CM %, and AOV |
| `vw_branch_channel_kpi` | 5×3 Branch × Channel profitability scorecard including annual fixed opex |
| `vw_product_margin_kpi` | SKU-level volume, discount rate, net sales, and gross margin (completed orders) |
| `vw_customer_monthly_activity` | Monthly activity grain per identified customer (`is_guest = 0`) with `month_index` |
| `vw_cohort_retention` | M0-anchored cohort retention table ensuring zero guest leakage and strict M0 baseline |
| `vw_customer_rfm` | Snapshot RFM scoring (R, F, M on 1–5 scale) and 6 actionable CRM segments |

---

## 5. Data Quality Handling Matrix

| Raw Anomaly | Rule Code | Severity | Action |
| :--- | :--- | :--- | :--- |
| Duplicate `order_id` | `DEDUP_ORDER_ID` | `QUARANTINE` | Keep first occurrence; reject duplicates to `quarantine_orders.csv` |
| Duplicate `order_item_id` | `DEDUP_ITEM_ID` | `QUARANTINE` | Keep first occurrence; reject duplicates to `quarantine_order_items.csv` |
| Invalid/out-of-range date | `INVALID_DATE` | `QUARANTINE` | Reject record with reason |
| Unknown `branch_id` / `channel_id` | `UNKNOWN_BRANCH` / `UNKNOWN_CHANNEL` | `QUARANTINE` | Reject record with reason |
| Orphan item (`order_id` missing) | `ORPHAN_ORDER_ID` | `QUARANTINE` | Reject line item |
| Non-positive qty/price or negative disc | `INVALID_QTY_PRICE` | `QUARANTINE` | Reject line item |
| Discount > Gross line amount | `DISCOUNT_GT_GROSS` | `QUARANTINE` | Reject line item |
| Empty order after item quarantine | `EMPTY_ORDER_NO_ITEMS` | `QUARANTINE` | Reject order header |
| Blank `unit_cogs_idr` | `IMPUTED_UNIT_COGS` | `WARNING` | Backfill from `dim_product.unit_cogs_idr`; flag `cogs_was_imputed = 1` |
| Blank / unmapped `customer_id` | `MAP_GUEST_ANON` | `WARNING` | Assign `GUEST-ANON` (`is_guest = 1`); exclude from retention cohorts |
| Mixed date formats (`DD/MM/YYYY`, ISO) | `STD_DATE_FORMAT` | `INFO` | Parse & emit `YYYY-MM-DD` |
| Casing / spacing / alias IDs | `STD_BRANCH_ID`, `STD_CHANNEL_ID`, `STD_LOYALTY_TIER` | `INFO` | Normalize to canonical values |
