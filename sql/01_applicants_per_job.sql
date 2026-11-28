-- Question : Which jobs attract the most applicants, and how many make it past screening?
-- Asked by : Sales and customer teams ("is this job getting enough interest?")
-- Read it  : applicants_per_opening above ~40 means a crowded job, so screening time matters more.
--            A low pass_rate with high volume usually means the job post attracts the wrong people.
SELECT
    j.job_code,
    j.title,
    j.department,
    j.status,
    j.openings,
    COUNT(a.application_id)                                              AS applicants,
    ROUND(COUNT(a.application_id) * 1.0 / j.openings, 1)                 AS applicants_per_opening,
    SUM(CASE WHEN a.screen_result = 'Passed' THEN 1 ELSE 0 END)          AS passed_screening,
    ROUND(100.0 * SUM(CASE WHEN a.screen_result = 'Passed' THEN 1 ELSE 0 END)
          / NULLIF(COUNT(a.application_id), 0), 1)                       AS pass_rate_pct,
    COALESCE(SUM(a.hired), 0)                                            AS hires
FROM jobs AS j
LEFT JOIN applications AS a ON a.job_code = j.job_code
GROUP BY j.job_code, j.title, j.department, j.status, j.openings
ORDER BY applicants DESC;
