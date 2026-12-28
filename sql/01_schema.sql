-- ============================================================================
-- 01_schema.sql
-- Digital Goods Transaction Monitoring, Reconciliation & RCA Analytics
-- Author  : Eka Putra
-- Dialect : SQLite 3.37+ (T-SQL equivalent patterns in 05_tsql_reference_patterns.sql)
-- Purpose : Realistic reconciliation architecture modeled with separated
--           unmatched/matched tables, third-source switch logs, summary tables,
--           parameter rules, and job queue monitoring (ReconPortal).
-- Data    : 100% synthetic dummy data (~54K transactions, 60 days).
-- ============================================================================

PRAGMA foreign_keys = OFF;

DROP TABLE IF EXISTS IncidentRCA;
DROP TABLE IF EXISTS LogExecute;
DROP TABLE IF EXISTS LogActivity;
DROP TABLE IF EXISTS ParamJoin;
DROP TABLE IF EXISTS ParamFeatureDep;
DROP TABLE IF EXISTS ParamFeature;
DROP TABLE IF EXISTS SummaryData;
DROP TABLE IF EXISTS SummaryRecon;
DROP TABLE IF EXISTS NetworkSwitchReport;
DROP TABLE IF EXISTS SwitchLogDone;
DROP TABLE IF EXISTS SwitchLog;
DROP TABLE IF EXISTS PartnerAggMatch;
DROP TABLE IF EXISTS PartnerAgg;
DROP TABLE IF EXISTS MasterCoreMatch;
DROP TABLE IF EXISTS MasterCore;
DROP TABLE IF EXISTS GatewayLog;
DROP TABLE IF EXISTS RefCardBin;
DROP TABLE IF EXISTS RefFee;
DROP TABLE IF EXISTS RefFeature;

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. Reference Tables (Master Data)
-- ----------------------------------------------------------------------------
CREATE TABLE RefFeature (
    FeatureCode         TEXT PRIMARY KEY,          -- e.g., PRE-020, POS-250, PLN-100
    Module              TEXT NOT NULL,             -- TelcoAggA / TelcoDirectB / VoucherHubC
    SubModule           TEXT NOT NULL,             -- PREPAID / DATA_PACKAGE / POSTPAID / PLN_TOKEN / E_WALLET / GAME_VOUCHER
    FeatureName         TEXT NOT NULL,
    Denomination        INTEGER NOT NULL CHECK (Denomination > 0),
    SettlementAcctToken TEXT NOT NULL,             -- Masked settlement IA token
    CutoffHour          INTEGER NOT NULL,          -- Local hour cutoff (21 or 23)
    SLAFileHour         INTEGER NOT NULL,          -- Expected H+1 settlement arrival hour
    SettlementCycle     TEXT NOT NULL,             -- H+1 / H+1_WORKDAY
    IsActive            INTEGER NOT NULL DEFAULT 1 CHECK (IsActive IN (0, 1))
);

CREATE TABLE RefFee (
    FeatureCode         TEXT PRIMARY KEY REFERENCES RefFeature(FeatureCode),
    Module              TEXT NOT NULL,
    Denom               INTEGER NOT NULL CHECK (Denom > 0),
    SurchargeFee        INTEGER NOT NULL DEFAULT 0 CHECK (SurchargeFee >= 0),
    AdminFee            INTEGER NOT NULL DEFAULT 0 CHECK (AdminFee >= 0),
    EffectiveDate       TEXT NOT NULL
);

CREATE TABLE RefCardBin (
    BinPrefix           TEXT PRIMARY KEY,
    NetworkName         TEXT NOT NULL,
    IssuerGroup         TEXT NOT NULL,
    Notes               TEXT
);

-- ----------------------------------------------------------------------------
-- 2. Middleware / API Transaction Log (Full Traffic: SUCCESS / FAILED / PENDING)
-- ----------------------------------------------------------------------------
CREATE TABLE GatewayLog (
    ExternalID          TEXT PRIMARY KEY,          -- GW-YYYYMMDD-NNNNNN
    TxnDate             TEXT NOT NULL,             -- YYYY-MM-DD
    TxnTime             TEXT NOT NULL,             -- HH:MM:SS
    TxnHour             INTEGER NOT NULL CHECK (TxnHour BETWEEN 0 AND 23),
    Module              TEXT NOT NULL,             -- TelcoAggA / TelcoDirectB / VoucherHubC
    FeatureCode         TEXT NOT NULL REFERENCES RefFeature(FeatureCode),
    Channel             TEXT NOT NULL,             -- MOBILE_APP / WEB_PORTAL / AGENT_POS
    CardToken           TEXT NOT NULL,             -- Masked account/card token (9999-XXXX-NNNN)
    PhoneToken          TEXT NOT NULL,             -- Masked phone token (08XX-XXXX-NNNN)
    SequenceNumber      TEXT NOT NULL,             -- Reference sequence ID
    TxnAmt              INTEGER NOT NULL CHECK (TxnAmt > 0),
    SurchargeFee        INTEGER NOT NULL DEFAULT 0,
    AdminFee            INTEGER NOT NULL DEFAULT 0,
    TxnStatus           TEXT NOT NULL CHECK (TxnStatus IN ('SUCCESS', 'FAILED', 'PENDING')),
    ResponseCode        TEXT NOT NULL,             -- 00=OK, 68=TIMEOUT, 51=OUT_OF_STOCK, 91=PARTNER_DOWN, 96=SYS_ERR, 05=PENDING
    ResponseTimeMs      INTEGER NOT NULL CHECK (ResponseTimeMs >= 0),
    PendingAgeHours     REAL                       -- Populated only when TxnStatus = 'PENDING'
);

