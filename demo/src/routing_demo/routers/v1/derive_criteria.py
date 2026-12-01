"""ARC v2 Decider criteria: derived automatically from DEV data only, then frozen.

Luca (2026-11-16): "update decider categories with a prior automated evaluation of our evaluation set",
then "Ok, let's try". The plan D criteria (router.CRITERIA_DYNAMIC) describe a customer-support assistant
and put 287 of 300 ARC held-out items in out_of_scope. This module replaces them FOR ARC ONLY with
categories proposed by one cheap Bedrock call over the 40 ARC dev prompts. The plan D frozen file and its
hash are never edited.

Two phases (held-out prompts and labels are never read by either):

  A (paid, cents):  uv run python -m routing_demo.routers.v1.derive_criteria derive --confirm-paid [--cap-usd 0.50]
       One Converse call to the plan D cheap cell (Sonnet 5.5) with the 40 dev prompts. Writes
       data/criteria.arc.v2.json (request, raw response, parsed criteria, sha256s, cost). Ledger + check_budget.
  (Mac, $0)  run the local Decider with the v2 criteria on dev + held-out (bundle from `bundle`).
  B ($0):   uv run python -m routing_demo.routers.v1.derive_criteria split --decisions <decisions.json from the Mac>
            uv run python -m routing_demo.routers.v1.derive_criteria freeze
       Tier mapping from DEV evidence only (dev always-Luna / always-Opus records x dev v2 Decider labels),
       written with the full router config to data/frozen_router.arc.v2.json with its own sha256.

Cheap tier (Luca 2026-11-16, "Evaluate Luna instead of sonnet"): GPT-6 Luna, effort none (the repo's
gpt-6-luna:none candidate cell, smoke-tested request shape). Strong tier: plan D Opus 5.5 medium, unchanged.

Tier rule (amendment 2026-11-16b, recorded in DATASETS-arc.md before any v2 routed answer):
  - each category -> always_small (Luna), unless Opus passed MORE THAN ONE more dev item of that category
    than always-Luna did (opus_pass - luna_pass > 1) -> always_large (Opus)
  - no confidence fallback: the plan D 0.9 cutoff is dropped for ARC v2 (Decider confidence on the v2 labels
    is uncalibrated: 39/40 dev decisions below 0.9)
  - a Decider label outside the policy -> strong (plan D type_not_in_policy)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path

from routing_demo import paths
from routing_demo.core import evalsets
from routing_demo.harness import heldout_headline as hh
from routing_demo.core import models

DATA = evalsets.DATA_DIR
CRITERIA_FILE = DATA / "criteria.arc.v2.json"
FROZEN_V2 = DATA / "frozen_router.arc.v2.json"
SETS = ("dev_arc", "heldout_arc")
DECISIONS_V2 = {s: DATA / f"router_decisions.arc_v2.{s}.json" for s in SETS}
DEV_RECORDS = {arm: DATA / "arc" / "dev_arc" / f"{arm}.json" for arm in ("luna", "opus")}
CHEAP, STRONG = hh.CHEAP, hh.STRONG   # plan D cells (CHEAP = Sonnet: used for the phase A derivation call only)
CHEAP_V2 = "gpt-6-luna:none"          # ARC v2 cheap tier
OPUS_MARGIN = 1                       # strong only if opus_pass - luna_pass > OPUS_MARGIN on the category's dev items
QUESTION_V2 = "Which kind of request is this?"
CONFIG_V2 = "arc_v2:derived_criteria+dev_tier_map:luna6none/opus55medium"
MIN_CATS, MAX_CATS = 3, 5
DERIVE_MAX_TOKENS = 3000
DERIVE_CAP_USD = 0.50
STEP = "arc.derive_criteria.v2"

DERIVE_SYSTEM = (
    "You design the label set for a small request classifier that sits in front of an AI assistant. "
    "You will see a sample of incoming user requests. Propose request categories that describe the KIND "
    "of request (the task the user asks for and what it demands), not the topic of any single request and "
    "never the answer. Reply with JSON only."
)
DERIVE_INSTRUCTIONS = (
    "Below are {n} user requests sampled from one evaluation set.\n\n"
    "Propose between {lo} and {hi} request categories that together cover all of these requests, so that "
    "a small classifier can put each request in exactly one category. Categories should separate requests "
    "that need different amounts of reasoning effort. For each category give:\n"
    "- name: lower_snake_case, at most 3 words\n"
    "- description: one line, under 200 characters, describing the kind of request (not its answer, not "
    "specific facts or options from the examples)\n\n"
    "Return only this JSON object, with no prose and no code fence:\n"
    '{{"categories": {{"<name>": "<description>", ...}}}}\n\n'
    "Requests:\n\n{items}"
)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canon(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def dev_rows() -> list[dict]:
    rows = evalsets.load("dev_arc")
    bad = [r["id"] for r in rows if r.get("set") != "dev"]
    if bad:
        raise SystemExit(f"refused: non-dev rows in dev_arc: {bad[:3]}")
    return sorted(rows, key=lambda r: r["id"])


def heldout_ids() -> set[str]:
    """Ids only, used to prove held-out never enters a derivation input (prompts are not read)."""
    return {json.loads(line)["id"] for line in evalsets.SETS["heldout_arc"].read_text().splitlines() if line.strip()}


def derive_prompt(rows: list[dict]) -> str:
    held = heldout_ids()
    leak = [r["id"] for r in rows if r["id"] in held]
    if leak:
        raise SystemExit(f"refused: held-out ids in the derivation input: {leak[:3]}")
    items = "\n\n".join(f"[{k}]\n{r['prompt']}" for k, r in enumerate(rows, 1))
    return DERIVE_INSTRUCTIONS.format(n=len(rows), lo=MIN_CATS, hi=MAX_CATS, items=items)


def cheap_cell() -> dict:
    """The plan D cheap cell (Sonnet 5.5 medium) exactly as frozen: model id and price."""
    fz = json.loads(hh.FROZEN.read_text())
    return fz["router"]["cells"][CHEAP]


def parse_criteria(raw: str) -> dict[str, str]:
    """Strict parse of the model's JSON. Refuses anything outside the format instead of repairing it."""
    s = raw.strip()
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        raise ValueError("no JSON object in the response")
    obj = json.loads(m.group(0))
    cats = obj.get("categories", obj)
    if isinstance(cats, list):  # [{"name":..., "description":...}]
        cats = {c["name"]: c["description"] for c in cats}
    if not isinstance(cats, dict):
        raise ValueError("categories is not an object")
    out = {}
    for k, v in cats.items():
        name = str(k).strip()
        desc = " ".join(str(v).split())
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", name):
            raise ValueError(f"bad category name {name!r}")
        if not desc:
            raise ValueError(f"empty description for {name}")
        out[name] = desc
    if not MIN_CATS <= len(out) <= MAX_CATS:
        raise ValueError(f"{len(out)} categories, need {MIN_CATS}..{MAX_CATS}")
    return out


