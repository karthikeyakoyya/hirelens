-- Question : How long does hiring take, by department?
-- Asked by : Leadership and product ("how fast are we?")
-- Definition: time to hire = days from applied_on to the day the offer was accepted (decision_on), hired candidates only.
-- Read it  : compare median with p90. A big gap means a few slow hires are hiding behind a fine-looking median.
SELECT
    department,
    COUNT(*)                                   AS hires,
    ROUND(AVG(days_to_hire), 1)                AS avg_days,
    MEDIAN(days_to_hire)                       AS median_days,
    ROUND(QUANTILE_CONT(days_to_hire, 0.9), 1) AS p90_days
FROM applications
WHERE hired = 1
GROUP BY department
ORDER BY median_days DESC;
