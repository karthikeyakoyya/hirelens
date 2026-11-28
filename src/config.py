"""Shared settings. One place for paths, the export date and the lists every module agrees on."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "outputs"
DB_PATH = ROOT / "data" / "hirelens.duckdb"

EXPORT_DATE = pd.Timestamp("2026-11-27")      # the day the three exports were pulled

STAGES = ["Applied", "Screened", "Interview", "Offer", "Hired"]
STAGE_RANK = {s: i for i, s in enumerate(STAGES)}
FINAL_STATUSES = {
    "open": "Open", "rejected": "Rejected", "withdrawn": "Withdrawn",
    "offer declined": "Offer Declined", "hired": "Hired",
    "closed - role filled": "Closed - Role Filled",
}
SOURCES = ["LinkedIn", "Naukri", "Indeed", "Careers Page", "Employee Referral", "Unknown"]
EXP_BANDS = ["0-1 yrs", "1-3 yrs", "3-6 yrs", "6+ yrs", "Not stated"]
SCORE_BANDS = ["0-39", "40-59", "60-79", "80-100", "No score"]

# Reporting windows used by the alerts and the weekly / monthly reports
LATEST_FULL_WEEK_START = pd.Timestamp("2026-11-16")   # Monday
LATEST_FULL_WEEK_END = pd.Timestamp("2026-11-22")     # Sunday


def score_band(x):
    if pd.isna(x):
        return "No score"
    if x < 40:
        return "0-39"
    if x < 60:
        return "40-59"
    if x < 80:
        return "60-79"
    return "80-100"


def exp_band(y):
    if pd.isna(y):
        return "Not stated"
    if y < 1:
        return "0-1 yrs"
    if y < 3:
        return "1-3 yrs"
    if y < 6:
        return "3-6 yrs"
    return "6+ yrs"
