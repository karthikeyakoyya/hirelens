# HireLens

Hiring analytics for an applicant tracking system, built on a **simulated** customer account. It answers the questions an ATS company's customers ask: which jobs attract good candidates, how long hiring takes, where hires come from, and whether the AI screening score can be trusted.

Every person and number here is simulated. Nothing is real hiring data.

## What you get

| Open this | What it is |
|---|---|
| `dashboard/index.html` | One-file dashboard (works offline): overview, jobs, sources, screening check, watchlist, reports |
| `outputs/HireLens_Workbook.xlsx` | 15-sheet Excel workbook, 577 live formulas, week picker, offer-date picker, lookup |
| `outputs/reports/` | Weekly and monthly leadership reports (Markdown and printable HTML) |
| `outputs/charts/` | Three PNG charts drawn with matplotlib for slides or email |
| `outputs/audit_summary.md` | Plain-language check of AI score against outcomes |
| `outputs/alerts.md` | Watchlist of unusual patterns |
| `sql/` | Nine SQL queries, each with who asks it and how to read it |
| `docs/customer_guide.md` | One-page guide a customer can read |
| `docs/project_story.md` | How to explain the project, with likely questions |
| `docs/looker_studio_setup.md` | Build the Looker Studio version from `outputs/looker_studio/` |

## The data
Three messy exports (applicant tracking system, job boards, recruiter tracker) plus a jobs list: 20 jobs, 2,940 raw ATS rows. After cleaning: **2,857 applications**, 54 hires, 77 offers. 71 duplicate snapshots were collapsed and 12 untrustworthy rows were quarantined. `docs/data_dictionary.md` lists every problem and what was done.

## Run it
```
pip install -r requirements.txt
python run_all.py        # rebuilds everything from the simulation
python -m pytest tests   # 20 tests
```
Python 3.10 or newer. The workbook recalculates when opened in Excel. (The shipped copy was also recalculated in LibreOffice so values show in previewers.)

## How it fits together
```
generate_data.py -> data/raw/*.csv          (simulated, messy)
clean.py         -> data/clean/*.csv        (+ quarantine.csv, dq_report.csv)
load_db.py       -> data/hirelens.duckdb    -> sql/*.sql -> outputs/sql_results/
kpis.py          -> pandas version of the same numbers (tests check SQL = pandas)
screening_audit.py, alerts.py, reports.py
build_excel.py, export_looker.py, charts.py, build_dashboard.py
```

## What was planted in the simulation
So the checks have something to find, and so you can say exactly what is real:
- Recruiters judge the resume; the AI score does not decide outcomes. The score is a noisy measure of the same quality, and a much noisier one for candidates with 6+ years of experience.
- Naukri and Indeed send many applicants of lower quality; referrals and the careers page send fewer, better ones.
- From 1 Sep, Engineering offers are declined much more often.
- From 5 Oct, one Sales job (SAL-302) takes about six days longer between screening and interview.
- From 12 Oct, Sales AI scores are about 10 points higher with no change in who passes.

The watchlist finds all five, stays quiet for every other department and job, and a test checks both.

## Decisions worth knowing
- **Offer acceptance** ignores open offers and offers closed because the role filled.
- **Nothing is guessed.** Unknown sources stay Unknown, missing scores stay blank, impossible dates are quarantined.
- **Segments use only experience band, source and department.** No personal attributes.
- **Hire counts are small** (54), so hire-based results show wide ranges and are marked as directions.
- **Pivot tables:** openpyxl cannot create real PivotTables, so the workbook uses COUNTIFS grids plus steps to insert one. **XLOOKUP** is not used because the workbook has to calculate in more than Excel 365; INDEX/MATCH and VLOOKUP are used, with the XLOOKUP version noted on the Lookup sheet.

## Fonts
Dashboard text uses Big Shoulders Display and Schibsted Grotesk, both under the SIL Open Font License (`fonts/`).
