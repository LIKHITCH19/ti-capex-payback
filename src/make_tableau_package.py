"""Package the Tableau workbook as tableau/ti_capex_dashboard.twbx.

Tableau Public only opens workbooks whose data is an extract, so this script builds a real
Hyper extract of tableau/dashboard_data.csv with Tableau's free Hyper API (pip install
tableauhyperapi) and zips it with the workbook XML and the CSV, the same layout Tableau uses
for a packaged workbook. Run make_dashboard_data.py first.
"""
import csv
import shutil
import tempfile
import zipfile
from pathlib import Path

from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SqlType,
                             TableDefinition, TableName, Telemetry)

import make_tableau_workbook as wb

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "tableau"
HYPER_IN_PKG = "Data/Extracts/dashboard_data.hyper"
CSV_DIR_IN_PKG = "Data/tableau"


def build_hyper(path):
    cols = [TableDefinition.Column(n, SqlType.text() if t == "string" else SqlType.double())
            for n, t, *_r in wb.COLUMNS]
    table = TableDefinition(TableName("Extract", "Extract"), cols)
    rows = []
    for r in csv.DictReader(open(TAB / wb.CSV)):
        row = []
        for n, t, *_r in wb.COLUMNS:
            v = r[n]
            row.append(v if t == "string" else (float(v) if v != "" else None))
        rows.append(row)
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with Connection(hp.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as con:
            con.catalog.create_schema("Extract")
            con.catalog.create_table(table)
            with Inserter(con, table) as ins:
                ins.add_rows(rows)
                ins.execute()
    return len(rows)


def main():
    wb.DATA_DIR = CSV_DIR_IN_PKG
    wb.HYPER_DBNAME = HYPER_IN_PKG
    xml = wb.workbook()
    out = TAB / "ti_capex_dashboard.twbx"
    with tempfile.TemporaryDirectory() as tmp:
        hyper = Path(tmp) / "dashboard_data.hyper"
        n = build_hyper(hyper)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("ti_capex_dashboard.twb", xml)
            z.write(hyper, HYPER_IN_PKG)
            z.write(TAB / wb.CSV, f"{CSV_DIR_IN_PKG}/{wb.CSV}")
    print(f"saved {out} ({n} rows in the extract)")


if __name__ == "__main__":
    main()
