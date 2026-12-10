# Great Expectations in the Prefect DAG — bonus evidence

The Prefect flow is `pipeline/flow.py`:

```text
download
  → bronze
  → silver
  → GE checkpoint
  → gold
  → summaries
  → embeddings
```

The `pipeline.quality.run_checkpoint` task exits non-zero on a critical failure, which makes the Prefect task and flow fail. Gold is never built in that run.

## What is checked

- required schema
- non-null pickup timestamps
- fare in [0, 1000]
- distance in [0, 200]
- passenger count in [0, 8] (99%)
- payment types 1–6 (99%)
- sample row count > 1,000

The latest report is written to [`../ge/latest.json`](../ge/latest.json) and [`../ge/index.html`](../ge/index.html).

## Demonstration

Run:

```bash
make pipeline
```

The flow log shows the GE checkpoint before gold. To force a failure, lower `SAMPLE_LIMIT` below the row threshold or point the sample at a deliberately invalid slice; the gold stage does not run.

Prefect runs in ephemeral local mode (`PREFECT_SERVER_ALLOW_EPHEMERAL_MODE=true`), so no separate Prefect server is required for the assignment.
