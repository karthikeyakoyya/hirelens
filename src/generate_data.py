"""Builds the simulated raw exports used by HireLens.

Nothing in here is real hiring data. Four files are written to data/raw/ the way
different systems would hand them over: the applicant tracking system, the job
boards, the recruiters' own tracker, and the jobs master list. They are messy on
purpose (see docs/data_dictionary.md).

Run:  python src/generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
AS_OF = pd.Timestamp("2026-11-27")          # day the exports were "pulled"
LAST_INTAKE = AS_OF - pd.Timedelta(days=1)  # applications stop arriving the day before

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

# code, title, department, location, openings, posted_on, seniority, demand weight, planned close
JOBS = [
    ("ENG-101", "Backend Engineer", "Engineering", "Hyderabad", 8, "2026-05-11", "mid", 1.6, None),
    ("ENG-102", "Frontend Engineer", "Engineering", "Hyderabad", 5, "2026-05-18", "mid", 1.4, "2026-09-18"),
    ("ENG-103", "Full Stack Engineer (Fresher)", "Engineering", "Hyderabad", 9, "2026-06-01", "junior", 2.2, None),
    ("ENG-104", "DevOps Engineer", "Engineering", "Remote", 3, "2026-07-06", "mid", 0.7, "2026-10-23"),
    ("ENG-105", "ML Engineer", "Engineering", "Hyderabad", 4, "2026-07-20", "senior", 1.0, None),
    ("ENG-106", "QA Automation Engineer", "Engineering", "Hyderabad", 4, "2026-08-10", "junior", 1.1, "2026-10-30"),
    ("DAT-201", "Data Analyst (Fresher)", "Data & Product", "Hyderabad", 5, "2026-06-15", "junior", 2.6, None),
    ("DAT-202", "Product Analyst", "Data & Product", "Hyderabad", 3, "2026-08-03", "mid", 1.2, None),
    ("DAT-203", "Product Manager", "Data & Product", "Hyderabad", 2, "2026-09-07", "senior", 0.8, None),
    ("SAL-301", "Account Executive", "Sales", "Hyderabad", 8, "2026-05-25", "mid", 1.8, "2026-09-25"),
    ("SAL-302", "Sales Development Representative", "Sales", "Hyderabad", 10, "2026-06-08", "junior", 2.4, None),
    ("SAL-303", "Enterprise Sales Lead", "Sales", "Remote", 3, "2026-08-24", "senior", 0.6, None),
    ("SAL-304", "Inside Sales Associate", "Sales", "Hyderabad", 6, "2026-09-14", "junior", 1.5, None),
    ("CS-401", "Customer Success Manager", "Customer Success", "Hyderabad", 4, "2026-06-22", "mid", 1.2, "2026-10-16"),
    ("CS-402", "Support Specialist", "Customer Success", "Hyderabad", 8, "2026-07-13", "junior", 1.8, None),
    ("CS-403", "Onboarding Specialist", "Customer Success", "Hyderabad", 4, "2026-09-21", "junior", 1.0, None),
    ("MKT-501", "Content Marketer", "Marketing", "Remote", 3, "2026-07-27", "mid", 1.1, "2026-10-09"),
    ("MKT-502", "Growth Marketing Associate", "Marketing", "Hyderabad", 4, "2026-09-28", "junior", 1.3, None),
    ("OPS-601", "HR Operations Associate", "Operations", "Hyderabad", 4, "2026-08-17", "junior", 1.4, "2026-11-06"),
    ("OPS-602", "Finance Associate", "Operations", "Hyderabad", 3, "2026-10-05", "junior", 0.9, None),
]
JOB_COLS = ["job_code", "title", "department", "location", "openings", "posted_on",
            "seniority", "weight", "planned_close"]

SOURCES = ["LinkedIn", "Naukri", "Indeed", "Careers Page", "Employee Referral"]
BOARDS = {"LinkedIn", "Naukri", "Indeed"}
SRC_QUALITY = {"LinkedIn": 0.05, "Naukri": -0.40, "Indeed": -0.10,
               "Careers Page": 0.15, "Employee Referral": 0.55}
SRC_MIX = {
    "Engineering": [0.35, 0.20, 0.12, 0.15, 0.18],
    "Sales":       [0.25, 0.38, 0.22, 0.10, 0.05],
    "default":     [0.30, 0.28, 0.17, 0.15, 0.10],
}
BAND_MIX = {  # experience bands by job seniority
    "junior": [0.60, 0.30, 0.08, 0.02],
    "mid":    [0.05, 0.35, 0.45, 0.15],
    "senior": [0.00, 0.08, 0.40, 0.52],
}
BANDS = ["0-1 yrs", "1-3 yrs", "3-6 yrs", "6+ yrs"]
BAND_YEARS = {"0-1 yrs": (0.0, 0.9), "1-3 yrs": (1.0, 2.9), "3-6 yrs": (3.0, 5.9), "6+ yrs": (6.0, 14.0)}

# Patterns planted on purpose so the audit and the watchlist have something to find.
SLOW_JOB = "SAL-302"                              # interview scheduling slows down for this job
SLOW_FROM = pd.Timestamp("2026-10-05")
SALES_DRIFT_FROM = pd.Timestamp("2026-10-12")   # Sales scores rise ~10 points, outcomes do not
ENG_DECLINES_FROM = pd.Timestamp("2026-09-01")  # Engineering offers start getting declined more


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def build_jobs() -> pd.DataFrame:
    jobs = pd.DataFrame(JOBS, columns=JOB_COLS)
    jobs["posted_on"] = pd.to_datetime(jobs["posted_on"])
    jobs["planned_close"] = pd.to_datetime(jobs["planned_close"])
    return jobs


def simulate(seed: int = SEED, target_applicants: int = 3000):
    rng = np.random.default_rng(seed)
    jobs = build_jobs()

    # arrivals per job per day
    lam = {}
    for _, j in jobs.iterrows():
        end = min(j.planned_close if pd.notna(j.planned_close) else LAST_INTAKE, LAST_INTAKE)
        days = pd.date_range(j.posted_on, end)
        age = np.array((days - j.posted_on).days, dtype=float)
        dow = np.array([0.55 if d.dayofweek == 5 else 0.40 if d.dayofweek == 6 else 1.0 for d in days])
        lam[j.job_code] = (days, j.weight * (0.75 + 1.25 * np.exp(-age / 28.0)) * dow)
    scale = target_applicants / sum(v[1].sum() for v in lam.values())

    def gam(shape, scl, lo=1):
        return max(lo, int(round(rng.gamma(shape, scl))))

    rows = []
    for _, j in jobs.iterrows():
        days, lm = lam[j.job_code]
        counts = rng.poisson(lm * scale)
        mix = SRC_MIX.get(j.department, SRC_MIX["default"])
        for day, n in zip(days, counts):
            for _ in range(int(n)):
                src = rng.choice(SOURCES, p=mix)
                band = rng.choice(BANDS, p=BAND_MIX[j.seniority])
                q = rng.normal(0, 1) + SRC_QUALITY[src]
                sigma = 40.0 if band == "6+ yrs" else 7.0     # score is a weaker signal for 6+ yrs
                score = 58 + 13 * q + rng.normal(0, sigma)
                if j.department == "Sales" and day >= SALES_DRIFT_FROM:
                    score += 10.0
                score = int(np.clip(round(score), 3, 99))
                lo, hi = BAND_YEARS[band]
                years = round(float(rng.uniform(lo, hi)), 1)

                applied = day
                screened = interview = offer = decision = pd.NaT
                final = "Open"
                passed = rng.random() < sigmoid(-1.30 + 1.0 * q)
                d_screen = gam(2.2, 1.4)
                if not passed:
                    decision, final = applied + pd.Timedelta(days=d_screen), "Rejected"
                else:
                    screened = applied + pd.Timedelta(days=d_screen)
                    if rng.random() < 0.06:
                        decision = screened + pd.Timedelta(days=gam(2, 2))
                        final = "Withdrawn"
                    else:
                        lag = gam(3.0, 1.9) + 2
                        if j.job_code == SLOW_JOB and screened >= SLOW_FROM:
                            lag += 7
                        interview = screened + pd.Timedelta(days=lag)
                        if rng.random() < sigmoid(-2.75 + 0.8 * q):
                            offer = interview + pd.Timedelta(days=gam(2.5, 1.6) + 1)
                            p_acc = 0.84
                            if j.department == "Engineering" and offer >= ENG_DECLINES_FROM:
                                p_acc = 0.40
                            decision = offer + pd.Timedelta(days=gam(2.4, 1.7) + 1)
                            final = "Hired" if rng.random() < p_acc else "Offer Declined"
                        else:
                            decision = interview + pd.Timedelta(days=gam(2.5, 1.8))
                            final = "Rejected"
                rows.append(dict(job_code=j.job_code, source=src, band=band, years=years,
                                 score=score, applied=applied, screened=screened,
                                 interview=interview, offer=offer, decision=decision, final=final))
    apps = pd.DataFrame(rows)

    # censor at export date, then close roles once openings are filled
    date_cols = ["screened", "interview", "offer", "decision"]
    for c in date_cols:
        apps.loc[apps[c] > AS_OF, c] = pd.NaT
    apps.loc[apps["decision"].isna(), "final"] = "Open"

    fill_dates = {}
    drop_idx = []
    for _, j in jobs.iterrows():
        m = apps["job_code"] == j.job_code
        hires = apps[m & (apps["final"] == "Hired")].sort_values("decision", kind="stable")
        if len(hires) < j.openings:
            continue
        f = hires.iloc[j.openings - 1]["decision"]
        fill_dates[j.job_code] = f
        keep_hired = set(hires.index[: j.openings])
        for i in apps.index[m]:
            r = apps.loc[i]
            if r.final == "Hired" and i in keep_hired:
                continue
            if r.applied > f:
                drop_idx.append(i)          # posting is taken down once the role fills
                continue
            if pd.notna(r.decision) and r.decision <= f and r.final != "Hired":
                continue
            for c in date_cols:
                if pd.notna(r[c]) and r[c] > f:
                    apps.loc[i, c] = pd.NaT
            apps.loc[i, "final"] = "Closed - Role Filled"
            apps.loc[i, "decision"] = f

    apps = apps.drop(index=drop_idx).reset_index(drop=True)

    def stage_of(r):
        if r.final == "Hired":
            return "Hired"
        if pd.notna(r.offer):
            return "Offer"
        if pd.notna(r.interview):
            return "Interview"
        if pd.notna(r.screened):
            return "Screened"
        return "Applied"

    apps["stage"] = apps.apply(stage_of, axis=1)

    # ids; a few people apply to a second job
    apps = apps.sort_values(["applied", "job_code"], kind="stable").reset_index(drop=True)
    apps["application_id"] = [f"A-{100001 + i}" for i in range(len(apps))]
    apps["candidate_id"] = [f"C-{20001 + i}" for i in range(len(apps))]
    repeat = rng.choice(apps.index[200:], size=int(0.035 * len(apps)), replace=False)
    for i in repeat:
        earlier = apps.loc[: i - 1]
        other = earlier[earlier["job_code"] != apps.loc[i, "job_code"]]
        if len(other):
            apps.loc[i, "candidate_id"] = other.iloc[int(rng.integers(0, len(other)))]["candidate_id"]

    jobs["closed_on"] = pd.NaT
    jobs["status"] = "Open"
    for i, j in jobs.iterrows():
        if j.job_code in fill_dates:
            jobs.loc[i, "closed_on"] = fill_dates[j.job_code]
            jobs.loc[i, "status"] = "Filled"
        elif pd.notna(j.planned_close):
            jobs.loc[i, "closed_on"] = j.planned_close
            jobs.loc[i, "status"] = "Closed"
    return jobs, apps, rng


# turn the simulation into messy exports
def fmt_date(ts, rng):
    if pd.isna(ts):
        return ""
    k = rng.random()
    if k < 0.55:
        return ts.strftime("%Y-%m-%d")
    if k < 0.80:
        return ts.strftime("%d/%m/%Y")
    if k < 0.95:
        return ts.strftime("%d-%b-%Y")
    return ts.strftime("%Y/%m/%d")


def fmt_code(code, rng):
    k = rng.random()
    if k < 0.70:
        return code
    if k < 0.84:
        return code.lower()
    if k < 0.92:
        return code + " "
    if k < 0.97:
        return code.replace("-", "_")
    return " " + code


def fmt_score(s, rng):
    k = rng.random()
    if k < 0.030:
        return ""
    if k < 0.045:
        return "N/A"
    if k < 0.075:
        return f"{s}%"
    if k < 0.115:
        return f"{s}.0"
    if k < 0.119:
        return str(s * 10)       # typo: extra zero
    return str(s)


BOARD_LABELS = {
    "LinkedIn": ["LinkedIn", "linkedin", "LinkedIn Jobs", "Linked In"],
    "Naukri": ["Naukri", "naukri.com", "Naukri.com", "NAUKRI"],
    "Indeed": ["Indeed", "indeed", "Indeed India", "INDEED"],
}
CHANNEL_LABELS = {
    "Employee Referral": ["Referral", "referral", "Employee referral", "Emp. Referral"],
    "Careers Page": ["Careers page", "Career page", "careers site", "Careers Page"],
}


def write_raw(jobs, apps, rng):
    RAW.mkdir(parents=True, exist_ok=True)

    jm = jobs[["job_code", "title", "department", "location", "openings", "posted_on"]].copy()
    jm["posted_on"] = jm["posted_on"].dt.strftime("%Y-%m-%d")
    jm.to_csv(RAW / "jobs_master.csv", index=False)

    ats = pd.DataFrame({
        "application_id": apps["application_id"],
        "job_code": [fmt_code(c, rng) for c in apps["job_code"]],
        "candidate_id": apps["candidate_id"],
        "applied_on": [fmt_date(d, rng) for d in apps["applied"]],
        "ai_screen_score": [fmt_score(s, rng) for s in apps["score"]],
        "total_exp_years": [("" if rng.random() < 0.06 else y) for y in apps["years"]],
        "screened_on": [fmt_date(d, rng) for d in apps["screened"]],
        "interview_on": [fmt_date(d, rng) for d in apps["interview"]],
        "offer_on": [fmt_date(d, rng) for d in apps["offer"]],
        "decision_on": [fmt_date(d, rng) for d in apps["decision"]],
        "current_stage": apps["stage"],
        "final_status": [s if rng.random() < 0.88 else (s.upper() if rng.random() < 0.5 else s.lower())
                         for s in apps["final"]],
    })

    # export bugs: screened before applied, and decisions dated far in the future
    with_screen = ats.index[ats["screened_on"] != ""]
    for i in rng.choice(with_screen, size=9, replace=False):
        a = apps.loc[i, "applied"]
        ats.loc[i, "screened_on"] = fmt_date(a - pd.Timedelta(days=int(rng.integers(1, 10))), rng)
    with_dec = ats.index[ats["decision_on"] != ""]
    for i in rng.choice(with_dec, size=3, replace=False):
        ats.loc[i, "decision_on"] = (AS_OF + pd.Timedelta(days=int(rng.integers(40, 400)))).strftime("%Y-%m-%d")

    # stale duplicates: an older snapshot of the same application
    dup_idx = rng.choice(ats.index, size=int(0.025 * len(ats)), replace=False)
    stale = ats.loc[dup_idx].copy()
    stale[["screened_on", "interview_on", "offer_on", "decision_on"]] = ""
    stale["current_stage"] = "Applied"
    stale["final_status"] = "Open"
    ats = pd.concat([ats, stale], ignore_index=True).sample(frac=1, random_state=SEED).reset_index(drop=True)
    ats.to_csv(RAW / "ats_export.csv", index=False)

    # job board export (board applications only) plus some rows that match nothing
    board = apps[apps["source"].isin(BOARDS)]
    jb = pd.DataFrame({
        "candidate_id": board["candidate_id"].values,
        "job_code": [c.lower() if rng.random() < 0.2 else c for c in board["job_code"]],
        "board": [rng.choice(BOARD_LABELS[s]) for s in board["source"]],
        "board_applied_on": [fmt_date(d, rng) for d in board["applied"]],
    })
    orphans = pd.DataFrame({
        "candidate_id": [f"C-9{int(x):04d}" for x in rng.integers(0, 9999, 40)],
        "job_code": rng.choice([j[0] for j in JOBS], 40),
        "board": rng.choice(["LinkedIn", "Naukri", "Indeed"], 40),
        "board_applied_on": [fmt_date(AS_OF - pd.Timedelta(days=int(d)), rng) for d in rng.integers(5, 150, 40)],
    })
    jb = pd.concat([jb, orphans], ignore_index=True).sample(frac=1, random_state=SEED + 1)
    jb.to_csv(RAW / "jobboard_export.csv", index=False)

    # recruiter tracker: referral / careers-page applications (92% recorded) plus every offer
    tr_apps = apps[apps["source"].isin(["Employee Referral", "Careers Page"])].sample(frac=0.92, random_state=SEED + 2)
    tr_ids = set(tr_apps["application_id"])
    offered = apps[apps["offer"].notna()]
    both = pd.concat([tr_apps, offered]).drop_duplicates("application_id")
    rec = []
    for _, r in both.iterrows():
        channel = ""
        if r["source"] in CHANNEL_LABELS and r["application_id"] in tr_ids:
            channel = rng.choice(CHANNEL_LABELS[r["source"]])
        resp = ""
        if pd.notna(r["offer"]):
            resp = {"Hired": "Accepted", "Offer Declined": "Declined", "Open": "Pending"}.get(r["final"], "")
            if resp and rng.random() < 0.12:
                resp = resp.lower()
        rec.append(dict(candidate_id=r["candidate_id"], job_code=r["job_code"], channel=channel,
                        offer_response=resp, note=""))
    tracker = pd.DataFrame(rec)
    flip = tracker.index[tracker["offer_response"].str.lower() == "declined"][:2]
    tracker.loc[flip, "offer_response"] = "Accepted"      # two contradictions with the ATS
    tracker.loc[flip, "note"] = "check with HR"
    tracker = tracker.sample(frac=1, random_state=SEED + 3)
    tracker.to_csv(RAW / "recruiter_tracker.csv", index=False)
    return ats, jb, tracker


def main():
    jobs, apps, rng = simulate()
    ats, jb, tracker = write_raw(jobs, apps, rng)
    truth = ROOT / "data" / "_simulation_truth"
    truth.mkdir(exist_ok=True)
    apps.to_csv(truth / "apps_truth.csv", index=False)
    jobs.to_csv(truth / "jobs_truth.csv", index=False)
    print(f"jobs {len(jobs)} | applications {len(apps)} | ATS rows {len(ats)} | "
          f"board rows {len(jb)} | tracker rows {len(tracker)}")
    print(apps["final"].value_counts().to_string())
    print(jobs[["job_code", "openings", "status"]].assign(
        hires=[int(((apps.job_code == c) & (apps.final == "Hired")).sum()) for c in jobs.job_code]).to_string(index=False))


if __name__ == "__main__":
    main()
