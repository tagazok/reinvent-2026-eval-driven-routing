"""Recompute cost_usd in saved runs after a price change, from config.json.

benchmark.json stores tokens -> exact recompute. recorded_run*.json stores only cost_usd,
so its costs are scaled by new/old price for each tier (exact when in and out change by the same factor).
Usage: uv run python -m routing_demo.tools.reprice OLD_IN OLD_OUT TIER   (e.g. 3.0 15.0 large)
"""
import json
import sys

from routing_demo import paths
from routing_demo.core.models import cost, CONFIG

ROOT = paths.DATA_DIR
old_in, old_out, tier = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
m = CONFIG["models"][tier]
f_in, f_out = m["in"] / old_in, m["out"] / old_out
assert abs(f_in - f_out) < 1e-9, "in/out factors differ: cannot rescale cost-only recordings exactly"

for name in ["benchmark.json", "benchmark.rubric-v1.json", "benchmark.small-generic-prompt.json"]:
    p = ROOT / name
    rows = json.loads(p.read_text())
    items = rows if isinstance(rows, list) else rows.values()  # dict keyed "id:tier"
    n = 0
    for r in items:
        if r.get("tier") == tier and "input_tokens" in r:
            r["cost_usd"] = cost(tier, r["input_tokens"], r["output_tokens"])
            n += 1
    p.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{name}: {n} {tier} rows recomputed from tokens")

for name in ["recorded_run.json", "recorded_run.labels.json"]:
    p = ROOT / name
    rec = json.loads(p.read_text())
    tot = {"base": 0.0, "routed": 0.0}
    for e in rec["events"]:
        if e["tier"] == tier:
            e["cost_usd"] = round(e["cost_usd"] * f_in, 9)
        tot[e["lane"]] += e["cost_usd"]
    rec["repriced"] = f"{tier} costs x{f_in:.2f} to config prices of {CONFIG['price_date']}"
    p.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    print(f"{name}: base ${tot['base']:.4f}  routed ${tot['routed']:.4f}  saving {1 - tot['routed'] / tot['base']:.1%}")
