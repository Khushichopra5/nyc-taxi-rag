from __future__ import annotations

import json
import os
from pathlib import Path

import requests

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
QUESTIONS = [
    "Which were the top 3 pickup zones by total trips in March 2024?",
    "How did the average fare and tip percentage at JFK Airport change from January to March 2024?",
]

OUT = Path("docs/demo")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    health = requests.get(f"{API_URL}/health", timeout=30)
    print("HEALTH", health.status_code, json.dumps(health.json(), indent=2))
    transcript = ["# Demo transcript", "", f"Health: HTTP {health.status_code}", ""]
    for index, question in enumerate(QUESTIONS, start=1):
        response = requests.post(f"{API_URL}/ask", json={"q": question, "debug": True}, timeout=300)
        response.raise_for_status()
        payload = response.json()
        print(f"\nQ{index}: {question}\n{json.dumps(payload, indent=2, ensure_ascii=False)}")
        transcript.extend(
            [
                f"## Q{index}",
                question,
                "",
                "```json",
                json.dumps(payload, indent=2, ensure_ascii=False),
                "```",
                "",
            ]
        )
    (OUT / "transcript.md").write_text("\n".join(transcript), encoding="utf-8")
    print(f"wrote {OUT / 'transcript.md'}")


if __name__ == "__main__":
    main()
