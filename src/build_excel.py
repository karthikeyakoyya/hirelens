"""Builds outputs/HireLens_Workbook.xlsx.

Every number on the report sheets is a live formula over the Data sheet, so it recalculates if the data changes.
Lookups use INDEX/MATCH and VLOOKUP (XLOOKUP is a one-line swap in Excel 365; see the Lookup sheet).

Run:  python src/build_excel.py     then recalculate with LibreOffice (see README) so values are cached.
"""
import datetime as dt

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.worksheet.table import Table, TableStyleInfo

from config import CLEAN, EXPORT_DATE, OUT, SCORE_BANDS, SOURCES
from kpis import load

FONT = "Trebuchet MS"
GREEN = "24433A"
SAGE = "DDE6D8"
BAND = "F3F6F0"
HILITE = "F6D84A"
STAMP = "B3261E"
GRID = "D3D9CC"

f_body = Font(name=FONT, size=10)
f_bold = Font(name=FONT, size=10, bold=True)
f_head = Font(name=FONT, size=10, bold=True, color="FFFFFF")
f_title = Font(name=FONT, size=18, bold=True, color=GREEN)
f_sub = Font(name=FONT, size=10, italic=True, color="555555")
f_stamp = Font(name=FONT, size=10, bold=True, color=STAMP)
f_big = Font(name=FONT, size=20, bold=True, color=GREEN)
fill_head = PatternFill("solid", fgColor=GREEN)
fill_sage = PatternFill("solid", fgColor=SAGE)
fill_band = PatternFill("solid", fgColor=BAND)
fill_input = PatternFill("solid", fgColor=HILITE)
thin = Side(style="thin", color=GRID)
box = Border(left=thin, right=thin, top=thin, bottom=thin)
DATE_FMT = "dd-mmm-yyyy"

DATA_COLS = [
    ("application_id", None), ("job_code", None), ("department", None), ("source", None),
    ("experience_band", None), ("ai_score", "0"), ("score_band", None), ("applied_on", DATE_FMT),
    ("screened_on", DATE_FMT), ("interview_on", DATE_FMT), ("offer_on", DATE_FMT), ("decision_on", DATE_FMT),
    ("final_status", None), ("screen_result", None), ("offer_made", "0"), ("hired", "0"),
    ("offer_declined", "0"), ("resolved", "0"), ("days_to_screen", "0"), ("days_to_interview", "0"),
    ("days_to_offer", "0"), ("days_to_accept", "0"), ("days_to_hire", "0"), ("applied_week", DATE_FMT),
    ("offer_week", DATE_FMT), ("hire_week", DATE_FMT),
]
COL = {name: L(i + 1) for i, (name, _) in enumerate(DATA_COLS)}


def style_range(ws, ref, font=None, fill=None, border=None, align=None, fmt=None):
    for row in ws[ref]:
        for c in row:
            if font:
                c.font = font
            if fill:
                c.fill = fill
            if border:
                c.border = border
            if align:
                c.alignment = align
            if fmt:
                c.number_format = fmt


def header(ws, row, labels, col=1):
    for i, t in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=t)
        c.font, c.fill, c.border = f_head, fill_head, box
        c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = f_title
    ws.row_dimensions[1].height = 30
    if sub:
        ws["A2"] = sub
        ws["A2"].font = f_sub
    ws.sheet_view.showGridLines = False


def widths(ws, w):
    for i, x in enumerate(w, start=1):
        ws.column_dimensions[L(i)].width = x


def body_cell(ws, ref, value=None, fmt=None, bold=False, band=False):
    c = ws[ref]
    if value is not None:
        c.value = value
    c.font = f_bold if bold else f_body
    c.border = box
    if fmt:
        c.number_format = fmt
    if band:
        c.fill = fill_band
    return c


def chart_base(ch, title_text, x_title=None, y_title=None, w=17, h=8.5):
    ch.title = title_text
    ch.title.overlay = False
    ch.roundedCorners = False
    ch.width, ch.height = w, h
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    if x_title:
        ch.x_axis.title = x_title
        ch.x_axis.title.overlay = False
    if y_title:
        ch.y_axis.title = y_title
        ch.y_axis.title.overlay = False
    if ch.legend is not None:
        ch.legend.overlay = False
        ch.legend.position = "b"
    return ch


