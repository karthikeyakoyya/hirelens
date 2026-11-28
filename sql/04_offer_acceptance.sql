-- Question : Do candidates say yes when we make an offer?
-- Asked by : Leadership
-- Definition: acceptance rate = accepted / (accepted + declined). Offers still open, or closed because the role
--             was filled by someone else, are left out because there is no yes or no yet.
-- Read it  : a department far below the company rate is a pay, speed or role-fit problem worth a conversation.
SELECT
    department,
    SUM(offer_made)                                              AS offers_made,
    SUM(hired)                                                   AS accepted,
    SUM(offer_declined)                                          AS declined,
    ROUND(100.0 * SUM(hired) / NULLIF(SUM(hired) + SUM(offer_declined), 0), 1) AS acceptance_rate_pct
FROM applications
GROUP BY department
ORDER BY acceptance_rate_pct;
