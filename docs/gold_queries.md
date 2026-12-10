# Gold queries (DuckDB)

The gold Parquet snapshots are under `data/gold/` and are exposed as DuckDB views by the API.

## 1. Top 3 pickup zones by trips, March 2024

```sql
SELECT zone, borough,
       SUM(trip_count) AS trips,
       ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare
FROM gold_taxi_daily_zone
WHERE pickup_date BETWEEN DATE '2024-03-01' AND DATE '2024-03-31'
GROUP BY zone, borough
ORDER BY trips DESC
LIMIT 3;
```

Result: Midtown Center 159,924; Upper East Side South 152,917; JFK Airport 148,466.

## 2. JFK monthly fare and tip trend

```sql
SELECT strftime(pickup_date, '%Y-%m') AS month,
       SUM(trip_count) AS trips,
       ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare,
       ROUND(SUM(tip_pct * trip_count) / SUM(trip_count), 4) AS tip_pct
FROM gold_taxi_daily_zone
WHERE pickup_date BETWEEN DATE '2024-01-01' AND DATE '2024-03-31'
  AND zone = 'JFK Airport'
GROUP BY 1
ORDER BY 1;
```

Result: Jan 63.00 / 0.1464; Feb 63.42 / 0.1471; Mar 64.51 / 0.1490.

## 3. Busiest pickup hours, Midtown, February 2024

```sql
SELECT pickup_hour, SUM(trip_count) AS trips,
       ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare
FROM gold_taxi_hourly
WHERE pickup_date BETWEEN DATE '2024-02-01' AND DATE '2024-02-29'
  AND zone ILIKE '%Midtown%'
GROUP BY pickup_hour
ORDER BY trips DESC
LIMIT 5;
```
