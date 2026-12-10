"""Run every query in sql/analysis/ against data/ti_capex.db and save the results as CSV.

    python3 src/run_sql.py

Needs load_sec.py and scorecard.py to have run first (they create the tables these queries read).
Output: data/processed/sql_<query name>.csv
"""
import pathlib
import sqlite3

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(name):
    con = sqlite3.connect(ROOT / "data/ti_capex.db")
    df = pd.read_sql((ROOT / "sql/analysis" / f"{name}.sql").read_text(), con)
    con.close()
    return df


def main():
    for f in sorted((ROOT / "sql/analysis").glob("*.sql")):
        df = run(f.stem)
        out = ROOT / "data/processed" / f"sql_{f.stem}.csv"
        df.to_csv(out, index=False)
        print(f"{f.name}: {len(df)} rows -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
