# Design decisions

- **NYC TLC 2024 Q1** — stable, public, no API key, Parquet-native, rich KPIs, and date/zone partitioning. The assignment’s air-quality question is illustrative; NYC Taxi is explicitly allowed.
- **Local Spark mode** — the assignment allows local setup; a single PySpark container is lighter and more reproducible than a multi-node cluster on a laptop. The code uses the standard DataFrame API and is cluster-compatible.
- **Delta Lake on local storage by default** — the assignment says Delta/Iceberg with MinIO optional. Local Delta avoids an external dependency; the Spark session still supports S3A via `USE_LOCAL_DELTA=0` and `MINIO_*`.
- **DuckDB over Trino** — no extra distributed service; read-only SQL with a strict allow-list and LIMIT injection.
- **Qdrant** — small collection, cosine distance, payload metadata for citations.
- **BGE-small** — CPU-friendly embeddings; Ollama `qwen2.5:3b-instruct` for answers with a `llama3.2:1b` fallback.
- **Deterministic SQL planner + LLM** — numeric questions use safe, parameterized SQL templates; the LLM composes the answer from SQL rows and retrieved summaries. This avoids LLM-generated SQL breaking the demo and keeps numeric answers reproducible.
- **Great Expectations on a sample** — fast, stable Pandas execution; full-data Spark assertions cover critical keys. A critical failure stops the Prefect DAG before gold.
- **Prefect DAG** — the assignment mentions a “pipeline DAG” for the GE bonus but does not prescribe Airflow, Prefect or another tool. Prefect provides visible task dependencies and the quality gate; it runs in ephemeral local mode.
- **Kafka** — a bounded replay demonstrates incremental ingestion without turning the demo into an unbounded stream; checkpointing prevents replay on restart.
- **Streamlit** — fastest path to a KPI + Ask dashboard; it calls the API for RAG and DuckDB for charts.
- **No hard-coded answers** — the SQL planner is generic (month/zone/intent), and the engine does not know specific answer values.
