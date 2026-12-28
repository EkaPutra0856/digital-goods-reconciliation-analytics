-- ============================================================================
-- 04_root_cause_analysis.sql
-- Root Cause Analysis (RCA) & Operational Recovery Diagnostics
-- Author  : Eka Putra
-- Purpose : Diagnose two-sided unmatch via loose join + NetworkSwitchReport
--           third-source verification, separate truncation vs extraction gap,
--           verify evening cutoff drift, rank incident IDR exposure, and
--           measure pre/during/post stock-out recovery.
-- ============================================================================

-- @query: rca_loose_join_key_mismatch
-- 1. Loose-Join + Third-Source Verification (MasterCore vs PartnerAgg vs NetworkSwitchReport)
-- Proves which side corrupted the key token for INC-001 & INC-008!
SELECT
    mc.TxnDate AS txn_date,
    mc.Module AS module_name,
    rf.SubModule AS product_category,
    COUNT(*) AS recoverable_pairs,
    SUM(mc.DebitAmt) AS recoverable_gtv_idr,
    LENGTH(mc.DebitAcct) AS core_acct_len,
    LENGTH(pa.CardToken) AS partner_card_len,
    MIN(mc.DebitAcct) AS sample_core_acct,
    MIN(pa.CardToken) AS sample_partner_card,
    MIN(nsr.CardToken) AS third_source_truth,
    CASE
        WHEN LENGTH(mc.DebitAcct) != LENGTH(pa.CardToken)
            THEN 'TOKEN_LENGTH_MISMATCH (API Contract Drift)'
        WHEN mc.DebitAcct = nsr.CardToken AND pa.CardToken != nsr.CardToken
            THEN 'PARTNER_PREFIX_CORRUPTION (Core Verified True)'
        ELSE 'OTHER_KEY_DRIFT'
    END AS diagnosed_key_defect
FROM MasterCore mc
JOIN PartnerAgg pa
  ON pa.Module = mc.Module
 AND pa.TxnDate = mc.TxnDate
 AND pa.Amount = mc.DebitAmt
 AND pa.PhoneToken = mc.PhoneToken
 AND pa.SequenceNumber = mc.SequenceNumber
JOIN NetworkSwitchReport nsr
  ON nsr.ExternalID = mc.ExternalID
JOIN RefFeature rf ON rf.FeatureCode = mc.FeatureCode
WHERE mc.DebitAcct != pa.CardToken
GROUP BY
    mc.TxnDate, mc.Module, rf.SubModule,
    LENGTH(mc.DebitAcct), LENGTH(pa.CardToken),
    (mc.DebitAcct = nsr.CardToken AND pa.CardToken != nsr.CardToken)
ORDER BY recoverable_pairs DESC, mc.TxnDate;

-- @query: rca_incident_impact_ranking
-- 2. Incident Business Impact Ranking (Volume, IDR Exposure, MTTR & Owner Team)
SELECT
    IncidentID AS incident_id,
    StartDate AS start_date,
    EndDate AS end_date,
    Module AS module_name,
    Severity AS severity,
    Category AS category,
    OwnerTeam AS owner_team,
    Status AS status,
    AffectedTxnCount AS affected_txn_count,
    ImpactedAmountIDR AS impacted_amount_idr,
    MTTRHours AS mttr_hours,
    ROUND(ImpactedAmountIDR * 100.0 / SUM(ImpactedAmountIDR) OVER (), 2) AS share_of_impact_pct,
    RANK() OVER (ORDER BY ImpactedAmountIDR DESC) AS impact_rank_idr,
    SymptomSummary AS symptom_summary,
    RootCause AS root_cause,
    CorrectiveAction AS corrective_action,
    PreventiveAction AS preventive_action
FROM IncidentRCA
ORDER BY ImpactedAmountIDR DESC;

