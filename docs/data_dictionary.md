# Data dictionary

Money is in USD millions unless a column name says billions (`_b`) or per share. Fiscal year means the calendar year in which the company's fiscal year ends.

## data/processed

| File | One row per | Key columns |
|---|---|---|
| `sec_annual.csv` | company, fiscal year, metric | `ticker`, `fiscal_year`, `period_end`, `metric` (revenue, cost_of_revenue, gross_profit, capex, depreciation, operating_cash_flow, diluted_shares, ppe_net), `value` (USD or shares), `tag` (XBRL tag used), `accession` (SEC filing), `filed` |
| `sec_quarterly_ti.csv` | TI quarter, metric | `period_end`, `metric`, `value` (USD). Cash flow lines are reported year to date, so quarters are differenced |
| `ti_guidance.csv` | guided statement | `call`, `call_date`, `metric` (capex, depreciation in USD billions; fcf_per_share in USD), `target_year`, `low`, `high`, `quote` (30 words at most), `extraction` (how the row got into the table) |
| `extractor_accuracy.csv` | extractor stage | `rows`, `correct`, `precision_pct`, `true_statements_kept_by_rules` |
| `guidance_timeline.csv` | guided statement | the guidance row plus `actual`, `actual_status`, `mid`, `actual_vs_mid_pct`, `in_range` |
| `guidance_scorecard.csv` | metric and year | first and last guide, `times_guided`, `actual`, `actual_vs_first_mid_pct`, `actual_vs_last_mid_pct`, `in_last_range` |
| `sql_01_guidance_vs_actual.csv` | guided statement | output of `sql/analysis/01_guidance_vs_actual.sql`: guide number, change versus the previous guide, hit |
| `sql_02_scorecard.csv` | metric and year | output of `sql/analysis/02_scorecard.sql` (checked equal to `guidance_scorecard.csv`) |
| `sql_03_peer_benchmark.csv` | company and fiscal year | capex intensity rank within the year, points versus the group average, 2021 to 2025 cycle totals |
| `sql_04_ti_quarterly_trends.csv` | TI quarter | trailing four-quarter capex, depreciation, cash flow, revenue, capex to depreciation ratio, capex since 2021 |

## data/reference (typed in from a cited source or by hand review)

| File | What it holds |
|---|---|
| `ti_published_figures.csv` | numbers TI printed in its releases and 10-Q filings, with links; used to check the SEC data and for CHIPS Act incentive proceeds, which are not tagged in XBRL |
| `guidance_review_labels.csv` | hand review of all 64 model rows: `human_correct` (1 or 0) and a note |
| `guidance_human_recovered.csv` | true statements the rules rejected, re-quoted word for word from the transcript |
| `committed_calls.csv` | our forecasts made on Dec 2 2026 with data through Q3 2026 |

## Definitions

- **Free cash flow (TI definition):** cash flow from operations minus capex plus CHIPS Act incentive proceeds (direct funding and investment tax credit payments).
- **Pre-cycle norm:** TI's average free cash flow margin over 2016 to 2020 (35.7%).
- **Strict view / capacity view:** see the README section on the capital model.
- **Hit:** the actual is inside the last guided range, or within 5% of a single-number guide.
