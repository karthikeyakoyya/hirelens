-- Question : Where do the people we actually hire come from?
-- Asked by : Sales and customer success ("which job board is worth paying for?")
-- Read it  : quality_index = share of hires / share of applicants. Above 1 means a source sends better-than-average
--            candidates; below 1 means it sends volume but fewer hires.
WITH by_source AS (
    SELECT source,
           COUNT(*)                  AS applicants,
           SUM(hired)                AS hires,
           MEDIAN(days_to_hire)      AS median_days_to_hire
    FROM applications
    GROUP BY source
)
SELECT
    source,
    applicants,
    hires,
    ROUND(100.0 * hires / applicants, 2)                                       AS hire_rate_pct,
    ROUND(100.0 * applicants / SUM(applicants) OVER (), 1)                     AS share_of_applicants_pct,
    ROUND(100.0 * hires / SUM(hires) OVER (), 1)                               AS share_of_hires_pct,
    ROUND((1.0 * hires / SUM(hires) OVER ()) / (1.0 * applicants / SUM(applicants) OVER ()), 2) AS quality_index,
    median_days_to_hire
FROM by_source
ORDER BY hires DESC;
