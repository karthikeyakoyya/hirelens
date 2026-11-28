"""Cleans the three raw exports into one analysis-ready applications table.

Every fix is counted and written to data/clean/dq_report.csv so nothing is changed silently.
Rows that cannot be trusted (impossible or future dates) go to data/clean/quarantine.csv
and are left out of the analysis instead of being patched by guesswork.

Run:  python src/clean.py
"""
import re

import numpy as np
import pandas as pd

from config import CLEAN, EXPORT_DATE, FINAL_STATUSES, RAW, STAGE_RANK, exp_band, score_band

DATE_COLS = ["applied_on", "screened_on", "interview_on", "offer_on", "decision_on"]
ORDER = ["applied_on", "screened_on", "interview_on", "offer_on", "decision_on"]


def norm_job_code(s: pd.Series) -> pd.Series:
    return s.str.strip().str.upper().str.replace("_", "-", regex=False).str.replace(" ", "", regex=False)


def parse_dates(s: pd.Series):
    """Exports mix four layouts. Day always comes before month in the slash style (dd/mm/yyyy)."""
    s = s.fillna("").astype(str).str.strip()
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    patterns = [
        (r"^\d{4}-\d{2}-\d{2}$", "%Y-%m-%d"),
        (r"^\d{2}/\d{2}/\d{4}$", "%d/%m/%Y"),
        (r"^\d{2}-[A-Za-z]{3}-\d{4}$", "%d-%b-%Y"),
        (r"^\d{4}/\d{2}/\d{2}$", "%Y/%m/%d"),
    ]
    matched = pd.Series(False, index=s.index)
    for rx, fmt in patterns:
        m = s.str.match(rx)
        if m.any():
            out[m] = pd.to_datetime(s[m], format=fmt, errors="coerce").astype("datetime64[ns]")
        matched |= m
    unparsed = (~matched) & (s != "")
    return out, int(unparsed.sum())


def parse_score(s: pd.Series):
    s = s.fillna("").astype(str).str.strip().str.replace("%", "", regex=False)
    num = pd.to_numeric(s.replace({"N/A": "", "n/a": "", "NA": ""}), errors="coerce")
    unreadable = int(((s != "") & num.isna()).sum())
    blank = int((s == "").sum())
    out_of_range = (num < 0) | (num > 100)
    n_oor = int(out_of_range.sum())
    num[out_of_range] = np.nan
    return num.round().astype("float"), blank, unreadable, n_oor


def canon_board(x: str) -> str:
    x = x.lower()
    if "linked" in x:
        return "LinkedIn"
    if "naukri" in x:
        return "Naukri"
    if "indeed" in x:
        return "Indeed"
    return ""


def canon_channel(x: str) -> str:
    x = x.lower()
    if "referral" in x:
        return "Employee Referral"
    if "career" in x:
        return "Careers Page"
    return ""


