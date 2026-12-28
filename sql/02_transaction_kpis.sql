-- ============================================================================
-- 02_transaction_kpis.sql
-- Digital Goods Transaction Performance Monitoring (SQLite 3.37+)
-- Author  : Eka Putra
-- Purpose : Monitor success/failure/pending rates, rolling 7-day trends,
--           module & channel performance, peak-hour risk, and SKU availability.
-- ============================================================================

-- @query: kpi_executive_overview
-- 1. Executive KPI Scorecard (60 days: 2026-10-01 to 2026-11-29)
WITH gw AS (
    SELECT
        COUNT(*) AS total_txn,
        SUM(TxnAmt) AS total_gtv_idr,
        SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
        SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
        SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
        SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN TxnAmt ELSE 0 END) AS success_gtv_idr,
        SUM(CASE WHEN TxnStatus = 'FAILED'  THEN TxnAmt ELSE 0 END) AS failed_gtv_idr,
        SUM(CASE WHEN TxnStatus = 'PENDING' THEN TxnAmt ELSE 0 END) AS pending_gtv_idr,
        SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN SurchargeFee + AdminFee ELSE 0 END) AS est_fee_revenue_idr,
        AVG(CASE WHEN TxnStatus = 'SUCCESS' THEN ResponseTimeMs END) AS avg_success_rt_ms
    FROM GatewayLog
),
sr AS (
    SELECT
        SUM(QtyTxnMatch) AS qty_match,
        SUM(QtyTxnUnmatchCore) AS qty_unmatch_core,
        SUM(QtyTxnUnmatchPartner) AS qty_unmatch_partner
    FROM SummaryRecon
),
sd AS (
    SELECT
        SUM((TotalFeeSurchargeCore + TotalFeeAdminCore) - (TotalFeeSurchargePartner + TotalFeeAdminPartner)) AS fee_variance_raw,
        SUM(DoubleMatchCount) AS double_match_cnt
    FROM SummaryData
),
la AS (
    SELECT
        COUNT(*) AS total_jobs,
        SUM(CASE WHEN FlagDone = 1 THEN 1 ELSE 0 END) AS done_jobs
    FROM LogActivity
)
SELECT
    gw.total_txn,
    gw.success_txn,
    gw.failed_txn,
    gw.pending_txn,
    ROUND(gw.success_txn * 100.0 / gw.total_txn, 2) AS success_rate_pct,
    ROUND(gw.failed_txn * 100.0 / gw.total_txn, 2)  AS failure_rate_pct,
    ROUND(gw.pending_txn * 100.0 / gw.total_txn, 2) AS pending_rate_pct,
    gw.total_gtv_idr,
    gw.success_gtv_idr,
    gw.failed_gtv_idr,
    gw.pending_gtv_idr,
    gw.est_fee_revenue_idr,
    ROUND(gw.avg_success_rt_ms, 1) AS avg_success_rt_ms,
    sr.qty_match,
    sr.qty_unmatch_core,
    sr.qty_unmatch_partner,
    ROUND(sr.qty_match * 100.0 / (sr.qty_match + sr.qty_unmatch_core + sr.qty_unmatch_partner), 2) AS clean_recon_match_pct,
    sd.double_match_cnt,
    (SELECT COALESCE(SUM((m.SurchargeFee + m.AdminFee) - (COALESCE(p.SurchargeFee,0) + COALESCE(p.AdminFee,0))), 0)
       FROM MasterCoreMatch m
       JOIN PartnerAggMatch p ON p.MasterCoreMatchID = m.ID AND p.IsDuplicateRow = 0
      WHERE (COALESCE(p.SurchargeFee,0) + COALESCE(p.AdminFee,0)) != (m.SurchargeFee + m.AdminFee)) AS total_fee_diff_idr,
    ROUND(la.done_jobs * 100.0 / la.total_jobs, 2) AS pipeline_on_time_pct
FROM gw
CROSS JOIN sr
CROSS JOIN sd
CROSS JOIN la;

