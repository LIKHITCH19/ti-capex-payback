-- Guidance versus actual, one row per guided statement.
-- Inputs: ti_guidance (from the AI extractor, checked) and ti_actuals (SEC filings), both in USD billions
-- (free cash flow per share in USD). Shows how each new guide moved versus the previous one and how far
-- the actual landed from it. Years still open (2026 until TI reports Q4) are not graded.
WITH guides AS (
    SELECT g.*,
           (g.low + g.high) / 2.0 AS mid,
           ROW_NUMBER() OVER (PARTITION BY metric, target_year ORDER BY call_date) AS guide_no,
           COUNT(*)     OVER (PARTITION BY metric, target_year)                    AS guides_total,
           LAG((g.low + g.high) / 2.0) OVER (PARTITION BY metric, target_year ORDER BY call_date) AS prev_mid
    FROM ti_guidance g
)
SELECT gd.metric,
       gd.target_year,
       gd.call_date,
       gd.guide_no,
       gd.guides_total,
       gd.low,
       gd.high,
       ROUND(gd.mid, 3)                                        AS mid,
       ROUND(gd.mid - gd.prev_mid, 3)                          AS change_vs_prev_guide,
       ROUND(a.actual, 3)                                      AS actual,
       a.actual_status,
       CASE WHEN a.actual_status = 'full year'
            THEN ROUND(100.0 * (a.actual / gd.mid - 1), 1) END AS actual_vs_mid_pct,
       CASE WHEN a.actual_status <> 'full year' THEN NULL
            WHEN gd.low = gd.high THEN CASE WHEN ABS(a.actual / gd.mid - 1) <= 0.05 THEN 'yes' ELSE 'no' END
            ELSE CASE WHEN a.actual BETWEEN gd.low AND gd.high THEN 'yes' ELSE 'no' END END AS hit
FROM guides gd
LEFT JOIN ti_actuals a
       ON a.metric = gd.metric AND a.target_year = gd.target_year
ORDER BY gd.metric, gd.target_year, gd.call_date;
