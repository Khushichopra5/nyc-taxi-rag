# Execution Checklist — NYC Taxi Data-to-Insight RAG

**Project:** Khushi Data Engineer Assignment  
**Plan:** [PLAN.md](./PLAN.md)  
**Rule:** Complete phases in order. Do not start a phase until the previous gate is green.

> **Implementation status (2026-12-10):** all phases executed. The checkboxes are retained as the execution record; verified results are in [README.md](./README.md), [docs/demo/transcript.md](docs/demo/transcript.md) and [docs/bonus/](docs/bonus/).

---

## Phase 0 — Approval and scope lock

- [x] Review and approve `PLAN.md`.
- [x] Confirm dataset: NYC TLC Yellow Taxi 2024 Q1.
- [x] Confirm LLM: `qwen2.5:3b-instruct` (fallback `llama3.2:1b`).
- [x] Confirm all three bonuses are in scope.
- [x] Confirm Docker Desktop resources: at least 8 GB RAM (12 GB recommended).
- [x] Confirm ports: `8000`, `8501`, `9000/9001`, `6333`, `11434`, `9092`, `8080`.
- [x] Public repo: https://github.com/Khushichopra5/nyc-taxi-rag

**Gate:** User says “approved”. No code before this.

---

## Phase 1 — Project scaffold and local infrastructure

### 1.1 Repository scaffold

- [ ] Create `README.md` (setup, architecture, commands, status).
- [ ] Create `.env.example` with all ports, model names, MinIO credentials, dataset window.
- [ ] Create `.gitignore` (`data/`, `.env`, `__pycache__`, `.pytest_cache`, `node_modules`, `.venv`, `demo/*.tmp`).
- [ ] Create `Makefile` targets:
  - `up`, `down`, `logs`, `download`, `pipeline`, `quality`, `index`, `api`, `dashboard`, `kafka-demo`, `demo`, `test`.
- [ ] Create directory skeleton from `PLAN.md` §12.
- [ ] Initialize git and make the first commit (`chore: scaffold project`).

### 1.2 Docker Compose core

- [ ] Add `minio` + `minio-init` (bucket `lakehouse`).
- [ ] Add Spark master/worker with pinned Spark 3.5 + Delta + Hadoop-AWS jars.
- [ ] Add Qdrant with persistent volume.
- [ ] Add Ollama + model-init service.
- [ ] Add FastAPI service with `/health`.
- [ ] Add healthchecks for MinIO, Qdrant, Ollama, API.
- [ ] Add `docker-compose.lite.yml` (Spark local, 1 month, 1B model).

### 1.3 Health endpoint

- [ ] `/health` checks MinIO bucket, Qdrant collection, Ollama model, DuckDB gold tables.
- [ ] Return `{ ok, checks, version }`.
- [ ] `docker compose up -d` and `curl localhost:8000/health` are green.

**Gate:** all core containers healthy; `/health` returns `ok: true`.

---

## Phase 2 — Data acquisition and ELT

### 2.1 Download

- [ ] `pipeline/download.py` downloads:
  - `yellow_tripdata_2024-01.parquet`
  - `yellow_tripdata_2024-02.parquet`
  - `yellow_tripdata_2024-03.parquet`
  - `taxi_zone_lookup.csv`
- [ ] Cache to `data/raw/` with size/checksum checks.
- [ ] Skip download when files already exist.
- [ ] Record source URLs and max date in `data/raw/manifest.json`.

### 2.2 Bronze

- [ ] `pipeline/spark/bronze.py` reads Parquet.
- [ ] Add `_ingested_at`, `_source_file`.
- [ ] Write Delta `s3a://lakehouse/bronze/yellow_trips`.
- [ ] Validate row count > 1,000,000.

### 2.3 Silver

- [ ] Cast timestamp/date/decimal columns.
- [ ] Join zone lookup on `PULocationID`.
- [ ] Derive `pickup_date`, `pickup_hour`, `trip_duration_min`, `speed_mph`, `is_airport_trip`.
- [ ] Apply cleaning rules from `PLAN.md` §5.
- [ ] Deduplicate with deterministic `trip_id`.
- [ ] Write Delta `s3a://lakehouse/silver/yellow_trips` partitioned by `pickup_date`.
- [ ] Verify partition count for 90 days.

### 2.4 Gold

- [ ] `gold.taxi_daily_zone`.
- [ ] `gold.taxi_daily_borough`.
- [ ] `gold.taxi_hourly`.
- [ ] Write Delta + Parquet snapshots for DuckDB.
- [ ] Verify all three tables have rows and no null keys.

**Gate:** `make pipeline` reaches gold; row counts logged; Delta tables visible in MinIO.

---

## Phase 3 — Great Expectations quality gates

