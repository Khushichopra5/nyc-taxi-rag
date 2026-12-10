from __future__ import annotations

import calendar
import re
from dataclasses import dataclass

MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


@dataclass
class SqlPlan:
    sql: str
    label: str


def _month_end(year: int, month: int) -> str:
    day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-{day:02d}"


def _month_start(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}-01"


def _period(question: str, max_date: str | None) -> tuple[str, str, str]:
    text = question.lower()
    year_match = re.search(r"\b(20\d{2})\b", text)
    year = int(year_match.group(1)) if year_match else int((max_date or "2024-01-01")[:4])
    found = [(name, number) for name, number in MONTHS.items() if re.search(rf"\b{name}\b", text)]
    if len(found) >= 2:
        start_name, start_month = found[0]
        end_name, end_month = found[1]
        start = _month_start(year, start_month)
        end = _month_end(year, end_month)
        return start, end, f"{start_name.title()}–{end_name.title()} {year}"
    if len(found) == 1:
        name, month = found[0]
        return _month_start(year, month), _month_end(year, month), f"{name.title()} {year}"
    if "last month" in text or "previous month" in text:
        anchor = max_date or "2024-03-31"
        anchor_year, anchor_month = int(anchor[:4]), int(anchor[5:7])
        return _month_start(anchor_year, anchor_month), _month_end(anchor_year, anchor_month), f"last available month ({anchor[:7]})"
    if max_date:
        anchor_year, anchor_month = int(max_date[:4]), int(max_date[5:7])
        return _month_start(anchor_year, anchor_month), _month_end(anchor_year, anchor_month), f"latest month {max_date[:7]}"
    return "2024-01-01", "2024-03-31", "full dataset"


def _zone_clause(question: str) -> tuple[str, str]:
    text = question.lower()
    if "jfk" in text:
        return "zone = 'JFK Airport'", "JFK Airport"
    if "laguardia" in text:
        return "zone = 'LaGuardia Airport'", "LaGuardia Airport"
    if "newark" in text:
        return "zone = 'Newark Airport'", "Newark Airport"
    if "midtown" in text:
        return "zone ILIKE '%Midtown%'", "Midtown"
    return "", "all zones"


def plan_sql(question: str, max_date: str | None) -> SqlPlan | None:
    text = question.lower()
    start, end, label = _period(question, max_date)
    zone_filter, zone_label = _zone_clause(question)

    if "top" in text and ("zone" in text or "zones" in text):
        count_match = re.search(r"top\s+(\d+)", text)
        count = min(max(int(count_match.group(1)) if count_match else 3, 1), 10)
        sql = f"""
            SELECT zone, borough,
                   SUM(trip_count) AS trips,
                   ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare
            FROM gold_taxi_daily_zone
            WHERE pickup_date BETWEEN DATE '{start}' AND DATE '{end}'
            GROUP BY zone, borough
            ORDER BY trips DESC
            LIMIT {count}
        """
        return SqlPlan(sql=sql, label=f"Top {count} zones by trips, {label}")

    if ("hour" in text or "busiest" in text) and ("time" in text or "hour" in text or "busiest" in text):
        sql = f"""
            SELECT pickup_hour, SUM(trip_count) AS trips,
                   ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare
            FROM gold_taxi_hourly
            WHERE pickup_date BETWEEN DATE '{start}' AND DATE '{end}'
              {f"AND {zone_filter}" if zone_filter else ""}
            GROUP BY pickup_hour
            ORDER BY trips DESC
            LIMIT 5
        """
        return SqlPlan(sql=sql, label=f"Busiest hours, {zone_label}, {label}")

    if zone_filter and ("trend" in text or "change" in text or "month" in text or "compare" in text):
        sql = f"""
            SELECT strftime(pickup_date, '%Y-%m') AS month,
                   SUM(trip_count) AS trips,
                   ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare,
                   ROUND(SUM(tip_pct * trip_count) / SUM(trip_count), 4) AS tip_pct
            FROM gold_taxi_daily_zone
            WHERE pickup_date BETWEEN DATE '{start}' AND DATE '{end}'
              AND {zone_filter}
            GROUP BY 1
            ORDER BY 1
        """
        return SqlPlan(sql=sql, label=f"Monthly trend, {zone_label}, {label}")

    if "average" in text or "avg" in text or "how many" in text:
        sql = f"""
            SELECT SUM(trip_count) AS trips,
                   ROUND(SUM(avg_fare * trip_count) / SUM(trip_count), 2) AS avg_fare,
                   ROUND(SUM(tip_pct * trip_count) / SUM(trip_count), 4) AS tip_pct
            FROM gold_taxi_daily_zone
            WHERE pickup_date BETWEEN DATE '{start}' AND DATE '{end}'
              {f"AND {zone_filter}" if zone_filter else ""}
        """
        return SqlPlan(sql=sql, label=f"Aggregate, {zone_label}, {label}")

    return None
