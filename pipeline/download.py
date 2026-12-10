from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

from pipeline.config import RAW_DIR, TLC_MONTHS, ensure_dirs

BASE_URL = "https://d37ci6vzurychx.cloudfront.net"
ZONE_URL = f"{BASE_URL}/misc/taxi_zone_lookup.csv"


def download(url: str, target: Path, minimum_bytes: int = 50_000) -> None:
    if target.exists() and target.stat().st_size >= minimum_bytes:
        print(f"cached {target.name} ({target.stat().st_size:,} bytes)")
        return
    print(f"downloading {url}")
    with requests.get(url, stream=True, timeout=120, headers={"User-Agent": "nyc-taxi-rag/1.0"}) as response:
        response.raise_for_status()
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".tmp")
        with tmp.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)
        if tmp.stat().st_size < minimum_bytes:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded file is unexpectedly small: {target}")
        tmp.replace(target)
    print(f"saved {target.name} ({target.stat().st_size:,} bytes)")


def main() -> None:
    ensure_dirs()
    manifest = {"months": TLC_MONTHS, "files": []}
    for month in TLC_MONTHS:
        url = f"{BASE_URL}/trip-data/yellow_tripdata_{month}.parquet"
        target = RAW_DIR / f"yellow_tripdata_{month}.parquet"
        download(url, target)
        manifest["files"].append({"name": target.name, "bytes": target.stat().st_size, "url": url})
    download(ZONE_URL, RAW_DIR / "taxi_zone_lookup.csv", minimum_bytes=1_000)
    manifest["files"].append(
        {"name": "taxi_zone_lookup.csv", "bytes": (RAW_DIR / "taxi_zone_lookup.csv").stat().st_size, "url": ZONE_URL}
    )
    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps({"raw_dir": str(RAW_DIR), "files": len(manifest["files"])}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"download failed: {error}", file=sys.stderr)
        raise
