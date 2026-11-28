-- Question : Which jobs have started to move slowly?
-- Asked by : Leadership and recruiters ("where is the process stuck?")
-- Method   : median days between screening and interview, for candidates screened in the last 6 weeks
--            against those screened before that. Jobs need at least 8 interviews in each window.
-- Read it  : a ratio above 1.4 and a gap of 4+ days is flagged on the watchlist.
WITH windowed AS (
    SELECT job_code, days_to_interview,
           CASE WHEN screened_on >= CAST('2026-11-27' AS DATE) - INTERVAL 42 DAY THEN 'recent' ELSE 'earlier' END AS win
    FROM applications
    WHERE days_to_interview IS NOT NULL
),
agg AS (
    SELECT job_code,
           COUNT(*) FILTER (WHERE win = 'recent')           AS n_recent,
           COUNT(*) FILTER (WHERE win = 'earlier')          AS n_earlier,
           MEDIAN(days_to_interview) FILTER (WHERE win = 'recent')  AS median_recent,
           MEDIAN(days_to_interview) FILTER (WHERE win = 'earlier') AS median_earlier
    FROM windowed
    GROUP BY job_code
)
SELECT g.job_code, j.title, n_recent, n_earlier, median_recent, median_earlier,
       ROUND(median_recent / NULLIF(median_earlier, 0), 2) AS ratio
FROM agg AS g
JOIN jobs AS j ON j.job_code = g.job_code
WHERE n_recent >= 8 AND n_earlier >= 8
ORDER BY ratio DESC;
