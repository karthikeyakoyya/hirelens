"""Watchlist: unusual patterns in the hiring data, written in plain language.

Five checks. Each compares a recent window with what came before it and only raises a flag when there are
enough cases and the gap is bigger than normal week-to-week noise.

Run:  python src/alerts.py
"""
import numpy as np
import pandas as pd
from scipy import stats

from config import EXPORT_DATE, OUT
from kpis import load, pct

RECENT_DAYS = 42
RECENT_FROM = EXPORT_DATE - pd.Timedelta(days=RECENT_DAYS)
OFFER_DAYS = 90
OFFER_FROM = EXPORT_DATE - pd.Timedelta(days=OFFER_DAYS)


def severity(p, strong):
    return "High" if (p < 0.01 or strong) else "Medium"


def slow_stage(apps):
    out = []
    stages = [("days_to_screen", "applied_on", "Applied to screened", "reviewing new applications"),
              ("days_to_interview", "screened_on", "Screened to interview", "scheduling interviews")]
    for col, key, label, verb in stages:
        d = apps[apps[col].notna()]
        for code, g in d.groupby("job_code"):
            rec, old = g[g[key] >= RECENT_FROM][col], g[g[key] < RECENT_FROM][col]
            if len(rec) < 8 or len(old) < 8:
                continue
            r, o = rec.median(), old.median()
            if o > 0 and r / o >= 1.4 and r - o >= 4:
                title = g["title"].iloc[0]
                out.append(dict(type="Slow stage", severity=severity(1, r / o >= 1.8), subject=f"{title} ({code})",
                                metric=label, recent=r, baseline=o, n_recent=len(rec), n_baseline=len(old),
                                plain_text=f"{title}: {label.lower()} now takes a median of {r:.0f} days, up from {o:.0f} days before "
                                           f"({len(rec)} recent cases, {len(old)} earlier).",
                                check="Look at recruiter or interviewer availability for this job."))
    return out


def volume(apps):
    w = apps.groupby("applied_week").size().sort_index()
    w = w[w.index <= pd.Timestamp("2026-11-16")]          # last complete week
    if len(w) < 10:
        return []
    last = w.iloc[-1]
    base = w.iloc[-9:-1]
    z = (last - base.mean()) / base.std(ddof=1) if base.std(ddof=1) > 0 else 0
    if abs(z) >= 2:
        direction = "more" if z > 0 else "fewer"
        return [dict(type="Applicant volume", severity="Medium", subject="All jobs", metric="Applicants in latest full week",
                     recent=last, baseline=base.mean(), n_recent=int(last), n_baseline=int(base.sum()),
                     plain_text=f"{int(last)} people applied in the week of {w.index[-1]:%d %b}, {direction} than the usual {base.mean():.0f} a week "
                                f"(about {abs(z):.1f} standard deviations away).",
                     check="Check whether a job post, a job-board feed or a campaign changed.")]
    return []


def source_quality(apps):
    out = []
    overall = apps["hired"].mean()
    for src, g in apps.groupby("source"):
        if src == "Unknown" or len(g) < 200:
            continue
        hires = int(g["hired"].sum())
        expected = overall * len(g)
        p = stats.binomtest(hires, len(g), overall, alternative="less").pvalue
        if p < 0.10 and hires < 0.7 * expected:
            share_a = len(g) / len(apps)
            share_h = hires / apps["hired"].sum()
            out.append(dict(type="Source quality", severity=severity(p, False), subject=src,
                            metric="Hire rate", recent=pct(hires, len(g)), baseline=overall,
                            n_recent=len(g), n_baseline=len(apps),
                            plain_text=f"{src} sent {share_a:.0%} of applicants but only {share_h:.0%} of hires "
                                       f"({hires} hires from {len(g)} applicants; about {expected:.0f} expected at the company average).",
                            check="Review the job post and filters on this source before paying for more reach."))
    return out


