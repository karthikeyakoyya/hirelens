"""Checks that the cleaning, the SQL pack, the audit, the alerts and the workbook all agree with each other."""
import numpy as np
import pandas as pd
import pytest

import alerts as alerts_mod
import clean as clean_mod
import kpis
import screening_audit as audit
from config import OUT, ROOT
from load_db import build as build_db


@pytest.fixture(scope="module")
def cleaned():
    return clean_mod.clean()


@pytest.fixture(scope="module")
def data():
    return kpis.load()


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    return build_db(tmp_path_factory.mktemp("db") / "t.duckdb")


# ---------------------------------------------------------------- cleaning helpers
def test_dates_four_layouts_read_correctly():
    s = pd.Series(["2026-05-14", "14/05/2026", "14-May-2026", "2026/05/14", "", "garbage"])
    out, bad = clean_mod.parse_dates(s)
    assert list(out.dropna().unique()) == [pd.Timestamp("2026-05-14")]
    assert out.isna().sum() == 2 and bad == 1


def test_score_parsing_handles_percent_decimal_blank_and_typo():
    out, blank, unreadable, oor = clean_mod.parse_score(pd.Series(["87", "87%", "87.0", "", "N/A", "870"]))
    assert list(out.iloc[:3]) == [87, 87, 87]
    assert out.iloc[3:].isna().all()
    assert (blank, unreadable, oor) == (1, 1, 1)


def test_job_code_normalising():
    s = pd.Series(["eng-101", " ENG_101 ", "ENG-101 "])
    assert set(clean_mod.norm_job_code(s)) == {"ENG-101"}


def test_source_labels():
    assert clean_mod.canon_board("Linked In") == "LinkedIn"
    assert clean_mod.canon_board("naukri.com") == "Naukri"
    assert clean_mod.canon_channel("Emp. Referral") == "Employee Referral"
    assert clean_mod.canon_channel("careers site") == "Careers Page"


# ---------------------------------------------------------------- cleaned table
def test_one_row_per_application_and_no_bad_dates(cleaned):
    apps, _, quarantine, _, _ = cleaned
    assert apps["application_id"].is_unique
    assert len(quarantine) == 12
    for a, b in [("applied_on", "screened_on"), ("screened_on", "interview_on"), ("interview_on", "offer_on"), ("offer_on", "decision_on")]:
        both = apps[a].notna() & apps[b].notna()
        assert (apps.loc[both, b] >= apps.loc[both, a]).all()
    assert apps["decision_on"].max() <= kpis.EXPORT_DATE


def test_funnel_is_a_funnel(data):
    f = kpis.funnel(data[0])["applications"].tolist()
    assert all(f[i] >= f[i + 1] for i in range(4))


def test_every_dq_check_has_a_treatment(cleaned):
    dq = cleaned[3]
    assert len(dq) >= 10 and dq["treatment"].str.len().min() > 20
    assert not (dq["status"] == "Fail").any()


def test_hired_always_has_an_offer(data):
    apps = data[0]
    assert (apps.loc[apps["hired"] == 1, "offer_made"] == 1).all()
    assert apps.loc[apps["hired"] == 1, "days_to_hire"].notna().all()


# ---------------------------------------------------------------- SQL agrees with pandas
def test_sql_funnel_matches_pandas(con, data):
    sql = con.execute((ROOT / "sql" / "05_funnel.sql").read_text()).df()
    assert sql["applications"].tolist() == kpis.funnel(data[0])["applications"].tolist()


def test_sql_time_to_hire_matches_pandas(con, data):
    sql = con.execute((ROOT / "sql" / "02_time_to_hire.sql").read_text()).df().set_index("department")
    py = kpis.time_to_hire(data[0], "department").set_index("department")
    assert np.allclose(sql["median_days"].sort_index(), py["median_days"].sort_index())
    assert sql["hires"].sort_index().tolist() == py["hires"].sort_index().tolist()


