-- Question : How is the week going compared with other weeks?
-- Asked by : Leadership (feeds the weekly report)
-- Note     : applicants and passes are counted in the week the person applied; offers and hires in the week they happened.
WITH applied AS (
    SELECT applied_week AS week, COUNT(*) AS applicants,
           SUM(CASE WHEN screen_result = 'Passed' THEN 1 ELSE 0 END) AS passed
    FROM applications GROUP BY applied_week
),
offers AS (
    SELECT offer_week AS week, COUNT(*) AS offers FROM applications WHERE offer_made = 1 GROUP BY offer_week
),
hires AS (
    SELECT hire_week AS week, COUNT(*) AS hires FROM applications WHERE hired = 1 GROUP BY hire_week
)
SELECT a.week, a.applicants, a.passed,
       COALESCE(o.offers, 0) AS offers, COALESCE(h.hires, 0) AS hires
FROM applied AS a
LEFT JOIN offers AS o ON o.week = a.week
LEFT JOIN hires  AS h ON h.week = a.week
ORDER BY a.week;
