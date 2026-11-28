"""Static charts (PNG) for slides or emails, drawn with matplotlib."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from config import OUT
from kpis import load, weekly

GREEN, RED, GREY, YELLOW = "#3f6b55", "#b8322a", "#a9bfa8", "#f4d03f"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
                     "axes.titleweight": "bold", "figure.dpi": 150})


def save(fig, name):
    d = OUT / "charts"
    d.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(d / name)
    plt.close(fig)


def main():
    apps, _ = load()

    # how long hires took: the whole spread, not just the median
    h = apps.loc[apps["hired"] == 1, "days_to_hire"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.hist(h, bins=np.arange(5, h.max() + 3, 2), color=GREEN, edgecolor="white")
    ax.axvline(h.median(), color=YELLOW, lw=3)
    ax.text(h.median() + 0.5, ax.get_ylim()[1] * 0.92, f"median {h.median():.1f} days", fontsize=9)
    ax.set_xlabel("Days from application to accepted offer")
    ax.set_ylabel("Hires")
    ax.set_title("How long the 54 hires took")
    save(fig, "time_to_hire_distribution.png")

    # AI score for people who passed screening and people who did not
    scored = apps[apps["screen_result"].isin(["Passed", "Rejected"]) & apps["ai_score"].notna()]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    bins = np.arange(0, 101, 5)
    ax.hist(scored.loc[scored["screen_result"] == "Rejected", "ai_score"], bins=bins, color=GREY, alpha=0.9, density=True, label="Did not pass")
    ax.hist(scored.loc[scored["screen_result"] == "Passed", "ai_score"], bins=bins, color=RED, alpha=0.55, density=True, label="Passed screening")
    ax.set_xlabel("AI screening score")
    ax.set_ylabel("Share of group")
    ax.set_title("Passers score higher, but the groups overlap")
    ax.legend(frameon=False)
    save(fig, "score_distribution_by_outcome.png")

    # applicants per week, complete weeks only
    w = weekly(apps)
    w = w[w["week"] + np.timedelta64(6, "D") <= np.datetime64("2026-11-27")]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ax.plot(w["week"], w["applicants"], color="#1d2b24", lw=2)
    ax.bar(w["week"], w["hires"], width=4, color=RED)
    ax.set_ylabel("People per week")
    ax.set_title("Applicants (line) and people hired (bars)")
    fig.autofmt_xdate()
    save(fig, "weekly_applicants_and_hires.png")
    print(sorted(p.name for p in (OUT / "charts").iterdir()))


if __name__ == "__main__":
    main()
