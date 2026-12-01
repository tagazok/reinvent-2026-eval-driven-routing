"""Eval-driven cascade, as designed in docs/DESIGN-eval-driven-cascade.md, on the nine held-out datasets.

    Luna answers -> structural gate -> independent check (DeepSeek V3.2) -> conf >= tau1: release
                 -> else Sonnet answers (fresh, same prompt) -> gate -> check -> conf >= tau2: release
                 -> else Opus answers -> release (last tier, no check)

Choices that differ from the design doc, and why:
  * tier 1 is GPT-6 Luna effort none (the design suggested low): it is the cell every router version and the cached
    dev/held-out Luna answers use, so tau can be tuned on the existing dev150 answers and the tiers stay comparable.
  * the checker is chosen by an eval, not by argument: `tune-cascade` runs the same dev checks with every candidate in
    CHECKERS (all outside the OpenAI and Anthropic families, so the check stays independent of Luna and Sonnet) and
    `rate` picks one with a pre-registered rule (below). DeepSeek V3.2 is the default and the design's original choice.
  * BigCodeBench uses the same check, not the unit tests: the held-out tests are the gold scorer, so using them to
    decide escalation would leak the label.

Tuning (paid, small): `live_run.py tune-cascade` checks the cached dev150 Luna and Sonnet answers, then picks
(tau1, tau2) offline with the design's pre-registered rule: lowest pooled dev cost per item such that pooled dev
cascade accuracy >= pooled dev always-Sonnet accuracy; ties go to the higher tau. The result is frozen with a hash in
data/live/cascade.frozen.json before any held-out cascade call.

Checker rating (dev only, $0 once the checks exist): for each candidate, tau is picked with the rule above on that
checker's own dev checks. The selected checker is the one whose picked setting meets the rule at the lowest pooled dev
cost per item; ties within $0.000001 go to the higher AUROC (how well its confidence separates right from wrong
answers). If none meets the rule, the highest dev accuracy wins. The full table is frozen with the cascade and written
to data/live/cascade/checker_rating.json. Held-out is never used to choose.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from routing_demo.routers import live_routers as lr
from routing_demo.routers import router_replay as rr

FROZEN = rr.DATA / "live" / "cascade.frozen.json"
DEV_CHECKS = rr.DATA / "live" / "cascade" / "dev_checks.jsonl"
GRID = (0.50, 0.60, 0.70, 0.80, 0.90, 0.95)
CHECK_MAX_TOKENS = 1200
CHECK_PROMPT = (
    "You are an independent reviewer. You did not write the answer below.\n"
    "Decide whether the ANSWER fully and correctly responds to the REQUEST, including every instruction and the "
    "required final-answer format. Do not solve the task again at length; check it.\n\n"
    "REQUEST:\n<<<\n{prompt}\n>>>\n\nANSWER:\n<<<\n{answer}\n>>>\n\n"
    "Reply with exactly two lines and nothing else:\nVERDICT: PASS or FAIL\nCONFIDENCE: <0-100, your confidence that "
    "the answer is correct>"
)
CLIP_PROMPT, CLIP_ANSWER = 12000, 8000
DEFAULT_CHECKER = "deepseek"
# Candidate checkers. DeepSeek's id and price come from config.json (cross_family_check). Qwen prices: Bedrock on-demand,
# us-east-1, as listed by public price trackers on 30 Nov 2026; check them in the Bedrock console before the run.
CHECKERS = {
    "deepseek": None,
    "qwen235": {"id": "qwen.qwen3-235b-a22b-2507-v1:0", "in": 0.22, "out": 0.88, "label": "Qwen3 235B A22B 2507"},
    "qwen-next": {"id": "qwen.qwen3-next-80b-a3b", "in": 0.15, "out": 1.20, "label": "Qwen3-Next 80B A3B"},
}
RATING = DEV_CHECKS.parent / "checker_rating.json"


def check_model() -> dict:
    from routing_demo.core import models
    x = models.CONFIG["cross_family_check"]
    return {"id": x["id"], "in": float(x["in"]), "out": float(x["out"]), "label": x.get("label", x["id"]),
            "name": DEFAULT_CHECKER}


def checker(name: str) -> dict:
    if name not in CHECKERS:
        raise SystemExit(f"unknown checker {name}; one of {', '.join(CHECKERS)}")
    return check_model() if CHECKERS[name] is None else {**CHECKERS[name], "name": name}


def dev_checks_path(name: str) -> Path:
    return DEV_CHECKS if name == DEFAULT_CHECKER else DEV_CHECKS.with_name(f"dev_checks.{name}.jsonl")


def active_model() -> dict:
    """The frozen cascade's checker if the cascade is frozen, else the default."""
    if FROZEN.exists():
        return rr.load_json(FROZEN)["check_model"]
    return check_model()


