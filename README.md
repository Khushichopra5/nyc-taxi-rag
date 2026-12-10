# NYC Taxi Data-to-Insight RAG

A local, open-source **data-to-insight** system that turns NYC yellow-taxi trip records into cited natural-language answers.

**Stack:** PySpark · Delta Lake · DuckDB · Qdrant · BGE embeddings · Ollama (Qwen 2.5) · FastAPI · Great Expectations · Prefect · Streamlit · Kafka (bonus)

## Project documents

- [PLAN.md](PLAN.md) — approved architecture and scope
- [CHECKLIST.md](CHECKLIST.md) — phase-wise execution record
- [ACCEPTANCE_REVIEW.md](ACCEPTANCE_REVIEW.md) — PDF requirement-by-requirement review
- [DEPLOYMENT.md](DEPLOYMENT.md) — local and single-VM deployment

---

## What it does

1. Downloads **NYC TLC yellow-taxi records for 2024 Q1** and the official taxi-zone lookup.
2. Runs a PySpark ELT pipeline: **bronze → silver → gold** Delta tables, partitioned by `pickup_date`.
3. Applies **Great Expectations** checks before gold is built.
4. Exposes gold KPIs through **DuckDB**.
5. Generates natural-language summaries for each daily-zone row, embeds them with **BGE-small**, and indexes them in **Qdrant**.
6. Answers questions through **`POST /ask`** using **hybrid retrieval**:
   - a guarded, deterministic SQL planner for numeric questions;
   - Qdrant vector search for semantic context;
   - **Ollama `qwen2.5:3b-instruct`** for the final answer, citations and confidence.
7. Ships a **Streamlit dashboard**, a **Kafka → Spark Structured Streaming** demo, and a **Prefect DAG** with a GE quality gate.

### Verified run

- 3 TLC months processed end-to-end through Prefect.
- **20,499** daily-zone rows, **688** daily-borough rows, **235,225** hourly rows.
- **20,499** summaries embedded and indexed in Qdrant.
- Kafka bonus: two **500-event** replays; checkpointed Delta count reached **1,000 rows**.
- `/health`: DuckDB, Qdrant, Ollama and storage all green.
- Unit tests: **10 passed**.

---

## Architecture

```mermaid
flowchart LR
  TLC[NYC TLC Parquet + zone lookup] --> Bronze[Bronze Delta]
  Bronze --> Silver[Silver Delta]
  Silver --> GE[Great Expectations]
  GE --> Gold[Gold KPIs]
  Gold --> DuckDB[DuckDB read-only]
  Gold --> Summaries[Daily-zone summaries]
  Summaries --> BGE[BGE-small embeddings]
  BGE --> Qdrant[Qdrant]
  Question --> API[FastAPI /ask]
  API --> Planner[SQL planner + guard]
  Planner --> DuckDB
  API --> Vector[Vector search]
  Vector --> Qdrant
  DuckDB --> Context
  Qdrant --> Context
  Context --> Ollama[Ollama Qwen 2.5 3B]
  Ollama --> Answer[answer + sources + confidence]
  Gold --> Dashboard[Streamlit]
  API --> Dashboard
  Kafka[Kafka producer] --> Stream[Spark Structured Streaming]
  Stream --> Bronze
```

See [`docs/architecture.md`](docs/architecture.md) and [`docs/decisions.md`](docs/decisions.md).

---

## Dataset

**NYC TLC Yellow Taxi Trip Records, January–March 2024**, plus the official taxi-zone lookup.

- Millions of trips; Parquet source; no API key.
- Partitioned by `pickup_date`.
- Dataset maximum date is **2024-03-31**; “last month” means **March 2024**, not the wall-clock month.
- Raw data, Delta tables and model caches are **not committed** (`data/` is gitignored).

Why NYC Taxi: stable public Parquet, rich KPIs, date/zone partitioning, and generated summaries provide strong RAG context. The assignment allows NYC Taxi explicitly.

