# Implementation Plan — NYC Taxi Data-to-Insight RAG

**Owner:** Khushi  
**Assignment:** Mini data-to-insight system with open big-data tools + an open-weights LLM + RAG API  
**Status:** **APPROVED — implementation complete**  
**Implementation note:** Spark runs in local mode and Delta Lake uses local storage by default; S3A/MinIO remains supported through `USE_LOCAL_DELTA=0` + `MINIO_*`. This follows the assignment’s “local + MinIO optional” storage allowance.

---

## 1. Executive summary

Build a local, open-source data platform that:

1. Ingests public NYC yellow-taxi trip data.
2. Cleans and transforms it with **PySpark** into **Delta Lake** tables.
3. Applies **Great Expectations** data-quality gates.
4. Builds gold KPI tables and queries them with **DuckDB**.
5. Generates natural-language summaries of gold rows, embeds them with **BGE**, and indexes them in **Qdrant**.
6. Answers natural-language questions through a **FastAPI `/ask`** endpoint using **hybrid retrieval** (DuckDB SQL + vector search) and a local **Ollama** model.
7. Returns `answer`, cited `sources`, and a heuristic `confidence`.
8. Ships a Streamlit dashboard, Kafka incremental ingestion, and a Prefect DAG as bonus work.

Dataset choice: **NYC TLC Yellow Taxi Trip Records, January–March 2024**, plus the official taxi-zone lookup. It is public, free, stable, Parquet-native, large enough to justify Spark, and rich enough for meaningful KPIs. The assignment’s air-quality example is illustrative; it explicitly allows NYC Taxi.

---

## 2. Requirement coverage matrix

| Assignment requirement | How this plan covers it | Proof / command |
|---|---|---|
| Docker Compose with Spark + MinIO + Qdrant + FastAPI | Compose services for MinIO, Spark master/worker, Qdrant, Ollama, FastAPI, Streamlit, optional Kafka | `docker compose up -d`, `docker compose ps` |
| Verify container health | `/health` checks MinIO bucket, Spark, Qdrant collection, Ollama model, DuckDB gold tables | `curl localhost:8000/health` |
| Choose one open dataset | NYC TLC yellow taxi 2024 Q1 + zone lookup | `pipeline/download.py` |
| ELT: load → clean → transform → Delta/Iceberg | PySpark bronze → silver → gold Delta tables in MinIO | `make pipeline` |
| Partition by date or region | Silver and gold partitioned by `pickup_date` | `DESCRIBE DETAIL` / MinIO layout |
| At least 3 Great Expectations tests | 6 expectations: schema, non-null keys, fare range, distance range, passenger range, row count | `make quality` / GE checkpoint |
| Gold KPIs | Daily-zone, daily-borough, hourly, payment-mix KPIs | `gold.taxi_daily_zone`, etc. |
| Expose via Trino or DuckDB | DuckDB read-only SQL over gold Delta/Parquet | `make sql`, API SQL tool |
| Embeddings for text/summaries | Deterministic summaries of gold rows embedded with `BAAI/bge-small-en-v1.5` | `make index` |
| Qdrant metadata: table, row_id, summary | Payload: `table_name`, `row_id`, `summary`, `date`, `zone`, `borough`, metrics | Qdrant collection inspection |
| `/ask` FastAPI endpoint | `POST /ask` with structured response | `curl` / Swagger |
| Hybrid search (SQL + vector) | Intent router, guarded SQL planner, Qdrant vector retrieval, merged context | `/ask` response includes `sql`, `rows`, `sources` |
| Local LLM via Ollama/vLLM | `qwen2.5:3b-instruct` through Ollama; 1B fallback profile | `ollama list` |
| Structured answer | `answer`, `sources`, `confidence`; plus optional `sql`, `rows` | API contract below |
| Two working queries with answers + citations | Demo query set with recorded outputs and screenshots | `make demo`, `demo/*.png` |
| README with setup, architecture, tests | README + Mermaid diagram + commands | `README.md` |
| Deliverable 1: working FastAPI RAG service | API container + `/ask` | `docker compose up api` |
| Deliverable 2: pipeline notebook/script | PySpark scripts + Prefect flow | `pipeline/` |
| Deliverable 3: screenshot/short demo | Screenshots + `demo/transcript.md` | `demo/` |
| Deliverable 4: README | Full setup, architecture, test commands | `README.md` |
| Bonus: Kafka incremental ingestion | KRaft Kafka + producer + Spark Structured Streaming → Delta | `make kafka-demo` |
| Bonus: dashboard | Streamlit KPI dashboard + Ask panel | `localhost:8501` |
| Bonus: GE in pipeline DAG | Prefect flow with quality gate between silver and gold | `make flow` |

