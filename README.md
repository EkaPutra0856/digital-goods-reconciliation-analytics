# Digital Goods Transaction Monitoring, Reconciliation & RCA Analytics

**Author / Penyusun:** Eka Putra  
**Tech Stack:** SQL (SQLite 3 + T-SQL Reference Patterns) • Python • Microsoft Excel • Self-Contained BI Dashboard (SVG/JS) • Looker Studio / Power BI Ready

---

## Ringkasan / Overview

**[ID]** Proyek portofolio analitik *end-to-end* yang mereplikasi arsitektur sistem rekonsiliasi transaksi **Digital Goods** (**`ReconPortal`**) dengan tabel *unmatch/match* terpisah (`MasterCore`/`MasterCoreMatch`, `PartnerAgg`/`PartnerAggMatch`), log middleware (`GatewayLog`), pembanding sumber ke-3 (`NetworkSwitchReport`), tabel ringkasan (`SummaryRecon`, `SummaryData`), parameter aturan (`ParamJoin`), dan monitoring antrian job (`LogActivity`). Dataset mencakup **54.432 transaksi sintetis** selama 60 hari (**GTV Rp 4,83 miliar | 10 skenario insiden operasional**). Seluruh nama modul dan data telah disamarkan & 100% bebas data nasabah maupun informasi internal perusahaan.

**[EN]** An end-to-end analytics portfolio project replicating a real-world **Digital Goods** reconciliation architecture (**`ReconPortal`**) featuring separated unmatched/matched tables (`MasterCore`/`MasterCoreMatch`, `PartnerAgg`/`PartnerAggMatch`), middleware traffic logs (`GatewayLog`), third-source switch verification (`NetworkSwitchReport`), summary tables (`SummaryRecon`, `SummaryData`), matching rules (`ParamJoin`), and job-queue SLA tracking (`LogActivity`). Built on **54,432 synthetic transactions** across 60 days (**IDR 4.83B GTV | 10 realistic operational incidents**). Fully sanitized and free of any real customer or company data.

---

## Kesesuaian dengan Peran Business Performance Analyst

| Tanggung Jawab / Requirement | Implementasi di Proyek Ini |
|---|---|
| Monitoring transaksi Digital Goods (sukses, gagal, pending, ketersediaan produk) | `sql/02_transaction_kpis.sql` — SR/FR/PR dari `GatewayLog`, *rolling 7-day SR*, profil jam sibuk, monitor 18 SKU (`RC 51` out-of-stock) |
| Laporan QC, audit, ketidaksesuaian data & kendala operasional | `sql/03_reconciliation_qc.sql` + Excel QC Workbook — *double match* `PartnerAggMatch`, fee NULL/0 `SummaryData`, format error `PartnerAgg`, aging >24 jam, `LogActivity` FAIL/TUNDA |
| Root Cause Analysis (RCA) & investigasi masalah | `sql/04_root_cause_analysis.sql` + `docs/CASE_STUDY_RCA.md` — *loose-join* + bukti `NetworkSwitchReport`, *control-total check* (truncation vs extraction gap), *cutoff drift* |
| Koordinasi lintas tim (Sales, Ops, Support, Partner, Product/Eng) | Matriks `OwnerTeam` dan rekomendasi aksi di `IncidentRCA` & `docs/CASE_STUDY_RCA.md` |
| SQL, Spreadsheet & BI Tools | SQLite runnable + referensi T-SQL (`WITH (NOLOCK)`, `TRY_CONVERT`, `ROW_NUMBER`), Excel 8 sheet berumus + grafik, Dashboard HTML interaktif offline, panduan Looker Studio / Power BI |

---

## Arsitektur Sistem & Pipeline

```mermaid
flowchart LR
    GW["GatewayLog<br/>(54,432 Txns)"] --> MC["MasterCore /<br/>MasterCoreMatch"]
    SFTP["Partner SFTP<br/>(CSV Files)"] --> PA["PartnerAgg /<br/>PartnerAggMatch"]
    SW["NetworkSwitchReport<br/>& SwitchLogDone"] -.->|"3rd Source Verify"| RCA["SQL RCA Suite<br/>(04_root_cause_analysis)"]
    MC --> SUM["SummaryRecon &<br/>SummaryData"]
    PA --> SUM
    LA["LogActivity &<br/>ParamJoin"] --> QC["SQL QC Suite<br/>(03_reconciliation_qc)"]
    SUM --> EXP["exports/*.csv + JSON<br/>+ Excel Workbook"]
    EXP --> DASH["Interactive Dashboard<br/>(dashboard/index.html)"]
```

