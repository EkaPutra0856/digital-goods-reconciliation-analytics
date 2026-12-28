"""
generate_dataset.py
-------------------
Author: Eka Putra

Deterministic synthetic dataset generator (~54,000+ transactions, 60 days) for:
  Digital Goods Transaction Monitoring, Reconciliation & RCA Analytics

Architecture mirrors separated unmatched/matched tables:
  GatewayLog, MasterCore, MasterCoreMatch, PartnerAgg, PartnerAggMatch,
  SwitchLog, SwitchLogDone, NetworkSwitchReport, SummaryRecon, SummaryData,
  RefFeature, RefFee, RefCardBin, ParamFeature, ParamFeatureDep, ParamJoin,
  LogActivity, LogExecute, IncidentRCA.

100% synthetic & lightly anonymized. Zero real customer or company data.
"""

from __future__ import annotations

import csv
import random
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = BASE_DIR / "sql" / "01_schema.sql"
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "digital_goods_recon.db"

SEED = 20261228
START_DATE = date(2026, 10, 1)
NUM_DAYS = 60  # 2026-10-01 .. 2026-11-29

MODULES = [
    ("TelcoAggA", 23, 8, "H+1_WORKDAY"),
    ("TelcoDirectB", 21, 9, "H+1_WORKDAY"),
    ("VoucherHubC", 23, 7, "H+1"),
]

# (FeatureCode, Module, SubModule, FeatureName, Denom, SurchargeFee, AdminFee, SettlementAcctToken, CutoffH, SLAFileH, Cycle)
FEATURES = [
    ("PRE-020", "TelcoAggA", "PREPAID", "Prepaid Credit 20K", 20000, 1000, 500, "IA-9900-0101", 23, 8, "H+1_WORKDAY"),
    ("PRE-050", "TelcoAggA", "PREPAID", "Prepaid Credit 50K", 50000, 1500, 500, "IA-9900-0101", 23, 8, "H+1_WORKDAY"),
    ("PRE-100", "TelcoAggA", "PREPAID", "Prepaid Credit 100K", 100000, 1500, 1000, "IA-9900-0101", 23, 8, "H+1_WORKDAY"),
    ("DAT-035", "TelcoAggA", "DATA_PACKAGE", "Data Pack 10GB 30D", 35000, 1500, 500, "IA-9900-0102", 23, 8, "H+1_WORKDAY"),
    ("DAT-075", "TelcoAggA", "DATA_PACKAGE", "Data Pack 30GB 30D", 75000, 2000, 500, "IA-9900-0102", 23, 8, "H+1_WORKDAY"),
    ("DAT-120", "TelcoAggA", "DATA_PACKAGE", "Data Pack Unlimited 30D", 120000, 2000, 1000, "IA-9900-0102", 23, 8, "H+1_WORKDAY"),
    ("DATB-050", "TelcoDirectB", "DATA_PACKAGE", "Mobile Data 15GB 30D", 50000, 1500, 500, "IA-9900-0201", 21, 9, "H+1_WORKDAY"),
    ("DATB-100", "TelcoDirectB", "DATA_PACKAGE", "Mobile Data 40GB 30D", 100000, 2000, 1000, "IA-9900-0201", 21, 9, "H+1_WORKDAY"),
    ("POS-150", "TelcoDirectB", "POSTPAID", "Postpaid Bill Tier S", 150000, 2000, 1000, "IA-9900-0202", 21, 9, "H+1_WORKDAY"),
    ("POS-250", "TelcoDirectB", "POSTPAID", "Postpaid Bill Tier M", 250000, 2500, 1000, "IA-9900-0202", 21, 9, "H+1_WORKDAY"),
    ("POS-400", "TelcoDirectB", "POSTPAID", "Postpaid Bill Tier L", 400000, 3000, 1500, "IA-9900-0202", 21, 9, "H+1_WORKDAY"),
    ("PLN-050", "VoucherHubC", "PLN_TOKEN", "Electricity Token 50K", 50000, 2000, 500, "IA-9900-0301", 23, 7, "H+1"),
    ("PLN-100", "VoucherHubC", "PLN_TOKEN", "Electricity Token 100K", 100000, 2500, 500, "IA-9900-0301", 23, 7, "H+1"),
    ("PLN-200", "VoucherHubC", "PLN_TOKEN", "Electricity Token 200K", 200000, 2500, 1000, "IA-9900-0301", 23, 7, "H+1"),
    ("EWL-050", "VoucherHubC", "E_WALLET", "E-Wallet Top-Up 50K", 50000, 1000, 500, "IA-9900-0302", 23, 7, "H+1"),
    ("EWL-100", "VoucherHubC", "E_WALLET", "E-Wallet Top-Up 100K", 100000, 1500, 500, "IA-9900-0302", 23, 7, "H+1"),
    ("GAM-050", "VoucherHubC", "GAME_VOUCHER", "Game Voucher 50K", 50000, 1500, 500, "IA-9900-0303", 23, 7, "H+1"),
    ("GAM-100", "VoucherHubC", "GAME_VOUCHER", "Game Voucher 100K", 100000, 2000, 1000, "IA-9900-0303", 23, 7, "H+1"),
]

FEATURE_WEIGHTS = {
    "TelcoAggA": [0.22, 0.24, 0.14, 0.18, 0.14, 0.08],
    "TelcoDirectB": [0.28, 0.22, 0.20, 0.18, 0.12],
    "VoucherHubC": [0.16, 0.18, 0.08, 0.20, 0.18, 0.10, 0.10],
}

CARD_BINS = [
    ("999901", "NET_DEBIT_ALPHA", "CORE_ISSUER", "Primary masked debit BIN"),
    ("999902", "NET_DEBIT_BETA", "CORE_ISSUER", "Secondary masked debit BIN"),
    ("888801", "NET_PARTNER_REF", "EXTERNAL_REF", "Postpaid partner reference prefix"),
    ("770001", "ERR_CORRUPT_PFX", "ANOMALY", "Corrupted prefix observed in INC-001"),
]

CHANNELS = ["MOBILE_APP", "WEB_PORTAL", "AGENT_POS"]
CHANNEL_WEIGHTS = [0.64, 0.14, 0.22]

HOUR_WEIGHTS = [
    1.0, 0.6, 0.4, 0.4, 0.7, 1.5,
    3.2, 5.0, 6.2, 6.8, 6.5, 6.0,
    6.4, 5.8, 5.5, 5.8, 6.5, 7.6,
    8.8, 9.2, 7.8, 4.9, 2.7, 1.5,
]

