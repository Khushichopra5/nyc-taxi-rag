COMPOSE ?= docker compose
PYTHON ?= python

.PHONY: help up data llm pipeline download quality index api dashboard demo kafka-demo test down clean

help:
	@echo "make data        - start MinIO + Qdrant"
	@echo "make pipeline    - download + Spark ELT + GE + summaries + Qdrant index"
	@echo "make up          - start MinIO, Qdrant, Ollama, API, dashboard"
	@echo "make demo        - run the two cited demo questions"
	@echo "make kafka-demo  - Kafka producer + Structured Streaming bonus"
	@echo "make test        - run pytest in the pipeline image"
	@echo "make down        - stop containers"

data:
	$(COMPOSE) up -d qdrant

up:
	$(COMPOSE) up -d --build qdrant ollama ollama-init api dashboard

llm:
	$(COMPOSE) up -d --build ollama ollama-init

pipeline:
	$(COMPOSE) up -d qdrant
	$(COMPOSE) run --rm --build pipeline python -m pipeline.flow

download:
	$(COMPOSE) run --rm --build pipeline python -m pipeline.download

quality:
	$(COMPOSE) run --rm --build pipeline python -m pipeline.quality.run_checkpoint

index:
	$(COMPOSE) run --rm --build pipeline python -m pipeline.embeddings

api:
	$(COMPOSE) up -d --build qdrant api

dashboard:
	$(COMPOSE) up -d dashboard

demo:
	$(PYTHON) scripts/demo.py

kafka-demo:
	bash scripts/kafka_demo.sh

test:
	$(COMPOSE) run --rm --build pipeline pytest -q

down:
	$(COMPOSE) down

clean:
	$(COMPOSE) down -v
