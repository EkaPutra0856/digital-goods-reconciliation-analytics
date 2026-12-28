# Panduan Lengkap Penggunaan & Tangkapan Layar — ReconPortal

- **Penyusun:** Eka Putra
- **Repository:** `https://github.com/EkaPutra0856/digital-goods-reconciliation-analytics`
- **Versi PDF (10 halaman):** [`Panduan_Lengkap_ReconPortal_EkaPutra.pdf`](Panduan_Lengkap_ReconPortal_EkaPutra.pdf)
- **Panduan SQL PDF (15 halaman):** [`Panduan_SQL_ReconPortal_EkaPutra.pdf`](Panduan_SQL_ReconPortal_EkaPutra.pdf)
- **Dataset:** 100% sintetis (`54.432` transaksi, periode 1 Okt – 29 Nov 2026)

Panduan ini menjelaskan langkah penggunaan repositori **Digital Goods Transaction Monitoring, Reconciliation & RCA Analytics** dari awal hingga selesai — mulai dari mengunduh proyek, membuka dashboard BI interaktif, menggunakan setiap tab & filter, menjalankan ulang pipeline SQL/Python, membuka laporan Excel QC, hingga menayangkan dashboard secara publik melalui **GitHub Pages**.

---

## Daftar Isi
1. [Cara Mengakses & Menjalankan Proyek](#1-cara-mengakses--menjalankan-proyek)
2. [Panduan Navigasi Dashboard BI Interaktif](#2-panduan-navigasi-dashboard-bi-interaktif)
   - [Tab 1 — Executive Overview](#tab-1--executive-overview)
   - [Cara Menggunakan Filter Modul (`TelcoDirectB`)](#cara-menggunakan-filter-modul-telcodirectb)
   - [Tab 2 — Transaction Health & SKU](#tab-2--transaction-health--sku)
   - [Tab 3 — QC & Reconciliation Audit](#tab-3--qc--reconciliation-audit)
   - [Tab 4 — IncidentRCA & LogActivity](#tab-4--incidentrca--logactivity)
   - [Cara Menggunakan Filter `OwnerTeam` & Pencarian Insiden](#cara-menggunakan-filter-ownerteam--pencarian-insiden)
3. [Panduan Membuka Workbook Excel QC (8 Sheet)](#3-panduan-membuka-workbook-excel-qc-8-sheet)
4. [Cara Menjalankan Ulang Pipeline SQL & Python](#4-cara-menjalankan-ulang-pipeline-sql--python)
5. [Cara Menayangkan Dashboard ke GitHub Pages](#5-cara-menayangkan-dashboard-ke-github-pages)
6. [Tips Membaca Anomali & Alur Investigasi](#6-tips-membaca-anomali--alur-investigasi)

---

## 1. Cara Mengakses & Menjalankan Proyek

### Opsi A — Download ZIP dari GitHub (Paling Cepat)
1. Buka halaman repositori: `https://github.com/EkaPutra0856/digital-goods-reconciliation-analytics`.
2. Klik tombol hijau **`<> Code`** → pilih **`Download ZIP`**.
3. Ekstrak file ZIP ke folder di komputer Anda.
4. Buka folder `dashboard/`, lalu **klik dua kali `index.html`** — dashboard langsung tampil di browser tanpa internet maupun server tambahan.

### Opsi B — Clone via Git
```bash
git clone https://github.com/EkaPutra0856/digital-goods-reconciliation-analytics.git
cd digital-goods-reconciliation-analytics
```

Untuk membuka dashboard lewat server lokal (opsional):
```bash
python -m http.server 8788 --bind 127.0.0.1 --directory dashboard
```
Kemudian buka alamat `http://127.0.0.1:8788/` di browser.

### Tampilan Repositori GitHub

Tampilan repositori publik lengkap beserta daftar folder, tombol **`<> Code`**, dan bagian **Contributors** (hanya `EkaPutra0856`):

![Halaman Repositori GitHub](screenshots/07_github_repo.png)

---

## 2. Panduan Navigasi Dashboard BI Interaktif

Bagian *header* dashboard menyediakan tiga komponen utama:
- **Filter Module** (kanan atas): dropdown untuk memfilter seluruh metrik & visualisasi berdasarkan `All Modules (3)`, `TelcoAggA — Prepaid & Data`, `TelcoDirectB — Postpaid & Data`, atau `VoucherHubC — PLN / E-Wallet / Game`.
- **4 Tab Navigasi** (kiri atas): berpindah antar halaman analisis tanpa memuat ulang halaman.
- **KPI Strip** (6 kartu atas): selalu tampil di semua tab dan otomatis diperbarui saat **Filter Module** diubah.

> **Tip Interaksi:** arahkan kursor (*hover*) ke titik garis tren, potongan donut, atau batang grafik untuk memunculkan *tooltip* rincian angka harian/per kategori.

---

### Tab 1 — Executive Overview

Halaman ringkasan eksekutif untuk memantau performa transaksi secara menyeluruh dan membandingkan kualitas layanan vs kebersihan rekonsiliasi antar modul.

**Yang ditampilkan pada tampilan `All Modules (3)`:**
- **6 Kartu KPI Utama:** `54.432` transaksi, GTV `Rp 4.83B` (`Rp 4.834.590.000`), Success Rate `96.78%` (di bawah SLA 97,0%), Failure/Pending `2.13% / 1.09%`, Clean Match Rate `91.49%`, dan `LogActivity` SLA `97.30%` (selisih fee `Rp 3.40M`).
- **Daily Success Rate Trend vs Target SLA (97.0%):** titik oranye menandai hari terjadinya insiden; terlihat penurunan tajam pada 18–19 Nov (`INC-009` stock-out).
- **Channel Mix (Volume Share):** `MOBILE_APP` (`34.836` / `64.00%`), `AGENT_POS` (`11.913` / `21.89%`), `WEB_PORTAL` (`7.683` / `14.11%`).
- **Module Performance Scorecard:** tabel ringkas perbandingan `TelcoDirectB`, `TelcoAggA`, dan `VoucherHubC`.
- **Daily Transaction Volume & Failed Spikes:** lonjakan volume *payday* (tgl 1–2 & 25–27) dan batang merah untuk lonjakan transaksi gagal.

![Tab 1 Executive Overview - All Modules](screenshots/01_dashboard_overview_all.png)

---

### Cara Menggunakan Filter Modul (`TelcoDirectB`)

1. Klik dropdown **Filter Module** di pojok kanan atas *header*.
2. Pilih **`TelcoDirectB — Postpaid & Data`**.
3. Seluruh **KPI Strip**, **grafik tren SR harian**, **donut Channel Mix**, **Module Performance Scorecard**, dan **grafik volume harian** langsung tersaring khusus untuk `TelcoDirectB`:
   - Total Transaksi: `12.781` | GTV: `Rp 2.02B` (`Rp 2.017.950.000`)
   - Success Rate: `96.82%` | Clean Match Rate: **`86.35%`** (terendah dari 3 modul)
   - `LogActivity` SLA: `95.71%` | Fee Diff: `Rp 0`
   - Channel Mix: `MOBILE_APP` `64.48%`, `AGENT_POS` `21.50%`, `WEB_PORTAL` `14.02%`

![Tab 1 Executive Overview - Filter TelcoDirectB](screenshots/02_dashboard_filter_telcodirectb.png)

> Ubah kembali dropdown ke **`All Modules (3)`** sebelum membaca perbandingan lintas seluruh modul.

---

### Tab 2 — Transaction Health & SKU

Klik tab **`2. Transaction Health & SKU`** untuk menganalisis pola jam sibuk, pemulihan insiden stok, dan ketersediaan 18 SKU (`RefFeature`).

**Komponen utama:**
- **Hourly Failure Rate (00:00 – 23:00):** batang merah menandai *peak band* **18:00–21:00**, saat beban sistem memicu kenaikan `RC 68` (*timeout*) dan `RC 51` (*stock-out*).
- **INC-009 Recovery: VoucherHubC Stock-Out:** perbandingan *Pre-Incident* (16–17 Nov, SR `95.8%`, `RC 51` `1.4%`), *During Incident* (18–19 Nov, SR jatuh ke **`61.04%`**, `RC 51` **`36.2%`**, Lost GTV `Rp 10.750.000`), dan *Post-Incident* (20–21 Nov, SR pulih ke `96.12%`, `RC 51` `0.3%`).
- **Product & SKU Availability Monitor (18 SKUs):** diurutkan dari tingkat *stock-out* (`RC 51`) tertinggi; **`PLN-100`** menempati urutan teratas (`2.22%`, `65` trx `RC 51`, Lost GTV `Rp 6.500.000`).

![Tab 2 Transaction Health & SKU](screenshots/03_dashboard_health_sku.png)

---

### Tab 3 — QC & Reconciliation Audit

Klik tab **`3. QC & Reconciliation Audit`** untuk memeriksa hasil audit kualitas data dan rekonsiliasi antara `MasterCore` vs `PartnerAgg`.

**Komponen utama:**
- **Banner Peringatan Kritis (`CRITICAL QC ALERT`):** menyorot temuan **`208` baris *double match*** pada `2026-11-04` (`TelcoAggA`) dengan risiko kelebihan bayar **`Rp 11.530.000`** akibat `EnforceUnique1to1 = 0`.
- **SummaryRecon Balance Breakdown:** proporsi `50.149` *clean match*, `2.390` *unmatch core*, `2.272` *unmatch partner*, dan `208` *double match*.
- **Pending Aging Buckets (`GatewayLog`):** distribusi transaksi pending berdasarkan umur — terdapat **`112` transaksi > 24 jam (`SLA Breach`)** senilai `Rp 10.965.000`.
- **Fee Discrepancy Audit (`INC-002`):** 4 hari selisih fee (`2026-10-14` s.d. `2026-10-17`) di `TelcoAggA` akibat fee partner bernilai `NULL`/`0`.
- **Dirty Format Quarantine (`INC-003`):** daftar karantina **12 `SequenceNumber` non-numerik** + **2 baris trailer tanggal `NULL`**.
- **Control-Total Check (`SummaryData`):** membedakan file mitra terpotong (`PARTNER_FILE_TRUNCATED`, `-32.63%`), kegagalan ekstraksi core (`CORE_EXTRACTION_GAP`, `+55.82%`), dan *reload* duplikat (`DUPLICATE_INGESTION`, `208` dup reload).

![Tab 3 QC & Reconciliation Audit](screenshots/04_dashboard_qc_reconciliation.png)

---

### Tab 4 — IncidentRCA & LogActivity

Klik tab **`4. IncidentRCA & LogActivity`** untuk menelusuri peringkat 10 insiden operasional, bukti verifikasi sumber ke-3, dan rantai job yang terblokir.

**Komponen utama:**
- **Incident Financial Exposure (IDR):** diagram batang eksposur 10 insiden dari terbesar (`INC-005`: `Rp 92.55M`) hingga terkecil (`INC-002`: `Rp 3.40M`).
- **IncidentRCA Registry:** tabel lengkap berisi ID, tanggal, modul, *severity*, kategori, `OwnerTeam`, jumlah transaksi terdampak, eksposur IDR, MTTR, *root cause*, dan aksi pencegahan. Dilengkapi **kotak pencarian** dan **dropdown `OwnerTeam`**.
- **Loose-Join + `NetworkSwitchReport` Verification:** bukti perbandingan sisi Core (`C`), Partner (`P`), dan Switch (`S`) untuk memastikan sumber data yang korup pada `INC-001` & `INC-008`.
- **LogActivity Exceptions & Blocked Chains:** daftar rantai job `FAIL`/`TUNDA` akibat kegagalan langkah *upstream* (`ParseFile`, `GetFTP`, `GetCoreHist`).

![Tab 4 IncidentRCA & LogActivity](screenshots/05_dashboard_rca_logactivity.png)

---

### Cara Menggunakan Filter `OwnerTeam` & Pencarian Insiden

Di kartu **IncidentRCA Registry** (Tab 4):
1. Pilih tim pada dropdown **`All Owner Teams`** (misalnya **`PARTNER`**) untuk melihat daftar insiden yang menjadi tanggung jawab tim tersebut.
2. Pada contoh di bawah, filter `PARTNER` menyaring tabel menjadi **3 insiden**: `INC-001` (`Rp 23.500.000`), `INC-009` (`Rp 10.650.000`), dan `INC-004` (`Rp 8.385.000`).
3. Anda juga dapat mengetik kata kunci bebas pada kotak **`Cari kategori, gejala, root cause...`** (contoh: `stock`, `prefix`, `timeout`, `trailer`, atau `INC-006`) — pencarian dapat dikombinasikan dengan filter **Module** dan **OwnerTeam**.

![Tab 4 IncidentRCA - Filter OwnerTeam PARTNER](screenshots/06_dashboard_rca_filter_partner.png)

---

## 3. Panduan Membuka Workbook Excel QC (8 Sheet)

Buka file **`exports/Digital_Goods_QC_Reconciliation_Report.xlsx`** menggunakan Microsoft Excel atau LibreOffice Calc. Workbook ini berisi rumus aktif, *conditional formatting*, dan grafik bawaan yang terbagi ke dalam **8 sheet**:

| No | Nama Sheet | Isi Utama |
|---:|---|---|
| 1 | `Executive Summary` | Ringkasan KPI utama, target SLA, status performa, dan grafik eksekutif |
| 2 | `Daily Trend` | Tren harian 60 hari (volume, GTV, SR/FR/PR) |
| 3 | `Module & Channel` | Perbandingan performa 3 modul & 3 kanal transaksi |
| 4 | `Product Availability` | Monitoring 18 SKU (`RC 51`, `RC 68`, estimasi *lost GTV*) |
| 5 | `Hourly Peak Profile` | Profil jam sibuk 00:00–23:00 |
| 6 | `QC & Audit` | Audit *double match*, selisih fee, format kotor, *pending aging*, dan *control-total* |
| 7 | `LogActivity SLA` | Pelacakan SLA eksekusi job dan daftar exception |
| 8 | `Incident RCA` | Daftar lengkap 10 insiden, MTTR, *root cause*, dan rencana tindak lanjut lintas tim |

---

## 4. Cara Menjalankan Ulang Pipeline SQL & Python

File database `data/digital_goods_recon.db` (±41,5 MB) tidak disimpan di Git agar ukuran repositori tetap ringan. Untuk membuatnya ulang secara deterministik di komputer lokal:

```bash
# Opsional — hanya dibutuhkan jika ingin membangun ulang file Excel (.xlsx)
pip install -r requirements.txt

# 1. Buat database SQLite sintetis (±54.432 transaksi, 19 tabel)
python scripts/generate_dataset.py

# 2. Jalankan 17 query SQL (KPI, QC, RCA), uji integritas & ekspor 22 CSV + JSON
python scripts/run_analysis_and_export.py

# 3. Bangun ulang Workbook Excel QC 8 sheet (butuh openpyxl)
python scripts/build_excel_workbook.py

# 4. Bangun ulang Dashboard HTML interaktif offline
python scripts/build_dashboard_html.py
```

**Struktur Query SQL (`sql/`):**
- `01_schema.sql` — DDL 19 tabel dan indeks.
- `02_transaction_kpis.sql` — 6 query KPI transaksi & ketersediaan 18 SKU.
- `03_reconciliation_qc.sql` — 6 query audit *unmatch*, duplikasi, fee, format kotor, *aging*, dan SLA pipeline.
- `04_root_cause_analysis.sql` — 5 query RCA + verifikasi `NetworkSwitchReport`.
- `05_tsql_reference_patterns.sql` — pola referensi *read-only* SQL Server (T-SQL).

Untuk membangun ulang di **Looker Studio** atau **Power BI**, lihat panduan terpisah di [`docs/BI_DASHBOARD_GUIDE.md`](BI_DASHBOARD_GUIDE.md). Untuk laporan investigasi bisnis lengkap, lihat [`docs/CASE_STUDY_RCA.md`](CASE_STUDY_RCA.md).

---

## 5. Cara Menayangkan Dashboard ke GitHub Pages

Agar dashboard dapat dibuka langsung dari tautan publik (untuk CV, LinkedIn, atau rekruter):

1. Buka repositori `https://github.com/EkaPutra0856/digital-goods-reconciliation-analytics`.
2. Masuk ke tab **`Settings`** → menu samping **`Pages`**.
3. Pada bagian **Build and deployment**:
   - **Source:** pilih **`Deploy from a branch`**.
   - **Branch:** pilih **`main`**, folder **`/ (root)`**.
4. Klik **`Save`** dan tunggu ±1 menit.
5. Setelah aktif, tautan dashboard publik tersedia di:
   `https://ekaputra0856.github.io/digital-goods-reconciliation-analytics/dashboard/`

---

## 6. Tips Membaca Anomali & Alur Investigasi

Urutan cepat yang disarankan saat memeriksa performa menggunakan dashboard ini:
1. **Cek KPI & Tren (Tab 1):** lihat apakah *Success Rate* turun di bawah `97,0%` atau *Clean Match Rate* jatuh di bawah `98,0%`, lalu persempit menggunakan **Filter Module**.
2. **Bedakan Gangguan Produk vs Jam Sibuk (Tab 2):** cek apakah lonjakan gagal terkonsentrasi pada jam `18:00–21:00` atau SKU tertentu (`PLN_TOKEN` / `GAME_VOUCHER`).
3. **Pisahkan Masalah Rekonsiliasi (Tab 3):** periksa banner *double match*, umur *pending* > 24 jam, selisih fee, format kotor, dan tabel *Control-Total Check* untuk memastikan sumber gap.
4. **Tetapkan Akar Masalah & PIC (Tab 4):** cocokkan dengan `NetworkSwitchReport`, cek rantai `LogActivity` yang terblokir, lalu filter `OwnerTeam` untuk membagi tindak lanjut ke tim terkait.

---

*Disusun oleh **Eka Putra** menggunakan 100% data sintetis.*
