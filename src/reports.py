"""Weekly and monthly leadership reports, written from the data.

The words are generated from the numbers, so a sentence can never disagree with the table under it.
Each report is saved as Markdown and as a printable HTML page.

Run:  python src/reports.py
"""
import html

import numpy as np
import pandas as pd

from alerts import run as run_alerts
from config import EXPORT_DATE, LATEST_FULL_WEEK_END, LATEST_FULL_WEEK_START, OUT
from kpis import load, pct

REPORT_DIR = OUT / "reports"


# helpers
def n_of(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def change_words(now, before, label="the period before"):
    if before in (0, None) or pd.isna(before):
        return "no earlier figure to compare with"
    d = (now - before) / before
    if abs(d) < 0.03:
        return f"about the same as {label}"
    word = "up" if d > 0 else "down"
    return f"{word} {abs(d):.0%} on {label} ({before:,.0f})"


def flows(apps, start, end):
    """Counts of things that happened inside [start, end] (end inclusive)."""
    end_ex = end + pd.Timedelta(days=1)
    inside = lambda c: apps[c].ge(start) & apps[c].lt(end_ex)           # noqa: E731
    hired = apps[(apps["hired"] == 1) & inside("decision_on")]
    declined = apps[(apps["offer_declined"] == 1) & inside("decision_on")]
    return dict(
        applicants=int(inside("applied_on").sum()),
        screened=int(inside("screened_on").sum()),
        interviews=int(inside("interview_on").sum()),
        offers=int(inside("offer_on").sum()),
        hires=len(hired),
        declined=len(declined),
        median_days=float(hired["days_to_hire"].median()) if len(hired) else np.nan,
        acceptance=pct(len(hired), len(hired) + len(declined)),
    )


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


def html_table(df):
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(r[c]))}</td>" for c in df.columns) + "</tr>"
                   for _, r in df.iterrows())
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


CSS = """
:root{--ink:#26231f;--paper:#fbfaf6;--line:#cfc9bb;--hi:#f2d44b}
*{box-sizing:border-box}
body{font-family:Charter,'Iowan Old Style','Palatino Linotype',Georgia,serif;color:var(--ink);background:var(--paper);
 max-width:46rem;margin:2.5rem auto;padding:0 1.25rem;line-height:1.55;font-size:1.02rem}
h1{font-size:1.75rem;margin:0 0 .2rem;line-height:1.2}
h2{font-size:1.15rem;margin:1.8rem 0 .4rem;padding-bottom:.2rem;border-bottom:2px solid var(--ink)}
.sub{color:#5d574c;margin:0 0 1.2rem}
.lede{font-size:1.12rem}
mark{background:linear-gradient(transparent 55%,var(--hi) 55%);color:inherit;padding:0 .1em}
table{border-collapse:collapse;width:100%;margin:.6rem 0 1rem;font-size:.92rem}
th,td{text-align:left;padding:.35rem .5rem;border-bottom:1px solid var(--line)}
th{border-bottom:2px solid var(--ink)}
ul{padding-left:1.2rem}li{margin:.25rem 0}
.note{border-left:4px solid var(--hi);padding:.2rem .8rem;background:#fff;margin:.8rem 0}
@media print{body{margin:0;max-width:none;font-size:10.5pt}h2{break-after:avoid}table{break-inside:avoid}}
"""


def render(blocks, path_stem):
    md, ht = [], []
    for kind, *rest in blocks:
        if kind == "h1":
            md.append(f"# {rest[0]}\n")
            ht.append(f"<h1>{html.escape(rest[0])}</h1>")
        elif kind == "sub":
            md.append(f"_{rest[0]}_\n")
            ht.append(f'<p class="sub">{html.escape(rest[0])}</p>')
        elif kind == "h2":
            md.append(f"## {rest[0]}\n")
            ht.append(f"<h2>{html.escape(rest[0])}</h2>")
        elif kind == "lede":
            md.append(rest[0] + "\n")
            ht.append(f'<p class="lede">{html.escape(rest[0])}</p>')
        elif kind == "p":
            md.append(rest[0] + "\n")
            ht.append(f"<p>{html.escape(rest[0])}</p>")
        elif kind == "note":
            md.append(f"> {rest[0]}\n")
            ht.append(f'<p class="note">{html.escape(rest[0])}</p>')
        elif kind == "ul":
            md.append("\n".join(f"- {x}" for x in rest[0]) + "\n")
            ht.append("<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in rest[0]) + "</ul>")
        elif kind == "table":
            md.append(md_table(rest[0]) + "\n")
            ht.append(html_table(rest[0]))
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / f"{path_stem}.md").write_text("\n".join(md))
    page = f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>" \
           f"<title>{html.escape(path_stem)}</title><style>{CSS}</style></head><body>{''.join(ht)}</body></html>"
    (REPORT_DIR / f"{path_stem}.html").write_text(page)


def watch_lines(alerts):
    if alerts.empty:
        return ["Nothing unusual this period."]
    return [f"{r.plain_text} Next step: {r.check}" for _, r in alerts.iterrows()]


