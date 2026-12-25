# Answers to the 12 business questions

## Q1. Delivered orders after cleaning (all 16 weeks)

```
 delivered_orders
           316981
```

```sql
SELECT COUNT(*) AS delivered_orders FROM orders;
```

## Q2. Net GMV (GMV minus refunds) by city since launch, ranked

```
     city     net_gmv
Bengaluru 32123771.74
   Mumbai 29164027.49
 Gurugram 17017372.66
Hyderabad 16815852.52
```

```sql
SELECT city, ROUND(SUM(gmv) - SUM(refund_amount), 2) AS net_gmv
FROM orders
WHERE created_ist >= '2026-09-28'
GROUP BY city
ORDER BY net_gmv DESC;
```

## Q3. Share of orders since launch that are night orders (%)

```
 night_share_pct
           16.89
```

```sql
SELECT ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM v;
```

## Q4. Average order value: night vs day

```
period    aov
   day 575.30
 night 475.08
```

```sql
SELECT period, ROUND(AVG(gmv), 2) AS aov
FROM v GROUP BY period;
```

## Q5. On-time %: night vs day

```
period  on_time_pct
   day        66.58
 night        80.31
```

```sql
SELECT period,
       ROUND(100.0 * AVG(delivered_minutes <= promised_minutes), 2) AS on_time_pct
FROM v GROUP BY period;
```

## Q6. Contribution margin per order: night vs day

```
period  margin_per_order
   day             97.17
 night            -21.52
```

```sql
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
```

## Q7. Night contribution margin per order by city (most negative first)

```
     city  night_margin_per_order
Hyderabad                  -52.14
 Gurugram                  -50.65
   Mumbai                   -9.41
Bengaluru                   -1.77
```

```sql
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
```

## Q8. Night repeat rate

```
 repeat_rate_pct
           85.72
```

```sql
WITH c AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM v WHERE is_night = 1 GROUP BY customer_id
)
SELECT ROUND(100.0 * AVG(night_orders >= 2), 2) AS repeat_rate_pct FROM c;
```

## Q9. Refund rate (refunded GMV as % of GMV): night vs day

```
period  refund_rate_pct
   day             1.81
 night             2.72
```

```sql
SELECT period, ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM v GROUP BY period;
```

## Q10. Duplicate order rows removed

```
 duplicate_rows
           3702
```

```sql
SELECT COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT order_id, status FROM raw))
       AS duplicate_rows
FROM raw;
```

## Q11. Raw rows with UTC timestamps (they end with 'Z')

```
 utc_rows
   102224
```

```sql
SELECT COUNT(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
```

## Q12. Night orders per assigned user by experiment group, since launch

```
experiment_group  assigned  night_orders  per_user  lift_pct
         control     20902         13589    0.6501      0.00
   free_delivery     21098         15754    0.7467     14.85
```

```sql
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
```