def test_sql_source_table_matches_pandas(con, data):
    sql = con.execute((ROOT / "sql" / "03_source_of_hire.sql").read_text()).df().set_index("source")
    py = kpis.source_table(data[0]).set_index("source")
    assert sql["hires"].sort_index().tolist() == py["hires"].sort_index().astype(int).tolist()
    assert np.allclose(sql["quality_index"].sort_index().astype(float), py["quality_index"].sort_index().round(2), atol=0.011)


def test_sql_offer_acceptance_matches_pandas(con, data):
    sql = con.execute((ROOT / "sql" / "04_offer_acceptance.sql").read_text()).df().set_index("department")
    py = kpis.offer_acceptance(data[0], "department").set_index("department")
    assert np.allclose(sql["acceptance_rate_pct"].sort_index() / 100, py["acceptance_rate"].sort_index(), atol=0.001, equal_nan=True)


def test_sql_applicants_per_job_total(con, data):
    sql = con.execute((ROOT / "sql" / "01_applicants_per_job.sql").read_text()).df()
    assert sql["applicants"].sum() == len(data[0]) and sql["hires"].sum() == data[0]["hired"].sum()


def test_sql_data_quality_checks_are_clean(con):
    sql = con.execute((ROOT / "sql" / "09_data_quality_checks.sql").read_text()).df().set_index("check_name")["problems"]
    must_be_zero = [c for c in sql.index if "Unknown" not in c and "No score" not in c]
    assert (sql[must_be_zero] == 0).all()


# ---------------------------------------------------------------- audit
def test_auc_matches_scikit_learn(data):
    from sklearn.metrics import roc_auc_score
    scored, _ = audit.populations(data[0])
    assert audit.auc(scored["passed"], scored["ai_score"]) == pytest.approx(roc_auc_score(scored["passed"], scored["ai_score"]), abs=1e-9)


def test_score_predicts_passing_and_is_weaker_for_senior_candidates(data):
    ov = audit.overall(data[0])
    assert ov.loc[0, "ci_low"] > 0.6
    seg = audit.segments(data[0], float(ov.loc[0, "auc"]))
    weak = seg[seg["weaker_than_overall"]]["segment"].tolist()
    assert weak == ["6+ yrs"]


def test_pass_rate_rises_with_score_band(data):
    b = audit.bands(data[0])
    assert b["pass_rate"].is_monotonic_increasing


# ---------------------------------------------------------------- watchlist finds what was planted
def test_watchlist_finds_the_planted_patterns(data):
    a = alerts_mod.run(data[0])
    kinds = set(zip(a["type"], a["subject"]))
    assert ("Offer acceptance", "Engineering") in kinds
    assert ("Score drift", "Sales") in kinds
    assert any(t == "Slow stage" and "SAL-302" in s for t, s in kinds)
    assert {"Naukri", "Indeed"} <= {s for t, s in kinds if t == "Source quality"}


def test_watchlist_stays_quiet_where_nothing_changed(data):
    a = alerts_mod.run(data[0])
    assert not ((a["type"] == "Score drift") & (a["subject"] != "Sales")).any()
    assert not ((a["type"] == "Offer acceptance") & (a["subject"] != "Engineering")).any()


# ---------------------------------------------------------------- workbook
def test_workbook_numbers_match_pandas(data):
    from openpyxl import load_workbook
    p = OUT / "HireLens_Workbook.xlsx"
    if not p.exists():
        pytest.skip("workbook not built")
    wb = load_workbook(p, data_only=True)
    h = kpis.headline(*data)
    ws = wb["Leadership"]
    if ws["A5"].value is None:
        pytest.skip("workbook not recalculated yet")
    assert ws["A5"].value == h["applicants"] and ws["E5"].value == h["hires"]
    assert ws["G5"].value == pytest.approx(h["median_days_to_hire"])
    assert ws["I5"].value == pytest.approx(h["offer_acceptance"])
