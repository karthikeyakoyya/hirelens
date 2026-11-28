# Data dictionary

All data is simulated. Four raw files arrive in `data/raw/`; `src/clean.py` turns them into the tables in `data/clean/`.

## Raw files and what was wrong with them

| File | Comes from | Known problems (all handled in `clean.py`) |
|---|---|---|
| `ats_export.csv` | Applicant tracking system | Four date layouts mixed in one column; job codes with odd case, spaces or underscores; scores written as `87`, `87%`, `87.0`, blank, `N/A` or `870`; status text in mixed case; older duplicate snapshots of the same application; a few stages dated before the stage they follow; a few dates after the export date |
| `jobboard_export.csv` | LinkedIn, Naukri, Indeed | Board names spelled several ways; rows that match no application |
| `recruiter_tracker.csv` | Recruiters' own sheet | Channel names spelled several ways; offer responses that disagree with the ATS in a few rows |
| `jobs_master.csv` | Jobs list | Clean. Used to check every job code. |

## Clean tables

### `applications.csv` (one row per application)
| Column | Meaning |
|---|---|
| application_id, candidate_id | Ids. A candidate can apply to more than one job. |
| job_code, title, department, location | From the jobs master |
| source | LinkedIn, Naukri, Indeed, Careers Page, Employee Referral or Unknown. Job-board export first, recruiter tracker second, otherwise Unknown. Never guessed. |
| experience_band | 0-1, 1-3, 3-6, 6+ yrs, or Not stated, from total_exp_years |
| ai_score, score_band | 0 to 100, blank when missing. Bands: 0-39, 40-59, 60-79, 80-100, No score |
| applied_on, screened_on, interview_on, offer_on, decision_on | Stage dates. `screened_on` means the person passed screening. `decision_on` is the day the application ended (accepted, declined, rejected, withdrawn or closed). |
| current_stage, final_status | Where the application is and how it ended. Statuses: Open, Rejected, Withdrawn, Offer Declined, Hired, Closed - Role Filled |
| screen_result | Passed, Rejected, Pending, or Not reviewed |
| offer_made, hired, offer_declined, resolved | 1 or 0. `resolved` = no longer open. |
| days_to_screen, days_to_interview, days_to_offer, days_to_accept | Days spent in each stage |
| days_to_hire | Applied to accepted offer. Hired only. |
| applied_week, offer_week, hire_week | Monday of that week |
| applied_month | yyyy-mm |

### `jobs.csv`
job_code, title, department, location, openings, posted_on, status (Filled, Open, Closed), hires, fill_date, days_to_fill.
Status rule: Filled when hires reach openings; Open when the last application is within 14 days of the export; otherwise Closed.

### `quarantine.csv`
Rows removed from the analysis, with the reason. Nothing in here was patched by guesswork.

### `dq_report.csv`
Every check, how many rows it touched, and what was done.

## Metric definitions
- **Time to hire:** days from `applied_on` to `decision_on`, hired candidates only.
- **Offer acceptance:** accepted / (accepted + declined). Open offers and offers closed because the role filled are left out, because there is no yes or no.
- **Pass rate:** passed screening / applications with a screening decision.
- **Quality index (source):** share of hires / share of applicants.
- **AUC:** the share of times a person who had the outcome scored higher than one who did not. 0.5 is a coin flip, 1.0 is perfect.
