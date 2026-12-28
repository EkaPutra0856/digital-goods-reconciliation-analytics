# Laporan Case Study & Root Cause Analysis (RCA)
## Monitoring Transaksi Digital Goods, Quality Control & Rekonsiliasi — ReconPortal

- **Penyusun:** Eka Putra
- **Periode Analisis:** 1 Oktober 2026 – 29 November 2026 (60 hari)
- **Cakupan Data:** Dataset sintetis 100% aman & disamarkan tipis (**54.432 transaksi `GatewayLog`**, **50.149 `MasterCoreMatch`**, **50.357 `PartnerAggMatch`**, **2.390 `MasterCore` unmatch**, **2.274 `PartnerAgg` unmatch**, **4.367 `NetworkSwitchReport`**, **1.260 baris `LogActivity`**, **10 `IncidentRCA`**)
- **Alat:** SQLite 3 (plus pola *read-only* T-SQL / SQL Server), Python, Microsoft Excel, Dashboard HTML Interaktif Offline

---

## 1. Ringkasan Eksekutif

Selama 60 hari operasional, platform **ReconPortal** memantau **54.432 transaksi Digital Goods** lintas 3 modul (`TelcoAggA`, `TelcoDirectB`, `VoucherHubC`) dengan total *Gross Transaction Value* (**GTV**) sebesar **Rp 4.834.590.000** dan estimasi pendapatan biaya admin/surcharge sebesar **Rp 126.011.500**.

| Indikator Utama | Hasil Aktual | Target / SLA | Status |
|---|---|---|---|
| Success Rate (SR) | **96,78%** (52.679 trx) | ≥ 97,00% | Perlu Perbaikan |
| Failure Rate (FR) | **2,13%** (1.162 trx) | ≤ 1,50% | Perlu Perbaikan |
| Pending Rate (PR) | **1,09%** (591 trx; **112 trx > 24 jam**) | ≤ 1,00% | Perlu Perbaikan |
| Clean Recon Match Rate | **91,49%** (50.149 match / 2.390 unmatch core / 2.272 unmatch partner) | ≥ 98,00% | Kritis |
| Double Match (`PartnerAggMatch`) | **208 baris** (risiko **Rp 11.530.000**) | 0 baris | Kritis |
| Fee Variance (`INC-002`) | **Rp 3.402.000** (1.609 trx terdampak) | Rp 0 | Perlu Tindakan |
| `LogActivity` On-Time SLA | **97,30%** (34 step FAIL/TUNDA dari 1.260) | ≥ 99,00% | Perlu Perbaikan |
| Total Eksposur 10 Insiden | **Rp 263.707.000** (4.291 trx terdampak) | — | Terdokumentasi |

### Temuan Bisnis Paling Kontras
Kualitas layanan transaksi (*customer-facing*) berbeda arah dari kebersihan rekonsiliasi (*back-office settlement*):
- **`TelcoAggA` (Prepaid & Data Package)** memiliki **Success Rate tertinggi (97,55%)**, tetapi menghadapi **6 dari 10 insiden operasional** termasuk 208 baris *double match*, Rp 3,40 juta selisih fee, format error 3 hari, file terpotong, prefix mismatch, dan timeout `GetCoreHist` (**Clean Match Rate 89,37%**).
- **`TelcoDirectB` (Postpaid & Mobile Data)** menyumbang GTV terbesar (**Rp 2,018 miliar / 41,7%**) namun mencatat **Clean Match Rate terendah (86,35%)** akibat keterlambatan file akhir pekan (`INC-005`) dan mismatch token Postpaid (`INC-008`) — menyumbang **Rp 144,60 juta / 54,8%** dari total eksposur insiden.
- **`VoucherHubC` (PLN Token, E-Wallet, Game Voucher)** memiliki **Clean Match Rate tertinggi (99,52%)**, tetapi **Success Rate terendah (95,52%)** karena *out-of-stock* (`RC 51`) dan *timeout* (`RC 68`) pada jam sibuk sore-malam.

---

## 2. Metodologi Investigasi

1. **Performance Monitoring (`02_transaction_kpis.sql`):** Memantau *Success/Failure/Pending Rate* dari `GatewayLog`, tren harian & *rolling 7-day SR*, profil jam sibuk (`18:00–21:00`), distribusi kanal (`MOBILE_APP` 64,00%, `AGENT_POS` 21,89%, `WEB_PORTAL` 14,11%), dan ketersediaan 18 SKU (`RefFeature`).
2. **Quality Control & Audit (`03_reconciliation_qc.sql`):** Mendeteksi anomali langsung dari tabel mentah:
   - *Double-match* `1:N` pada `PartnerAggMatch` (`GROUP BY MasterCoreMatchID HAVING COUNT(*) > 1`).
   - Selisih & nilai `NULL`/`0` fee (`MasterCoreMatch` vs `PartnerAggMatch`).
   - Validator `SequenceNumber` non-numerik dan trailer tanggal `NULL` pada `PartnerAgg`.
   - *Aging* pending dari `GatewayLog` (`<1j`, `1–6j`, `6–24j`, `>24j SLA Breach`).
   - Pelacakan rantai job `FAIL`/`TUNDA` pada `LogActivity`.