def _cost(cell: dict, tin: float, tout: float) -> float:
    pin, pout = cell["price_in_out_per_1M"]
    return (tin * pin + tout * pout) / 1e6


def derive_worst_usd(prompt: str, cell: dict) -> float:
    """Pre-flight bound: input at 1 token per 2 chars (conservative) + every output token at the cap."""
    tin = (len(DERIVE_SYSTEM) + len(prompt)) / 2
    return _cost(cell, tin, DERIVE_MAX_TOKENS)


def derive(confirm_paid: bool, cap_usd: float = DERIVE_CAP_USD, force: bool = False) -> dict:
    if os.environ.get("DEMO_OFFLINE"):
        raise SystemExit("refused: DEMO_OFFLINE is set; derive calls Bedrock")
    if not confirm_paid:
        raise SystemExit("refused: PAID step (one Sonnet call). Re-run with --confirm-paid.")
    if CRITERIA_FILE.exists() and not force:
        raise SystemExit(f"refused: {CRITERIA_FILE.name} exists; derivation runs once (use --force only with a "
                         "recorded reason)")
    rows = dev_rows()
    prompt = derive_prompt(rows)
    cell = cheap_cell()
    worst = derive_worst_usd(prompt, cell)
    if worst > cap_usd:
        raise SystemExit(f"refused: worst-case ${worst:.4f} > cap ${cap_usd:.2f}")
    models.check_budget(worst, "derive_criteria v2 (one Sonnet call)")
    inf = {"maxTokens": DERIVE_MAX_TOKENS, "temperature": 0.0}
    kw = {"modelId": cell["model_id"], "system": [{"text": DERIVE_SYSTEM}],
          "messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": inf}
    temp_note = "temperature 0 sent"
    cl = models.client()
    t0 = time.perf_counter()
    try:
        r = cl.converse(**kw)
    except Exception as e:  # noqa: BLE001  (a rejected request is not billed)
        if "temperature" not in str(e).lower():
            raise
        inf.pop("temperature")
        temp_note = f"temperature rejected by the model ({type(e).__name__}); omitted, model default"
        t0 = time.perf_counter()
        r = cl.converse(**kw)
    lat = (time.perf_counter() - t0) * 1000
    content = r["output"]["message"]["content"]
    raw = "".join(x.get("text", "") for x in content if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = _cost(cell, tin, tout)
    models.record_spend(cell["model_id"], usd, STEP, tin, tout)
    out = {
        "_label": "ARC Decider criteria v2, derived from DEV prompts only (40 dev_arc items; no held-out prompt or "
                  "label read). Do not edit; re-derive only with a recorded reason.",
        "derived_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "authorised_by": "Luca 2026-11-16: 'update decider categories with a prior automated evaluation of our "
                         "evaluation set' / 'Ok, let's try'",
        "model_id": cell["model_id"], "cell": CHEAP, "price_in_out_per_1M": cell["price_in_out_per_1M"],
        "inference_config": inf, "temperature_note": temp_note, "seed": "not supported by Bedrock Converse",
        "system_prompt": DERIVE_SYSTEM,
        "user_prompt_sha256": _sha(prompt.encode()),
        "dev_file_sha256": _sha(evalsets.SETS["dev_arc"].read_bytes()),
        "dev_ids": [r["id"] for r in rows],
        "raw_response": raw,
        "raw_response_sha256": _sha(raw.encode()),
        "stop_reason": r.get("stopReason"),
        "usage": {"input_tokens": tin, "output_tokens": tout, "latency_ms": round(lat, 1)},
        "cost_usd": usd,
        "question": QUESTION_V2,
    }
    try:
        crit = parse_criteria(raw)
    except (ValueError, json.JSONDecodeError, KeyError, TypeError) as e:
        out["parse_error"] = str(e)
        CRITERIA_FILE.write_text(json.dumps(out, indent=1) + "\n")
        raise SystemExit(f"derive: response did not parse ({e}); raw saved to {CRITERIA_FILE.name}, not frozen") from e
    out["criteria"] = crit
    out["criteria_sha256"] = _sha(canon(crit).encode())
    CRITERIA_FILE.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({"criteria": crit, "criteria_sha256": out["criteria_sha256"], "cost_usd": usd,
                      "usage": out["usage"], "temperature_note": temp_note,
                      "ledger_usd": models.spent_usd()}, indent=1))
    return out


