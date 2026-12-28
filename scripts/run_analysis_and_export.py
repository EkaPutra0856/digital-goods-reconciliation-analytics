"""
run_analysis_and_export.py
--------------------------
Author: Eka Putra

Executes all analytical, QC, and RCA SQL queries against
data/digital_goods_recon.db, validates reconciliation invariants,
exports BI-ready CSVs to exports/, and writes exports/dashboard_data.json
for the offline interactive BI dashboard.
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "digital_goods_recon.db"
SQL_FILES = [
    BASE_DIR / "sql" / "02_transaction_kpis.sql",
    BASE_DIR / "sql" / "03_reconciliation_qc.sql",
    BASE_DIR / "sql" / "04_root_cause_analysis.sql",
]
EXPORTS_DIR = BASE_DIR / "exports"

QUERY_TAG_RE = re.compile(r"^--\s*@query:\s*([a-zA-Z0-9_]+)\s*$")


def parse_named_queries(sql_path: Path) -> list[tuple[str, str]]:
    queries: list[tuple[str, str]] = []
    current_name: str | None = None
    buffer: list[str] = []

    for line in sql_path.read_text(encoding="utf-8").splitlines():
        m = QUERY_TAG_RE.match(line.strip())
        if m:
            if current_name and buffer:
                sql_txt = "\n".join(buffer).strip()
                if sql_txt:
                    queries.append((current_name, sql_txt))
            current_name = m.group(1)
            buffer = []
        elif current_name is not None:
            buffer.append(line)

    if current_name and buffer:
        sql_txt = "\n".join(buffer).strip()
        if sql_txt:
            queries.append((current_name, sql_txt))

    return queries


def execute_and_save(conn: sqlite3.Connection, name: str, sql_text: str) -> list[dict]:
    cur = conn.execute(sql_text)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()

    csv_path = EXPORTS_DIR / f"{name}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(cols)
        writer.writerows(rows)

    return [dict(zip(cols, row)) for row in rows]


def main() -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    results: dict[str, list[dict]] = {}
    print("=== Executing SQL Portfolio Queries (50K+ Schema) ===")
    for sql_file in SQL_FILES:
        parsed = parse_named_queries(sql_file)
        print(f"\n[{sql_file.name}] ({len(parsed)} queries)")
        for q_name, q_sql in parsed:
            records = execute_and_save(conn, q_name, q_sql)
            results[q_name] = records
            print(f"  OK | {q_name:32s} -> {len(records):>4} rows | exports/{q_name}.csv")

    extra_queries = {
        "dashboard_daily_module": """
            SELECT
                TxnDate AS txn_date,
                Module AS module_name,
                COUNT(*) AS total_txn,
                SUM(TxnAmt) AS total_gtv_idr,
                SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
                SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
                SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
                SUM(CASE WHEN ResponseCode = '51' THEN 1 ELSE 0 END) AS stockout_txn,
                SUM(CASE WHEN ResponseCode = '68' THEN 1 ELSE 0 END) AS timeout_txn,
                ROUND(AVG(ResponseTimeMs), 1) AS avg_rt_ms
            FROM GatewayLog
            GROUP BY TxnDate, Module
            ORDER BY TxnDate, Module
        """,
        "dashboard_hourly_module": """
            SELECT
                Module AS module_name,
                TxnHour AS txn_hour,
                COUNT(*) AS total_txn,
                SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn,
                SUM(CASE WHEN TxnStatus = 'FAILED'  THEN 1 ELSE 0 END) AS failed_txn,
                SUM(CASE WHEN TxnStatus = 'PENDING' THEN 1 ELSE 0 END) AS pending_txn,
                SUM(CASE WHEN ResponseCode = '51' THEN 1 ELSE 0 END) AS stockout_txn,
                SUM(CASE WHEN ResponseCode = '68' THEN 1 ELSE 0 END) AS timeout_txn,
                ROUND(AVG(ResponseTimeMs), 1) AS avg_rt_ms
            FROM GatewayLog
            GROUP BY Module, TxnHour
            ORDER BY Module, TxnHour
        """,
        "dashboard_recon_module_daily": """
            SELECT
                DataDate AS data_date,
                Module AS module_name,
                SUM(QtyTxnMatch) AS qty_match,
                SUM(QtyTxnUnmatchCore) AS qty_unmatch_core,
                SUM(QtyTxnUnmatchPartner) AS qty_unmatch_partner,
                SUM(TotalAmtMatch) AS amt_match_idr,
                SUM(TotalAmtUnmatchCore) AS amt_unmatch_core_idr,
                SUM(TotalAmtUnmatchPartner) AS amt_unmatch_partner_idr
            FROM SummaryRecon
            GROUP BY DataDate, Module
            ORDER BY DataDate, Module
        """,
        "dashboard_pipeline_exceptions": """
            SELECT
                DataDate AS data_date,
                Module AS module_name,
                Entity AS entity,
                StepOrder AS step_order,
                FlagDone AS flag_done,
                RowsProcessed AS rows_processed,
                Note AS note
            FROM LogActivity
            WHERE FlagDone IS NULL OR FlagDone = 0
            ORDER BY DataDate, Module, StepOrder
        """,
        "dashboard_channel_module": """
            SELECT
                Module AS module_name,
                Channel AS channel,
                COUNT(*) AS total_txn,
                SUM(TxnAmt) AS total_gtv_idr,
                SUM(CASE WHEN TxnStatus = 'SUCCESS' THEN 1 ELSE 0 END) AS success_txn
            FROM GatewayLog
            GROUP BY Module, Channel
            ORDER BY Module, total_txn DESC
        """,
    }
    print("\n[Extra BI slices]")
    for q_name, q_sql in extra_queries.items():
        records = execute_and_save(conn, q_name, q_sql)
        results[q_name] = records
        print(f"  OK | {q_name:32s} -> {len(records):>4} rows | exports/{q_name}.csv")

    ov = results["kpi_executive_overview"][0]
    assert ov["total_txn"] >= 50000, f"Expected >= 50,000 txns, got {ov['total_txn']}"
    assert ov["success_txn"] + ov["failed_txn"] + ov["pending_txn"] == ov["total_txn"], "Status count mismatch!"
    assert ov["success_gtv_idr"] + ov["failed_gtv_idr"] + ov["pending_gtv_idr"] == ov["total_gtv_idr"], "GTV sum mismatch!"
    assert len(results["qc_duplicate_double_match"]) >= 1, "Expected INC-006 double match!"
    assert len(results["qc_fee_discrepancy_audit"]) == 4, f"Expected 4 fee-error days, got {len(results['qc_fee_discrepancy_audit'])}"
    assert len(results["qc_dirty_format_anomalies"]) == 14, f"Expected 14 dirty rows (12 seq + 2 trailer), got {len(results['qc_dirty_format_anomalies'])}"
    assert len(results["rca_loose_join_key_mismatch"]) >= 4, "Expected INC-001 & INC-008 loose-join rows!"
    assert len(results["rca_incident_impact_ranking"]) == 10, "Expected 10 incidents!"
    assert len(results["rca_truncation_vs_extraction_gap"]) == 3, "Expected 3 control-total breaches!"

    # Verify MasterCoreMatch vs PartnerAggMatch diff equals exact double match rows
    mcm_cnt = conn.execute("SELECT COUNT(*) FROM MasterCoreMatch").fetchone()[0]
    pam_cnt = conn.execute("SELECT COUNT(*) FROM PartnerAggMatch").fetchone()[0]
    assert pam_cnt - mcm_cnt == ov["double_match_cnt"], f"Match diff mismatch: {pam_cnt - mcm_cnt} vs {ov['double_match_cnt']}"

    print("\n=== Integrity Assertions PASSED ===")
    print(f"  Total Txn (GatewayLog) : {ov['total_txn']:,}")
    print(f"  Total GTV              : Rp {ov['total_gtv_idr']:,}")
    print(f"  Success / Fail / Pend  : {ov['success_rate_pct']}% / {ov['failure_rate_pct']}% / {ov['pending_rate_pct']}%")
    print(f"  MasterCoreMatch        : {mcm_cnt:,} | PartnerAggMatch: {pam_cnt:,} (+{pam_cnt - mcm_cnt} double match)")
    print(f"  Clean Match Rate       : {ov['clean_recon_match_pct']}%")
    print(f"  Fee Variance (INC-002) : Rp {ov['total_fee_diff_idr']:,}")
    print(f"  LogActivity SLA        : {ov['pipeline_on_time_pct']}%")

    json_path = EXPORTS_DIR / "dashboard_data.json"
    json_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved combined BI JSON -> exports/dashboard_data.json ({json_path.stat().st_size:,} bytes)")
    conn.close()


if __name__ == "__main__":
    main()
