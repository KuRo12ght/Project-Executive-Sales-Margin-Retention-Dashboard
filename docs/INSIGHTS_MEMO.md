# Executive Insights Memo — KopiNusa Roastery (FY 2025)

**To:** CEO, VP Finance, Head of Operations, Head of Growth  
**From:** Data & Analytics Team  
**Subject:** FY 2025 Sales, Margin & Retention Diagnostic — Key Findings & FY 2026 Recommendations  
**Source:** Verified SQLite Star Schema DW (`data/warehouse/kopinusa_dw.sqlite` · 0 IDR reconciliation variance)

---

## Executive Headline

In FY 2025, KopiNusa Roastery processed **21,941 completed orders** generating **Rp 5.66B in Gross Sales** and **Rp 5.34B in Net Sales** (after Rp 323.7M in discounts). After COGS (Rp 2.15B) and variable channel costs (Rp 103.9M aggregator commissions, Rp 85.7M payment fees, Rp 73.2M packaging), network **Contribution Margin reached Rp 2.92B (54.7%)**, delivering an estimated **Branch EBITDA proxy of Rp 690.6M (12.9%)** after Rp 2.23B in annual fixed branch opex.

Momentum scaled sharply through the year: December Net Sales reached **Rp 697.7M** (+15.6% MoM vs. November; **4.9×** January's Rp 143.6M base as the customer base matured). However, beneath headline growth sit **three major profitability leaks** requiring targeted FY 2026 intervention.

---

## Key Diagnostic Findings

### 1. Delivery App Growth Creates a Margin Squeeze (25.6pp Gap vs. Dine-In)
| Channel | Completed Orders | Net Sales | CM % | CM / Order | Cancel Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **B2B & Online Subs** | 4,575 | Rp 3.49B | **54.0%** | **Rp 411,632** | 1.59% |
| **Dine-In / Takeaway** | 11,551 | Rp 1.33B | **63.3%** | Rp 73,034 | 1.43% |
| **Delivery App** | 5,815 | Rp 519.4M | **37.7%** | Rp 33,671 | **4.84%** |

- **78% of Delivery App orders** (`4,548 / 5,815`) used promo vouchers averaging **24.2% off**.
- Promo Delivery App orders dropped to **34.8% CM% (Rp 29,206 CM/order)** vs. **45.7% CM% (Rp 49,698 CM/order)** at full price — a **41% profit drop per order**.
- Delivery App cancellation rates (**4.84%**) and refund rates (**2.32%**) are **~3× higher** than Dine-In.

### 2. Surabaya (Tunjungan Corner) Is the Only Unprofitable Branch on an EBITDA Proxy Basis
| Branch | Orders | Net Sales | App Share | CM % | Est. EBITDA Proxy | EBITDA % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Canggu Roastery Lab (Bali)** | 4,043 | Rp 1.39B | 5.1% | **57.6%** | **+Rp 270.3M** | **+19.5%** |
| **Dago Heritage (Bandung)** | 4,541 | Rp 1.08B | 8.2% | 53.5% | **+Rp 208.2M** | **+19.2%** |
| **Senopati Flagship (Jaksel)** | 5,832 | Rp 1.38B | 10.1% | 55.1% | **+Rp 136.3M** | +9.9% |
| **Prawirotaman Brew (Yogyakarta)** | 3,286 | Rp 666.0M | 9.3% | 54.2% | **+Rp 108.7M** | +16.3% |
| **Tunjungan Corner (Surabaya)** | 4,239 | Rp 822.7M | **19.3%** | **51.4%** | **−Rp 32.9M** | **−4.0%** |

- **Tunjungan Corner** derives **19.3%** of Net Sales from Delivery Apps — nearly **2× Senopati** and **3.8× Bali** — compressing CM% to 51.4% and leaving it **Rp 32.9M short of covering Rp 456M annual opex**.
- **Senopati Flagship** leads order volume (`5,832`) but high flagship rent (`Rp 624M/yr`) keeps EBITDA% at 9.9%.

### 3. Retention Quality Diverges Sharply by Acquisition Channel (3.8× Gap at M3)
- **B2B & Online Subs**: M1 **85.8%** → M2 **75.8%** → M3 **69.8%** *(recurring high-LTV engine)*
- **Dine-In / Takeaway**: M1 **74.9%** → M2 **58.2%** → M3 **44.8%**
- **Delivery App**: M1 **52.2%** → M2 **30.4%** → M3 **18.5%** *(heavy voucher deal-hunter churn)*

### 4. RFM Concentration: Top 17% Drive 51% of Identified Revenue
- **Champions** (`668` customers, **17.4%**) generated **Rp 2.18B (50.8%)** of identified customer sales at 8.77 orders/yr and 17.5 days average recency.
- **At Risk** (`583` customers, **15.2%**) previously averaged 4.89 orders and represent **Rp 705.1M in historical Net Sales** (Rp 390.1M CM) — now dormant for an average of **193 days**.

### 5. Hero Products Are Anchored by Roasted Beans
- Top 5 gross-profit SKUs are all Roasted Beans led by **`BNS-005` House Blend Espresso 1kg** (**Rp 766.4M GP**, 55.3% GM) followed by **Kintamani Honey 250g** (Rp 272.0M GP) and **Gayo Highland 250g** (Rp 262.5M GP).

---

## Quantified FY 2026 Action Plan

1. **Delivery App Promo Guardrail (Target: +Rp 45M–65M CM/yr)**
   - Cap aggregator vouchers at 15% maximum (eliminate `FLASH35` and reduce `PAYDAY30`), and bundle pastry add-ons to protect basket contribution above Rp 40,000/order.
2. **Surabaya Turnaround Sprint (Target: Swing Tunjungan to +Rp 40M+ EBITDA)**
   - Shift Surabaya's mix from 19.3% App share toward `< 12%` via direct office-pantry B2B outreach and QR-order takeaway bundles (`CH-DINE` 63.3% CM%).
3. **At-Risk Customer Win-Back Campaign (Target: Recover 15% = ~Rp 58M CM)**
   - Launch a targeted Rp 25k/bean-bag reactivation offer exclusively for the **583 At-Risk customers** (not blanket discounts).
4. **Raise Loyalty Scan Rate (Data Governance Win)**
   - Currently `7,707 / 22,793` orders (**33.8%**) are `GUEST-ANON`. Introducing cashier QR prompts at `CH-DINE` lifts identifiable retention coverage above 80%.
