# Building the dashboard in Looker Studio (about 30 minutes)

The files in `outputs/looker_studio/` are ready to upload. This project does not include a finished Looker Studio report, because those live in your Google account. Build it from the steps below, then you can say you built it.

## 1. Add the data
1. Open Looker Studio, choose Create > Report, then Add data > File Upload.
2. Upload `applications_flat.csv`. Repeat for `weekly_kpis.csv`, `source_summary.csv`, `job_summary.csv`, `score_bands.csv`.
3. On `applications_flat`, set these fields to Date (YYYY-MM-DD): applied_on, screened_on, interview_on, offer_on, decision_on, applied_week, offer_week, hire_week.
4. Set `ai_score`, `days_to_hire` and the other `days_` fields to Number, with the default aggregation set to Median or Average as noted below.

## 2. Calculated fields (on applications_flat)
| Name | Formula |
|---|---|
| Hires | `SUM(hired)` |
| Offers accepted | `SUM(hired)` |
| Offers declined | `SUM(offer_declined)` |
| Offer acceptance | `SUM(hired) / (SUM(hired) + SUM(offer_declined))` |
| Hire rate | `SUM(hired) / COUNT(application_id)` |
| Pass rate | `SUM(CASE WHEN screen_result = "Passed" THEN 1 ELSE 0 END) / COUNT(application_id)` |
| Median days to hire | `MEDIAN(days_to_hire)` |

## 3. Pages and charts
| Page | Charts |
|---|---|
| Overview | Scorecards: applicants, open jobs, median days to hire, offer acceptance. Time series of applicants by `applied_week` (leave the last partial week out with a date filter to 22 Nov 2026). |
| Jobs | Table from `job_summary`: title, department, applicants, pass rate, hires, median days to hire, with bars on applicants. Department filter control. |
| Sources | Bar chart of share of applicants against share of hires from `source_summary`. Table with quality index. |
| Screening | Bar chart of `pass_rate` by `score_band` from `score_bands`. |

Add a Department drop-down and a date range control at the top of every page.

## 4. Check it against this project
Your scorecards should read: 2,857 applicants, 54 hires, median 21.5 days to hire, 73% offer acceptance. If they do, the data source is set up correctly.
