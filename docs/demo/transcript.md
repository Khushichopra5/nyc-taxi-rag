# Demo transcript

Health: HTTP 200

## Q1
Which were the top 3 pickup zones by total trips in March 2024?

```json
{
  "answer": "The top 3 pickup zones by total trips in March 2024 were:\n1. Midtown Center in Manhattan with 159,924 trips\n2. Upper East Side South in Manhattan with 152,917 trips\n3. JFK Airport in Queens with 148,466 trips",
  "sources": [
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "aggregate:Top 3 zones by trips, March 2024",
      "summary": "SQL aggregate over gold.taxi_daily_zone (Top 3 zones by trips, March 2024)"
    }
  ],
  "confidence": 0.87,
  "sql": "SELECT zone, borough, SUM(trip_count) AS trips, ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare FROM gold_taxi_daily_zone WHERE pickup_date BETWEEN CAST('2024-03-01' AS DATE) AND CAST('2024-03-31' AS DATE) GROUP BY zone, borough ORDER BY trips DESC LIMIT 3",
  "rows": [
    {
      "zone": "Midtown Center",
      "borough": "Manhattan",
      "trips": 159924.0,
      "avg_fare": 16.27
    },
    {
      "zone": "Upper East Side South",
      "borough": "Manhattan",
      "trips": 152917.0,
      "avg_fare": 13.1
    },
    {
      "zone": "JFK Airport",
      "borough": "Queens",
      "trips": 148466.0,
      "avg_fare": 64.51
    }
  ],
  "latency_ms": 67392
}
```

## Q2
How did the average fare and tip percentage at JFK Airport change from January to March 2024?

```json
{
  "answer": "From January to March 2024, the average fare at JFK Airport increased from $63.0 to $64.51, and the average tip percentage remained relatively stable at 14.9%.",
  "sources": [
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "aggregate:Monthly trend, JFK Airport, January–March 2024",
      "summary": "SQL aggregate over gold.taxi_daily_zone (Monthly trend, JFK Airport, January–March 2024)"
    },
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "2024-03-06|132",
      "summary": "On 2024-03-06, JFK Airport (Queens) had 4,030 yellow-taxi trips, average fare $63.78, average distance 15.9 miles, average duration 46 minutes, tip rate 15%, credit-card share 73%, airport trips 100%."
    },
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "2024-02-04|132",
      "summary": "On 2024-02-04, JFK Airport (Queens) had 4,394 yellow-taxi trips, average fare $64.34, average distance 16.3 miles, average duration 39 minutes, tip rate 15%, credit-card share 78%, airport trips 100%."
    },
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "2024-01-25|132",
      "summary": "On 2024-01-25, JFK Airport (Queens) had 3,792 yellow-taxi trips, average fare $63.07, average distance 15.8 miles, average duration 42 minutes, tip rate 14%, credit-card share 70%, airport trips 100%."
    },
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "2024-01-08|132",
      "summary": "On 2024-01-08, JFK Airport (Queens) had 4,824 yellow-taxi trips, average fare $62.50, average distance 15.7 miles, average duration 39 minutes, tip rate 14%, credit-card share 73%, airport trips 100%."
    },
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "2024-03-19|132",
      "summary": "On 2024-03-19, JFK Airport (Queens) had 4,687 yellow-taxi trips, average fare $63.62, average distance 15.9 miles, average duration 42 minutes, tip rate 14%, credit-card share 73%, airport trips 100%."
    }
  ],
  "confidence": 0.92,
  "sql": "SELECT STRFTIME(pickup_date, '%Y-%m') AS month, SUM(trip_count) AS trips, ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare, ROUND(SUM(tip_pct * trip_count) / SUM(trip_count), 4) AS tip_pct FROM gold_taxi_daily_zone WHERE pickup_date BETWEEN CAST('2024-01-01' AS DATE) AND CAST('2024-03-31' AS DATE) AND zone = 'JFK Airport' GROUP BY 1 ORDER BY 1 LIMIT 200",
  "rows": [
    {
      "month": "2024-01",
      "trips": 137604.0,
      "avg_fare": 63.0,
      "tip_pct": 0.1464
    },
    {
      "month": "2024-02",
      "trips": 119965.0,
      "avg_fare": 63.42,
      "tip_pct": 0.1471
    },
    {
      "month": "2024-03",
      "trips": 148466.0,
      "avg_fare": 64.51,
      "tip_pct": 0.149
    }
  ],
  "latency_ms": 42932
}
```
