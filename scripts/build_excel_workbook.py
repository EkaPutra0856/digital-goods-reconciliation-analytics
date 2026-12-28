"""
build_excel_workbook.py
-----------------------
Author: Eka Putra

Builds a presentation-ready 8-sheet Excel QC & Reconciliation Workbook:
  exports/Digital_Goods_QC_Reconciliation_Report.xlsx

Uses dynamic Excel formulas referencing detail tabs, conditional formatting,
native openpyxl charts, and clean corporate styling.
"""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_JSON = BASE_DIR / "exports" / "dashboard_data.json"
OUT_XLSX = BASE_DIR / "exports" / "Digital_Goods_QC_Reconciliation_Report.xlsx"

NAVY = "0F172A"
BLUE = "1E3A8A"
BLUE_SOFT = "DBEAFE"
ZEBRA = "F8FAFC"
BORDER_HEX = "CBD5E1"
WHITE = "FFFFFF"
RED_BG = "FEE2E2"
RED_FG = "991B1B"
AMBER_BG = "FEF3C7"
AMBER_FG = "92400E"
MUTED = "64748B"

THIN_SIDE = Side(style="thin", color=BORDER_HEX)
GRID_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
HDR_FONT = Font(name="Calibri", size=10, bold=True, color=WHITE)
BODY_FONT = Font(name="Calibri", size=10, color=NAVY)
TITLE_FONT = Font(name="Calibri", size=16, bold=True, color=WHITE)
SUBTITLE_FONT = Font(name="Calibri", size=10, color="E2E8F0")
SEC_FONT = Font(name="Calibri", size=11, bold=True, color=BLUE)

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_BLUE = PatternFill("solid", fgColor=BLUE)
FILL_SOFT = PatternFill("solid", fgColor=BLUE_SOFT)
FILL_ZEBRA = PatternFill("solid", fgColor=ZEBRA)
FILL_RED = PatternFill("solid", fgColor=RED_BG)
FILL_AMBER = PatternFill("solid", fgColor=AMBER_BG)

IDR_FMT = '#,##0'
INT_FMT = '#,##0'
PCT_DEC_FMT = '0.00%'


def auto_fit(ws, min_w: int = 10, max_w: int = 44, skip_rows: int = 0) -> None:
    col_widths: dict[int, int] = {}
    for row in ws.iter_rows(min_row=skip_rows + 1):
        for cell in row:
            if cell.value is None:
                continue
            val = str(cell.value)
            if val.startswith("="):
                continue
            longest = max((len(line) for line in val.split("\n")), default=0)
            col_widths[cell.column] = max(col_widths.get(cell.column, min_w), min(longest + 3, max_w))
    for idx, w in col_widths.items():
        ws.column_dimensions[get_column_letter(idx)].width = w


def style_header_row(ws, row_idx: int, col_count: int, fill=FILL_BLUE) -> None:
    for c in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = fill
        cell.font = HDR_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = GRID_BORDER
    ws.row_dimensions[row_idx].height = 28


def write_banner(ws, max_col: int, title: str, subtitle: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = TITLE_FONT
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = SUBTITLE_FONT
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for r in (1, 2):
        for c in range(1, max_col + 1):
            ws.cell(row=r, column=c).fill = FILL_NAVY
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 20
    ws.row_dimensions[3].height = 10


def write_section_title(ws, row_idx: int, col_span: int, text: str) -> None:
    ws.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=col_span)
    cell = ws.cell(row=row_idx, column=1, value=text)
    cell.font = SEC_FONT
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for c in range(1, col_span + 1):
        ws.cell(row=row_idx, column=c).fill = FILL_SOFT
        ws.cell(row=row_idx, column=c).border = Border(bottom=Side(style="medium", color=BLUE))
    ws.row_dimensions[row_idx].height = 23


def write_table(
    ws,
    start_row: int,
    headers: list[str],
    rows: list[list],
    col_formats: dict[int, str] | None = None,
    col_aligns: dict[int, str] | None = None,
    wrap_cols: set[int] | None = None,
    header_fill=FILL_BLUE,
) -> int:
    for i, h in enumerate(headers, start=1):
        ws.cell(row=start_row, column=i, value=h)
    style_header_row(ws, start_row, len(headers), fill=header_fill)
    r_idx = start_row + 1
    for offset, row in enumerate(rows):
        fill = FILL_ZEBRA if offset % 2 == 1 else PatternFill("solid", fgColor=WHITE)
        for c_idx, val in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = BODY_FONT
            cell.fill = fill
            cell.border = GRID_BORDER
            if col_formats and c_idx in col_formats:
                cell.number_format = col_formats[c_idx]
            h_align = (col_aligns or {}).get(c_idx, "left")
            cell.alignment = Alignment(
                horizontal=h_align,
                vertical="center",
                wrap_text=bool(wrap_cols and c_idx in wrap_cols),
            )
        r_idx += 1
    return r_idx - 1