---

## Temuan Utama / Key Findings (1 Okt – 29 Nov 2026)

- **Volume & GTV:** **54.432 transaksi** | **Rp 4.834.590.000** | Estimasi Fee: **Rp 126.011.500**
- **Kesehatan Transaksi (`GatewayLog`):** SR **96,78%** (target ≥ 97%) | Failure **2,13%** | Pending **1,09%** (**112 trx > 24 jam**, Rp 10.965.000 tertahan)
- **Rekonsiliasi (`SummaryRecon`):** Clean Match Rate **91,49%** (`50.149` match / `2.390` unmatch core / `2.272` unmatch partner)
- **Audit Kritis (`PartnerAggMatch` & `SummaryData`):**
  - **208 baris *double match*** (`INC-006`) → risiko *overpayment* **Rp 11.530.000**
  - **Selisih Fee `INC-002`:** **Rp 3.402.000** selama 4 hari (`1.609` trx fee NULL/0)
  - **Format Kotor `INC-003`:** **14 baris** (`12` `SequenceNumber` non-numerik + `2` trailer tanggal `NULL`)
- **Kontras Modul:**
  - `TelcoAggA`: SR tertinggi (**97,55%**) namun Clean Match **89,37%** (6 dari 10 insiden terjadi di sini).
  - `TelcoDirectB`: GTV terbesar (**41,7%**) namun Clean Match terendah (**86,35%**); 2 insiden (`INC-005` + `INC-008`) menyumbang **54,8%** total eksposur (**Rp 144,60 juta / Rp 263,71 juta**).
  - `VoucherHubC`: Clean Match tertinggi (**99,52%**) namun SR terendah (**95,52%**) karena `INC-009` (*out-of-stock* menurunkan SR `PLN_TOKEN` & `GAME_VOUCHER` dari **95,80% → 61,04%**).
- **Pipeline SLA (`LogActivity`):** **97,30%** (34 step `FAIL`/`TUNDA` dari 1.260 eksekusi).

---

## Struktur Folder / Repository Structure

```text
digital-goods-reconciliation-analytics/
├── README.md                                        # Dokumentasi utama (Bilingual ID/EN) & bullet CV
├── data/
│   ├── digital_goods_recon.db                       # SQLite DB (±41.5 MB, di-generate lokal via generate_dataset.py)
│   └── raw/                                         # Ekspor CSV master, summary & log
├── sql/
│   ├── 01_schema.sql                                # DDL 19 tabel + index
│   ├── 02_transaction_kpis.sql                      # 6 query KPI & ketersediaan SKU
│   ├── 03_reconciliation_qc.sql                     # 6 query audit unmatch, dupes, fee, format & aging
│   ├── 04_root_cause_analysis.sql                   # 5 query RCA + verifikasi NetworkSwitchReport
│   └── 05_tsql_reference_patterns.sql               # Pola read-only SQL Server (T-SQL)
├── scripts/
│   ├── generate_dataset.py                          # Generator sintetis deterministik (54K+ trx)
│   ├── run_analysis_and_export.py                   # Runner SQL, uji integritas & ekspor CSV/JSON
│   ├── build_excel_workbook.py                      # Generator Excel QC 8 sheet (rumus, CF, grafik)
│   └── build_dashboard_html.py                      # Generator dashboard HTML interaktif offline
├── exports/
│   ├── Digital_Goods_QC_Reconciliation_Report.xlsx  # Workbook 8 sheet berumus & grafik
│   ├── dashboard_data.json                          # Payload JSON terverifikasi
│   └── *.csv                                        # 22 CSV siap Looker Studio / Power BI
├── dashboard/
│   └── index.html                                   # Dashboard BI interaktif (100% offline)
└── docs/
    ├── Panduan_Lengkap_ReconPortal_EkaPutra.pdf     # Panduan lengkap + 7 screenshot (PDF 10 hal.)
    ├── Panduan_SQL_ReconPortal_EkaPutra.pdf         # Panduan SQL 19 tabel + 17 query + 4 T-SQL (PDF 15 hal.)
    ├── USER_GUIDE.md                                # Panduan lengkap penggunaan & tangkapan layar
    ├── screenshots/                                 # 7 tangkapan layar dashboard & repositori
    ├── CASE_STUDY_RCA.md                            # Laporan investigasi & rekomendasi lintas tim (ID)
    └── BI_DASHBOARD_GUIDE.md                        # Panduan rebuild di Looker Studio / Power BI
```

