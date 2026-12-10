#!/bin/bash
# Rebuild everything from the raw downloads, in the order the work was done.
# Needs data/raw/sec (get_data.sh) and, for the extractor, data/raw/ti_docs/text plus Ollama.
set -e
python3 src/load_sec.py                 # SEC facts -> CSV + SQLite
python3 -m pytest -q tests/test_data_quality.py -k "not guidance"
# python3 src/extract_guidance.py       # about 30 minutes on a MacBook Air with Ollama running
python3 src/validate_guidance.py        # rule checks on the model output
python3 src/build_guidance_table.py     # hand review labels -> final guidance table
python3 src/scorecard.py                # guidance vs actual
python3 src/run_sql.py                  # SQL analysis layer (sql/analysis)
python3 src/build_model.py              # Excel capital model (open in Excel or recalc to see values)
# Open model/ti_capex_model.xlsx in Excel and save once (or recalculate with LibreOffice) so the
# charts and memo can read its values.
python3 src/make_charts.py
python3 src/make_dashboard_data.py      # one long table for the Tableau dashboard
python3 src/make_tableau_workbook.py    # Tableau workbook that reads it
(cd src && python3 make_tableau_package.py)  # packaged .twbx with a Hyper extract
python3 src/make_memo.py
python3 -m pytest -q tests
