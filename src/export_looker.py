"""Flat files for Looker Studio (or Power BI). One tidy table per question, ISO dates, no merged cells."""
import pandas as pd

from config import OUT
from kpis import load, per_job, source_table, weekly
from screening_audit import bands


def main():
    d = OUT / "looker_studio"
    d.mkdir(parents=True, exist_ok=True)
    apps, jobs = load()
    flat = apps.copy()
    for c in ["applied_on", "screened_on", "interview_on", "offer_on", "decision_on", "applied_week", "offer_week", "hire_week"]:
        flat[c] = flat[c].dt.strftime("%Y-%m-%d")
    flat.to_csv(d / "applications_flat.csv", index=False)
    weekly(apps).assign(week=lambda x: x["week"].dt.strftime("%Y-%m-%d")).to_csv(d / "weekly_kpis.csv", index=False)
    source_table(apps).to_csv(d / "source_summary.csv", index=False)
    pj = per_job(apps, jobs)
    for c in ["posted_on", "fill_date"]:
        pj[c] = pj[c].dt.strftime("%Y-%m-%d")
    pj.to_csv(d / "job_summary.csv", index=False)
    bands(apps).to_csv(d / "score_bands.csv", index=False)
    pd.read_csv(OUT / "alerts.csv").to_csv(d / "watchlist.csv", index=False)
    print(sorted(p.name for p in d.iterdir()))


if __name__ == "__main__":
    main()