---

## Cara Menjalankan / Quick Start

```bash
# 1. Buat ulang database sintetis (±54K trx)
python scripts/generate_dataset.py

# 2. Jalankan 17 query SQL, validasi integritas & ekspor CSV/JSON
python scripts/run_analysis_and_export.py

# 3. Buat ulang Workbook Excel QC (butuh: pip install openpyxl)
python scripts/build_excel_workbook.py

# 4. Buat ulang Dashboard HTML Interaktif
python scripts/build_dashboard_html.py
```

Buka `dashboard/index.html` langsung di browser (tanpa server/internet) atau `exports/Digital_Goods_QC_Reconciliation_Report.xlsx` di Excel.

## Panduan Penggunaan & Preview Dashboard

Lihat panduan langkah demi langkah beserta 7 tangkapan layar lengkap di **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)**, unduh versi siap cetak **[docs/Panduan_Lengkap_ReconPortal_EkaPutra.pdf](docs/Panduan_Lengkap_ReconPortal_EkaPutra.pdf)** (10 halaman), atau pelajari seluruh query & output aktual di **[docs/Panduan_SQL_ReconPortal_EkaPutra.pdf](docs/Panduan_SQL_ReconPortal_EkaPutra.pdf)** (15 halaman).

![Preview Dashboard Executive Overview](docs/screenshots/01_dashboard_overview_all.png)

---

## Contoh Bullet Point CV (Siap Salin)

### Bahasa Indonesia
> **Digital Goods Transaction Monitoring, Reconciliation & RCA Analytics** | *SQL (SQLite/T-SQL), Excel, BI Dashboard, Python*
> - Menganalisis **54.400+ transaksi produk digital** (GTV **Rp 4,83 miliar**) lintas 3 modul & 18 SKU untuk memantau *Success Rate* (96,78%), *Failure Rate* (2,13%), *Pending Aging* >24 jam (112 trx), dan ketersediaan stok jam sibuk.
> - Merancang query SQL *Quality Control* (QC) & rekonsiliasi dinamis lintas tabel *core vs partner* untuk mendeteksi **208 baris *double match*** (risiko *overpayment* Rp 11,53 juta), selisih fee Rp 3,40 juta, 14 baris format kotor, serta membedakan file partner terpotong (-32,6%) vs kegagalan tarikan core (+55,8%).
> - Melaksanakan *Root Cause Analysis* (RCA) terhadap 10 insiden operasional (eksposur Rp 263,71 juta) dengan verifikasi sumber ke-3, menyusun workbook Excel 8-tab berumus, dan dashboard BI interaktif beserta rencana aksi lintas tim (*Data QC, Operations, Partner, Product/Engineering*).

### English
> **Digital Goods Transaction Monitoring, Reconciliation & RCA Analytics** | *SQL (SQLite/T-SQL), Excel, BI Dashboard, Python*
> - Analyzed **54,400+ synthetic digital goods transactions** (**IDR 4.83B GTV**) across 3 modules and 18 SKUs to track Success Rate (96.78%), Failure Rate (2.13%), >24h pending aging (112 txns), and peak-hour stock-out availability.
> - Engineered dynamic SQL QC and reconciliation audits across separated core/partner match tables, catching **208 duplicate double-match rows** (IDR 11.53M overpayment risk), IDR 3.40M fee variances, 14 malformed rows, and control-total gaps separating truncated partner files (-32.6%) from core extraction timeouts (+55.8%).
> - Completed a 10-incident RCA registry (IDR 263.71M exposure) with third-source switch verification, delivering a formula-driven 8-tab Excel workbook and an offline interactive BI dashboard with cross-functional recommendations across Data QC, Operations, Partner, and Product/Engineering.

---

## Disclaimer
Dibuat oleh **Eka Putra** menggunakan **100% data sintetis** yang disamarkan sepenuhnya. Tidak ada data nasabah, kredensial, alamat server, maupun informasi rahasia perusahaan mana pun yang disertakan.
