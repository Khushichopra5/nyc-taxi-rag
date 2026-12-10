from __future__ import annotations

import json
import sys

from pipeline.quality.expectations import run_quality


def main() -> None:
    report = run_quality()
    print(json.dumps(report, indent=2, default=str))
    if not report["success"]:
        print("Great Expectations critical checks failed.", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