def build_workbook(data: dict) -> None:
    wb = Workbook()
    wb.properties.title = "Digital Goods Transaction QC & Reconciliation Report (54K+)"
    wb.properties.creator = "Eka Putra"
    wb.properties.subject = "Business Performance Analysis, QC Audit & RCA (Synthetic Dataset)"

    ws_exec = wb.active
    ws_exec.title = "Executive Summary"
    ws_exec.sheet_properties.tabColor = "0F172A"
    ws_exec.views.sheetView[0].showGridLines = False

    ws_daily = wb.create_sheet("Daily Trend")
    ws_daily.sheet_properties.tabColor = "1E3A8A"
    ws_mod = wb.create_sheet("Module & Channel")
    ws_mod.sheet_properties.tabColor = "0D9488"
    ws_prod = wb.create_sheet("Product Availability")
    ws_prod.sheet_properties.tabColor = "D97706"
    ws_hour = wb.create_sheet("Hourly Peak Profile")
    ws_hour.sheet_properties.tabColor = "7C3AED"
    ws_qc = wb.create_sheet("QC & Audit")
    ws_qc.sheet_properties.tabColor = "DC2626"
    ws_pipe = wb.create_sheet("LogActivity SLA")
    ws_pipe.sheet_properties.tabColor = "475569"
    ws_inc = wb.create_sheet("Incident RCA")
    ws_inc.sheet_properties.tabColor = "B91C1C"

    # Sheet 2: Daily Trend
    write_banner(
        ws_daily, 12,
        "DAILY TRANSACTION TREND — GatewayLog (54,432 Txns)",
        "Periode: 1 Okt 2026 – 29 Nov 2026 (60 hari)  |  Kolom SR/FR/PR memakai rumus Excel dinamis  |  Author: Eka Putra",
    )
    daily_rows = []
    for i, r in enumerate(data["kpi_daily_trend"], start=5):
        daily_rows.append([
            r["txn_date"], r["total_txn"], r["total_gtv_idr"],
            r["success_txn"], r["failed_txn"], r["pending_txn"],
            r["out_of_stock_txn"], r["timeout_txn"],
            f"=IF(B{i}=0,0,D{i}/B{i})",
            f"=IF(B{i}=0,0,E{i}/B{i})",
            f"=IF(B{i}=0,0,F{i}/B{i})",
            r["avg_rt_ms"],
        ])
    last_daily = write_table(
        ws_daily, 4,
        ["Date", "Total Txn", "GTV (IDR)", "Success", "Failed", "Pending", "RC 51 StockOut", "RC 68 Timeout", "Success Rate", "Failure Rate", "Pending Rate", "Avg RT (ms)"],
        daily_rows,
        col_formats={2: INT_FMT, 3: IDR_FMT, 4: INT_FMT, 5: INT_FMT, 6: INT_FMT, 7: INT_FMT, 8: INT_FMT, 9: PCT_DEC_FMT, 10: PCT_DEC_FMT, 11: PCT_DEC_FMT, 12: '#,##0.0'},
        col_aligns={1: "center", 2: "right", 3: "right", 4: "right", 5: "right", 6: "right", 7: "right", 8: "right", 9: "right", 10: "right", 11: "right", 12: "right"},
    )
    tot_r = last_daily + 1
    ws_daily.cell(tot_r, 1, "TOTAL / AVG").font = Font(bold=True, color=NAVY)
    for c_idx in range(2, 9):
        col_l = get_column_letter(c_idx)
        cell = ws_daily.cell(tot_r, c_idx, f"=SUM({col_l}5:{col_l}{last_daily})")
        cell.font = Font(bold=True, color=NAVY)
        cell.number_format = IDR_FMT if c_idx == 3 else INT_FMT
        cell.alignment = Alignment(horizontal="right")
    for c_idx, num_col in [(9, "D"), (10, "E"), (11, "F")]:
        cell = ws_daily.cell(tot_r, c_idx, f"=IF(B{tot_r}=0,0,{num_col}{tot_r}/B{tot_r})")
        cell.font = Font(bold=True, color=NAVY)
        cell.number_format = PCT_DEC_FMT
        cell.alignment = Alignment(horizontal="right")
    avg_rt_cell = ws_daily.cell(tot_r, 12, f"=AVERAGE(L5:L{last_daily})")
    avg_rt_cell.font = Font(bold=True, color=NAVY)
    avg_rt_cell.number_format = '#,##0.0'
    avg_rt_cell.alignment = Alignment(horizontal="right")
    for c_idx in range(1, 13):
        ws_daily.cell(tot_r, c_idx).fill = FILL_SOFT
        ws_daily.cell(tot_r, c_idx).border = GRID_BORDER

    ws_daily.conditional_formatting.add(
        f"I5:I{last_daily}",
        CellIsRule(operator="lessThan", formula=["0.95"], fill=FILL_RED, font=Font(color=RED_FG, bold=True)),
    )
    ws_daily.conditional_formatting.add(
        f"G5:G{last_daily}",
        CellIsRule(operator="greaterThanOrEqual", formula=["15"], fill=FILL_AMBER, font=Font(color=AMBER_FG, bold=True)),
    )
    ws_daily.freeze_panes = "A5"
    auto_fit(ws_daily, skip_rows=3)

    lc_daily = LineChart()
    lc_daily.title = "Daily Success Rate (Oct–Nov 2026)"
    lc_daily.y_axis.number_format = "0%"
    lc_daily.y_axis.scaling.min = 0.78
    lc_daily.y_axis.scaling.max = 1.00
    lc_daily.height = 10
    lc_daily.width = 24
    lc_daily.add_data(Reference(ws_daily, min_col=9, min_row=4, max_row=last_daily), titles_from_data=True)
    lc_daily.set_categories(Reference(ws_daily, min_col=1, min_row=5, max_row=last_daily))
    lc_daily.series[0].graphicalProperties.line.solidFill = "1E3A8A"
    lc_daily.series[0].graphicalProperties.line.width = 26000
    ws_daily.add_chart(lc_daily, "N4")

    # Sheet 3: Module & Channel
    write_banner(
        ws_mod, 12,
        "MODULE & CHANNEL PERFORMANCE SCORECARD",
        "TelcoAggA, TelcoDirectB, VoucherHubC  |  MasterCore vs PartnerAgg Clean Match & Fee Audit  |  Author: Eka Putra",
    )
    write_section_title(ws_mod, 4, 12, "1. Module Performance Scorecard")
    m_rows = []
    for i, r in enumerate(data["kpi_module_performance"], start=6):
        m_rows.append([
            r["module_name"], r["total_txn"], r["total_gtv_idr"],
            r["success_txn"], r["failed_txn"], r["pending_txn"],
            f"=IF(B{i}=0,0,D{i}/B{i})",
            r["avg_rt_ms"],
            r["clean_match_rate_pct"] / 100.0,
            r["qty_unmatch_core"],
            r["qty_unmatch_partner"],
            r["double_match_rows"],
        ])
    last_m = write_table(
        ws_mod, 5,
        ["Module", "Total Txn", "GTV (IDR)", "Success", "Failed", "Pending", "Success Rate", "Avg RT (ms)", "Clean Match %", "Unmatch Core", "Unmatch Partner", "Double Match"],
        m_rows,
        col_formats={2: INT_FMT, 3: IDR_FMT, 4: INT_FMT, 5: INT_FMT, 6: INT_FMT, 7: PCT_DEC_FMT, 8: '#,##0.0', 9: PCT_DEC_FMT, 10: INT_FMT, 11: INT_FMT, 12: INT_FMT},
        col_aligns={1: "left", 2: "right", 3: "right", 4: "right", 5: "right", 6: "right", 7: "right", 8: "right", 9: "right", 10: "right", 11: "right", 12: "right"},
    )
    write_section_title(ws_mod, last_m + 2, 10, "2. Channel Performance Breakdown")
    ch_start = last_m + 4
    ch_rows = [
        [r["channel"], r["total_txn"], r["volume_share_pct"] / 100.0, r["total_gtv_idr"], r["success_gtv_idr"],
         r["avg_ticket_size_idr"], r["success_rate_pct"] / 100.0, r["failure_rate_pct"] / 100.0, r["pending_rate_pct"] / 100.0, r["avg_rt_ms"]]
        for r in data["kpi_channel_performance"]
    ]
    write_table(
        ws_mod, ch_start - 1,
        ["Channel", "Total Txn", "Volume Share", "Total GTV (IDR)", "Success GTV (IDR)", "Avg Ticket (IDR)", "Success Rate", "Failure Rate", "Pending Rate", "Avg RT (ms)"],
        ch_rows,
        col_formats={2: INT_FMT, 3: PCT_DEC_FMT, 4: IDR_FMT, 5: IDR_FMT, 6: IDR_FMT, 7: PCT_DEC_FMT, 8: PCT_DEC_FMT, 9: PCT_DEC_FMT, 10: '#,##0.0'},
        col_aligns={1: "center", 2: "right", 3: "right", 4: "right", 5: "right", 6: "right", 7: "right", 8: "right", 9: "right", 10: "right"},
    )
    bc_m = BarChart()
    bc_m.type = "col"
    bc_m.title = "Total GTV by Module (IDR)"
    bc_m.y_axis.number_format = '#,##0'
    bc_m.height = 10
    bc_m.width = 16
    bc_m.add_data(Reference(ws_mod, min_col=3, min_row=5, max_row=last_m), titles_from_data=True)
    bc_m.set_categories(Reference(ws_mod, min_col=1, min_row=6, max_row=last_m))
    bc_m.legend = None
    bc_m.series[0].graphicalProperties.solidFill = "1E3A8A"
    ws_mod.add_chart(bc_m, "A16")
    auto_fit(ws_mod, skip_rows=4)

    # Sheet 4: Product Availability
    write_banner(
        ws_prod, 12,
        "PRODUCT & SKU AVAILABILITY MONITOR (RefFeature + GatewayLog)",
        "18 SKU diurutkan berdasarkan Stock-Out Rate (RC 51) tertinggi  |  Author: Eka Putra",
    )
    prod_rows = [
        [r["product_category"], r["feature_code"], r["feature_name"], r["module_name"], r["denomination"],
         r["total_txn"], r["success_txn"], r["failed_txn"], r["out_of_stock_cnt"],
         r["est_lost_gtv_stockout_idr"], r["success_rate_pct"] / 100.0, r["stockout_rate_pct"] / 100.0]
        for r in data["kpi_product_availability"]
    ]
    last_prod = write_table(
        ws_prod, 4,
        ["Category", "FeatureCode", "Feature Name", "Module", "Denom (IDR)", "Total Txn", "Success", "Failed", "Out-of-Stock", "Lost GTV (IDR)", "Success Rate", "Stock-Out %"],
        prod_rows,
        col_formats={5: IDR_FMT, 6: INT_FMT, 7: INT_FMT, 8: INT_FMT, 9: INT_FMT, 10: IDR_FMT, 11: PCT_DEC_FMT, 12: PCT_DEC_FMT},
        col_aligns={1: "center", 2: "center", 4: "center", 5: "right", 6: "right", 7: "right", 8: "right", 9: "right", 10: "right", 11: "right", 12: "right"},
    )
    ws_prod.conditional_formatting.add(
        f"L5:L{last_prod}",
        CellIsRule(operator="greaterThanOrEqual", formula=["0.02"], fill=FILL_RED, font=Font(color=RED_FG, bold=True)),
    )
    ws_prod.conditional_formatting.add(
        f"K5:K{last_prod}",
        CellIsRule(operator="lessThan", formula=["0.96"], fill=FILL_AMBER, font=Font(color=AMBER_FG, bold=True)),
    )
    ws_prod.freeze_panes = "A5"
    auto_fit(ws_prod, skip_rows=3)

    # Sheet 5: Hourly Peak Profile
    write_banner(
        ws_hour, 10,
        "HOURLY TRAFFIC, FAILURE RATE & LATENCY PROFILE",
        "Identifikasi risiko jam sibuk (18:00–21:00) terhadap RC 68 Timeout & RC 51 Out-of-Stock  |  Author: Eka Putra",
    )
    h_rows = [
        [f"{r['txn_hour']:02d}:00", r["traffic_band"], r["total_txn"], r["success_txn"], r["failed_txn"],
         r["pending_txn"], r["out_of_stock_cnt"], r["timeout_cnt"], r["failure_rate_pct"] / 100.0, r["avg_rt_ms"]]
        for r in data["kpi_hourly_peak_profile"]
    ]
    last_h = write_table(
        ws_hour, 4,
        ["Hour", "Band", "Total Txn", "Success", "Failed", "Pending", "Stock-Out", "Timeout", "Failure Rate", "Avg RT (ms)"],
        h_rows,
        col_formats={3: INT_FMT, 4: INT_FMT, 5: INT_FMT, 6: INT_FMT, 7: INT_FMT, 8: INT_FMT, 9: PCT_DEC_FMT, 10: '#,##0.0'},
        col_aligns={1: "center", 2: "center", 3: "right", 4: "right", 5: "right", 6: "right", 7: "right", 8: "right", 9: "right", 10: "right"},
    )
    ws_hour.conditional_formatting.add(
        f"I5:I{last_h}",
        ColorScaleRule(start_type="min", start_color="DCFCE7", mid_type="percentile", mid_value=50, mid_color="FEF3C7", end_type="max", end_color="FEE2E2"),
    )
    bc_h = BarChart()
    bc_h.type = "col"
    bc_h.title = "Hourly Failure Rate (%)"
    bc_h.y_axis.number_format = "0.0%"
    bc_h.height = 10
    bc_h.width = 20
    bc_h.add_data(Reference(ws_hour, min_col=9, min_row=4, max_row=last_h), titles_from_data=True)
    bc_h.set_categories(Reference(ws_hour, min_col=1, min_row=5, max_row=last_h))
    bc_h.legend = None
    bc_h.series[0].graphicalProperties.solidFill = "DC2626"
    ws_hour.add_chart(bc_h, "L4")
    ws_hour.freeze_panes = "A5"
    auto_fit(ws_hour, skip_rows=3)

    # Sheet 6: QC & Audit
    write_banner(
        ws_qc, 8,
        "QUALITY CONTROL (QC) & RECONCILIATION AUDIT",
        "Audit dinamis: Double-Match PartnerAggMatch, Fee Variance SummaryData, Format Error PartnerAgg, Pending Aging  |  Author: Eka Putra",
    )
    cur_r = 4
    write_section_title(ws_qc, cur_r, 8, "1. Double-Match Detector on PartnerAggMatch (INC-006 Overpayment Risk)")
    dup_rows = [
        [r["txn_date"], r["module_name"], r["duplicated_core_ids"], r["excess_partner_rows"],
         r["overpayment_risk_idr"], r["max_files_per_txn"], r["files_involved"], "CRITICAL"]
        for r in data["qc_duplicate_double_match"]
    ]
    cur_r = write_table(
        ws_qc, cur_r + 1,
        ["Date", "Module", "Dup Core IDs", "Excess Rows", "Overpayment Risk (IDR)", "Max Files", "Files Involved", "Alert"],
        dup_rows,
        col_formats={3: INT_FMT, 4: INT_FMT, 5: IDR_FMT, 6: INT_FMT},
        col_aligns={1: "center", 2: "center", 3: "right", 4: "right", 5: "right", 6: "center", 8: "center"},
        header_fill=PatternFill("solid", fgColor="991B1B"),
    ) + 2

    write_section_title(ws_qc, cur_r, 8, "2. Fee Surcharge & Admin Audit (MasterCoreMatch vs PartnerAggMatch)")
    fee_start_row = cur_r + 2
    fee_rows = [
        [r["txn_date"], r["module_name"], r["comparable_txns"], r["core_total_fee_idr"],
         r["partner_total_fee_idr"], r["fee_variance_idr"], r["null_fee_rows"], r["fee_anomaly_pct"] / 100.0]
        for r in data["qc_fee_discrepancy_audit"]
    ]
    fee_end_row = write_table(
        ws_qc, cur_r + 1,
        ["Date", "Module", "Comparable Txns", "Core Fee (IDR)", "Partner Fee (IDR)", "Variance (IDR)", "NULL Fee Rows", "Anomaly %"],
        fee_rows,
        col_formats={3: INT_FMT, 4: IDR_FMT, 5: IDR_FMT, 6: IDR_FMT, 7: INT_FMT, 8: PCT_DEC_FMT},
        col_aligns={1: "center", 2: "center", 3: "right", 4: "right", 5: "right", 6: "right", 7: "right", 8: "right"},
    )
    cur_r = fee_end_row + 2

    write_section_title(ws_qc, cur_r, 8, "3. Dirty Format Quarantine on PartnerAgg (INC-003)")
    fmt_rows = [
        [r["module_name"], r["txn_date"], r["file_name"], r["defect_type"], r["row_id"], r["raw_sequence_number"], r["amount_idr"], r["status_note"]]
        for r in data["qc_dirty_format_anomalies"]
    ]
    cur_r = write_table(
        ws_qc, cur_r + 1,
        ["Module", "Date", "FileName", "Defect Type", "RowId", "Raw SequenceNumber", "Amount (IDR)", "Note"],
        fmt_rows,
        col_formats={7: IDR_FMT},
        col_aligns={1: "center", 2: "center", 5: "center", 6: "center", 7: "right", 8: "center"},
    ) + 2

    write_section_title(ws_qc, cur_r, 7, "4. Pending Transaction Aging Buckets (>24h = SLA Breach)")
    age_start = cur_r + 2
    age_rows = [
        [r["module_name"], r["aging_bucket"], r["pending_txn_count"], r["locked_amount_idr"],
         r["avg_age_hours"], r["max_age_hours"], r["pct_within_module"] / 100.0]
        for r in data["qc_pending_aging_buckets"]
    ]
    age_end = write_table(
        ws_qc, cur_r + 1,
        ["Module", "Aging Bucket", "Pending Txns", "Locked GTV (IDR)", "Avg Age (h)", "Max Age (h)", "Share %"],
        age_rows,
        col_formats={3: INT_FMT, 4: IDR_FMT, 5: '0.0', 6: '0.0', 7: PCT_DEC_FMT},
        col_aligns={1: "center", 3: "right", 4: "right", 5: "right", 6: "right", 7: "right"},
    )
    ws_qc.conditional_formatting.add(
        f"B{age_start}:B{age_end}",
        CellIsRule(operator="equal", formula=['"4. > 24 Hours (SLA Breach)"'], fill=FILL_RED, font=Font(color=RED_FG, bold=True)),
    )
    auto_fit(ws_qc, skip_rows=4, max_w=38)

    # Sheet 7: LogActivity SLA
    write_banner(
        ws_pipe, 8,
        "LogActivity PIPELINE EXCEPTIONS & BLOCKED JOB CHAINS",
        "Hanya menampilkan DataDate/Module dengan FlagDone = 0 (FAIL) atau NULL (TUNDA)  |  Author: Eka Putra",
    )
    pipe_rows = [
        [r["data_date"], r["module_name"], r["total_steps"], r["done_steps"], r["failed_steps"],
         r["tunda_skipped_steps"], r["blocked_chain"], r["root_error_note"]]
        for r in data["qc_pipeline_sla_exceptions"]
    ]
    write_table(
        ws_pipe, 4,
        ["DataDate", "Module", "Total Steps", "Done", "Failed", "TUNDA/Skip", "Blocked Chain", "Root Error Note"],
        pipe_rows,
        col_formats={3: INT_FMT, 4: INT_FMT, 5: INT_FMT, 6: INT_FMT},
        col_aligns={1: "center", 2: "center", 3: "center", 4: "center", 5: "center", 6: "center"},
        wrap_cols={7, 8},
    )
    ws_pipe.column_dimensions["G"].width = 48
    ws_pipe.column_dimensions["H"].width = 52
    ws_pipe.freeze_panes = "A5"
    auto_fit(ws_pipe, skip_rows=3, max_w=52)

    # Sheet 8: Incident RCA
    write_banner(
        ws_inc, 12,
        "IncidentRCA REGISTRY — 10 SKENARIO INSIDEN OPERASIONAL",
        "Impact Rank memakai rumus RANK() Excel dinamis  |  Author: Eka Putra",
    )
    inc_end_est = 4 + len(data["rca_incident_impact_ranking"])
    inc_rows = [
        [r["incident_id"], r["start_date"], r["module_name"], r["severity"], r["category"], r["owner_team"],
         r["affected_txn_count"], r["impacted_amount_idr"], f"=RANK(H{idx},$H$5:$H${inc_end_est})",
         r["mttr_hours"], r["root_cause"], r["preventive_action"]]
        for idx, r in enumerate(data["rca_incident_impact_ranking"], start=5)
    ]
    last_inc = write_table(
        ws_inc, 4,
        ["IncidentID", "StartDate", "Module", "Severity", "Category", "OwnerTeam", "Affected Txns", "Impact (IDR)", "Rank", "MTTR (h)", "Root Cause", "Preventive Action"],
        inc_rows,
        col_formats={7: INT_FMT, 8: IDR_FMT, 9: INT_FMT, 10: '0.0'},
        col_aligns={1: "center", 2: "center", 3: "center", 4: "center", 5: "center", 6: "center", 7: "right", 8: "right", 9: "center", 10: "right"},
        wrap_cols={11, 12},
    )
    ws_inc.conditional_formatting.add(f"D5:D{last_inc}", CellIsRule(operator="equal", formula=['"HIGH"'], fill=FILL_RED, font=Font(color=RED_FG, bold=True)))
    ws_inc.conditional_formatting.add(f"D5:D{last_inc}", CellIsRule(operator="equal", formula=['"MEDIUM"'], fill=FILL_AMBER, font=Font(color=AMBER_FG, bold=True)))
    ws_inc.freeze_panes = "A5"
    auto_fit(ws_inc, skip_rows=3, max_w=46)
    ws_inc.column_dimensions["K"].width = 45
    ws_inc.column_dimensions["L"].width = 45

    # Sheet 1: Executive Summary (Live formulas!)
    ov = data["kpi_executive_overview"][0]
    write_banner(
        ws_exec, 10,
        "DIGITAL GOODS TRANSACTION MONITORING & RECONCILIATION — EXECUTIVE SUMMARY",
        "ReconPortal (54,432 Txns Synthetic Dataset: Oct–Nov 2026)  |  TelcoAggA • TelcoDirectB • VoucherHubC  |  Author: Eka Putra",
    )
    kpis_top = [
        (1, 2, "TOTAL TRANSACTIONS", f"='Daily Trend'!B{tot_r}", INT_FMT, "60 days • GatewayLog"),
        (3, 4, "TOTAL GTV (IDR)", f"='Daily Trend'!C{tot_r}", IDR_FMT, "Gross transaction value"),
        (5, 6, "SUCCESS RATE", f"='Daily Trend'!I{tot_r}", PCT_DEC_FMT, "Target SLA: >= 97.0%"),
        (7, 8, "FAILURE RATE", f"='Daily Trend'!J{tot_r}", PCT_DEC_FMT, "RC 68 & RC 51 spikes"),
        (9, 10, "PENDING RATE", f"='Daily Trend'!K{tot_r}", PCT_DEC_FMT, "112 txns > 24h SLA"),
    ]
    kpis_bot = [
        (1, 2, "CLEAN RECON MATCH RATE", ov["clean_recon_match_pct"] / 100.0, PCT_DEC_FMT, "SummaryRecon 1:1 clean"),
        (3, 4, "DOUBLE MATCH (INC-006)", ov["double_match_cnt"], INT_FMT, "PartnerAggMatch > Core"),
        (5, 6, "FEE VARIANCE (IDR)", f"=SUM('QC & Audit'!F{fee_start_row}:F{fee_end_row})", IDR_FMT, "INC-002 4-day NULL/0"),
        (7, 8, "TOTAL INCIDENT EXPOSURE", f"=SUM('Incident RCA'!H5:H{last_inc})", IDR_FMT, "10 logged RCA incidents"),
        (9, 10, "LogActivity ON-TIME SLA", ov["pipeline_on_time_pct"] / 100.0, PCT_DEC_FMT, "1,260 scheduled job steps"),
    ]
    for row_base, cards in [(4, kpis_top), (8, kpis_bot)]:
        for c_start, c_end, label, val, fmt, hint in cards:
            ws_exec.merge_cells(start_row=row_base, start_column=c_start, end_row=row_base, end_column=c_end)
            ws_exec.merge_cells(start_row=row_base + 1, start_column=c_start, end_row=row_base + 1, end_column=c_end)
            ws_exec.merge_cells(start_row=row_base + 2, start_column=c_start, end_row=row_base + 2, end_column=c_end)
            cl = ws_exec.cell(row_base, c_start, label)
            cl.font = Font(name="Calibri", size=8, bold=True, color=MUTED)
            cl.alignment = Alignment(horizontal="center", vertical="bottom")
            cv = ws_exec.cell(row_base + 1, c_start, val)
            cv.font = Font(name="Calibri", size=14, bold=True, color=BLUE)
            cv.number_format = fmt
            cv.alignment = Alignment(horizontal="center", vertical="center")
            ch = ws_exec.cell(row_base + 2, c_start, hint)
            ch.font = Font(name="Calibri", size=8, italic=True, color=MUTED)
            ch.alignment = Alignment(horizontal="center", vertical="top")
            for rr in range(row_base, row_base + 3):
                for cc in range(c_start, c_end + 1):
                    cell = ws_exec.cell(rr, cc)
                    cell.fill = PatternFill("solid", fgColor="F1F5F9")
                    cell.border = Border(
                        top=Side(style="medium", color=BLUE) if rr == row_base else None,
                        bottom=Side(style="thin", color=BORDER_HEX) if rr == row_base + 2 else None,
                        left=Side(style="thin", color=BORDER_HEX) if cc == c_start else None,
                        right=Side(style="thin", color=BORDER_HEX) if cc == c_end else None,
                    )
        ws_exec.row_dimensions[row_base].height = 17
        ws_exec.row_dimensions[row_base + 1].height = 26
        ws_exec.row_dimensions[row_base + 2].height = 15
    ws_exec.row_dimensions[7].height = 9
    ws_exec.row_dimensions[11].height = 10

    write_section_title(ws_exec, 12, 10, "Top 5 Cross-Functional Priorities (Derived from QC & RCA Findings)")
    recs = [
        ["1", "Control-Total Gate & EnforceUnique1to1", "Data QC / Operations", "HIGH", "Cegah INC-004 (-32.6% file) & INC-006 (208 double match / Rp11.53M risk)"],
        ["2", "ParseFile Format & Fee Order Validation", "Product / Engineering", "HIGH", "Cegah INC-003 (blok 3 hari / Rp43.78M) & INC-002 (fee NULL Rp3.40M)"],
        ["3", "Low-Stock Alert & Backup Biller Routing", "Partner / Product", "HIGH", "Mitigasi INC-009 (SR turun 95.8% -> 61.0%, Rp10.75M lost GTV)"],
        ["4", "API Contract Regression Test (ParamJoin)", "Product / Engineering", "HIGH", "Deteksi dini key mismatch INC-001 & INC-008 (Rp75.55M tertahan)"],
        ["5", "Weekend SLA Alert & Cutoff Windowing", "Operations / Partner", "MEDIUM", "Pangkas delay INC-005 (Rp92.55M) & cutoff gap INC-007 (Rp9.90M)"],
    ]
    spans = [(1, 1), (2, 3), (4, 5), (6, 6), (7, 10)]
    for (cs, ce), h in zip(spans, ["#", "Initiative", "Owner", "Priority", "Expected Business Impact"]):
        if ce > cs:
            ws_exec.merge_cells(start_row=13, start_column=cs, end_row=13, end_column=ce)
        cell = ws_exec.cell(13, cs, h)
        cell.font = HDR_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        for cc in range(cs, ce + 1):
            ws_exec.cell(13, cc).fill = FILL_BLUE
            ws_exec.cell(13, cc).border = GRID_BORDER
    ws_exec.row_dimensions[13].height = 24
    for offset, row_vals in enumerate(recs):
        rr = 14 + offset
        fill = FILL_ZEBRA if offset % 2 == 1 else PatternFill("solid", fgColor=WHITE)
        for (cs, ce), val in zip(spans, row_vals):
            if ce > cs:
                ws_exec.merge_cells(start_row=rr, start_column=cs, end_row=rr, end_column=ce)
            cell = ws_exec.cell(rr, cs, val)
            cell.font = Font(name="Calibri", size=9, bold=(cs in (1, 6)), color=RED_FG if val == "HIGH" else (AMBER_FG if val == "MEDIUM" else NAVY))
            cell.alignment = Alignment(horizontal="center" if cs in (1, 6) else "left", vertical="center", wrap_text=True)
            for cc in range(cs, ce + 1):
                ws_exec.cell(rr, cc).fill = FILL_RED if val == "HIGH" else (FILL_AMBER if val == "MEDIUM" else fill)
                ws_exec.cell(rr, cc).border = GRID_BORDER
        ws_exec.row_dimensions[rr].height = 24

    ec_line = LineChart()
    ec_line.title = "Daily Success Rate Trend (Oct–Nov 2026)"
    ec_line.y_axis.number_format = "0%"
    ec_line.y_axis.scaling.min = 0.78
    ec_line.y_axis.scaling.max = 1.00
    ec_line.height = 9.5
    ec_line.width = 17.5
    ec_line.add_data(Reference(ws_daily, min_col=9, min_row=4, max_row=last_daily), titles_from_data=True)
    ec_line.set_categories(Reference(ws_daily, min_col=1, min_row=5, max_row=last_daily))
    ec_line.legend = None
    ec_line.series[0].graphicalProperties.line.solidFill = "1E3A8A"
    ec_line.series[0].graphicalProperties.line.width = 24000
    ws_exec.add_chart(ec_line, "A20")

    ec_bar = BarChart()
    ec_bar.type = "col"
    ec_bar.title = "Incident Financial Exposure (IDR)"
    ec_bar.y_axis.number_format = '#,##0'
    ec_bar.height = 9.5
    ec_bar.width = 15.5
    ec_bar.add_data(Reference(ws_inc, min_col=8, min_row=4, max_row=last_inc), titles_from_data=True)
    ec_bar.set_categories(Reference(ws_inc, min_col=1, min_row=5, max_row=last_inc))
    ec_bar.legend = None
    ec_bar.series[0].graphicalProperties.solidFill = "DC2626"
    ws_exec.add_chart(ec_bar, "F20")

    for col_i in range(1, 11):
        ws_exec.column_dimensions[get_column_letter(col_i)].width = 14.5

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"Saved Excel workbook -> {OUT_XLSX} ({OUT_XLSX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_workbook(json.loads(DATA_JSON.read_text(encoding="utf-8")))