- [ ] Add `great_expectations` to pipeline image.
- [ ] Create suite `silver_trips` with:
  - [ ] schema columns match;
  - [ ] non-null keys;
  - [ ] `fare_amount` 0–1000;
  - [ ] `trip_distance` 0–200;
  - [ ] `passenger_count` 0–8;
  - [ ] `payment_type` in 1–6;
  - [ ] row count > 100,000.
- [ ] Run GE on a bounded Pandas sample; run full-data critical checks in Spark.
- [ ] Generate Data Docs to `docs/ge/`.
- [ ] Make the critical checkpoint fail the pipeline.
- [ ] Add `make quality` target.
- [ ] Record pass/fail output in README.

**Gate:** `make quality` passes; intentionally bad sample fails.

---

## Phase 4 — DuckDB query layer and gold verification

- [ ] Add DuckDB client with read-only connection.
- [ ] Register/attach gold Delta or Parquet snapshots.
- [ ] Create allow-listed views:
  - `gold_taxi_daily_zone`
  - `gold_taxi_daily_borough`
  - `gold_taxi_hourly`
- [ ] Add SQL guard: SELECT/WITH only, no DDL/DML, single statement, row limit.
- [ ] Write three acceptance queries:
  - top zones by trips in March 2024;
  - monthly JFK fare/tip trend;
  - busiest hours in Midtown.
- [ ] Save results to `docs/gold_queries.md`.

**Gate:** all three queries return expected shapes; SQL guard rejects `DROP`, `DELETE`, multiple statements.

---

## Phase 5 — Summaries, embeddings, Qdrant

### 5.1 Summaries

- [ ] Build one deterministic summary per `gold.taxi_daily_zone` row.
- [ ] Include date, zone, borough, trips, average fare, distance, duration, tip %, airport share.
- [ ] Write `gold.taxi_summaries`.
- [ ] Verify one row per daily-zone key and no null summaries.

### 5.2 Embeddings

- [ ] Install `sentence-transformers`.
- [ ] Load `BAAI/bge-small-en-v1.5`.
- [ ] Batch embed summaries (64/batch), normalize vectors.
- [ ] Verify 384 dimensions and no empty vectors.

### 5.3 Qdrant

- [ ] Create collection `taxi_summaries` with cosine distance.
- [ ] Upsert points with payload:
  - `table_name`, `row_id`, `summary`, `date`, `zone`, `borough`, metrics.
- [ ] Add `--recreate` mode for clean rebuilds.
- [ ] Verify point count equals summary count.
- [ ] Run a top-5 vector search for “JFK airport trips” and inspect payloads.

**Gate:** Qdrant count matches summaries; a manual search returns relevant JFK/Queens rows.

---

## Phase 6 — RAG API and local LLM

### 6.1 SQL agent

- [ ] Build schema prompt with tables/columns + 3 few-shot examples.
- [ ] Ask Ollama for JSON `{sql, intent}`.
- [ ] Parse with `sqlglot`; enforce SELECT-only, allow-listed tables, single statement.
- [ ] Inject `LIMIT 200` and timeout.
- [ ] Execute via DuckDB read-only.
- [ ] Return rows + SQL for citations.

### 6.2 Vector retrieval

- [ ] Embed question with BGE.
- [ ] Qdrant top-k search (default 5).
- [ ] Extract optional date/borough/zone filters from the question.
- [ ] Return summaries + metadata.

### 6.3 Answer generation

- [ ] Ollama chat with `qwen2.5:3b-instruct`.
- [ ] System prompt: context-only answers, cite `table:row_id`, say “insufficient evidence” when missing.
- [ ] Validate citations against context; drop invalid citations.
- [ ] Compute confidence: vector score + SQL success + citation grounding.
- [ ] Add deterministic fallback answer if Ollama is unavailable.

### 6.4 API

- [ ] `POST /ask` request/response schema.
- [ ] `GET /health`.
- [ ] `GET /examples`.
- [ ] `GET /metrics` (optional).
- [ ] Error handling: 400/422/503/504.
- [ ] Structured logs with request ID, latency, source count.

**Gate:** `/ask` returns correct cited answers for the two demo questions.

---

## Phase 7 — Validation, docs, and demo

- [ ] Unit tests for SQL guard, citations, confidence, router.
- [ ] Integration tests for Qdrant, DuckDB, `/health`, `/ask`.
- [ ] `pytest` green.
- [ ] Run `make demo` end-to-end.
- [ ] Record two query transcripts with answers, citations, confidence, latency.
- [ ] Capture screenshots:
  - `demo/ask_q1.png`
  - `demo/ask_q2.png`
  - `demo/dashboard.png`
  - `demo/ge_docs.png`