3. **Root Cause Analysis (`04_root_cause_analysis.sql`):** Menggunakan *loose-join* + **sumber ke-3 (`NetworkSwitchReport`)** untuk membuktikan sisi mana yang korup pada `INC-001` & `INC-008`, uji *control total* pada `SummaryData` untuk membedakan file terpotong vs kegagalan ekstraksi core, serta evaluasi *pre/during/post* insiden `INC-009`.

---

## 3. Ringkasan 10 Insiden & Analisis Akar Masalah (Urut Eksposur IDR)

| Rank | ID | Periode | Modul | Kategori | Owner | Trx | Eksposur (IDR) | MTTR | Ringkasan Akar Masalah |
|---|---|---|---|---|---|---:|---:|---:|---|
| 1 | `INC-005` | 30 Okt – 1 Nov | `TelcoDirectB` | `FILE_DELAY` | OPERATIONS | 606 | Rp 92.550.000 | 52,0 j | File SFTP akhir pekan terlambat >48 jam; tidak ada auto-rerun saat file tiba (`HELD_DELAY`). |
| 2 | `INC-008` | 12 – 13 Nov | `TelcoDirectB` | `KEY_MISMATCH` | PRODUCT_ENG | 215 | Rp 52.050.000 | 15,0 j | Perubahan API Postpaid: `MasterCore.DebitAcct` 15 digit vs `PartnerAgg.CardToken` 12 digit. |
| 3 | `INC-003` | 20 – 22 Okt | `TelcoAggA` | `DATA_FORMAT` | DATA_QC | 772 | Rp 43.775.000 | 18,5 j | 12 `SequenceNumber` non-numerik + 2 trailer NULL di `PartnerAgg` memblokir batch 3 hari. |
| 4 | `INC-001` | 8 Okt | `TelcoAggA` | `KEY_MISMATCH` | PARTNER | 405 | Rp 23.500.000 | 5,5 j | Prefix `CardToken` mitra korup (`7700-` vs `9999-`); `NetworkSwitchReport` buktikan core benar. |
| 5 | `INC-006` | 4 Nov | `TelcoAggA` | `DUPLICATE_DATA` | DATA_QC | 208 | Rp 11.530.000 | 7,0 j | File reload masuk ulang dengan `ParamJoin.EnforceUnique1to1 = 0` → `1:2` double match. |
| 6 | `INC-009` | 18 – 19 Nov | `VoucherHubC` | `STOCK_OUT` | PARTNER | 117 | Rp 10.650.000 | 3,5 j | Stok `PLN_TOKEN` & `GAME_VOUCHER` habis di jam 16:00–22:00 (SR harian jatuh ke **61,04%**). |
| 7 | `INC-007` | 9 – 10 Nov | `TelcoDirectB` | `CUTOFF_GAP` | PRODUCT_ENG | 67 | Rp 9.900.000 | 12,0 j | Cutoff mitra pukul 20:00 vs pencatatan core 23:59 menggantungkan transaksi malam. |
| 8 | `INC-004` | 26 Okt | `TelcoAggA` | `INCOMPLETE_FILE` | PARTNER | 152 | Rp 8.385.000 | 9,0 j | File SFTP terpotong (**-154 baris / -32,63%** total unmatch core hari itu). |
| 9 | `INC-010` | 23 Nov | `TelcoAggA` | `EXTRACTION_GAP` | OPERATIONS | 140 | Rp 7.965.000 | 6,5 j | `GetCoreHist` timeout di 65% batch; 140 baris hilang dari staging core (`+139` net delta). |
| 10 | `INC-002` | 14 – 17 Okt | `TelcoAggA` | `FEE_ERROR` | PRODUCT_ENG | 1.609 | Rp 3.402.000 | 28,0 j | `ParamJoin 4601` (`UpdatePartnerAgg`) berjalan sebelum `BookDate` terisi → fee NULL/0. |

