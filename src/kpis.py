"""Core hiring numbers, computed in pandas. The SQL pack in sql/ must give the same answers (tests/test_kpis.py checks it)."""
import numpy as np
import pandas as pd

from config import CLEAN, EXPORT_DATE, SOURCES, STAGES

APP_DATES = ["applied_on", "screened_on", "interview_on", "offer_on", "decision_on",
             "applied_week", "offer_week", "hire_week"]


def load(clean_dir=CLEAN):
    apps = pd.read_csv(clean_dir / "applications.csv", parse_dates=APP_DATES)
    jobs = pd.read_csv(clean_dir / "jobs.csv", parse_dates=["posted_on", "fill_date"])
    return apps, jobs


def pct(n, d):
    return float(n) / float(d) if d else np.nan


def funnel(apps):
    counts = [len(apps), int(apps["screened_on"].notna().sum()), int(apps["interview_on"].notna().sum()),
              int(apps["offer_on"].notna().sum()), int(apps["hired"].sum())]
    out = pd.DataFrame({"stage": STAGES, "applications": counts})
    out["of_previous"] = [np.nan] + [pct(counts[i], counts[i - 1]) for i in range(1, 5)]
    out["of_applied"] = [pct(c, counts[0]) for c in counts]
    return out


def time_to_hire(apps, by=None):
    h = apps[apps["hired"] == 1]
    agg = dict(hires=("days_to_hire", "size"), avg_days=("days_to_hire", "mean"),
               median_days=("days_to_hire", "median"), p90_days=("days_to_hire", lambda s: s.quantile(0.9)))
    if by is None:
        return pd.DataFrame({k: [f(h["days_to_hire"])] for k, f in [
            ("hires", len), ("avg_days", np.mean), ("median_days", np.median),
            ("p90_days", lambda s: np.quantile(s, 0.9))]})
    return h.groupby(by).agg(**agg).reset_index()


def per_job(apps, jobs):
    g = apps.groupby("job_code").agg(
        applicants=("application_id", "size"),
        passed=("screen_result", lambda s: int((s == "Passed").sum())),
        offers=("offer_made", "sum"), hires=("hired", "sum"),
        median_days_to_hire=("days_to_hire", "median")).reset_index()
    out = jobs[["job_code", "title", "department", "openings", "status", "posted_on", "fill_date", "days_to_fill"]].merge(
        g, on="job_code", how="left")
    out["applicants_per_opening"] = out["applicants"] / out["openings"]
    out["pass_rate"] = out["passed"] / out["applicants"]
    return out


def source_table(apps):
    g = apps.groupby("source").agg(applicants=("application_id", "size"), hires=("hired", "sum"),
                                   median_days_to_hire=("days_to_hire", "median")).reindex(SOURCES).dropna(subset=["applicants"]).reset_index()
    g["share_of_applicants"] = g["applicants"] / g["applicants"].sum()
    g["share_of_hires"] = g["hires"] / g["hires"].sum()
    g["hire_rate"] = g["hires"] / g["applicants"]
    g["quality_index"] = g["share_of_hires"] / g["share_of_applicants"]
    return g


def offer_acceptance(apps, by=None):
    """accepted / (accepted + declined). Offers still open and offers closed because the role filled are left out."""
    d = apps.copy()
    d["accepted"] = d["hired"]
    d["declined"] = d["offer_declined"]
    if by is None:
        a, b = int(d["accepted"].sum()), int(d["declined"].sum())
        return pd.DataFrame({"offers_made": [int(d["offer_made"].sum())], "accepted": [a], "declined": [b],
                             "acceptance_rate": [pct(a, a + b)]})
    g = d.groupby(by).agg(offers_made=("offer_made", "sum"), accepted=("accepted", "sum"),
                          declined=("declined", "sum")).reset_index()
    g["acceptance_rate"] = g["accepted"] / (g["accepted"] + g["declined"]).replace(0, np.nan)
    return g


def weekly(apps):
    a = apps.groupby("applied_week").agg(applicants=("application_id", "size"),
                                         passed=("screen_result", lambda s: int((s == "Passed").sum()))).reset_index() \
        .rename(columns={"applied_week": "week"})
    h = apps[apps["hired"] == 1].groupby("hire_week").size().rename("hires").reset_index().rename(columns={"hire_week": "week"})
    o = apps[apps["offer_made"] == 1].groupby("offer_week").size().rename("offers").reset_index().rename(columns={"offer_week": "week"})
    w = a.merge(o, on="week", how="outer").merge(h, on="week", how="outer").sort_values("week").fillna(0)
    for c in ["applicants", "passed", "offers", "hires"]:
        w[c] = w[c].astype(int)
    return w.reset_index(drop=True)


def headline(apps, jobs):
    t = time_to_hire(apps).iloc[0]
    o = offer_acceptance(apps).iloc[0]
    return dict(applicants=len(apps), open_jobs=int((jobs["status"] == "Open").sum()),
                hires=int(apps["hired"].sum()), median_days_to_hire=float(t["median_days"]),
                offer_acceptance=float(o["acceptance_rate"]), hire_rate=pct(apps["hired"].sum(), len(apps)))


def main():
    from config import OUT
    OUT.mkdir(exist_ok=True)
    apps, jobs = load()
    funnel(apps).to_csv(OUT / "kpi_funnel.csv", index=False)
    per_job(apps, jobs).to_csv(OUT / "kpi_per_job.csv", index=False)
    time_to_hire(apps, "department").to_csv(OUT / "kpi_time_to_hire_by_department.csv", index=False)
    source_table(apps).to_csv(OUT / "kpi_source_of_hire.csv", index=False)
    offer_acceptance(apps, "department").to_csv(OUT / "kpi_offer_acceptance_by_department.csv", index=False)
    weekly(apps).to_csv(OUT / "kpi_weekly.csv", index=False)
    print(headline(apps, jobs))
    print(funnel(apps).round(3).to_string(index=False))
    print(source_table(apps).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