- [ ] README:
  - [ ] setup steps;
  - [ ] architecture diagram;
  - [ ] test commands;
  - [ ] two worked queries;
  - [ ] limitations and design decisions;
  - [ ] bonus sections.
- [ ] `docs/decisions.md` for judgment calls and fallbacks.

**Gate:** a new user can follow README from clean clone to working `/ask`.

---

## Phase 8 — Bonus 1: Kafka incremental ingestion

- [ ] Add Kafka KRaft service under Compose profile `streaming`.
- [ ] Create topic `taxi-trips`.
- [ ] `kafka/producer.py` replays bounded silver rows as JSON at ~50 events/sec.
- [ ] `pipeline/spark/stream_kafka.py`:
  - [ ] read Kafka;
  - [ ] parse schema;
  - [ ] write Delta `bronze/taxi_trips_stream`;
  - [ ] checkpoint to MinIO.
- [ ] `make kafka-demo` produces for 30 seconds and prints before/after counts.
- [ ] Restart stream and verify no duplicate offsets.
- [ ] Document in README + dashboard Stream tab.

**Gate:** stream row count increases; checkpoint survives restart; core stack still starts without Kafka.

---

## Phase 9 — Bonus 2: Streamlit dashboard

- [ ] Add `dashboard` service.
- [ ] Overview tab: date range, trips, avg fare, tip %, airport share, daily trend.
- [ ] Zones tab: top pickup zones, borough comparison.
- [ ] Ask tab: question box → `/ask`, answer, confidence, citations, SQL.
- [ ] Streaming tab: Kafka/Delta stream count.
- [ ] Responsive layout and loading/error states.
- [ ] Screenshot `demo/dashboard.png`.

**Gate:** dashboard loads, filters work, Ask tab returns a cited answer.

---

## Phase 10 — Bonus 3: GE inside the Prefect DAG

- [ ] Add Prefect to pipeline image.
- [ ] Define flow:
  - `download` → `bronze` → `validate_bronze` → `silver` → `validate_silver_gate` → `gold` → `summaries` → `index`.
- [ ] `validate_silver_gate` raises on critical GE failures.
- [ ] Flow logs stage durations and row counts.
- [ ] Run flow once end-to-end.
- [ ] Force a bad sample and confirm gold is not built.
- [ ] Link GE Data Docs and Prefect run log in README.

**Gate:** GE failure stops the DAG before gold; successful run completes.

---

## Phase 11 — Hardening and final delivery

- [ ] `docker compose down && docker compose up -d` from clean state.
- [ ] `make pipeline`, `make test`, `make demo` pass.
- [ ] `/health` green; Qdrant/Delta/DuckDB counts consistent.
- [ ] Remove secrets, raw data, caches, `.env` from git.
- [ ] Verify `.gitignore` covers `data/`, `.env`, `.venv`, caches.
- [ ] Add LICENSE (MIT) if appropriate.
- [ ] Public GitHub repository (after approval) with meaningful commit history.
- [ ] Final README check: setup, architecture, demo, limitations, bonus.
- [ ] Submission pack:
  - [ ] repo URL;
  - [ ] demo screenshots;
  - [ ] two queries with citations;
  - [ ] bonus evidence (Kafka count, dashboard, Prefect/GE run).

---

## Phase 12 — Deployment readiness

- [ ] Add `docker-compose.prod.yml` with restart policies, private ports and persistent volumes.
- [ ] Add reverse-proxy example (Caddy or Nginx) and TLS notes.
- [ ] Add single-VM deployment steps and resource sizing.
- [ ] Add backup/restore commands for MinIO and Qdrant.
- [ ] Add CI workflow: Python tests + Docker build.
- [ ] Verify clean-checkout deployment with one documented command.
- [ ] Confirm no secrets, data, model caches or local paths are committed.
- [ ] Publish the final public repo and verify it is accessible.

**Final gate:** all `PLAN.md` acceptance items checked; clean deployment works; user approves delivery.

---

## Quick command reference

```bash
make up                 # start core services
make download           # cache raw NYC TLC data
make pipeline           # full ELT + quality + summaries + index
make quality            # Great Expectations checkpoint
make sql                # sample DuckDB queries
make api                # run FastAPI locally (if not in Compose)
make demo               # two-query end-to-end demo
make test               # unit + integration tests
make kafka-demo         # bonus streaming demo
make flow               # Prefect DAG with GE gate
make down               # stop everything
```

## Definition of done

- [ ] All core assignment deliverables work locally.
- [ ] All three bonuses work and are documented.
- [ ] Two demo questions have correct answers, citations, and confidence.
- [ ] README lets a reviewer reproduce the demo.
- [ ] No secrets or task data are committed.
- [ ] User has approved the final demo.
