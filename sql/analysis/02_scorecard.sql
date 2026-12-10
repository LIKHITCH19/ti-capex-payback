-- Scorecard: first and last guide per metric and year, with the actual. Same result as src/scorecard.py
-- (tests/test_sql.py checks that they agree).
WITH ranked AS (
    SELECT g.*,
           (g.low + g.high) / 2.0 AS mid,
           ROW_NUMBER() OVER (PARTITION BY metric, target_year ORDER BY call_date)      AS first_rank,
           ROW_NUMBER() OVER (PARTITION BY metric, target_year ORDER BY call_date DESC) AS last_rank,
           COUNT(*)     OVER (PARTITION BY metric, target_year)                         AS times_guided
    FROM ti_guidance g
),
first_last AS (
    SELECT f.metric, f.target_year, f.times_guided,
           f.call_date AS first_guide_date, f.low AS first_low, f.high AS first_high, f.mid AS first_mid,
           l.call_date AS last_guide_date,  l.low AS last_low,  l.high AS last_high,  l.mid AS last_mid
    FROM ranked f
    JOIN ranked l ON l.metric = f.metric AND l.target_year = f.target_year AND l.last_rank = 1
    WHERE f.first_rank = 1
)
SELECT fl.metric, fl.target_year, fl.first_guide_date, fl.first_low, fl.first_high,
       fl.last_guide_date, fl.last_low, fl.last_high, fl.times_guided,
       ROUND(a.actual, 3) AS actual, a.actual_status,
       CASE WHEN a.actual_status = 'full year' THEN ROUND(100.0 * (a.actual / fl.first_mid - 1), 1) END AS actual_vs_first_mid_pct,
       CASE WHEN a.actual_status = 'full year' THEN ROUND(100.0 * (a.actual / fl.last_mid - 1), 1) END  AS actual_vs_last_mid_pct
FROM first_last fl
JOIN ti_actuals a ON a.metric = fl.metric AND a.target_year = fl.target_year
ORDER BY fl.metric, fl.target_year;
