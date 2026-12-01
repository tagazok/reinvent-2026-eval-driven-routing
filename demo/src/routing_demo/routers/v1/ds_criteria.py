"""Decider criteria per dataset (SQuAD 2.0 / IFEval / BigCodeBench): derived from DEV prompts only, then frozen.

Same method as ARC v2 (derive_criteria.py; DATASETS-arc.md section 6 and amendment 2026-11-16b), one file per
dataset. Held-out prompts and labels are never read by the derivation or the tier map.

  A (PAID, cents; NOT run yet):
       uv run python -m routing_demo.routers.v1.ds_criteria derive --dataset squad|ifeval|bcb --confirm-paid [--cap-usd 0.50]
       One Converse call to the plan D cheap cell (Sonnet 5.5, as for ARC) with the 40 dev prompts (no gold),
       same system prompt + instructions as ARC (derive_criteria.DERIVE_*). Writes data/criteria.<ds>.json.
  bundle ($0): uv run python -m routing_demo.routers.v1.ds_criteria bundle --dataset <ds> [--dest DIR]
       Folder + .tgz: items.jsonl (dev + held-out id/prompt/set), criteria.json, router_box.py,
       run_decider.py. Default DIR is <repo>/bundles/<ds>_decider (DEMO_BUNDLE_DIR overrides the parent).
       Needs phase A (criteria). Then: python run_decider.py -> decisions.json.
  B ($0):  uv run python -m routing_demo.routers.v1.ds_criteria split  --dataset <ds> --decisions <decisions.json from the Mac>
           (needs the dev always-Luna and always-Opus arms: ds_run.py collect --set dev_<ds> --arm luna|opus)
           uv run python -m routing_demo.routers.v1.ds_criteria freeze --dataset <ds>
       Tier map from DEV evidence only, written with the router config to data/frozen_router.<ds>.json.

Tier rule (fixed before any decision exists; same as ARC v2 amendment 2026-11-16b):
  - each category -> always_small (GPT-6 Luna none), unless Opus passed MORE THAN ONE more dev item of that
    category than always-Luna did (opus_pass - luna_pass > 1) -> always_large (Opus 5.5 medium)
  - no confidence fallback (no plan D 0.9 cutoff)
  - a Decider label outside the policy -> strong (plan D type_not_in_policy)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tarfile
import time
from pathlib import Path

from routing_demo import paths
from routing_demo.routers.v1 import derive_criteria as dc   # DERIVE_SYSTEM / DERIVE_INSTRUCTIONS / parse_criteria / canon: shared with ARC
from routing_demo.harness import ds_common as C
from routing_demo.core import evalsets
from routing_demo.harness import heldout_headline as hh
from routing_demo.core import models

DERIVE_MAX_TOKENS = dc.DERIVE_MAX_TOKENS
DERIVE_CAP_USD = dc.DERIVE_CAP_USD
CONFIG = "{name}_v1:derived_criteria+dev_tier_map:luna6none/opus55medium"


def dev_rows(name: str) -> list[dict]:
    dev, _ = C.sets(name)
    rows = C.rows(dev)
    bad = [r["id"] for r in rows if r.get("set") != "dev"]
    if bad:
        raise SystemExit(f"refused: non-dev rows in {dev}: {bad[:3]}")
    return sorted(rows, key=lambda r: r["id"])


def heldout_ids(name: str) -> set[str]:
    _, ho = C.sets(name)
    return {json.loads(l)["id"] for l in evalsets.SETS[ho].read_text().splitlines() if l.strip()}


def derive_prompt(name: str, rows: list[dict]) -> str:
    leak = [r["id"] for r in rows if r["id"] in heldout_ids(name)]
    if leak:
        raise SystemExit(f"refused: held-out ids in the derivation input: {leak[:3]}")
    items = "\n\n".join(f"[{k}]\n{r['prompt']}" for k, r in enumerate(rows, 1))
    return dc.DERIVE_INSTRUCTIONS.format(n=len(rows), lo=dc.MIN_CATS, hi=dc.MAX_CATS, items=items)


def phase_a_cell() -> dict:
    return C.plan_d()["router"]["cells"][C.SONNET]


def _cost(cell: dict, tin: float, tout: float) -> float:
    pin, pout = cell["price_in_out_per_1M"]
    return (tin * pin + tout * pout) / 1e6


def derive_worst_usd(prompt: str, cell: dict) -> float:
    """Pre-flight bound: input at 1 token per 2 chars (conservative) + every output token at the cap."""
    return _cost(cell, (len(dc.DERIVE_SYSTEM) + len(prompt)) / 2, DERIVE_MAX_TOKENS)


def derive(name: str, confirm_paid: bool, cap_usd: float = DERIVE_CAP_USD) -> dict:
    C.ds(name)
    if os.environ.get("DEMO_OFFLINE"):
        raise SystemExit("refused: DEMO_OFFLINE is set; derive calls Bedrock")
    if not confirm_paid:
        raise SystemExit("refused: PAID step (one Sonnet call). Re-run with --confirm-paid.")
    path = C.criteria_file(name)
    if path.exists():
        raise SystemExit(f"refused: {path.name} exists; derivation runs once")
    rows = dev_rows(name)
    prompt = derive_prompt(name, rows)
    cell = phase_a_cell()
    worst = derive_worst_usd(prompt, cell)
    if worst > cap_usd:
        raise SystemExit(f"refused: worst-case ${worst:.4f} > cap ${cap_usd:.2f}")
    models.check_budget(worst, f"{name} derive_criteria (one Sonnet call)")
    inf = {"maxTokens": DERIVE_MAX_TOKENS}   # ARC phase A: Sonnet 5.5 rejected temperature; send the model default
    kw = {"modelId": cell["model_id"], "system": [{"text": dc.DERIVE_SYSTEM}],
          "messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": inf}
    t0 = time.perf_counter()
    r = models.client().converse(**kw)
    lat = (time.perf_counter() - t0) * 1000
    raw = "".join(x.get("text", "") for x in r["output"]["message"]["content"] if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = _cost(cell, tin, tout)
    models.record_spend(cell["model_id"], usd, f"{name}.derive_criteria", tin, tout)
    dev, _ = C.sets(name)
    out = {
        "_label": f"{C.ds(name)['label']} Decider criteria, derived from DEV prompts only ({len(rows)} {dev} items; "
                  "no held-out prompt or label read). Do not edit.",
        "derived_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "authorised_by": "Luca 2026-11-16: 'Apply this methodology also to the other datasets'",
        "model_id": cell["model_id"], "cell": C.SONNET, "price_in_out_per_1M": cell["price_in_out_per_1M"],
        "inference_config": inf, "seed": "not supported by Bedrock Converse",
        "system_prompt": dc.DERIVE_SYSTEM, "user_prompt_sha256": C.sha(prompt.encode()),
        "dev_file_sha256": C.sha(evalsets.SETS[dev].read_bytes()), "dev_ids": [r["id"] for r in rows],
        "raw_response": raw, "raw_response_sha256": C.sha(raw.encode()), "stop_reason": r.get("stopReason"),
        "usage": {"input_tokens": tin, "output_tokens": tout, "latency_ms": round(lat, 1)}, "cost_usd": usd,
        "question": C.QUESTION,
    }
    try:
        crit = dc.parse_criteria(raw)
    except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
        out["parse_error"] = str(e)
        path.write_text(json.dumps(out, indent=1) + "\n")
        raise SystemExit(f"derive: response did not parse ({e}); raw saved to {path.name}, not frozen") from e
    out["criteria"] = crit
    out["criteria_sha256"] = C.sha(dc.canon(crit).encode())
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({"criteria": crit, "criteria_sha256": out["criteria_sha256"], "cost_usd": usd,
                      "ledger_usd": models.spent_usd()}, indent=1))
    return out


def load_criteria(name: str) -> dict:
    path = C.criteria_file(name)
    if not path.exists():
        raise SystemExit(f"refused: {path.name} missing; run phase A (ds_criteria.py derive --dataset {name}) first")
    c = json.loads(path.read_text())
    if "criteria" not in c:
        raise SystemExit(f"refused: {path.name} has no parsed criteria")
    if C.sha(dc.canon(c["criteria"]).encode()) != c["criteria_sha256"]:
        raise SystemExit(f"refused: {path.name} criteria edited (sha mismatch)")
    if C.sha(c["raw_response"].encode()) != c["raw_response_sha256"]:
        raise SystemExit(f"refused: {path.name} raw response edited (sha mismatch)")
    if dc.parse_criteria(c["raw_response"]) != c["criteria"]:
        raise SystemExit(f"refused: {path.name} criteria do not re-parse from the raw response")
    return c


# ------------------------------------------------------------------ Mac bundle ($0)
def bundle(name: str, dest: Path) -> Path:
    c = load_criteria(name)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "items.jsonl").open("w") as f:
        for s in C.sets(name):
            for r in C.rows(s):
                f.write(json.dumps({"id": r["id"], "prompt": r["prompt"], "set": s}) + "\n")
    (dest / "criteria.json").write_text(json.dumps(
        {"question": c["question"], "criteria": c["criteria"], "criteria_sha256": c["criteria_sha256"],
         "dataset": name}, indent=1) + "\n")
    shutil.copy(paths.PACKAGE_DIR / "core" / "router.py", dest / "router_box.py")
    shutil.copy(paths.DECIDER_BUNDLE_DIR / "run_decider_datasets.py", dest / "run_decider.py")
    tgz = dest.with_suffix(".tgz")
    with tarfile.open(tgz, "w:gz") as t:
        t.add(dest, arcname=dest.name)
    print(f"wrote {dest} and {tgz}")
    return tgz


# ------------------------------------------------------------------ phase B ($0)
def split_decisions(name: str, src: Path) -> dict:
    c = load_criteria(name)
    d = json.loads(Path(src).read_text())
    out = {}
    for s in C.sets(name):
        sub = {}
        for r in C.rows(s):
            i = r["id"]
            if i not in d:
                raise SystemExit(f"refused: {src} missing decision for {i}")
            rec = d[i]
            if rec.get("criteria_sha256") != c["criteria_sha256"]:
                raise SystemExit(f"refused: decision {i} was not made with the {name} criteria")
            if rec["pred"] not in c["criteria"]:
                raise SystemExit(f"refused: decision {i} pred {rec['pred']!r} not a {name} category")
            sub[i] = {k: rec[k] for k in ("pred", "conf", "probs", "latency_ms", "criteria_sha256")}
        C.decisions_file(s).write_text(json.dumps(sub, indent=1, sort_keys=True) + "\n")
        out[s] = len(sub)
    print(json.dumps(out))
    return out


def tier_mapping(criteria: dict[str, str], dev_dec: dict, luna: dict, opus: dict,
                 margin: int = C.OPUS_MARGIN) -> dict:
    """Pure function of dev evidence. Returns {category: policy entry + evidence}."""
    ids = sorted(dev_dec)
    for i in ids:
        if i not in luna or i not in opus:
            raise SystemExit(f"dev item {i} lacks an always-Luna or always-Opus record")
    pol = {}
    for cat in criteria:
        s = [i for i in ids if dev_dec[i]["pred"] == cat]
        lp = sum(bool(luna[i]["pass"]) for i in s)
        op = sum(bool(opus[i]["pass"]) for i in s)
        ev = {"dev_n": len(s), "dev_luna_pass": lp, "dev_opus_pass": op, "dev_ids": s}
        if op - lp > margin:
            e = {"policy": "always_large",
                 "reason": f"Opus beat Luna on dev by {op - lp} > {margin} ({op} vs {lp} of {len(s)}) -> strong"}
        else:
            e = {"policy": "always_small",
                 "reason": f"Opus did not beat Luna on dev by more than {margin} ({op} vs {lp} of {len(s)}) -> cheap"}
        e.update({"cheap": C.LUNA, "strong": C.STRONG, "dev_evidence": ev,
                  "rule": f"Decider pred == {cat}: " + ("strong" if e["policy"] == "always_large" else "cheap")})
        pol[cat] = e
    return pol


def route(fz: dict, pred: str) -> str:
    p = fz["router"]["policy_by_predicted_type"].get(pred)
    if p is None or p["policy"] == "always_large":
        return C.STRONG
    return p["cheap"]


def router_config(name: str) -> dict:
    c = load_criteria(name)
    pd = C.plan_d()
    dev, _ = C.sets(name)
    dpath = C.decisions_file(dev)
    if not dpath.exists():
        raise SystemExit(f"refused: {dpath.name} missing; bring the decisions back from the Mac and run `split`")
    dev_dec = json.loads(dpath.read_text())
    want = {r["id"] for r in C.rows(dev)}
    if set(dev_dec) != want:
        raise SystemExit(f"refused: dev decisions do not cover exactly the {len(want)} {dev} items")
    if any(v.get("criteria_sha256") != c["criteria_sha256"] for v in dev_dec.values()):
        raise SystemExit("refused: dev decisions not made with these criteria")
    recs = {}
    for a in ("luna", "opus"):
        p = C.arm_path(dev, a)
        if not p.exists():
            raise SystemExit(f"refused: {p.name} missing; collect the dev always-{a} arm first")
        recs[a] = json.loads(p.read_text())
        if set(recs[a]) != want:
            raise SystemExit(f"refused: dev always-{a} records do not cover exactly the {len(want)} dev items")
    cfg = json.loads(json.dumps(pd["router"]))
    cells = C.cells(name)
    cfg["cells"] = {C.LUNA: cells[C.LUNA], C.STRONG: cells[C.STRONG]}
    cfg["config"] = CONFIG.format(name=name)
    cfg["decider"]["question"] = C.QUESTION
    cfg["decider"]["criteria"] = c["criteria"]
    cfg["policy_by_predicted_type"] = tier_mapping(c["criteria"], dev_dec, recs["luna"], recs["opus"])
    cfg["type_not_in_policy"] = "strong"
    cfg["derived_from"] = {
        "dataset": name,
        "plan_d_frozen_file": str(hh.FROZEN.relative_to(evalsets.ROOT.parent)),
        "plan_d_router_config_sha256": pd["router_config_sha256"],
        "criteria_file": str(C.criteria_file(name).relative_to(evalsets.ROOT.parent)),
        "criteria_sha256": c["criteria_sha256"],
        "criteria_file_sha256": C.sha(C.criteria_file(name).read_bytes()),
        "dev_decisions_sha256": C.sha(dpath.read_bytes()),
        "dev_records_sha256": {a: C.sha(C.arm_path(dev, a).read_bytes()) for a in ("luna", "opus")},
        "confidence_threshold": None,
        "tier_rule": __doc__.split("Tier rule (fixed before any decision exists")[1].split("\n", 1)[1].strip(),
        "heldout_used": False,
    }
    return cfg


def freeze(name: str) -> dict:
    path = C.frozen_file(name)
    if path.exists():
        raise SystemExit(f"refused: {path.name} exists; frozen files are not rewritten")
    cfg = router_config(name)
    out = {"_label": f"FROZEN {C.ds(name)['label']} router (derived criteria, dev tier map) before any routed "
                     "answer. Do not edit.",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "router_config_sha256": hh.config_hash(cfg),
           "router": cfg}
    path.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"router_config_sha256": out["router_config_sha256"],
                      "policy": {k: v["policy"] for k, v in cfg["policy_by_predicted_type"].items()}}, indent=1))
    return out


def load_frozen(name: str, strict: bool = True) -> dict:
    path = C.frozen_file(name)
    if not path.exists():
        raise SystemExit(f"refused: {path.name} missing; run phase B (split + freeze) and commit it first")
    fz = json.loads(path.read_text())
    if hh.config_hash(fz["router"]) != fz["router_config_sha256"]:
        raise SystemExit(f"refused: {path.name} edited (hash mismatch)")
    if strict and hh.config_hash(router_config(name)) != fz["router_config_sha256"]:
        raise SystemExit(f"refused: committed inputs no longer reproduce {path.name}")
    return fz


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["derive", "show", "prompt", "bundle", "split", "freeze", "verify"])
    ap.add_argument("--dataset", required=True, choices=tuple(C.DATASETS))
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=DERIVE_CAP_USD)
    ap.add_argument("--decisions")
    ap.add_argument("--dest")
    a = ap.parse_args()
    n = a.dataset
    if a.cmd == "derive":
        derive(n, a.confirm_paid, a.cap_usd)
    elif a.cmd == "show":
        c = load_criteria(n)
        print(json.dumps({k: c[k] for k in ("criteria", "criteria_sha256", "cost_usd", "usage")}, indent=1))
    elif a.cmd == "prompt":   # $0: what phase A would send, and its worst-case cost
        p = derive_prompt(n, dev_rows(n))
        print(json.dumps({"dataset": n, "n_dev": len(dev_rows(n)), "prompt_chars": len(p),
                          "prompt_sha256": C.sha(p.encode()), "worst_usd": derive_worst_usd(p, phase_a_cell()),
                          "cap_usd": DERIVE_CAP_USD}, indent=1))
    elif a.cmd == "bundle":
        bundle(n, Path(a.dest) if a.dest else dc.default_bundle_dest(f"{n}_decider"))
    elif a.cmd == "split":
        if not a.decisions:
            raise SystemExit("--decisions <decisions.json from the Mac> required")
        split_decisions(n, Path(a.decisions))
    elif a.cmd == "freeze":
        freeze(n)
    else:
        fz = load_frozen(n)
        print(f"OK: {C.frozen_file(n).name} reproduced, sha256 {fz['router_config_sha256']}")


if __name__ == "__main__":
    main()
