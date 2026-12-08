"""Load SEC XBRL company facts for TI and four analog peers into tidy tables and SQLite.

    python3 src/load_sec.py

Input : data/raw/sec/companyfacts_<TICKER>.json  (from get_data.sh, SEC company facts API)
Output: data/processed/sec_annual.csv     one row per company, fiscal year, metric
        data/processed/sec_quarterly.csv  TI only, quarterly values (10-Q and 10-K)
        data/ti_capex.db                  SQLite with both tables (git-ignored, rebuilt any time)

Rules
- Annual values come from 10-K filings, duration facts of 350 to 380 days.
- If a value was restated, the most recently filed number wins.
- Fiscal year = calendar year of the period end. TI, NXP and ON end in December,
  ADI ends around early November, Microchip ends in March (its FY2026 ends March 2026).
- Each metric tries a list of XBRL tags in order and keeps the first that has data for that year.
"""
import json
import pathlib
import sqlite3
from datetime import date

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/sec"
OUT = ROOT / "data/processed"
DB = ROOT / "data/ti_capex.db"

COMPANIES = {"TXN": "Texas Instruments", "ADI": "Analog Devices", "MCHP": "Microchip Technology",
             "NXPI": "NXP Semiconductors", "ON": "onsemi"}

METRICS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"],
    "cost_of_revenue": ["CostOfGoodsAndServicesSold", "CostOfRevenue"],
    "gross_profit": ["GrossProfit"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "depreciation": ["Depreciation", "DepreciationDepletionAndAmortization"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "diluted_shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
}
INSTANT = {"ppe_net": ["PropertyPlantAndEquipmentNet"]}


def days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def facts_for(gaap, tag):
    if tag not in gaap:
        return []
    units = gaap[tag]["units"]
    return units.get("USD") or units.get("shares") or []


def annual_rows(ticker, gaap):
    rows = []
    for metric, tags in {**METRICS, **INSTANT}.items():
        found = {}
        for tag in tags:
            for f in facts_for(gaap, tag):
                if f["form"] not in ("10-K", "10-K/A"):
                    continue
                if metric in INSTANT:
                    if "start" in f:
                        continue
                elif "start" not in f or not 350 <= days(f["start"], f["end"]) <= 380:
                    continue
                fy = int(f["end"][:4])
                key = fy
                if key in found and found[key]["tag"] != tag:
                    continue  # an earlier tag in the list already covers this year
                if key not in found or f["filed"] > found[key]["filed"]:
                    found[key] = {"ticker": ticker, "fiscal_year": fy, "period_end": f["end"],
                                  "metric": metric, "value": f["val"], "tag": tag,
                                  "accession": f["accn"], "filed": f["filed"]}
        rows.extend(found.values())
    return rows


def ti_quarterly(gaap):
    """Three-month values for TI. Q4 is derived as full year minus the first nine months."""
    rows = []
    for metric in ("revenue", "gross_profit", "capex", "depreciation", "operating_cash_flow"):
        tag = METRICS[metric][0]
        best = {}
        for f in facts_for(gaap, tag):
            if "start" not in f:
                continue
            d = days(f["start"], f["end"])
            k = (f["start"], f["end"])
            if k not in best or f["filed"] > best[k]["filed"]:
                best[k] = {**f, "dur": d}
        q = {k: v for k, v in best.items() if 80 <= v["dur"] <= 100}
        ytd = {k: v for k, v in best.items() if 170 <= v["dur"] <= 380}
        # Cash flow lines are reported year-to-date only: difference the YTD values.
        by_start = {}
        for (s, e), v in ytd.items():
            by_start.setdefault(s, []).append((e, v["val"]))
        for s, lst in by_start.items():
            lst.sort()
            prev_end, prev_val = None, 0
            first_q = [v for (qs, qe), v in q.items() if qs == s]
            if first_q:
                prev_end, prev_val = first_q[0]["end"], first_q[0]["val"]
            for e, val in lst:
                if prev_end and e > prev_end:
                    q.setdefault(("derived", e), {"end": e, "val": val - prev_val})
                prev_end, prev_val = e, val
        for k, v in q.items():
            rows.append({"ticker": "TXN", "period_end": v["end"], "metric": metric, "value": v["val"]})
    df = pd.DataFrame(rows).drop_duplicates(["period_end", "metric"]).sort_values(["metric", "period_end"])
    return df


def rebuild_db_from_csv():
    """No raw SEC files (for example on GitHub Actions): rebuild SQLite from the committed CSVs."""
    df = pd.read_csv(OUT / "sec_annual.csv")
    ti_q = pd.read_csv(OUT / "sec_quarterly_ti.csv")
    return df, ti_q


def write_db(df, ti_q):
    con = sqlite3.connect(DB)
    df.to_sql("sec_annual", con, if_exists="replace", index=False)
    ti_q.to_sql("sec_quarterly_ti", con, if_exists="replace", index=False)
    for f in sorted((ROOT / "sql").glob("*.sql")):
        con.executescript(f.read_text())
    con.close()


def main():
    if not list(RAW.glob("companyfacts_*.json")):
        df, ti_q = rebuild_db_from_csv()
        write_db(df, ti_q)
        print(f"raw SEC files not found: rebuilt {DB.name} from data/processed CSVs ({len(df)} annual rows)")
        return
    annual = []
    ti_q = None
    for t in COMPANIES:
        gaap = json.loads((RAW / f"companyfacts_{t}.json").read_text())["facts"]["us-gaap"]
        annual.extend(annual_rows(t, gaap))
        if t == "TXN":
            ti_q = ti_quarterly(gaap)
    df = pd.DataFrame(annual).sort_values(["ticker", "metric", "fiscal_year"])
    df["company"] = df["ticker"].map(COMPANIES)
    df = df[df.fiscal_year >= 2015]
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "sec_annual.csv", index=False)
    ti_q = ti_q[ti_q.period_end >= "2019-01-01"]
    ti_q.to_csv(OUT / "sec_quarterly_ti.csv", index=False)

    write_db(df, ti_q)
    print(f"sec_annual: {len(df)} rows, {df.ticker.nunique()} companies, "
          f"FY{df.fiscal_year.min()} to FY{df.fiscal_year.max()}")
    print(f"sec_quarterly_ti: {len(ti_q)} rows")


if __name__ == "__main__":
    main()