---

## 3. Dataset decision

### Primary dataset

- **NYC TLC Yellow Taxi Trip Records**, 2024-01, 2024-02, 2024-03.
- Download URLs:
  - `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet`
  - `.../yellow_tripdata_2024-02.parquet`
  - `.../yellow_tripdata_2024-03.parquet`
- **Taxi zone lookup**:
  - `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`
- Approximate volume: ~9M rows / ~150 MB Parquet. Fits a 16 GB laptop with Spark local mode and a 2 GB worker.

### Why NYC Taxi instead of OpenAQ

- Stable direct Parquet downloads; no API key or rate limit.
- Already listed as an acceptable dataset in the assignment.
- Native fit for Spark, date partitioning, and large-scale aggregation.
- Rich KPIs: trips, fares, tips, distance, duration, airport share, payment mix, zone/borough performance.
- RAG gets high-quality **generated summaries** per gold row (the assignment explicitly allows summaries instead of raw text columns).
- OpenAQ is a viable alternative but adds API-key, rate-limit, and coverage risk. The architecture keeps ingestion modular; swapping the source adapter is a documented extension.

### Time anchoring

The data covers **2024-01-01 through 2024-03-31**. Questions such as “last month” are resolved against the **dataset maximum date**, not the current wall-clock date. The API prompt and README state this clearly. This prevents incorrect 2026-relative answers.

---

## 4. Architecture

```mermaid
flowchart LR
    TLC[NYC TLC Parquet + Zone CSV] --> DL[Download / cache]
    DL --> B[Bronze Delta<br/>raw trips]
    B --> Q1[Great Expectations<br/>quality gate]
    Q1 --> S[Silver Delta<br/>clean + enriched]
    S --> G[Gold Delta<br/>daily-zone / borough / hourly]
    G --> DB[DuckDB<br/>read-only SQL]
    G --> SUM[Summary generator]
    SUM --> EMB[BGE embeddings]
    EMB --> QD[Qdrant<br/>summaries + metadata]
    Q[User question] --> API[FastAPI /ask]
    API --> ROUTE[Intent router]
    ROUTE --> SQL[Guarded text-to-SQL]
    SQL --> DB
    ROUTE --> VEC[Vector search]
    VEC --> QD
    DB --> CTX[Context builder]
    QD --> CTX
    CTX --> LLM[Ollama Qwen 2.5 3B]
    LLM --> ANS[answer + sources + confidence]
    S --> K[Kafka producer<br/>bonus]
    K --> ST[Spark Structured Streaming<br/>bonus]
    ST --> B
    G --> DASH[Streamlit dashboard<br/>bonus]
    API --> DASH
```

### Services and ports

| Service | Image / runtime | Port | Purpose |
|---|---|---|---|
| MinIO | `minio/minio` | 9000 / 9001 | S3-compatible Delta storage + console |
| MinIO init | `minio/mc` | — | Create `lakehouse` bucket |
| Spark master | custom Spark 3.5 + Delta | 7077 / 8080 | Cluster master |
| Spark worker | custom Spark 3.5 + Delta | 8081 | Executor |
| Pipeline | custom Python + PySpark + GE + Prefect | — | One-shot ETL / quality / index |
| Qdrant | `qdrant/qdrant` | 6333 / 6334 | Vector DB |
| Ollama | `ollama/ollama` | 11434 | Local LLM |
| Ollama init | `ollama/ollama` | — | Pull the selected model |
| FastAPI | custom Python | 8000 | `/ask`, `/health`, `/examples` |
| Streamlit | custom Python | 8501 | Dashboard (bonus) |
| Kafka | `bitnami/kafka` KRaft | 9092 | Streaming bonus |
| Kafka init | `bitnami/kafka` | — | Create topic |

Resource profiles:
- **Core** (no Kafka/dashboard): ~7–8 GB RAM.
- **Full + bonuses**: ~10–12 GB RAM.
- **Lite** profile: Spark `local[*]`, 1 month of data, `llama3.2:1b`; documented fallback.

---

## 5. Storage and data model