CREATE INDEX idx_gw_date_module   ON GatewayLog(TxnDate, Module);
CREATE INDEX idx_gw_status_rc     ON GatewayLog(TxnStatus, ResponseCode);
CREATE INDEX idx_gw_join          ON GatewayLog(TxnDate, Module, SequenceNumber);

-- ----------------------------------------------------------------------------
-- 3. Core Side Reconciliation Tables (Unmatched vs Matched)
-- ----------------------------------------------------------------------------
CREATE TABLE MasterCore (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ExternalID          TEXT NOT NULL,
    Module              TEXT NOT NULL,
    FeatureCode         TEXT NOT NULL,
    TxnDate             TEXT NOT NULL,
    TxnTime             TEXT NOT NULL,
    BookDate            TEXT,
    DebitAcct           TEXT NOT NULL,             -- Masked debit account/card token
    CreditAcct          TEXT NOT NULL,             -- Masked settlement credit account token
    DebitAmt            INTEGER NOT NULL,
    FeeAmt              INTEGER NOT NULL DEFAULT 0,
    SurchargeFee        INTEGER NOT NULL DEFAULT 0,
    AdminFee            INTEGER NOT NULL DEFAULT 0,
    PhoneToken          TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,
    PullBatchID         TEXT NOT NULL,
    UnmatchReason       TEXT,
    FlagMatch           INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_mc_date_mod      ON MasterCore(TxnDate, Module);
CREATE INDEX idx_mc_join          ON MasterCore(TxnDate, SequenceNumber, DebitAcct);

CREATE TABLE MasterCoreMatch (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ExternalID          TEXT NOT NULL,
    Module              TEXT NOT NULL,
    FeatureCode         TEXT NOT NULL,
    TxnDate             TEXT NOT NULL,
    TxnTime             TEXT NOT NULL,
    BookDate            TEXT NOT NULL,
    DebitAcct           TEXT NOT NULL,
    CreditAcct          TEXT NOT NULL,
    DebitAmt            INTEGER NOT NULL,
    FeeAmt              INTEGER NOT NULL DEFAULT 0,
    SurchargeFee        INTEGER NOT NULL DEFAULT 0,
    AdminFee            INTEGER NOT NULL DEFAULT 0,
    PhoneToken          TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,
    MatchDate           TEXT NOT NULL,
    ParamJoinID         INTEGER NOT NULL,
    FlagMatch           INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX idx_mcm_date_mod     ON MasterCoreMatch(TxnDate, Module);
CREATE INDEX idx_mcm_ext          ON MasterCoreMatch(ExternalID);

-- ----------------------------------------------------------------------------
-- 4. Partner Settlement File Tables (Unmatched vs Matched)
-- ----------------------------------------------------------------------------
CREATE TABLE PartnerAgg (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    RowId               TEXT NOT NULL,
    FileName            TEXT NOT NULL,
    ReportDate          TEXT,                      -- Nullable for malformed trailer tests
    TxnDate             TEXT,                      -- Nullable for malformed trailer tests
    TxnTime             TEXT,
    BookDate            TEXT,
    Module              TEXT NOT NULL,
    FeatureCode         TEXT NOT NULL,
    CardToken           TEXT NOT NULL,
    PhoneToken          TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,             -- May contain non-numeric dirty values
    Amount              INTEGER NOT NULL,
    SurchargeFee        INTEGER,                   -- Nullable to capture NULL/0 fee incidents
    AdminFee            INTEGER,
    FileReceivedAt      TEXT NOT NULL,
    IsDuplicateRow      INTEGER NOT NULL DEFAULT 0 CHECK (IsDuplicateRow IN (0, 1)),
    UnmatchReason       TEXT,
    FlagMatch           INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_pa_date_mod      ON PartnerAgg(TxnDate, Module);
CREATE INDEX idx_pa_file          ON PartnerAgg(FileName);
CREATE INDEX idx_pa_seq           ON PartnerAgg(TxnDate, SequenceNumber);

CREATE TABLE PartnerAggMatch (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    RowId               TEXT NOT NULL,
    FileName            TEXT NOT NULL,
    MasterCoreMatchID   INTEGER NOT NULL,          -- Foreign link used to detect 1:N DOUBLE_MATCH!
    ExternalID          TEXT NOT NULL,
    ReportDate          TEXT NOT NULL,
    TxnDate             TEXT NOT NULL,
    TxnTime             TEXT NOT NULL,
    BookDate            TEXT,
    Module              TEXT NOT NULL,
    FeatureCode         TEXT NOT NULL,
    CardToken           TEXT NOT NULL,
    PhoneToken          TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,
    Amount              INTEGER NOT NULL,
    SurchargeFee        INTEGER,
    AdminFee            INTEGER,
    FileReceivedAt      TEXT NOT NULL,
    IsDuplicateRow      INTEGER NOT NULL DEFAULT 0 CHECK (IsDuplicateRow IN (0, 1)),
    FlagMatch           INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX idx_pam_date_mod     ON PartnerAggMatch(TxnDate, Module);
CREATE INDEX idx_pam_mcid         ON PartnerAggMatch(MasterCoreMatchID);
CREATE INDEX idx_pam_seq          ON PartnerAggMatch(TxnDate, Module, SequenceNumber);

-- ----------------------------------------------------------------------------
-- 5. Third-Source Diagnostic Tables (Switch Log & Network Switch Report)
-- ----------------------------------------------------------------------------
CREATE TABLE SwitchLog (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ExternalID          TEXT NOT NULL,
    TxnDate             TEXT NOT NULL,
    TxnTime             TEXT NOT NULL,
    Module              TEXT NOT NULL,
    CardToken           TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,
    Amount              INTEGER NOT NULL,
    SwitchStatus        TEXT NOT NULL
);

CREATE TABLE SwitchLogDone (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ExternalID          TEXT NOT NULL,
    TxnDate             TEXT NOT NULL,
    TxnTime             TEXT NOT NULL,
    Module              TEXT NOT NULL,
    CardToken           TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,
    Amount              INTEGER NOT NULL,
    SwitchStatus        TEXT NOT NULL
);

CREATE INDEX idx_sld_date_mod     ON SwitchLogDone(TxnDate, Module);

CREATE TABLE NetworkSwitchReport (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ExternalID          TEXT NOT NULL,
    TxnDate             TEXT NOT NULL,
    TxnTime             TEXT NOT NULL,
    Module              TEXT NOT NULL,
    CardToken           TEXT NOT NULL,             -- Independent source-of-truth token
    PhoneToken          TEXT NOT NULL,
    SequenceNumber      TEXT NOT NULL,
    Amount              INTEGER NOT NULL,
    ErrCode             TEXT NOT NULL
);

CREATE INDEX idx_nsr_date_mod     ON NetworkSwitchReport(TxnDate, Module);
CREATE INDEX idx_nsr_ext          ON NetworkSwitchReport(ExternalID);

-- ----------------------------------------------------------------------------
-- 6. Daily Reconciliation & Settlement Summary Tables (Seen by Users / ReconPortal)
-- ----------------------------------------------------------------------------
CREATE TABLE SummaryRecon (
    ID                      INTEGER PRIMARY KEY AUTOINCREMENT,
    PeriodMonth             TEXT NOT NULL,         -- YYYYMM
    DataDate                TEXT NOT NULL,         -- YYYY-MM-DD
    Module                  TEXT NOT NULL,
    SubModule               TEXT NOT NULL,
    QtyTxnMatch             INTEGER NOT NULL,
    TotalAmtMatch           INTEGER NOT NULL,
    QtyTxnUnmatchCore       INTEGER NOT NULL,
    TotalAmtUnmatchCore     INTEGER NOT NULL,
    QtyTxnUnmatchPartner    INTEGER NOT NULL,
    TotalAmtUnmatchPartner  INTEGER NOT NULL,
    ReportStatus            TEXT NOT NULL          -- VALID / DISCREPANCY / HELD_DELAY
);

CREATE INDEX idx_sr_date_mod      ON SummaryRecon(DataDate, Module);

CREATE TABLE SummaryData (
    ID                       INTEGER PRIMARY KEY AUTOINCREMENT,
    TxnDate                  TEXT NOT NULL,
    ReportDate               TEXT NOT NULL,
    Module                   TEXT NOT NULL,
    TotalTxnCore             INTEGER NOT NULL,
    TotalAmtCore             INTEGER NOT NULL,
    TotalFeeSurchargeCore    INTEGER NOT NULL,
    TotalFeeAdminCore        INTEGER NOT NULL,
    TotalTxnPartner          INTEGER NOT NULL,
    TotalAmtPartner          INTEGER NOT NULL,
    TotalFeeSurchargePartner INTEGER NOT NULL,
    TotalFeeAdminPartner     INTEGER NOT NULL,
    DoubleMatchCount         INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_sd_date_mod      ON SummaryData(TxnDate, Module);

-- ----------------------------------------------------------------------------
-- 7. Pipeline Parameter, Dependency & Job Queue Tables
-- ----------------------------------------------------------------------------
CREATE TABLE ParamFeature (
    IDFeature           INTEGER PRIMARY KEY,
    Module              TEXT NOT NULL,
    SubModule           TEXT NOT NULL,
    Entity              TEXT NOT NULL,
    StepOrder           INTEGER NOT NULL,
    IsActive            INTEGER NOT NULL DEFAULT 1,
    Description         TEXT NOT NULL
);

CREATE TABLE ParamFeatureDep (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    IDFeature           INTEGER NOT NULL REFERENCES ParamFeature(IDFeature),
    DependsOnEntity     TEXT NOT NULL,
    IsActive            INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE ParamJoin (
    ID                  INTEGER PRIMARY KEY,
    IDFeature           INTEGER NOT NULL,
    Module              TEXT NOT NULL,
    OrderExecute        INTEGER NOT NULL,
    Source1Table        TEXT NOT NULL,
    Source2Table        TEXT NOT NULL,
    Source1KeyJoinCol1  TEXT NOT NULL,
    Source2KeyJoinCol1  TEXT NOT NULL,
    Source1KeyJoinCol2  TEXT,
    Source2KeyJoinCol2  TEXT,
    Source1KeyJoinCol3  TEXT,
    Source2KeyJoinCol3  TEXT,
    Source1KeyJoinCol4  TEXT,
    Source2KeyJoinCol4  TEXT,
    Source1DataDateCol  TEXT NOT NULL,
    Source1UpdateCol1   TEXT,
    Source2UpdateData1  TEXT,
    EnforceUnique1to1   INTEGER NOT NULL DEFAULT 1,
    Note                TEXT NOT NULL
);

CREATE TABLE LogActivity (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    DataDate            TEXT NOT NULL,
    Module              TEXT NOT NULL,
    SubModule           TEXT NOT NULL,
    Entity              TEXT NOT NULL,
    StepOrder           INTEGER NOT NULL,
    ScheduledAt         TEXT NOT NULL,
    StartedAt           TEXT,
    EndedAt             TEXT,
    FlagDone            INTEGER,                   -- 1=Done, 0=Failed, NULL=Skipped/Delayed
    RowsProcessed       INTEGER NOT NULL DEFAULT 0,
    Note                TEXT
);

CREATE INDEX idx_la_date_mod      ON LogActivity(DataDate, Module);
CREATE INDEX idx_la_flag          ON LogActivity(FlagDone);

CREATE TABLE LogExecute (
    ID                  INTEGER PRIMARY KEY AUTOINCREMENT,
    DateExec            TEXT NOT NULL,
    Module              TEXT NOT NULL,
    ParamJoinID         INTEGER NOT NULL,
    RowsMatched         INTEGER NOT NULL,
    Note                TEXT
);

-- ----------------------------------------------------------------------------
-- 8. Operational Incident & RCA Registry
-- ----------------------------------------------------------------------------
CREATE TABLE IncidentRCA (
    IncidentID          TEXT PRIMARY KEY,
    StartDate           TEXT NOT NULL,
    EndDate             TEXT NOT NULL,
    Module              TEXT NOT NULL,
    Severity            TEXT NOT NULL CHECK (Severity IN ('HIGH', 'MEDIUM', 'LOW')),
    Category            TEXT NOT NULL,
    OwnerTeam           TEXT NOT NULL CHECK (OwnerTeam IN ('OPERATIONS', 'PARTNER', 'PRODUCT_ENG', 'DATA_QC')),
    Status              TEXT NOT NULL CHECK (Status IN ('RESOLVED', 'MITIGATED')),
    AffectedTxnCount    INTEGER NOT NULL,
    ImpactedAmountIDR   INTEGER NOT NULL,
    MTTRHours           REAL NOT NULL,
    SymptomSummary      TEXT NOT NULL,
    RootCause           TEXT NOT NULL,
    CorrectiveAction    TEXT NOT NULL,
    PreventiveAction    TEXT NOT NULL
);
