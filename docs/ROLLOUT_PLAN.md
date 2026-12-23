# Implementation & Rollout Plan (Project Management Pack)
## KopiNusa Roastery — Executive Sales, Margin & Retention Dashboard

| Attribute | Details |
| :--- | :--- |
| **Document ID** | `KN-BI-PM-001` |
| **Methodology** | Iterative Agile-Waterfall Hybrid (6-Week Delivery Cycle) |
| **Owner** | Data & Analytics Project Manager |
| **Release Strategy** | Phased Pilot (HQ Finance + 2 Branches) → Full 5-Branch Network GA |

---

## 1. Phased Delivery Timeline (6-Week Roadmap)

| Phase | Timeline | Key Deliverables | Exit Gate / Milestone |
| :--- | :--- | :--- | :--- |
| **Phase 1: Discovery & Alignment** | Week 1 | Stakeholder interviews, BRD sign-off, KPI formula alignment, source data profiling | `M1` — BRD & Fee Rules Signed Off |
| **Phase 2: Data Engineering & SQL** | Weeks 2–3 | ETL cleaning pipeline, DQ quarantine logs, Star Schema DDL, SQLite DW, semantic KPI views | `M2` — Warehouse Reconciliation = 0 IDR |
| **Phase 3: Dashboard & QA Testing** | Week 4 | Interactive HTML/CSS/JS dashboard, `pytest` unit/integration suite, responsive desktop & mobile check | `M3` — 100% Automated Tests Pass |
| **Phase 4: Pilot UAT** | Week 5 | Hands-on UAT with VP Finance, Head of Growth, Senopati & Surabaya Store Managers | `M4` — UAT Sign-off (0 Blocker Bugs) |
| **Phase 5: Full Rollout & Training** | Week 6 | Live enablement for all 5 branches, quick-reference playbook, executive kickoff | `M5` — Go-Live & WBR Adoption |
| **Phase 6: Hypercare & Iteration** | Weeks 7–8 | Monitor data freshness, track dashboard usage, collect Phase 2 backlog (alerts, payroll, CRM sync) | `M6` — Project Handover & Closure |

---

## 2. RACI Matrix

*(R = Responsible · A = Accountable · C = Consulted · I = Informed)*

| Deliverable / Activity | Data & BI Lead | PM | VP Finance | Head of Ops | Head of Growth | Store Mgrs (5) | CEO |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| BRD & KPI Definitions | C | R | A | C | C | I | I |
| Channel Fee & Opex Assumptions | C | C | R/A | C | I | I | I |
| ETL Pipeline & DQ Quarantine Rules | R | A | C | I | I | I | I |
| Star Schema & SQL Views Verification | R | A | C | I | C | I | I |
| Dashboard UX & Interactive Filters | R | A | C | C | C | C | I |
| UAT Execution & Sign-off | C | R | A | R | R | C | I |
| Executive Rollout & Training | C | R | I | A | C | R | I |
| Monthly Strategic Reviews (Using Tool) | C | I | R | R | R | C | A |

---

## 3. UAT Acceptance Checklist

- [ ] **Financial Reconciliation**: Dashboard total FY 2025 Net Sales, Contribution Margin, and Completed Orders match SQLite `vw_monthly_executive_kpi` with `0 IDR` difference.
- [ ] **Filter Consistency**: Filtering by `Surabaya (BR-03)` + `Delivery App (CH-APP)` updates KPI cards, monthly chart, margin waterfall bridge, and product rankings seamlessly.
- [ ] **Margin Waterfall Math**: `Gross Sales − Discounts − COGS − Commission − Payment Fee − Packaging = Contribution Margin` holds on every filter combination.
- [ ] **Retention Hygiene**: Anonymous `GUEST-ANON` orders are verified excluded from cohort denominators; switching acquisition channel tab updates M0–M11 heatmap correctly.
- [ ] **Late-Cohort Gating**: Summary M1/M2/M3/M6 rates exclude cohorts lacking elapsed observation months.
- [ ] **Data Quality Transparency**: DQ tab displays exact raw-to-loaded funnel, quarantine reasons, and imputed COGS counts matching `etl_dq_log`.
- [ ] **Automated Test Suite**: `pytest -v` passes 100% locally with zero warnings/errors.
- [ ] **Cross-Device Usability**: Dashboard displays legibly on desktop executive screens and narrow tablet/mobile viewports without clipped text or broken charts.

---

## 4. Change Management & Training Plan

| Audience | Format | Duration | Key Focus |
| :--- | :--- | :--- | :--- |
| **Executives (CEO, VP Finance)** | Live Walkthrough & Memo | 30 min | Reading margin waterfall vs. gross sales, branch EBITDA proxy, channel mix trade-offs |
| **Growth & CRM Team** | Working Session | 45 min | Cohort retention comparison (`CH-B2B` vs `CH-DINE` vs `CH-APP`), RFM At-Risk export prioritization |
| **Store Managers (5 Branches)** | Regional Huddle + PDF One-Pager | 30 min | Tracking branch CM%, pastry attach rate, cancel/refund rate spikes, promo discipline |

**Operating Rhythm Integration**:
- **Weekly Operations Review (Monday 09:00 WIB)**: Open *Overview* & *Branch* tabs — flag any branch with cancel rate >4% or CM% drop >2pp WoW.
- **Monthly Business Review (Business Day 3)**: Open *Margin & Channel* & *Retention* tabs — approve next month's promo budget caps and B2B subscription targets.

---

## 5. Adoption & Post-Launch Success Metrics

| Metric | Target (60 Days Post-Launch) | Measurement Method |
| :--- | :--- | :--- |
| Weekly Active Leadership Users | ≥ 90% of target personas (10+ users) | Review cadence attendance / access logs |
| Monthly Financial Close Prep Time | Reduce from 5 days → `< 1 day` | Finance team survey |
| Unprofitable Promo Spend Reduction | Cut Delivery App >30% voucher orders by 25% | Track `FLASH35` / `PAYDAY30` share |
| Pipeline SLA Reliability | 100% weekly refreshes pass `pytest` DQ gates | CI / local test log |

---

## 6. Risk Register & Mitigation

| Risk ID | Risk Description | Likelihood | Impact | Mitigation Strategy | Owner |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **RSK-01** | Aggregator commission rates change mid-year | Medium | High | Store fee rates in `dim_channel` config table rather than hardcoding in SQL/UI | VP Finance |
| **RSK-02** | Low loyalty-scan rate inflates `GUEST-ANON` share | High | Medium | Surface guest % prominently in DQ tab; incentivize cashier QR scan at `CH-DINE` | Head of Ops |
| **RSK-03** | Misinterpretation of Branch EBITDA Proxy as audited P&L | Medium | Medium | Explicit footnote in dashboard & BRD noting HQ G&A, D&A, and tax exclusions | PM |
| **RSK-04** | POS schema drift breaks CSV ingestion | Medium | High | Quarantine malformed rows cleanly, log alert in `etl_dq_log`, fail fast in CI `pytest` | Data Lead |
| **RSK-05** | Store managers resist margin-first KPIs (prefer gross sales) | Medium | Medium | Pair revenue & CM% side-by-side; update quarterly branch incentives to include CM% | CEO / Ops |
