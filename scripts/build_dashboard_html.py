"""
build_dashboard_html.py
-----------------------
Author: Eka Putra

Generates a self-contained offline interactive HTML BI dashboard:
  dashboard/index.html

Zero external CDN dependencies — embeds verified SQLite query outputs from
exports/dashboard_data.json with interactive SVG charts, module filtering,
tab navigation, and searchable IncidentRCA explorer.
"""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_JSON = BASE_DIR / "exports" / "dashboard_data.json"
OUT_HTML = BASE_DIR / "dashboard" / "index.html"

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Digital Goods Reconciliation &amp; Performance Dashboard — Eka Putra</title>
<style>
  :root {
    --navy: #0f172a;
    --navy-2: #1e293b;
    --blue: #1d4ed8;
    --blue-soft: #dbeafe;
    --teal: #0d9488;
    --amber: #d97706;
    --amber-soft: #fef3c7;
    --red: #dc2626;
    --red-soft: #fee2e2;
    --green: #16a34a;
    --green-soft: #dcfce7;
    --purple: #7c3aed;
    --bg: #f1f5f9;
    --card: #ffffff;
    --border: #e2e8f0;
    --text: #0f172a;
    --muted: #64748b;
    --radius: 12px;
    --shadow: 0 1px 3px rgba(15, 23, 42, .06), 0 4px 14px rgba(15, 23, 42, .04);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.45;
  }
  header {
    background: linear-gradient(125deg, var(--navy) 0%, #1e3a8a 100%);
    color: #fff;
    padding: 22px 28px 18px;
    box-shadow: 0 4px 16px rgba(15, 23, 42, .18);
  }
  .hdr-top {
    max-width: 1360px;
    margin: 0 auto;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
  }
  .brand h1 { font-size: 20px; font-weight: 700; letter-spacing: -.01em; }
  .brand p { font-size: 12.5px; color: #cbd5e1; margin-top: 3px; }
  .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
  .chip-label { font-size: 11px; text-transform: uppercase; letter-spacing: .06em; color: #94a3b8; }
  select, input[type="search"] {
    background: rgba(255,255,255,.12);
    border: 1px solid rgba(255,255,255,.25);
    color: #fff;
    padding: 7px 12px;
    border-radius: 8px;
    font-size: 13px;
    outline: none;
  }
  select option { color: var(--text); background: #fff; }
  .badge-author {
    background: rgba(255,255,255,.14);
    border: 1px solid rgba(255,255,255,.22);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 12px;
    color: #e2e8f0;
  }
  nav.tabs {
    max-width: 1360px;
    margin: 16px auto -18px;
    display: flex;
    gap: 6px;
    overflow-x: auto;
  }
  .tab-btn {
    border: none;
    background: rgba(255,255,255,.10);
    color: #cbd5e1;
    padding: 9px 16px;
    border-radius: 9px 9px 0 0;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    transition: all .15s ease;
  }
  .tab-btn:hover { background: rgba(255,255,255,.2); color: #fff; }
  .tab-btn.active { background: var(--bg); color: var(--navy); }
  main { max-width: 1360px; margin: 28px auto 40px; padding: 0 24px; }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 14px;
    margin-bottom: 20px;
  }
  .kpi {
    background: var(--card);
    border: 1px solid var(--border);
    border-top: 3px solid var(--blue);
    border-radius: var(--radius);
    padding: 15px 16px;
    box-shadow: var(--shadow);
  }
  .kpi.teal { border-top-color: var(--teal); }
  .kpi.red { border-top-color: var(--red); }
  .kpi.amber { border-top-color: var(--amber); }
  .kpi.green { border-top-color: var(--green); }
  .kpi.purple { border-top-color: var(--purple); }
  .kpi-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
  .kpi-val { font-size: 24px; font-weight: 800; margin: 5px 0 3px; color: var(--navy); letter-spacing: -.02em; }
  .kpi-sub { font-size: 11.5px; color: var(--muted); }
  .pill {
    display: inline-block;
    font-size: 10.5px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    white-space: nowrap;
  }
  .pill-green { background: var(--green-soft); color: #166534; }
  .pill-amber { background: var(--amber-soft); color: #92400e; }
  .pill-red { background: var(--red-soft); color: #991b1b; }
  .pill-blue { background: var(--blue-soft); color: #1e3a8a; }
  .pill-slate { background: #e2e8f0; color: #334155; }
  .panel-grid-2 { display: grid; grid-template-columns: 1.55fr 1fr; gap: 16px; margin-bottom: 18px; }
  .panel-grid-equal { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px; }
  @media (max-width: 980px) { .panel-grid-2, .panel-grid-equal { grid-template-columns: 1fr; } }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 20px;
    box-shadow: var(--shadow);
    margin-bottom: 16px;
  }
  .card-hdr { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 8px; margin-bottom: 12px; }
  .card h2 { font-size: 15px; font-weight: 700; color: var(--navy); }
  .card .hint { font-size: 11.5px; color: var(--muted); }
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th { background: #f8fafc; color: var(--navy-2); font-weight: 700; text-align: left; padding: 9px 10px; border-bottom: 2px solid var(--border); white-space: nowrap; }
  td { padding: 8px 10px; border-bottom: 1px solid #f1f5f9; vertical-align: top; }
  tr:hover td { background: #f8fafc; }
  .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11.5px; }
  .chart-box { position: relative; width: 100%; }
  svg.chart { width: 100%; height: auto; display: block; overflow: visible; }
  .tab-panel { display: none; }
  .tab-panel.active { display: block; }
  .alert-banner {
    background: #fef2f2;
    border: 1px solid #fecaca;
    border-left: 4px solid var(--red);
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 16px;
    font-size: 13px;
    color: #7f1d1d;
  }
  .rca-toolbar { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; align-items: center; }
  .rca-toolbar input[type="search"] { background: #fff; color: var(--text); border: 1px solid var(--border); min-width: 290px; }
  .rca-toolbar select { background: #fff; color: var(--text); border: 1px solid var(--border); }
  #tooltip {
    position: fixed; pointer-events: none; background: rgba(15, 23, 42, .94); color: #fff;
    padding: 8px 11px; border-radius: 8px; font-size: 12px; line-height: 1.4;
    box-shadow: 0 8px 24px rgba(0,0,0,.22); opacity: 0; transition: opacity .1s ease; z-index: 9999; max-width: 270px;
  }
  .legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 11.5px; color: var(--muted); margin-top: 8px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
  footer {
    max-width: 1360px; margin: 0 auto 30px; padding: 0 24px; font-size: 12px; color: var(--muted);
    display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px;
  }
</style>
</head>
<body>
<header>
  <div class="hdr-top">
    <div class="brand">
      <h1>Digital Goods Transaction Monitoring, Reconciliation &amp; RCA</h1>
      <p>ReconPortal &bull; 54,432 Synthetic Transactions (1 Okt – 29 Nov 2026) &bull; MasterCore vs PartnerAgg</p>
    </div>
    <div class="controls">
      <span class="chip-label">Filter Module</span>
      <select id="moduleFilter" aria-label="Filter Module">
        <option value="ALL">All Modules (3)</option>
        <option value="TelcoAggA">TelcoAggA — Prepaid &amp; Data</option>
        <option value="TelcoDirectB">TelcoDirectB — Postpaid &amp; Data</option>
        <option value="VoucherHubC">VoucherHubC — PLN / E-Wallet / Game</option>
      </select>
      <span class="badge-author">Analyst: <strong>Eka Putra</strong></span>
    </div>
  </div>
  <nav class="tabs" role="tablist">
    <button class="tab-btn active" data-tab="overview">1. Executive Overview</button>
    <button class="tab-btn" data-tab="health">2. Transaction Health &amp; SKU</button>
    <button class="tab-btn" data-tab="qc">3. QC &amp; Reconciliation Audit</button>
    <button class="tab-btn" data-tab="rca">4. IncidentRCA &amp; LogActivity</button>
  </nav>
</header>

<main>
  <section class="kpi-grid" id="kpiStrip"></section>

  <!-- TAB 1 -->
  <section id="tab-overview" class="tab-panel active">
    <div class="panel-grid-2">
      <div class="card">
        <div class="card-hdr">
          <h2>Daily Success Rate Trend vs Target SLA (97.0%)</h2>
          <span class="hint">Hover titik grafik untuk detail GatewayLog harian</span>
        </div>
        <div class="chart-box" id="dailySrChart"></div>
        <div class="legend">
          <span><i class="dot" style="background:#1d4ed8"></i>Success Rate (%)</span>
          <span><i class="dot" style="background:#dc2626"></i>Target SLA 97.0%</span>
          <span><i class="dot" style="background:#d97706"></i>Incident Day</span>
        </div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <h2>Channel Mix (Volume Share)</h2>
          <span class="hint">Distribusi 60 hari</span>
        </div>
        <div class="chart-box" id="channelDonut"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2>Module Performance Scorecard (GatewayLog + SummaryRecon + SummaryData)</h2>
        <span class="hint">Kontras performa transaksi vs kebersihan rekonsiliasi</span>
      </div>
      <div class="table-wrap" id="moduleTable"></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2>Daily Transaction Volume &amp; Failed Spikes</h2>
        <span class="hint">Kenaikan volume payday (1–2 &amp; 25–27) dan akhir pekan</span>
      </div>
      <div class="chart-box" id="dailyVolChart"></div>
    </div>
  </section>

  <!-- TAB 2 -->
  <section id="tab-health" class="tab-panel">
    <div class="panel-grid-equal">
      <div class="card">
        <div class="card-hdr">
          <h2>Hourly Failure Rate (00:00 – 23:00)</h2>
          <span class="hint">Peak band 18:00–21:00 memicu RC 68 Timeout &amp; RC 51 Stock-Out</span>
        </div>
        <div class="chart-box" id="hourlyChart"></div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <h2>INC-009 Recovery: VoucherHubC Stock-Out</h2>
          <span class="hint">PLN_TOKEN &amp; GAME_VOUCHER (16–21 Nov)</span>
        </div>
        <div class="chart-box" id="recoveryChart"></div>
        <div class="table-wrap" id="recoveryTable" style="margin-top:10px"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2>Product &amp; SKU Availability Monitor (RefFeature — 18 SKUs)</h2>
        <span class="hint">Diurutkan dari Stock-Out Rate (RC 51) tertinggi</span>
      </div>
      <div class="table-wrap" id="productTable"></div>
    </div>
  </section>

  <!-- TAB 3 -->
  <section id="tab-qc" class="tab-panel">
    <div class="alert-banner" id="dupAlert"></div>
    <div class="panel-grid-equal">
      <div class="card">
        <div class="card-hdr">
          <h2>SummaryRecon Balance Breakdown</h2>
          <span class="hint">QtyTxnMatch vs UnmatchCore vs UnmatchPartner</span>
        </div>
        <div class="chart-box" id="reconBarChart"></div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <h2>Pending Aging Buckets (GatewayLog)</h2>
          <span class="hint">Target penyelesaian &lt; 24 jam</span>
        </div>
        <div class="chart-box" id="agingChart"></div>
      </div>
    </div>

    <div class="panel-grid-equal">
      <div class="card">
        <div class="card-hdr">
          <h2>Fee Discrepancy Audit (MasterCoreMatch vs PartnerAggMatch)</h2>
          <span class="hint">Deteksi otomatis NULL / 0 fee (INC-002)</span>
        </div>
        <div class="table-wrap" id="feeTable"></div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <h2>Dirty Format Quarantine (PartnerAgg)</h2>
          <span class="hint">12 SequenceNumber non-numerik + 2 trailer NULL (INC-003)</span>
        </div>
        <div class="table-wrap" id="dirtyTable"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2>Control-Total Check (SummaryData): Truncation vs Extraction Gap vs Reload</h2>
        <span class="hint">Membedakan file mitra terpotong dari GetCoreHist timeout</span>
      </div>
      <div class="table-wrap" id="controlTable"></div>
    </div>
  </section>

  <!-- TAB 4 -->
  <section id="tab-rca" class="tab-panel">
    <div class="card">
      <div class="card-hdr">
        <h2>Incident Financial Exposure (IDR)</h2>
        <span class="hint">10 insiden terurut dari eksposur terbesar</span>
      </div>
      <div class="chart-box" id="incidentChart"></div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2>IncidentRCA Registry</h2>
        <span class="hint">Cari gejala, akar masalah, atau filter berdasarkan OwnerTeam</span>
      </div>
      <div class="rca-toolbar">
        <input type="search" id="rcaSearch" placeholder="Cari kategori, gejala, root cause..." />
        <select id="ownerFilter" aria-label="Filter OwnerTeam">
          <option value="ALL">All Owner Teams</option>
          <option value="PARTNER">PARTNER</option>
          <option value="PRODUCT_ENG">PRODUCT_ENG</option>
          <option value="DATA_QC">DATA_QC</option>
          <option value="OPERATIONS">OPERATIONS</option>
        </select>
      </div>
      <div class="table-wrap" id="incidentTable"></div>
    </div>

    <div class="panel-grid-equal">
      <div class="card">
        <div class="card-hdr">
          <h2>Loose-Join + NetworkSwitchReport Verification</h2>
          <span class="hint">Bukti sisi mana yang korup pada INC-001 &amp; INC-008</span>
        </div>
        <div class="table-wrap" id="looseJoinTable"></div>
      </div>
      <div class="card">
        <div class="card-hdr">
          <h2>LogActivity Exceptions &amp; Blocked Chains</h2>
          <span class="hint">Rantai entity FAIL / TUNDA akibat error upstream</span>
        </div>
        <div class="table-wrap" id="pipelineTable"></div>
      </div>
    </div>
  </section>
</main>

<footer>
  <span>Prepared by <strong>Eka Putra</strong> &bull; 100% synthetic &amp; lightly anonymized dataset (ReconPortal)</span>
  <span>Self-contained offline dashboard &bull; Built directly from verified SQLite outputs</span>
</footer>

<div id="tooltip"></div>

<script>
const DATA = __PAYLOAD_JSON__;

const fmtInt = n => Number(n || 0).toLocaleString("id-ID");
const fmtIdr = n => "Rp " + Number(n || 0).toLocaleString("id-ID");
const fmtShortIdr = n => {
  n = Number(n || 0);
  if (n >= 1e9) return "Rp " + (n / 1e9).toFixed(2) + "B";
  if (n >= 1e6) return "Rp " + (n / 1e6).toFixed(2) + "M";
  if (n >= 1e3) return "Rp " + (n / 1e3).toFixed(0) + "K";
  return "Rp " + n;
};
const fmtPct = n => Number(n || 0).toFixed(2) + "%";
const escHtml = s => String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");

const tt = document.getElementById("tooltip");
function showTip(evt, html) {
  tt.innerHTML = html;
  tt.style.opacity = "1";
  tt.style.left = Math.min(evt.clientX + 14, window.innerWidth - 285) + "px";
  tt.style.top = Math.min(evt.clientY + 14, window.innerHeight - 135) + "px";
}
function hideTip() { tt.style.opacity = "0"; }

const getMod = () => document.getElementById("moduleFilter").value;

function renderKPIs(mod) {
  const daily = DATA.dashboard_daily_module.filter(r => mod === "ALL" || r.module_name === mod);
  const tot = daily.reduce((a, r) => a + r.total_txn, 0);
  const succ = daily.reduce((a, r) => a + r.success_txn, 0);
  const fail = daily.reduce((a, r) => a + r.failed_txn, 0);
  const pend = daily.reduce((a, r) => a + r.pending_txn, 0);
  const gtv = daily.reduce((a, r) => a + r.total_gtv_idr, 0);
  const sr = tot ? succ * 100 / tot : 0;
  const fr = tot ? fail * 100 / tot : 0;
  const pr = tot ? pend * 100 / tot : 0;

  const rec = DATA.dashboard_recon_module_daily.filter(r => mod === "ALL" || r.module_name === mod);
  const qm = rec.reduce((a, r) => a + r.qty_match, 0);
  const qc = rec.reduce((a, r) => a + r.qty_unmatch_core, 0);
  const qp = rec.reduce((a, r) => a + r.qty_unmatch_partner, 0);
  const matchPct = (qm + qc + qp) ? qm * 100 / (qm + qc + qp) : 0;

  const totalJobs = mod === "ALL" ? 1260 : 420;
  const badJobs = DATA.dashboard_pipeline_exceptions.filter(r => mod === "ALL" || r.module_name === mod).length;
  const pipeSla = (totalJobs - badJobs) * 100 / totalJobs;
  const feeVar = DATA.kpi_module_performance.filter(r => mod === "ALL" || r.module_name === mod).reduce((a, r) => a + r.fee_diff_idr, 0);

  const cards = [
    { cls: "", label: "Total Transactions", val: fmtInt(tot), sub: mod === "ALL" ? "60 hari • GatewayLog" : `60 hari • ${mod}` },
    { cls: "teal", label: "Gross Transaction Value", val: fmtShortIdr(gtv), sub: fmtIdr(gtv) },
    { cls: sr >= 97 ? "green" : "amber", label: "Success Rate", val: fmtPct(sr), sub: sr >= 97 ? "Memenuhi target >= 97%" : "Di bawah target SLA 97.0%" },
    { cls: "red", label: "Failure / Pending Rate", val: `${fr.toFixed(2)}% / ${pr.toFixed(2)}%`, sub: `${fmtInt(fail)} gagal • ${fmtInt(pend)} pending` },
    { cls: matchPct >= 95 ? "green" : "amber", label: "Clean Match Rate", val: fmtPct(matchPct), sub: `${fmtInt(qc)} core • ${fmtInt(qp)} partner unmatch` },
    { cls: "purple", label: "LogActivity SLA & Fee Var.", val: fmtPct(pipeSla), sub: `Fee diff: ${fmtShortIdr(feeVar)}` },
  ];
  document.getElementById("kpiStrip").innerHTML = cards.map(c => `
    <div class="kpi ${c.cls}">
      <div class="kpi-label">${c.label}</div>
      <div class="kpi-val">${c.val}</div>
      <div class="kpi-sub">${c.sub}</div>
    </div>`).join("");
}

function aggregateDaily(mod) {
  const map = {};
  DATA.dashboard_daily_module.filter(r => mod === "ALL" || r.module_name === mod).forEach(r => {
    if (!map[r.txn_date]) map[r.txn_date] = { txn_date: r.txn_date, total_txn: 0, success_txn: 0, failed_txn: 0, pending_txn: 0, stockout_txn: 0, timeout_txn: 0, gtv: 0 };
    const m = map[r.txn_date];
    m.total_txn += r.total_txn; m.success_txn += r.success_txn; m.failed_txn += r.failed_txn;
    m.pending_txn += r.pending_txn; m.stockout_txn += r.stockout_txn; m.timeout_txn += r.timeout_txn; m.gtv += r.total_gtv_idr;
  });
  return Object.values(map).sort((a, b) => a.txn_date.localeCompare(b.txn_date))
    .map(d => ({ ...d, sr: d.total_txn ? d.success_txn * 100 / d.total_txn : 0 }));
}

function renderDailySrChart(mod) {
  const rows = aggregateDaily(mod);
  const incDates = new Set(DATA.rca_incident_impact_ranking.filter(i => mod === "ALL" || i.module_name === mod).map(i => i.start_date));
  const W = 740, H = 250, pad = { l: 44, r: 58, t: 18, b: 36 };
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  const minY = Math.min(78, Math.floor(Math.min(...rows.map(r => r.sr)) - 3));
  const maxY = 100;
  const xPos = i => pad.l + (i / (rows.length - 1 || 1)) * iw;
  const yPos = v => pad.t + ih - ((v - minY) / (maxY - minY || 1)) * ih;

  let grid = "";
  for (let v = Math.ceil(minY / 5) * 5; v <= 100; v += 5) {
    const y = yPos(v);
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l-8}" y="${y+4}" text-anchor="end" font-size="10.5" fill="#64748b">${v}%</text>`;
  }
  const slaY = yPos(97);
  grid += `<line x1="${pad.l}" y1="${slaY}" x2="${W-pad.r}" y2="${slaY}" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="5,4"/>`;
  grid += `<text x="${W-pad.r+6}" y="${slaY+3.5}" text-anchor="start" font-size="10" font-weight="700" fill="#dc2626">SLA 97%</text>`;

  const pts = rows.map((r, i) => `${xPos(i).toFixed(1)},${yPos(r.sr).toFixed(1)}`).join(" ");
  const area = `${pad.l},${pad.t+ih} ${pts} ${xPos(rows.length-1).toFixed(1)},${pad.t+ih}`;
  let xLabels = "";
  rows.forEach((r, i) => {
    if (i % 10 === 0 || i === rows.length - 1) {
      xLabels += `<text x="${xPos(i)}" y="${H-10}" text-anchor="middle" font-size="10" fill="#64748b">${r.txn_date.slice(5)}</text>`;
    }
  });
  const dots = rows.map((r, i) => {
    const isInc = incDates.has(r.txn_date);
    const tip = `<b>${r.txn_date}</b>${isInc ? ' • <span style="color:#fcd34d">Incident</span>' : ''}<br>SR: ${r.sr.toFixed(2)}%<br>Total: ${fmtInt(r.total_txn)} | Gagal: ${fmtInt(r.failed_txn)}<br>RC51: ${fmtInt(r.stockout_txn)} | RC68: ${fmtInt(r.timeout_txn)}`;
    return `<circle cx="${xPos(i)}" cy="${yPos(r.sr)}" r="${isInc ? 4.8 : 2.6}" fill="${isInc ? '#d97706' : '#1d4ed8'}" stroke="#fff" stroke-width="1" style="cursor:pointer"
      onmousemove='showTip(event, ${JSON.stringify(tip)})' onmouseleave="hideTip()"/>`;
  }).join("");

  document.getElementById("dailySrChart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}">${grid}<polygon points="${area}" fill="#1d4ed8" fill-opacity="0.08"/><polyline points="${pts}" fill="none" stroke="#1d4ed8" stroke-width="2.2" stroke-linejoin="round"/>${xLabels}${dots}</svg>`;
}

function renderChannelDonut(mod) {
  const cMap = {};
  DATA.dashboard_channel_module.filter(r => mod === "ALL" || r.module_name === mod).forEach(r => {
    if (!cMap[r.channel]) cMap[r.channel] = { channel: r.channel, total_txn: 0, total_gtv_idr: 0, success_txn: 0 };
    cMap[r.channel].total_txn += r.total_txn;
    cMap[r.channel].total_gtv_idr += r.total_gtv_idr;
    cMap[r.channel].success_txn += r.success_txn;
  });
  const rows = Object.values(cMap).sort((a, b) => b.total_txn - a.total_txn);
  const total = rows.reduce((a, r) => a + r.total_txn, 0);
  rows.forEach(r => {
    r.volume_share_pct = total ? (r.total_txn * 100 / total) : 0;
    r.success_rate_pct = r.total_txn ? (r.success_txn * 100 / r.total_txn) : 0;
  });
  const colors = ["#1d4ed8", "#0d9488", "#d97706"];
  const cx = 115, cy = 115, r = 74, sw = 28, C = 2 * Math.PI * r;
  let offset = 0;
  const arcs = rows.map((row, idx) => {
    const len = (row.total_txn / (total || 1)) * C;
    const tip = `<b>${row.channel}</b><br>Volume: ${fmtInt(row.total_txn)} (${row.volume_share_pct.toFixed(2)}%)<br>GTV: ${fmtShortIdr(row.total_gtv_idr)}<br>SR: ${row.success_rate_pct.toFixed(2)}%`;
    const el = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${colors[idx]}" stroke-width="${sw}"
      stroke-dasharray="${len} ${C-len}" stroke-dashoffset="${-offset}" transform="rotate(-90 ${cx} ${cy})"
      style="cursor:pointer" onmousemove='showTip(event, ${JSON.stringify(tip)})' onmouseleave="hideTip()"/>`;
    offset += len;
    return el;
  }).join("");
  const legendRows = rows.map((row, idx) => `
    <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #f1f5f9;font-size:12.5px">
      <span><i class="dot" style="background:${colors[idx]};margin-right:8px"></i><b>${row.channel}</b></span>
      <span class="num">${fmtInt(row.total_txn)} <span style="color:#64748b">(${row.volume_share_pct.toFixed(2)}%)</span></span>
    </div>`).join("");
  document.getElementById("channelDonut").innerHTML = `
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:14px">
      <svg width="230" height="230" viewBox="0 0 230 230" style="flex:0 0 auto">${arcs}
        <text x="${cx}" y="${cy-4}" text-anchor="middle" font-size="11" fill="#64748b" font-weight="600">TOTAL TXN</text>
        <text x="${cx}" y="${cy+18}" text-anchor="middle" font-size="20" fill="#0f172a" font-weight="800">${fmtInt(total)}</text>
      </svg>
      <div style="flex:1;min-width:170px">${legendRows}</div>
    </div>`;
}

function renderDailyVolChart(mod) {
  const rows = aggregateDaily(mod);
  const W = 1220, H = 200, pad = { l: 48, r: 16, t: 14, b: 30 };
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  const maxV = Math.max(...rows.map(r => r.total_txn)) * 1.1;
  const bw = iw / rows.length - 2;
  let bars = "", grid = "", xLabels = "";
  [0, 0.5, 1].forEach(f => {
    const val = Math.round(maxV * f), y = pad.t + ih - f * ih;
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l-8}" y="${y+4}" text-anchor="end" font-size="10.5" fill="#64748b">${fmtInt(val)}</text>`;
  });
  rows.forEach((r, i) => {
    const x = pad.l + i * (iw / rows.length) + 1;
    const h = (r.total_txn / maxV) * ih;
    const hf = (r.failed_txn / maxV) * ih;
    const tip = `<b>${r.txn_date}</b><br>Total: ${fmtInt(r.total_txn)} (${fmtShortIdr(r.gtv)})<br>Success: ${fmtInt(r.success_txn)} | Failed: ${fmtInt(r.failed_txn)} | Pending: ${fmtInt(r.pending_txn)}`;
    bars += `<g style="cursor:pointer" onmousemove='showTip(event, ${JSON.stringify(tip)})' onmouseleave="hideTip()">
      <rect x="${x}" y="${pad.t+ih-h}" width="${Math.max(bw,2)}" height="${h}" rx="2" fill="#93c5fd"/>
      <rect x="${x}" y="${pad.t+ih-hf}" width="${Math.max(bw,2)}" height="${hf}" rx="1" fill="#dc2626"/>
    </g>`;
    if (i % 6 === 0 || i === rows.length - 1) {
      xLabels += `<text x="${x + bw/2}" y="${H-10}" text-anchor="middle" font-size="10" fill="#64748b">${r.txn_date.slice(5)}</text>`;
    }
  });
  document.getElementById("dailyVolChart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}">${grid}${bars}${xLabels}</svg>
    <div class="legend"><span><i class="dot" style="background:#93c5fd"></i>Total Volume</span><span><i class="dot" style="background:#dc2626"></i>Failed Txns</span></div>`;
}

function renderModuleTable(mod) {
  const rows = DATA.kpi_module_performance.filter(r => mod === "ALL" || r.module_name === mod);
  document.getElementById("moduleTable").innerHTML = `<table>
    <thead><tr>
      <th>Module</th><th class="num">Total Txn</th><th class="num">GTV (IDR)</th><th class="num">Success %</th>
      <th class="num">Failure %</th><th class="num">Pending %</th><th class="num">RC51</th><th class="num">Avg RT (ms)</th>
      <th class="num">Clean Match %</th><th class="num">Unmatch Core/Prt</th><th class="num">Double Match</th><th class="num">Fee Diff</th>
    </tr></thead>
    <tbody>${rows.map(r => `<tr>
      <td><b>${r.module_name}</b></td>
      <td class="num">${fmtInt(r.total_txn)}</td>
      <td class="num">${fmtIdr(r.total_gtv_idr)}</td>
      <td class="num"><span class="pill ${r.success_rate_pct>=97?'pill-green':'pill-amber'}">${Number(r.success_rate_pct).toFixed(2)}%</span></td>
      <td class="num">${Number(r.failure_rate_pct).toFixed(2)}%</td>
      <td class="num">${Number(r.pending_rate_pct).toFixed(2)}%</td>
      <td class="num">${fmtInt(r.stockout_txn)}</td>
      <td class="num">${Number(r.avg_rt_ms).toFixed(1)}</td>
      <td class="num"><span class="pill ${r.clean_match_rate_pct>=95?'pill-green':r.clean_match_rate_pct>=88?'pill-amber':'pill-red'}">${Number(r.clean_match_rate_pct).toFixed(2)}%</span></td>
      <td class="num">${fmtInt(r.qty_unmatch_core)} / ${fmtInt(r.qty_unmatch_partner)}</td>
      <td class="num">${r.double_match_rows > 0 ? `<b style="color:#dc2626">${fmtInt(r.double_match_rows)}</b>` : 0}</td>
      <td class="num">${r.fee_diff_idr > 0 ? `<b style="color:#dc2626">${fmtShortIdr(r.fee_diff_idr)}</b>` : 'Rp 0'}</td>
    </tr>`).join("")}</tbody></table>`;
}

function renderHourlyChart(mod) {
  const map = {};
  for (let h = 0; h < 24; h++) map[h] = { txn_hour: h, total_txn: 0, failed_txn: 0, stockout_txn: 0, timeout_txn: 0 };
  DATA.dashboard_hourly_module.filter(r => mod === "ALL" || r.module_name === mod).forEach(r => {
    const m = map[r.txn_hour];
    m.total_txn += r.total_txn; m.failed_txn += r.failed_txn; m.stockout_txn += r.stockout_txn; m.timeout_txn += r.timeout_txn;
  });
  const rows = Object.values(map).map(r => ({ ...r, fr: r.total_txn ? r.failed_txn * 100 / r.total_txn : 0 }));
  const W = 560, H = 250, pad = { l: 42, r: 12, t: 16, b: 32 };
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  const maxF = Math.max(...rows.map(r => r.fr), 3) * 1.15;
  const bw = iw / 24 - 3;
  let bars = "", grid = "", xLabels = "";
  [0, 0.5, 1].forEach(f => {
    const v = maxF * f, y = pad.t + ih - f * ih;
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l-6}" y="${y+4}" text-anchor="end" font-size="10" fill="#64748b">${v.toFixed(1)}%</text>`;
  });
  rows.forEach((r, i) => {
    const x = pad.l + i * (iw / 24) + 1.5;
    const h = (r.fr / maxF) * ih;
    const isPeak = i >= 18 && i <= 21;
    const tip = `<b>Jam ${String(i).padStart(2,'0')}:00</b> ${isPeak?'(PEAK)':''}<br>Failure Rate: ${r.fr.toFixed(2)}%<br>Total: ${fmtInt(r.total_txn)} | Gagal: ${fmtInt(r.failed_txn)}<br>RC51: ${r.stockout_txn} | RC68: ${r.timeout_txn}`;
    bars += `<rect x="${x}" y="${pad.t+ih-h}" width="${bw}" height="${h}" rx="2" fill="${isPeak?'#dc2626':'#3b82f6'}" style="cursor:pointer"
      onmousemove='showTip(event, ${JSON.stringify(tip)})' onmouseleave="hideTip()"/>`;
    if (i % 3 === 0) xLabels += `<text x="${x+bw/2}" y="${H-10}" text-anchor="middle" font-size="10" fill="#64748b">${String(i).padStart(2,'0')}</text>`;
  });
  document.getElementById("hourlyChart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}">${grid}${bars}${xLabels}</svg>
    <div class="legend"><span><i class="dot" style="background:#dc2626"></i>Peak Band (18:00–21:00)</span><span><i class="dot" style="background:#3b82f6"></i>Off-Peak</span></div>`;
}

function renderRecovery() {
  const rows = DATA.rca_stockout_recovery_comparison;
  const W = 520, H = 175, pad = { l: 42, r: 16, t: 16, b: 30 };
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b, colors = ["#16a34a", "#dc2626", "#1d4ed8"], bw = 90;
  let bars = "", grid = "";
  [0, 50, 100].forEach(v => {
    const y = pad.t + ih - (v / 100) * ih;
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l-6}" y="${y+4}" text-anchor="end" font-size="10" fill="#64748b">${v}%</text>`;
  });
  rows.forEach((r, i) => {
    const x = pad.l + (i + 0.5) * (iw / rows.length) - bw / 2;
    const h = (r.success_rate_pct / 100) * ih;
    bars += `<rect x="${x}" y="${pad.t+ih-h}" width="${bw}" height="${h}" rx="5" fill="${colors[i]}"/>
      <text x="${x+bw/2}" y="${pad.t+ih-h-6}" text-anchor="middle" font-size="12" font-weight="800" fill="${colors[i]}">${r.success_rate_pct}%</text>
      <text x="${x+bw/2}" y="${H-10}" text-anchor="middle" font-size="10.5" fill="#334155">${r.period_window.replace(/^\d+\.\s*/,'')}</text>`;
  });
  document.getElementById("recoveryChart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}">${grid}${bars}</svg>`;
  document.getElementById("recoveryTable").innerHTML = `<table>
    <thead><tr><th>Window</th><th class="num">Total</th><th class="num">SR %</th><th class="num">RC 51 %</th><th class="num">Lost GTV</th></tr></thead>
    <tbody>${rows.map(r => `<tr>
      <td><b>${escHtml(r.period_window)}</b></td><td class="num">${fmtInt(r.total_txn)}</td>
      <td class="num">${r.success_rate_pct}%</td><td class="num">${r.stockout_rate_pct}%</td>
      <td class="num">${fmtIdr(r.lost_gtv_stockout_idr)}</td>
    </tr>`).join("")}</tbody></table>`;
}

function renderProducts(mod) {
  const rows = DATA.kpi_product_availability.filter(r => mod === "ALL" || r.module_name === mod);
  document.getElementById("productTable").innerHTML = `<table>
    <thead><tr>
      <th>Category</th><th>FeatureCode</th><th>Feature Name</th><th>Module</th><th class="num">Total Txn</th>
      <th class="num">Failed</th><th class="num">RC 51</th><th class="num">RC 68</th>
      <th class="num">Lost GTV (RC 51)</th><th class="num">Success %</th><th class="num">Stock-Out %</th>
    </tr></thead>
    <tbody>${rows.map(r => `<tr>
      <td><span class="pill pill-slate">${r.product_category}</span></td>
      <td class="mono"><b>${r.feature_code}</b></td>
      <td>${escHtml(r.feature_name)}</td><td>${r.module_name}</td>
      <td class="num">${fmtInt(r.total_txn)}</td><td class="num">${fmtInt(r.failed_txn)}</td>
      <td class="num">${fmtInt(r.out_of_stock_cnt)}</td><td class="num">${fmtInt(r.timeout_cnt)}</td>
      <td class="num">${fmtIdr(r.est_lost_gtv_stockout_idr)}</td>
      <td class="num"><span class="pill ${r.success_rate_pct>=96.5?'pill-green':r.success_rate_pct>=94?'pill-amber':'pill-red'}">${r.success_rate_pct}%</span></td>
      <td class="num"><span class="pill ${r.stockout_rate_pct>=2?'pill-red':r.stockout_rate_pct>=1?'pill-amber':'pill-green'}">${r.stockout_rate_pct}%</span></td>
    </tr>`).join("")}</tbody></table>`;
}

function renderQcTab(mod) {
  const dup = DATA.qc_duplicate_double_match[0];
  document.getElementById("dupAlert").innerHTML = `
    <strong>CRITICAL QC ALERT — Double-Match in PartnerAggMatch (${dup.txn_date} • ${dup.module_name}):</strong>
    Terdeteksi <b>${dup.excess_partner_rows} baris duplikat</b> dari reload file SFTP (<span class="mono">${escHtml(dup.files_involved)}</span>)
    dengan risiko kelebihan bayar <b>${fmtIdr(dup.overpayment_risk_idr)}</b>. Pastikan <code>EnforceUnique1to1 = 1</code> aktif di <code>ParamJoin</code>.`;

  const rec = DATA.dashboard_recon_module_daily.filter(r => mod === "ALL" || r.module_name === mod);
  const totals = [
    ["QtyTxnMatch (Clean)", rec.reduce((a, r) => a + r.qty_match, 0), "#16a34a"],
    ["QtyTxnUnmatchCore (MasterCore)", rec.reduce((a, r) => a + r.qty_unmatch_core, 0), "#d97706"],
    ["QtyTxnUnmatchPartner (PartnerAgg)", rec.reduce((a, r) => a + r.qty_unmatch_partner, 0), "#dc2626"],
    ["DoubleMatch (PartnerAggMatch)", mod === "ALL" || mod === "TelcoAggA" ? dup.excess_partner_rows : 0, "#7c3aed"],
  ];
  const maxR = Math.max(...totals.map(x => x[1]), 1);
  document.getElementById("reconBarChart").innerHTML = totals.map(([k, v, col]) => `
    <div style="margin-bottom:13px">
      <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px">
        <span class="mono"><b>${k}</b></span><span><b>${fmtInt(v)}</b> rows</span>
      </div>
      <div style="background:#f1f5f9;border-radius:6px;height:18px;overflow:hidden">
        <div style="width:${Math.max(v*100/maxR, v>0?1.5:0)}%;background:${col};height:100%;border-radius:6px"></div>
      </div>
    </div>`).join("");

  const aMap = {};
  DATA.qc_pending_aging_buckets.filter(r => mod === "ALL" || r.module_name === mod).forEach(r => {
    if (!aMap[r.aging_bucket]) aMap[r.aging_bucket] = { cnt: 0, amt: 0 };
    aMap[r.aging_bucket].cnt += r.pending_txn_count;
    aMap[r.aging_bucket].amt += r.locked_amount_idr;
  });
  const aRows = Object.entries(aMap).sort((a, b) => a[0].localeCompare(b[0]));
  const maxA = Math.max(...aRows.map(x => x[1].cnt), 1);
  document.getElementById("agingChart").innerHTML = aRows.map(([b, o]) => {
    const col = b.includes("24 Hours (SLA") ? "#dc2626" : (b.includes("6 - 24") ? "#d97706" : "#0d9488");
    return `<div style="margin-bottom:13px">
      <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px">
        <span><b>${b}</b></span><span><b>${fmtInt(o.cnt)}</b> trx • ${fmtShortIdr(o.amt)}</span>
      </div>
      <div style="background:#f1f5f9;border-radius:6px;height:18px;overflow:hidden">
        <div style="width:${(o.cnt/maxA)*100}%;background:${col};height:100%;border-radius:6px"></div>
      </div>
    </div>`;
  }).join("");

  document.getElementById("feeTable").innerHTML = `<table>
    <thead><tr><th>Date</th><th>Module</th><th class="num">Txns</th><th class="num">Core Fee</th><th class="num">Partner Fee</th><th class="num">Variance</th><th class="num">NULL</th></tr></thead>
    <tbody>${DATA.qc_fee_discrepancy_audit.map(r => `<tr>
      <td>${r.txn_date}</td><td>${r.module_name}</td><td class="num">${fmtInt(r.comparable_txns)}</td>
      <td class="num">${fmtIdr(r.core_total_fee_idr)}</td><td class="num">${fmtIdr(r.partner_total_fee_idr)}</td>
      <td class="num"><b style="color:#dc2626">${fmtIdr(r.fee_variance_idr)}</b></td><td class="num">${fmtInt(r.null_fee_rows)}</td>
    </tr>`).join("")}</tbody></table>`;

  document.getElementById("dirtyTable").innerHTML = `<table>
    <thead><tr><th>Date</th><th>Defect</th><th>RowId</th><th>Raw SequenceNumber</th><th class="num">Amount</th></tr></thead>
    <tbody>${DATA.qc_dirty_format_anomalies.map(r => `<tr>
      <td>${r.txn_date}</td><td><span class="pill pill-red">${r.defect_type}</span></td>
      <td class="mono">${r.row_id}</td><td class="mono"><b>${escHtml(r.raw_sequence_number)}</b></td>
      <td class="num">${fmtIdr(r.amount_idr)}</td>
    </tr>`).join("")}</tbody></table>`;

  document.getElementById("controlTable").innerHTML = `<table>
    <thead><tr><th>Date</th><th>Module</th><th class="num">Core Count</th><th class="num">Partner Raw</th><th class="num">Partner Unique</th><th class="num">Net Delta</th><th class="num">Dup Reload</th><th>Diagnosis</th></tr></thead>
    <tbody>${DATA.rca_truncation_vs_extraction_gap.map(r => `<tr>
      <td><b>${r.txn_date}</b></td><td>${r.module_name}</td>
      <td class="num">${fmtInt(r.core_txn_cnt)}</td><td class="num">${fmtInt(r.partner_raw_cnt)}</td>
      <td class="num">${fmtInt(r.partner_unique_cnt)}</td>
      <td class="num">${r.net_row_delta > 0 ? '+'+r.net_row_delta : r.net_row_delta} (${r.delta_pct}%)</td>
      <td class="num">${fmtInt(r.duplicate_reload_rows)}</td>
      <td><span class="pill pill-amber">${r.control_total_diagnosis}</span></td>
    </tr>`).join("")}</tbody></table>`;
}

function renderRcaTab(mod) {
  const incAll = DATA.rca_incident_impact_ranking.filter(r => mod === "ALL" || r.module_name === mod);
  const W = 1200, H = 220, pad = { l: 64, r: 20, t: 18, b: 36 };
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  const maxE = Math.max(...incAll.map(r => r.impacted_amount_idr), 1) * 1.12;
  const bw = Math.min(72, iw / incAll.length - 16);
  let bars = "", grid = "";
  [0, 0.5, 1].forEach(f => {
    const val = maxE * f, y = pad.t + ih - f * ih;
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W-pad.r}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l-8}" y="${y+4}" text-anchor="end" font-size="10.5" fill="#64748b">${fmtShortIdr(val)}</text>`;
  });
  incAll.forEach((r, i) => {
    const x = pad.l + (i + 0.5) * (iw / incAll.length) - bw / 2;
    const h = (r.impacted_amount_idr / maxE) * ih;
    const tip = `<b>${r.incident_id} (${r.category})</b><br>${r.module_name} • ${r.start_date}<br>Exposure: ${fmtIdr(r.impacted_amount_idr)}<br>Affected: ${fmtInt(r.affected_txn_count)} txns • MTTR: ${r.mttr_hours}h`;
    bars += `<g style="cursor:pointer" onmousemove='showTip(event, ${JSON.stringify(tip)})' onmouseleave="hideTip()">
      <rect x="${x}" y="${pad.t+ih-h}" width="${bw}" height="${h}" rx="4" fill="${r.severity==='HIGH'?'#dc2626':'#d97706'}"/>
      <text x="${x+bw/2}" y="${pad.t+ih-h-5}" text-anchor="middle" font-size="10" font-weight="700" fill="#0f172a">${fmtShortIdr(r.impacted_amount_idr).replace('Rp ','')}</text>
      <text x="${x+bw/2}" y="${H-16}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#334155">${r.incident_id}</text>
      <text x="${x+bw/2}" y="${H-4}" text-anchor="middle" font-size="8.5" fill="#64748b">${r.category.replace('_',' ')}</text>
    </g>`;
  });
  document.getElementById("incidentChart").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}">${grid}${bars}</svg>`;

  const q = document.getElementById("rcaSearch").value.trim().toLowerCase();
  const ow = document.getElementById("ownerFilter").value;
  const filtered = incAll.filter(r =>
    (ow === "ALL" || r.owner_team === ow) &&
    (!q || `${r.incident_id} ${r.category} ${r.symptom_summary} ${r.root_cause} ${r.preventive_action}`.toLowerCase().includes(q))
  );
  document.getElementById("incidentTable").innerHTML = `<table>
    <thead><tr>
      <th>ID</th><th>Date</th><th>Module</th><th>Sev.</th><th>Category</th><th>Owner</th>
      <th class="num">Txns</th><th class="num">Exposure (IDR)</th><th class="num">MTTR</th><th>Root Cause</th><th>Preventive Action</th>
    </tr></thead>
    <tbody>${filtered.map(r => `<tr>
      <td class="mono" style="white-space:nowrap"><b>${r.incident_id}</b></td>
      <td style="white-space:nowrap">${r.start_date}</td>
      <td>${r.module_name}</td>
      <td><span class="pill ${r.severity==='HIGH'?'pill-red':'pill-amber'}">${r.severity}</span></td>
      <td><span class="pill pill-slate">${r.category}</span></td>
      <td><span class="pill pill-blue">${r.owner_team}</span></td>
      <td class="num">${fmtInt(r.affected_txn_count)}</td>
      <td class="num"><b>${fmtIdr(r.impacted_amount_idr)}</b></td>
      <td class="num">${r.mttr_hours}h</td>
      <td style="min-width:220px">${escHtml(r.root_cause)}</td>
      <td style="min-width:220px">${escHtml(r.preventive_action)}</td>
    </tr>`).join("")}</tbody></table>`;

  document.getElementById("looseJoinTable").innerHTML = `<table>
    <thead><tr><th>Date</th><th>Module / Cat</th><th class="num">Pairs</th><th>Core vs Partner vs Switch</th><th>Diagnosis</th></tr></thead>
    <tbody>${DATA.rca_loose_join_key_mismatch.map(r => `<tr>
      <td>${r.txn_date}</td>
      <td><b>${r.module_name}</b><br><span style="color:#64748b;font-size:11px">${r.product_category}</span></td>
      <td class="num"><b>${fmtInt(r.recoverable_pairs)}</b><br><span style="color:#64748b;font-size:10.5px">${fmtShortIdr(r.recoverable_gtv_idr)}</span></td>
      <td class="mono">C: ${escHtml(r.sample_core_acct)}<br>P: ${escHtml(r.sample_partner_card)}<br>S: ${escHtml(r.third_source_truth)}</td>
      <td><span class="pill pill-amber">${escHtml(r.diagnosed_key_defect)}</span></td>
    </tr>`).join("")}</tbody></table>`;

  const pipeRows = DATA.qc_pipeline_sla_exceptions.filter(r => mod === "ALL" || r.module_name === mod);
  document.getElementById("pipelineTable").innerHTML = `<table>
    <thead><tr><th>DataDate</th><th>Module</th><th class="num">Done/Tot</th><th>Blocked Chain</th><th>Root Error Note</th></tr></thead>
    <tbody>${pipeRows.map(r => `<tr>
      <td style="white-space:nowrap"><b>${r.data_date}</b></td><td>${r.module_name}</td>
      <td class="num">${r.done_steps}/${r.total_steps}</td>
      <td class="mono" style="font-size:11px">${escHtml(r.blocked_chain)}</td>
      <td style="font-size:11.5px;color:#7f1d1d">${escHtml(r.root_error_note)}</td>
    </tr>`).join("")}</tbody></table>`;
}

function refreshAll() {
  const mod = getMod();
  renderKPIs(mod);
  renderDailySrChart(mod);
  renderChannelDonut(mod);
  renderModuleTable(mod);
  renderDailyVolChart(mod);
  renderHourlyChart(mod);
  renderRecovery();
  renderProducts(mod);
  renderQcTab(mod);
  renderRcaTab(mod);
}

document.querySelectorAll(".tab-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
  });
});
document.getElementById("moduleFilter").addEventListener("change", refreshAll);
document.getElementById("rcaSearch").addEventListener("input", () => renderRcaTab(getMod()));
document.getElementById("ownerFilter").addEventListener("change", () => renderRcaTab(getMod()));

refreshAll();
</script>
</body>
</html>
"""


def main() -> None:
    parsed = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    compact = json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(HTML_TEMPLATE.replace("__PAYLOAD_JSON__", compact), encoding="utf-8")
    print(f"Saved interactive offline dashboard -> {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