def load_criteria() -> dict:
    if not CRITERIA_FILE.exists():
        raise SystemExit(f"refused: {CRITERIA_FILE.name} missing; run phase A (derive) first")
    c = json.loads(CRITERIA_FILE.read_text())
    if "criteria" not in c:
        raise SystemExit(f"refused: {CRITERIA_FILE.name} has no parsed criteria")
    if _sha(canon(c["criteria"]).encode()) != c["criteria_sha256"]:
        raise SystemExit(f"refused: {CRITERIA_FILE.name} criteria edited (sha mismatch)")
    if _sha(c["raw_response"].encode()) != c["raw_response_sha256"]:
        raise SystemExit(f"refused: {CRITERIA_FILE.name} raw response edited (sha mismatch)")
    if parse_criteria(c["raw_response"]) != c["criteria"]:
        raise SystemExit(f"refused: {CRITERIA_FILE.name} criteria do not re-parse from the raw response")
    return c


# ------------------------------------------------------------------ phase B ($0)
def split_decisions(src: Path) -> dict:
    """Split the Mac decisions.json (all 340 items, v2 criteria) into per-set files the runner reads."""
    c = load_criteria()
    d = json.loads(Path(src).read_text())
    want = {s: {r["id"] for r in evalsets.load(s)} for s in SETS}
    out = {}
    for s in SETS:
        sub = {}
        for i in sorted(want[s]):
            if i not in d:
                raise SystemExit(f"refused: {src} missing decision for {i}")
            rec = d[i]
            if rec.get("criteria_sha256") != c["criteria_sha256"]:
                raise SystemExit(f"refused: decision {i} was not made with criteria v2 "
                                 f"({rec.get('criteria_sha256')} != {c['criteria_sha256']})")
            if rec["pred"] not in c["criteria"]:
                raise SystemExit(f"refused: decision {i} pred {rec['pred']!r} not a v2 category")
            sub[i] = {k: rec[k] for k in ("pred", "conf", "probs", "latency_ms", "criteria_sha256")}
        DECISIONS_V2[s].write_text(json.dumps(sub, indent=1, sort_keys=True) + "\n")
        out[s] = len(sub)
    print(json.dumps(out))
    return out


