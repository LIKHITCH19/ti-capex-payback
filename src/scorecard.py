"""Guidance vs actual scorecard: how close did TI land to what it told investors?

    python3 src/scorecard.py

Inputs : data/processed/ti_guidance.csv, data/ti_capex.db (from load_sec.py)
Output : data/processed/guidance_scorecard.csv  one row per metric and year
         data/processed/guidance_timeline.csv   every guided range with the actual next to it
"""
import pathlib
import sqlite3

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
P = ROOT / "data/processed"

# CHIPS Act incentive proceeds (direct funding plus investment tax credit payments), USD millions.
# Not tagged in SEC XBRL, so taken from TI's free cash flow reconciliations
# (see data/reference/ti_published_figures.csv):
# FY2024 0 (TI's 2024 free cash flow equals OCF minus capex), FY2025 335 (trailing 12 months
# to Sep 2025, with nothing in Q4 2025), 2026 Q1 555 + Q2 549 + Q3 0.
CHIPS = {2023: 0, 2024: 0, 2025: 335, 2026: 1104}


def actuals(con):
    a = pd.read_sql("SELECT * FROM v_annual WHERE ticker='TXN' AND fiscal_year BETWEEN 2023 AND 2025", con)
    q = pd.read_sql("SELECT * FROM v_ti_quarterly WHERE period_end BETWEEN '2026-01-01' AND '2026-12-31'", con)
    rows = []
    for _, r in a.iterrows():
        fy = int(r.fiscal_year)
        fcf = r.operating_cash_flow - r.capex + CHIPS[fy]
        rows += [(fy, "capex", r.capex / 1000, "full year"),
                 (fy, "depreciation", r.depreciation / 1000, "full year"),
                 (fy, "fcf_per_share", fcf / r.diluted_shares, "full year")]
    n = len(q)
    status = "full year" if n == 4 else f"{n} quarters reported"
    shares_2026 = 921.0  # Q3 2026 diluted shares, TI Q3 2026 release
    fcf26 = q.operating_cash_flow.sum() - q.capex.sum() + CHIPS[2026]
    rows += [(2026, "capex", q.capex.sum() / 1000, status),
             (2026, "depreciation", q.depreciation.sum() / 1000, status),
             (2026, "fcf_per_share", fcf26 / shares_2026, status)]
    return pd.DataFrame(rows, columns=["target_year", "metric", "actual", "actual_status"])


def main():
    con = sqlite3.connect(ROOT / "data/ti_capex.db")
    g = pd.read_csv(P / "ti_guidance.csv").sort_values("call_date")
    g.to_sql("ti_guidance", con, if_exists="replace", index=False)
    act = actuals(con)
    act.to_sql("ti_actuals", con, if_exists="replace", index=False)

    tl = g.merge(act, on=["metric", "target_year"], how="left")
    tl["mid"] = (tl.low + tl.high) / 2
    tl["actual_vs_mid_pct"] = (100 * (tl.actual / tl.mid - 1)).round(1)
    # A range is hit if the actual lands inside it. A single number ("about $5 billion") is hit
    # if the actual is within 5% of it.
    point = tl.low == tl.high
    tl["in_range"] = (((tl.actual >= tl.low) & (tl.actual <= tl.high) & ~point)
                      | (point & ((tl.actual / tl.mid - 1).abs() <= 0.05))).astype(object)
    full = tl.actual_status == "full year"
    tl.loc[~full, ["actual_vs_mid_pct", "in_range"]] = None  # not graded until the year is complete
    tl.to_csv(P / "guidance_timeline.csv", index=False)

    out = []
    for (m, y), grp in tl.groupby(["metric", "target_year"]):
        f, l = grp.iloc[0], grp.iloc[-1]
        out.append({
            "metric": m, "target_year": y,
            "first_guide_date": f.call_date, "first_low": f.low, "first_high": f.high,
            "last_guide_date": l.call_date, "last_low": l.low, "last_high": l.high,
            "times_guided": len(grp), "actual": round(f.actual, 3), "actual_status": f.actual_status,
            "actual_vs_first_mid_pct": f.actual_vs_mid_pct, "actual_vs_last_mid_pct": l.actual_vs_mid_pct,
            "in_last_range": l.in_range,
        })
    sc = pd.DataFrame(out)
    sc.to_csv(P / "guidance_scorecard.csv", index=False)
    sc.to_sql("guidance_scorecard", con, if_exists="replace", index=False)
    con.close()
    print(sc.drop(columns=["first_guide_date", "last_guide_date"]).to_string(index=False))


if __name__ == "__main__":
    main()
