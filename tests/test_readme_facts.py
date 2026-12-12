"""Every number stated in the README and memo must still come out of the data and the model.

    python3 -m pytest -q tests/test_readme_facts.py
"""
import pathlib
import sqlite3

import pandas as pd
import pytest
from openpyxl import load_workbook

ROOT = pathlib.Path(__file__).resolve().parents[1]
con = sqlite3.connect(ROOT / "data/ti_capex.db")
A = pd.read_sql("SELECT * FROM v_annual WHERE ticker='TXN'", con).set_index("fiscal_year")
PEERS = pd.read_sql("SELECT * FROM v_peer_ratios", con)
SC = pd.read_csv(ROOT / "data/processed/guidance_scorecard.csv").set_index(["metric", "target_year"])
ACC = pd.read_csv(ROOT / "data/processed/extractor_accuracy.csv")
WB = load_workbook(ROOT / "model/ti_capex_model.xlsx", data_only=True)
if WB["Payback"]["B28"].value is None:
    pytest.skip("workbook has no cached values yet", allow_module_level=True)
H, S, V = WB["History"], WB["Scenarios"], WB["Sensitivity"]
SM = {WB["Payback"].cell(r, 1).value: WB["Payback"].cell(r, 2).value for r in range(27, 36)}
README = (ROOT / "README.md").read_text()


def pct(n, d):
    return round(100 * n / d, 1)


def test_cycle_facts():
    assert round(A.loc[2021:2025, "capex"].sum() / 1000, 1) == 19.7
    assert pct(A.loc[2024, "capex"], A.loc[2024, "revenue"]) == 30.8
    other = PEERS[(PEERS.ticker != "TXN") & PEERS.fiscal_year.between(2021, 2025)]
    top = other.sort_values("capex_pct_revenue").iloc[-1]
    assert (top.ticker, top.fiscal_year, top.capex_pct_revenue) == ("ON", 2023, 18.6)
    assert round(A.loc[2022, "depreciation"] / 1000, 1) == 0.9 and round(A.loc[2025, "depreciation"] / 1000, 1) == 1.9
    assert pct(A.loc[2022, "gross_profit"], A.loc[2022, "revenue"]) == 68.8
    assert pct(A.loc[2025, "gross_profit"], A.loc[2025, "revenue"]) == 57.0
    assert round(100 * H["I13"].value, 1) == 7.7 and round(100 * H["M13"].value, 1) == 35.7


def test_guidance_facts():
    assert [SC.loc[("capex", y)].actual_vs_last_mid_pct for y in (2023, 2024, 2025)] == [1.4, -3.6, -9.0]
    assert round(SC.loc[("depreciation", 2025)].actual_vs_first_mid_pct) == -23
    assert ACC[["rows", "correct"]].values.tolist() == [[61, 30], [22, 21], [28, 28]]


def test_model_facts():
    assert round(SM["Free cash flow given up 2021 to 2025, strict view"] / 1000, 1) == 13.8
    assert SM["Payback year, capacity view"] == 2031 and SM["Payback year, strict view"] == "Not by 2035"
    assert round(SM["NPV of gaps 2021 to 2035 at start of 2021, capacity view"] / 1000, 1) == 6.5
    assert round(SM["NPV of gaps 2021 to 2035 at start of 2021, strict view"] / 1000, 1) == -7.9
    assert (V["B8"].value, V["F8"].value) == (2034, 2030)
    calls = (round(H["L7"].value / 1000, 2), round(H["L8"].value / 1000, 2), round(H["L17"].value, 2), round(S["C15"].value / 1000, 2))
    assert calls == (2.20, 2.20, 10.24, 2.96)
    for text in ("$2.20B", "$10.24", "$2.96B", "2031", "$13.8B", "45.3%", "89.5%", "49.2%", "95.5%"):
        assert text in README, text


def test_quarterly_ratio_fact():
    q = pd.read_csv(ROOT / "data/processed/sql_04_ti_quarterly_trends.csv").set_index("period_end")
    assert q.loc["2024-12-31", "capex_to_depreciation_ttm"] == 3.2
    assert q.loc["2026-09-30", "capex_to_depreciation_ttm"] == 1.18


def test_chips_upside_fact():
    sens = {V.cell(r, 1).value: V.cell(r, 2).value for r in range(27, 31)}
    assert sens["Base as modeled"] == 2031 and sens["+ both"] == 2030
