-- Peer benchmark: rank the five analog chipmakers by capital intensity each fiscal year, and total
-- each company's 2021 to 2025 build cycle. Fiscal years differ: ADI ends early November, MCHP in March.
WITH yearly AS (
    SELECT ticker, fiscal_year, revenue, capex, depreciation, operating_cash_flow,
           capex_pct_revenue, depreciation_pct_revenue, gross_margin_pct, fcf_margin_pct_before_chips,
           RANK() OVER (PARTITION BY fiscal_year ORDER BY capex_pct_revenue DESC) AS capex_intensity_rank,
           ROUND(capex_pct_revenue - AVG(capex_pct_revenue) OVER (PARTITION BY fiscal_year), 1) AS vs_group_avg_pts
    FROM v_peer_ratios
    WHERE fiscal_year BETWEEN 2019 AND 2025
),
cycle AS (
    SELECT ticker,
           ROUND(SUM(capex), 0)                                     AS capex_2021_2025,
           ROUND(SUM(revenue), 0)                                   AS revenue_2021_2025,
           ROUND(100.0 * SUM(capex) / SUM(revenue), 1)              AS cycle_capex_pct_revenue,
           ROUND(100.0 * SUM(operating_cash_flow - capex) / SUM(revenue), 1) AS cycle_fcf_margin_pct
    FROM v_peer_ratios
    WHERE fiscal_year BETWEEN 2021 AND 2025
    GROUP BY ticker
)
SELECT y.*, c.capex_2021_2025, c.cycle_capex_pct_revenue, c.cycle_fcf_margin_pct
FROM yearly y
JOIN cycle c USING (ticker)
ORDER BY y.fiscal_year, y.capex_intensity_rank;