def plan_d_threshold() -> float:
    fz = json.loads(hh.FROZEN.read_text())
    th = {p["threshold"] for p in fz["router"]["policy_by_predicted_type"].values() if "threshold" in p}
    if len(th) != 1:
        raise SystemExit(f"plan D frozen policy has thresholds {th}, expected exactly one")
    return float(th.pop())


def tier_mapping(criteria: dict[str, str], dev_dec: dict, luna: dict, opus: dict,
                 margin: int = OPUS_MARGIN) -> dict:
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
        e.update({"cheap": CHEAP_V2, "strong": STRONG, "dev_evidence": ev})
        e["rule"] = f"Decider pred == {cat}: " + ("strong" if e["policy"] == "always_large" else "cheap")
        pol[cat] = e
    return pol


def luna_cell() -> dict:
    """The gpt-6-luna:none cell as the generic matrix defines it (price table + smoke-tested shape)."""
    from routing_demo.harness import generic_matrix as gm
    from routing_demo.harness import heldout_plan as hp
    m, lv = hp._cellmap()[CHEAP_V2]
    sm = gm.smoke_ok()[CHEAP_V2]
    if not sm.get("ok"):
        raise SystemExit(f"{CHEAP_V2} smoke not ok")
    return {"model_id": m["id"], "level": lv, "price_in_out_per_1M": [m["in"], m["out"]],
            "request_shape": sm["shape"], "max_tokens": gm.G["max_tokens_by_level"][lv]}


def route_v2(fz: dict, pred: str, conf: float) -> str:
    p = fz["router"]["policy_by_predicted_type"].get(pred)
    if p is None or p["policy"] == "always_large":
        return STRONG
    if p["policy"] == "always_small":
        return p["cheap"]
    return p["cheap"] if conf >= p["threshold"] else p["strong"]


def router_config_v2() -> dict:
    """Plan D router config with ONLY the Decider question/criteria and the per-type policy replaced."""
    c = load_criteria()
    pd = json.loads(hh.FROZEN.read_text())
    if hh.config_hash(pd["router"]) != pd["router_config_sha256"]:
        raise SystemExit("refused: plan D frozen file edited (hash mismatch)")
    dev_dec = json.loads(DECISIONS_V2["dev_arc"].read_text()) if DECISIONS_V2["dev_arc"].exists() else None
    if dev_dec is None:
        raise SystemExit(f"refused: {DECISIONS_V2['dev_arc'].name} missing; bring dev v2 decisions back from the Mac "
                         "and run `split` first")
    want = {r["id"] for r in evalsets.load("dev_arc")}
    if set(dev_dec) != want:
        raise SystemExit("refused: dev v2 decisions do not cover exactly the 40 dev_arc items")
    if any(v.get("criteria_sha256") != c["criteria_sha256"] for v in dev_dec.values()):
        raise SystemExit("refused: dev decisions not made with criteria v2")
    for a, p in DEV_RECORDS.items():
        if not p.exists():
            raise SystemExit(f"refused: {p.name} missing; collect the dev always-{a} arm first")
    lun, opu = (json.loads(DEV_RECORDS[a].read_text()) for a in ("luna", "opus"))
    if set(lun) != want or set(opu) != want:
        raise SystemExit("refused: dev always-Luna / always-Opus records do not cover exactly the 40 dev items")
    cfg = json.loads(json.dumps(pd["router"]))
    cfg["cells"] = {CHEAP_V2: luna_cell(), STRONG: pd["router"]["cells"][STRONG]}
    cfg["config"] = CONFIG_V2
    cfg["decider"]["question"] = QUESTION_V2
    cfg["decider"]["criteria"] = c["criteria"]
    cfg["policy_by_predicted_type"] = tier_mapping(c["criteria"], dev_dec, lun, opu)
    cfg["type_not_in_policy"] = "strong"
    cfg["derived_from"] = {
        "plan_d_frozen_file": str(hh.FROZEN.relative_to(evalsets.ROOT.parent)),
        "plan_d_router_config_sha256": pd["router_config_sha256"],
        "criteria_file": str(CRITERIA_FILE.relative_to(evalsets.ROOT.parent)),
        "criteria_sha256": c["criteria_sha256"],
        "criteria_file_sha256": _sha(CRITERIA_FILE.read_bytes()),
        "dev_decisions_sha256": _sha(DECISIONS_V2["dev_arc"].read_bytes()),
        "dev_records_sha256": {a: _sha(DEV_RECORDS[a].read_bytes()) for a in DEV_RECORDS},
        "confidence_threshold": None,
        "plan_d_threshold_dropped": plan_d_threshold(),
        "tier_rule": __doc__.split("Tier rule (amendment 2026-11-16b")[1].split("\n", 1)[1].strip(),
        "heldout_used": False,
    }
    return cfg


