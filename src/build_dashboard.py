"""Builds dashboard/index.html: one self-contained page (data and fonts are embedded, no internet needed).

Run:  python src/build_dashboard.py
"""
import base64
import json
import re

import numpy as np
import pandas as pd

from config import EXPORT_DATE, OUT, ROOT, SCORE_BANDS, SOURCES
from kpis import load

TEMPLATE = ROOT / "src" / "dashboard_template.html"


def iso(v):
    return None if pd.isna(v) else pd.Timestamp(v).strftime("%Y-%m-%d")


def num(v):
    return None if pd.isna(v) else (int(v) if float(v).is_integer() else float(v))


def body_of(path):
    t = path.read_text()
    return re.search(r"<body>(.*)</body>", t, re.S).group(1)


def build(path=ROOT / "dashboard" / "index.html"):
    apps, jobs = load()
    cols = ["job_code", "department", "source", "experience_band", "score", "score_band", "applied", "screened",
            "interview", "offer", "decision", "final", "screen_result", "resolved", "hired", "declined", "days_to_hire"]
    rows = []
    for _, r in apps.iterrows():
        rows.append([r.job_code, r.department, r.source, r.experience_band, num(r.ai_score), r.score_band,
                     iso(r.applied_on), iso(r.screened_on), iso(r.interview_on), iso(r.offer_on), iso(r.decision_on),
                     r.final_status, r.screen_result, int(r.resolved), int(r.hired), int(r.offer_declined), num(r.days_to_hire)])
    alerts = pd.read_csv(OUT / "alerts.csv")
    ov = pd.read_csv(OUT / "audit_overall.csv")
    seg = pd.read_csv(OUT / "audit_segments.csv")
    seg = seg.sort_values(["dimension", "auc"], ascending=[True, False])
    seg["segment"] = seg["segment"].astype(str)
    rep = OUT / "reports"
    weekly = next(rep.glob("weekly_*.html"))
    monthly = next(rep.glob("monthly_*.html"))
    payload = dict(
        cols=cols, rows=rows, export_date=EXPORT_DATE.strftime("%Y-%m-%d"),
        departments=sorted(apps["department"].unique().tolist()), sources=SOURCES, bands=SCORE_BANDS,
        jobs=[dict(job_code=j.job_code, title=j.title, department=j.department, status=j.status, openings=int(j.openings))
              for _, j in jobs.iterrows()],
        alerts=alerts[["alert_id", "type", "severity", "subject", "plain_text", "check"]].to_dict("records"),
        audit=dict(overall=json.loads(ov.to_json(orient="records")), segments=json.loads(seg.to_json(orient="records"))),
        reports=dict(weekly=body_of(weekly), monthly=body_of(monthly)),
    )
    html = TEMPLATE.read_text()
    f1 = base64.b64encode((ROOT / "fonts" / "BigShouldersDisplay.woff2").read_bytes()).decode()
    f2 = base64.b64encode((ROOT / "fonts" / "SchibstedGrotesk.woff2").read_bytes()).decode()
    data = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    html = html.replace("__FONT_DISPLAY__", f1).replace("__FONT_BODY__", f2).replace("__PAYLOAD__", data)
    path.parent.mkdir(exist_ok=True)
    path.write_text(html)
    return path


if __name__ == "__main__":
    p = build()
    print(p, round(p.stat().st_size / 1024), "KB")