# weekly
def weekly_report(apps, jobs, alerts):
    s, e = LATEST_FULL_WEEK_START, LATEST_FULL_WEEK_END
    ps, pe = s - pd.Timedelta(days=7), e - pd.Timedelta(days=7)
    cur, prev = flows(apps, s, e), flows(apps, ps, pe)
    wk = apps[(apps["applied_on"] >= s) & (apps["applied_on"] <= e + pd.Timedelta(days=1) - pd.Timedelta(seconds=1))]
    top_jobs = wk.groupby(["job_code", "title"]).size().sort_values(ascending=False).head(3)
    top_src = wk["source"].value_counts()
    open_jobs = int((jobs["status"] == "Open").sum())

    lede = (f"{cur['applicants']} people applied this week, {change_words(cur['applicants'], prev['applicants'], 'the week before')}. "
            f"{cur['screened']} passed screening, {n_of(cur['interviews'], 'interview')} took place, "
            f"{n_of(cur['offers'], 'offer')} went out and {n_of(cur['hires'], 'candidate')} accepted.")
    table = pd.DataFrame({
        "Measure": ["Applicants", "Passed screening", "Interviews held", "Offers made", "Offers accepted", "Offers declined"],
        "This week": [cur["applicants"], cur["screened"], cur["interviews"], cur["offers"], cur["hires"], cur["declined"]],
        "Week before": [prev["applicants"], prev["screened"], prev["interviews"], prev["offers"], prev["hires"], prev["declined"]],
    })
    table["Change"] = [f"{a - b:+d}" for a, b in zip(table["This week"], table["Week before"])]

    blocks = [
        ("h1", "Weekly hiring report"),
        ("sub", f"Week of {s:%d %b} to {e:%d %b %Y}. Data pulled {EXPORT_DATE:%d %b %Y}. Simulated data."),
        ("lede", lede),
        ("h2", "The week in numbers"),
        ("table", table),
        ("p", (f"{open_jobs} jobs are open. {n_of(cur['hires'], 'person')} accepted this week; "
               f"time to hire for them had a median of {cur['median_days']:.0f} days.") if cur["hires"]
              else f"{open_jobs} jobs are open. Nobody accepted an offer this week."),
        ("h2", "Where the interest was"),
        ("ul", [f"{t} ({c}): {n} applicants" for (c, t), n in top_jobs.items()] +
               [f"Most applicants came from {top_src.index[0]} ({top_src.iloc[0]} of {len(wk)})."]),
        ("h2", "Needs attention"),
        ("ul", watch_lines(alerts)),
        ("h2", "How to read this"),
        ("note", "One week is a small sample. Hires and offers swing a lot from week to week, so use the monthly report for trends."),
    ]
    render(blocks, f"weekly_{s:%Y-%m-%d}_to_{e:%Y-%m-%d}")
    return lede


# monthly
def monthly_report(apps, jobs, alerts, month_start="2026-10-01"):
    ms = pd.Timestamp(month_start)
    me = (ms + pd.offsets.MonthEnd(0))
    pms = ms - pd.offsets.MonthBegin(1)
    pme = ms - pd.Timedelta(days=1)
    cur, prev = flows(apps, ms, me), flows(apps, pms, pme)

    dept = []
    inside = apps[(apps["applied_on"] >= ms) & (apps["applied_on"] <= me)]
    hires_in = apps[(apps["hired"] == 1) & (apps["decision_on"] >= ms) & (apps["decision_on"] <= me)]
    for d, g in inside.groupby("department"):
        h = hires_in[hires_in["department"] == d]
        dept.append({"Department": d, "Applicants": len(g), "Hires": len(h),
                     "Median days to hire": f"{h['days_to_hire'].median():.0f}" if len(h) else "-"})
    dept = pd.DataFrame(dept).sort_values("Applicants", ascending=False)

    src = inside["source"].value_counts()
    src_h = hires_in["source"].value_counts()
    src_tbl = pd.DataFrame({"Source": src.index, "Applicants": src.values,
                            "Share of applicants": [f"{v / len(inside):.0%}" for v in src.values],
                            "Hires": [int(src_h.get(s_, 0)) for s_ in src.index]})

    lede = (f"{cur['applicants']:,} people applied in {ms:%B}, {change_words(cur['applicants'], prev['applicants'], pms.strftime('%B'))}. "
            f"{cur['hires']} accepted offers (median {cur['median_days']:.0f} days from application to acceptance), "
            f"and {cur['acceptance']:.0%} of the offers decided this month were accepted.")
    table = pd.DataFrame({
        "Measure": ["Applicants", "Passed screening", "Interviews held", "Offers made", "Offers accepted", "Offers declined",
                    "Median days to hire", "Offer acceptance"],
        ms.strftime("%B"): [cur["applicants"], cur["screened"], cur["interviews"], cur["offers"], cur["hires"], cur["declined"],
                            f"{cur['median_days']:.0f}", f"{cur['acceptance']:.0%}"],
        pms.strftime("%B"): [prev["applicants"], prev["screened"], prev["interviews"], prev["offers"], prev["hires"], prev["declined"],
                             f"{prev['median_days']:.0f}", f"{prev['acceptance']:.0%}"],
    })
    blocks = [
        ("h1", f"Monthly hiring report: {ms:%B %Y}"),
        ("sub", f"Compared with {pms:%B}. Data pulled {EXPORT_DATE:%d %b %Y}. Simulated data."),
        ("lede", lede),
        ("h2", "The month in numbers"),
        ("table", table),
        ("h2", "By department"),
        ("table", dept),
        ("h2", "Where applicants came from"),
        ("table", src_tbl),
        ("h2", "Needs attention"),
        ("ul", watch_lines(alerts)),
        ("h2", "How to read this"),
        ("ul", ["Time to hire counts days from application to the day the offer was accepted, for people who accepted in the month.",
                "Offer acceptance is accepted offers divided by accepted plus declined. Offers still open are left out.",
                "Applicants are counted in the month they applied; everything else in the month it happened."]),
    ]
    render(blocks, f"monthly_{ms:%Y-%m}")
    return lede


def main():
    apps, jobs = load()
    alerts = run_alerts(apps)
    print(weekly_report(apps, jobs, alerts))
    print(monthly_report(apps, jobs, alerts))
    print(sorted(p.name for p in REPORT_DIR.iterdir()))


if __name__ == "__main__":
    main()
