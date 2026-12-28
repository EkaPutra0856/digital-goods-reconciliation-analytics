# Panduan Membangun Dashboard di Looker Studio & Power BI

- **Penyusun:** Eka Putra
- **Sumber Data:** 22 file CSV bersih di folder `exports/` (dihasilkan oleh `scripts/run_analysis_and_export.py`)

Panduan ringkas ini membantu membangun ulang dashboard **ReconPortal** (`54.432` transaksi) di **Looker Studio** atau **Power BI Desktop** agar konsisten dengan `dashboard/index.html` dan `exports/Digital_Goods_QC_Reconciliation_Report.xlsx`.

---

## 1. File CSV yang Diimpor

| Nama File | Fungsi Visualisasi | Join Key |
|---|---|---|
| `dashboard_daily_module.csv` | KPI utama, tren harian SR/FR/PR & volume per modul | `txn_date`, `module_name` |
| `kpi_module_performance.csv` | Scorecard `TelcoAggA`, `TelcoDirectB`, `VoucherHubC` | `module_name` |
| `kpi_product_availability.csv` | Monitor 18 SKU (`RefFeature`) & `est_lost_gtv_stockout_idr` | `module_name`, `feature_code` |
| `dashboard_hourly_module.csv` | Bar chart / heatmap jam sibuk (00:00–23:00) | `module_name`, `txn_hour` |
| `kpi_channel_performance.csv` | Donut chart kanal (`MOBILE_APP`, `AGENT_POS`, `WEB_PORTAL`) | Mandiri |
| `dashboard_recon_module_daily.csv` | Breakdown `SummaryRecon` (`QtyTxnMatch`, `UnmatchCore`, `UnmatchPartner`) | `data_date`, `module_name` |
| `qc_pending_aging_buckets.csv` | Aging pending (`<1j`, `1–6j`, `6–24j`, `>24j SLA Breach`) | `module_name` |
| `qc_fee_discrepancy_audit.csv` | Tabel audit selisih/NULL fee (`INC-002`) | `txn_date`, `module_name` |
| `qc_dirty_format_anomalies.csv` | Tabel karantina 14 baris kotor `PartnerAgg` (`INC-003`) | Mandiri |
| `rca_truncation_vs_extraction_gap.csv` | Uji control total `SummaryData` (`INC-004`, `INC-006`, `INC-010`) | `txn_date`, `module_name` |
| `rca_loose_join_key_mismatch.csv` | Bukti `NetworkSwitchReport` (`INC-001`, `INC-008`) | `txn_date`, `module_name` |
| `qc_pipeline_sla_exceptions.csv` | Rantai job `LogActivity` FAIL/TUNDA | `data_date`, `module_name` |
| `rca_incident_impact_ranking.csv` | Ranking 10 insiden `IncidentRCA`, MTTR & `owner_team` | `module_name`, `incident_id` |

---

## 2. Rumus Calculated Field (Looker Studio) & Measures (Power BI DAX)

### Looker Studio
- **Success Rate (%)**: `SUM(success_txn) / SUM(total_txn)` (format: Percent, 2 desimal)
- **Failure Rate (%)**: `SUM(failed_txn) / SUM(total_txn)`
- **Pending Rate (%)**: `SUM(pending_txn) / SUM(total_txn)`
- **Clean Match Rate (%)**: `SUM(qty_match) / (SUM(qty_match) + SUM(qty_unmatch_core) + SUM(qty_unmatch_partner))`
- **Traffic Band**: `CASE WHEN txn_hour >= 18 AND txn_hour <= 21 THEN "PEAK" ELSE "OFF_PEAK" END`

### Power BI (DAX)
```dax
Total Txn = SUM(dashboard_daily_module[total_txn])
Total GTV = SUM(dashboard_daily_module[total_gtv_idr])
Success Rate = DIVIDE(SUM(dashboard_daily_module[success_txn]), [Total Txn], 0)
Failure Rate = DIVIDE(SUM(dashboard_daily_module[failed_txn]), [Total Txn], 0)
Pending Rate = DIVIDE(SUM(dashboard_daily_module[pending_txn]), [Total Txn], 0)
Clean Match Rate =
    DIVIDE(
        SUM(dashboard_recon_module_daily[qty_match]),
        SUM(dashboard_recon_module_daily[qty_match])
          + SUM(dashboard_recon_module_daily[qty_unmatch_core])
          + SUM(dashboard_recon_module_daily[qty_unmatch_partner]),
        0
    )
SLA Status = IF([Success Rate] >= 0.97, "On Target", "Below SLA")
```

---

## 3. Tata Letak 4 Halaman

1. **Executive Overview** — Filter global `module_name` + tanggal, 6 KPI card, garis tren SR harian (garis target `97%`), donut channel, scorecard modul.
2. **Transaction Health & SKU** — Bar chart failure rate per jam (merah jam `18–21`), tabel 18 SKU (`stockout_rate_pct >= 2%` merah), grafik pemulihan `INC-009`.
3. **QC & Reconciliation Audit** — Alert `INC-006` (208 double match), grafik saldo `SummaryRecon`, chart *pending aging* (`>24h` merah), tabel fee audit, dirty format, dan *control-total check*.
4. **IncidentRCA & LogActivity** — Bar chart eksposur IDR 10 insiden, tabel filter `owner_team`, bukti `NetworkSwitchReport`, dan tabel rantai job `FAIL`/`TUNDA`.

---

## 4. Tips Berbagi Link Publik
Upload CSV via konektor **File Upload** (format kolom tanggal `YYYY-MM-DD`, nilai nominal IDR), gunakan palet konsisten (`#0F172A`, `#1D4ED8`, `#16A34A`, `#D97706`, `#DC2626`), lalu bagikan tautan *view-only* di CV dan profil LinkedIn/GitHub.
