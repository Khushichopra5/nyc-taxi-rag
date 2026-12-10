from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    q: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    debug: bool = False


class Source(BaseModel):
    table: str
    row_id: str
    summary: str | None = None


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    confidence: float
    sql: str | None = None
    rows: list[dict] = Field(default_factory=list)
    latency_ms: int