### Bukti Diagnostik Kunci dari SQL
- **Verifikasi Sumber ke-3 (`rca_loose_join_key_mismatch.csv`):**
  - `2026-10-08 TelcoAggA` (`PREPAID` 233 + `DATA_PACKAGE` 172 = **405 pasangan / Rp 23,50 juta**): `MasterCore` = `9999-XXXX-*`, `PartnerAgg` = `7700-XXXX-*`, **`NetworkSwitchReport` = `9999-XXXX-*`** → terkonfirmasi *PARTNER_PREFIX_CORRUPTION*.
  - `2026-11-12..13 TelcoDirectB POSTPAID` (107 + 108 = **215 pasangan / Rp 52,05 juta**): `MasterCore` 15 digit vs `PartnerAgg` 12 digit → terkonfirmasi *TOKEN_LENGTH_MISMATCH*.
- **Kontrol Total (`rca_truncation_vs_extraction_gap.csv`):**
  - `2026-10-26 TelcoAggA`: Core 472 vs Partner 318 (**-154 baris / -32,63%**) → `PARTNER_FILE_TRUNCATED` (`INC-004` 152 + 2 *organic missing*).
  - `2026-11-23 TelcoAggA`: Core 249 vs Partner 388 (**+139 net / +55,82%**) → `CORE_EXTRACTION_GAP` (`INC-010` 140 - 1 *organic missing*).
  - `2026-11-04 TelcoAggA`: Core 400 vs Partner raw 608 / unik 400 (**208 reload duplikat**) → `DUPLICATE_INGESTION`.
- **Pending Aging > 24 Jam (`qc_pending_aging_buckets.csv`):**
  - Total **112 transaksi** melewati SLA 24 jam dengan dana tertahan **Rp 10.965.000** (`TelcoAggA`: 50 trx / 21,37%, `TelcoDirectB`: 30 trx / 19,87%, `VoucherHubC`: 32 trx / 15,53%).
- **Pemulihan Stok (`rca_stockout_recovery_comparison.csv` — 24 jam penuh `PLN_TOKEN` & `GAME_VOUCHER`):**
  - Pre-Incident (16–17 Nov): SR **95,80%** | RC 51 **1,40%** | Lost GTV **Rp 250.000**
  - Saat Insiden (18–19 Nov): SR **61,04%** | RC 51 **36,20%** | Lost GTV **Rp 10.750.000** *(117 trx/Rp 10,65 juta pada jendela puncak 16:00–22:00 + 1 trx organik)*
  - Pasca Pemulihan (20–21 Nov): SR **96,12%** | RC 51 **0,30%** | Lost GTV **Rp 50.000**

---

## 4. Rekomendasi Tindak Lanjut Lintas Tim

| Tim | Aksi Prioritas | Target Dampak |
|---|---|---|
| **Data QC** | Wajibkan `EnforceUnique1to1 = 1` di seluruh `ParamJoin`, idempotency check nama file, *Control-Total Gate* sebelum settlement, dan karantina baris non-numerik/trailer NULL di `ParseFile`. | Hilangkan risiko *double settlement* (`INC-006`) & hentikan blokir batch (`INC-003`). |
| **Operations** | Pasang alert SLA H+1 pukul 10:00 + auto-rerun berbasis kedatangan file SFTP; tambahkan pengecekan row-count sumber vs staging setelah `GetCoreHist`. | Pangkas MTTR `INC-005` dari 52 jam → < 4 jam & cegah `INC-010`. |
| **Partner** | Terapkan notifikasi perubahan format file H-7 & validasi prefix `CardToken` terhadap `RefCardBin`; aktifkan *low-stock alert* (< 15%) untuk `PLN_TOKEN` & `GAME_VOUCHER`. | Cegah `INC-001`, `INC-004`, dan angkat SR `VoucherHubC` > 97%. |
| **Product / Engineering** | Wajibkan *regression test* kontrak data rekonsiliasi sebelum rilis API, perbaiki urutan `ParamFeatureDep` untuk `UpdatePartnerAgg`, terapkan *smart failover routing*, dan *cross-day windowing* (T vs T+1). | Tutup celah `INC-002`, `INC-007`, `INC-008`, dan lindungi GTV jam sibuk. |
| **Sales & Support** | Integrasikan status ketersediaan SKU ke kanal agent/sales dan prioritaskan eskalasi tiket pending > 24 jam (112 transaksi / Rp 10,97 juta). | Turunkan komplain berulang & percepat penyelesaian pelanggan. |

---

## 5. Catatan Kerahasiaan
Seluruh nama modul, akun/kartu (`9999-XXXX-*`, `8888-XXXX-*`), nomor HP (`08XX-XXXX-*`), dan **54.432 transaksi** pada proyek ini adalah **100% data sintetis** yang dihasilkan secara deterministik oleh `scripts/generate_dataset.py` tanpa data nasabah maupun informasi rahasia perusahaan mana pun.