### MinIO layout

```text
s3a://lakehouse/
  bronze/yellow_trips/            # raw Parquet, ingestion metadata
  silver/yellow_trips/            # cleaned, partitioned by pickup_date
  gold/taxi_daily_zone/           # partitioned by pickup_date
  gold/taxi_daily_borough/        # partitioned by pickup_date
  gold/taxi_hourly/               # partitioned by pickup_date
  gold/taxi_summaries/            # RAG source rows
  checkpoints/kafka_trips/        # bonus streaming checkpoint
```

### Silver columns

`trip_id`, `vendor_id`, `pickup_ts`, `dropoff_ts`, `passenger_count`, `trip_distance`, `rate_code_id`, `store_and_fwd_flag`, `pickup_location_id`, `dropoff_location_id`, `payment_type`, `fare_amount`, `extra`, `mta_tax`, `tip_amount`, `tolls_amount`, `improvement_surcharge`, `total_amount`, `congestion_surcharge`, `airport_fee`, `pickup_date`, `pickup_hour`, `trip_duration_min`, `speed_mph`, `is_airport_trip`, `zone`, `borough`, `service_zone`.

Cleaning rules:
- Drop null/invalid pickup/dropoff timestamps.
- Keep duration between 1 minute and 24 hours.
- Fare and total >= 0; distance >= 0.
- Passenger count 0–8 (null allowed and flagged).
- Location IDs 1–265; unknown/0 flagged.
- Deduplicate on a deterministic `trip_id` hash.
- Exclude rows with impossible speed (> 80 mph) from speed aggregates but keep in base with a flag.

### Gold tables

**`gold.taxi_daily_zone`** — one row per `pickup_date` + `pickup_location_id`:
- `trip_count`, `avg_fare`, `avg_total`, `avg_distance`, `avg_duration_min`, `avg_speed_mph`
- `tip_pct`, `credit_card_share`, `airport_trip_count`
- `zone`, `borough`, `service_zone`

**`gold.taxi_daily_borough`** — one row per date + borough:
- trips, avg fare, avg total, tip %, airport share.

**`gold.taxi_hourly`** — one row per date + hour:
- trips, avg fare, avg duration, top zone.

**`gold.taxi_summaries`** — RAG-ready rows:
- `summary_id`, `table_name`, `row_id`, `summary`, `date`, `zone`, `borough`, `metrics_json`.
- `row_id` format: `2024-03-15|132` (date|location_id).
- Summary template example: “On 2024-03-15, JFK Airport (Queens) had 8,412 yellow-taxi trips, average fare $58.20, average distance 13.1 mi, average duration 34 min; 82% paid by credit card; 71% were airport trips.”

### Query layer

**DuckDB** is selected over Trino for a local assignment:
- No extra cluster/service.
- Native Parquet scanning.
- Delta extension where available; **fallback to Parquet snapshots** of gold tables written alongside Delta.
- Read-only connection, `LIMIT` injection, statement timeout, allow-list of tables.

If the reviewer prefers Trino, the gold tables are already in Delta and a Trino service can be added without changing the pipeline.

---

## 6. Pipeline (data foundation)

### Stage DAG

```text
download
  → bronze_ingest
  → quality_bronze (GE)
  → silver_transform
  → quality_silver (GE checkpoint)
  → gold_aggregate
  → quality_gold (GE)
  → summaries
  → embeddings
  → qdrant_index
  → smoke_check
```

### Stage details

1. **download**
   - Download 3 Parquet files + zone lookup into `data/raw/` with checksum/size checks.
   - Skip if already cached.
2. **bronze_ingest**
   - Read Parquet with PySpark.
   - Add `_ingested_at`, `_source_file`.
   - Write Delta `bronze/yellow_trips` (`mode=overwrite` for reproducibility).
3. **quality_bronze**
   - GE suite on a bounded sample; full-data Spark assertions for critical columns.
4. **silver_transform**
   - Cast types, rename columns, join zone lookup, derive date/hour/duration/speed/airport flag.
   - Deduplicate and apply cleaning rules.
   - Write Delta `silver/yellow_trips` partitioned by `pickup_date`.
5. **quality_silver**
   - GE checkpoint; fail the flow on critical failures.
6. **gold_aggregate**
   - Build the three KPI tables and write Delta.
   - Write Parquet snapshots for DuckDB fallback.
7. **quality_gold**
   - Row-count and non-null KPI checks.