def check_prompt_sha() -> str:
    import hashlib
    return hashlib.sha256(CHECK_PROMPT.encode()).hexdigest()


def structural(a: dict) -> dict:
    text = (a.get("text") or "").strip()
    truncated = a.get("stop") == "max_tokens"
    return {"empty": not text, "truncated": truncated, "ok": bool(text) and not truncated}


_VERDICT = re.compile(r"VERDICT\s*:\s*(PASS|FAIL)", re.I)
_CONF = re.compile(r"CONFIDENCE\s*:\s*(\d{1,3})", re.I)


def parse_check(text: str) -> tuple[str | None, float]:
    v = _VERDICT.search(text or "")
    c = _CONF.search(text or "")
    verdict = v.group(1).upper() if v else None
    conf = min(100, int(c.group(1))) / 100 if c else 0.0
    if verdict != "PASS":
        conf = 0.0  # FAIL or unparseable counts as confidence 0 (design §1.4)
    return verdict, conf


def check(prompt: str, answer: str, cl=None, model: dict | None = None) -> dict:
    """One paid check call (default DeepSeek V3.2). Cost from the response's token usage, recorded in the spend ledger."""
    from routing_demo.core import models
    m = model or check_model()
    models.check_budget(0.05, f"check call to {m['id']}")
    body = CHECK_PROMPT.format(prompt=prompt[:CLIP_PROMPT], answer=answer[:CLIP_ANSWER])
    t_start = time.time()
    t0 = time.perf_counter()
    r = (cl or models.client()).converse(
        modelId=m["id"], messages=[{"role": "user", "content": [{"text": body}]}],
        inferenceConfig={"maxTokens": CHECK_MAX_TOKENS, "temperature": 0.0})
    lat = (time.perf_counter() - t0) * 1000
    out = "".join(x.get("text", "") for x in r["output"]["message"]["content"] if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = (tin * m["in"] + tout * m["out"]) / 1e6
    import os
    models.record_spend(m["id"], usd, os.environ.get("DEMO_STEP", "live.check"), tin, tout)
    verdict, conf = parse_check(out)
    return {"model": m["id"], "verdict": verdict, "confidence": conf, "raw": out[:300], "in": tin, "out": tout,
            "cost_usd": usd, "latency_ms": round(lat, 1), "t_start": t_start, "stop": r.get("stopReason")}


# ----------------------------------------------------------------------------- tuning on dev (offline simulation)
def _dev_rows(ds: str) -> dict[str, dict]:
    from routing_demo.routers.v2 import ds_v2  # noqa: F401 - registers the dev150_<ds> sets in evalsets
    from routing_demo.core import evalsets
    return {r["id"]: r for r in evalsets.load(f"dev150_{ds}")}


def load_dev_checks(path: Path | None = None) -> dict:
    path = path or DEV_CHECKS
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                e = json.loads(line)
                out[(e["dataset"], e["id"], e["tier"])] = e
    return out


def simulate(checks: dict) -> dict:
    """Pooled dev cascade accuracy and cost for every (tau1, tau2), from cached answers and recorded checks. $0."""
    items = []
    for ds, _ in rr.DATASETS:
        ans = lr._dev_answers(ds)
        ids = sorted(set(ans["luna"]) & set(ans["sonnet"]) & set(ans["opus"]))
        for i in ids:
            c1, c2 = checks.get((ds, i, "luna")), checks.get((ds, i, "sonnet"))
            if c1 is None or c2 is None:
                raise SystemExit(f"refused: dev check missing for {ds} {i}; run tune-cascade first")
            s1, s2 = structural(ans["luna"][i]), structural(ans["sonnet"][i])
            items.append({
                "p": {a: int(bool(ans[a][i]["pass"])) for a in rr.ARMS},
                "u": {a: float(ans[a][i]["cost_usd"]) for a in rr.ARMS},
                "c1": c1["confidence"] if s1["ok"] else -1.0, "c2": c2["confidence"] if s2["ok"] else -1.0,
                "k1": c1["cost_usd"] if s1["ok"] else 0.0, "k2": c2["cost_usd"] if s2["ok"] else 0.0,
            })
    n = len(items)
    sonnet_acc = sum(x["p"]["sonnet"] for x in items) / n
    grid = []
    for t1 in GRID:
        for t2 in GRID:
            ok = usd = 0.0
            e1 = e2 = 0
            for x in items:
                usd += x["u"]["luna"] + x["k1"]
                if x["c1"] >= t1:
                    ok += x["p"]["luna"]
                    continue
                e1 += 1
                usd += x["u"]["sonnet"] + x["k2"]
                if x["c2"] >= t2:
                    ok += x["p"]["sonnet"]
                    continue
                e2 += 1
                usd += x["u"]["opus"]
                ok += x["p"]["opus"]
            grid.append({"tau1": t1, "tau2": t2, "accuracy": ok / n, "usd_per_item": usd / n,
                         "to_sonnet": e1, "to_opus": e2})
    return {"n": n, "always_sonnet_accuracy": sonnet_acc, "grid": grid}


def pick(sim: dict) -> dict:
    ok = [g for g in sim["grid"] if g["accuracy"] >= sim["always_sonnet_accuracy"] - 1e-12]
    if not ok:  # no setting reaches always-Sonnet: the safest grid point, reported as such
        best = max(sim["grid"], key=lambda g: (g["accuracy"], g["tau1"], g["tau2"]))
        return {**best, "meets_rule": False}
    best = min(ok, key=lambda g: (round(g["usd_per_item"], 12), -g["tau1"], -g["tau2"]))
    return {**best, "meets_rule": True}


def _auroc(pos: list[float], neg: list[float]) -> float | None:
    """P(confidence on a right answer > confidence on a wrong one), ties count half."""
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def rate_one(checks: dict) -> dict:
    sim = simulate(checks)
    choice = pick(sim)
    taus = {"luna": choice["tau1"], "sonnet": choice["tau2"]}
    pos, neg, cost, lat = [], [], [], []
    caught = missed = held_right = released_right = parse_fail = n_checks = 0
    for ds, _ in rr.DATASETS:
        ans = lr._dev_answers(ds)
        for i in sorted(set(ans["luna"]) & set(ans["sonnet"]) & set(ans["opus"])):
            for tier in ("luna", "sonnet"):
                c = checks.get((ds, i, tier))
                if c is None or c.get("structural_fail") or not structural(ans[tier][i])["ok"]:
                    continue
                n_checks += 1
                cost.append(float(c["cost_usd"]))
                if c.get("latency_ms") is not None:
                    lat.append(float(c["latency_ms"]))
                if c.get("verdict") is None:
                    parse_fail += 1
                ok = bool(ans[tier][i]["pass"])
                (pos if ok else neg).append(float(c["confidence"]))
                held = c["confidence"] < taus[tier]
                if ok:
                    held_right += held
                    released_right += not held
                else:
                    caught += held
                    missed += not held
    lat.sort()
    return {
        "tau1": choice["tau1"], "tau2": choice["tau2"], "meets_rule": choice["meets_rule"],
        "dev_accuracy": choice["accuracy"], "always_sonnet_accuracy": sim["always_sonnet_accuracy"],
        "usd_per_item": choice["usd_per_item"], "to_sonnet": choice["to_sonnet"], "to_opus": choice["to_opus"],
        "auroc": _auroc(pos, neg), "checks": n_checks, "parse_fail": parse_fail,
        "wrong_caught": caught, "wrong_missed": missed, "right_escalated": held_right, "right_released": released_right,
        "catch_rate": caught / (caught + missed) if caught + missed else None,
        "false_escalation_rate": held_right / (held_right + released_right) if held_right + released_right else None,
        "usd_per_check": sum(cost) / len(cost) if cost else 0.0,
        "p50_check_ms": lat[len(lat) // 2] if lat else None,
    }


def rate(all_checks: dict[str, dict]) -> dict:
    """Rate every checker on its own dev checks and select one with the pre-registered rule (module docstring)."""
    rows = {name: {**rate_one(c), "model": checker(name)} for name, c in all_checks.items()}
    ok = [n for n, r in rows.items() if r["meets_rule"]]
    if ok:
        best = min(ok, key=lambda n: (round(rows[n]["usd_per_item"], 6), -(rows[n]["auroc"] or 0.0)))
        why = "meets the rule at the lowest pooled dev cost per item"
    else:
        best = max(rows, key=lambda n: (rows[n]["dev_accuracy"], rows[n]["auroc"] or 0.0))
        why = "no checker meets the rule: highest dev accuracy"
    out = {"selected": best, "why": why, "checkers": rows,
           "rule": "meets_rule, then lowest usd_per_item, ties within $0.000001 to higher AUROC; dev150 only"}
    RATING.parent.mkdir(parents=True, exist_ok=True)
    RATING.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return out


def freeze(sim: dict, choice: dict, model: dict | None = None, rating: dict | None = None) -> dict:
    from routing_demo.harness import ds_common as C
    cells = C.cells(None)
    body = {
        "router": "cascade",
        "design": "docs/DESIGN-eval-driven-cascade.md",
        "tiers": ["gpt-6-luna:none", "sonnet-5.5:medium", "opus-5.5:medium"],
        "tier_request_shapes": {c: cells[c]["request_shape"] for c in ("gpt-6-luna:none", "sonnet-5.5:medium", "opus-5.5:medium")},
        "check_model": model or check_model(),
        "checker_selection": ({"selected": rating["selected"], "why": rating["why"], "rule": rating["rule"],
                               "candidates": sorted(rating["checkers"])} if rating else None),
        "check_prompt_sha256": check_prompt_sha(),
        "check_max_tokens": CHECK_MAX_TOKENS,
        "structural_rules": "v1: escalate without a check if the answer is empty or stopped at max_tokens",
        "tau1": choice["tau1"], "tau2": choice["tau2"],
        "rule": "lowest pooled dev150 cost per item with pooled dev cascade accuracy >= pooled dev always-Sonnet "
                "accuracy; ties go to the higher tau (design §1.4)",
        "dev": {"n": sim["n"], "always_sonnet_accuracy": sim["always_sonnet_accuracy"], "chosen": choice},
    }
    out = {**body, "router_config_sha256": lr.sha256_json(body)}
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    (FROZEN.parent / "cascade").mkdir(parents=True, exist_ok=True)
    (FROZEN.parent / "cascade" / "dev_grid.json").write_text(json.dumps(sim, indent=1) + "\n")
    return out


def load_frozen() -> dict:
    f = rr.load_json(FROZEN)
    body = {k: v for k, v in f.items() if k != "router_config_sha256"}
    if lr.sha256_json(body) != f["router_config_sha256"]:
        raise SystemExit("refused: data/live/cascade.frozen.json does not match its hash")
    if f["check_prompt_sha256"] != check_prompt_sha():
        raise SystemExit("refused: the check prompt changed after the cascade was frozen")
    return f


def append_jsonl(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(obj, sort_keys=True) + "\n")
