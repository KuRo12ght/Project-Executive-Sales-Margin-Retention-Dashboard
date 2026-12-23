# Business Requirements Document (BRD)
## KopiNusa Roastery — Executive Sales, Margin & Retention Dashboard

| Attribute | Details |
| :--- | :--- |
| **Document ID** | `KN-BI-BRD-001` |
| **Version** | `1.0 (Baseline Approved)` |
| **Project Sponsor** | Chief Executive Officer & VP of Finance, KopiNusa Roastery |
| **Product / Project Manager** | Data & Analytics PM |
| **Lead Analyst / Engineer** | Senior Data Analyst |
| **Fiscal Scope** | FY 2025 (1 Jan 2025 – 31 Dec 2025) |
| **Coverage** | 5 Branches (Jakarta Selatan, Bandung, Surabaya, Yogyakarta, Bali) · 3 Sales Channels |
| **Status** | Ready for UAT & Executive Rollout |

---

## 1. Executive Summary & Business Problem

KopiNusa Roastery expanded from a single flagship café in South Jakarta to a 5-branch specialty coffee network operating across **3 distinct sales channels**: Dine-In/Takeaway (`CH-DINE`), 3rd-party Delivery Apps (`CH-APP`), and B2B & Online Subscriptions (`CH-B2B`).

Despite strong top-line revenue momentum across FY 2025, leadership faced **four critical blind spots**:
1. **Top-Line Illusion vs. True Profitability**: Weekly branch reports tracked *Gross Sales* only, masking the compounding erosion from promo vouchers, 20% aggregator commissions, payment fees, and channel-specific packaging.
2. **Fragmented Source Data**: POS retries created duplicate `order_id` rows; aggregator exports used inconsistent branch/channel labels and mixed date formats; ~1.5% of raw line items lacked unit COGS.
3. **Unmeasured Retention Quality**: Marketing could not separate one-time promo hunters on Delivery Apps from repeat loyalty members and B2B bean subscribers. Anonymous walk-ins risked diluting cohort retention denominators.
4. **Slow Monthly Close**: Finance spent 5–7 business days manually reconciling CSVs in spreadsheets before leadership received branch P&L visibility.

---

## 2. Project Objectives & Success Criteria (SMART)

| ID | Objective | Measurable Success Metric (KPI) | Target |
| :--- | :--- | :--- | :--- |
| **OBJ-1** | Establish single source of truth for revenue & unit economics | Reconciliation variance between `fact_orders`, `fact_order_items`, SQL views, and dashboard JSON | `0 IDR` variance (100% parity) |
| **OBJ-2** | Reveal true channel & branch profitability | Visibility into Gross Sales → Net Sales → Gross Profit → Contribution Margin → Branch EBITDA proxy | All 5 branches × 3 channels |
| **OBJ-3** | Quantify customer retention & churn risk | Monthly cohort retention curves (M0–M11) segmented by acquisition channel + RFM segmentation | Exclude anonymous guests; eligible cohort gating |
| **OBJ-4** | Automate data hygiene & auditability | ETL catches, standardizes, imputes, or quarantines all invalid/duplicate source rows | 100% logged in `etl_dq_log` |
| **OBJ-5** | Accelerate executive decision cadence | Time from raw extract drop to refreshed executive dashboard | `< 5 minutes` (automated CLI) |

---

## 3. Stakeholders & User Personas

| Stakeholder | Role | Primary Decisions Supported | Cadence |
| :--- | :--- | :--- | :--- |
| **CEO / Founders** | Executive Sponsor | Portfolio expansion, channel mix strategy, annual budget | Monthly / Quarterly |
| **VP Finance / Controller** | Metric Owner | Margin bridge integrity, discount guardrails, branch opex coverage | Monthly |
| **Head of Operations** | Branch Owner | Store-level profitability, peak-hour staffing, cancel/refund reduction | Weekly |
| **Head of Growth & CRM** | Retention Owner | Promo ROI, B2B subscription push, RFM win-back campaigns | Bi-weekly |
| **Store Managers (5)** | Operational Users | Local AOV, hero SKU attachment, daily order health | Weekly |
| **Data Analyst / BI** | Technical Owner | ETL reliability, schema integrity, ad-hoc SQL deep dives | Daily / Automated |

---

## 4. Functional Requirements

| Req ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-01** | Ingest & cleanse raw POS, App, B2B, customer, and product extracts | Must | Handles mixed date formats, casing/aliases, duplicates, missing COGS, corrupt amounts, and orphan items |
| **FR-02** | Quarantine invalid rows without halting pipeline | Must | Writes rejected records with `quarantine_reason` to `data/processed/quarantine_*.csv` and logs to `etl_dq_log` |
| **FR-03** | Build normalized Star Schema warehouse in SQLite | Must | 5 dimensions + 2 facts + DQ log with enforced foreign keys and zero orphan keys |
| **FR-04** | Standardize semantic KPI views in SQL | Must | Reusable views for daily, monthly, branch×channel, product margin, cohort retention, and RFM |
| **FR-05** | Interactive multi-tab Executive Dashboard | Must | Filter by Quarter, Branch, Channel, and Promo Type with live recalculation across KPI cards & visuals |
| **FR-06** | Channel Unit Economics & Margin Waterfall | Must | Visualizes Gross Sales → Discounts → COGS → Commissions/Fees/Packaging → Contribution Margin |
| **FR-07** | Cohort Retention Heatmap by Acquisition Channel | Must | M0–M11 heatmap switchable across All, Dine-In, Delivery App, and B2B & Online Subs |
| **FR-08** | RFM Segmentation & Actionable Prioritization | Should | Segments identified customers into Champions, Loyal, New/Promising, At Risk, Needs Attention, Hibernating |
| **FR-09** | Automated Data Quality & Parity Test Suite | Must | `pytest` validates transformations, FK checks, financial reconciliations, cohort bounds, and dashboard parity |

