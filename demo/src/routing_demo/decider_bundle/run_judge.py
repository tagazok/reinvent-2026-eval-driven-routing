"""Decider-as-judge over items.jsonl with the frozen rubric.json (same folder). Local Decider on 127.0.0.1:8765, $0.
Resumable: results.json {key: {answers, latency_ms, rubric_sha256}}.   python run_judge.py [--limit N]
"""
import hashlib, json, pathlib, sys, time
import httpx
here = pathlib.Path(__file__).parent
r = json.loads((here / "rubric.json").read_text())
body = r["rubric"]
if hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest() != r["rubric_sha256"]:
    raise SystemExit("rubric edited")
Q = {"pointwise": body["pointwise_questions"], "pairwise": body["pairwise_questions"]}
out = here / "results.json"
cache = json.loads(out.read_text()) if out.exists() else {}
items = [json.loads(l) for l in (here / "items.jsonl").read_text().splitlines() if l.strip()]
todo = [x for x in items if x["key"] not in cache]
lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else len(todo)
t0 = time.time()
with httpx.Client(timeout=600) as h:
    for k, x in enumerate(todo[:lim], 1):
        t = time.perf_counter()
        resp = h.post("http://127.0.0.1:8765/v1/systemone", json={"state": x["state"], "questions": Q[x["kind"]]})
        resp.raise_for_status()
        cache[x["key"]] = {"answers": resp.json()["answers"], "latency_ms": round((time.perf_counter() - t) * 1000, 1),
                           "rubric_sha256": r["rubric_sha256"]}
        if k % 50 == 0:
            out.write_text(json.dumps(cache)); print(f"{k}/{len(todo)} {time.time()-t0:.0f}s", flush=True)
out.write_text(json.dumps(cache))
print(f"done {len(cache)}/{len(items)}", flush=True)
