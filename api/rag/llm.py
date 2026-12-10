from __future__ import annotations

import json
from typing import Any

import requests

from api.config import LLM_MODEL, LLM_TIMEOUT_SECONDS, OLLAMA_URL

SYSTEM_PROMPT = """You are a careful data analyst for NYC yellow-taxi data.
Answer only from the supplied context. Do not invent numbers or zones.
If the context is insufficient, say exactly: "I do not have enough evidence to answer that."
Cite evidence using the exact source strings in the context (for example `gold.taxi_daily_zone:2024-03-15|132`).
Return a JSON object with keys: answer (string), citations (array of source strings).
The dataset covers 2024-01-01 through 2024-03-31; relative dates are resolved against the dataset maximum date.
Do not generalize beyond the months present in the context. Say "from January to March 2024", not "over the year".
`tip_pct` is a fraction: format it as a percentage (for example 0.1464 = 14.6%).
"""


def _prompt(question: str, context: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": json.dumps(
                {"question": question, "context": context},
                default=str,
                ensure_ascii=False,
            ),
        },
    ]


def ask_ollama(question: str, context: dict[str, Any]) -> dict[str, Any] | None:
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": LLM_MODEL,
                "messages": _prompt(question, context),
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
            },
            timeout=LLM_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        content = response.json().get("message", {}).get("content", "")
        parsed = json.loads(content)
        answer = str(parsed.get("answer", "")).strip()
        if not answer:
            return None
        citations = parsed.get("citations", [])
        if not isinstance(citations, list):
            citations = []
        return {"answer": answer, "citations": [str(item) for item in citations]}
    except Exception:
        return None


def fallback_answer(rows: list[dict], hits: list[dict]) -> str:
    if rows:
        rendered = []
        for row in rows[:5]:
            rendered.append(", ".join(f"{key}={value}" for key, value in list(row.items())[:6]))
        return "Based on the gold table: " + "; ".join(rendered) + "."
    if hits:
        return str(hits[0].get("payload", {}).get("summary", "I do not have enough evidence to answer that."))
    return "I do not have enough evidence to answer that."