INCIDENTS_META = [
    {
        "id": "INC-001", "start": date(2026, 10, 8), "end": date(2026, 10, 8),
        "module": "TelcoAggA", "severity": "HIGH", "category": "KEY_MISMATCH",
        "owner": "PARTNER", "status": "RESOLVED", "mttr": 5.5,
        "symptom": "SettlementReport TelcoAggA 8 Okt belum valid: lonjakan unmatch hampir identik di MasterCore dan PartnerAgg.",
        "root_cause": "Prefix CardToken pada file settlement mitra berubah (7700- vs 9999-) sehingga ParamJoin utama gagal cocok; NetworkSwitchReport membuktikan data core benar.",
        "corrective": "Normalisasi CardToken di PartnerAgg mengacu ke NetworkSwitchReport, lalu rerun MasterCoreVsPartner, CreateSummary, dan CreateSummaryData.",
        "preventive": "Tambahkan validasi prefix CardToken terhadap RefCardBin pada tahap ParseFile sebelum masuk engine rekonsiliasi.",
    },
    {
        "id": "INC-002", "start": date(2026, 10, 14), "end": date(2026, 10, 17),
        "module": "TelcoAggA", "severity": "MEDIUM", "category": "FEE_ERROR",
        "owner": "PRODUCT_ENG", "status": "RESOLVED", "mttr": 28.0,
        "symptom": "Kolom TotalFeeSurchargePartner dan TotalFeeAdminPartner di SummaryData bernilai 0 selama 4 hari berturut-turut (14–17 Okt).",
        "root_cause": "Urutan eksekusi ParamJoin 4601 (UpdatePartnerAgg) memakai filter BookDate sebelum kolom BookDate terisi pasca pembaruan RefFee.",
        "corrective": "Koreksi urutan dependency ParamFeatureDep & backfill SurchargeFee/AdminFee di PartnerAggMatch, lalu rebuild SummaryData.",
        "preventive": "Tambahkan QC alert otomatis bila selisih total fee harian > 0,5% atau baris NULL fee > 1%.",
    },
    {
        "id": "INC-003", "start": date(2026, 10, 20), "end": date(2026, 10, 22),
        "module": "TelcoAggA", "severity": "HIGH", "category": "DATA_FORMAT",
        "owner": "DATA_QC", "status": "RESOLVED", "mttr": 18.5,
        "symptom": "Rekonsiliasi TelcoAggA gagal 3 hari berturut-turut (20–22 Okt) sehingga SummaryRecon dan SummaryData tidak terbit.",
        "root_cause": "12 baris SequenceNumber non-numerik (mis. ERR-98A2, N/A) dan 2 baris trailer tanggal NULL pada file 20 Okt mematahkan casting numerik dan memblokir antrian batch berikutnya.",
        "corrective": "Isolasi & koreksi baris malformed berdasarkan SwitchLogDone/GatewayLog, bersihkan trailer NULL, lalu rerun batch 20–22 Okt berurutan.",
        "preventive": "Terapkan pre-validation TRY_CONVERT / regex check serta karantina otomatis di tahap ParseFile.",
    },
    {
        "id": "INC-004", "start": date(2026, 10, 26), "end": date(2026, 10, 26),
        "module": "TelcoAggA", "severity": "HIGH", "category": "INCOMPLETE_FILE",
        "owner": "PARTNER", "status": "RESOLVED", "mttr": 9.0,
        "symptom": "Unmatch core di MasterCore melonjak tajam; volume file settlement TelcoAggA turun ±32% dibanding trafik core sukses.",
        "root_cause": "File SFTP dari mitra terpotong (truncated export) saat proses generasi batch di sisi partner.",
        "corrective": "Eskalasi pengiriman file revisi lengkap ke tim Partner, deduplikasi, lalu rerun MasterCoreVsPartner dan summary.",
        "preventive": "Aktifkan control-total check (row count & total amount) sebelum status GetFTP di LogActivity diubah ke FlagDone = 1.",
    },
    {
        "id": "INC-005", "start": date(2026, 10, 30), "end": date(2026, 11, 1),
        "module": "TelcoDirectB", "severity": "MEDIUM", "category": "FILE_DELAY",
        "owner": "OPERATIONS", "status": "RESOLVED", "mttr": 52.0,
        "symptom": "Laporan SummaryRecon TelcoDirectB tanggal 30 Okt – 1 Nov tertahan (HELD_DELAY) karena GetFTP belum menerima file akhir pekan.",
        "root_cause": "Pengiriman file settlement akhir pekan mitra terlambat >48 jam melewati SLA H+1 09:00 dan tidak ada auto-rerun saat file tersedia.",
        "corrective": "Pantau kedatangan file SFTP, jalankan rerun berantai GetFTP sampai CreateSummaryData setelah file masuk Senin 14:20.",
        "preventive": "Pasang alert SLA H+1 pukul 10:00 untuk file yang belum tiba dan aktifkan event-driven auto-rerun.",
    },
    {
        "id": "INC-006", "start": date(2026, 11, 4), "end": date(2026, 11, 4),
        "module": "TelcoAggA", "severity": "HIGH", "category": "DUPLICATE_DATA",
        "owner": "DATA_QC", "status": "RESOLVED", "mttr": 7.0,
        "symptom": "TotalTxnPartner di SummaryData jauh melebihi TotalTxnCore pada 4 Nov (risiko pelimpahan dana ganda / overpayment).",
        "root_cause": "File reload STL_TelcoAggA_20261104_RELOAD.csv ter-ingest ulang sementara ParamJoin 4801 tidak mengunci kardinalitas 1:1 (EnforceUnique1to1 = 0).",
        "corrective": "Hapus baris duplikat dari PartnerAggMatch berdasarkan FileName & RowId menggunakan ROW_NUMBER(), lalu rebuild SummaryData.",
        "preventive": "Aktifkan idempotency check nama file + wajibkan EnforceUnique1to1 = 1 di seluruh rule ParamJoin utama.",
    },
    {
        "id": "INC-007", "start": date(2026, 11, 9), "end": date(2026, 11, 10),
        "module": "TelcoDirectB", "severity": "MEDIUM", "category": "CUTOFF_GAP",
        "owner": "PRODUCT_ENG", "status": "RESOLVED", "mttr": 12.0,
        "symptom": "Transaksi TelcoDirectB pukul >=20:00 pada 9–10 Nov menggantung di MasterCore dan PartnerAgg meski sukses di GatewayLog.",
        "root_cause": "Perbedaan jendela cutoff settlement: file mitra memotong batch pukul 20:00 sementara core mencatat hingga 23:59.",
        "corrective": "Rekonsiliasi lintas tanggal (T vs T+1) untuk transaksi jam >=20:00 dan validasi ulang SummaryRecon.",
        "preventive": "Standarisasi windowing H+0/H+1 pada rule ParamJoin khusus modul dengan cutoff non-midnight.",
    },
    {
        "id": "INC-008", "start": date(2026, 11, 12), "end": date(2026, 11, 13),
        "module": "TelcoDirectB", "severity": "HIGH", "category": "KEY_MISMATCH",
        "owner": "PRODUCT_ENG", "status": "RESOLVED", "mttr": 15.0,
        "symptom": "Seluruh transaksi Postpaid TelcoDirectB tanggal 12–13 Nov nyangkut di MasterCore & PartnerAgg walau nominal dan PhoneToken identik.",
        "root_cause": "Perubahan kontrak API Postpaid: MasterCore menyimpan DebitAcct 15 digit sedangkan PartnerAgg mengirim CardToken referensi 12 digit.",
        "corrective": "Tambahkan rule join sekunder Postpaid (TxnDate + Amount + PhoneToken + SequenceNumber) lalu rerun rekonsiliasi.",
        "preventive": "Wajibkan regression test kontrak data rekonsiliasi sebelum rilis perubahan API atau migrasi partner.",
    },
    {
        "id": "INC-009", "start": date(2026, 11, 18), "end": date(2026, 11, 19),
        "module": "VoucherHubC", "severity": "HIGH", "category": "STOCK_OUT",
        "owner": "PARTNER", "status": "MITIGATED", "mttr": 3.5,
        "symptom": "Lonjakan kegagalan RC 51 (OUT_OF_STOCK) pada PLN_TOKEN & GAME_VOUCHER di jam sibuk 16:00–22:00 selama 18–19 Nov.",
        "root_cause": "Kuota stok denominasi populer di mitra habis saat trafik puncak sore-malam tanpa mekanisme failover otomatis ke backup biller.",
        "corrective": "Top-up kuota stok darurat bersama tim Partner dan kirim informasi ketersediaan ke tim Support & Sales.",
        "preventive": "Pasang alert stok rendah (<15%) dan aktifkan smart routing otomatis ke backup biller saat RC 51/68 melonjak.",
    },
    {
        "id": "INC-010", "start": date(2026, 11, 23), "end": date(2026, 11, 23),
        "module": "TelcoAggA", "severity": "MEDIUM", "category": "EXTRACTION_GAP",
        "owner": "OPERATIONS", "status": "RESOLVED", "mttr": 6.5,
        "symptom": "Muncul lonjakan unmatch di sisi PartnerAgg pada 23 Nov (transaksi ada di file mitra namun hilang dari MasterCore).",
        "root_cause": "Job GetCoreHist berhenti lebih awal (timeout koneksi DB sumber di batch 65%) sehingga sebagian transaksi harian belum tertarik ke staging.",
        "corrective": "Rerun GetCoreHist dengan verifikasi row count terhadap sumber, lanjut rerun MasterCoreVsPartner dan summary.",
        "preventive": "Tambahkan gate verifikasi completeness row-count antara sumber core dan staging sebelum tahap matching dimulai.",
    },
]

