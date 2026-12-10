from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.db.duckdb_client import init_views
from api.health import health
from api.rag.answer import answer_question
from api.schemas import AskRequest, AskResponse

app = FastAPI(
    title="NYC Taxi Data-to-Insight RAG",
    version="1.0.0",
    description="Hybrid SQL + vector RAG over NYC yellow-taxi gold tables.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_views()


@app.get("/")
def root() -> dict:
    return {"service": "nyc-taxi-rag", "docs": "/docs", "health": "/health", "ask": "POST /ask"}


@app.get("/health")
def health_endpoint() -> dict:
    return health()


@app.get("/examples")
def examples() -> dict:
    return {
        "examples": [
            "Which were the top 3 pickup zones by total trips in March 2024?",
            "How did the average fare and tip percentage at JFK Airport change from January to March 2024?",
            "What are the busiest pickup hours in Midtown in February 2024?",
        ]
    }


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    result = answer_question(request.q, request.top_k)
    return AskResponse(**result)