---

## 5. Non-Functional Requirements

- **Reproducibility**: Deterministic synthetic data seed (`SEED = 2025042`) so any reviewer reproduces identical warehouse metrics.
- **Portability**: Zero mandatory external runtime dependencies (Python 3.10+ stdlib + SQLite 3); dashboard runs offline via `file://` or static hosting (GitHub Pages) with zero CDN blockers.
- **Performance**: Full data generation + ETL + SQLite load + dashboard payload export completes in `< 15 seconds` locally.
- **Governance & Auditability**: All KPI formulas documented identically across BRD, Data Dictionary, SQL views, and unit tests.
- **Security / Privacy**: Customer records use pseudonymized identifiers (`CUST-XXXXX`); zero PII (names, phone numbers, emails, addresses) stored in analytics tables.

---

## 6. Standardized KPI Definitions & Business Rules

| Metric | Formula / Business Rule | Source |
| :--- | :--- | :--- |
| **Completed Order** | `order_status = 'COMPLETED'` (CANCELLED & REFUNDED excluded from revenue/margin and tracked separately) | `fact_orders` |
| **Gross Sales (IDR)** | `SUM(quantity × unit_price_idr)` on completed orders | `fact_order_items` / `fact_orders` |
| **Discount Rate (%)** | `discount_idr ÷ gross_sales_idr × 100` | `vw_monthly_executive_kpi` |
| **Net Sales (IDR)** | `gross_sales_idr − discount_idr` | `fact_orders` |
| **Gross Profit (IDR)** | `net_sales_idr − cogs_idr` | `fact_orders` |
| **Gross Margin (%)** | `gross_profit_idr ÷ net_sales_idr × 100` | `vw_monthly_executive_kpi` |
| **Contribution Margin (IDR)** | `gross_profit_idr − commission_fee_idr − payment_fee_idr − packaging_cost_idr` | `fact_orders` |
| **Contribution Margin (%)** | `contribution_margin_idr ÷ net_sales_idr × 100` | `vw_monthly_executive_kpi` |
| **Branch EBITDA Proxy (IDR)** | `contribution_margin_idr − annual_fixed_opex_idr` *(note: excludes HQ G&A, depreciation & tax)* | `branch_profitability_scorecard` |
| **AOV (IDR)** | `net_sales_idr ÷ completed_orders` | `vw_monthly_executive_kpi` |
| **Cohort Retention M_n (%)** | Unique customers completing ≥1 order in both M0 and M_n ÷ eligible M0 customers *(identified customers only; `GUEST-ANON` excluded)* | `vw_cohort_retention` |
| **RFM Snapshot Date** | `2025-12-31` across completed orders from identified customers | `vw_customer_rfm` |

---

## 7. Scope Boundaries

**In Scope (Phase 1 — Delivered)**
- FY 2025 historical Star Schema DW, ETL pipeline, DQ audit framework, 8 executive SQL queries, interactive HTML/CSS/JS dashboard, automated test suite, and PM/DA documentation pack.

**Out of Scope (Phase 2 Backlog)**
- Real-time streaming POS webhooks (Kafka/API polling).
- Labor scheduling & shift-level store payroll integration.
- Automated WhatsApp / CRM execution trigger for At-Risk win-back campaigns.
- Inventory wastage / green-bean roasting shrinkage ledger.

---

## 8. Key Assumptions & Constraints

1. **Channel Fee Assumptions**: `CH-APP` carries a blended 20% aggregator commission and Rp 4,500 packaging cost/order; `CH-DINE` carries 1.2% QRIS/EDC fee and Rp 1,500 amortized takeaway packaging; `CH-B2B` carries 2.0% gateway/VA fee and Rp 6,500 mailer box packaging.
2. **Branch Opex Proxy**: Monthly fixed opex (rent, utilities, base store payroll) is stored in `dim_branch.monthly_opex_idr` to approximate store-level EBITDA contribution.
3. **Anonymous Transactions**: Walk-in POS transactions without loyalty scan are mapped to sentinel `GUEST-ANON` so total revenue reconciles completely while cohort retention stays statistically unbiased.
4. **Cohort Right-Censoring**: Summary M1/M2/M3/M6 retention rates strictly filter denominator eligibility (`cohort_month <= 2025-11` for M1, `<= 2025-10` for M2, `<= 2025-09` for M3, `<= 2025-06` for M6).

---

## 9. Sign-Off Matrix

| Role | Name (Placeholder) | Sign-off Scope | Status |
| :--- | :--- | :--- | :--- |
| Executive Sponsor (CEO) | KopiNusa Leadership | Business Objectives & Scope | Approved |
| VP Finance | Finance Controller | Margin Waterfall & Fee Rules | Approved |
| Head of Growth & CRM | CRM Lead | Cohort & RFM Definitions | Approved |
| Data & Analytics Lead | Project Owner | Schema, ETL, Testing & Dashboard | Approved |
