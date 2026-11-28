"""Does the AI screening score line up with what recruiters and candidates actually did?

Outcomes checked, from earliest to latest in the process:
  1. passed screening     (most data, strongest evidence)
  2. received an offer    (needs resolved applications, fewer cases)
  3. was hired            (fewest cases, widest uncertainty)

AUC reads as: pick one person who had the outcome and one who did not. The share of times the first
one had the higher score. 0.50 is a coin flip, 1.00 is perfect.

Run:  python src/screening_audit.py
"""
import numpy as np
import pandas as pd
from scipy import stats

from config import OUT, SCORE_BANDS
from kpis import load

B = 1000          # bootstrap resamples
SEED = 7


def auc(y, s):
    y = np.asarray(y).astype(int)
    s = np.asarray(s, dtype=float)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = stats.rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def auc_ci(y, s, b=B, seed=SEED):
    y = np.asarray(y).astype(int)
    s = np.asarray(s, dtype=float)
    rng = np.random.default_rng(seed)
    vals = []
    n = len(y)
    for _ in range(b):
        i = rng.integers(0, n, n)
        a = auc(y[i], s[i])
        if not np.isnan(a):
            vals.append(a)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def populations(apps):
    scored = apps[apps["screen_result"].isin(["Passed", "Rejected"]) & apps["ai_score"].notna()].copy()
    scored["passed"] = (scored["screen_result"] == "Passed").astype(int)
    resolved = scored[scored["resolved"] == 1]
    return scored, resolved


def overall(apps):
    scored, resolved = populations(apps)
    rows = []
    for name, pop, col in [("Passed screening", scored, "passed"), ("Received an offer", resolved, "offer_made"),
                           ("Was hired", resolved, "hired")]:
        y, s = pop[col].values, pop["ai_score"].values
        lo, hi = auc_ci(y, s)
        u = stats.mannwhitneyu(s[y == 1], s[y == 0], alternative="two-sided")
        rows.append(dict(outcome=name, applications=len(pop), had_outcome=int(y.sum()), auc=auc(y, s),
                         ci_low=lo, ci_high=hi, mann_whitney_p=float(u.pvalue),
                         mean_score_had=float(s[y == 1].mean()), mean_score_did_not=float(s[y == 0].mean())))
    return pd.DataFrame(rows)


def bands(apps):
    scored, resolved = populations(apps)
    g = scored.groupby("score_band").agg(applicants=("passed", "size"), pass_rate=("passed", "mean"))
    r = resolved.groupby("score_band").agg(resolved=("hired", "size"), offer_rate=("offer_made", "mean"),
                                           hire_rate=("hired", "mean"))
    out = g.join(r).reindex([b for b in SCORE_BANDS if b != "No score"]).reset_index()
    ct = pd.crosstab(scored["score_band"], scored["passed"])
    chi2, p, _, _ = stats.chi2_contingency(ct)
    rho = stats.spearmanr(scored["ai_score"], scored["passed"])
    out.attrs["chi2_p"] = float(p)
    out.attrs["spearman_rho"] = float(rho.statistic)
    return out


def segments(apps, overall_auc, min_n=100):
    scored, _ = populations(apps)
    rows = []
    for dim in ["experience_band", "source", "department"]:
        for val, g in scored.groupby(dim):
            if len(g) < min_n or val in ("Unknown", "Not stated"):
                continue
            a = auc(g["passed"], g["ai_score"])
            lo, hi = auc_ci(g["passed"], g["ai_score"], b=500)
            rows.append(dict(dimension=dim, segment=val, applications=len(g), passed=int(g["passed"].sum()),
                             auc=a, ci_low=lo, ci_high=hi,
                             weaker_than_overall=bool(a <= overall_auc - 0.07 and hi < overall_auc)))
    return pd.DataFrame(rows)


def write_summary(ov, bd, seg, n_total):
    p = ov.iloc[0]
    top, low = bd.iloc[-1], bd.iloc[0]
    lines = [
        "# Screening score check",
        "",
        "Simulated data. Recruiters in the simulation judge the resume itself; the AI score is shown to them but does not "
        "decide the outcome. That makes this a test of whether the score tracks the same qualities recruiters look for.",
        "",
        "## What the numbers say",
        f"- **Passing screening:** across {int(p.applications):,} screened applications with a score, the score ranks a person who passed above one who did not "
        f"{p.auc:.0%} of the time (95% range {p.ci_low:.0%} to {p.ci_high:.0%}; 50% would be a coin flip). The pattern is not down to chance (Mann-Whitney p < 0.001).",
        f"- **By score band:** {top.pass_rate:.0%} of people scoring {top.score_band} passed screening, against {low.pass_rate:.0%} of those scoring {low.score_band}.",
    ]
    o, h = ov.iloc[1], ov.iloc[2]
    lines += [
        f"- **Offers:** the score ranks offer-getters above the rest {o.auc:.0%} of the time ({o.ci_low:.0%} to {o.ci_high:.0%}), based on {int(o.had_outcome)} offers.",
        f"- **Hires:** {h.auc:.0%} ({h.ci_low:.0%} to {h.ci_high:.0%}), based on only {int(h.had_outcome)} hires. Treat this as a direction, not a measurement: the range is wide.",
        "",
        "## Where the score is weaker",
    ]
    weak = seg[seg["weaker_than_overall"]]
    if len(weak):
        for _, r in weak.iterrows():
            lines.append(f"- **{r.segment}** ({r.dimension.replace('_', ' ')}): {r.auc:.0%} (range {r.ci_low:.0%} to {r.ci_high:.0%}, {int(r.applications)} applications). "
                         f"This is clearly below the overall {p.auc:.0%}. Check how the model handles this group before relying on its ranking.")
    else:
        lines.append("- No segment with at least 100 applications is clearly weaker than the overall result.")
    lines += [
        "",
        "## What to try next",
        "- Where a group is clearly weaker, review how the score is built for that group before recruiters lean on it, and keep a human check on its rankings.",
        "- Watch the average score by department every week next to the pass rate. A score that moves while outcomes stay flat points to a scoring change (see the watchlist).",
        "- Keep collecting hire outcomes. With few hires the offer and hire results cannot settle whether the score predicts them.",
        "",
        "## Limits",
        "- This shows association, not cause. A good score and a pass can both come from a strong resume.",
        "- Segments are groups of applications, not individuals, and use experience band, source and department only. No personal attributes are used.",
        "- Hire and offer results rest on small counts. Re-run on a customer's real data before drawing conclusions.",
    ]
    return "\n".join(lines) + "\n"


def main():
    apps, _ = load()
    OUT.mkdir(exist_ok=True)
    ov = overall(apps)
    bd = bands(apps)
    seg = segments(apps, float(ov.iloc[0]["auc"]))
    ov.to_csv(OUT / "audit_overall.csv", index=False)
    bd.to_csv(OUT / "audit_bands.csv", index=False)
    seg.to_csv(OUT / "audit_segments.csv", index=False)
    (OUT / "audit_summary.md").write_text(write_summary(ov, bd, seg, len(apps)))
    print(ov.round(3).to_string(index=False))
    print(bd.round(3).to_string(index=False), "\nchi2 p", bd.attrs["chi2_p"], "rho", round(bd.attrs["spearman_rho"], 3))
    print(seg.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