-- @query: rca_cutoff_evening_gap
-- 3. Evening Cutoff Window Diagnostic (TelcoDirectB >= 20:00 Local Time)
SELECT
    g.TxnDate AS txn_date,
    g.Module AS module_name,
    CASE WHEN g.TxnHour >= 20 THEN 'EVENING (>=20:00)' ELSE 'DAYTIME (<20:00)' END AS time_window,
    COUNT(*) AS gateway_success_txns,
    SUM(CASE WHEN mc.UnmatchReason = 'CUTOFF_GAP' THEN 1 ELSE 0 END) AS cutoff_unmatch_cnt,
    SUM(CASE WHEN mc.ID IS NOT NULL THEN 1 ELSE 0 END) AS total_unmatch_core_cnt,
    ROUND(SUM(CASE WHEN mc.ID IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS unmatch_rate_pct
FROM GatewayLog g
LEFT JOIN MasterCore mc ON mc.ExternalID = g.ExternalID
WHERE g.Module = 'TelcoDirectB'
  AND g.TxnStatus = 'SUCCESS'
  AND g.TxnDate BETWEEN '2026-11-06' AND '2026-11-11'
GROUP BY g.TxnDate, g.Module, time_window
ORDER BY g.TxnDate, time_window;

-- @query: rca_truncation_vs_extraction_gap
-- 4. Control-Total Diagnosis: Partner File Truncated vs Core Extraction Gap vs Reload Duplicate
SELECT
    TxnDate AS txn_date,
    Module AS module_name,
    TotalTxnCore AS core_txn_cnt,
    TotalTxnPartner AS partner_raw_cnt,
    (TotalTxnPartner - DoubleMatchCount) AS partner_unique_cnt,
    (TotalTxnPartner - DoubleMatchCount) - TotalTxnCore AS net_row_delta,
    ROUND(((TotalTxnPartner - DoubleMatchCount) - TotalTxnCore) * 100.0 / NULLIF(TotalTxnCore, 0), 2) AS delta_pct,
    DoubleMatchCount AS duplicate_reload_rows,
    TotalAmtCore - TotalAmtPartner AS gross_amt_delta_idr,
    CASE
        WHEN DoubleMatchCount > 0
            THEN 'DUPLICATE_INGESTION (Partner Reload)'
        WHEN ((TotalTxnPartner - DoubleMatchCount) - TotalTxnCore) <= -40
            THEN 'PARTNER_FILE_TRUNCATED'
        WHEN ((TotalTxnPartner - DoubleMatchCount) - TotalTxnCore) >= 40
            THEN 'CORE_EXTRACTION_GAP'
        ELSE 'NORMAL_VARIANCE'
    END AS control_total_diagnosis
FROM SummaryData
WHERE ABS((TotalTxnPartner - DoubleMatchCount) - TotalTxnCore) >= 20
   OR DoubleMatchCount > 0
ORDER BY ABS((TotalTxnPartner - DoubleMatchCount) - TotalTxnCore) DESC, DoubleMatchCount DESC;

-- @query: rca_stockout_recovery_comparison
-- 5. Pre-Incident vs During vs Post-Incident (VoucherHubC Stock-Out INC-009)
SELECT
    CASE
        WHEN g.TxnDate BETWEEN '2026-11-16' AND '2026-11-17' THEN '1. Pre-Incident (16-17 Nov)'
        WHEN g.TxnDate BETWEEN '2026-11-18' AND '2026-11-19' THEN '2. During Incident (18-19 Nov)'
        WHEN g.TxnDate BETWEEN '2026-11-20' AND '2026-11-21' THEN '3. Post-Incident (20-21 Nov)'
    END AS period_window,
    COUNT(*) AS total_txn,
    SUM(CASE WHEN g.TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
    SUM(CASE WHEN g.TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
    SUM(CASE WHEN g.ResponseCode = '51' THEN 1 ELSE 0 END) AS out_of_stock_cnt,
    ROUND(SUM(CASE WHEN g.TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS success_rate_pct,
    ROUND(SUM(CASE WHEN g.ResponseCode = '51' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS stockout_rate_pct,
    SUM(CASE WHEN g.ResponseCode = '51' THEN g.TxnAmt ELSE 0 END) AS lost_gtv_stockout_idr
FROM GatewayLog g
JOIN RefFeature rf ON rf.FeatureCode = g.FeatureCode
WHERE g.Module = 'VoucherHubC'
  AND rf.SubModule IN ('PLN_TOKEN', 'GAME_VOUCHER')
  AND g.TxnDate BETWEEN '2026-11-16' AND '2026-11-21'
GROUP BY period_window
ORDER BY period_window;
