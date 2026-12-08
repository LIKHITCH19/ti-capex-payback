-- One row per company and fiscal year, metrics in USD millions.
DROP VIEW IF EXISTS v_annual;
CREATE VIEW v_annual AS
SELECT ticker, company, fiscal_year,
       MAX(CASE WHEN metric = 'revenue'             THEN value END) / 1e6 AS revenue,
       MAX(CASE WHEN metric = 'gross_profit'        THEN value END) / 1e6 AS gross_profit,
       MAX(CASE WHEN metric = 'cost_of_revenue'     THEN value END) / 1e6 AS cost_of_revenue,
       MAX(CASE WHEN metric = 'capex'               THEN value END) / 1e6 AS capex,
       MAX(CASE WHEN metric = 'depreciation'        THEN value END) / 1e6 AS depreciation,
       MAX(CASE WHEN metric = 'operating_cash_flow' THEN value END) / 1e6 AS operating_cash_flow,
       MAX(CASE WHEN metric = 'ppe_net'             THEN value END) / 1e6 AS ppe_net,
       MAX(CASE WHEN metric = 'diluted_shares'      THEN value END) / 1e6 AS diluted_shares
FROM sec_annual
GROUP BY ticker, company, fiscal_year;

-- Capital intensity and cash conversion, the peer benchmark.
DROP VIEW IF EXISTS v_peer_ratios;
CREATE VIEW v_peer_ratios AS
SELECT ticker, company, fiscal_year, revenue, capex, depreciation, operating_cash_flow,
       ROUND(100.0 * capex / revenue, 1)                          AS capex_pct_revenue,
       ROUND(100.0 * depreciation / revenue, 1)                   AS depreciation_pct_revenue,
       ROUND(100.0 * gross_profit / revenue, 1)                   AS gross_margin_pct,
       ROUND(100.0 * (operating_cash_flow - capex) / revenue, 1)  AS fcf_margin_pct_before_chips
FROM v_annual
WHERE revenue IS NOT NULL;

-- TI quarterly, USD millions.
DROP VIEW IF EXISTS v_ti_quarterly;
CREATE VIEW v_ti_quarterly AS
SELECT period_end,
       MAX(CASE WHEN metric = 'revenue'             THEN value END) / 1e6 AS revenue,
       MAX(CASE WHEN metric = 'gross_profit'        THEN value END) / 1e6 AS gross_profit,
       MAX(CASE WHEN metric = 'capex'               THEN value END) / 1e6 AS capex,
       MAX(CASE WHEN metric = 'depreciation'        THEN value END) / 1e6 AS depreciation,
       MAX(CASE WHEN metric = 'operating_cash_flow' THEN value END) / 1e6 AS operating_cash_flow
FROM sec_quarterly_ti
GROUP BY period_end;
