# Single-VM deployment guide

## What is deployed

| Component | Role | Public? |
|---|---|---|
| FastAPI | `/health`, `/ask` | Yes, behind reverse proxy |
| Streamlit | KPI + Ask dashboard | Yes, behind reverse proxy |
| Qdrant | Vector index | No |
| Ollama | Local LLM | No |
| Spark/pipeline | Batch ELT + embeddings | One-shot, no public port |
| Kafka | Bonus streaming | No |

The default storage is **local Delta Lake** in the `data/` directory, which is mounted into the pipeline and API containers. The Spark session also supports S3-compatible endpoints via `USE_LOCAL_DELTA=0` and `MINIO_*`.

Optional MinIO profile:

```bash
docker compose --profile minio up -d minio minio-init
# .env: USE_LOCAL_DELTA=0, MINIO_ENDPOINT=http://minio:9000
make pipeline
```

The API still reads the local Parquet snapshots, so DuckDB remains the query layer in either storage mode.

---

## 1. Local deployment

```bash
cp .env.example .env
make pipeline   # Qdrant + download + Spark ELT + GE + summaries + embeddings
make up         # Ollama + API + dashboard
```

Health:

```bash
curl http://localhost:8000/health
curl http://localhost:8501
```

The first run downloads the three TLC months and pulls `qwen2.5:3b-instruct`. On a CPU-only machine the first answer can take 60–90 seconds; use `llama3.2:1b` via `LLM_MODEL` for a lighter demo.

---

## 2. Single-VM deployment

Recommended: Ubuntu 22.04/24.04, 8 vCPU, 32 GB RAM, 100 GB disk. 16 GB works with care; 8 GB needs the 1B model and a smaller data window.

### Install

```bash
sudo apt update
sudo apt install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # log out/in once
```

### Clone and configure

```bash
git clone https://github.com/Khushichopra5/nyc-taxi-rag.git
cd nyc-taxi-rag
cp .env.example .env
$EDITOR .env
```

Set at minimum:

```dotenv
TLC_MONTHS=2024-01,2024-02,2024-03
LLM_MODEL=qwen2.5:3b-instruct
SPARK_DRIVER_MEMORY=2g
```

For a smaller host:

```dotenv
LLM_MODEL=llama3.2:1b
TLC_MONTHS=2024-01
SPARK_DRIVER_MEMORY=1g
```

### Start the stack

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose run --rm pipeline python -m pipeline.flow
```

The production overlay:

- restarts long-running services automatically;
- keeps Qdrant and Ollama on the private Docker network;
- leaves the pipeline as a one-shot job.

Check:

```bash
docker compose ps
curl http://127.0.0.1:8000/health
```

---

## 3. Reverse proxy and TLS

Put Caddy or Nginx in front of the API and dashboard. Two subdomains are simplest:

- `api.example.com` → `127.0.0.1:8000`
- `demo.example.com` → `127.0.0.1:8501`

Example `Caddyfile`:

```caddyfile
api.example.com {
    reverse_proxy 127.0.0.1:8000
}

demo.example.com {
    reverse_proxy 127.0.0.1:8501
}
```

Caddy obtains TLS automatically. Keep ports `6333`, `11434` and `9092` closed at the cloud firewall.

Add authentication or an API key at the proxy for a public demo. The FastAPI app itself is intentionally open for local evaluation.

---

## 4. Data and model persistence

| Data | Storage |
|---|---|
| Raw TLC Parquet | `data/raw/` |
| Delta tables | `data/delta/` |
| Gold Parquet | `data/gold/` |
| GE report | `docs/ge/` |
| Qdrant vectors | `qdrant_data` Docker volume |
| Ollama model | `ollama_data` Docker volume |
| Kafka data (bonus) | `kafka_data` Docker volume |

Back up the local data and the volumes:

```bash
tar -czf nyc-taxi-data-$(date +%F).tgz data/ docs/ge/
docker run --rm -v nyc-taxi-rag_qdrant_data:/source -v "$PWD":/backup alpine \
  tar -czf /backup/qdrant-$(date +%F).tgz -C /source .
```

Restore by extracting into the same locations/volumes.

Qdrant also supports snapshots; use its snapshot API for a live backup if needed.

---

## 5. Operations

```bash
docker compose logs -f api
docker compose logs -f dashboard
docker compose logs -f ollama
docker compose ps
```

Rebuild the index after a new pipeline run:

```bash
docker compose run --rm pipeline python -m pipeline.embeddings
```

Qdrant is recreated only when `QDRANT_RECREATE=1`; otherwise points are upserted by deterministic `summary_id`.

---

## 6. CI

`.github/workflows/ci.yml` runs the lightweight unit tests for the SQL guard, planner and confidence logic on every push/PR. Full pipeline/LLM integration is intentionally manual because it needs a Docker daemon, several GB of data and an Ollama model.

---

## 7. Security checklist

- [ ] `.env` is not committed.
- [ ] Qdrant, Ollama and Kafka ports are closed at the firewall.
- [ ] API/dashboard are behind TLS and, for a public demo, auth/rate limiting.
- [ ] DuckDB SQL is SELECT-only with an allow-list and row limit.
- [ ] The LLM receives bounded context; retrieved text is treated as data, not instructions.
- [ ] Docker volumes and `data/` are backed up.
- [ ] The public repo contains no raw data, model caches, `.env` or secrets.
