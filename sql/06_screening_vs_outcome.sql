-- Question : Does a higher AI screening score really lead to better outcomes?
-- Asked by : Product ("is the model doing its job?") and customer success ("why was my top scorer rejected?")
-- Population: applications with a screening decision (Passed or Rejected) and a score.
--             Offer and hire rates use only applications that are no longer open.
-- Read it  : the pass rate should climb band by band. If it is flat, the score is not telling recruiters anything.
SELECT
    score_band,
    COUNT(*)                                                          AS applicants,
    ROUND(100.0 * AVG(CASE WHEN screen_result = 'Passed' THEN 1 ELSE 0 END), 1) AS pass_rate_pct,
    SUM(CASE WHEN resolved = 1 THEN 1 ELSE 0 END)                     AS resolved_applications,
    ROUND(100.0 * SUM(CASE WHEN resolved = 1 THEN offer_made ELSE 0 END)
          / NULLIF(SUM(resolved), 0), 2)                              AS offer_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN resolved = 1 THEN hired ELSE 0 END)
          / NULLIF(SUM(resolved), 0), 2)                              AS hire_rate_pct
FROM applications
WHERE screen_result IN ('Passed', 'Rejected')
  AND ai_score IS NOT NULL
GROUP BY score_band
ORDER BY score_band;
