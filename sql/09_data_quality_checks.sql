-- Question : Can the numbers above be trusted?
-- Asked by : Everyone, and it is the first thing to run after a new export arrives.
-- Read it  : every row except the two "Unknown" and "No score" rows should show 0 problems.
SELECT 'Duplicate application ids' AS check_name,
       COUNT(*) - COUNT(DISTINCT application_id) AS problems FROM applications
UNION ALL SELECT 'Stage dated before the one it follows',
       COUNT(*) FROM applications
       WHERE screened_on < applied_on OR interview_on < screened_on OR offer_on < interview_on OR decision_on < offer_on
UNION ALL SELECT 'Dates after the export date',
       COUNT(*) FROM applications WHERE decision_on > CAST('2026-11-27' AS DATE)
UNION ALL SELECT 'Hired without an offer date',
       COUNT(*) FROM applications WHERE hired = 1 AND offer_on IS NULL
UNION ALL SELECT 'Job code missing from the jobs table',
       COUNT(*) FROM applications AS a LEFT JOIN jobs AS j ON j.job_code = a.job_code WHERE j.job_code IS NULL
UNION ALL SELECT 'Score outside 0-100',
       COUNT(*) FROM applications WHERE ai_score < 0 OR ai_score > 100
UNION ALL SELECT 'Unknown source (kept, not guessed)',
       COUNT(*) FROM applications WHERE source = 'Unknown'
UNION ALL SELECT 'No score (kept, not set to zero)',
       COUNT(*) FROM applications WHERE ai_score IS NULL;