8. **summaries**
   - Generate deterministic natural-language summaries for each gold daily-zone row.
   - Write `gold/taxi_summaries`.
9. **embeddings + qdrant_index**
   - Batch embed summaries with BGE; create/recreate the Qdrant collection with cosine distance.
   - Upsert points with metadata payload.
10. **smoke_check**
    - Count rows in each layer, Qdrant points, DuckDB query, and `/health`.

### Commands

```bash
make up                 # start core services
make download           # cache raw data
make pipeline           # full ELT + quality + summaries + index
make quality            # GE checkpoint only
make sql                # sample DuckDB queries
make demo               # end-to-end API demo
make down               # stop services
```

### Idempotency

- Every stage is re-runnable.
- Delta overwrite for full refreshes; append/merge for incremental Kafka.
- Qdrant collection is recreated only with `--recreate`; otherwise upsert by `summary_id`.
- Pipeline writes a `run_manifest.json` with stage status, row counts, duration, and data max date.

---

## 7. Data quality with Great Expectations

| # | Expectation | Column / scope | Failure behavior |
|---|---|---|---|
| 1 | Schema match | Silver table columns/types | Fail pipeline |
| 2 | Non-null keys | `pickup_ts`, `dropoff_ts`, `fare_amount`, `pickup_location_id` | Fail pipeline |
| 3 | Fare range | `fare_amount` between 0 and 1000 | Fail pipeline |
| 4 | Distance range | `trip_distance` between 0 and 200 | Fail pipeline |
| 5 | Passenger range | `passenger_count` between 0 and 8 | Warn + quarantine count |
| 6 | Payment type set | `payment_type` in 1–6 | Warn + map to Unknown |
| 7 | Row count | Silver rows > 100,000 | Fail pipeline |
| 8 | Gold non-null | Gold `trip_count` > 0, `pickup_date` non-null | Fail pipeline |

Implementation notes:
- GE runs on a **bounded Pandas sample** (e.g., 100k rows) for speed and stable Spark compatibility; full-data critical checks run in Spark.
- GE Data Docs are written to `docs/ge/` and served as a static file or linked in README.
- The GE checkpoint is a task in the Prefect DAG (bonus requirement).

---

## 8. AI / RAG layer (insight layer)

### 8.1 Summaries

- Deterministic templates from gold rows; no LLM in the data path.
- Include absolute values and at least one comparison (prior day or borough average) where available.
- Store one summary per daily-zone row, plus monthly city summaries for trend questions.

### 8.2 Embeddings

- Model: `BAAI/bge-small-en-v1.5` (384 dimensions, CPU-friendly).
- Batch size 64; normalize vectors.
- Qdrant collection: `taxi_summaries`, cosine distance.
- Payload:
```json
{
  "table_name": "gold.taxi_daily_zone",
  "row_id": "2024-03-15|132",
  "summary": "...",
  "date": "2024-03-15",
  "zone": "JFK Airport",
  "borough": "Queens",
  "trip_count": 8412,
  "avg_fare": 58.2
}
```

### 8.3 Question routing / hybrid retrieval

1. **Intent router**
   - Deterministic keyword pass: `top`, `how many`, `average`, `trend`, `compare`, `which`, date expressions.
   - If ambiguous, ask the LLM to classify into `aggregate`, `lookup`, or `trend`.
2. **SQL path**
   - LLM receives a compact schema + 3 few-shot examples.
   - Returns JSON `{ "sql": "...", "intent": "..." }`.
   - `sqlglot` validates: single `SELECT`/`WITH`, allowed tables only, no DDL/DML, no comments, no multiple statements.
   - Inject `LIMIT 200` and `statement_timeout`.
   - Execute through a read-only DuckDB connection.
3. **Vector path**
   - Embed the question; Qdrant top-k (default 5).
   - Optional metadata filters (date/borough/zone) extracted from the question.
4. **Context builder**
   - SQL result table (compact, max 20 rows).
   - Top vector summaries with `table:row_id`.
   - Dataset date range and metric definitions.
5. **LLM answer**
   - Ollama `qwen2.5:3b-instruct` (primary), `llama3.2:1b` fallback.
   - System prompt: answer only from context; cite `table:row_id`; say “insufficient evidence” when context is missing; return JSON.
   - Validate that every citation exists in the context; drop or repair invalid citations.
