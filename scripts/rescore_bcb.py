"""Re-score deferred BigCodeBench records (pass was stored as False when scoring was deferred on macOS).

Runs model-written code ONLY through routing_demo.core.scorers_ds.score_bcb, i.e. inside bwrap with no network.
Usage: DEMO_DIR=<repo>/demo BCB_PYTHON=<env>/bin/python python scripts/rescore_bcb.py <records_root> <out_root>
Run on Linux with bwrap (see demo/setup_bcb_env.sh). Stand-in for the `live_run.py rescore` command that LIVE-RUNS.md mentions but the CLI does not have.
  records_root/<router>/bcb.jsonl  ->  out_root/<router>/bcb.jsonl (same records, pass/score replaced)
"""
import hashlib
import json
import os
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

DEMO = pathlib.Path(os.environ.get("DEMO_DIR", "demo")).resolve()
sys.path.insert(0, str(DEMO / "src"))
from routing_demo.core import scorers_ds as sc  # noqa: E402

sc.HERE = DEMO  # bcb_gold in scorers_ds.py still reads HERE (undefined on main)
py = os.environ["BCB_PYTHON"]
src_root, out_root = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])

rows = {}
for line in (DEMO / "data" / "heldout_bcb.jsonl").read_text().splitlines():
    if line.strip():
        r = json.loads(line)
        rows[r["id"]] = r

cache: dict[str, dict] = {}


def key(i: str, text: str) -> str:
    return i + ":" + hashlib.sha256((text or "").encode()).hexdigest()


recs_by_router: dict[str, list[dict]] = {}
todo: dict[str, tuple[str, str]] = {}
for f in sorted(src_root.glob("*/bcb.jsonl")):
    recs = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    recs_by_router[f.parent.name] = recs
    for r in recs:
        k = key(r["id"], r.get("text", ""))
        todo.setdefault(k, (r["id"], r.get("text", "")))
print(f"{sum(len(v) for v in recs_by_router.values())} records, {len(todo)} distinct answers", flush=True)


def one(item):
    k, (i, text) = item
    return k, sc.score_row(rows[i], text, py)


done = 0
with ThreadPoolExecutor(max_workers=4) as pool:
    for k, s in pool.map(one, todo.items()):
        cache[k] = s
        done += 1
        if done % 100 == 0:
            print(f"  scored {done}/{len(todo)}", flush=True)

for router, recs in recs_by_router.items():
    npass = 0
    for r in recs:
        s = cache[key(r["id"], r.get("text", ""))]
        r["pass"] = bool(s["pass"])
        r["score"] = {k: v for k, v in s.items() if k != "pass"}
        r["score"]["rescored"] = "bwrap, no network, linux x86_64"
        npass += r["pass"]
    out = out_root / router
    out.mkdir(parents=True, exist_ok=True)
    (out / "bcb.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
    print(f"{router}: {npass}/{len(recs)} pass", flush=True)
