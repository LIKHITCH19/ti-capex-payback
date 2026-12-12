# Did TI's 300mm Fab Bet Pay Back?

Texas Instruments spent about $5 billion a year from 2023 to 2025 building 300mm wafer fabs in Richardson, Lehi and Sherman, then told investors capex would fall to $2 billion to $3 billion in 2026. This project asks three questions with public data:

1. **How close did TI land to its own capital guidance?**
2. **Has the investment paid back, and when could it?**
3. **What do 2027 to 2030 capex and free cash flow look like under different demand scenarios?**

Built with Python, SQL (SQLite with CTEs and window functions), Excel, a free local AI model (Ollama) and Tableau. Data comes from SEC filings, TI earnings releases and TI's own call transcripts.

![Capex and depreciation](docs/img/capex_vs_depreciation.png)

## Key findings

| Finding | Number |
|---|---|
| Capex 2021 to 2025 | $19.7B, peaking at 30.8% of revenue in 2024 |
| Highest analog peer capex intensity in 2021 to 2025 (ADI, Microchip, NXP, onsemi) | 18.6% (onsemi, 2023) |
| Depreciation, 2022 to 2025 | $0.9B to $1.9B |
| Gross margin, 2022 to 2025 | 68.8% to 57.0% |
| Free cash flow margin low point | 7.7% in 2023, against a 2016 to 2020 average of 35.7% |
| Free cash flow given up versus that average, 2021 to 2025 | $13.8B |
| Capex versus guidance | within 5% of the roughly $5B guide in 2023 and 2024, 9% under in 2025 ($4.55B) |
| Depreciation versus guidance | inside the last guided range in 2024 and 2025; 2025 was 23% below the first guide from February 2023 |
| Payback, base case | 2031 if the new fabs get credit for revenue above the 2022 peak; not by 2035 on the strict view |
| What moves payback most | operating cash flow margin: at 6% growth, payback runs from 2034 (38% margin) to 2030 (50% margin) |
| Trailing 12-month capex to depreciation | 3.20x at Dec 2024, 1.18x at Sep 2026: spending is now close to what wears out each year |

Full write-up: [two-page capital memo (PDF)](docs/capital_memo.pdf).

