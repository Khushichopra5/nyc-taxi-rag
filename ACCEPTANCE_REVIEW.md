# Acceptance review — PDF requirement cross-check

**Date:** 2026-12-10  
**Repo:** https://github.com/Khushichopra5/nyc-taxi-rag  
**Reviewer:** OpenCode coding agent, against the shared Data Engineer assignment PDF.

Status: **PASS** for every required item and all three bonuses, with the optional-MinIO caveat noted below.

---

## Requirement matrix

| PDF requirement | Status | Evidence |
|---|---|---|
| Docker Compose (or local) with Spark/PySpark + MinIO optional + Qdrant + FastAPI | **PASS** | `docker-compose.yml`: Qdrant, Ollama, FastAPI, dashboard, Spark/pipeline. Optional `minio`/`minio-init` profile. Local Delta default is allowed by the PDF's “local + MinIO optional” wording. |
| Verify container health via `/health` | **PASS** | `GET /health` returns `ok: true`, `degraded: false`; DuckDB 20,499 / Qdrant 20,499 / Ollama model present. |
| Choose one open dataset | **PASS** | NYC TLC Yellow Taxi 2024 Q1 + official zone lookup. |
| ELT load → clean → transform → Delta | **PASS** | `pipeline/spark/bronze.py`, `silver.py`, `gold.py`; full Q1 run completed through Prefect. |
| Partition by date or region | **PASS** | Silver and gold Delta tables partitioned by `pickup_date`. |
| At least 3 Great Expectations tests | **PASS** | 7 checks in `pipeline/quality/expectations.py`; GE report `success: true`, `warnings: []`. |
| Gold tables with KPIs | **PASS** | 20,499 `taxi_daily_zone`; 688 `taxi_daily_borough`; 235,225 `taxi_hourly` rows. |
| Expose gold via Trino/DuckDB | **PASS** | DuckDB read-only views in `api/db/duckdb_client.py`; SQL guard allow-list. |
| Embeddings for textual/summary content | **PASS** | 20,499 daily-zone summaries embedded with `BAAI/bge-small-en-v1.5`. |
| Qdrant metadata: table, row_id, summary | **PASS** | Point payload includes `table_name`, `row_id`, `summary`, date, zone, borough and metrics. |
| `/ask` FastAPI endpoint | **PASS** | `POST /ask` returns `answer`, `sources`, `confidence`, `sql`, `rows`, `latency_ms`. |
| Hybrid search (SQL + vector) | **PASS** | Deterministic SQL planner + Qdrant retrieval, merged into one context. |
| Local open-weights LLM via Ollama | **PASS** | `qwen2.5:3b-instruct` loaded; fallback `llama3.2:1b` documented. |
| Structured response with citations | **PASS** | Demo Q1/Q2 transcripts include table:row_id sources and confidence. |
| Two working queries with correct answers + citations | **PASS** | `docs/demo/transcript.md` and `demo/transcript.md`. |
| README with setup, architecture, test commands | **PASS** | `README.md`, `docs/architecture.md`, `DEPLOYMENT.md`. |
| Deliverable 1: working FastAPI RAG service | **PASS** | Local API healthy at `:8000`. |
| Deliverable 2: pipeline script | **PASS** | PySpark modules + Prefect flow. |
| Deliverable 3: screenshot or short demo | **PASS** | Short demo transcript with full JSON responses; command in `scripts/demo.py`. |
| Deliverable 4: README | **PASS** | Complete setup, architecture, API, demo and deployment docs. |
| Bonus: Kafka incremental ingestion | **PASS** | Kafka 3.9 KRaft + producer + Spark Structured Streaming; checkpointed count **1,000** from two 500-event replays. |
| Bonus: dashboard | **PASS** | Streamlit dashboard at `:8501`, HTTP 200; overview + Ask + stream tabs. |
| Bonus: GE validation inside pipeline DAG | **PASS** | Prefect flow stops before gold on critical GE failure; successful run completed. |

---

## Verified numbers

- 3 TLC months processed end-to-end.
- **20,499** daily-zone rows, **688** daily-borough rows, **235,225** hourly rows.
- **20,499** summaries and Qdrant points.
- GE: `success: true`, **no warnings**.
- Kafka: **1,000** checkpointed rows.
- API health: all green.
- Dashboard: HTTP **200**.
- Unit tests: **10 passed**.
- GitHub Actions CI: **success**.

## Demo answers

1. **Top 3 pickup zones, March 2024:** Midtown Center 159,924; Upper East Side South 152,917; JFK Airport 148,466. SQL source; confidence 0.87.
2. **JFK Jan → Mar 2024:** average fare $63.00 → $64.51; tip rate 14.6% → 14.9%. Monthly SQL + JFK summaries; confidence 0.92.

## Caveats / deliberate choices

- **Local Spark mode** is used; the PDF permits Docker Compose **or local setup**. The PySpark code is cluster-compatible.
- **Local Delta Lake** is the default; the PDF explicitly allows local storage with MinIO optional. The `minio` Compose profile is included for S3 mode, but MinIO was not runtime-tested here because the MinIO image could not be pulled in this Docker environment. The local path is the tested, documented default.
- **3B model on CPU:** first answer ~45–90 s; the 1B fallback is documented for small hosts.
- **No task answer key is hard-coded:** SQL templates are intent-based; values come from the gold tables.
- **`make` on Windows:** direct Docker commands are documented in README; Kafka demo uses Git Bash.

## Result

No known application bugs in the required path. The full requirement set and all three bonuses are implemented, tested, documented, and committed in phase-based history.