def clean(raw_dir=RAW):
    dq = []

    def add(check, status, n, treatment):
        dq.append(dict(check=check, status=status, rows_affected=int(n), treatment=treatment))

    ats = pd.read_csv(raw_dir / "ats_export.csv", dtype=str, keep_default_na=False)
    jb = pd.read_csv(raw_dir / "jobboard_export.csv", dtype=str, keep_default_na=False)
    tr = pd.read_csv(raw_dir / "recruiter_tracker.csv", dtype=str, keep_default_na=False)
    jobs = pd.read_csv(raw_dir / "jobs_master.csv", dtype={"job_code": str})
    jobs["posted_on"] = pd.to_datetime(jobs["posted_on"])
    n_raw = len(ats)

    # 1. job codes -------------------------------------------------------------------
    before = ats["job_code"].copy()
    ats["job_code"] = norm_job_code(ats["job_code"])
    jb["job_code"] = norm_job_code(jb["job_code"])
    tr["job_code"] = norm_job_code(tr["job_code"])
    changed = int((before != ats["job_code"]).sum())
    unknown_jobs = int((~ats["job_code"].isin(jobs["job_code"])).sum())
    add("Job codes match the jobs master", "Pass" if unknown_jobs == 0 else "Fail", unknown_jobs,
        f"{changed} codes had odd case, spaces or underscores and were normalised; "
        f"{unknown_jobs} still had no match in jobs_master.csv.")
    ats = ats[ats["job_code"].isin(jobs["job_code"])].copy()

    # 2. status text --------------------------------------------------------------------
    ats["final_status"] = ats["final_status"].str.strip().str.lower().map(FINAL_STATUSES)
    bad_status = int(ats["final_status"].isna().sum())
    add("Final status uses known values", "Pass" if bad_status == 0 else "Fail", bad_status,
        "Mixed upper/lower case was mapped to one spelling per status.")

    # 3. dates ---------------------------------------------------------------------------
    unparsed_total = 0
    for c in DATE_COLS:
        ats[c], k = parse_dates(ats[c])
        unparsed_total += k
    add("Dates readable", "Pass" if unparsed_total == 0 else "Warn", unparsed_total,
        "Four layouts (yyyy-mm-dd, dd/mm/yyyy, dd-Mon-yyyy, yyyy/mm/dd) were read into one date type.")

    # 4. score -----------------------------------------------------------------------------
    ats["ai_score"], blank, unreadable, oor = parse_score(ats["ai_screen_score"])
    add("AI score present", "Warn" if blank + unreadable else "Pass", blank + unreadable,
        f"{blank} blank and {unreadable} 'N/A' values stay empty. They are shown as 'No score', never as zero.")
    add("AI score within 0 to 100", "Warn" if oor else "Pass", oor,
        "Values such as 870 (an extra zero) were blanked rather than guessed.")
    ats["total_exp_years"] = pd.to_numeric(ats["total_exp_years"], errors="coerce")

    # 5. duplicates: keep the most advanced snapshot of each application ----------------
    ats["_rank"] = ats["current_stage"].map(STAGE_RANK).fillna(0)
    ats["_closed"] = (ats["final_status"] != "Open").astype(int)
    ats["_filled"] = ats[DATE_COLS].notna().sum(axis=1)
    ats = ats.sort_values(["application_id", "_closed", "_rank", "_filled"], ascending=[True, False, False, False])
    n_before = len(ats)
    ats = ats.drop_duplicates("application_id", keep="first").drop(columns=["_rank", "_closed", "_filled"])
    dups = n_before - len(ats)
    add("One row per application", "Pass", dups,
        f"{dups} older snapshots of the same application_id were dropped; the most advanced row was kept.")

    # 6. impossible and future dates -> quarantine --------------------------------------------
    reasons = pd.Series("", index=ats.index)
    for a, b in zip(ORDER[:-1], ORDER[1:]):
        bad = ats[a].notna() & ats[b].notna() & (ats[b] < ats[a])
        reasons[bad & (reasons == "")] = f"{b} is earlier than {a}"
    for c in DATE_COLS:
        bad = ats[c].notna() & (ats[c] > EXPORT_DATE)
        reasons[bad & (reasons == "")] = f"{c} is after the export date"
    quarantine = ats[reasons != ""].assign(reason=reasons[reasons != ""])
    impossible = int(quarantine["reason"].str.contains("earlier").sum())
    future = int(quarantine["reason"].str.contains("export date").sum())
    add("Dates follow the stage order", "Warn" if impossible else "Pass", impossible,
        "Rows where a stage is dated before the one it follows were moved to quarantine.csv and left out of the analysis.")
    add("No dates after the export date", "Warn" if future else "Pass", future,
        "Rows dated after 27 Nov 2026 were moved to quarantine.csv and left out of the analysis.")
    ats = ats[reasons == ""].copy()

    # 7. source of application: job boards first, then the recruiter tracker -----------------
    jb["board_clean"] = jb["board"].map(canon_board)
    tr["channel_clean"] = tr["channel"].map(canon_channel)
    key = lambda d: d["candidate_id"] + "|" + d["job_code"]          # noqa: E731
    ats["_key"] = key(ats)
    board_map = dict(zip(key(jb), jb["board_clean"]))
    chan_map = dict(zip(key(tr[tr["channel_clean"] != ""]), tr.loc[tr["channel_clean"] != "", "channel_clean"]))
    ats["source"] = ats["_key"].map(board_map).fillna(ats["_key"].map(chan_map)).fillna("Unknown")
    orphans = int((~key(jb).isin(ats["_key"])).sum())
    unknown_src = int((ats["source"] == "Unknown").sum())
    add("Job-board rows match an application", "Warn" if orphans else "Pass", orphans,
        "Board rows with no matching candidate and job in the ATS were ignored.")
    add("Source of application known", "Warn" if unknown_src else "Pass", unknown_src,
        "Applications found in neither the job-board export nor the recruiter tracker are labelled Unknown, not guessed.")

    # 8. offer response in the tracker vs the ATS --------------------------------------------
    tr["resp"] = tr["offer_response"].str.strip().str.title()
    resp_map = dict(zip(key(tr[tr["resp"] != ""]), tr.loc[tr["resp"] != "", "resp"]))
    ats["_resp"] = ats["_key"].map(resp_map)
    conflict = ((ats["_resp"] == "Accepted") & (ats["final_status"] != "Hired")) | \
               ((ats["_resp"] == "Declined") & (ats["final_status"] == "Hired"))
    add("Recruiter tracker agrees with the ATS on offers", "Warn" if conflict.sum() else "Pass", conflict.sum(),
        "The ATS status is treated as the record. Conflicts are listed in outputs/offer_conflicts.csv for a recruiter to check.")
    conflicts = ats.loc[conflict, ["application_id", "candidate_id", "job_code", "final_status", "_resp"]] \
        .rename(columns={"_resp": "tracker_says"})

    # 9. build the analysis table --------------------------------------------------------------
    ats = ats.merge(jobs[["job_code", "title", "department", "location", "openings"]], on="job_code", how="left")
    ats["experience_band"] = ats["total_exp_years"].map(exp_band)
    ats["score_band"] = ats["ai_score"].map(score_band)
    ats["screen_result"] = np.select(
        [ats["screened_on"].notna(), ats["final_status"] == "Rejected", ats["final_status"] == "Open"],
        ["Passed", "Rejected", "Pending"], default="Not reviewed")
    ats["offer_made"] = ats["offer_on"].notna().astype(int)
    ats["hired"] = (ats["final_status"] == "Hired").astype(int)
    ats["offer_declined"] = (ats["final_status"] == "Offer Declined").astype(int)
    ats["resolved"] = (ats["final_status"] != "Open").astype(int)
    day = lambda a, b: (ats[b] - ats[a]).dt.days                       # noqa: E731
    ats["days_to_screen"] = day("applied_on", "screened_on")
    ats["days_to_interview"] = day("screened_on", "interview_on")
    ats["days_to_offer"] = day("interview_on", "offer_on")
    ats["days_to_accept"] = day("offer_on", "decision_on").where(ats["offer_made"] == 1)
    ats["days_to_hire"] = day("applied_on", "decision_on").where(ats["hired"] == 1)
    monday = lambda s: (s - pd.to_timedelta(s.dt.dayofweek, unit="D"))  # noqa: E731
    ats["applied_week"] = monday(ats["applied_on"])
    ats["offer_week"] = monday(ats["offer_on"])
    ats["hire_week"] = monday(ats["decision_on"]).where(ats["hired"] == 1)
    ats["applied_month"] = ats["applied_on"].dt.strftime("%Y-%m")

    # funnel sanity: each stage is a subset of the one before it
    f = [len(ats), ats["screened_on"].notna().sum(), ats["interview_on"].notna().sum(),
         ats["offer_on"].notna().sum(), ats["hired"].sum()]
    mono = all(f[i] >= f[i + 1] for i in range(4))
    add("Funnel counts shrink at every stage", "Pass" if mono else "Fail", 0 if mono else 1,
        "Applied >= Screened >= Interview >= Offer >= Hired.")

    cols = ["application_id", "candidate_id", "job_code", "title", "department", "location", "source",
            "experience_band", "total_exp_years", "ai_score", "score_band", "applied_on", "screened_on",
            "interview_on", "offer_on", "decision_on", "current_stage", "final_status", "screen_result",
            "offer_made", "hired", "offer_declined", "resolved", "days_to_screen", "days_to_interview",
            "days_to_offer", "days_to_accept", "days_to_hire", "applied_week", "offer_week", "hire_week",
            "applied_month"]
    apps = ats[cols].sort_values("application_id").reset_index(drop=True)
    add("application_id is unique in the final table", "Pass" if apps["application_id"].is_unique else "Fail",
        0, f"{len(apps)} applications kept out of {n_raw} raw ATS rows.")

    # 10. jobs table ----------------------------------------------------------------------------------
    hires = apps[apps["hired"] == 1].sort_values("decision_on")
    rows = []
    for _, j in jobs.iterrows():
        h = hires[hires["job_code"] == j.job_code]
        a = apps[apps["job_code"] == j.job_code]
        fill = h["decision_on"].iloc[int(j.openings) - 1] if len(h) >= j.openings else pd.NaT
        last_app = a["applied_on"].max()
        if pd.notna(fill):
            status = "Filled"
        elif pd.notna(last_app) and (EXPORT_DATE - last_app).days <= 14:
            status = "Open"
        else:
            status = "Closed"
        rows.append(dict(job_code=j.job_code, title=j.title, department=j.department, location=j.location,
                         openings=int(j.openings), posted_on=j.posted_on, status=status, hires=len(h),
                         fill_date=fill,
                         days_to_fill=(fill - j.posted_on).days if pd.notna(fill) else np.nan))
    jobs_out = pd.DataFrame(rows)

    dqdf = pd.DataFrame(dq)
    return apps, jobs_out, quarantine, dqdf, conflicts


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    apps, jobs, quarantine, dqdf, conflicts = clean()
    apps.to_csv(CLEAN / "applications.csv", index=False)
    jobs.to_csv(CLEAN / "jobs.csv", index=False)
    quarantine.to_csv(CLEAN / "quarantine.csv", index=False)
    dqdf.to_csv(CLEAN / "dq_report.csv", index=False)
    (CLEAN.parent.parent / "outputs").mkdir(exist_ok=True)
    conflicts.to_csv(CLEAN.parent.parent / "outputs" / "offer_conflicts.csv", index=False)
    print(dqdf.to_string(index=False))
    print(f"\n{len(apps)} applications | {len(quarantine)} quarantined | {len(jobs)} jobs")
    print(apps["source"].value_counts().to_dict())
    print(apps["final_status"].value_counts().to_dict())


if __name__ == "__main__":
    main()
