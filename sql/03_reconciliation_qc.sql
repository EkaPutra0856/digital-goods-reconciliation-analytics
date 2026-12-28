-- ============================================================================
-- 03_reconciliation_qc.sql
-- Quality Control (QC), Data Validation & Reconciliation Audit Queries
-- Author  : Eka Putra
-- Purpose : Audit unmatched MasterCore/PartnerAgg queues, detect 1:N double
--           matches in PartnerAggMatch, catch NULL/0 fees, isolate dirty keys,
--           track pending aging (>24h), and spot blocked LogActivity chains.
-- ============================================================================

-- @query: qc_recon_status_summary
-- 1. SummaryRecon Overview by Module & SubModule
SELECT
    Module AS module_name,
    SubModule AS sub_module,
    SUM(QtyTxnMatch) AS qty_match,
    SUM(TotalAmtMatch) AS amt_match_idr,
    SUM(QtyTxnUnmatchCore) AS qty_unmatch_core,
    SUM(TotalAmtUnmatchCore) AS amt_unmatch_core_idr,
    SUM(QtyTxnUnmatchPartner) AS qty_unmatch_partner,
    SUM(TotalAmtUnmatchPartner) AS amt_unmatch_partner_idr,
    ROUND(SUM(QtyTxnMatch) * 100.0 / NULLIF(SUM(QtyTxnMatch + QtyTxnUnmatchCore + QtyTxnUnmatchPartner), 0), 2) AS clean_match_pct
FROM SummaryRecon
GROUP BY Module, SubModule
ORDER BY Module, SubModule;

-- @query: qc_duplicate_double_match
-- 2. Dynamic Double-Match Detector directly on PartnerAggMatch
-- Finds MasterCoreMatchID referenced >1 time (settlement overpayment risk!)
WITH dup_ids AS (
    SELECT
        TxnDate,
        Module,
        MasterCoreMatchID,
        COUNT(*) AS match_occurrences,
        COUNT(DISTINCT FileName) AS distinct_files,
        GROUP_CONCAT(DISTINCT FileName) AS file_names,
        MIN(Amount) AS unit_amt
    FROM PartnerAggMatch
    GROUP BY TxnDate, Module, MasterCoreMatchID
    HAVING COUNT(*) > 1
)
SELECT
    TxnDate AS txn_date,
    Module AS module_name,
    COUNT(*) AS duplicated_core_ids,
    SUM(match_occurrences - 1) AS excess_partner_rows,
    SUM((match_occurrences - 1) * unit_amt) AS overpayment_risk_idr,
    MAX(distinct_files) AS max_files_per_txn,
    MIN(file_names) AS files_involved
FROM dup_ids
GROUP BY TxnDate, Module
ORDER BY excess_partner_rows DESC, TxnDate;

-- @query: qc_fee_discrepancy_audit
-- 3. Dynamic Fee Surcharge & Admin Audit (MasterCoreMatch vs PartnerAggMatch)
SELECT
    m.TxnDate AS txn_date,
    m.Module AS module_name,
    COUNT(*) AS comparable_txns,
    SUM(m.SurchargeFee + m.AdminFee) AS core_total_fee_idr,
    SUM(COALESCE(p.SurchargeFee, 0) + COALESCE(p.AdminFee, 0)) AS partner_total_fee_idr,
    SUM((m.SurchargeFee + m.AdminFee) - (COALESCE(p.SurchargeFee, 0) + COALESCE(p.AdminFee, 0))) AS fee_variance_idr,
    SUM(CASE WHEN p.SurchargeFee IS NULL OR p.AdminFee IS NULL THEN 1 ELSE 0 END) AS null_fee_rows,
    SUM(CASE WHEN COALESCE(p.SurchargeFee, 0) = 0 AND COALESCE(p.AdminFee, 0) = 0 THEN 1 ELSE 0 END) AS zero_fee_rows,
    ROUND(SUM(CASE WHEN COALESCE(p.SurchargeFee, 0) = 0 OR p.AdminFee IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS fee_anomaly_pct
FROM MasterCoreMatch m
JOIN PartnerAggMatch p
  ON p.MasterCoreMatchID = m.ID
 AND p.IsDuplicateRow = 0
GROUP BY m.TxnDate, m.Module
HAVING fee_variance_idr != 0 OR null_fee_rows > 0
ORDER BY m.TxnDate, m.Module;

-- @query: qc_dirty_format_anomalies
-- 4. Dirty Format Pre-Check on PartnerAgg (Non-Numeric SequenceNumber & NULL Dates)
SELECT
    Module AS module_name,
    COALESCE(TxnDate, 'NULL_DATE') AS txn_date,
    FileName AS file_name,
    CASE
        WHEN TxnDate IS NULL THEN 'MISSING_TXN_DATE_TRAILER'
        WHEN SequenceNumber GLOB '*[^0-9]*' OR SequenceNumber = '' THEN 'NON_NUMERIC_SEQ_NUMBER'
        WHEN Amount <= 0 THEN 'INVALID_AMOUNT'
        ELSE 'OTHER_FORMAT_ISSUE'
    END AS defect_type,
    RowId AS row_id,
    SequenceNumber AS raw_sequence_number,
    Amount AS amount_idr,
    COALESCE(UnmatchReason, 'PARSE_ERROR') AS status_note
FROM PartnerAgg
WHERE TxnDate IS NULL
   OR SequenceNumber GLOB '*[^0-9]*'
   OR SequenceNumber = ''
   OR Amount <= 0
ORDER BY Module, defect_type, RowId;

-- @query: qc_pending_aging_buckets
-- 5. Pending Transaction Aging Analysis from GatewayLog (>24h = SLA Breach)
SELECT
    Module AS module_name,
    CASE
        WHEN PendingAgeHours < 1  THEN '1. < 1 Hour'
        WHEN PendingAgeHours < 6  THEN '2. 1 - 6 Hours'
        WHEN PendingAgeHours < 24 THEN '3. 6 - 24 Hours'
        ELSE '4. > 24 Hours (SLA Breach)'
    END AS aging_bucket,
    COUNT(*) AS pending_txn_count,
    SUM(TxnAmt) AS locked_amount_idr,
    ROUND(AVG(PendingAgeHours), 2) AS avg_age_hours,
    ROUND(MAX(PendingAgeHours), 2) AS max_age_hours,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY Module), 2) AS pct_within_module
FROM GatewayLog
WHERE TxnStatus = 'PENDING'
GROUP BY Module, aging_bucket
ORDER BY Module, aging_bucket;

-- @query: qc_pipeline_sla_exceptions
-- 6. LogActivity Pipeline Exceptions & Downstream Blocked Chains
SELECT
    DataDate AS data_date,
    Module AS module_name,
    COUNT(*) AS total_steps,
    SUM(CASE WHEN FlagDone = 1 THEN 1 ELSE 0 END) AS done_steps,
    SUM(CASE WHEN FlagDone = 0 THEN 1 ELSE 0 END) AS failed_steps,
    SUM(CASE WHEN FlagDone IS NULL THEN 1 ELSE 0 END) AS tunda_skipped_steps,
    GROUP_CONCAT(
        CASE WHEN FlagDone IS NULL OR FlagDone = 0
             THEN Entity || ':' || CASE WHEN FlagDone = 0 THEN 'FAIL' ELSE 'TUNDA' END
        END, ' -> '
    ) AS blocked_chain,
    MAX(CASE WHEN FlagDone = 0 OR Note LIKE 'TUNDA:%' THEN Note END) AS root_error_note
FROM LogActivity
GROUP BY DataDate, Module
HAVING done_steps < total_steps
ORDER BY DataDate, Module;
