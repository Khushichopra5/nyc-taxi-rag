# Streamlit dashboard — bonus evidence

The dashboard is a three-tab Streamlit app:

- **Overview** — date range, borough filter, trips, average fare, tip rate, airport share, daily trend and top zones.
- **Ask** — sends a question to `POST /ask`, renders the answer, confidence, SQL, rows and cited sources.
- **Streaming bonus** — shows the Kafka/Delta stream count from `data/gold/stream_count.json`.

Run:

```bash
make up
# open http://localhost:8501
```

The app uses DuckDB directly for the KPI charts and the FastAPI service for RAG, so the dashboard never computes the decision logic itself.