---

## Quick start

Prerequisites: Docker Desktop with **8 GB RAM minimum** (12 GB recommended), Docker Compose v2.

```bash
cp .env.example .env

# 1. Start Qdrant and run the full pipeline (downloads the data)
make pipeline

# 2. Start Ollama, the API and the dashboard
make up
```

Open:

- API docs: http://localhost:8000/docs
- Dashboard: http://localhost:8501
- Health: http://localhost:8000/health

The first `make up` pulls `qwen2.5:3b-instruct`; this can take several minutes. On a CPU-only machine the first answer may take 60–90 seconds. The `llama3.2:1b` fallback is documented in `.env.example`/deployment notes.

### Optional MinIO path

Local Delta is the default. To run the same pipeline against MinIO:

```bash
docker compose --profile minio up -d minio minio-init
# set these in .env, then rerun the pipeline:
# USE_LOCAL_DELTA=0
# MINIO_ENDPOINT=http://minio:9000
make pipeline
```

The Spark session writes Delta to `s3a://lakehouse/...` and still writes local Parquet snapshots for DuckDB. If MinIO is not available in your environment, keep the default local path.

### Windows / no `make`

The Makefile assumes a Unix shell. On Windows, use the Docker commands directly:

```powershell
docker compose up -d qdrant
docker compose run --rm --build pipeline python -m pipeline.flow
docker compose up -d --build ollama ollama-init api dashboard
python scripts/demo.py
```

Unit tests:

```powershell
docker compose run --rm --build pipeline pytest -q
```

For the Kafka demo on Windows, run `scripts/kafka_demo.sh` through **Git Bash**, not WSL bash (WSL may not have Docker Desktop integration).

### Useful commands

```bash
make data        # start Qdrant only
make pipeline    # download + Spark ELT + GE + summaries + Qdrant index
make quality     # run the GE checkpoint on the silver sample
make index       # rebuild summaries + Qdrant vectors
make up          # Ollama + API + dashboard (plus Qdrant)
make demo        # two cited questions, writes docs/demo/transcript.md
make kafka-demo  # Kafka producer + Structured Streaming bonus
make test        # pytest in the pipeline image
make down        # stop containers
make clean       # stop and remove volumes
```

---

## API

### `POST /ask`

```bash
curl -s http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"q":"Which were the top 3 pickup zones by total trips in March 2024?"}' | jq
```

Response shape:

```json
{
  "answer": "The top 3 pickup zones by total trips in March 2024 were: ...",
  "sources": [
    {
      "table": "gold.taxi_daily_zone",
      "row_id": "aggregate:Top 3 zones by trips, March 2024",
      "summary": "SQL aggregate over gold.taxi_daily_zone ..."
    }
  ],
  "confidence": 0.87,
  "sql": "SELECT ...",
  "rows": [
    {"zone": "Midtown Center", "borough": "Manhattan", "trips": 159924.0, "avg_fare": 16.27}
  ],
  "latency_ms": 76373
}
```

### `GET /health`

Checks DuckDB gold tables, Qdrant points, the Ollama model and storage mode. Returns `ok`, `degraded`, per-dependency checks and the API version.

### `GET /examples`

Returns the demo questions.

---

## Two worked questions

Recorded in [`docs/demo/transcript.md`](docs/demo/transcript.md):

**Q1 — Top 3 pickup zones by trips in March 2024**

> Midtown Center (Manhattan) 159,924 trips; Upper East Side South (Manhattan) 152,917; JFK Airport (Queens) 148,466.

- SQL aggregate over `gold.taxi_daily_zone`
- Source: `gold.taxi_daily_zone:aggregate:Top 3 zones by trips, March 2024`
- Confidence: **0.87**

**Q2 — JFK average fare and tip percentage, January → March 2024**

> Average fare increased from **$63.00** to **$64.51**; tip percentage remained around **14.6% → 14.9%**.

