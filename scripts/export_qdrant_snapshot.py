"""Export the faultlens Qdrant collection as a snapshot file.

Usage:
    uv run python scripts/export_qdrant_snapshot.py

Saves the snapshot to data/faultlens_snapshot.snapshot for upload
to the Hugging Face Space repo.
"""

import time
from pathlib import Path

import httpx

QDRANT = "http://localhost:6333"
COLLECTION = "faultlens"
OUT = Path("data/faultlens_snapshot.snapshot")


def main() -> None:
    print("Creating snapshot...")
    resp = httpx.post(f"{QDRANT}/collections/{COLLECTION}/snapshots", timeout=120)
    resp.raise_for_status()
    name = resp.json()["result"]["name"]
    print(f"Snapshot name: {name}")

    time.sleep(2)

    print("Downloading snapshot...")
    url = f"{QDRANT}/collections/{COLLECTION}/snapshots/{name}"
    with httpx.stream("GET", url, timeout=120) as r:
        r.raise_for_status()
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)

    size_mb = OUT.stat().st_size / 1_000_000
    print(f"Saved to {OUT} ({size_mb:.1f} MB)")
    print("Upload this file to the Hugging Face Space repo as data/faultlens_snapshot.snapshot")


if __name__ == "__main__":
    main()