# Pipeline template (ParamFeature)
PARAM_FEATURES = [
    (101, "TelcoAggA", "All", "GetCoreHist", 1, 1, "Extract daily core historical ledger"),
    (102, "TelcoAggA", "All", "GetFTP", 2, 1, "Fetch partner SFTP settlement file"),
    (103, "TelcoAggA", "All", "ParseFile", 3, 1, "Parse & validate SFTP CSV into PartnerAgg"),
    (104, "TelcoAggA", "All", "UpdatePartnerAgg", 4, 1, "Enrich BookDate & fee columns via RefFee"),
    (105, "TelcoAggA", "All", "MasterCoreVsPartner", 5, 1, "Match MasterCore vs PartnerAgg via ParamJoin"),
    (106, "TelcoAggA", "All", "CreateSummary", 6, 1, "Build SummaryRecon (OpsCheckReport / SettlementReport)"),
    (107, "TelcoAggA", "All", "CreateSummaryData", 7, 1, "Build SummaryData including fees & totals"),
]

PARAM_JOIN_RULES = [
    (4601, 46, "TelcoAggA", 1, "PartnerAgg", "RefFee", "FeatureCode", "FeatureCode", "Amount", "Denom", None, None, None, None, "BookDate", "SurchargeFee/AdminFee", "RefFee.SurchargeFee/AdminFee", 1, "Fee enrichment (INC-002 occurred when BookDate ran NULL)"),
    (4801, 48, "TelcoAggA", 1, "MasterCore", "PartnerAgg", "TxnDate", "TxnDate", "SequenceNumber", "SequenceNumber", "DebitAcct", "CardToken", "DebitAmt", "Amount", "TxnDate", "FlagMatch", "1", 0, "Primary match rule (EnforceUnique1to1=0 allowed INC-006 double match)"),
    (5201, 52, "TelcoDirectB", 1, "MasterCore", "PartnerAgg", "TxnDate", "TxnDate", "SequenceNumber", "SequenceNumber", "DebitAcct", "CardToken", "DebitAmt", "Amount", "TxnDate", "FlagMatch", "1", 1, "Primary match rule (failed for INC-008 15-digit vs 12-digit)"),
    (5202, 52, "TelcoDirectB", 2, "MasterCore", "PartnerAgg", "TxnDate", "TxnDate", "SequenceNumber", "SequenceNumber", "PhoneToken", "PhoneToken", "DebitAmt", "Amount", "TxnDate", "FlagMatch", "1", 1, "Proposed secondary fallback rule for Postpaid API drift"),
    (6101, 61, "VoucherHubC", 1, "MasterCore", "PartnerAgg", "TxnDate", "TxnDate", "SequenceNumber", "SequenceNumber", "DebitAcct", "CardToken", "DebitAmt", "Amount", "TxnDate", "FlagMatch", "1", 1, "Primary VoucherHubC match rule"),
]


def is_weekend(d: date) -> bool:
    return d.weekday() >= 5


def masked_acct(rng: random.Random, prefix: str = "9999", mode: str = "STD") -> str:
    if mode == "LEN15":
        return f"9999{rng.randint(10000000000, 99999999999)}"
    if mode == "LEN12":
        return f"8888{rng.randint(10000000, 99999999)}"
    return f"{prefix}-XXXX-{rng.randint(1000, 9999)}"


def phone_tok(rng: random.Random) -> str:
    return f"08{rng.choice(['12','13','21','52','57','78','96'])}-XXXX-{rng.randint(1000, 9999)}"


def export_csv(conn: sqlite3.Connection, table: str, path: Path) -> int:
    cur = conn.execute(f"SELECT * FROM {table}")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    return len(rows)