- SQL monthly trend + JFK daily summaries
- Sources: SQL aggregate plus JFK daily-zone rows
- Confidence: **0.92**

---

## Data quality

Great Expectations runs on a bounded silver sample (critical full-data checks are Spark-side):

| Check | Expectation |
|---|---|
| Schema | Required columns present |
| Keys | `pickup_ts` non-null |
| Fare | `0 ≤ fare_amount ≤ 1000` |
| Distance | `0 ≤ trip_distance ≤ 200` |
| Passengers | `0 ≤ passenger_count ≤ 8` (mostly) |
| Payment | `payment_type ∈ {1..6}` (mostly) |
| Rows | Sample > 1,000 |

A critical failure stops the Prefect DAG before gold. The latest report is at [`docs/ge/latest.json`](docs/ge/latest.json) / [`docs/ge/index.html`](docs/ge/index.html).

---

## Bonus work — all implemented

### 1. Kafka incremental ingestion

- Apache Kafka 3.9 KRaft broker.
- `streaming/producer.py` replays a bounded sample of silver rows as JSON at a configurable rate.
- `pipeline/spark/stream_kafka.py` reads the `taxi-trips` topic and appends to Delta `bronze/taxi_trips_stream` with a durable checkpoint.
- Verified: two **500-event** replays; `data/gold/stream_count.json` reports **1,000** rows.
- Evidence and commands: [`docs/bonus/kafka.md`](docs/bonus/kafka.md).

### 2. Streamlit dashboard

- Overview: date/borough filters, trips, average fare, tip rate, airport share, daily trend, top zones.
- Ask: calls `/ask`, shows answer, confidence, citations, SQL and rows.
- Streaming: shows the Kafka stream count.
- `http://localhost:8501`.

### 3. Great Expectations in the pipeline DAG

- Prefect flow: `download → bronze → silver → GE checkpoint → gold → summaries → embeddings`.
- The GE checkpoint raises on critical failure, so gold is never built from bad data.
- Run with `make pipeline`; see [`docs/bonus/ge_dag.md`](docs/bonus/ge_dag.md).

---

## Testing

```bash
make test
```

The suite covers:

- SQL guard: SELECT-only, allow-listed tables, single statement, automatic LIMIT.
- Deterministic planner: top zones, JFK monthly trend, busiest hours.
- Confidence bounds.

Current result: **10 passed**.

---

## Repository layout

```text
api/                 FastAPI, DuckDB, Qdrant retriever, SQL planner/guard, Ollama client
pipeline/            download, Spark bronze/silver/gold, GE, summaries, embeddings, Prefect flow, streaming
streaming/           Kafka producer
dashboard/           Streamlit app
docker/              Spark/pipeline, API and dashboard Dockerfiles
docs/                architecture, decisions, demo transcript, GE report, bonus evidence
tests/               unit tests
docker-compose.yml   core stack + streaming profile
DEPLOYMENT.md        local and single-VM deployment, reverse proxy, backups, security
```

---

## Deployment

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for:

- local Docker Compose;
- single-VM production Compose;
- reverse proxy/TLS;
- resource sizing and the lite model fallback;
- backups and security controls;
- CI.

---

## Limitations / honest notes

- **Local Spark mode** is used by default for portability; the PySpark code is cluster-compatible, and the Dockerfile can be pointed at a Spark master for a larger deployment.
- **Local Delta Lake** is the default storage. The Spark session also supports S3A/MinIO via `USE_LOCAL_DELTA=0` and `MINIO_*`; local storage removes the external dependency for the assignment.
- **Deterministic SQL planner** handles the demo intents; the LLM is used for answer composition and citations. This keeps numeric answers reliable and testable.
- The 3B model is CPU-friendly but the first answer can take 60–90 seconds; use `llama3.2:1b` on a smaller machine.
- The dashboard is a demo UI, not a multi-tenant production app.