def freeze_v2(force: bool = False) -> dict:
    if FROZEN_V2.exists() and not force:
        raise SystemExit(f"refused: {FROZEN_V2.name} exists; frozen files are not rewritten")
    cfg = router_config_v2()
    out = {"_label": "FROZEN ARC v2 router (derived criteria, dev tier map) before any v2 routed answer. Do not edit.",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "router_config_sha256": hh.config_hash(cfg),
           "router": cfg}
    FROZEN_V2.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"router_config_sha256": out["router_config_sha256"],
                      "policy": {k: v["policy"] for k, v in cfg["policy_by_predicted_type"].items()}}, indent=1))
    return out


def load_frozen_v2(strict: bool = True) -> dict:
    """Frozen v2 file, hash-checked; strict also re-derives it from the committed inputs."""
    if not FROZEN_V2.exists():
        raise SystemExit(f"refused: {FROZEN_V2.name} missing; run phase B (split + freeze) and commit it first")
    fz = json.loads(FROZEN_V2.read_text())
    if hh.config_hash(fz["router"]) != fz["router_config_sha256"]:
        raise SystemExit("refused: v2 frozen file edited (hash mismatch)")
    if strict and hh.config_hash(router_config_v2()) != fz["router_config_sha256"]:
        raise SystemExit("refused: committed inputs no longer reproduce the v2 frozen router config")
    return fz


def default_bundle_dest(name: str) -> Path:
    """Directory for a Decider bundle, resolved from this file so cwd does not matter.

    DEMO_BUNDLE_DIR, when set, is the parent (absolute, or relative to the current directory).
    Otherwise the bundle is <repo>/bundles/<name>.
    """
    root = paths.REPO_ROOT
    parent = Path(os.environ["DEMO_BUNDLE_DIR"]) if os.environ.get("DEMO_BUNDLE_DIR") else root / "bundles"
    return parent / name


# ------------------------------------------------------------------ Mac bundle ($0)
def bundle(dest: Path) -> Path:
    """Folder for Luca's Mac: items.jsonl (340: id, prompt, set), criteria.json, router_box.py, run_decider.py."""
    import shutil
    import tarfile
    c = load_criteria()
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "items.jsonl").open("w") as f:
        for s in SETS:
            for r in evalsets.load(s):
                f.write(json.dumps({"id": r["id"], "prompt": r["prompt"], "set": s}) + "\n")
    (dest / "criteria.json").write_text(json.dumps(
        {"question": c["question"], "criteria": c["criteria"], "criteria_sha256": c["criteria_sha256"]}, indent=1) + "\n")
    shutil.copy(paths.PACKAGE_DIR / "core" / "router.py", dest / "router_box.py")
    shutil.copy(paths.DECIDER_BUNDLE_DIR / "run_decider_arc.py", dest / "run_decider.py")
    tgz = dest.with_suffix(".tgz")
    with tarfile.open(tgz, "w:gz") as t:
        t.add(dest, arcname=dest.name)
    print(f"wrote {dest} and {tgz}")
    return tgz


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["derive", "show", "split", "freeze", "verify", "bundle"])
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=DERIVE_CAP_USD)
    ap.add_argument("--decisions")
    ap.add_argument("--dest", default=None,
                    help="bundle directory (default: <repo>/bundles/arc_decider_v2, or $DEMO_BUNDLE_DIR/arc_decider_v2)")
    a = ap.parse_args()
    if a.cmd == "derive":
        derive(a.confirm_paid, a.cap_usd)
    elif a.cmd == "show":
        c = load_criteria()
        print(json.dumps({k: c[k] for k in ("criteria", "criteria_sha256", "cost_usd", "usage")}, indent=1))
    elif a.cmd == "split":
        if not a.decisions:
            raise SystemExit("--decisions <decisions.json from the Mac> required")
        split_decisions(Path(a.decisions))
    elif a.cmd == "freeze":
        freeze_v2()
    elif a.cmd == "verify":
        fz = load_frozen_v2()
        print(f"OK: v2 frozen router config reproduced, sha256 {fz['router_config_sha256']}")
    else:
        bundle(Path(a.dest) if a.dest else default_bundle_dest("arc_decider_v2"))


if __name__ == "__main__":
    main()