def score_drift(apps):
    out = []
    d = apps[apps["ai_score"].notna() & apps["screen_result"].isin(["Passed", "Rejected"])]
    for dept, g in d.groupby("department"):
        rec, old = g[g["applied_on"] >= RECENT_FROM], g[g["applied_on"] < RECENT_FROM]
        if len(rec) < 60 or len(old) < 60:
            continue
        diff = rec["ai_score"].mean() - old["ai_score"].mean()
        t = stats.ttest_ind(rec["ai_score"], old["ai_score"], equal_var=False)
        pr = (rec["screen_result"] == "Passed").mean() - (old["screen_result"] == "Passed").mean()
        if diff >= 5 and t.pvalue < 0.01 and pr <= 0.02:
            out.append(dict(type="Score drift", severity=severity(t.pvalue, diff >= 8), subject=dept,
                            metric="Average AI score", recent=rec["ai_score"].mean(), baseline=old["ai_score"].mean(),
                            n_recent=len(rec), n_baseline=len(old),
                            plain_text=f"{dept}: average AI score rose from {old['ai_score'].mean():.0f} to {rec['ai_score'].mean():.0f}, "
                                       f"but the share passing screening went from {(old['screen_result']=='Passed').mean():.0%} to "
                                       f"{(rec['screen_result']=='Passed').mean():.0%}. Higher scores without better outcomes can mean the scoring changed, not the candidates.",
                            check="Ask what changed in the scoring or the job description for this department."))
    return out


def offer_drop(apps):
    out = []
    d = apps[(apps["offer_made"] == 1) & ((apps["hired"] == 1) | (apps["offer_declined"] == 1))]
    for dept, g in d.groupby("department"):
        rec, old = g[g["offer_on"] >= OFFER_FROM], g[g["offer_on"] < OFFER_FROM]
        if len(rec) < 6 or len(old) < 6:
            continue
        a_r, a_o = rec["hired"].mean(), old["hired"].mean()
        p = stats.fisher_exact([[int(rec["hired"].sum()), int(len(rec) - rec["hired"].sum())],
                                [int(old["hired"].sum()), int(len(old) - old["hired"].sum())]]).pvalue
        if a_o - a_r >= 0.20 and p < 0.05:
            out.append(dict(type="Offer acceptance", severity=severity(p, False), subject=dept,
                            metric="Offer acceptance rate", recent=a_r, baseline=a_o, n_recent=len(rec), n_baseline=len(old),
                            plain_text=f"{dept}: {a_r:.0%} of offers made since {OFFER_FROM:%d %b} were accepted ({int(rec['hired'].sum())} of {len(rec)}), "
                                       f"against {a_o:.0%} before ({int(old['hired'].sum())} of {len(old)}).",
                            check="Compare offer terms and time-to-offer with the earlier group, and ask declined candidates why."))
    return out


def run(apps):
    rows = slow_stage(apps) + volume(apps) + source_quality(apps) + score_drift(apps) + offer_drop(apps)
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["alert_id", "type", "severity", "subject", "metric", "recent", "baseline",
                                     "n_recent", "n_baseline", "plain_text", "check"])
    df["rank"] = df["severity"].map({"High": 0, "Medium": 1})
    df = df.sort_values(["rank", "type"]).drop(columns="rank").reset_index(drop=True)
    df.insert(0, "alert_id", [f"W{i + 1:02d}" for i in range(len(df))])
    return df


def main():
    apps, _ = load()
    OUT.mkdir(exist_ok=True)
    df = run(apps)
    df.to_csv(OUT / "alerts.csv", index=False)
    lines = ["# Watchlist", "", f"Checked against data pulled {EXPORT_DATE:%d %b %Y}. Simulated data.", ""]
    for _, r in df.iterrows():
        lines += [f"**{r.alert_id}: {r['type']} ({r.severity})**  ", r.plain_text, f"_Next step: {r.check}_", ""]
    (OUT / "alerts.md").write_text("\n".join(lines))
    print(df[["alert_id", "type", "severity", "subject", "plain_text"]].to_string(index=False))


if __name__ == "__main__":
    main()
