"""The SQL analysis layer must agree with the Python scorecard and with TI's own reported numbers.

    python3 src/run_sql.py && python3 -m pytest -q tests/test_sql.py
"""
import pathlib
import sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import run_sql  # noqa: E402


def test_sql_scorecard_matches_python_scorecard():
    sql = run_sql.run("02_scorecard").set_index(["metric", "target_year"]).sort_index()
    py = pd.read_csv(ROOT / "data/processed/guidance_scorecard.csv").set_index(["metric", "target_year"]).sort_index()
    for col in ["first_low", "first_high", "last_low", "last_high", "times_guided", "actual",
                "actual_vs_first_mid_pct", "actual_vs_last_mid_pct"]:
        pd.testing.assert_series_equal(sql[col].astype(float), py[col].astype(float), check_names=False, atol=0.001)


def test_guidance_timeline_hits_match_python():
    sql = run_sql.run("01_guidance_vs_actual")
    py = pd.read_csv(ROOT / "data/processed/guidance_timeline.csv").sort_values(["metric", "target_year", "call_date"])
    graded = sql.hit.notna()
    assert list(sql[graded].hit == "yes") == list(py[py.in_range.notna()].in_range.astype(str) == "True")


def test_ttm_capex_matches_ti_10q():
    q = run_sql.run("04_ti_quarterly_trends").set_index("period_end")
    assert q.loc["2026-09-30", "capex_ttm"] == pytest.approx(2578, abs=1)    # TI 10-Q, 12 months to Sep 2026
    assert q.loc["2026-09-30", "ocf_ttm"] == pytest.approx(9896, abs=1)
    assert q.loc["2025-12-31", "capex_since_2021"] == pytest.approx(19700, abs=1)
    assert q.capex_ttm.iloc[:3].isna().all()                                 # no partial rolling windows


def test_peer_ranking():
    p = run_sql.run("03_peer_benchmark")
    top = p[p.capex_intensity_rank == 1].set_index("fiscal_year").ticker
    assert (top.loc[2023:2025] == "TXN").all()
    assert p.groupby("fiscal_year").ticker.count().eq(5).all()
