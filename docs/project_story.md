# Explaining HireLens

## One-minute version
"SphinxHire's customers want to know four things: which jobs attract good candidates, how long hiring takes, where hires come from, and whether the AI score can be trusted. I built a simulated applicant-tracking dataset with realistic mess, cleaned it, and answered those four questions with SQL, Excel and Python. I also checked whether the AI screening score lines up with outcomes, built a watchlist that flags unusual patterns, and wrote the weekly and monthly report a founder would read. The data is simulated because I don't have real hiring data, and I say so everywhere it appears."

## Why I built it
- The job is about turning hiring data into plain answers, so I practised on the same questions.
- I wanted to test the part of the work that is hardest to fake: checking a score against what actually happened.
- My college club recruiting taught me how selection looks from the hiring side. This showed me how to measure it.

## What it shows, and where
| Skill from the job post | Where to point |
|---|---|
| Collect, clean, organise data from several sources | `src/clean.py`, `docs/data_dictionary.md`, Data Quality sheet |
| SQL for product, sales and customer teams | `sql/` (9 queries, each tied to who asks it) |
| Reports and dashboards | `dashboard/index.html`, `HireLens_Workbook.xlsx`, Looker Studio files |
| Applicants per job, time to hire, source of hire, offer acceptance | Per Job, Time to Hire, Source of Hire, Offers sheets |
| AI screening vs real outcomes | `outputs/audit_summary.md`, Screening Check sheet |
| Python for data work (pandas, NumPy, Matplotlib) | `src/` throughout; `src/charts.py` for the Matplotlib charts |
| Spot trends and unusual patterns, explain them plainly | `outputs/alerts.md` |
| Weekly and monthly reports | `outputs/reports/` |
| Help customers read their reports | `docs/customer_guide.md` |
| Keep data accurate and documented | quarantine file, data quality report, 20 tests |

## Findings you can state
- The AI score ranks a person who passed screening above one who did not about 72% of the time. It works less well for candidates with 6+ years of experience (about 60%).
- Naukri and Indeed send 45% of applicants but 24% of hires. Referrals and the careers page send the best candidates per head.
- Engineering offer acceptance fell from 88% to 33% on recent offers.
- Sales AI scores rose about 10 points with no rise in pass rate, which points to a scoring change.
- One Sales job slowed from 7 to 13 days between screening and interview.

These findings were planted in the simulation so the checks had something to find. Say that if asked. What you can claim is the method: the checks found them, and they stay quiet where nothing changed (the tests prove that).

## Questions you may get
**Is this real data?** No. It is simulated, and the README lists exactly what was built into it. The method works on a real export.

**Why simulate?** Real hiring data is private. A simulation lets me control the mess and check whether my cleaning and checks find what I know is there.

**How do you know the audit isn't just noise?** Each result has a 95% range from 1,000 resamples, and I flag where the hire numbers are too small to rely on.

**What would you do with real customer data first?** Run the data quality checks and read the quarantine file before any numbers.

**What was the hardest part?** Deciding what counts. For example, offer acceptance ignores open offers and offers closed because the role filled. I wrote each definition down.

## Do not claim until you have done it
- **A Looker Studio dashboard.** Build it from `docs/looker_studio_setup.md`, then claim it.
- **PivotTables.** The workbook uses formula grids. Insert one real PivotTable following the Start Here sheet, then claim it.
- **Real hiring data or findings.** Everything is simulated.