Interactive dashboard: [Did TI's 300mm Fab Bet Pay Back? on Tableau Public](https://public.tableau.com/app/profile/likhit.vardhan.chiliveri/viz/DidTIs300mmFabBetPayBack/TIcapexpayback).

## Our forecasts

Made on December 2, 2026, with data through Q3 2026 (the last quarter TI had reported).

| Call | Our number | TI's latest guide |
|---|---|---|
| 2026 capex | $2.20B | $2B to $3B |
| 2026 depreciation | $2.20B | $2.2B to $2.4B |
| 2026 free cash flow per share (TI definition) | $10.24 | more than $8 |
| 2027 capex, base case | $2.96B | no number yet; TI's rule of thumb is capex % of revenue = 1.2 x growth |

## How it works

```
get_data.sh                SEC company facts for TI, ADI, MCHP, NXPI, ON (needs your contact email, per SEC rules)
src/load_sec.py            tidy annual and quarterly tables, SQLite views (sql/01_views.sql)
tests/                     50 checks: SEC values tie to TI's published figures, quarters sum to years,
                           TI's trailing free cash flow of $8,422M rebuilds to the dollar, model matches engine
src/extract_guidance.py    local LLM (qwen2.5:7b on Ollama) pulls capex, depreciation and free cash flow
                           per share guidance from 13 TI call transcripts (2023 to 2026), with exact quotes
src/validate_guidance.py   rule checks on every model row (quote in source, metric and year nearby,
                           numbers in quote, forward looking, no duplicates)
src/build_guidance_table.py  hand review labels plus re-quoted rows -> data/processed/ti_guidance.csv
src/scorecard.py           guidance versus actual
src/run_sql.py             runs sql/analysis/*.sql (CTEs, ROW_NUMBER, LAG, RANK, rolling 4-quarter sums)
src/build_model.py         Excel capital model with live formulas: model/ti_capex_model.xlsx
src/make_charts.py         charts and Tableau extracts (tableau/)
src/make_dashboard_data.py   tableau/dashboard_data.csv, one long table behind every Tableau view
src/make_tableau_workbook.py  tableau/ti_capex_dashboard.twb, a four-view Tableau dashboard on that table
src/make_tableau_package.py   tableau/ti_capex_dashboard.twbx, the same workbook packaged with a Hyper extract (the file published to Tableau Public)
src/make_memo.py           docs/capital_memo.pdf
```

### The AI extractor, measured

The local model is free and runs on a laptop, but on its own it is not reliable. Every row was checked by hand against the transcripts to measure each stage:

| Stage | Version 1 (11 transcripts) | Version 2 (13 transcripts) |
|---|---|---|
| Local model alone | 29 of 64 correct (45.3%) | 30 of 61 correct (49.2%) |
| After rule checks | 17 of 19 correct (89.5%) | 21 of 22 correct (95.5%) |
| True statements the rules kept | 17 of 25 | 21 of 28 |
| Final table after hand review | 22 statements | 28 statements |

Version 2 sends only what TI management says to the model (analyst questions are cut out), tells it the call date so "this year" and "next year" become real years, and adds three rule checks: the quote must be spoken by TI management, relative years are read from the call date, and values must sit in a sane range (which stops a $20B revenue figure being read as capex). It also adds the February 2024 capital management call and the October 2026 earnings call. Five true statements the rules still reject (mostly quotes broken by page headers, or multi-year averages) were re-quoted by hand and are marked in the table.

![2026 capex guidance](docs/img/capex_2026_guidance.png)

### The SQL layer

`sql/01_views.sql` reshapes the SEC facts. `sql/analysis/` holds the analysis queries:

| Query | What it answers |
|---|---|
| `01_guidance_vs_actual.sql` | every guide TI gave, how it moved versus the previous one (`LAG`), and whether the actual hit it |
| `02_scorecard.sql` | first and last guide per metric and year (`ROW_NUMBER` both ways), checked equal to the Python scorecard |
| `03_peer_benchmark.sql` | capex intensity rank among the five analog chipmakers each year (`RANK`), gap to the group average, 2021 to 2025 cycle totals |
| `04_ti_quarterly_trends.sql` | rolling four-quarter capex, depreciation and cash flow; trailing capex of $2,578M to Sep 2026 matches TI's 10-Q |

### The capital model

`model/ti_capex_model.xlsx` has eight tabs: Inputs (blue cells and three scenarios), History (SEC actuals), Guidance_vs_Actual, Payback, Scenarios, Sensitivity, Peers and AI_Extractor.

Payback is measured against TI's own 2016 to 2020 free cash flow margin. The investment is the free cash flow TI gave up versus that norm; the return is free cash flow above it afterwards. Two views bracket the answer:

- **Strict view:** the norm applies to all revenue, so the fabs get no credit for growth. This is a floor.
- **Capacity view:** revenue above the 2022 peak ($20.0B) is credited to the new capacity.

Forecast capex follows TI's stated rule (1.2 x long-term growth, with a floor at the 2016 to 2020 capex intensity of 5.2%). Scenario growth and margins are assumptions, shown in blue on the Inputs tab.

Two CHIPS Act upsides are left out of the base case and can be switched on: the rest of TI's direct funding award (up to $970M of the $1.6B, timing tied to milestones) and the 35% investment tax credit on qualifying U.S. capex. With both on, base case payback moves from 2031 to 2030 (Sensitivity tab).

![Free cash flow margin](docs/img/fcf_margin.png)

![Peer capex intensity](docs/img/peer_capex_intensity.png)

## Run it

```bash
pip install -r requirements.txt
SEC_EMAIL="you@example.com" bash get_data.sh
python3 src/load_sec.py
python3 -m pytest -q tests
```

`run_all.sh` rebuilds everything in order. Column definitions are in [docs/data_dictionary.md](docs/data_dictionary.md). The extractor needs Ollama with `qwen2.5:7b` and the transcripts in `data/raw/ti_docs/text`. GitHub Actions reruns all checks on every push.

## Data and limits

- SEC XBRL company facts API (data.sec.gov). Fiscal years: TI, NXP and onsemi end in December, ADI in early November, Microchip in March.
- TI earnings releases, free cash flow reconciliations and 10-Q filings, listed with links in `data/reference/ti_published_figures.csv`. CHIPS Act incentive proceeds (direct funding plus investment tax credit payments) are not tagged in XBRL, so they come from those tables.
- TI call transcripts are LSEG content and are not published here, and neither is the raw model output (it holds long excerpts). The final guidance table keeps only short quotes with the call they came from; the hand review labels are in `data/reference/guidance_review_labels.csv`.
- The August 2024 capital management call transcript link on TI's site returns an error, so it is not included.
- The analysis uses data through Q3 2026; 2026 full-year figures are our estimates, so 2026 guidance is not graded. Peer free cash flow excludes any government funding.

Portfolio analysis from public data. Not investment advice.
