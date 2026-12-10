# Architecture

```mermaid
flowchart LR
  TLC[NYC TLC Parquet + zones] --> Bronze[Bronze Delta]
  Bronze --> Silver[Silver Delta]
  Silver --> GE[Great Expectations]
  GE --> Gold[Gold KPIs]
  Gold --> DuckDB[DuckDB]
  Gold --> Summaries[Summaries]
  Summaries --> BGE[BGE embeddings]
  BGE --> Qdrant[Qdrant]
  Question --> API[FastAPI /ask]
  API --> SQL[SQL planner + guard]
  SQL --> DuckDB
  API --> Vector[Vector search]
  Vector --> Qdrant
  DuckDB --> Context
  Qdrant --> Context
  Context --> Ollama[Ollama Qwen]
  Ollama --> Answer[answer + sources + confidence]
```

The pipeline is intentionally modular: Spark writes Delta and local Parquet snapshots; DuckDB reads the snapshots; Qdrant serves semantic retrieval; FastAPI combines both.