-- @query: kpi_daily_trend
-- 2. Daily Transaction Trend with 7-Day Rolling Success Rate & DoD Volume Change
WITH daily AS (
    SELECT
        TxnDate AS txn_date,
        COUNT(*) AS total_txn,
        SUM(TxnAmt) AS total_gtv_idr,
        SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
        SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
        SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
        SUM(CASE WHEN ResponseCode = '51' THEN 1 ELSE 0 END) AS out_of_stock_txn,
        SUM(CASE WHEN ResponseCode = '68' THEN 1 ELSE 0 END) AS timeout_txn,
        ROUND(AVG(ResponseTimeMs), 1) AS avg_rt_ms
    FROM GatewayLog
    GROUP BY TxnDate
)
SELECT
    txn_date,
    total_txn,
    total_gtv_idr,
    success_txn,
    failed_txn,
    pending_txn,
    out_of_stock_txn,
    timeout_txn,
    ROUND(success_txn * 100.0 / total_txn, 2) AS success_rate_pct,
    ROUND(failed_txn * 100.0 / total_txn, 2)  AS failure_rate_pct,
    ROUND(pending_txn * 100.0 / total_txn, 2) AS pending_rate_pct,
    ROUND(AVG(success_txn * 100.0 / total_txn) OVER (
        ORDER BY txn_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_7d_sr_pct,
    ROUND((total_txn - LAG(total_txn) OVER (ORDER BY txn_date)) * 100.0
          / NULLIF(LAG(total_txn) OVER (ORDER BY txn_date), 0), 2) AS dod_volume_chg_pct,
    avg_rt_ms
FROM daily
ORDER BY txn_date;

-- @query: kpi_module_performance
-- 3. Module Scorecard (TelcoAggA / TelcoDirectB / VoucherHubC)
WITH txn_stats AS (
    SELECT
        Module,
        COUNT(*) AS total_txn,
        SUM(TxnAmt) AS total_gtv_idr,
        SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
        SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
        SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
        SUM(CASE WHEN ResponseCode = '51' THEN 1 ELSE 0 END) AS stockout_txn,
        SUM(CASE WHEN ResponseCode = '68' THEN 1 ELSE 0 END) AS timeout_txn,
        ROUND(AVG(ResponseTimeMs), 1) AS avg_rt_ms,
        SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN SurchargeFee + AdminFee ELSE 0 END) AS fee_revenue_idr
    FROM GatewayLog
    GROUP BY Module
),
recon_stats AS (
    SELECT
        Module,
        SUM(QtyTxnMatch) AS qty_match,
        SUM(QtyTxnUnmatchCore) AS qty_unmatch_core,
        SUM(QtyTxnUnmatchPartner) AS qty_unmatch_partner
    FROM SummaryRecon
    GROUP BY Module
),
fee_gap AS (
    SELECT
        m.Module,
        SUM((m.SurchargeFee + m.AdminFee) - (COALESCE(p.SurchargeFee,0) + COALESCE(p.AdminFee,0))) AS fee_diff_idr
    FROM MasterCoreMatch m
    JOIN PartnerAggMatch p ON p.MasterCoreMatchID = m.ID AND p.IsDuplicateRow = 0
    WHERE (COALESCE(p.SurchargeFee,0) + COALESCE(p.AdminFee,0)) != (m.SurchargeFee + m.AdminFee)
    GROUP BY m.Module
),
dup_cnt AS (
    SELECT Module, SUM(DoubleMatchCount) AS dup_rows FROM SummaryData GROUP BY Module
)
SELECT
    t.Module AS module_name,
    t.total_txn,
    t.total_gtv_idr,
    t.success_txn,
    t.failed_txn,
    t.pending_txn,
    ROUND(t.success_txn * 100.0 / t.total_txn, 2) AS success_rate_pct,
    ROUND(t.failed_txn * 100.0 / t.total_txn, 2)  AS failure_rate_pct,
    ROUND(t.pending_txn * 100.0 / t.total_txn, 2) AS pending_rate_pct,
    t.stockout_txn,
    t.timeout_txn,
    t.avg_rt_ms,
    t.fee_revenue_idr,
    r.qty_match,
    r.qty_unmatch_core,
    r.qty_unmatch_partner,
    ROUND(r.qty_match * 100.0 / (r.qty_match + r.qty_unmatch_core + r.qty_unmatch_partner), 2) AS clean_match_rate_pct,
    COALESCE(d.dup_rows, 0) AS double_match_rows,
    COALESCE(f.fee_diff_idr, 0) AS fee_diff_idr
FROM txn_stats t
JOIN recon_stats r ON r.Module = t.Module
LEFT JOIN fee_gap f ON f.Module = t.Module
LEFT JOIN dup_cnt d ON d.Module = t.Module
ORDER BY t.total_gtv_idr DESC;

-- @query: kpi_product_availability
-- 4. Product & SKU Availability Monitor (18 SKUs ranked by Out-of-Stock RC 51)
SELECT
    rf.SubModule AS product_category,
    rf.FeatureCode AS feature_code,
    rf.FeatureName AS feature_name,
    rf.Module AS module_name,
    rf.Denomination AS denomination,
    COUNT(*) AS total_txn,
    SUM(g.TxnAmt) AS total_gtv_idr,
    SUM(CASE WHEN g.TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
    SUM(CASE WHEN g.TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
    SUM(CASE WHEN g.TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
    SUM(CASE WHEN g.ResponseCode = '51' THEN 1 ELSE 0 END) AS out_of_stock_cnt,
    SUM(CASE WHEN g.ResponseCode = '68' THEN 1 ELSE 0 END) AS timeout_cnt,
    SUM(CASE WHEN g.ResponseCode = '51' THEN g.TxnAmt ELSE 0 END) AS est_lost_gtv_stockout_idr,
    ROUND(SUM(CASE WHEN g.TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    ROUND(SUM(CASE WHEN g.ResponseCode = '51' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS stockout_rate_pct,
    ROUND(AVG(g.ResponseTimeMs), 1) AS avg_rt_ms
FROM GatewayLog g
JOIN RefFeature rf ON rf.FeatureCode = g.FeatureCode
GROUP BY rf.SubModule, rf.FeatureCode, rf.FeatureName, rf.Module, rf.Denomination
ORDER BY stockout_rate_pct DESC, failed_txn DESC;

-- @query: kpi_hourly_peak_profile
-- 5. Hourly Traffic, Failure Rate, and Latency Profile (00:00 - 23:00)
SELECT
    TxnHour AS txn_hour,
    CASE WHEN TxnHour BETWEEN 18 AND 21 THEN 'PEAK' ELSE 'OFF_PEAK' END AS traffic_band,
    COUNT(*) AS total_txn,
    SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
    SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
    SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
    SUM(CASE WHEN ResponseCode = '51' THEN 1 ELSE 0 END) AS out_of_stock_cnt,
    SUM(CASE WHEN ResponseCode = '68' THEN 1 ELSE 0 END) AS timeout_cnt,
    ROUND(SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    ROUND(SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS failure_rate_pct,
    ROUND(AVG(ResponseTimeMs), 1) AS avg_rt_ms
FROM GatewayLog
GROUP BY TxnHour
ORDER BY TxnHour;

-- @query: kpi_channel_performance
-- 6. Channel Performance Breakdown (MOBILE_APP / AGENT_POS / WEB_PORTAL)
SELECT
    Channel AS channel,
    COUNT(*) AS total_txn,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS volume_share_pct,
    SUM(TxnAmt) AS total_gtv_idr,
    SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN TxnAmt ELSE 0 END) AS success_gtv_idr,
    ROUND(AVG(TxnAmt), 0) AS avg_ticket_size_idr,
    ROUND(SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    ROUND(SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS failure_rate_pct,
    ROUND(SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS pending_rate_pct,
    ROUND(AVG(ResponseTimeMs), 1) AS avg_rt_ms
FROM GatewayLog
GROUP BY Channel
ORDER BY total_txn DESC;
