-- Question : Where do candidates drop out of the process?
-- Asked by : Product and customer teams
-- Read it  : of_previous_pct is the share that made it from one stage to the next.
WITH stages AS (
    SELECT 1 AS step, 'Applied'   AS stage, COUNT(*)                                       AS n FROM applications
    UNION ALL SELECT 2, 'Screened',  COUNT(screened_on)  FROM applications
    UNION ALL SELECT 3, 'Interview', COUNT(interview_on) FROM applications
    UNION ALL SELECT 4, 'Offer',     COUNT(offer_on)     FROM applications
    UNION ALL SELECT 5, 'Hired',     SUM(hired)          FROM applications
)
SELECT
    stage,
    n AS applications,
    ROUND(100.0 * n / FIRST_VALUE(n) OVER (ORDER BY step), 2)  AS of_applied_pct,
    ROUND(100.0 * n / LAG(n) OVER (ORDER BY step), 1)          AS of_previous_pct
FROM stages
ORDER BY step;
