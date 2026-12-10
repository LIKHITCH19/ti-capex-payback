-- TI quarter by quarter: rolling four-quarter capex, depreciation and cash flow, the capex to
-- depreciation ratio, and running capex since the cycle began in 2021. Rolling values start once
-- four quarters are available.
SELECT period_end,
       revenue, gross_profit, capex, depreciation, operating_cash_flow,
       ROUND(100.0 * gross_profit / revenue, 1)                                          AS gross_margin_pct,
       CASE WHEN COUNT(*) OVER w4 = 4 THEN SUM(capex)               OVER w4 END AS capex_ttm,
       CASE WHEN COUNT(*) OVER w4 = 4 THEN SUM(depreciation)        OVER w4 END AS depreciation_ttm,
       CASE WHEN COUNT(*) OVER w4 = 4 THEN SUM(operating_cash_flow) OVER w4 END AS ocf_ttm,
       CASE WHEN COUNT(*) OVER w4 = 4 THEN SUM(revenue)             OVER w4 END AS revenue_ttm,
       CASE WHEN COUNT(*) OVER w4 = 4 THEN ROUND(SUM(capex) OVER w4 / SUM(depreciation) OVER w4, 2) END AS capex_to_depreciation_ttm,
       SUM(CASE WHEN period_end >= '2021-01-01' THEN capex ELSE 0 END)
           OVER (ORDER BY period_end ROWS UNBOUNDED PRECEDING)                           AS capex_since_2021
FROM v_ti_quarterly
WHERE period_end >= '2019-01-01'
WINDOW w4 AS (ORDER BY period_end ROWS BETWEEN 3 PRECEDING AND CURRENT ROW)
ORDER BY period_end;
