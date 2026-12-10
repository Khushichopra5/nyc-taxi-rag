from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

DATA_DIR = Path(os.getenv("DATA_DIR", "/app/data"))
GOLD_DIR = DATA_DIR / "gold"
API_URL = os.getenv("API_URL", "http://api:8000").rstrip("/")

st.set_page_config(page_title="NYC Taxi Data-to-Insight", page_icon="🚕", layout="wide")


@st.cache_data(ttl=60)
def load_daily_zone() -> pd.DataFrame:
    path = GOLD_DIR / "taxi_daily_zone.parquet"
    if not path.exists():
        return pd.DataFrame()
    target = (path / "*.parquet" if path.is_dir() else path).as_posix()
    return duckdb.sql(f"SELECT * FROM read_parquet('{target}')").df()


@st.cache_data(ttl=30)
def load_stream_count() -> dict:
    path = GOLD_DIR / "stream_count.json"
    if not path.exists():
        return {"rows": 0}
    try:
        return json.loads(path.read_text())
    except Exception:
        return {"rows": 0}


def ask(question: str) -> dict | None:
    try:
        response = requests.post(f"{API_URL}/ask", json={"q": question}, timeout=240)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        st.error(f"Ask failed: {error}")
        return None


st.title("🚕 NYC Taxi Data-to-Insight")
st.caption("PySpark + Delta Lake + DuckDB + Qdrant + Ollama | 2024 Q1")

overview_tab, ask_tab, stream_tab = st.tabs(["Overview", "Ask", "Streaming bonus"])

with overview_tab:
    frame = load_daily_zone()
    if frame.empty:
        st.warning("Gold tables not found. Run `make pipeline` first.")
    else:
        frame["pickup_date"] = pd.to_datetime(frame["pickup_date"])
        dates = sorted(frame["pickup_date"].dt.date.unique())
        left, right = st.columns(2)
        with left:
            start = st.date_input("Start date", dates[0])
        with right:
            end = st.date_input("End date", dates[-1])
        boroughs = ["All"] + sorted(frame["borough"].dropna().unique().tolist())
        borough = st.selectbox("Borough", boroughs)

        selected = frame[(frame["pickup_date"].dt.date >= start) & (frame["pickup_date"].dt.date <= end)]
        if borough != "All":
            selected = selected[selected["borough"] == borough]

        trips = int(selected["trip_count"].sum())
        avg_fare = (selected["avg_fare"] * selected["trip_count"]).sum() / trips if trips else 0
        tip = (selected["tip_pct"] * selected["trip_count"]).sum() / trips if trips else 0
        airport = (selected["airport_share"] * selected["trip_count"]).sum() / trips if trips else 0

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Trips", f"{trips:,}")
        col2.metric("Avg fare", f"${avg_fare:,.2f}")
        col3.metric("Tip rate", f"{tip * 100:.1f}%")
        col4.metric("Airport share", f"{airport * 100:.1f}%")

        daily = selected.groupby("pickup_date", as_index=False).agg(trips=("trip_count", "sum"))
        st.plotly_chart(px.line(daily, x="pickup_date", y="trips", title="Daily trips"), use_container_width=True)

        top = (
            selected.groupby(["zone", "borough"], as_index=False)
            .agg(trips=("trip_count", "sum"))
            .sort_values("trips", ascending=False)
            .head(15)
        )
        st.plotly_chart(
            px.bar(top, x="trips", y="zone", color="borough", orientation="h", title="Top pickup zones"),
            use_container_width=True,
        )

with ask_tab:
    st.subheader("Ask the data")
    examples = [
        "Which were the top 3 pickup zones by total trips in March 2024?",
        "How did the average fare and tip percentage at JFK Airport change from January to March 2024?",
        "What are the busiest pickup hours in Midtown in February 2024?",
    ]
    chosen = st.selectbox("Example questions", examples)
    question = st.text_area("Question", value=chosen, height=90)
    if st.button("Ask", type="primary"):
        with st.spinner("Retrieving SQL rows and summaries..."):
            result = ask(question)
        if result:
            st.markdown("### Answer")
            st.write(result.get("answer"))
            st.metric("Confidence", f"{result.get('confidence', 0):.2f}")
            if result.get("sql"):
                st.markdown("### SQL")
                st.code(result["sql"], language="sql")
            if result.get("rows"):
                st.markdown("### Rows")
                st.dataframe(pd.DataFrame(result["rows"]), use_container_width=True)
            st.markdown("### Sources")
            st.json(result.get("sources", []))

with stream_tab:
    st.subheader("Kafka incremental ingestion (bonus)")
    stream = load_stream_count()
    st.metric("Streamed rows", f"{stream.get('rows', 0):,}")
    st.caption("Run `make kafka-demo` to produce events into the stream table.")
    st.json(stream)
