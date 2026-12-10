from api.rag.planner import plan_sql


def test_top_zones_march_2024():
    plan = plan_sql("Which were the top 3 pickup zones by total trips in March 2024?", "2024-03-31")
    assert plan is not None
    assert "gold_taxi_daily_zone" in plan.sql
    assert "2024-03-01" in plan.sql
    assert "2024-03-31" in plan.sql
    assert "LIMIT 3" in plan.sql


def test_jfk_monthly_trend():
    plan = plan_sql(
        "How did the average fare and tip percentage at JFK Airport change from January to March 2024?",
        "2024-03-31",
    )
    assert plan is not None
    assert "JFK Airport" in plan.sql
    assert "strftime" in plan.sql
    assert "2024-01-01" in plan.sql
    assert "2024-03-31" in plan.sql


def test_busiest_hours_midtown():
    plan = plan_sql("What are the busiest pickup hours in Midtown in February 2024?", "2024-03-31")
    assert plan is not None
    assert "gold_taxi_hourly" in plan.sql
    assert "Midtown" in plan.sql
    assert "2024-02-01" in plan.sql
    assert "2024-02-29" in plan.sql


def test_unknown_question_returns_none():
    assert plan_sql("Tell me a joke about taxis", "2024-03-31") is None