6. **Confidence**
   - Heuristic: `0.4 * normalized_vector_score + 0.3 * sql_success + 0.3 * citation_grounding`.
   - Clamp 0.05–0.95; explain in README that it is a retrieval/grounding score, not a calibrated probability.

### 8.4 API contract

**`POST /ask`**

Request:
```json
{
  "q": "Which were the top 3 pickup zones by total trips in March 2024?",
  "top_k": 5,
  "debug": false
}
```

Response:
```json
{
  "answer": "JFK Airport, LaGuardia Airport and Upper East Side South were the top three pickup zones in March 2024.",
  "sources": [
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "2024-03-31|132",
      "summary": "On 2024-03-31, JFK Airport ..."
    },
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "aggregate:2024-03-01..2024-03-31",
      "summary": "SQL aggregate over gold.taxi_daily_zone"
    }
  ],
  "confidence": 0.87,
  "sql": "SELECT ...",
  "rows": [{"zone": "JFK Airport", "trips": 210345}],
  "latency_ms": 4200
}
```

**Other endpoints**
- `GET /health` — dependency checks and row counts.
- `GET /examples` — sample questions with expected citation shape.
- `GET /metrics` — request count, average latency, fallback count (optional).
- `POST /admin/reindex` — optional, disabled by default.

Errors: `400` empty question, `422` schema, `503` dependency unavailable, `504` LLM timeout.

### 8.5 Guardrails

- SQL allow-list and read-only DuckDB.
- No arbitrary code execution; no shell from model output.
- Prompt-injection defense: retrieved summaries are data, not instructions; system prompt explicitly says so.
- Row and token budgets.
- No PII: TLC data is public and anonymized.
- Logs include question ID, latency, source counts; no secrets.

---

## 9. Dashboard (bonus)

Streamlit app with three tabs:
1. **Overview** — date range, total trips, average fare, tip %, airport share; daily trend chart.
2. **Zones** — top pickup zones, borough comparison, table.
3. **Ask** — question box calling `/ask`; render answer, confidence, citations, SQL, and rows.
4. **Streaming** (bonus) — Kafka event count and latest streamed rows.

If Streamlit is not preferred, Grafana can replace it; Streamlit is faster for a RAG demo.

---

## 10. Bonus work

### B1. Kafka incremental ingestion

- KRaft single-broker Kafka; topic `taxi-trips`.
- Producer replays a bounded sample of silver rows as JSON events at ~50 events/sec.
- Spark Structured Streaming reads Kafka, parses schema, adds `_stream_ingested_at`, writes Delta `bronze/taxi_trips_stream` with checkpoint in MinIO.
- `make kafka-demo`:
  1. starts Kafka,
  2. creates topic,
  3. runs producer for 30 seconds,
  4. shows streamed row count via DuckDB/Spark,
  5. stops producer, leaves the stream table.
- Acceptance: row count increases; checkpoint is durable; restart does not duplicate the same offsets.

### B2. Dashboard

- Streamlit as above; screenshot in `demo/dashboard.png`.
- Uses DuckDB for KPIs and the API for Ask.

### B3. Great Expectations in the pipeline DAG

- Prefect flow:
```text
download → bronze → validate_silver → silver → validate_silver_gate → gold → summaries → index
```
- `validate_silver_gate` raises on critical failures, so gold never builds from bad data.
- Prefect run logs and GE Data Docs linked in README.
- If Prefect is too heavy, the fallback is a Makefile DAG with explicit stage dependencies; Prefect is the primary plan.

---

## 11. Testing and acceptance

### Automated tests

| Layer | Test | Command |
|---|---|---|
| Unit | SQL guard blocks DML/DDL/multiple statements | `pytest tests/test_sql_guard.py` |
| Unit | Citation normalization and confidence bounds | `pytest tests/test_citations.py` |
| Unit | Intent router cases | `pytest tests/test_router.py` |
| Integration | Qdrant collection count / payload shape | `pytest tests/test_qdrant.py` |
| Integration | DuckDB gold table counts | `pytest tests/test_duckdb.py` |
| API | `/health` and `/ask` schema | `pytest tests/test_api.py` |
| Data | GE checkpoint | `make quality` |
| E2E | Two demo questions return cited answers | `make demo` |

### Two working queries (to record after data load)

1. **“Which were the top 3 pickup zones by total trips in March 2024?”**
   - Expected evidence: `gold.taxi_daily_zone` aggregate, March 2024.
   - Required response: ranked zones, SQL/rows, cited table + row IDs, confidence.