def build(path=OUT / "HireLens_Workbook.xlsx"):
    apps, jobs = load()
    alerts = pd.read_csv(OUT / "alerts.csv")
    dq = pd.read_csv(CLEAN / "dq_report.csv")
    audit = pd.read_csv(OUT / "audit_overall.csv")
    seg = pd.read_csv(OUT / "audit_segments.csv")
    n = len(apps)
    last = n + 1

    def R(name):
        return f"Data!${COL[name]}$2:${COL[name]}${last}"

    wb = Workbook()
    names = ["Start Here", "Leadership", "Per Job", "Time to Hire", "Source of Hire", "Offers", "Funnel",
             "Screening Check", "Lookup", "Crosstabs", "Watchlist", "Data Quality", "Jobs", "Data", "Lists"]
    wb.active.title = names[0]
    sheets = {names[0]: wb.active}
    for nm in names[1:]:
        sheets[nm] = wb.create_sheet(nm)
    for nm in ["Start Here", "Leadership", "Per Job", "Time to Hire", "Source of Hire", "Offers", "Funnel", "Screening Check"]:
        sheets[nm].sheet_properties.tabColor = GREEN
    for nm in ["Lookup", "Crosstabs", "Watchlist", "Data Quality"]:
        sheets[nm].sheet_properties.tabColor = "8FA68A"
    for nm in ["Jobs", "Data", "Lists"]:
        sheets[nm].sheet_properties.tabColor = "BDB8A8"

    # Data
    ws = sheets["Data"]
    ws.append([c for c, _ in DATA_COLS])
    for _, r in apps.iterrows():
        row = []
        for name, _fmt in DATA_COLS:
            v = r[name]
            if pd.isna(v):
                row.append(None)
            elif isinstance(v, pd.Timestamp):
                row.append(v.to_pydatetime())
            elif isinstance(v, (np.integer,)):
                row.append(int(v))
            elif isinstance(v, (np.floating,)):
                row.append(float(v))
            else:
                row.append(v)
        ws.append(row)
    for i, (name, fmt) in enumerate(DATA_COLS, start=1):
        ws.cell(row=1, column=i).font = f_head
        ws.cell(row=1, column=i).fill = fill_head
        ws.column_dimensions[L(i)].width = 15 if "date" not in name and "_on" not in name and "week" not in name else 13
        if fmt:
            for rr in range(2, last + 1):
                ws.cell(row=rr, column=i).number_format = fmt
    for rr in range(2, last + 1):
        for cc in range(1, len(DATA_COLS) + 1):
            ws.cell(row=rr, column=cc).font = f_body
    tab = Table(displayName="tbl_Applications", ref=f"A1:{L(len(DATA_COLS))}{last}")
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(tab)
    ws.freeze_panes = "B2"

    # Jobs
    ws = sheets["Jobs"]
    jcols = ["job_code", "title", "department", "openings", "posted_on", "status", "hires", "fill_date"]
    ws.append(jcols)
    for _, r in jobs.iterrows():
        ws.append([r.job_code, r.title, r.department, int(r.openings), r.posted_on.to_pydatetime(), r.status,
                   int(r.hires), None if pd.isna(r.fill_date) else r.fill_date.to_pydatetime()])
    for i in range(1, len(jcols) + 1):
        ws.cell(row=1, column=i).font, ws.cell(row=1, column=i).fill = f_head, fill_head
    for rr in range(2, len(jobs) + 2):
        for cc in range(1, len(jcols) + 1):
            ws.cell(row=rr, column=cc).font = f_body
        ws.cell(row=rr, column=5).number_format = DATE_FMT
        ws.cell(row=rr, column=8).number_format = DATE_FMT
    widths(ws, [11, 34, 18, 10, 13, 10, 8, 13])
    jt = Table(displayName="tbl_Jobs", ref=f"A1:H{len(jobs) + 1}")
    jt.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(jt)
    ws.freeze_panes = "A2"
    jn = len(jobs) + 1

    # Lists
    ws = sheets["Lists"]
    ws["A1"], ws["B1"], ws["C1"], ws["D1"], ws["E1"] = "Week starts (Monday)", "Departments", "Sources", "Score bands", "Experience bands"
    for c in "ABCDE":
        ws[f"{c}1"].font, ws[f"{c}1"].fill = f_head, fill_head
    weeks = sorted(apps["applied_week"].dropna().unique())
    for i, w in enumerate(weeks, start=2):
        ws.cell(row=i, column=1, value=pd.Timestamp(w).to_pydatetime()).number_format = DATE_FMT
    depts = sorted(apps["department"].unique())
    for i, d in enumerate(depts, start=2):
        ws.cell(row=i, column=2, value=d)
    for i, s in enumerate(SOURCES, start=2):
        ws.cell(row=i, column=3, value=s)
    for i, b in enumerate([b for b in SCORE_BANDS if b != "No score"], start=2):
        ws.cell(row=i, column=4, value=b)
    for i, b in enumerate(["0-1 yrs", "1-3 yrs", "3-6 yrs", "6+ yrs"], start=2):
        ws.cell(row=i, column=5, value=b)
    widths(ws, [20, 20, 20, 14, 18])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = f_body
    wk_last = len(weeks) + 1

    # Start Here
    ws = sheets["Start Here"]
    title(ws, "HireLens workbook", "Hiring numbers for one simulated customer account, built from three messy exports.")
    ws["A3"] = "All people and figures are simulated. No real candidate or company data is used anywhere in this file."
    ws["A3"].font = f_stamp
    rows = [
        ("Sheet", "What it answers"),
        ("Leadership", "Headline numbers, plus a week picker that fills the weekly report table."),
        ("Per Job", "Applicants, screening pass rate, offers and hires for each job."),
        ("Time to Hire", "Days from application to accepted offer, by department, with the days spent in each stage."),
        ("Source of Hire", "Which sources send applicants and which send hires."),
        ("Offers", "Offer acceptance by department, with a date picker to compare recent offers against earlier ones."),
        ("Funnel", "How many people reach each stage."),
        ("Screening Check", "Does a higher AI screening score lead to better outcomes? Pass, offer and hire rates by score band."),
        ("Lookup", "Type an application id and get the full record back (INDEX/MATCH and VLOOKUP)."),
        ("Crosstabs", "Counts laid out in grids, built with formulas."),
        ("Watchlist", "Unusual patterns found by the Python checks, in plain language."),
        ("Data Quality", "What was wrong in the raw exports and what was done about it."),
        ("Jobs, Data, Lists", "The tables everything else reads from. Data is an Excel table called tbl_Applications."),
    ]
    for i, (a, b) in enumerate(rows, start=5):
        ws.cell(row=i, column=1, value=a)
        ws.cell(row=i, column=2, value=b)
    header(ws, 5, list(rows[0]))
    for i in range(6, 5 + len(rows)):
        ws.cell(row=i, column=1).font = f_bold
        ws.cell(row=i, column=2).font = f_body
        ws.cell(row=i, column=2).alignment = Alignment(wrap_text=True, vertical="top")
        for c in (1, 2):
            ws.cell(row=i, column=c).border = box
    r0 = 5 + len(rows) + 1
    ws.cell(row=r0, column=1, value="Definitions").font = f_bold
    defs = [
        "Time to hire: days from the application date to the day the offer was accepted. Hired candidates only.",
        "Offer acceptance: accepted offers divided by accepted plus declined. Offers still open, or closed because the role filled, are left out.",
        "Pass rate: share of screened applications that passed screening. 'Pending' and 'Not reviewed' are not counted as failures.",
        "Applicants are counted in the week or month they applied. Offers, hires and interviews are counted when they happen.",
    ]
    for i, d in enumerate(defs, start=r0 + 1):
        ws.cell(row=i, column=1, value=d).font = f_body
    r1 = r0 + len(defs) + 2
    ws.cell(row=r1, column=1, value="Cells you can change").font = f_bold
    ws.cell(row=r1 + 1, column=1, value="Yellow cells are inputs: the week on Leadership, the date on Offers, the application id on Lookup. Everything else is a formula.").font = f_body
    c = ws.cell(row=r1 + 1, column=1)
    r2 = r1 + 3
    ws.cell(row=r2, column=1, value="To make a real PivotTable (for example, hires by department and source)").font = f_bold
    steps = [
        "1. Go to the Data sheet and click any cell inside the table.",
        "2. Insert > PivotTable > OK (it reads tbl_Applications).",
        "3. Drag department to Rows, source to Columns, and hired to Values (Sum).",
        "4. Try final_status in Filters, or applied_week in Rows with Group by month.",
        "The Crosstabs sheet shows the same kind of grid with COUNTIFS, so the numbers can be checked against your PivotTable.",
    ]
    for i, s in enumerate(steps, start=r2 + 1):
        ws.cell(row=i, column=1, value=s).font = f_body
    widths(ws, [24, 100])
    ws.column_dimensions["A"].width = 24

    # Leadership
    ws = sheets["Leadership"]
    title(ws, "Leadership summary", f"Simulated data pulled {EXPORT_DATE:%d %b %Y}.")
    kp = [("Applicants", f"=COUNTA({R('application_id')})", "#,##0"),
          ("Open jobs", f'=COUNTIF(Jobs!$F$2:$F${jn},"Open")', "0"),
          ("Hires", f"=SUM({R('hired')})", "0"),
          ("Median days to hire", None, "0.0"),
          ("Offer acceptance", f"=SUM({R('hired')})/(SUM({R('hired')})+SUM({R('offer_declined')}))", "0%"),
          ("Hire rate", f"=SUM({R('hired')})/COUNTA({R('application_id')})", "0.0%")]
    for i, (lab, fm, fmt) in enumerate(kp):
        col = L(1 + i * 2)
        ws.merge_cells(f"{col}4:{L(2 + i * 2)}4")
        ws.merge_cells(f"{col}5:{L(2 + i * 2)}5")
        ws[f"{col}4"] = lab
        ws[f"{col}4"].font = f_sub
        ws[f"{col}4"].alignment = Alignment(horizontal="left")
        if fm:
            ws[f"{col}5"] = fm
        else:
            ws[f"{col}5"] = ArrayFormula(f"{col}5", f"=MEDIAN(IF({R('hired')}=1,{R('days_to_hire')}))")
        ws[f"{col}5"].font = f_big
        ws[f"{col}5"].number_format = fmt
        ws[f"{col}5"].alignment = Alignment(horizontal="left")
    ws.row_dimensions[5].height = 34

    ws["A8"] = "Weekly report"
    ws["A8"].font = Font(name=FONT, size=13, bold=True, color=GREEN)
    ws["A9"] = "Week starting (Monday)"
    ws["A9"].font = f_bold
    ws.merge_cells("A9:B9")
    ws["C9"] = dt.datetime(2026, 11, 16)
    ws["C9"].number_format = DATE_FMT
    ws["C9"].fill = fill_input
    ws["C9"].font = f_bold
    ws["C9"].border = box
    dv = DataValidation(type="list", formula1=f"=Lists!$A$2:$A${wk_last}", allow_blank=False)
    dv.error, dv.errorTitle = "Pick a Monday from the list.", "Not a week start"
    ws.add_data_validation(dv)
    dv.add("C9")
    ws["D9"] = "Pick any week from the list. The table below updates."
    ws["D9"].font = f_sub
    header(ws, 11, ["Measure", "", "Selected week", "Week before", "Change"])
    ws.merge_cells("A11:B11")
    wkc = "$C$9"
    lines = [
        ("Applicants", f"=COUNTIFS({R('applied_week')},{wkc})", f"=COUNTIFS({R('applied_week')},{wkc}-7)"),
        ("Passed screening", f'=COUNTIFS({R("screened_on")},">="&{wkc},{R("screened_on")},"<"&{wkc}+7)',
         f'=COUNTIFS({R("screened_on")},">="&{wkc}-7,{R("screened_on")},"<"&{wkc})'),
        ("Interviews held", f'=COUNTIFS({R("interview_on")},">="&{wkc},{R("interview_on")},"<"&{wkc}+7)',
         f'=COUNTIFS({R("interview_on")},">="&{wkc}-7,{R("interview_on")},"<"&{wkc})'),
        ("Offers made", f"=COUNTIFS({R('offer_week')},{wkc})", f"=COUNTIFS({R('offer_week')},{wkc}-7)"),
        ("Offers accepted", f"=COUNTIFS({R('hire_week')},{wkc})", f"=COUNTIFS({R('hire_week')},{wkc}-7)"),
        ("Offers declined", f'=COUNTIFS({R("offer_declined")},1,{R("decision_on")},">="&{wkc},{R("decision_on")},"<"&{wkc}+7)',
         f'=COUNTIFS({R("offer_declined")},1,{R("decision_on")},">="&{wkc}-7,{R("decision_on")},"<"&{wkc})'),
    ]
    for i, (lab, a, b) in enumerate(lines, start=12):
        ws.merge_cells(f"A{i}:B{i}")
        body_cell(ws, f"A{i}", lab, bold=True)
        body_cell(ws, f"B{i}")
        body_cell(ws, f"C{i}", a, "0")
        body_cell(ws, f"D{i}", b, "0")
        body_cell(ws, f"E{i}", f"=C{i}-D{i}", "+0;-0;0")
    ws["A19"] = "Note: one week is a small sample. Offers and hires swing a lot week to week, so look at Per Job and Time to Hire for patterns."
    ws["A19"].font = f_sub
    widths(ws, [13, 13, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14])

    # Per Job
    ws = sheets["Per Job"]
    title(ws, "Applicants and outcomes by job", "Job details are looked up from the Jobs sheet with INDEX and MATCH.")
    header(ws, 4, ["Job code", "Title", "Department", "Openings", "Status", "Applicants", "Per opening", "Passed screening",
                   "Pass rate", "Offers", "Hires", "Avg days to hire"])
    for i, code in enumerate(jobs["job_code"], start=5):
        body_cell(ws, f"A{i}", code, bold=True)
        for col, jcol in [("B", "B"), ("C", "C"), ("D", "D"), ("E", "F")]:
            body_cell(ws, f"{col}{i}", f"=INDEX(Jobs!${jcol}$2:${jcol}${jn},MATCH($A{i},Jobs!$A$2:$A${jn},0))")
        body_cell(ws, f"F{i}", f"=COUNTIFS({R('job_code')},$A{i})", "0")
        body_cell(ws, f"G{i}", f"=F{i}/D{i}", "0.0")
        body_cell(ws, f"H{i}", f'=COUNTIFS({R("job_code")},$A{i},{R("screen_result")},"Passed")', "0")
        body_cell(ws, f"I{i}", f"=IF(F{i}=0,0,H{i}/F{i})", "0.0%")
        body_cell(ws, f"J{i}", f"=COUNTIFS({R('job_code')},$A{i},{R('offer_made')},1)", "0")
        body_cell(ws, f"K{i}", f"=COUNTIFS({R('job_code')},$A{i},{R('hired')},1)", "0")
        body_cell(ws, f"L{i}", f'=IFERROR(AVERAGEIFS({R("days_to_hire")},{R("job_code")},$A{i},{R("hired")},1),"")', "0.0")
    e = 4 + len(jobs)
    t = e + 1
    body_cell(ws, f"A{t}", "All jobs", bold=True)
    for col in "BCDEL":
        body_cell(ws, f"{col}{t}")
    body_cell(ws, f"D{t}", f"=SUM(D5:D{e})", "0", True)
    body_cell(ws, f"F{t}", f"=SUM(F5:F{e})", "0", True)
    body_cell(ws, f"G{t}", f"=F{t}/D{t}", "0.0", True)
    body_cell(ws, f"H{t}", f"=SUM(H5:H{e})", "0", True)
    body_cell(ws, f"I{t}", f"=H{t}/F{t}", "0.0%", True)
    body_cell(ws, f"J{t}", f"=SUM(J5:J{e})", "0", True)
    body_cell(ws, f"K{t}", f"=SUM(K5:K{e})", "0", True)
    body_cell(ws, f"L{t}", f'=IFERROR(AVERAGEIFS({R("days_to_hire")},{R("hired")},1),"")', "0.0", True)
    ws.conditional_formatting.add(f"F5:F{e}", DataBarRule(start_type="num", start_value=0, end_type="max", color="8FA68A"))
    ws.conditional_formatting.add(f"I5:I{e}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="A9C3A0"))
    widths(ws, [11, 34, 18, 10, 9, 11, 11, 12, 10, 8, 8, 13])
    ws.freeze_panes = "C5"

    # Time to Hire
    ws = sheets["Time to Hire"]
    title(ws, "Time to hire", "Days from application to accepted offer (hired candidates), then the average days spent in each stage for everyone.")
    header(ws, 4, ["Department", "Hires", "Average days", "Median days", "Applied to screened", "Screened to interview",
                   "Interview to offer", "Offer to decision"])
    depts_l = sorted(apps["department"].unique())
    for i, d in enumerate(depts_l, start=5):
        body_cell(ws, f"A{i}", d, bold=True)
        body_cell(ws, f"B{i}", f"=COUNTIFS({R('department')},$A{i},{R('hired')},1)", "0")
        body_cell(ws, f"C{i}", f'=IFERROR(AVERAGEIFS({R("days_to_hire")},{R("department")},$A{i},{R("hired")},1),"")', "0.0")
        ws[f"D{i}"] = ArrayFormula(f"D{i}", f'=IFERROR(MEDIAN(IF(({R("department")}=$A{i})*({R("hired")}=1),{R("days_to_hire")})),"")')
        body_cell(ws, f"D{i}", None, "0.0")
        for col, src in [("E", "days_to_screen"), ("F", "days_to_interview"), ("G", "days_to_offer"), ("H", "days_to_accept")]:
            body_cell(ws, f"{col}{i}", f'=IFERROR(AVERAGEIFS({R(src)},{R("department")},$A{i}),"")', "0.0")
    e = 4 + len(depts_l)
    t = e + 1
    body_cell(ws, f"A{t}", "All departments", bold=True)
    body_cell(ws, f"B{t}", f"=SUM(B5:B{e})", "0", True)
    body_cell(ws, f"C{t}", f'=IFERROR(AVERAGEIFS({R("days_to_hire")},{R("hired")},1),"")', "0.0", True)
    ws[f"D{t}"] = ArrayFormula(f"D{t}", f'=MEDIAN(IF({R("hired")}=1,{R("days_to_hire")}))')
    body_cell(ws, f"D{t}", None, "0.0", True)
    for col, src in [("E", "days_to_screen"), ("F", "days_to_interview"), ("G", "days_to_offer"), ("H", "days_to_accept")]:
        body_cell(ws, f"{col}{t}", f'=IFERROR(AVERAGE({R(src)}),"")', "0.0", True)
    ws[f"A{t + 2}"] = "Median is safer than average here: a few slow hires pull the average up. Stage columns average all applications that reached that stage."
    ws[f"A{t + 2}"].font = f_sub
    ch = BarChart()
    ch.type = "bar"
    chart_base(ch, "Median days to hire by department", y_title="Days")
    ch.add_data(Reference(ws, min_col=4, min_row=4, max_row=e), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=e))
    ch.legend = None
    ch.series[0].graphicalProperties.solidFill = "4F7A5A"
    ws.add_chart(ch, f"A{t + 4}")
    widths(ws, [22, 9, 13, 13, 18, 20, 17, 16])

    # Source of Hire
    ws = sheets["Source of Hire"]
    title(ws, "Source of hire", "Quality index = share of hires divided by share of applicants. Above 1 is better than average.")
    header(ws, 4, ["Source", "Applicants", "Share of applicants", "Hires", "Share of hires", "Hire rate", "Quality index", "Average days to hire"])
    e = 4 + len(SOURCES)
    for i, s in enumerate(SOURCES, start=5):
        body_cell(ws, f"A{i}", s, bold=True)
        body_cell(ws, f"B{i}", f"=COUNTIFS({R('source')},$A{i})", "0")
        body_cell(ws, f"C{i}", f"=B{i}/B${e + 1}", "0.0%")
        body_cell(ws, f"D{i}", f"=COUNTIFS({R('source')},$A{i},{R('hired')},1)", "0")
        body_cell(ws, f"E{i}", f"=D{i}/D${e + 1}", "0.0%")
        body_cell(ws, f"F{i}", f"=IF(B{i}=0,0,D{i}/B{i})", "0.0%")
        body_cell(ws, f"G{i}", f"=IF(C{i}=0,0,E{i}/C{i})", "0.00")
        body_cell(ws, f"H{i}", f'=IFERROR(AVERAGEIFS({R("days_to_hire")},{R("source")},$A{i},{R("hired")},1),"")', "0.0")
    t = e + 1
    body_cell(ws, f"A{t}", "All sources", bold=True)
    body_cell(ws, f"B{t}", f"=SUM(B5:B{e})", "0", True)
    body_cell(ws, f"C{t}", f"=SUM(C5:C{e})", "0.0%", True)
    body_cell(ws, f"D{t}", f"=SUM(D5:D{e})", "0", True)
    body_cell(ws, f"E{t}", f"=SUM(E5:E{e})", "0.0%", True)
    body_cell(ws, f"F{t}", f"=D{t}/B{t}", "0.0%", True)
    body_cell(ws, f"G{t}", None)
    body_cell(ws, f"H{t}", f'=IFERROR(AVERAGEIFS({R("days_to_hire")},{R("hired")},1),"")', "0.0", True)
    ws.conditional_formatting.add(f"G5:G{e}", ColorScaleRule(start_type="num", start_value=0.4, start_color="E8B4A8",
                                                             mid_type="num", mid_value=1, mid_color="FFFFFF",
                                                             end_type="num", end_value=1.8, end_color="A9C3A0"))
    ws[f"A{t + 2}"] = "Unknown means the application appears in neither the job-board export nor the recruiter tracker. It is kept visible instead of being guessed."
    ws[f"A{t + 2}"].font = f_sub
    ch = BarChart()
    chart_base(ch, "Share of applicants against share of hires", y_title="Share", w=18)
    ch.add_data(Reference(ws, min_col=3, min_row=4, max_row=e), titles_from_data=True)
    ch.add_data(Reference(ws, min_col=5, min_row=4, max_row=e), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=e))
    ch.series[0].graphicalProperties.solidFill = "BDB8A8"
    ch.series[1].graphicalProperties.solidFill = "24433A"
    ch.y_axis.number_format = "0%"
    ws.add_chart(ch, f"A{t + 4}")
    widths(ws, [20, 12, 18, 9, 14, 11, 14, 20])

    # Offers
    ws = sheets["Offers"]
    title(ws, "Offer acceptance", "Accepted divided by accepted plus declined. Offers still open or closed because the role filled are left out.")
    header(ws, 4, ["Department", "Offers made", "Accepted", "Declined", "Acceptance rate"])
    e = 4 + len(depts_l)
    for i, d in enumerate(depts_l, start=5):
        body_cell(ws, f"A{i}", d, bold=True)
        body_cell(ws, f"B{i}", f"=COUNTIFS({R('department')},$A{i},{R('offer_made')},1)", "0")
        body_cell(ws, f"C{i}", f"=COUNTIFS({R('department')},$A{i},{R('hired')},1)", "0")
        body_cell(ws, f"D{i}", f"=COUNTIFS({R('department')},$A{i},{R('offer_declined')},1)", "0")
        body_cell(ws, f"E{i}", f'=IF(C{i}+D{i}=0,"",C{i}/(C{i}+D{i}))', "0%")
    t = e + 1
    body_cell(ws, f"A{t}", "All departments", bold=True)
    for col in "BCD":
        body_cell(ws, f"{col}{t}", f"=SUM({col}5:{col}{e})", "0", True)
    body_cell(ws, f"E{t}", f"=C{t}/(C{t}+D{t})", "0%", True)
    s0 = t + 3
    ws[f"A{s0}"] = "Compare recent offers with earlier ones"
    ws[f"A{s0}"].font = Font(name=FONT, size=13, bold=True, color=GREEN)
    ws[f"A{s0 + 1}"] = "Offers made on or after"
    ws[f"A{s0 + 1}"].font = f_bold
    ws[f"B{s0 + 1}"] = dt.datetime(2026, 8, 29)
    ws[f"B{s0 + 1}"].number_format = DATE_FMT
    ws[f"B{s0 + 1}"].fill = fill_input
    ws[f"B{s0 + 1}"].font = f_bold
    ws[f"B{s0 + 1}"].border = box
    ws[f"C{s0 + 1}"] = "Change this date to move the split."
    ws[f"C{s0 + 1}"].font = f_sub
    h = s0 + 3
    header(ws, h, ["Department", "Recent accepted", "Recent declined", "Recent rate", "Earlier accepted", "Earlier declined", "Earlier rate", "Change (points)"])
    cut = f"$B${s0 + 1}"
    for i, d in enumerate(depts_l, start=h + 1):
        body_cell(ws, f"A{i}", d, bold=True)
        body_cell(ws, f"B{i}", f'=COUNTIFS({R("department")},$A{i},{R("hired")},1,{R("offer_on")},">="&{cut})', "0")
        body_cell(ws, f"C{i}", f'=COUNTIFS({R("department")},$A{i},{R("offer_declined")},1,{R("offer_on")},">="&{cut})', "0")
        body_cell(ws, f"D{i}", f'=IF(B{i}+C{i}=0,"",B{i}/(B{i}+C{i}))', "0%")
        body_cell(ws, f"E{i}", f'=COUNTIFS({R("department")},$A{i},{R("hired")},1,{R("offer_on")},"<"&{cut})', "0")
        body_cell(ws, f"F{i}", f'=COUNTIFS({R("department")},$A{i},{R("offer_declined")},1,{R("offer_on")},"<"&{cut})', "0")
        body_cell(ws, f"G{i}", f'=IF(E{i}+F{i}=0,"",E{i}/(E{i}+F{i}))', "0%")
        body_cell(ws, f"H{i}", f'=IF(OR(D{i}="",G{i}=""),"",(D{i}-G{i})*100)', '+0;-0;0')
    ws.conditional_formatting.add(f"H{h + 1}:H{h + len(depts_l)}", ColorScaleRule(start_type="num", start_value=-50, start_color="E8B4A8",
                                                                                   mid_type="num", mid_value=0, mid_color="FFFFFF",
                                                                                   end_type="num", end_value=50, end_color="A9C3A0"))
    ws[f"A{h + len(depts_l) + 2}"] = "Small counts move the rate a lot. Check the accepted and declined columns before reading anything into a percentage."
    ws[f"A{h + len(depts_l) + 2}"].font = f_sub
    widths(ws, [24, 15, 15, 13, 15, 15, 13, 15])

    # Funnel
    ws = sheets["Funnel"]
    title(ws, "Hiring funnel", "Each stage is a subset of the one before it.")
    header(ws, 4, ["Stage", "Applications", "Of previous stage", "Of all applicants"])
    stages = [("Applied", f"=COUNTA({R('application_id')})"), ("Screened (passed)", f"=COUNT({R('screened_on')})"),
              ("Interview", f"=COUNT({R('interview_on')})"), ("Offer", f"=COUNT({R('offer_on')})"), ("Hired", f"=SUM({R('hired')})")]
    for i, (s, fm) in enumerate(stages, start=5):
        body_cell(ws, f"A{i}", s, bold=True)
        body_cell(ws, f"B{i}", fm, "#,##0")
        body_cell(ws, f"C{i}", None if i == 5 else f"=B{i}/B{i - 1}", "0.0%")
        body_cell(ws, f"D{i}", f"=B{i}/B$5", "0.0%")
    ch = BarChart()
    ch.type = "bar"
    chart_base(ch, "People at each stage", y_title="Applications")
    ch.add_data(Reference(ws, min_col=2, min_row=4, max_row=9), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=9))
    ch.legend = None
    ch.x_axis.scaling.orientation = "maxMin"
    ch.series[0].graphicalProperties.solidFill = "4F7A5A"
    ws.add_chart(ch, "A12")
    widths(ws, [22, 14, 18, 18])

    # Screening Check
    ws = sheets["Screening Check"]
    title(ws, "Does a higher AI screening score lead to better outcomes?",
          "Applications with a screening decision and a score. Offer and hire rates use only applications no longer open.")
    bands = [b for b in SCORE_BANDS if b != "No score"]
    header(ws, 4, ["Score band", "Applications", "Passed screening", "Pass rate", "No longer open", "Offers", "Offer rate", "Hires", "Hire rate"])
    for i, b in enumerate(bands, start=5):
        body_cell(ws, f"A{i}", b, bold=True)
        body_cell(ws, f"B{i}", f'=COUNTIFS({R("score_band")},$A{i},{R("screen_result")},"Passed")+COUNTIFS({R("score_band")},$A{i},{R("screen_result")},"Rejected")', "0")
        body_cell(ws, f"C{i}", f'=COUNTIFS({R("score_band")},$A{i},{R("screen_result")},"Passed")', "0")
        body_cell(ws, f"D{i}", f"=IF(B{i}=0,0,C{i}/B{i})", "0.0%")
        body_cell(ws, f"E{i}", f'=COUNTIFS({R("score_band")},$A{i},{R("screen_result")},"Passed",{R("resolved")},1)+COUNTIFS({R("score_band")},$A{i},{R("screen_result")},"Rejected",{R("resolved")},1)', "0")
        body_cell(ws, f"F{i}", f'=COUNTIFS({R("score_band")},$A{i},{R("resolved")},1,{R("offer_made")},1,{R("screen_result")},"Passed")', "0")
        body_cell(ws, f"G{i}", f"=IF(E{i}=0,0,F{i}/E{i})", "0.0%")
        body_cell(ws, f"H{i}", f'=COUNTIFS({R("score_band")},$A{i},{R("resolved")},1,{R("hired")},1,{R("screen_result")},"Passed")', "0")
        body_cell(ws, f"I{i}", f"=IF(E{i}=0,0,H{i}/E{i})", "0.0%")
    ws.conditional_formatting.add("D5:D8", DataBarRule(start_type="num", start_value=0, end_type="num", end_value=1, color="8FA68A"))
    ws["A10"] = "Pass rate by score band and experience band"
    ws["A10"].font = Font(name=FONT, size=13, bold=True, color=GREEN)
    exp_b = ["0-1 yrs", "1-3 yrs", "3-6 yrs", "6+ yrs"]
    header(ws, 11, ["Experience band"] + bands)
    for i, eb in enumerate(exp_b, start=12):
        body_cell(ws, f"A{i}", eb, bold=True)
        for j, b in enumerate(bands):
            col = L(2 + j)
            hdr = f"{col}$11"
            den = f'COUNTIFS({R("experience_band")},$A{i},{R("score_band")},{hdr},{R("screen_result")},"Passed")+COUNTIFS({R("experience_band")},$A{i},{R("score_band")},{hdr},{R("screen_result")},"Rejected")'
            num = f'COUNTIFS({R("experience_band")},$A{i},{R("score_band")},{hdr},{R("screen_result")},"Passed")'
            body_cell(ws, f"{col}{i}", f'=IFERROR({num}/({den}),"")', "0%")
    ws.conditional_formatting.add("B12:E15", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.7, end_color="A9C3A0"))
    ws["A17"] = "Read across a row: the pass rate should rise as the score band rises. A flat row means the score tells recruiters little for that group."
    ws["A17"].font = f_sub
    ws["A19"] = "How well the score ranks people (from the Python audit, values not formulas)"
    ws["A19"].font = Font(name=FONT, size=13, bold=True, color=GREEN)
    header(ws, 20, ["Outcome", "Applications", "Had outcome", "AUC", "Low", "High"])
    for i, (_, r) in enumerate(audit.iterrows(), start=21):
        body_cell(ws, f"A{i}", r.outcome, bold=True)
        body_cell(ws, f"B{i}", int(r.applications), "#,##0")
        body_cell(ws, f"C{i}", int(r.had_outcome), "#,##0")
        body_cell(ws, f"D{i}", float(r.auc), "0.00")
        body_cell(ws, f"E{i}", float(r.ci_low), "0.00")
        body_cell(ws, f"F{i}", float(r.ci_high), "0.00")
    ws["A25"] = "AUC 0.50 is a coin flip, 1.00 is perfect. Low and High are a 95% range from 1,000 resamples. Hires are few, so that range is wide."
    ws["A25"].font = f_sub
    weak = seg[seg["weaker_than_overall"]]
    if len(weak):
        w0 = weak.iloc[0]
        ws["A26"] = (f"Weaker group: {w0.segment} ({w0.dimension.replace('_', ' ')}), AUC {w0.auc:.2f} "
                     f"(range {w0.ci_low:.2f} to {w0.ci_high:.2f}, {int(w0.applications)} applications).")
        ws["A26"].font = f_bold
    ch = BarChart()
    chart_base(ch, "Pass rate by AI score band", y_title="Passed screening")
    ch.add_data(Reference(ws, min_col=4, min_row=4, max_row=8), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=8))
    ch.legend = None
    ch.y_axis.number_format = "0%"
    ch.series[0].graphicalProperties.solidFill = "4F7A5A"
    ws.add_chart(ch, "K4")
    widths(ws, [20, 14, 16, 12, 15, 10, 11, 8, 11])

    # Lookup
    ws = sheets["Lookup"]
    title(ws, "Look up one application", "Type an application id in the yellow cell.")
    ws["A4"] = "Application id"
    ws["A4"].font = f_bold
    ws["B4"] = "A-100050"
    ws["B4"].fill, ws["B4"].font, ws["B4"].border = fill_input, f_bold, box
    ws["C4"] = "Example id. Ids run from A-100001."
    ws["C4"].font = f_sub
    ws["A6"] = "Row in Data"
    ws["A6"].font = f_bold
    body_cell(ws, "B6", f'=IFERROR(MATCH($B$4,{R("application_id")},0),"not found")')
    fields = [("Job code", "job_code", None), ("Job title", None, None), ("Department", "department", None), ("Source", "source", None),
              ("Experience band", "experience_band", None), ("AI score", "ai_score", "0"), ("Applied on", "applied_on", DATE_FMT),
              ("Final status", "final_status", None), ("Days to hire", "days_to_hire", "0")]
    for i, (lab, key, fmt) in enumerate(fields, start=8):
        ws[f"A{i}"] = lab
        ws[f"A{i}"].font = f_bold
        if key:
            fm = f'=IFERROR(INDEX({R(key)},$B$6)&"","")' if fmt is None else f'=IFERROR(IF(INDEX({R(key)},$B$6)="","",INDEX({R(key)},$B$6)),"")'
        else:
            fm = f'=IFERROR(INDEX(Jobs!$B$2:$B${jn},MATCH($B$8,Jobs!$A$2:$A${jn},0)),"")'
        body_cell(ws, f"B{i}", fm, fmt)
    ws["A18"] = "Same lookup with VLOOKUP (AI score is column 6 of Data)"
    ws["A18"].font = f_bold
    body_cell(ws, "B18", f'=IFERROR(VLOOKUP($B$4,Data!$A$2:${L(len(DATA_COLS))}${last},6,FALSE),"not found")', "0")
    ws["A19"] = "Excel 365 version"
    ws["A19"].font = f_bold
    ws["B19"] = "Use XLOOKUP: XLOOKUP(B4, tbl_Applications[application_id], tbl_Applications[ai_score], \"not found\"). Same answer, one step."
    ws["B19"].font = f_body
    widths(ws, [32, 30, 40])

    # Crosstabs
    ws = sheets["Crosstabs"]
    title(ws, "Crosstabs", "Grids built with COUNTIFS. A PivotTable on the Data sheet gives the same counts.")
    ws["A3"] = "Applications by department and final status"
    ws["A3"].font = Font(name=FONT, size=13, bold=True, color=GREEN)
    stat = ["Hired", "Offer Declined", "Rejected", "Withdrawn", "Closed - Role Filled", "Open"]
    header(ws, 4, ["Department"] + stat + ["Total"])
    for i, d in enumerate(depts_l, start=5):
        body_cell(ws, f"A{i}", d, bold=True)
        for j in range(len(stat)):
            col = L(2 + j)
            body_cell(ws, f"{col}{i}", f"=COUNTIFS({R('department')},$A{i},{R('final_status')},{col}$4)", "0")
        body_cell(ws, f"{L(2 + len(stat))}{i}", f"=SUM(B{i}:{L(1 + len(stat))}{i})", "0", True)
    e = 4 + len(depts_l)
    body_cell(ws, f"A{e + 1}", "All departments", bold=True)
    for j in range(len(stat) + 1):
        col = L(2 + j)
        body_cell(ws, f"{col}{e + 1}", f"=SUM({col}5:{col}{e})", "0", True)
    r = e + 4
    ws[f"A{r - 1}"] = "Applications by source and experience band"
    ws[f"A{r - 1}"].font = Font(name=FONT, size=13, bold=True, color=GREEN)
    eb_all = exp_b + ["Not stated"]
    header(ws, r, ["Source"] + eb_all + ["Total"])
    for i, s in enumerate(SOURCES, start=r + 1):
        body_cell(ws, f"A{i}", s, bold=True)
        for j in range(len(eb_all)):
            col = L(2 + j)
            body_cell(ws, f"{col}{i}", f"=COUNTIFS({R('source')},$A{i},{R('experience_band')},{col}${r})", "0")
        body_cell(ws, f"{L(2 + len(eb_all))}{i}", f"=SUM(B{i}:{L(1 + len(eb_all))}{i})", "0", True)
    ws.conditional_formatting.add(f"B5:G{e}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="C9DBC2"))
    widths(ws, [22, 12, 15, 12, 12, 20, 10, 10])

    # Watchlist
    ws = sheets["Watchlist"]
    title(ws, "Watchlist", "Found by src/alerts.py on the same data. Values, not formulas.")
    header(ws, 4, ["ID", "Type", "Severity", "What was found", "Next step"])
    for i, (_, r) in enumerate(alerts.iterrows(), start=5):
        for j, v in enumerate([r.alert_id, r["type"], r.severity, r.plain_text, r.check], start=1):
            c = ws.cell(row=i, column=j, value=v)
            c.font = f_bold if j == 3 and r.severity == "High" else f_body
            c.border = box
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 48
    widths(ws, [7, 18, 10, 78, 52])

    # Data Quality
    ws = sheets["Data Quality"]
    title(ws, "Data quality report", "What was found in the raw exports and what was done about it.")
    header(ws, 4, ["Check", "Status", "Rows affected", "What was done"])
    for i, (_, r) in enumerate(dq.iterrows(), start=5):
        for j, v in enumerate([r["check"], r.status, int(r.rows_affected), r.treatment], start=1):
            c = ws.cell(row=i, column=j, value=v)
            c.font = f_body
            c.border = box
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 34
    widths(ws, [44, 9, 14, 100])

    wb.properties.creator = "Koyya Karthikeya"
    wb.properties.title = "HireLens workbook (simulated data)"
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path


if __name__ == "__main__":
    print(build())
