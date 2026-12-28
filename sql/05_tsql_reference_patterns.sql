-- ============================================================================
-- 05_tsql_reference_patterns.sql
-- SQL Server (T-SQL) Production-Safe Read-Only Diagnostic Patterns
-- Author  : Eka Putra
-- Purpose : Read-only T-SQL patterns matching MasterCore / PartnerAgg /
--           LogActivity / ParamJoin reconciliation workflows using WITH (NOLOCK),
--           TRY_CONVERT, ROW_NUMBER() dedup checks, and masked account output.
-- Note    : Reference script only (not executed by the SQLite runner).
-- ============================================================================

-- 1. Dirty Format Pre-Check on PartnerAgg (Prevents Multi-Day Batch Failure)
SELECT
    p.Module,
    p.FileName,
    p.RowId,
    p.TxnDate,
    p.SequenceNumber,
    CASE
        WHEN p.TxnDate IS NULL THEN 'MISSING_TXN_DATE_TRAILER'
        WHEN TRY_CONVERT(BIGINT, p.SequenceNumber) IS NULL THEN 'NON_NUMERIC_SEQ_NUMBER'
        WHEN TRY_CONVERT(DECIMAL(18, 2), p.Amount) IS NULL OR p.Amount <= 0 THEN 'INVALID_AMOUNT'
    END AS defect_type
FROM dbo.PartnerAgg AS p WITH (NOLOCK)
WHERE p.TxnDate BETWEEN '2026-10-01' AND '2026-11-30'
  AND (
      p.TxnDate IS NULL
      OR TRY_CONVERT(BIGINT, p.SequenceNumber) IS NULL
      OR p.Amount <= 0
  );

-- 2. Strict 1:1 Deduplication Guardrail on PartnerAggMatch (Stops Double Settlement)
WITH RankedMatch AS (
    SELECT
        p.ID,
        p.RowId,
        p.FileName,
        p.MasterCoreMatchID,
        p.TxnDate,
        p.SequenceNumber,
        p.Amount,
        p.FileReceivedAt,
        ROW_NUMBER() OVER (
            PARTITION BY p.MasterCoreMatchID
            ORDER BY p.FileReceivedAt ASC, p.ID ASC
        ) AS rn
    FROM dbo.PartnerAggMatch AS p WITH (NOLOCK)
    WHERE p.TxnDate = '2026-11-04'
      AND p.Module = 'TelcoAggA'
)
SELECT
    RowId,
    FileName,
    MasterCoreMatchID,
    SequenceNumber,
    Amount,
    'QUARANTINE_DUPLICATE' AS qc_action
FROM RankedMatch
WHERE rn > 1
ORDER BY MasterCoreMatchID, RowId;

-- 3. Masked Account Output Pattern (PII Protection for Production Checks)
SELECT TOP (50)
    m.ExternalID,
    m.TxnDate,
    m.Module,
    CONCAT(LEFT(m.DebitAcct, 4), '-XXXX-', RIGHT(m.DebitAcct, 4)) AS safe_debit_acct,
    m.DebitAmt,
    m.UnmatchReason
FROM dbo.MasterCore AS m WITH (NOLOCK)
WHERE m.TxnDate = '2026-10-08'
  AND m.Module = 'TelcoAggA';

-- 4. Automated LogActivity Stalled-Job Monitor
SELECT
    la.DataDate,
    la.Module,
    la.Entity,
    la.ScheduledAt,
    la.FlagDone,
    la.Note
FROM dbo.LogActivity AS la WITH (NOLOCK)
WHERE la.DataDate BETWEEN '2026-10-01' AND '2026-11-30'
  AND (la.FlagDone IS NULL OR la.FlagDone = 0)
ORDER BY la.DataDate, la.Module, la.StepOrder;
