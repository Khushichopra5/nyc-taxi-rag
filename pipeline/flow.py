from __future__ import annotations

import os
import subprocess
import sys

os.environ.setdefault("PREFECT_SERVER_ALLOW_EPHEMERAL_MODE", "true")
os.environ.setdefault("PREFECT_LOGGING_LEVEL", "INFO")

from prefect import flow, task  # noqa: E402


@task(name="run-stage", log_prints=True)
def run_stage(module: str) -> None:
    print(f"running {module}")
    subprocess.run([sys.executable, "-m", module], check=True)


@flow(name="nyc-taxi-rag-pipeline")
def pipeline_flow() -> None:
    run_stage("pipeline.download")
    run_stage("pipeline.spark.bronze")
    run_stage("pipeline.spark.silver")
    run_stage("pipeline.quality.run_checkpoint")
    run_stage("pipeline.spark.gold")
    run_stage("pipeline.summaries")
    run_stage("pipeline.embeddings")


if __name__ == "__main__":
    pipeline_flow()
