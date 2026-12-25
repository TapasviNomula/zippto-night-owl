-- Q1. Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders FROM orders;

-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked
SELECT city, ROUND(SUM(gmv) - SUM(refund_amount), 2) AS net_gmv
FROM orders
WHERE created_ist >= '2026-09-28'
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3. Share of orders since launch that are night orders (%)
SELECT ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM v;

-- Q4. Average order value: night vs day
SELECT period, ROUND(AVG(gmv), 2) AS aov
FROM v GROUP BY period;

-- Q5. On-time %: night vs day
SELECT period,
       ROUND(100.0 * AVG(delivered_minutes <= promised_minutes), 2) AS on_time_pct
FROM v GROUP BY period;

-- Q6. Contribution margin per order: night vs day
-- Net revenue = 22% of (GMV - discount) + delivery fee
-- Night store cost = Rs 2300 x every night-enabled store x every night since launch
WITH store_cost AS (
  SELECT 2300.0
         * (SELECT COUNT(*) FROM stores WHERE night_enabled = 1)
         * (SELECT julianday(MAX(date(created_ist))) - julianday('2026-09-28') + 1 FROM v)
         AS total
),
m AS (
  SELECT v.period, COUNT(*) AS n,
         SUM(0.22 * (v.gmv - v.discount) + v.delivery_fee
             - r.rider_cost_per_order - 7.0) AS margin
  FROM v JOIN rider_cost r ON r.hour = v.hour
  GROUP BY v.period
)
SELECT period,
       ROUND((margin - CASE WHEN period = 'night' THEN total ELSE 0 END) / n, 2)
       AS margin_per_order
FROM m, store_cost;

-- Q7. Night contribution margin per order by city (most negative first)
WITH store_cost AS (
  SELECT city,
         2300.0 * COUNT(*)
         * (SELECT julianday(MAX(date(created_ist))) - julianday('2026-09-28') + 1 FROM v)
         AS total
  FROM stores WHERE night_enabled = 1 GROUP BY city
),
m AS (
  SELECT v.city, COUNT(*) AS n,
         SUM(0.22 * (v.gmv - v.discount) + v.delivery_fee
             - r.rider_cost_per_order - 7.0) AS margin
  FROM v JOIN rider_cost r ON r.hour = v.hour
  WHERE v.period = 'night'
  GROUP BY v.city
)
SELECT m.city, ROUND((m.margin - s.total) / m.n, 2) AS night_margin_per_order
FROM m JOIN store_cost s ON s.city = m.city
ORDER BY night_margin_per_order;

-- Q8. Night repeat rate
WITH c AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM v WHERE is_night = 1 GROUP BY customer_id
)
SELECT ROUND(100.0 * AVG(night_orders >= 2), 2) AS repeat_rate_pct FROM c;

-- Q9. Refund rate (refunded GMV as % of GMV): night vs day
SELECT period, ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM v GROUP BY period;

-- Q10. Duplicate order rows removed
SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT order_id, status FROM raw))
       AS duplicate_rows
FROM raw;

-- Q11. Raw rows with UTC timestamps (they end with 'Z')
SELECT COUNT(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';

-- Q12. Night orders per assigned user by experiment group, since launch
WITH users AS (
  SELECT experiment_group, COUNT(*) AS assigned FROM experiment GROUP BY experiment_group
),
o AS (
  SELECT e.experiment_group, COUNT(*) AS night_orders
  FROM v JOIN experiment e ON e.customer_id = v.customer_id
  WHERE v.is_night = 1
  GROUP BY e.experiment_group
),
x AS (
  SELECT u.experiment_group, u.assigned, o.night_orders,
         1.0 * o.night_orders / u.assigned AS per_user
  FROM users u JOIN o ON o.experiment_group = u.experiment_group
)
SELECT experiment_group, assigned, night_orders, ROUND(per_user, 4) AS per_user,
       ROUND(100.0 * (per_user / (SELECT per_user FROM x WHERE experiment_group = 'control') - 1), 2)
       AS lift_pct
FROM x;
