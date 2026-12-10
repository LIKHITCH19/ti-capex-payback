"""The Excel model and the Python engine must agree, and the model must recalculate cleanly.

Run after src/build_model.py and a recalculation (LibreOffice or Excel saves cached values):
    python3 -m pytest -q tests/test_model.py
"""
import pathlib
import sys

import pytest
from openpyxl import load_workbook

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import build_model as bm  # noqa: E402

XLSX = ROOT / "model/ti_capex_model.xlsx"
wb = load_workbook(XLSX, data_only=True)
if wb["Payback"]["B28"].value is None:
    pytest.skip("workbook has no cached values yet: open it in Excel or run a recalculation", allow_module_level=True)


def summary():
    p = wb["Payback"]
    return {p.cell(r, 1).value: p.cell(r, 2).value for r in range(27, 36)}


def test_no_formula_errors():
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith("#")), f"{ws.title}!{c.coordinate} {c.value}"


def test_engine_matches_workbook_base_case():
    a, q, *_ = bm.load()
    g, m, ch = bm.SCEN["Base"]
    pay, npv, fcf = bm.engine(a, q, g, m, ch)
    s = summary()
    assert s["Payback year, capacity view"] == pay
    assert abs(s["NPV of gaps 2021 to 2035 at start of 2021, capacity view"] - npv) < 0.5
    _, npv_strict, _ = bm.engine(a, q, g, m, ch, cap_view=False)
    assert abs(s["NPV of gaps 2021 to 2035 at start of 2021, strict view"] - npv_strict) < 0.5
    assert abs(s["2026E free cash flow per share"] - fcf[2026] / 921) < 0.001


def test_history_ties_to_sec_and_ti():
    h = wb["History"]
    assert h["J7"].value == 4820 and h["K7"].value == 4550      # FY2024 and FY2025 capex
    assert abs(h["K12"].value - 2938) < 0.5                     # TI's reported FY2025 free cash flow
