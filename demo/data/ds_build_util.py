"""Shared helpers for the pinned public-dataset builders (build_squad.py, build_ifeval.py, build_bigcodebench.py).

Same rules as build_arc.py: every source is downloaded at a PINNED revision into data/.cache/<name>/ (gitignored)
and checked against a pinned sha256; no model is called ($0). Splits are seeded and written before any answer.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent


def fetch(cache: pathlib.Path, name: str, url: str, sha: str) -> pathlib.Path:
    p = cache / name
    if not p.exists():
        cache.mkdir(parents=True, exist_ok=True)
        print(f"download {name}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=180) as r:
            p.write_bytes(r.read())
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha:
        raise SystemExit(f"sha256 mismatch for {name}: {got} != {sha}")
    return p


def read_parquet(path: pathlib.Path) -> list[dict]:
    import pyarrow.parquet as pq
    return pq.read_table(path).to_pylist()


def read_jsonl(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def seeded_sample(pool: list, n: int, seed: int, salt: str, key) -> list:
    """Sort by a stable key, then shuffle with random.Random(f"{seed}:{salt}") and take the first n."""
    pool = sorted(pool, key=key)
    if n > len(pool):
        raise SystemExit(f"{salt}: asked for {n}, only {len(pool)} available")
    rng = random.Random(f"{seed}:{salt}")
    rng.shuffle(pool)
    return pool[:n]


def write_jsonl(path: pathlib.Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ids_sha(rows: list[dict]) -> str:
    return hashlib.sha256(",".join(r["id"] for r in rows).encode()).hexdigest()


def overlap_report(dev: list[dict], held: list[dict], extra: dict | None = None) -> dict:
    def ids(rows):
        return {r["source_id"] for r in rows}

    def texts(rows):
        return {norm(r["prompt"]) for r in rows}

    out = {
        "source_id": len(ids(dev) & ids(held)),
        "prompt_norm": len(texts(dev) & texts(held)),
        "dev_internal_id_dupes": len(dev) - len({r["id"] for r in dev}),
        "heldout_internal_id_dupes": len(held) - len({r["id"] for r in held}),
        "dev_source_id_dupes": len(dev) - len(ids(dev)),
        "heldout_source_id_dupes": len(held) - len(ids(held)),
    }
    out.update(extra or {})
    return out


def check_against_disk(dev: list[dict], held: list[dict], out_dev: pathlib.Path, out_held: pathlib.Path,
                       out_manifest: pathlib.Path, name: str) -> None:
    on_dev, on_held = read_jsonl(out_dev), read_jsonl(out_held)
    if dev != on_dev:
        raise SystemExit(f"{out_dev.name} does not match a rebuild from the pinned sources")
    if held != on_held:
        raise SystemExit(f"{out_held.name} does not match a rebuild from the pinned sources")
    man = json.loads(out_manifest.read_text())
    if man["dev"]["sha256"] != sha_file(out_dev) or man["heldout"]["sha256"] != sha_file(out_held):
        raise SystemExit(f"{name} manifest sha256 does not match the committed jsonl files")
    print(f"OK: {name} rebuild matches disk")
