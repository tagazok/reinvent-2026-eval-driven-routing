# ARC v2: classify items.jsonl with the DERIVED criteria (criteria.json, same folder) against the local
# Decider on 127.0.0.1:8765. Resumable (decisions.json cache). $0, no Bedrock. Run on Luca's Mac (MPS).
#   python run_decider.py          -> decisions.json {id: {pred, conf, probs, latency_ms, set, criteria_sha256}}
import hashlib, json, pathlib, sys
import httpx
here = pathlib.Path(__file__).parent
sys.path.insert(0, str(here))
from router_box import classify, decider_up  # noqa: E402

spec = json.loads((here / "criteria.json").read_text())
CRITERIA, QUESTION, SHA = spec["criteria"], spec["question"], spec["criteria_sha256"]
canon = json.dumps(CRITERIA, sort_keys=True, separators=(",", ":"))
if hashlib.sha256(canon.encode()).hexdigest() != SHA:
    raise SystemExit("criteria.json edited: sha256 mismatch")
if not decider_up():
    raise SystemExit("Decider not reachable on 127.0.0.1:8765; start it first")
out = here / "decisions.json"
cache = json.loads(out.read_text()) if out.exists() else {}
stale = [k for k, v in cache.items() if v.get("criteria_sha256") != SHA]
if stale:
    raise SystemExit(f"decisions.json has {len(stale)} entries from other criteria; move it away first")
items = [json.loads(l) for l in (here / "items.jsonl").read_text().splitlines() if l.strip()]
todo = [r for r in items if r["id"] not in cache]
with httpx.Client(timeout=120) as http:
    classify("warm-up request", http, CRITERIA, QUESTION)
    for i, r in enumerate(todo, 1):
        d = classify(r["prompt"], http, CRITERIA, QUESTION)
        if d.slice not in CRITERIA:
            raise SystemExit(f"{r['id']}: Decider returned {d.slice!r}, not a v2 category")
        cache[r["id"]] = {"pred": d.slice, "conf": d.confidence, "probs": d.probs,
                          "latency_ms": round(d.latency_ms, 1), "set": r["set"], "criteria_sha256": SHA}
        if i % 25 == 0:
            out.write_text(json.dumps(cache, indent=0)); print(f"{i}/{len(todo)}", flush=True)
out.write_text(json.dumps(cache, indent=0))
print("done", len(cache), flush=True)
