"""Write tableau/dashboard_data.csv: one long table that feeds all four Tableau charts.

Columns: chart, x, series, value, low, high
  chart 1 "Capex vs depreciation"   x=year, series=Capex/Depreciation, value=USD billions
  chart 2 "FCF margin"              x=year, series=period, value=FCF margin (% of revenue)
  chart 3 "2026 capex guide"        x=call month, series=guide, low/high/value(mid) USD billions
  chart 4 "Peer capex intensity"    x=fiscal year, series=ticker, value=capex % of revenue
"""
import csv
from pathlib import Path

TAB = Path(__file__).resolve().parents[1] / "tableau"


def rows():
    for r in csv.DictReader(open(TAB / "ti_capex_depreciation_long.csv")):
        yield ["Capex vs depreciation", r["year"], r["measure"], r["usd_billions"], "", ""]
    for r in csv.DictReader(open(TAB / "ti_history.csv")):
        yield ["FCF margin", r["year"], r["period"], round(float(r["fcf_margin"]) * 100, 1), "", ""]
    for r in csv.DictReader(open(TAB / "capex_2026_guidance.csv")):
        yield ["2026 capex guide", r["call"], "Guide range", r["mid"], r["low"], r["high"]]
    for r in csv.DictReader(open(TAB / "peer_ratios.csv")):
        yield ["Peer capex intensity", r["fiscal_year"], r["ticker"], r["capex_pct_revenue"], "", ""]


def main():
    out = TAB / "dashboard_data.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["chart", "x", "series", "value", "low", "high"])
        n = 0
        for r in rows():
            w.writerow(r)
            n += 1
    print(f"saved {out} ({n} rows)")


if __name__ == "__main__":
    main()