2. **“How did the average fare and tip percentage at JFK Airport change from January to March 2024?”**
   - Expected evidence: monthly aggregates + vector summaries for JFK.
   - Required response: Jan vs Mar values, direction, citations, confidence.

A third optional query: “What are the busiest pickup hours in Midtown in February 2024?”

### Acceptance checklist

- [ ] `docker compose up -d` starts all core services.
- [ ] `/health` returns `ok: true` and all dependency checks.
- [ ] `make pipeline` completes and row counts are logged.
- [ ] Delta tables exist in MinIO and are partitioned by date.
- [ ] GE suite has at least 3 passing expectations; failure stops the DAG.
- [ ] Gold KPIs are queryable in DuckDB.
- [ ] Qdrant has one point per summary with metadata.
- [ ] `/ask` returns `answer`, `sources`, `confidence`.
- [ ] Two demo questions have correct answers + citations + screenshots.
- [ ] README covers setup, architecture, commands, limitations.
- [ ] Bonus: Kafka stream increments a Delta table.
- [ ] Bonus: Streamlit dashboard works.
- [ ] Bonus: GE is wired into the Prefect DAG.

### Performance targets

- Pipeline: < 10 minutes on 16 GB RAM / 8 cores for 3 months.
- `/ask`: < 30 seconds on CPU with the 3B model; < 10 seconds with GPU or 1B fallback.
- Qdrant search: < 100 ms for top-5.
- DuckDB aggregate: < 2 seconds on gold tables.

---

## 12. Proposed repository structure

```text
Khushi-Data-Engineer-Assignment/
  README.md
  PLAN.md
  CHECKLIST.md
  .env.example
  .gitignore
  Makefile
  docker-compose.yml
  docker-compose.lite.yml
  docker/
    spark/Dockerfile
    api/Dockerfile
    pipeline/Dockerfile
  pipeline/
    download.py
    spark/
      bronze.py
      silver.py
      gold.py
      stream_kafka.py
    quality/
      expectations.py
      run_checkpoint.py
    summaries.py
    embeddings.py
    flow.py                 # Prefect DAG
    manifest.py
  api/
    main.py
    config.py
    schemas.py
    health.py
    rag/
      router.py
      sql_agent.py
      sql_guard.py
      retriever.py
      context.py
      llm.py
      citations.py
      confidence.py
    db/
      duckdb_client.py
      qdrant_client.py
  dashboard/
    app.py
  kafka/
    producer.py
  scripts/
    smoke.sh
    demo_queries.py
  tests/
  docs/
    architecture.md
    decisions.md
    demo.md
    ge/
  demo/
    ask_q1.png
    ask_q2.png
    dashboard.png
    transcript.md
  data/                     # gitignored
```

---

## 13. Execution phases and gates

No calendar-day commitment. Work is ordered by dependency so every assignment point is covered before polish.

### Phase A — Foundation

1. Repo scaffold, Compose core, `.env.example`, Makefile.
2. MinIO bucket + Spark/Delta image + Qdrant + FastAPI health.
3. Download/cache NYC TLC data.
4. Bronze + silver + date partitioning.
5. GE suite + checkpoint.
6. Gold tables + DuckDB.
7. README skeleton + architecture diagram.

**Gate A:** `make pipeline` succeeds; gold tables queryable; `/health` green.

### Phase B — Insight layer

1. Summary generation + `gold.taxi_summaries`.
2. BGE embeddings + Qdrant index.
3. SQL guard + deterministic/LLM SQL planner + vector retriever.
4. Ollama integration + `/ask` + citations + confidence.
5. Two demo queries, screenshots, transcript.
6. README completion.

**Gate B:** two `/ask` queries return correct cited answers; `make demo` green.

### Phase C — Bonus end-to-end

1. Kafka producer + Spark Structured Streaming + durable checkpoint.
2. Streamlit dashboard, including a streaming panel.
3. Prefect DAG with GE gate that blocks gold on failure.
4. Bonus evidence and docs.

**Gate C:** all three bonuses pass the acceptance checklist.

### Phase D — Deployment and delivery

1. Production-oriented Compose overrides, restart policies, volumes, healthchecks.
2. Single-VM deployment guide, reverse proxy, firewall, backups, secrets handling.
3. CI build/test workflow.
4. Public repo verification and final demo.

