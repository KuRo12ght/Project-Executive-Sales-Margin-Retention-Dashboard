/* KopiNusa Roastery — Interactive Executive Dashboard Logic (Zero Dependencies) */
(function () {
  "use strict";

  const DATA = window.KOPINUSA_DATA;
  if (!DATA) {
    document.body.innerHTML = "<p style='padding:24px;font-family:sans-serif'>Data dasbor gagal dimuat. Jalankan <code>python3 -m src.etl_pipeline</code> terlebih dahulu.</p>";
    return;
  }

  // ---- State ----
  const state = {
    quarter: "ALL",
    branch: "ALL",
    channel: "ALL",
    promo: "ALL",
    cohortChannel: "ALL",
    dqSeverity: "ALL",
    category: "ALL",
    branchSort: { key: "ebitda", dir: "desc" },
    prodSort: { key: "gp", dir: "desc" },
    activeTab: "overview",
  };

  // ---- Formatting Helpers ----
  const fmtIDR = (n) => {
    const abs = Math.abs(n);
    const sign = n < 0 ? "-" : "";
    if (abs >= 1e9) return `${sign}Rp ${(abs / 1e9).toLocaleString("id-ID", {maximumFractionDigits: 2})} M`;
    if (abs >= 1e6) return `${sign}Rp ${(abs / 1e6).toLocaleString("id-ID", {maximumFractionDigits: 1})} jt`;
    if (abs >= 1e3) return `${sign}Rp ${Math.round(abs / 1e3).toLocaleString("id-ID")} rb`;
    return `${sign}Rp ${Math.round(abs).toLocaleString("id-ID")}`;
  };

  const fmtIDRFull = (n) => {
    const sign = n < 0 ? "-" : "";
    return `${sign}Rp ${Math.round(Math.abs(n)).toLocaleString("id-ID")}`;
  };

  const fmtNum = (n) => Math.round(n).toLocaleString("id-ID");
  const fmtPct = (n, d = 1) => `${(Number.isFinite(n) ? n : 0).toLocaleString("id-ID", {minimumFractionDigits: d, maximumFractionDigits: d})}%`;
  const safeDiv = (a, b) => (b > 0 ? a / b : 0);

  const monthNames = {
    "2025-01": "Jan", "2025-02": "Feb", "2025-03": "Mar", "2025-04": "Apr",
    "2025-05": "Mei", "2025-06": "Jun", "2025-07": "Jul", "2025-08": "Agu",
    "2025-09": "Sep", "2025-10": "Okt", "2025-11": "Nov", "2025-12": "Des",
  };

  const translations = {
    "Delivery App": "Aplikasi Pengantaran", "B2B & Online Subs": "B2B & Langganan Daring",
    "Dine-In / Takeaway": "Makan di Tempat / Bawa Pulang", "Dine-In": "Makan di Tempat",
    "Beverage": "Minuman", "Roasted Beans": "Biji Sangrai", "Bakery & Food": "Roti & Makanan",
    "RTD & Merch": "Minuman Siap Minum & Merchandise",
    "Champions": "Pelanggan Utama", "Loyal Customers": "Pelanggan Loyal", "At Risk": "Berisiko Berhenti",
    "New / Promising": "Baru / Potensial", "Needs Attention": "Perlu Perhatian", "Hibernating / Lost": "Tidak Aktif / Hilang",
    "QUARANTINE": "Karantina", "WARNING": "Peringatan", "INFO": "Info"
  };
  const displayName = (value) => translations[value] || value;
  const auditDescriptions = {
    MAP_GUEST_ANON: "ID pelanggan kosong atau tidak terhubung dipetakan ke GUEST-ANON dan dikecualikan dari kohort.",
    IMPUTED_UNIT_COGS: "HPP per unit yang kosong atau tidak valid diisi dari biaya pada data induk produk.",
    DEDUP_ITEM_ID: "Catatan dengan ID item pesanan duplikat dihapus.",
    DEDUP_ORDER_ID: "Baris ID pesanan duplikat dari pengambilan ulang POS dihapus.",
    INVALID_QTY_PRICE: "Item dengan jumlah atau harga nol, negatif, atau tidak valid dikarantina.",
    ORPHAN_ORDER_ID: "Item dengan ID pesanan yang hilang atau dikarantina ikut dikarantina.",
    DISCOUNT_GT_GROSS: "Item dengan diskon melebihi nilai kotor dikarantina.",
    INVALID_DATE: "Pesanan dengan tanggal yang tidak terbaca atau di luar rentang dikarantina.",
    UNKNOWN_BRANCH: "Pesanan dengan kode cabang yang tidak dikenal dikarantina.",
    EMPTY_ORDER_NO_ITEMS: "Pesanan tanpa item valid dikarantina.",
    STD_DATE_FORMAT: "Format tanggal diseragamkan menjadi YYYY-MM-DD.",
    STD_CHANNEL_ID: "Nama dan penulisan kanal disesuaikan dengan ID kanal baku.",
    STD_BRANCH_ID: "Spasi, huruf, dan tanda hubung pada ID cabang diseragamkan.",
    STD_LOYALTY_TIER: "Spasi dan kapitalisasi tingkat loyalitas diseragamkan."
  };

  const branchMap = Object.fromEntries(DATA.dimensions.branches.map((b) => [b.branch_id, b]));
  const channelMap = Object.fromEntries(DATA.dimensions.channels.map((c) => [c.channel_id, c]));

  const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // ---- Tooltip ----
  const tooltip = document.getElementById("chartTooltip");
  function showTip(evt, html) {
    tooltip.innerHTML = html;
    tooltip.classList.add("visible");
    tooltip.setAttribute("aria-hidden", "false");
    const pad = 14;
    let x = evt.clientX + pad;
    let y = evt.clientY - 12;
    const rect = tooltip.getBoundingClientRect();
    if (x + rect.width > window.innerWidth - 10) x = evt.clientX - rect.width - pad;
    if (y + rect.height > window.innerHeight - 10) y = window.innerHeight - rect.height - 10;
    if (y < 8) y = 8;
    x = Math.max(8, Math.min(x, window.innerWidth - rect.width - 8));
    tooltip.style.left = `${x}px`;
    tooltip.style.top = `${y}px`;
  }
  function hideTip() {
    tooltip.classList.remove("visible");
    tooltip.setAttribute("aria-hidden", "true");
  }

  function bindTooltips(container) {
    container.addEventListener("scroll", hideTip, { passive: true });
    container.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("mousemove", (e) => showTip(e, el.getAttribute("data-tip")));
      el.addEventListener("mouseleave", hideTip);
      el.addEventListener("pointerdown", (e) => {
        if (e.pointerType === "touch" || e.pointerType === "pen") showTip(e, el.getAttribute("data-tip"));
      });
    });
  }
  document.addEventListener("pointerdown", (event) => {
    if (!event.target.closest("[data-tip]")) hideTip();
  });
  window.addEventListener("scroll", hideTip, { passive: true });

  // ---- Filtering ----
  function getFilteredCube(overrides = {}) {
    const q = overrides.quarter !== undefined ? overrides.quarter : state.quarter;
    const b = overrides.branch !== undefined ? overrides.branch : state.branch;
    const c = overrides.channel !== undefined ? overrides.channel : state.channel;
    const p = overrides.promo !== undefined ? overrides.promo : state.promo;
    return DATA.monthly_cube.filter((r) => {
      if (q !== "ALL" && r.quarter !== q) return false;
      if (b !== "ALL" && r.branch_id !== b) return false;
      if (c !== "ALL" && r.channel_id !== c) return false;
      if (p !== "ALL" && String(r.is_promo) !== String(p)) return false;
      return true;
    });
  }

  function aggregateRows(rows) {
    const init = {
      total_orders: 0, completed_orders: 0, cancelled_orders: 0, refunded_orders: 0,
      units_sold: 0, gross_sales: 0, discount: 0, net_sales: 0, cogs: 0,
      gross_profit: 0, commission_fee: 0, payment_fee: 0, packaging_cost: 0, cm: 0,
    };
    for (const r of rows) {
      for (const k of Object.keys(init)) init[k] += r[k] || 0;
    }
    return init;
  }

  function opexScaleFactor() {
    return state.quarter === "ALL" ? 1 : 0.25;
  }

  function getScopedOpex() {
    const scale = opexScaleFactor();
    if (state.branch !== "ALL") {
      return (branchMap[state.branch]?.monthly_opex_idr || 0) * 12 * scale;
    }
    return DATA.dimensions.branches.reduce((acc, b) => acc + b.monthly_opex_idr * 12, 0) * scale;
  }

  // ---- Populate Filters ----
  function initFilters() {
    const brSel = document.getElementById("filterBranch");
    DATA.dimensions.branches.forEach((b) => {
      const opt = document.createElement("option");
      opt.value = b.branch_id;
      opt.textContent = `${b.branch_name} (${b.city})`;
      brSel.appendChild(opt);
    });

    const chSel = document.getElementById("filterChannel");
    DATA.dimensions.channels.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c.channel_id;
      opt.textContent = displayName(c.channel_name);
      chSel.appendChild(opt);
    });

    document.getElementById("filterQuarter").addEventListener("change", (e) => { state.quarter = e.target.value; renderAll(); });
    brSel.addEventListener("change", (e) => { state.branch = e.target.value; renderAll(); });
    chSel.addEventListener("change", (e) => { state.channel = e.target.value; renderAll(); });
    document.getElementById("filterPromo").addEventListener("change", (e) => { state.promo = e.target.value; renderAll(); });
    document.getElementById("filterCategory").addEventListener("change", (e) => { state.category = e.target.value; renderProducts(); });

    document.getElementById("btnResetFilters").addEventListener("click", () => {
      state.quarter = "ALL";
      state.branch = "ALL";
      state.channel = "ALL";
      state.promo = "ALL";
      document.getElementById("filterQuarter").value = "ALL";
      brSel.value = "ALL";
      chSel.value = "ALL";
      document.getElementById("filterPromo").value = "ALL";
      renderAll();
    });

    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("keydown", (event) => {
        const tabs = [...document.querySelectorAll(".tab-btn")];
        const index = tabs.indexOf(btn);
        const next = event.key === "ArrowRight" ? (index + 1) % tabs.length
          : event.key === "ArrowLeft" ? (index + tabs.length - 1) % tabs.length
          : event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : -1;
        if (next < 0) return;
        event.preventDefault();
        tabs[next].focus();
        tabs[next].click();
      });
      btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        state.activeTab = target;
        document.querySelectorAll(".tab-btn").forEach((b) => {
          b.classList.toggle("active", b === btn);
          b.setAttribute("aria-selected", b === btn ? "true" : "false");
        });
        document.querySelectorAll(".tab-panel").forEach((p) => {
          p.classList.toggle("active", p.id === `panel-${target}`);
        });
      });
    });

    // Cohort channel segmented toggle
    document.querySelectorAll("[data-cohort]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.cohortChannel = btn.dataset.cohort;
        document.querySelectorAll("[data-cohort]").forEach((b) => b.classList.toggle("active", b === btn));
        renderCohortHeatmap();
      });
    });

    // DQ severity toggle
    document.querySelectorAll("[data-dq]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.dqSeverity = btn.dataset.dq;
        document.querySelectorAll("[data-dq]").forEach((b) => b.classList.toggle("active", b === btn));
        renderDqTab();
      });
    });

    // Theme toggle
    const themeBtn = document.getElementById("btnTheme");
    themeBtn.addEventListener("click", () => {
      const html = document.documentElement;
      const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
      html.setAttribute("data-theme", next);
      themeBtn.textContent = next === "dark" ? "Mode Terang" : "Mode Gelap";
      renderAll();
    });

    // CSV Export
    document.getElementById("btnExportCsv").addEventListener("click", exportFilteredCsv);
  }

  function exportFilteredCsv() {
    const rows = getFilteredCube();
    if (!rows.length) return;
    const cols = ["month", "quarter", "branch_id", "channel_id", "is_promo", "completed_orders", "cancelled_orders", "refunded_orders", "gross_sales", "discount", "net_sales", "cogs", "gross_profit", "commission_fee", "payment_fee", "packaging_cost", "cm"];
    const lines = [cols.join(",")];
    rows.forEach((r) => lines.push(cols.map((c) => r[c]).join(",")));
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `kopinusa_${state.quarter}_${state.branch}_${state.channel}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  function updateSummaryText() {
    const q = state.quarter === "ALL" ? "2025" : `Triwulan ${state.quarter.slice(-1)} 2025`;
    const b = state.branch === "ALL" ? "5 Cabang" : branchMap[state.branch].branch_name;
    const c = state.channel === "ALL" ? "3 Kanal" : displayName(channelMap[state.channel].channel_name);
    const p = state.promo === "ALL" ? "" : state.promo === "0" ? " · Harga Normal" : " · Khusus Promo";
    document.getElementById("filterSummary").textContent = `Cakupan: ${q} · ${b} · ${c}${p}`;
  }

  // ---- TAB 1: EXECUTIVE OVERVIEW ----
  function renderOverview() {
    const rows = getFilteredCube();
    const tot = aggregateRows(rows);
    const gmPct = safeDiv(tot.gross_profit, tot.net_sales) * 100;
    const cmPct = safeDiv(tot.cm, tot.net_sales) * 100;
    const discPct = safeDiv(tot.discount, tot.gross_sales) * 100;
    const aov = safeDiv(tot.net_sales, tot.completed_orders);
    const opex = getScopedOpex();
    const ebitda = tot.cm - opex;
    const ebitdaPct = safeDiv(ebitda, tot.net_sales) * 100;
    const showOpex = state.channel === "ALL" && state.promo === "ALL";

    const kpiHtml = `
      <div class="kpi-card">
        <span class="kpi-label">Penjualan Bersih</span>
        <span class="kpi-value">${fmtIDR(tot.net_sales)}</span>
        <span class="kpi-foot">Kotor ${fmtIDR(tot.gross_sales)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Margin Kotor</span>
        <span class="kpi-value">${fmtPct(gmPct)}</span>
        <span class="kpi-foot">Laba kotor ${fmtIDR(tot.gross_profit)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Margin Kontribusi</span>
        <span class="kpi-value">${fmtPct(cmPct)}</span>
        <span class="kpi-foot">
          <span>${fmtIDR(tot.cm)}</span>
          <span class="pill ${cmPct >= 53 ? "pill-good" : cmPct >= 45 ? "pill-warn" : "pill-bad"}">${cmPct >= 53 ? "Sehat" : cmPct >= 45 ? "Sedang" : "Tergerus"}</span>
        </span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">${showOpex ? "Estimasi EBITDA Cabang" : "Margin per Pesanan"}</span>
        <span class="kpi-value">${showOpex ? fmtIDR(ebitda) : fmtIDR(safeDiv(tot.cm, tot.completed_orders))}</span>
        <span class="kpi-foot">${showOpex ? `${fmtPct(ebitdaPct)} setelah biaya operasional ${fmtIDR(opex)}` : `Biaya operasional tidak tersedia untuk filter ini`}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Pesanan Selesai</span>
        <span class="kpi-value">${fmtNum(tot.completed_orders)}</span>
        <span class="kpi-foot">${fmtNum(tot.units_sold)} unit terjual</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Rata-rata Nilai Pesanan</span>
        <span class="kpi-value">${fmtIDR(aov)}</span>
        <span class="kpi-foot">Porsi diskon <span class="pill ${discPct <= 5 ? "pill-good" : discPct <= 10 ? "pill-warn" : "pill-bad"}">${fmtPct(discPct)}</span></span>
      </div>
    `;
    document.getElementById("overviewKpis").innerHTML = kpiHtml;

    renderMonthlyTrendChart(rows);
    renderOverviewInsights(rows, tot);
    renderOverviewChannelMix();
    renderOrderHealthChart(tot);
  }

  function renderMonthlyTrendChart(rows) {
    const el = document.getElementById("chartMonthlyTrend");
    const byMonth = {};
    for (const m of DATA.dimensions.months) {
      if (state.quarter !== "ALL") {
        const qNum = Math.ceil(parseInt(m.slice(5), 10) / 3);
        if (`2025-Q${qNum}` !== state.quarter) continue;
      }
      byMonth[m] = { month: m, net_sales: 0, cm: 0, orders: 0 };
    }
    for (const r of rows) {
      if (!byMonth[r.month]) continue;
      byMonth[r.month].net_sales += r.net_sales;
      byMonth[r.month].cm += r.cm;
      byMonth[r.month].orders += r.completed_orders;
    }
    const series = Object.values(byMonth);
    if (!series.length) {
      el.innerHTML = `<div class="empty-state">Tidak ada data untuk filter ini.</div>`;
      return;
    }

    const W = 720, H = 290;
    const pad = { top: 24, right: 48, bottom: 34, left: 60 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const maxVal = Math.max(1, ...series.map((d) => d.net_sales)) * 1.12;
    const step = cw / series.length;
    const barW = Math.min(24, step * 0.34);

    const yBar = (v) => pad.top + ch - (v / maxVal) * ch;
    const yPct = (p) => pad.top + ch - (Math.min(80, Math.max(0, p)) / 80) * ch;

    const cEspresso = cssVar("--espresso");
    const cForest = cssVar("--forest");
    const cCrema = cssVar("--crema");
    const cBorder = cssVar("--border");
    const cMuted = cssVar("--ink-muted");

    let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Penjualan Bersih dan Margin Kontribusi Bulanan">`;
    // Grid lines
    for (let i = 0; i <= 4; i++) {
      const val = (maxVal / 4) * i;
      const y = yBar(val);
      svg += `<line x1="${pad.left}" y1="${y}" x2="${W - pad.right}" y2="${y}" stroke="${cBorder}" stroke-dasharray="${i === 0 ? "" : "3,3"}" />`;
      svg += `<text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="${cMuted}">${fmtIDR(val).replace("Rp ", "")}</text>`;
      svg += `<text x="${W - pad.right + 8}" y="${y + 4}" text-anchor="start" font-size="11" fill="${cMuted}">${i * 20}%</text>`;
    }

    // Bars + line coords
    const pts = [];
    series.forEach((d, i) => {
      const cx = pad.left + i * step + step / 2;
      const nsY = yBar(d.net_sales);
      const cmY = yBar(d.cm);
      const cmPct = safeDiv(d.cm, d.net_sales) * 100;
      const tip = `<strong>${monthNames[d.month]} 2025</strong><br/>Penjualan Bersih: ${fmtIDRFull(d.net_sales)}<br/>CM: ${fmtIDRFull(d.cm)} (${fmtPct(cmPct)})<br/>Pesanan: ${fmtNum(d.orders)}`;

      svg += `<rect x="${cx - barW - 1}" y="${nsY}" width="${barW}" height="${Math.max(0, pad.top + ch - nsY)}" rx="3" fill="${cEspresso}" opacity="0.9" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      svg += `<rect x="${cx + 1}" y="${cmY}" width="${barW}" height="${Math.max(0, pad.top + ch - cmY)}" rx="3" fill="${cForest}" opacity="0.92" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      svg += `<text x="${cx}" y="${H - 12}" text-anchor="middle" font-size="11" fill="${cMuted}">${monthNames[d.month]}</text>`;
      pts.push({ cx, cy: yPct(cmPct), tip });
    });

    if (pts.length > 1) {
      const poly = pts.map((p) => `${p.cx},${p.cy}`).join(" ");
      svg += `<polyline points="${poly}" fill="none" stroke="${cCrema}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`;
    }
    pts.forEach((p) => {
      svg += `<circle cx="${p.cx}" cy="${p.cy}" r="4" fill="${cCrema}" stroke="${cssVar("--surface")}" stroke-width="1.5" data-tip="${p.tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
    });

    svg += `</svg>`;
    el.innerHTML = svg;
    bindTooltips(el);
  }

  function renderOverviewInsights(rows, tot) {
    const el = document.getElementById("overviewInsights");
    const byMonth = {};
    rows.forEach((r) => { byMonth[r.month] = (byMonth[r.month] || 0) + r.net_sales; });
    const sortedM = Object.entries(byMonth).sort((a, b) => b[1] - a[1]);
    const peakM = sortedM[0];

    const byCh = {};
    getFilteredCube({ channel: "ALL" }).forEach((r) => {
      if (!byCh[r.channel_id]) byCh[r.channel_id] = { ns: 0, cm: 0, disc: 0, gs: 0 };
      byCh[r.channel_id].ns += r.net_sales;
      byCh[r.channel_id].cm += r.cm;
      byCh[r.channel_id].disc += r.discount;
      byCh[r.channel_id].gs += r.gross_sales;
    });
    const appCm = byCh["CH-APP"] ? safeDiv(byCh["CH-APP"].cm, byCh["CH-APP"].ns) * 100 : null;
    const dineCm = byCh["CH-DINE"] ? safeDiv(byCh["CH-DINE"].cm, byCh["CH-DINE"].ns) * 100 : null;
    const b2bShare = byCh["CH-B2B"] ? safeDiv(byCh["CH-B2B"].ns, Object.values(byCh).reduce((a, x) => a + x.ns, 0)) * 100 : 0;

    let atRiskCnt = 0;
    let atRiskRev = 0;
    DATA.rfm_cube.forEach((r) => {
      if (r.rfm_segment !== "At Risk") return;
      if (state.branch !== "ALL" && r.branch_id !== state.branch) return;
      if (state.channel !== "ALL" && r.channel_id !== state.channel) return;
      atRiskCnt += r.customer_count;
      atRiskRev += r.total_net_sales;
    });

    const b2bRet = DATA.retention_summary.find((r) => r.channel_id === "CH-B2B")?.m3_pct ?? 0;
    const appRet = DATA.retention_summary.find((r) => r.channel_id === "CH-APP")?.m3_pct ?? 0;

    const items = [
      {
        tag: "Puncak Penjualan",
        color: "var(--espresso)",
        text: peakM ? `Penjualan bersih tertinggi tercatat pada <strong>${monthNames[peakM[0]]} 2025</strong>, sebesar <strong>${fmtIDR(peakM[1])}</strong>. Total biaya variabel selama periode ini mencapai <strong>${fmtIDR(tot.commission_fee + tot.payment_fee + tot.packaging_cost)}</strong>.` : "Belum ada data puncak penjualan.",
      },
      {
        tag: "Selisih Margin",
        color: "var(--cherry)",
        text: appCm !== null && dineCm !== null ? `Margin kontribusi aplikasi pengantaran sebesar <strong>${fmtPct(appCm)}</strong>, sedangkan makan di tempat <strong>${fmtPct(dineCm)}</strong>. Selisihnya <strong>${fmtPct(dineCm - appCm)}</strong>, dipengaruhi komisi agregator dan diskon voucher.` : `Margin kontribusi saat ini <strong>${fmtPct(safeDiv(tot.cm, tot.net_sales) * 100)}</strong> dengan tingkat diskon <strong>${fmtPct(safeDiv(tot.discount, tot.gross_sales) * 100)}</strong>.`,
      },
      {
        tag: "Kontribusi B2B",
        color: "var(--forest)",
        text: `B2B dan langganan daring menyumbang <strong>${fmtPct(b2bShare)}</strong> dari penjualan bersih pada cakupan ini. Retensi M3 tahunan B2B sebesar <strong>${fmtPct(b2bRet)}</strong> dan aplikasi pengantaran <strong>${fmtPct(appRet)}</strong>.`,
      },
      {
        tag: "Prioritas Tindakan",
        color: "var(--crema)",
        text: `Batasi diskon aplikasi pengantaran di atas 25%, dorong penggunaan QR loyalitas di cabang dengan porsi aplikasi tinggi, dan tawarkan program kembali berbelanja kepada <strong>${fmtNum(atRiskCnt)} pelanggan berisiko berhenti</strong> (riwayat penjualan <strong>${fmtIDR(atRiskRev)}</strong>).`,
      },
    ];
    el.innerHTML = items.map((it) => `
      <li class="insight-item">
        <span class="insight-tag" style="color:${it.color}">${it.tag}</span>
        ${it.text}
      </li>
    `).join("");
  }

  function renderOverviewChannelMix() {
    const el = document.getElementById("overviewChannelMix");
    const rows = getFilteredCube({ channel: "ALL" });
    const tot = aggregateRows(rows);
    const colors = { "CH-B2B": "var(--forest)", "CH-DINE": "var(--espresso)", "CH-APP": "var(--crema)" };

    const items = DATA.dimensions.channels.map((ch) => {
      const sub = aggregateRows(rows.filter((r) => r.channel_id === ch.channel_id));
      return {
        id: ch.channel_id,
        name: displayName(ch.channel_name),
        nsShare: safeDiv(sub.net_sales, tot.net_sales) * 100,
        cmShare: safeDiv(sub.cm, tot.cm) * 100,
        cmPct: safeDiv(sub.cm, sub.net_sales) * 100,
        ns: sub.net_sales,
      };
    });

    el.innerHTML = items.map((it) => `
      <div class="hbar-row">
        <div class="hbar-meta">
          <span class="hbar-name">${it.name} <span class="pill pill-neutral" style="margin-left:4px">CM ${fmtPct(it.cmPct)}</span></span>
          <span class="hbar-val">Penjualan ${fmtPct(it.nsShare)} · Margin ${fmtPct(it.cmShare)}</span>
        </div>
        <div class="hbar-track" title="Net Sales Share">
          <div class="hbar-fill" style="width:${Math.max(1, it.nsShare)}%; background:${colors[it.id]}"></div>
        </div>
        <div class="hbar-track" style="height:6px; opacity:0.65" title="Contribution Margin Share">
          <div class="hbar-fill" style="width:${Math.max(1, it.cmShare)}%; background:${colors[it.id]}"></div>
        </div>
      </div>
    `).join("");
  }

  function renderOrderHealthChart(tot) {
    const el = document.getElementById("overviewOrderHealth");
    const all = Math.max(1, tot.total_orders);
    const segments = [
      { label: "Selesai", val: tot.completed_orders, pct: safeDiv(tot.completed_orders, all) * 100, color: cssVar("--forest") },
      { label: "Dibatalkan", val: tot.cancelled_orders, pct: safeDiv(tot.cancelled_orders, all) * 100, color: cssVar("--cherry") },
      { label: "Dikembalikan", val: tot.refunded_orders, pct: safeDiv(tot.refunded_orders, all) * 100, color: cssVar("--crema") },
    ];

    let html = `<div style="margin-bottom:14px">
      <div style="display:flex;height:20px;border-radius:8px;overflow:hidden;gap:2px;background:var(--surface-hover)">`;
    segments.forEach((s) => {
      if (s.val <= 0) return;
      html += `<div style="width:${Math.max(1.2, s.pct)}%;background:${s.color}" data-tip="<strong>${s.label}</strong>: ${fmtNum(s.val)} pesanan (${fmtPct(s.pct, 2)})"></div>`;
    });
    html += `</div></div><div class="hbar-list">`;
    segments.forEach((s) => {
      html += `<div class="hbar-meta" style="padding:6px 0;border-bottom:1px solid var(--border)">
        <span style="display:flex;align-items:center;gap:8px"><span class="legend-dot" style="background:${s.color}"></span><strong>${s.label}</strong></span>
        <span class="hbar-val">${fmtNum(s.val)} pesanan (${fmtPct(s.pct, 2)})</span>
      </div>`;
    });
    html += `</div>`;
    html += `<div style="margin-top:12px;font-size:12px;color:var(--ink-muted)">
      Total Diskon: <strong style="color:var(--ink)">${fmtIDRFull(tot.discount)}</strong> (${fmtPct(safeDiv(tot.discount, tot.gross_sales) * 100)} dari Penjualan Kotor) · Total Biaya Variabel: <strong style="color:var(--ink)">${fmtIDRFull(tot.commission_fee + tot.payment_fee + tot.packaging_cost)}</strong>
    </div>`;
    el.innerHTML = html;
    bindTooltips(el);
  }

  // ---- TAB 2: MARGIN & CHANNELS ----
  function renderMarginTab() {
    const rows = getFilteredCube();
    const tot = aggregateRows(rows);
    const kpiHtml = `
      <div class="kpi-card">
        <span class="kpi-label">Penjualan Kotor → Bersih</span>
        <span class="kpi-value">${fmtIDR(tot.net_sales)}</span>
        <span class="kpi-foot">Diskon: −${fmtIDR(tot.discount)} (${fmtPct(safeDiv(tot.discount, tot.gross_sales) * 100)})</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">HPP (% Penjualan Bersih)</span>
        <span class="kpi-value">${fmtIDR(tot.cogs)}</span>
        <span class="kpi-foot">${fmtPct(safeDiv(tot.cogs, tot.net_sales) * 100)} dari Penjualan Bersih</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Biaya Platform &amp; Pembayaran</span>
        <span class="kpi-value">${fmtIDR(tot.commission_fee + tot.payment_fee)}</span>
        <span class="kpi-foot">Komisi ${fmtIDR(tot.commission_fee)} · Pembayaran ${fmtIDR(tot.payment_fee)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Kemasan &amp; Total Margin Kontribusi</span>
        <span class="kpi-value">${fmtIDR(tot.cm)}</span>
        <span class="kpi-foot">Kemasan −${fmtIDR(tot.packaging_cost)} · CM ${fmtPct(safeDiv(tot.cm, tot.net_sales) * 100)}</span>
      </div>
    `;
    document.getElementById("marginKpis").innerHTML = kpiHtml;

    renderWaterfallChart(tot);
    renderChannelScorecard();
    renderPromoImpactChart();
  }

  function renderWaterfallChart(tot) {
    const el = document.getElementById("chartWaterfall");
    const steps = [
      { label: "Penjualan Kotor", val: tot.gross_sales, type: "total", start: 0, end: tot.gross_sales },
      { label: "Diskon", val: -tot.discount, type: "neg", start: tot.gross_sales, end: tot.net_sales },
      { label: "Penjualan Bersih", val: tot.net_sales, type: "subtotal", start: 0, end: tot.net_sales },
      { label: "HPP", val: -tot.cogs, type: "neg", start: tot.net_sales, end: tot.gross_profit },
      { label: "Laba Kotor", val: tot.gross_profit, type: "subtotal", start: 0, end: tot.gross_profit },
      { label: "Komisi Aplikasi", val: -tot.commission_fee, type: "neg", start: tot.gross_profit, end: tot.gross_profit - tot.commission_fee },
      { label: "Biaya Bayar", val: -tot.payment_fee, type: "neg", start: tot.gross_profit - tot.commission_fee, end: tot.gross_profit - tot.commission_fee - tot.payment_fee },
      { label: "Kemasan", val: -tot.packaging_cost, type: "neg", start: tot.gross_profit - tot.commission_fee - tot.payment_fee, end: tot.cm },
      { label: "Margin Kontribusi", val: tot.cm, type: "profit", start: 0, end: tot.cm },
    ];

    const W = 980, H = 300;
    const pad = { top: 28, right: 20, bottom: 42, left: 66 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const maxVal = Math.max(1, tot.gross_sales) * 1.1;
    const y = (v) => pad.top + ch - (Math.max(0, v) / maxVal) * ch;
    const stepW = cw / steps.length;
    const barW = Math.min(68, stepW * 0.66);

    const cEsp = cssVar("--espresso");
    const cFor = cssVar("--forest");
    const cChe = cssVar("--cherry");
    const cBor = cssVar("--border");
    const cMut = cssVar("--ink-muted");
    const cInk = cssVar("--ink");

    let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Rincian Penjualan hingga Margin Kontribusi">`;
    for (let i = 0; i <= 4; i++) {
      const val = (maxVal / 4) * i;
      const ly = y(val);
      svg += `<line x1="${pad.left}" y1="${ly}" x2="${W - pad.right}" y2="${ly}" stroke="${cBor}" stroke-dasharray="${i === 0 ? "" : "3,3"}" />`;
      svg += `<text x="${pad.left - 8}" y="${ly + 4}" text-anchor="end" font-size="11" fill="${cMut}">${fmtIDR(val).replace("Rp ", "")}</text>`;
    }

    steps.forEach((s, i) => {
      const x = pad.left + i * stepW + (stepW - barW) / 2;
      const topY = y(Math.max(s.start, s.end));
      const botY = y(Math.min(s.start, s.end));
      const h = Math.max(2, botY - topY);
      const fill = s.type === "profit" ? cFor : s.type === "neg" ? cChe : cEsp;
      const pctOfNs = safeDiv(Math.abs(s.val), tot.net_sales) * 100;
      const tip = `<strong>${s.label}</strong><br/>${fmtIDRFull(s.val)}<br/>${fmtPct(pctOfNs)} dari Penjualan Bersih`;

      svg += `<rect x="${x}" y="${topY}" width="${barW}" height="${h}" rx="4" fill="${fill}" opacity="${s.type === "subtotal" ? "0.78" : "0.94"}" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      if (i < steps.length - 1) {
        const nextX = pad.left + (i + 1) * stepW + (stepW - barW) / 2;
        const connY = y(s.end);
        svg += `<line x1="${x + barW}" y1="${connY}" x2="${nextX}" y2="${connY}" stroke="${cMut}" stroke-dasharray="2,3" stroke-width="1"/>`;
      }
      svg += `<text x="${x + barW / 2}" y="${topY - 7}" text-anchor="middle" font-size="11" font-weight="600" fill="${cInk}">${s.val < 0 ? "−" : ""}${fmtIDR(Math.abs(s.val)).replace("Rp ", "")}</text>`;
      const shortLabel = { "Penjualan Kotor": "Kotor", "Penjualan Bersih": "Bersih", "Komisi Aplikasi": "Komisi", "Margin Kontribusi": "Margin" }[s.label] || s.label;
      svg += `<text x="${x + barW / 2}" y="${H - 16}" text-anchor="middle" font-size="11" fill="${cMut}">${shortLabel}</text>`;
    });

    svg += `</svg>`;
    el.innerHTML = svg;
    bindTooltips(el);
  }

  function renderChannelScorecard() {
    const el = document.getElementById("tableChannelScorecard");
    const rows = getFilteredCube({ channel: "ALL" });
    const data = DATA.dimensions.channels.map((ch) => {
      const sub = aggregateRows(rows.filter((r) => r.channel_id === ch.channel_id));
      return {
        name: displayName(ch.channel_name),
        orders: sub.completed_orders,
        netSales: sub.net_sales,
        discPct: safeDiv(sub.discount, sub.gross_sales) * 100,
        cmPct: safeDiv(sub.cm, sub.net_sales) * 100,
        cmOrder: safeDiv(sub.cm, sub.completed_orders),
        cancelPct: safeDiv(sub.cancelled_orders, sub.total_orders) * 100,
      };
    });

    el.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Kanal</th>
            <th class="num">Pesanan</th>
            <th class="num">Penjualan Bersih</th>
            <th class="num">Diskon %</th>
            <th class="num">CM %</th>
            <th class="num">Margin / Pesanan</th>
            <th class="num">Batal %</th>
          </tr>
        </thead>
        <tbody>
          ${data.map((d) => `
            <tr>
              <td><strong>${d.name}</strong></td>
              <td class="num">${fmtNum(d.orders)}</td>
              <td class="num">${fmtIDR(d.netSales)}</td>
              <td class="num">${fmtPct(d.discPct)}</td>
              <td class="num"><span class="pill ${d.cmPct >= 55 ? "pill-good" : d.cmPct >= 45 ? "pill-warn" : "pill-bad"}">${fmtPct(d.cmPct)}</span></td>
              <td class="num">${fmtIDR(d.cmOrder)}</td>
              <td class="num">${fmtPct(d.cancelPct, 2)}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  function renderPromoImpactChart() {
    const el = document.getElementById("chartPromoImpact");
    const rows = getFilteredCube({ channel: "ALL", promo: "ALL" });
    const channels = DATA.dimensions.channels.map((ch) => {
      const full = aggregateRows(rows.filter((r) => r.channel_id === ch.channel_id && r.is_promo === 0));
      const promo = aggregateRows(rows.filter((r) => r.channel_id === ch.channel_id && r.is_promo === 1));
      return {
        name: { "CH-APP": "Pengantaran", "CH-B2B": "B2B", "CH-DINE": "Makan di Tempat" }[ch.channel_id] || displayName(ch.channel_name),
        fullCmPct: safeDiv(full.cm, full.net_sales) * 100,
        promoCmPct: safeDiv(promo.cm, promo.net_sales) * 100,
        fullOrder: safeDiv(full.cm, full.completed_orders),
        promoOrder: safeDiv(promo.cm, promo.completed_orders),
        promoShare: safeDiv(promo.completed_orders, full.completed_orders + promo.completed_orders) * 100,
      };
    });

    const W = 520, H = 228;
    const pad = { top: 26, right: 16, bottom: 38, left: 42 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const maxP = 80;
    const y = (p) => pad.top + ch - (Math.min(maxP, Math.max(0, p)) / maxP) * ch;
    const groupW = cw / channels.length;
    const barW = 34;

    const cFor = cssVar("--forest");
    const cCre = cssVar("--crema");
    const cBor = cssVar("--border");
    const cMut = cssVar("--ink-muted");
    const cInk = cssVar("--ink");

    let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Persentase Margin Kontribusi Promo dan Harga Normal">`;
    for (let i = 0; i <= 4; i++) {
      const p = i * 20;
      const ly = y(p);
      svg += `<line x1="${pad.left}" y1="${ly}" x2="${W - pad.right}" y2="${ly}" stroke="${cBor}" stroke-dasharray="${i === 0 ? "" : "3,3"}"/>`;
      svg += `<text x="${pad.left - 6}" y="${ly + 4}" text-anchor="end" font-size="11" fill="${cMut}">${p}%</text>`;
    }

    channels.forEach((d, i) => {
      const cx = pad.left + i * groupW + groupW / 2;
      const fy = y(d.fullCmPct);
      const py = y(d.promoCmPct);
      const fTip = `<strong>${d.name} · Harga Normal</strong><br/>CM%: ${fmtPct(d.fullCmPct)}<br/>Margin/Pesanan: ${fmtIDRFull(d.fullOrder)}`;
      const pTip = `<strong>${d.name} · Promo (${fmtPct(d.promoShare)} pesanan)</strong><br/>CM%: ${fmtPct(d.promoCmPct)}<br/>Margin/Pesanan: ${fmtIDRFull(d.promoOrder)}`;

      svg += `<rect x="${cx - barW - 3}" y="${fy}" width="${barW}" height="${Math.max(2, pad.top + ch - fy)}" rx="3" fill="${cFor}" data-tip="${fTip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      svg += `<text x="${cx - barW / 2 - 3}" y="${fy - 5}" text-anchor="middle" font-size="11" font-weight="600" fill="${cInk}">${fmtPct(d.fullCmPct, 0)}</text>`;

      svg += `<rect x="${cx + 3}" y="${py}" width="${barW}" height="${Math.max(2, pad.top + ch - py)}" rx="3" fill="${cCre}" data-tip="${pTip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      svg += `<text x="${cx + barW / 2 + 3}" y="${py - 5}" text-anchor="middle" font-size="11" font-weight="600" fill="${cInk}">${fmtPct(d.promoCmPct, 0)}</text>`;

      svg += `<text x="${cx}" y="${H - 18}" text-anchor="middle" font-size="11" font-weight="600" fill="${cMut}">${d.name}</text>`;
      svg += `<text x="${cx}" y="${H - 4}" text-anchor="middle" font-size="10" fill="${cMut}">${fmtPct(d.promoShare, 0)} promo</text>`;
    });

    svg += `</svg>`;
    el.innerHTML = `<div class="legend-row" style="margin-bottom:8px">
      <span class="legend-item"><span class="legend-dot" style="background:var(--forest)"></span>Harga Normal</span>
      <span class="legend-item"><span class="legend-dot" style="background:var(--crema)"></span>Promo / Diskon</span>
    </div>` + svg;
    bindTooltips(el);
  }

  // ---- TAB 3: BRANCH PERFORMANCE ----
  function getBranchMetrics() {
    const rows = getFilteredCube({ branch: "ALL" });
    const scale = opexScaleFactor();
    return DATA.dimensions.branches.map((b) => {
      const bRows = rows.filter((r) => r.branch_id === b.branch_id);
      const tot = aggregateRows(bRows);
      const appSales = bRows.filter((r) => r.channel_id === "CH-APP").reduce((a, r) => a + r.net_sales, 0);
      const opex = b.monthly_opex_idr * 12 * scale;
      const ebitda = tot.cm - opex;
      return {
        branch_id: b.branch_id,
        name: b.branch_name,
        city: b.city,
        orders: tot.completed_orders,
        netSales: tot.net_sales,
        appShare: safeDiv(appSales, tot.net_sales) * 100,
        gmPct: safeDiv(tot.gross_profit, tot.net_sales) * 100,
        cm: tot.cm,
        cmPct: safeDiv(tot.cm, tot.net_sales) * 100,
        opex,
        ebitda,
        ebitdaPct: safeDiv(ebitda, tot.net_sales) * 100,
      };
    });
  }

  function renderBranchesTab() {
    const data = getBranchMetrics();
    renderBranchEbitdaChart(data);
    renderHourlyChart();
    renderBranchTable(data);
  }

  function renderBranchEbitdaChart(data) {
    const el = document.getElementById("chartBranchEbitda");
    const sorted = [...data].sort((a, b) => b.ebitda - a.ebitda);
    const maxVal = Math.max(1, ...sorted.map((d) => Math.max(d.cm, d.opex))) * 1.15;

    const W = 680, H = 290;
    const pad = { top: 24, right: 16, bottom: 48, left: 60 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const zeroY = pad.top + ch * 0.85;
    const scaleY = (v) => zeroY - (v / maxVal) * (ch * 0.82);

    const cFor = cssVar("--forest");
    const cCre = cssVar("--crema");
    const cBlu = cssVar("--slate-blue");
    const cChe = cssVar("--cherry");
    const cBor = cssVar("--border");
    const cMut = cssVar("--ink-muted");

    let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Margin Kontribusi, Biaya Operasional, dan Estimasi EBITDA Cabang">`;
    for (let i = 0; i <= 4; i++) {
      const val = (maxVal / 4) * i;
      const ly = scaleY(val);
      svg += `<line x1="${pad.left}" y1="${ly}" x2="${W - pad.right}" y2="${ly}" stroke="${cBor}" stroke-dasharray="${i === 0 ? "" : "3,3"}"/>`;
      svg += `<text x="${pad.left - 8}" y="${ly + 4}" text-anchor="end" font-size="11" fill="${cMut}">${fmtIDR(val).replace("Rp ", "")}</text>`;
    }

    const gw = cw / sorted.length;
    const bw = 20;
    sorted.forEach((d, i) => {
      const cx = pad.left + i * gw + gw / 2;
      const cmY = scaleY(d.cm);
      const opY = scaleY(d.opex);
      const ebY = scaleY(Math.max(0, d.ebitda));
      const ebH = d.ebitda >= 0 ? zeroY - ebY : scaleY(d.ebitda) - zeroY;
      const ebTop = d.ebitda >= 0 ? ebY : zeroY;
      const tip = `<strong>${d.name} (${d.city})</strong><br/>CM: ${fmtIDRFull(d.cm)} (${fmtPct(d.cmPct)})<br/>Biaya Operasional: ${fmtIDRFull(d.opex)}<br/>Estimasi EBITDA: ${fmtIDRFull(d.ebitda)} (${fmtPct(d.ebitdaPct)})<br/>Porsi Aplikasi: ${fmtPct(d.appShare)}`;

      svg += `<rect x="${cx - bw * 1.55}" y="${cmY}" width="${bw}" height="${Math.max(1, zeroY - cmY)}" rx="3" fill="${cFor}" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      svg += `<rect x="${cx - bw * 0.5}" y="${opY}" width="${bw}" height="${Math.max(1, zeroY - opY)}" rx="3" fill="${cCre}" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      svg += `<rect x="${cx + bw * 0.55}" y="${ebTop}" width="${bw}" height="${Math.max(3, Math.abs(ebH))}" rx="3" fill="${d.ebitda >= 0 ? cBlu : cChe}" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;

      svg += `<text x="${cx}" y="${H - 22}" text-anchor="middle" font-size="11" font-weight="600" fill="${cMut}">${d.city.replace("Jakarta Selatan", "Jaksel")}</text>`;
      svg += `<text x="${cx}" y="${H - 8}" text-anchor="middle" font-size="10" fill="${d.ebitda >= 0 ? cFor : cChe}">${fmtIDR(d.ebitda)}</text>`;
    });

    svg += `<line x1="${pad.left}" y1="${zeroY}" x2="${W - pad.right}" y2="${zeroY}" stroke="${cMut}" stroke-width="1"/>`;
    svg += `</svg>`;
    el.innerHTML = svg;
    bindTooltips(el);
  }

  function renderHourlyChart() {
    const el = document.getElementById("chartHourlyProfile");
    const byHour = {};
    DATA.hourly_profile.forEach((r) => {
      if (state.branch !== "ALL" && r.branch_id !== state.branch) return;
      if (state.channel !== "ALL" && r.channel_id !== state.channel) return;
      byHour[r.order_hour] = (byHour[r.order_hour] || 0) + r.orders;
    });
    const hours = Object.keys(byHour).map(Number).sort((a, b) => a - b);
    if (!hours.length) {
      el.innerHTML = `<div class="empty-state">Tidak ada data per jam untuk filter ini.</div>`;
      return;
    }
    const maxO = Math.max(1, ...hours.map((h) => byHour[h])) * 1.15;
    const W = 440, H = 260;
    const pad = { top: 20, right: 12, bottom: 32, left: 42 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const step = cw / hours.length;
    const bw = Math.min(20, step * 0.68);
    const cEsp = cssVar("--espresso");
    const cCre = cssVar("--crema");
    const cBor = cssVar("--border");
    const cMut = cssVar("--ink-muted");

    let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Pola Pesanan per Jam">`;
    for (let i = 0; i <= 3; i++) {
      const v = (maxO / 3) * i;
      const ly = pad.top + ch - (v / maxO) * ch;
      svg += `<line x1="${pad.left}" y1="${ly}" x2="${W - pad.right}" y2="${ly}" stroke="${cBor}" stroke-dasharray="${i === 0 ? "" : "3,3"}"/>`;
      svg += `<text x="${pad.left - 6}" y="${ly + 4}" text-anchor="end" font-size="10.5" fill="${cMut}">${Math.round(v)}</text>`;
    }

    const peakVal = Math.max(...hours.map((h) => byHour[h]));
    hours.forEach((h, i) => {
      const v = byHour[h];
      const cx = pad.left + i * step + step / 2;
      const barH = (v / maxO) * ch;
      const y = pad.top + ch - barH;
      const tip = `<strong>${String(h).padStart(2, "0")}:00 WIB</strong><br/>Pesanan Selesai: ${fmtNum(v)}`;
      svg += `<rect x="${cx - bw / 2}" y="${y}" width="${bw}" height="${barH}" rx="3" fill="${v === peakVal ? cCre : cEsp}" opacity="0.9" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      if (i % 2 === 0 || hours.length <= 8) {
        svg += `<text x="${cx}" y="${H - 12}" text-anchor="middle" font-size="10.5" fill="${cMut}">${String(h).padStart(2, "0")}</text>`;
      }
    });
    svg += `</svg>`;
    el.innerHTML = svg;
    bindTooltips(el);
  }

  function renderBranchTable(data) {
    const el = document.getElementById("tableBranchScorecard");
    const { key, dir } = state.branchSort;
    const sorted = [...data].sort((a, b) => (a[key] - b[key]) * (dir === "asc" ? 1 : -1));
    const arrow = (k) => (key === k ? (dir === "asc" ? " ▲" : " ▼") : "");

    el.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Cabang</th>
            <th>Kota</th>
            <th class="num sortable" data-bsort="orders">Pesanan${arrow("orders")}</th>
            <th class="num sortable" data-bsort="netSales">Penjualan Bersih${arrow("netSales")}</th>
            <th class="num sortable" data-bsort="appShare">Porsi Aplikasi${arrow("appShare")}</th>
            <th class="num sortable" data-bsort="gmPct">Margin Kotor %${arrow("gmPct")}</th>
            <th class="num sortable" data-bsort="cmPct">CM %${arrow("cmPct")}</th>
            <th class="num sortable" data-bsort="opex">Biaya Operasional${arrow("opex")}</th>
            <th class="num sortable" data-bsort="ebitda">Estimasi EBITDA${arrow("ebitda")}</th>
          </tr>
        </thead>
        <tbody>
          ${sorted.map((d) => `
            <tr>
              <td><strong>${d.name}</strong></td>
              <td>${d.city}</td>
              <td class="num">${fmtNum(d.orders)}</td>
              <td class="num">${fmtIDR(d.netSales)}</td>
              <td class="num"><span class="pill ${d.appShare >= 15 ? "pill-bad" : d.appShare >= 10 ? "pill-warn" : "pill-good"}">${fmtPct(d.appShare)}</span></td>
              <td class="num">${fmtPct(d.gmPct)}</td>
              <td class="num">${fmtPct(d.cmPct)}</td>
              <td class="num">${fmtIDR(d.opex)}</td>
              <td class="num"><strong><span class="pill ${d.ebitda >= 0 ? "pill-good" : "pill-bad"}">${fmtIDR(d.ebitda)} (${fmtPct(d.ebitdaPct)})</span></strong></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;

    el.querySelectorAll("[data-bsort]").forEach((th) => {
      th.tabIndex = 0;
      th.setAttribute("aria-sort", th.dataset.bsort === key ? (dir === "asc" ? "ascending" : "descending") : "none");
      th.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); th.click(); }
      });
      th.addEventListener("click", () => {
        const k = th.dataset.bsort;
        if (state.branchSort.key === k) state.branchSort.dir = state.branchSort.dir === "desc" ? "asc" : "desc";
        else state.branchSort = { key: k, dir: "desc" };
        renderBranchTable(data);
      });
    });
  }

  // ---- TAB 4: RETENTION & COHORTS ----
  function renderRetentionTab() {
    const rs = DATA.retention_summary;
    const byId = Object.fromEntries(rs.map((r) => [r.channel_id, r]));
    const totAcq = rs.reduce((a, r) => a + r.acquired, 0);

    document.getElementById("retentionKpis").innerHTML = `
      <div class="kpi-card">
        <span class="kpi-label">Retensi B2B M3</span>
        <span class="kpi-value" style="color:var(--forest)">${fmtPct(byId["CH-B2B"].m3_pct)}</span>
        <span class="kpi-foot">${fmtNum(byId["CH-B2B"].acquired)} pelanggan · M1 ${fmtPct(byId["CH-B2B"].m1_pct)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Retensi Makan di Tempat M3</span>
        <span class="kpi-value">${fmtPct(byId["CH-DINE"].m3_pct)}</span>
        <span class="kpi-foot">${fmtNum(byId["CH-DINE"].acquired)} pelanggan · M1 ${fmtPct(byId["CH-DINE"].m1_pct)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Retensi Aplikasi Pengantaran M3</span>
        <span class="kpi-value" style="color:var(--cherry)">${fmtPct(byId["CH-APP"].m3_pct)}</span>
        <span class="kpi-foot">${fmtNum(byId["CH-APP"].acquired)} pelanggan · M1 ${fmtPct(byId["CH-APP"].m1_pct)}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Pelanggan Kohort Teridentifikasi</span>
        <span class="kpi-value">${fmtNum(totAcq)}</span>
        <span class="kpi-foot">M0 selesai · Tanpa GUEST-ANON</span>
      </div>
    `;

    renderCohortHeatmap();
    renderRetentionCurve();

    document.getElementById("tableRetentionSummary").innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Kanal Akuisisi</th>
            <th class="num">Pelanggan Baru (M0)</th>
            <th class="num">Retensi M1</th>
            <th class="num">Retensi M2</th>
            <th class="num">Retensi M3</th>
            <th class="num">Retensi M6</th>
            <th>Penilaian</th>
          </tr>
        </thead>
        <tbody>
          ${rs.map((r) => `
            <tr>
              <td><strong>${displayName(r.channel_name)}</strong></td>
              <td class="num">${fmtNum(r.acquired)}</td>
              <td class="num">${fmtPct(r.m1_pct)}</td>
              <td class="num">${fmtPct(r.m2_pct)}</td>
              <td class="num"><span class="pill ${r.m3_pct >= 60 ? "pill-good" : r.m3_pct >= 35 ? "pill-warn" : "pill-bad"}">${fmtPct(r.m3_pct)}</span></td>
              <td class="num">${r.m6_pct !== null ? fmtPct(r.m6_pct) : "—"}</td>
              <td>${r.channel_id === "CH-B2B" ? "Pelanggan rutin bernilai tinggi" : r.channel_id === "CH-DINE" ? "Pembelian ulang yang baik" : "Retensi rendah · bergantung pada promo"}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  function renderCohortHeatmap() {
    const el = document.getElementById("cohortHeatmapWrap");
    const rows = DATA.cohorts[state.cohortChannel] || [];
    const matrix = {};
    const sizes = {};
    rows.forEach((r) => {
      if (!matrix[r.cohort_month]) matrix[r.cohort_month] = {};
      matrix[r.cohort_month][r.month_index] = r;
      sizes[r.cohort_month] = r.cohort_size;
    });
    const months = Object.keys(matrix).sort();
    const maxIdx = Math.min(11, Math.max(0, ...rows.map((r) => r.month_index)));
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";

    const cellColor = (pct) => {
      const a = Math.max(0.10, Math.min(0.95, pct / 100));
      if (isDark) {
        return { bg: `rgba(73, 179, 150, ${a.toFixed(2)})`, fg: pct >= 55 ? "#0f1714" : "#f3ede6" };
      }
      return { bg: `rgba(27, 107, 87, ${(a * 0.92).toFixed(2)})`, fg: pct >= 52 ? "#ffffff" : "#1e1814" };
    };

    let html = `<table class="cohort-table"><thead><tr><th class="row-head">Kohort</th><th>Jumlah</th>`;
    for (let m = 0; m <= maxIdx; m++) html += `<th>M${m}</th>`;
    html += `</tr></thead><tbody>`;

    months.forEach((cm) => {
      html += `<tr><th class="row-head">${monthNames[cm]} '25</th><td style="text-align:center;color:var(--ink-muted)">${sizes[cm]}</td>`;
      for (let m = 0; m <= maxIdx; m++) {
        const cell = matrix[cm][m];
        if (!cell) {
          html += `<td class="cohort-empty"></td>`;
        } else {
          const { bg, fg } = cellColor(cell.retention_pct);
          const tip = `<strong>Kohort ${cm} · M${m}</strong><br/>Aktif: ${cell.active_customers} / ${cell.cohort_size}<br/>Retensi: ${fmtPct(cell.retention_pct)}<br/>Penjualan: ${fmtIDR(cell.cohort_net_sales)}`;
          html += `<td class="cohort-cell" style="background:${bg};color:${fg}" data-tip="${tip.replace(/"/g, "&quot;")}">${Math.round(cell.retention_pct)}%</td>`;
        }
      }
      html += `</tr>`;
    });
    html += `</tbody></table>`;
    el.innerHTML = html;
    bindTooltips(el);
  }

  function renderRetentionCurve() {
    const el = document.getElementById("chartRetentionCurve");
    const byId = Object.fromEntries(DATA.retention_summary.map((r) => [r.channel_id, r]));
    const ptsDef = [
      { key: "CH-B2B", label: "B2B", color: cssVar("--forest") },
      { key: "CH-DINE", label: "Makan di Tempat", color: cssVar("--espresso") },
      { key: "CH-APP", label: "Aplikasi Pengantaran", color: cssVar("--crema") },
    ];
    const xs = [
      { idx: 0, lbl: "M0", field: null },
      { idx: 1, lbl: "M1", field: "m1_pct" },
      { idx: 2, lbl: "M2", field: "m2_pct" },
      { idx: 3, lbl: "M3", field: "m3_pct" },
      { idx: 6, lbl: "M6", field: "m6_pct" },
    ];

    const W = 420, H = 290;
    const pad = { top: 22, right: 20, bottom: 34, left: 42 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const xPos = (i) => pad.left + (xs[i].idx / 6) * cw;
    const yPos = (p) => pad.top + ch - (Math.min(100, Math.max(0, p)) / 100) * ch;

    const cBor = cssVar("--border");
    const cMut = cssVar("--ink-muted");
    let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Kurva Retensi per Kanal Akuisisi">`;
    for (let i = 0; i <= 5; i++) {
      const p = i * 20;
      const ly = yPos(p);
      svg += `<line x1="${pad.left}" y1="${ly}" x2="${W - pad.right}" y2="${ly}" stroke="${cBor}" stroke-dasharray="${i === 0 ? "" : "3,3"}"/>`;
      svg += `<text x="${pad.left - 6}" y="${ly + 4}" text-anchor="end" font-size="11" fill="${cMut}">${p}%</text>`;
    }
    xs.forEach((x, i) => {
      svg += `<text x="${xPos(i)}" y="${H - 12}" text-anchor="middle" font-size="11" fill="${cMut}">${x.lbl}</text>`;
    });

    ptsDef.forEach((s) => {
      const row = byId[s.key];
      const coords = [];
      xs.forEach((x, i) => {
        const val = x.field === null ? 100 : row[x.field];
        if (val !== null && val !== undefined) coords.push({ x: xPos(i), y: yPos(val), val, lbl: x.lbl });
      });
      if (coords.length > 1) {
        svg += `<polyline points="${coords.map((c) => `${c.x},${c.y}`).join(" ")}" fill="none" stroke="${s.color}" stroke-width="2.6" stroke-linejoin="round"/>`;
      }
      coords.forEach((c) => {
        const tip = `<strong>${s.label} · ${c.lbl}</strong><br/>Retensi: ${fmtPct(c.val)}`;
        svg += `<circle cx="${c.x}" cy="${c.y}" r="4.2" fill="${s.color}" stroke="${cssVar("--surface")}" stroke-width="1.5" data-tip="${tip.replace(/"/g, "&quot;")}" style="cursor:pointer"/>`;
      });
    });

    svg += `</svg>`;
    el.innerHTML = svg;
    bindTooltips(el);
  }

  // ---- TAB 5: PRODUCTS & RFM ----
  function renderProducts() {
    const filtered = DATA.product_cube.filter((r) => {
      if (state.branch !== "ALL" && r.branch_id !== state.branch) return false;
      if (state.channel !== "ALL" && r.channel_id !== state.channel) return false;
      return true;
    });

    // Category aggregation
    const catMap = {};
    let totalGp = 0;
    filtered.forEach((r) => {
      if (!catMap[r.category]) catMap[r.category] = { category: r.category, net: 0, gp: 0, units: 0 };
      catMap[r.category].net += r.net_sales;
      catMap[r.category].gp += r.gross_profit;
      catMap[r.category].units += r.units;
      totalGp += r.gross_profit;
    });
    const catColors = { "Roasted Beans": "var(--forest)", Beverage: "var(--espresso)", "Bakery & Food": "var(--crema)", "RTD & Merch": "var(--slate-blue)" };
    const cats = Object.values(catMap).sort((a, b) => b.gp - a.gp);
    document.getElementById("categoryMixBars").innerHTML = cats.map((c) => {
      const share = safeDiv(c.gp, totalGp) * 100;
      const gm = safeDiv(c.gp, c.net) * 100;
      return `
        <div class="hbar-row">
          <div class="hbar-meta">
            <span class="hbar-name">${displayName(c.category)} <span class="pill pill-neutral" style="margin-left:4px">GM ${fmtPct(gm)}</span></span>
            <span class="hbar-val">${fmtIDR(c.gp)} (${fmtPct(share)})</span>
          </div>
          <div class="hbar-track">
            <div class="hbar-fill" style="width:${Math.max(1, share)}%;background:${catColors[c.category] || "var(--espresso)"}"></div>
          </div>
        </div>
      `;
    }).join("") || `<div class="empty-state">Tidak ada penjualan produk untuk filter ini.</div>`;

    // SKU table aggregation
    const skuMap = {};
    filtered.forEach((r) => {
      if (state.category !== "ALL" && r.category !== state.category) return;
      if (!skuMap[r.sku]) skuMap[r.sku] = { sku: r.sku, product_name: r.product_name, category: r.category, is_hero: r.is_hero, units: 0, gross: 0, disc: 0, net: 0, gp: 0 };
      skuMap[r.sku].units += r.units;
      skuMap[r.sku].gross += r.gross_sales;
      skuMap[r.sku].disc += r.discount;
      skuMap[r.sku].net += r.net_sales;
      skuMap[r.sku].gp += r.gross_profit;
    });
    const skuRows = Object.values(skuMap).map((s) => ({
      ...s,
      discPct: safeDiv(s.disc, s.gross) * 100,
      gmPct: safeDiv(s.gp, s.net) * 100,
    }));

    const { key, dir } = state.prodSort;
    skuRows.sort((a, b) => (a[key] - b[key]) * (dir === "asc" ? 1 : -1));
    const arrow = (k) => (key === k ? (dir === "asc" ? " ▲" : " ▼") : "");

    const wrap = document.getElementById("tableProducts");
    wrap.innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>SKU</th>
            <th>Produk</th>
            <th>Kategori</th>
            <th class="num sortable" data-psort="units">Unit${arrow("units")}</th>
            <th class="num sortable" data-psort="net">Penjualan Bersih${arrow("net")}</th>
            <th class="num sortable" data-psort="discPct">Diskon %${arrow("discPct")}</th>
            <th class="num sortable" data-psort="gp">Laba Kotor${arrow("gp")}</th>
            <th class="num sortable" data-psort="gmPct">Margin Kotor %${arrow("gmPct")}</th>
          </tr>
        </thead>
        <tbody>
          ${skuRows.map((s) => `
            <tr>
              <td><code>${s.sku}</code></td>
              <td><strong>${s.product_name}</strong>${s.is_hero ? ` <span class="pill pill-info">Hero</span>` : ""}</td>
              <td>${displayName(s.category)}</td>
              <td class="num">${fmtNum(s.units)}</td>
              <td class="num">${fmtIDR(s.net)}</td>
              <td class="num">${fmtPct(s.discPct)}</td>
              <td class="num"><strong>${fmtIDR(s.gp)}</strong></td>
              <td class="num"><span class="pill ${s.gmPct >= 62 ? "pill-good" : s.gmPct >= 52 ? "pill-warn" : "pill-neutral"}">${fmtPct(s.gmPct)}</span></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
    wrap.querySelectorAll("[data-psort]").forEach((th) => {
      th.tabIndex = 0;
      th.setAttribute("aria-sort", th.dataset.psort === key ? (dir === "asc" ? "ascending" : "descending") : "none");
      th.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); th.click(); }
      });
      th.addEventListener("click", () => {
        const k = th.dataset.psort;
        if (state.prodSort.key === k) state.prodSort.dir = state.prodSort.dir === "desc" ? "asc" : "desc";
        else state.prodSort = { key: k, dir: "desc" };
        renderProducts();
      });
    });

    renderRfmChart();
  }

  function renderRfmChart() {
    const el = document.getElementById("chartRfmSegments");
    const order = ["Champions", "Loyal Customers", "At Risk", "New / Promising", "Needs Attention", "Hibernating / Lost"];
    const segColors = {
      Champions: cssVar("--forest"),
      "Loyal Customers": cssVar("--slate-blue"),
      "At Risk": cssVar("--cherry"),
      "New / Promising": cssVar("--espresso"),
      "Needs Attention": cssVar("--crema"),
      "Hibernating / Lost": cssVar("--ink-subtle"),
    };
    const agg = {};
    let totCust = 0, totRev = 0;
    DATA.rfm_cube.forEach((r) => {
      if (state.branch !== "ALL" && r.branch_id !== state.branch) return;
      if (state.channel !== "ALL" && r.channel_id !== state.channel) return;
      if (!agg[r.rfm_segment]) agg[r.rfm_segment] = { count: 0, rev: 0, cm: 0 };
      agg[r.rfm_segment].count += r.customer_count;
      agg[r.rfm_segment].rev += r.total_net_sales;
      agg[r.rfm_segment].cm += r.total_cm;
      totCust += r.customer_count;
      totRev += r.total_net_sales;
    });

    el.innerHTML = `<div class="hbar-list">${order.map((seg) => {
      const d = agg[seg] || { count: 0, rev: 0, cm: 0 };
      const cShare = safeDiv(d.count, totCust) * 100;
      const rShare = safeDiv(d.rev, totRev) * 100;
      return `
        <div class="hbar-row" data-tip="<strong>${displayName(seg)}</strong><br/>${fmtNum(d.count)} pelanggan (${fmtPct(cShare)})<br/>Penjualan: ${fmtIDRFull(d.rev)} (${fmtPct(rShare)})<br/>Margin Kontribusi Kumulatif: ${fmtIDRFull(d.cm)}">
          <div class="hbar-meta">
            <span class="hbar-name">${displayName(seg)}</span>
            <span class="hbar-val">${fmtNum(d.count)} (${fmtPct(cShare)}) · Pendapatan ${fmtPct(rShare)}</span>
          </div>
          <div class="hbar-track" style="height:8px">
            <div class="hbar-fill" style="width:${Math.max(0.5, rShare)}%;background:${segColors[seg]}"></div>
          </div>
        </div>
      `;
    }).join("")}</div>`;
    bindTooltips(el);
  }

  // ---- TAB 6: DATA QUALITY ----
  function renderDqTab() {
    const s = DATA.dq.summary;
    const orderPass = safeDiv(s.loaded_orders, s.raw_orders) * 100;
    const itemPass = safeDiv(s.loaded_items, s.raw_items) * 100;

    document.getElementById("dqFunnel").innerHTML = `
      <div class="funnel-step">
        <div class="step-num">1 · Data Mentah</div>
        <div class="step-val">${fmtNum(s.raw_orders)}</div>
        <div class="step-desc">Pesanan (+ ${fmtNum(s.raw_items)} baris item)</div>
      </div>
      <div class="funnel-step">
        <div class="step-num">2 · Dikarantina</div>
        <div class="step-val" style="color:var(--cherry)">${fmtNum(s.quarantined_orders + s.quarantined_items)}</div>
        <div class="step-desc">${fmtNum(s.quarantined_orders)} pesanan · ${fmtNum(s.quarantined_items)} item</div>
      </div>
      <div class="funnel-step">
        <div class="step-num">3 · Masuk Gudang Data</div>
        <div class="step-val" style="color:var(--forest)">${fmtNum(s.loaded_orders)}</div>
        <div class="step-desc">${fmtPct(orderPass, 2)} pesanan · ${fmtPct(itemPass, 2)} item valid</div>
      </div>
      <div class="funnel-step">
        <div class="step-num">4 · Pesanan Aktif</div>
        <div class="step-val">${fmtNum(s.completed_orders)}</div>
        <div class="step-desc">Pesanan selesai (tanpa batal/pengembalian)</div>
      </div>
    `;

    const idPct = safeDiv(s.identified_orders, s.loaded_orders) * 100;
    const guestPct = 100 - idPct;
    document.getElementById("dqGuestCoverage").innerHTML = `
      <div style="display:flex;height:22px;border-radius:8px;overflow:hidden;gap:2px;margin-bottom:12px">
        <div style="width:${idPct}%;background:var(--forest)" title="Identified"></div>
        <div style="width:${guestPct}%;background:var(--crema)" title="GUEST-ANON"></div>
      </div>
      <div class="hbar-list">
        <div class="hbar-meta"><span><strong>Pelanggan Teridentifikasi</strong> (Memenuhi syarat kohort)</span><span class="hbar-val">${fmtNum(s.identified_orders)} pesanan (${fmtPct(idPct)})</span></div>
        <div class="hbar-meta"><span><strong>GUEST-ANON</strong> (Pelanggan tanpa identitas)</span><span class="hbar-val">${fmtNum(s.guest_orders)} pesanan (${fmtPct(guestPct)})</span></div>
      </div>
      <p style="font-size:12px;color:var(--ink-muted);margin:12px 0 0">Peluang: tingkatkan pemindaian QR loyalitas di kasir dari sekitar 66% menjadi 85% atau lebih untuk memperluas pemantauan retensi di Bandung dan Yogyakarta.</p>
    `;

    const sevTotals = { QUARANTINE: 0, WARNING: 0, INFO: 0 };
    DATA.dq.logs.forEach((l) => { sevTotals[l.severity] = (sevTotals[l.severity] || 0) + l.record_count; });
    const sevMax = Math.max(1, ...Object.values(sevTotals));
    const sevColors = { QUARANTINE: "var(--cherry)", WARNING: "var(--crema)", INFO: "var(--slate-blue)" };
    document.getElementById("dqSeveritySummary").innerHTML = ["QUARANTINE", "WARNING", "INFO"].map((sev) => `
      <div class="hbar-row">
        <div class="hbar-meta">
          <span class="hbar-name">${displayName(sev)}</span>
          <span class="hbar-val">${fmtNum(sevTotals[sev])} kejadian</span>
        </div>
        <div class="hbar-track">
          <div class="hbar-fill" style="width:${Math.max(2, (sevTotals[sev] / sevMax) * 100)}%;background:${sevColors[sev]}"></div>
        </div>
      </div>
    `).join("");

    const filteredLogs = state.dqSeverity === "ALL" ? DATA.dq.logs : DATA.dq.logs.filter((l) => l.severity === state.dqSeverity);
    const pillClass = (sev) => (sev === "QUARANTINE" ? "pill-bad" : sev === "WARNING" ? "pill-warn" : "pill-info");
    document.getElementById("tableDqLog").innerHTML = `
      <table class="data-table">
        <thead>
          <tr>
            <th>Keparahan</th>
            <th>Entitas</th>
            <th>Kode Aturan</th>
            <th class="num">Catatan</th>
            <th>Deskripsi</th>
          </tr>
        </thead>
        <tbody>
          ${filteredLogs.map((l) => `
            <tr>
              <td><span class="pill ${pillClass(l.severity)}">${displayName(l.severity)}</span></td>
              <td><code>${l.entity_name}</code></td>
              <td><code>${l.rule_code}</code></td>
              <td class="num"><strong>${fmtNum(l.record_count)}</strong></td>
              <td>${auditDescriptions[l.rule_code] || l.description}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  function renderAll() {
    updateSummaryText();
    renderOverview();
    renderMarginTab();
    renderBranchesTab();
    renderRetentionTab();
    renderProducts();
    renderDqTab();
  }

  initFilters();
  renderAll();
})();