def main() -> None:
    rng = random.Random(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    # Seed reference & parameter tables
    conn.executemany(
        """INSERT INTO RefFeature
           (FeatureCode, Module, SubModule, FeatureName, Denomination, SettlementAcctToken, CutoffHour, SLAFileHour, SettlementCycle, IsActive)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
        [(f[0], f[1], f[2], f[3], f[4], f[7], f[8], f[9], f[10]) for f in FEATURES],
    )
    conn.executemany(
        """INSERT INTO RefFee (FeatureCode, Module, Denom, SurchargeFee, AdminFee, EffectiveDate)
           VALUES (?, ?, ?, ?, ?, '2026-09-01')""",
        [(f[0], f[1], f[4], f[5], f[6]) for f in FEATURES],
    )
    conn.executemany(
        "INSERT INTO RefCardBin (BinPrefix, NetworkName, IssuerGroup, Notes) VALUES (?, ?, ?, ?)",
        CARD_BINS,
    )
    conn.executemany(
        "INSERT INTO ParamFeature (IDFeature, Module, SubModule, Entity, StepOrder, IsActive, Description) VALUES (?, ?, ?, ?, ?, ?, ?)",
        PARAM_FEATURES,
    )
    deps = [
        (103, "GetFTP", 1),
        (104, "ParseFile", 1),
        (105, "GetCoreHist", 1),
        (105, "UpdatePartnerAgg", 1),
        (106, "MasterCoreVsPartner", 1),
        (107, "CreateSummary", 1),
    ]
    conn.executemany("INSERT INTO ParamFeatureDep (IDFeature, DependsOnEntity, IsActive) VALUES (?, ?, ?)", deps)
    conn.executemany(
        """INSERT INTO ParamJoin
           (ID, IDFeature, Module, OrderExecute, Source1Table, Source2Table,
            Source1KeyJoinCol1, Source2KeyJoinCol1, Source1KeyJoinCol2, Source2KeyJoinCol2,
            Source1KeyJoinCol3, Source2KeyJoinCol3, Source1KeyJoinCol4, Source2KeyJoinCol4,
            Source1DataDateCol, Source1UpdateCol1, Source2UpdateData1, EnforceUnique1to1, Note)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        PARAM_JOIN_RULES,
    )

    feats_by_mod = defaultdict(list)
    for f in FEATURES:
        feats_by_mod[f[1]].append(f)

    # Row accumulators
    gw_rows = []
    mc_rows = []          # MasterCore (unmatched)
    mcm_rows = []         # MasterCoreMatch (matched)
    pa_rows = []          # PartnerAgg (unmatched / dirty / held)
    pam_rows = []         # PartnerAggMatch (matched)
    sw_open_rows = []     # SwitchLog (pending/unresolved)
    sw_done_rows = []     # SwitchLogDone (diagnostic / sample)
    nsr_rows = []         # NetworkSwitchReport (independent source of truth)
    log_act_rows = []
    log_exec_rows = []

    inc_stats = {m["id"]: {"cnt": 0, "amt": 0} for m in INCIDENTS_META}
    sum_recon_acc = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # (month, date, mod, sub) -> [qm, am, qc, ac, qp, ap]
    sum_recon_status = {}
    sum_data_acc = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0, 0, 0])  # (date, mod) -> core cnt,amt,sur,adm, prt cnt,amt,sur,adm, dup

    seq_num_ctr = 2000000001
    ext_ctr = 0
    mcm_id_ctr = 0
    row_id_ctr = 0

    for day_idx in range(NUM_DAYS):
        d = START_DATE + timedelta(days=day_idx)
        d_str = d.isoformat()
        d_compact = d.strftime("%Y%m%d")
        month_key = d.strftime("%Y%m")
        weekend = is_weekend(d)
        payday_mult = 1.17 if d.day in (1, 2, 25, 26, 27) else 1.0
        weekend_mult = 1.10 if weekend else 1.0

        # Target ~54,000 total transactions over 60 days (~900/day avg)
        targets = {
            "TelcoAggA": int(rng.randint(380, 425) * payday_mult * weekend_mult),
            "TelcoDirectB": int(rng.randint(195, 228) * payday_mult * (0.94 if weekend else 1.0)),
            "VoucherHubC": int(rng.randint(230, 268) * payday_mult * (1.16 if weekend else 1.0)),
        }

        for mod, cutoff_h, sla_file_h, cycle in MODULES:
            mod_feats = feats_by_mod[mod]
            weights = FEATURE_WEIGHTS[mod]
            target_n = targets[mod]

            next_day = d + timedelta(days=1)
            if cycle == "H+1_WORKDAY" and next_day.weekday() >= 5:
                days_to_mon = 7 - next_day.weekday()
                sched_file_dt = datetime.combine(next_day + timedelta(days=days_to_mon), datetime.min.time()).replace(hour=sla_file_h)
            else:
                sched_file_dt = datetime.combine(next_day, datetime.min.time()).replace(hour=sla_file_h)

            is_inc005 = (mod == "TelcoDirectB" and date(2026, 10, 30) <= d <= date(2026, 11, 1))
            actual_file_dt = datetime(2026, 11, 2, 14, 20, 0) if is_inc005 else (sched_file_dt + timedelta(minutes=rng.randint(-12, 22)))
            file_name = f"STL_{mod}_{d_compact}.csv"
            pull_batch = f"CORE_{d_compact}_{mod}"
            report_date = next_day.isoformat()

            inc001 = (mod == "TelcoAggA" and d == date(2026, 10, 8))
            inc002 = (mod == "TelcoAggA" and date(2026, 10, 14) <= d <= date(2026, 10, 17))
            inc003 = (mod == "TelcoAggA" and date(2026, 10, 20) <= d <= date(2026, 10, 22))
            inc007 = (mod == "TelcoDirectB" and date(2026, 11, 9) <= d <= date(2026, 11, 10))
            inc008 = (mod == "TelcoDirectB" and date(2026, 11, 12) <= d <= date(2026, 11, 13))
            inc009 = (mod == "VoucherHubC" and date(2026, 11, 18) <= d <= date(2026, 11, 19))

            inc004_drops = set(range(int(target_n * 0.68), target_n)) if (mod == "TelcoAggA" and d == date(2026, 10, 26)) else set()
            inc006_dups = set(rng.sample(range(target_n), min(215, target_n))) if (mod == "TelcoAggA" and d == date(2026, 11, 4)) else set()
            inc010_miss = set(rng.sample(range(target_n), min(140, target_n))) if (mod == "TelcoAggA" and d == date(2026, 11, 23)) else set()

            dirty_samples = (
                ["ERR-98A2", "N/A", "SEQ_NULL", "20004X91", "BAD#001", "PENDING",
                 "TMP-22B", "??991", "ERR-77Z", "NULL_REF", "99X123", "BAD_SEQ"]
                if (mod == "TelcoAggA" and d == date(2026, 10, 20))
                else []
            )
            dirty_cursor = 0

            day_core_cnt = 0
            day_prt_cnt = 0
            day_match_cnt = 0
            day_dup_cnt = 0
            day_miss_cnt = 0

            for i in range(target_n):
                feat = rng.choices(mod_feats, weights=weights, k=1)[0]
                f_code, _, sub_mod, _, denom, fee_sur, fee_adm, credit_acct, _, _, _ = feat
                channel = rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=1)[0]
                hour = rng.choices(range(24), weights=HOUR_WEIGHTS, k=1)[0]
                minute = rng.randint(0, 59)
                second = rng.randint(0, 59)
                t_time = f"{hour:02d}:{minute:02d}:{second:02d}"
                is_peak = 18 <= hour <= 21

                seq_num = str(seq_num_ctr)
                seq_num_ctr += 1
                ext_ctr += 1
                ext_id = f"GW-{d_compact}-{ext_ctr:06d}"

                if sub_mod == "POSTPAID" and inc008:
                    card_tok = masked_acct(rng, mode="LEN15")
                else:
                    card_tok = masked_acct(rng, prefix="9999")
                phone = phone_tok(rng)

                # Determine GatewayLog status
                if inc009 and sub_mod in ("PLN_TOKEN", "GAME_VOUCHER") and 16 <= hour <= 22:
                    if rng.random() < 0.82:
                        txn_status, resp_code, rt_ms = "FAILED", "51", rng.randint(240, 880)
                    else:
                        txn_status, resp_code, rt_ms = "SUCCESS", "00", rng.randint(460, 1400)
                else:
                    fail_base = 0.013 if mod == "TelcoAggA" else (0.017 if mod == "TelcoDirectB" else 0.021)
                    pend_base = 0.008 if mod == "TelcoAggA" else (0.011 if mod == "TelcoDirectB" else 0.012)
                    if is_peak:
                        fail_base *= 1.65
                        pend_base *= 1.45
                    if weekend:
                        fail_base *= 1.15
                    roll = rng.random()
                    if roll < fail_base:
                        txn_status = "FAILED"
                        resp_code = rng.choices(["68", "51", "91", "96"], weights=[0.48, 0.24, 0.16, 0.12], k=1)[0]
                        rt_ms = rng.randint(2800, 9500) if resp_code == "68" else rng.randint(350, 2300)
                    elif roll < fail_base + pend_base:
                        txn_status = "PENDING"
                        resp_code = "05"
                        rt_ms = rng.randint(3500, 12000)
                    else:
                        txn_status = "SUCCESS"
                        resp_code = "00"
                        rt_ms = max(180, min(int(rng.gauss(660 if not is_peak else 1160, 185)), 3800))

                pend_age = None
                if txn_status == "PENDING":
                    b = rng.choices(["lt1", "1to6", "6to24", "gt24"], weights=[0.30, 0.30, 0.22, 0.18], k=1)[0]
                    pend_age = round(
                        rng.uniform(0.2, 0.9) if b == "lt1" else
                        rng.uniform(1.0, 5.9) if b == "1to6" else
                        rng.uniform(6.0, 23.8) if b == "6to24" else
                        rng.uniform(24.5, 68.0), 2
                    )

                if inc009 and txn_status == "FAILED" and resp_code == "51" and sub_mod in ("PLN_TOKEN", "GAME_VOUCHER") and 16 <= hour <= 22:
                    inc_stats["INC-009"]["cnt"] += 1
                    inc_stats["INC-009"]["amt"] += denom

                internal_pulled = i not in inc010_miss
                if internal_pulled:
                    gw_rows.append((
                        ext_id, d_str, t_time, hour, mod, f_code, channel,
                        card_tok, phone, seq_num, denom, fee_sur, fee_adm,
                        txn_status, resp_code, rt_ms, pend_age,
                    ))
                else:
                    # Still occurred in Gateway/Network truth, missed only in core staging pull (INC-010)
                    gw_rows.append((
                        ext_id, d_str, t_time, hour, mod, f_code, channel,
                        card_tok, phone, seq_num, denom, fee_sur, fee_adm,
                        "SUCCESS", "00", rng.randint(450, 1100), None,
                    ))

                # SwitchLog (pending stay open in SwitchLog; diagnostic incident days saved in SwitchLogDone & NetworkSwitchReport)
                if txn_status == "PENDING" and internal_pulled:
                    sw_open_rows.append((ext_id, d_str, t_time, mod, card_tok, seq_num, denom, "PENDING"))
                elif (inc001 or inc003 or inc008 or (i % 10 == 0)) and txn_status == "SUCCESS":
                    sw_done_rows.append((ext_id, d_str, t_time, mod, card_tok, seq_num, denom, "SUCCESS"))
                if (inc001 or inc008 or (i % 15 == 0)) and txn_status == "SUCCESS":
                    nsr_rows.append((ext_id, d_str, t_time, mod, card_tok, phone, seq_num, denom, "00"))

                # Only SUCCESS transactions enter core/partner settlement reconciliation
                if internal_pulled and txn_status != "SUCCESS":
                    continue

                sr_key = (month_key, d_str, mod, sub_mod)
                sd_key = (d_str, mod)
                if sr_key not in sum_recon_status:
                    sum_recon_status[sr_key] = "HELD_DELAY" if (is_inc005 or inc003) else "VALID"

                # Track core side presence
                if not internal_pulled:
                    inc_stats["INC-010"]["cnt"] += 1
                    inc_stats["INC-010"]["amt"] += denom
                    day_miss_cnt += 1
                    row_id_ctr += 1
                    pa_rows.append((
                        f"R{row_id_ctr:07d}", file_name, report_date, d_str, t_time, d_str,
                        mod, f_code, card_tok, phone, seq_num, denom, fee_sur, fee_adm,
                        actual_file_dt.strftime("%Y-%m-%d %H:%M:%S"), 0, "EXTRACTION_GAP", 0,
                    ))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][4] += 1
                    sum_recon_acc[sr_key][5] += denom
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    sum_data_acc[sd_key][4] += 1
                    sum_data_acc[sd_key][5] += denom
                    sum_data_acc[sd_key][6] += fee_sur
                    sum_data_acc[sd_key][7] += fee_adm
                    continue

                day_core_cnt += 1
                sum_data_acc[sd_key][0] += 1
                sum_data_acc[sd_key][1] += denom
                sum_data_acc[sd_key][2] += fee_sur
                sum_data_acc[sd_key][3] += fee_adm

                # Partner row presence check (INC-004 truncated file / rare organic missing)
                if i in inc004_drops:
                    mc_rows.append((
                        ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct,
                        denom, fee_sur + fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "INCOMPLETE_FILE", 0,
                    ))
                    sum_recon_acc[sr_key][2] += 1
                    sum_recon_acc[sr_key][3] += denom
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    inc_stats["INC-004"]["cnt"] += 1
                    inc_stats["INC-004"]["amt"] += denom
                    continue

                if rng.random() < 0.0022:
                    mc_rows.append((
                        ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct,
                        denom, fee_sur + fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "ORGANIC_MISSING_PARTNER", 0,
                    ))
                    sum_recon_acc[sr_key][2] += 1
                    sum_recon_acc[sr_key][3] += denom
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    continue

                # Determine partner attributes & reconciliation fate
                row_id_ctr += 1
                r_id = f"R{row_id_ctr:07d}"
                p_card = card_tok
                p_seq = seq_num
                p_sur: int | None = fee_sur
                p_adm: int | None = fee_adm
                p_amt = denom
                p_book: str | None = d_str
                f_recv = actual_file_dt.strftime("%Y-%m-%d %H:%M:%S")
                pj_id = 4801 if mod == "TelcoAggA" else (5201 if mod == "TelcoDirectB" else 6101)

                # Two-sided unmatch / held scenarios
                if inc001:
                    p_card = card_tok.replace("9999-", "7700-")
                    mc_rows.append((ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct, denom, fee_sur+fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "KEY_MISMATCH", 0))
                    pa_rows.append((r_id, file_name, report_date, d_str, t_time, p_book, mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, "KEY_MISMATCH", 0))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][2] += 1; sum_recon_acc[sr_key][3] += denom
                    sum_recon_acc[sr_key][4] += 1; sum_recon_acc[sr_key][5] += p_amt
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt; sum_data_acc[sd_key][6] += p_sur; sum_data_acc[sd_key][7] += p_adm
                    inc_stats["INC-001"]["cnt"] += 1; inc_stats["INC-001"]["amt"] += denom
                    continue

                if inc008 and sub_mod == "POSTPAID":
                    p_card = masked_acct(rng, mode="LEN12")
                    mc_rows.append((ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct, denom, fee_sur+fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "KEY_MISMATCH", 0))
                    pa_rows.append((r_id, file_name, report_date, d_str, t_time, p_book, mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, "KEY_MISMATCH", 0))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][2] += 1; sum_recon_acc[sr_key][3] += denom
                    sum_recon_acc[sr_key][4] += 1; sum_recon_acc[sr_key][5] += p_amt
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt; sum_data_acc[sd_key][6] += p_sur; sum_data_acc[sd_key][7] += p_adm
                    inc_stats["INC-008"]["cnt"] += 1; inc_stats["INC-008"]["amt"] += denom
                    continue

                if inc007 and hour >= 20:
                    mc_rows.append((ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct, denom, fee_sur+fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "CUTOFF_GAP", 0))
                    pa_rows.append((r_id, file_name, report_date, d_str, t_time, p_book, mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, "CUTOFF_GAP", 0))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][2] += 1; sum_recon_acc[sr_key][3] += denom
                    sum_recon_acc[sr_key][4] += 1; sum_recon_acc[sr_key][5] += p_amt
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt; sum_data_acc[sd_key][6] += p_sur; sum_data_acc[sd_key][7] += p_adm
                    inc_stats["INC-007"]["cnt"] += 1; inc_stats["INC-007"]["amt"] += denom
                    continue

                if dirty_cursor < len(dirty_samples) and i >= 12 and (i % 22 == 0):
                    p_seq = dirty_samples[dirty_cursor]
                    dirty_cursor += 1
                    mc_rows.append((ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct, denom, fee_sur+fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "DATA_FORMAT", 0))
                    pa_rows.append((r_id, file_name, report_date, d_str, t_time, None, mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, "DATA_FORMAT", 0))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][2] += 1; sum_recon_acc[sr_key][3] += denom
                    sum_recon_acc[sr_key][4] += 1; sum_recon_acc[sr_key][5] += p_amt
                    sum_recon_status[sr_key] = "HELD_DELAY"
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt; sum_data_acc[sd_key][6] += p_sur; sum_data_acc[sd_key][7] += p_adm
                    inc_stats["INC-003"]["cnt"] += 1; inc_stats["INC-003"]["amt"] += denom
                    continue

                if (inc003 and d > date(2026, 10, 20)) or is_inc005:
                    reason = "DATA_FORMAT" if inc003 else "FILE_DELAY"
                    inc_key = "INC-003" if inc003 else "INC-005"
                    mc_rows.append((ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct, denom, fee_sur+fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, reason, 0))
                    pa_rows.append((r_id, file_name, report_date, d_str, t_time, None, mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, reason, 0))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][2] += 1; sum_recon_acc[sr_key][3] += denom
                    sum_recon_acc[sr_key][4] += 1; sum_recon_acc[sr_key][5] += p_amt
                    sum_recon_status[sr_key] = "HELD_DELAY"
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt; sum_data_acc[sd_key][6] += p_sur; sum_data_acc[sd_key][7] += p_adm
                    inc_stats[inc_key]["cnt"] += 1; inc_stats[inc_key]["amt"] += denom
                    continue

                if inc002:
                    if rng.random() < 0.55:
                        p_sur, p_adm, p_book = 0, None, None
                    else:
                        p_sur, p_adm, p_book = 0, 0, None
                    inc_stats["INC-002"]["cnt"] += 1
                    inc_stats["INC-002"]["amt"] += (fee_sur + fee_adm) - ((p_sur or 0) + (p_adm or 0))
                    sum_recon_status[sr_key] = "DISCREPANCY"
                elif rng.random() < 0.0015:
                    # Minor organic promo/rounding amount mismatch left unmatched on both sides
                    p_amt = denom - rng.choice([500, 1000, 1500])
                    mc_rows.append((ext_id, mod, f_code, d_str, t_time, d_str, card_tok, credit_acct, denom, fee_sur+fee_adm, fee_sur, fee_adm, phone, seq_num, pull_batch, "AMOUNT_MISMATCH", 0))
                    pa_rows.append((r_id, file_name, report_date, d_str, t_time, p_book, mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, "AMOUNT_MISMATCH", 0))
                    day_prt_cnt += 1
                    sum_recon_acc[sr_key][2] += 1; sum_recon_acc[sr_key][3] += denom
                    sum_recon_acc[sr_key][4] += 1; sum_recon_acc[sr_key][5] += p_amt
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt; sum_data_acc[sd_key][6] += (p_sur or 0); sum_data_acc[sd_key][7] += (p_adm or 0)
                    continue

                # Clean match (or INC-002 matched-with-fee-null / INC-006 double match)
                mcm_id_ctr += 1
                mcm_rows.append((
                    mcm_id_ctr, ext_id, mod, f_code, d_str, t_time, d_str,
                    card_tok, credit_acct, denom, fee_sur + fee_adm, fee_sur, fee_adm,
                    phone, seq_num, report_date, pj_id, 1,
                ))
                pam_rows.append((
                    r_id, file_name, mcm_id_ctr, ext_id, report_date, d_str, t_time, p_book,
                    mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, f_recv, 0, 1,
                ))
                day_prt_cnt += 1
                day_match_cnt += 1
                sum_recon_acc[sr_key][0] += 1; sum_recon_acc[sr_key][1] += denom
                sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt
                sum_data_acc[sd_key][6] += (p_sur or 0); sum_data_acc[sd_key][7] += (p_adm or 0)

                # INC-006: duplicate reload file -> 2nd row in PartnerAggMatch pointing to same MasterCoreMatchID!
                if i in inc006_dups:
                    row_id_ctr += 1
                    dup_file = f"STL_{mod}_{d_compact}_RELOAD.csv"
                    dup_recv = (actual_file_dt + timedelta(hours=2, minutes=14)).strftime("%Y-%m-%d %H:%M:%S")
                    pam_rows.append((
                        f"R{row_id_ctr:07d}", dup_file, mcm_id_ctr, ext_id, report_date, d_str, t_time, p_book,
                        mod, f_code, p_card, phone, p_seq, p_amt, p_sur, p_adm, dup_recv, 1, 1,
                    ))
                    day_prt_cnt += 1
                    day_dup_cnt += 1
                    sum_data_acc[sd_key][4] += 1; sum_data_acc[sd_key][5] += p_amt
                    sum_data_acc[sd_key][6] += (p_sur or 0); sum_data_acc[sd_key][7] += (p_adm or 0)
                    sum_data_acc[sd_key][8] += 1
                    sum_recon_status[sr_key] = "DISCREPANCY"
                    inc_stats["INC-006"]["cnt"] += 1
                    inc_stats["INC-006"]["amt"] += p_amt

            # Add 2 malformed trailer rows with NULL dates on Oct 20 (INC-003)
            if mod == "TelcoAggA" and d == date(2026, 10, 20):
                assert dirty_cursor == len(dirty_samples), f"Injected {dirty_cursor}/{len(dirty_samples)} dirty seq rows"
                for t_idx in range(2):
                    row_id_ctr += 1
                    pa_rows.append((
                        f"R{row_id_ctr:07d}", file_name, None, None, None, None,
                        mod, "PRE-020", "UNKNOWN", "UNKNOWN", f"TRAILER_{t_idx + 1}", 0, None, None,
                        actual_file_dt.strftime("%Y-%m-%d %H:%M:%S"), 0, "MISSING_TXN_DATE_TRAILER", 0,
                    ))
                    day_prt_cnt += 1

            # LogActivity entries (7 entities per module per day = 1,260 rows!)
            base_sched = datetime.combine(next_day, datetime.min.time()).replace(hour=2, minute=0)
            s_ftp = sched_file_dt
            schedules = [
                (1, "GetCoreHist", base_sched),
                (2, "GetFTP", s_ftp),
                (3, "ParseFile", s_ftp + timedelta(minutes=12)),
                (4, "UpdatePartnerAgg", s_ftp + timedelta(minutes=25)),
                (5, "MasterCoreVsPartner", s_ftp + timedelta(minutes=40)),
                (6, "CreateSummary", s_ftp + timedelta(minutes=52)),
                (7, "CreateSummaryData", s_ftp + timedelta(minutes=60)),
            ]

            def push_log(step, entity, sched, flag_done, rows_p, note=None, delay_m=1, dur_m=4):
                st = None if flag_done is None else (sched + timedelta(minutes=delay_m)).strftime("%Y-%m-%d %H:%M:%S")
                en = None if flag_done is None else (sched + timedelta(minutes=delay_m + dur_m)).strftime("%Y-%m-%d %H:%M:%S")
                log_act_rows.append((d_str, mod, "All", entity, step, sched.strftime("%Y-%m-%d %H:%M:%S"), st, en, flag_done, rows_p, note))

            if mod == "TelcoAggA" and d == date(2026, 11, 23):
                push_log(1, "GetCoreHist", schedules[0][2], 0, day_core_cnt, f"Connection timeout at batch 65%; {day_miss_cnt} core rows missed", 2, 11)
                push_log(2, "GetFTP", schedules[1][2], 1, day_prt_cnt, None)
                push_log(3, "ParseFile", schedules[2][2], 1, day_prt_cnt, None)
                push_log(4, "UpdatePartnerAgg", schedules[3][2], 1, day_prt_cnt, None)
                push_log(5, "MasterCoreVsPartner", schedules[4][2], 1, day_match_cnt, f"Completed with elevated PartnerAgg unmatch ({day_miss_cnt} rows)")
                push_log(6, "CreateSummary", schedules[5][2], 1, 1, "Flagged discrepancy")
                push_log(7, "CreateSummaryData", schedules[6][2], 1, 1, "Flagged incomplete core pull")
            elif is_inc005:
                push_log(1, "GetCoreHist", schedules[0][2], 1, day_core_cnt, None)
                push_log(2, "GetFTP", schedules[1][2], None, 0, "TUNDA: Partner SFTP file missing at SLA cutoff; arrived 2026-11-02 14:20")
                for st_i, ent, sch in schedules[2:]:
                    push_log(st_i, ent, sch, None, 0, f"TUNDA: waiting for upstream step {st_i - 1}")
            elif inc003:
                err_txt = (
                    "Conversion failed: 12 non-numeric SequenceNumber rows & 2 NULL-date trailers in STL_TelcoAggA_20261020.csv"
                    if d == date(2026, 10, 20)
                    else "TUNDA: blocked by unresolved upstream batch error on 2026-10-20"
                )
                push_log(1, "GetCoreHist", schedules[0][2], 1, day_core_cnt, None)
                push_log(2, "GetFTP", schedules[1][2], 1, day_prt_cnt, None)
                push_log(3, "ParseFile", schedules[2][2], 0 if d == date(2026, 10, 20) else None, day_prt_cnt, err_txt)
                push_log(4, "UpdatePartnerAgg", schedules[3][2], None, 0, "TUNDA: waiting for ParseFile")
                push_log(5, "MasterCoreVsPartner", schedules[4][2], 0, 0, "Halted — non-numeric SequenceNumber pending cleanup")
                push_log(6, "CreateSummary", schedules[5][2], None, 0, "TUNDA: waiting for MasterCoreVsPartner")
                push_log(7, "CreateSummaryData", schedules[6][2], None, 0, "TUNDA: waiting for CreateSummary")
            elif mod == "TelcoAggA" and d == date(2026, 10, 26):
                push_log(1, "GetCoreHist", schedules[0][2], 1, day_core_cnt, None)
                push_log(2, "GetFTP", schedules[1][2], 1, day_prt_cnt, "Warning: file row count ~32% below baseline")
                push_log(3, "ParseFile", schedules[2][2], 1, day_prt_cnt, None)
                push_log(4, "UpdatePartnerAgg", schedules[3][2], 1, day_prt_cnt, None)
                push_log(5, "MasterCoreVsPartner", schedules[4][2], 1, day_match_cnt, "Elevated MasterCore unmatch — truncated partner file")
                push_log(6, "CreateSummary", schedules[5][2], 1, 1, None)
                push_log(7, "CreateSummaryData", schedules[6][2], 1, 1, None)
            elif mod == "TelcoAggA" and d == date(2026, 11, 4):
                push_log(1, "GetCoreHist", schedules[0][2], 1, day_core_cnt, None)
                push_log(2, "GetFTP", schedules[1][2], 1, day_prt_cnt, f"Warning: reload file ingested (+{day_dup_cnt} duplicate rows)")
                push_log(3, "ParseFile", schedules[2][2], 1, day_prt_cnt, None)
                push_log(4, "UpdatePartnerAgg", schedules[3][2], 1, day_prt_cnt, None)
                push_log(5, "MasterCoreVsPartner", schedules[4][2], 1, day_match_cnt + day_dup_cnt, f"Warning: {day_dup_cnt} double-match pairs written")
                push_log(6, "CreateSummary", schedules[5][2], 1, 1, "Flagged TotalTxnPartner > TotalTxnCore")
                push_log(7, "CreateSummaryData", schedules[6][2], 1, 1, f"DoubleMatchCount={day_dup_cnt}")
            else:
                for st_i, ent, sch in schedules:
                    rp = day_core_cnt if st_i == 1 else (day_prt_cnt if st_i in (2, 3, 4) else (day_match_cnt if st_i == 5 else 1))
                    push_log(st_i, ent, sch, 1, rp, None, rng.randint(0, 3), rng.randint(1, 7))

            log_exec_rows.append((
                f"{report_date} 09:45:00", mod,
                4801 if mod == "TelcoAggA" else (5201 if mod == "TelcoDirectB" else 6101),
                day_match_cnt + day_dup_cnt,
                f"DataDate={d_str}" + (" | DOUBLE_MATCH_WARNING" if day_dup_cnt > 0 else ""),
            ))

    # Build SummaryRecon and SummaryData rows
    sr_rows = []
    for (mk, d_str, mod, sub_mod), vals in sorted(sum_recon_acc.items()):
        sr_rows.append((mk, d_str, mod, sub_mod, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5], sum_recon_status[(mk, d_str, mod, sub_mod)]))

    sd_rows = []
    for (d_str, mod), v in sorted(sum_data_acc.items()):
        rep_d = (date.fromisoformat(d_str) + timedelta(days=1)).isoformat()
        sd_rows.append((d_str, rep_d, mod, v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8]))

    inc_rows = [
        (m["id"], m["start"].isoformat(), m["end"].isoformat(), m["module"], m["severity"], m["category"],
         m["owner"], m["status"], inc_stats[m["id"]]["cnt"], inc_stats[m["id"]]["amt"], m["mttr"],
         m["symptom"], m["root_cause"], m["corrective"], m["preventive"])
        for m in INCIDENTS_META
    ]

    # Bulk inserts
    conn.executemany(
        """INSERT INTO GatewayLog
           (ExternalID, TxnDate, TxnTime, TxnHour, Module, FeatureCode, Channel, CardToken, PhoneToken,
            SequenceNumber, TxnAmt, SurchargeFee, AdminFee, TxnStatus, ResponseCode, ResponseTimeMs, PendingAgeHours)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        gw_rows,
    )
    conn.executemany(
        """INSERT INTO MasterCore
           (ExternalID, Module, FeatureCode, TxnDate, TxnTime, BookDate, DebitAcct, CreditAcct,
            DebitAmt, FeeAmt, SurchargeFee, AdminFee, PhoneToken, SequenceNumber, PullBatchID, UnmatchReason, FlagMatch)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        mc_rows,
    )
    conn.executemany(
        """INSERT INTO MasterCoreMatch
           (ID, ExternalID, Module, FeatureCode, TxnDate, TxnTime, BookDate, DebitAcct, CreditAcct,
            DebitAmt, FeeAmt, SurchargeFee, AdminFee, PhoneToken, SequenceNumber, MatchDate, ParamJoinID, FlagMatch)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        mcm_rows,
    )
    conn.executemany(
        """INSERT INTO PartnerAgg
           (RowId, FileName, ReportDate, TxnDate, TxnTime, BookDate, Module, FeatureCode, CardToken, PhoneToken,
            SequenceNumber, Amount, SurchargeFee, AdminFee, FileReceivedAt, IsDuplicateRow, UnmatchReason, FlagMatch)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        pa_rows,
    )
    conn.executemany(
        """INSERT INTO PartnerAggMatch
           (RowId, FileName, MasterCoreMatchID, ExternalID, ReportDate, TxnDate, TxnTime, BookDate, Module,
            FeatureCode, CardToken, PhoneToken, SequenceNumber, Amount, SurchargeFee, AdminFee, FileReceivedAt, IsDuplicateRow, FlagMatch)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        pam_rows,
    )
    conn.executemany(
        "INSERT INTO SwitchLog (ExternalID, TxnDate, TxnTime, Module, CardToken, SequenceNumber, Amount, SwitchStatus) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        sw_open_rows,
    )
    conn.executemany(
        "INSERT INTO SwitchLogDone (ExternalID, TxnDate, TxnTime, Module, CardToken, SequenceNumber, Amount, SwitchStatus) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        sw_done_rows,
    )
    conn.executemany(
        "INSERT INTO NetworkSwitchReport (ExternalID, TxnDate, TxnTime, Module, CardToken, PhoneToken, SequenceNumber, Amount, ErrCode) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        nsr_rows,
    )
    conn.executemany(
        """INSERT INTO SummaryRecon
           (PeriodMonth, DataDate, Module, SubModule, QtyTxnMatch, TotalAmtMatch,
            QtyTxnUnmatchCore, TotalAmtUnmatchCore, QtyTxnUnmatchPartner, TotalAmtUnmatchPartner, ReportStatus)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        sr_rows,
    )
    conn.executemany(
        """INSERT INTO SummaryData
           (TxnDate, ReportDate, Module, TotalTxnCore, TotalAmtCore, TotalFeeSurchargeCore, TotalFeeAdminCore,
            TotalTxnPartner, TotalAmtPartner, TotalFeeSurchargePartner, TotalFeeAdminPartner, DoubleMatchCount)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        sd_rows,
    )
    conn.executemany(
        """INSERT INTO LogActivity
           (DataDate, Module, SubModule, Entity, StepOrder, ScheduledAt, StartedAt, EndedAt, FlagDone, RowsProcessed, Note)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        log_act_rows,
    )
    conn.executemany(
        "INSERT INTO LogExecute (DateExec, Module, ParamJoinID, RowsMatched, Note) VALUES (?, ?, ?, ?, ?)",
        log_exec_rows,
    )
    conn.executemany(
        """INSERT INTO IncidentRCA
           (IncidentID, StartDate, EndDate, Module, Severity, Category, OwnerTeam, Status,
            AffectedTxnCount, ImpactedAmountIDR, MTTRHours, SymptomSummary, RootCause, CorrectiveAction, PreventiveAction)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        inc_rows,
    )

    conn.commit()
    conn.execute("VACUUM;")

    print("=== 50K+ Synthetic Dataset Generated ===")
    for tbl in [
        "RefFeature", "RefFee", "RefCardBin", "GatewayLog",
        "MasterCore", "MasterCoreMatch", "PartnerAgg", "PartnerAggMatch",
        "SwitchLog", "SwitchLogDone", "NetworkSwitchReport",
        "SummaryRecon", "SummaryData", "ParamFeature", "ParamFeatureDep",
        "ParamJoin", "LogActivity", "LogExecute", "IncidentRCA",
    ]:
        n = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl:22s}: {n:>7,} rows")

    # Export compact summary/master raw CSVs to keep repo lightweight
    for tbl in ["RefFeature", "RefFee", "RefCardBin", "SummaryRecon", "SummaryData", "ParamJoin", "LogActivity", "IncidentRCA"]:
        export_csv(conn, tbl, RAW_DIR / f"{tbl}.csv")

    print(f"\nDB Size: {DB_PATH.stat().st_size / (1024*1024):.2f} MB -> {DB_PATH}")
    print("\n=== Incident Impact Summary ===")
    for r in conn.execute("SELECT IncidentID, StartDate, Module, Category, AffectedTxnCount, ImpactedAmountIDR FROM IncidentRCA ORDER BY ImpactedAmountIDR DESC"):
        print(f"  {r[0]} | {r[1]} | {r[2]:12s} | {r[3]:16s} | {r[4]:>4} txns | Rp {r[5]:>12,}")

    conn.close()


if __name__ == "__main__":
    main()