**Gate D:** a clean checkout can be deployed with the documented commands; no secrets or data files in git.

---

## 14. Deployment plan

### Local (primary assignment deliverable)

```bash
cp .env.example .env
make up          # MinIO, Spark, Qdrant, Ollama, API
make pipeline    # download + ELT + GE + summaries + index
make demo        # /ask evidence
```

- All services run in Docker Compose.
- Data and generated artifacts stay in named volumes / `data/` (gitignored).
- `/health` proves dependencies are ready.

### Single-VM deployment (deployable end state)

Target: Ubuntu 22.04/24.04 VM, 8 vCPU / 32 GB RAM (16 GB works with the lite profile), Docker Engine + Compose plugin.

1. Clone the public repo and create `.env` from `.env.example`.
2. Pull images and start:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
3. Run the pipeline once:
   ```bash
   docker compose run --rm pipeline python -m pipeline.flow
   ```
4. Expose only the API and dashboard through a reverse proxy (Caddy/Nginx) with TLS.
5. Keep MinIO, Qdrant and Ollama on the private Docker network; expose their ports only for local debugging.
6. Persist named volumes for MinIO, Qdrant, Ollama and app data; back up MinIO and Qdrant.
7. Pre-pull the LLM and BGE model during image/VM setup; use the 1B fallback on CPU-only hosts.

### Production controls

- `.env` only; no credentials in git.
- API key or reverse-proxy auth for a public demo; rate limiting and request timeouts.
- Read-only DuckDB, SQL allow-list, row limits.
- Structured logs, `/health`, container restart policies.
- CI workflow: Python tests + Docker build; optional image publish.
- No raw TLC data, generated Parquet/Delta, model caches or `.env` in the repo.

### Portability notes

- No host path assumptions; everything is relative to `/app` or env vars.
- Delta on MinIO is the storage source of truth; DuckDB Parquet snapshots are a query/fallback layer.
- Kafka is a Compose profile so the core stack remains deployable without it.
- If a managed vector DB is preferred, Qdrant can be swapped; the retrieval interface stays the same.

---

## 15. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Spark + Delta + MinIO S3A configuration | Pipeline blocked | Custom Spark image with pinned Delta/Hadoop-AWS jars; local-volume fallback documented |
| Ollama 3B slow on CPU | `/ask` latency | Quantized 3B, 120s timeout, `llama3.2:1b` lite profile, deterministic fallback answer if LLM unavailable |
| GE + Spark compatibility | Quality gate friction | Run GE on bounded Pandas sample; full-data Spark assertions for critical checks |
| DuckDB Delta extension issues | SQL layer blocked | Write Parquet snapshots of gold tables and query those |
| Kafka resource usage | Full stack memory pressure | Compose profile `streaming`; core runs without Kafka |
| Data download blocked/large | Pipeline delay | Cache download; 1-month fallback; checksum and retry |
| Windows bind-mount performance | Slow Spark | Named volumes; no large bind mounts for Spark work dirs |
| Port conflicts | Startup failure | Configurable `.env` ports; documented defaults |
| LLM hallucination / bad SQL | Wrong answers | SQL guard, context-only prompt, citation validation, confidence, fallback “insufficient evidence” |
| Qdrant re-index duplication | Duplicate sources | Deterministic `summary_id` upsert; recreate flag |

---

## 16. Approved decisions (scope lock)

**Status: APPROVED on 2026-12-10.**

1. **Dataset:** NYC TLC Yellow Taxi 2024 Q1 + zone lookup.
2. **LLM:** `qwen2.5:3b-instruct` primary; `llama3.2:1b` lite fallback.
3. **Bonus scope:** implement **all three bonuses end-to-end** — Kafka incremental ingestion, Streamlit dashboard, GE inside the pipeline DAG.
4. **Orchestrator:** the assignment PDF mentions only a **“pipeline DAG”** in the GE bonus; it does **not** prescribe Airflow, Prefect or another tool. Prefect is the approved concrete DAG implementation.
5. **Dashboard:** Streamlit.
6. **Data window:** 2024 Q1.
7. **Public repository:** https://github.com/Khushichopra5/nyc-taxi-rag (public, created with Khushi's GitHub token).
8. **Deployment target:** local Docker Compose first, with a documented single-VM production Compose path.

Execution follows `CHECKLIST.md`; phases are gated, not day-bound.
