"""Data quality checks. Every check must pass before any number is used.

    python3 -m pytest -q tests/test_data_quality.py
"""
import pathlib
import sqlite3

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANNUAL = pd.read_csv(ROOT / "data/processed/sec_annual.csv")
QUARTERLY = pd.read_csv(ROOT / "data/processed/sec_quarterly_ti.csv")
PUBLISHED = pd.read_csv(ROOT / "data/reference/ti_published_figures.csv")
CORE = ["revenue", "capex", "depreciation", "operating_cash_flow"]
TICKERS = ["TXN", "ADI", "MCHP", "NXPI", "ON"]


def annual(ticker, metric, fy):
    s = ANNUAL[(ANNUAL.ticker == ticker) & (ANNUAL.metric == metric) & (ANNUAL.fiscal_year == fy)]
    assert len(s) == 1, f"{ticker} {metric} FY{fy}: expected 1 row, found {len(s)}"
    return s.value.iloc[0] / 1e6


def quarter(metric, end):
    s = QUARTERLY[(QUARTERLY.metric == metric) & (QUARTERLY.period_end == end)]
    assert len(s) == 1, f"TI {metric} {end}: expected 1 row, found {len(s)}"
    return s.value.iloc[0] / 1e6


QEND = {"Q1": "03-31", "Q2": "06-30", "Q3": "09-30", "Q4": "12-31"}


@pytest.mark.parametrize("row", PUBLISHED[PUBLISHED.metric.isin(["capex", "operating_cash_flow"]) & ~PUBLISHED.period.str.startswith("TTM")].to_dict("records"),
                         ids=lambda r: f"{r['period']}-{r['metric']}")
def test_sec_ties_to_ti_published_figures(row):
    """SEC XBRL values match the numbers TI printed in its own releases (within $1M)."""
    p = row["period"]
    got = annual("TXN", row["metric"], int(p[2:])) if p.startswith("FY") else quarter(
        row["metric"], f"{p[:4]}-{QEND[p[4:]]}")
    assert abs(got - row["value_musd"]) <= 1, f"{p} {row['metric']}: SEC {got} vs TI {row['value_musd']}"


@pytest.mark.parametrize("fy", [2023, 2024, 2025])
@pytest.mark.parametrize("metric", ["capex", "revenue", "operating_cash_flow", "depreciation"])
def test_ti_quarters_sum_to_year(metric, fy):
    total = sum(quarter(metric, f"{fy}-{q}") for q in QEND.values())
    assert abs(total - annual("TXN", metric, fy)) <= 2


@pytest.mark.parametrize("ticker", TICKERS)
def test_no_gaps_in_core_metrics(ticker):
    for metric in CORE:
        years = set(ANNUAL[(ANNUAL.ticker == ticker) & (ANNUAL.metric == metric)].fiscal_year)
        missing = set(range(2019, 2026)) - years
        assert not missing, f"{ticker} {metric} missing FY {sorted(missing)}"


@pytest.mark.parametrize("ticker", TICKERS)
def test_gross_profit_equals_revenue_minus_cost(ticker):
    for fy in range(2019, 2026):
        gp = ANNUAL[(ANNUAL.ticker == ticker) & (ANNUAL.metric == "gross_profit") & (ANNUAL.fiscal_year == fy)]
        cr = ANNUAL[(ANNUAL.ticker == ticker) & (ANNUAL.metric == "cost_of_revenue") & (ANNUAL.fiscal_year == fy)]
        if len(gp) and len(cr):
            assert abs(annual(ticker, "revenue", fy) - cr.value.iloc[0] / 1e6 - gp.value.iloc[0] / 1e6) <= 2


def test_values_positive_and_plausible():
    core = ANNUAL[ANNUAL.metric.isin(CORE + ["gross_profit"]) & (ANNUAL.fiscal_year >= 2019)]
    assert (core.value > 0).all()
    ratio = core[core.metric == "capex"].set_index(["ticker", "fiscal_year"]).value / \
        core[core.metric == "revenue"].set_index(["ticker", "fiscal_year"]).value
    assert ratio.dropna().between(0, 0.5).all(), "capex above 50% of revenue looks like a unit error"


def test_one_row_per_key():
    assert not ANNUAL.duplicated(["ticker", "metric", "fiscal_year"]).any()
    assert not QUARTERLY.duplicated(["metric", "period_end"]).any()


def test_sqlite_views_match_csv():
    con = sqlite3.connect(ROOT / "data/ti_capex.db")
    v = pd.read_sql("SELECT capex FROM v_annual WHERE ticker='TXN' AND fiscal_year=2025", con)
    assert abs(v.capex.iloc[0] - annual("TXN", "capex", 2025)) < 0.01


def test_ttm_free_cash_flow_rebuilds_ti_number():
    """OCF minus capex plus CHIPS proceeds, trailing 12 months to Sep 2026, equals TI's $8,422M."""
    ends = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
    ocf = sum(quarter("operating_cash_flow", e) for e in ends)
    capex = sum(quarter("capex", e) for e in ends)
    pub = PUBLISHED.set_index(["period", "metric"]).value_musd
    assert abs(ocf - pub[("TTM2026Q3", "operating_cash_flow")]) <= 1
    assert abs(ocf - capex + pub[("TTM2026Q3", "chips_proceeds")] - pub[("TTM2026Q3", "free_cash_flow")]) <= 1


def test_guidance_table_quotes_are_short_and_complete():
    g = pd.read_csv(ROOT / "data/processed/ti_guidance.csv")
    assert g.quote.str.split().str.len().max() <= 31
    assert g[["call", "metric", "target_year", "low", "high", "quote"]].notna().all().all()
    assert (g.low <= g.high).all()
