# Screening score check

Simulated data. Recruiters in the simulation judge the resume itself; the AI score is shown to them but does not decide the outcome. That makes this a test of whether the score tracks the same qualities recruiters look for.

## What the numbers say
- **Passing screening:** across 2,675 screened applications with a score, the score ranks a person who passed above one who did not 72% of the time (95% range 70% to 74%; 50% would be a coin flip). The pattern is not down to chance (Mann-Whitney p < 0.001).
- **By score band:** 49% of people scoring 80-100 passed screening, against 8% of those scoring 0-39.
- **Offers:** the score ranks offer-getters above the rest 77% of the time (72% to 82%), based on 69 offers.
- **Hires:** 76% (69% to 82%), based on only 49 hires. Treat this as a direction, not a measurement: the range is wide.

## Where the score is weaker
- **6+ yrs** (experience band): 60% (range 52% to 68%, 219 applications). This is clearly below the overall 72%. Check how the model handles this group before relying on its ranking.

## What to try next
- Where a group is clearly weaker, review how the score is built for that group before recruiters lean on it, and keep a human check on its rankings.
- Watch the average score by department every week next to the pass rate. A score that moves while outcomes stay flat points to a scoring change (see the watchlist).
- Keep collecting hire outcomes. With few hires the offer and hire results cannot settle whether the score predicts them.

## Limits
- This shows association, not cause. A good score and a pass can both come from a strong resume.
- Segments are groups of applications, not individuals, and use experience band, source and department only. No personal attributes are used.
- Hire and offer results rest on small counts. Re-run on a customer's real data before drawing conclusions.
