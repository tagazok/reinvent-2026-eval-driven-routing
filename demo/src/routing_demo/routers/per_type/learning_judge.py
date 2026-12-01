"""Learning judge: the dynamic router's label-free learning signal (DECISIONS.md 18-19).

A second small model, NOT the routing Decider, sees the request AND the answer and says correct / incorrect.
It never sees a dataset label or a reference answer. GPT-5.6 Sol (models.judge, reference-based) stays the final
vote; this module also measures agreement of the two per request type (the 85% gate) and against labels.

Backends (config.json learning_judge.backend): "bedrock" (default, Ministral 3 14B) or "openai_compat" (a local
model on the Mac later). Verdicts are cached per (request id, tier) in data/learning_judge.<set>.json.

  uv run python -m routing_demo.routers.per_type.learning_judge run --set dev [--estimate]       # judge every cached benchmark answer (PAID, tiny)
  uv run python -m routing_demo.routers.per_type.learning_judge agreement --set dev              # per-type agreement vs Sol and vs labels (no calls)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo.core import evalsets
from routing_demo.core.models import CONFIG, LABEL_FREE_RUBRIC, RUBRICS, check_budget, client, record_spend

LJ_OUT = {k: evalsets.DATA_DIR / f"learning_judge.{k}.json" for k in ("dev", "heldout")}
AGREE_OUT = {k: evalsets.DATA_DIR / f"agreement.{k}.json" for k in ("dev", "heldout")}
TYPE_OF_SLICE = {"faq": "faq", "extraction": "extraction", "reasoning": "reasoning", "out_of_scope": "out_of_scope"}


def cfg() -> dict:
    return CONFIG["learning_judge"]


def price() -> tuple[float, float]:
    c = cfg()
    if c.get("backend", "bedrock") == "bedrock" and (not isinstance(c.get("in"), (int, float)) or
                                                     not isinstance(c.get("out"), (int, float))):
        raise SystemExit("refused: config.json learning_judge has no price (see PRICING.md).")
    return float(c.get("in") or 0), float(c.get("out") or 0)


def prompt_for(request: str, answer: str, type_: str) -> str:
    rubric = RUBRICS[LABEL_FREE_RUBRIC.get(type_, "free_faq")]
    return ("You check answers of a customer-support assistant. Decide if the answer is CORRECT for the request.\n"
            f"Criteria: {rubric}\n\nRequest:\n{request}\n\nAnswer:\n{answer}\n\n"
            'Reply with ONLY JSON: {"correct": true} or {"correct": false}')


def est_cost(request_chars: int, answer_chars: int, type_: str) -> float:
    pin, pout = price()
    chars = len(prompt_for("", "", type_)) + request_chars + answer_chars
    return (chars / 4 * pin + cfg().get("est_output_tokens", 30) * pout) / 1e6


def parse(raw: str) -> bool | None:
    m = re.search(r'"correct"\s*:\s*(true|false)', raw, re.I)
    if m:
        return m.group(1).lower() == "true"
    m = re.search(r"\b(correct|incorrect)\b", raw, re.I)
    return None if not m else m.group(1).lower() == "correct"


def judge(request: str, answer: str, type_: str) -> dict:
    """-> {"pass": bool|None, "raw", "in", "out", "cost_usd", "latency_ms"}; pass None = unparseable (counts as fail)."""
    c = cfg()
    text = prompt_for(request, answer, type_)
    t0 = time.perf_counter()
    if c.get("backend", "bedrock") == "bedrock":
        pin, pout = price()
        check_budget(what="learning-judge call")
        r = client().converse(modelId=c["id"], messages=[{"role": "user", "content": [{"text": text}]}],
                              inferenceConfig={"maxTokens": c.get("max_tokens", 120), "temperature": 0})
        raw = "".join(x.get("text", "") for x in r["output"]["message"]["content"]).strip()
        u = r.get("usage", {})
        tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
        usd = (tin * pin + tout * pout) / 1e6
        record_spend(c["id"], usd, os.environ.get("DEMO_STEP", "learning_judge"), tin, tout)
    elif c["backend"] == "openai_compat":
        import httpx
        oc = c["openai_compat"]
        r = httpx.post(f"{oc['base_url']}/chat/completions", timeout=120, json={
            "model": oc["model"], "temperature": 0, "max_tokens": c.get("max_tokens", 120),
            "messages": [{"role": "user", "content": text}]}).json()
        raw = r["choices"][0]["message"]["content"].strip()
        tin, tout = r.get("usage", {}).get("prompt_tokens", 0), r.get("usage", {}).get("completion_tokens", 0)
        pin, pout = float(c.get("in") or 0), float(c.get("out") or 0)
        usd = (tin * pin + tout * pout) / 1e6
    else:
        raise SystemExit(f"unknown learning_judge.backend {c['backend']}")
    return {"pass": parse(raw), "raw": raw[:200], "in": tin, "out": tout, "cost_usd": usd,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1)}


# ------------------------------------------------------------------ batch run over benchmark answers
def _work(set_name: str) -> tuple[list[tuple[str, dict, dict, str]], dict]:
    """(key, row, bench entry, predicted type) for every benchmark answer not yet judged."""
    from routing_demo.routers.per_type import simulate
    rows = {r["id"]: r for r in evalsets.load(set_name)}
    bench = json.loads(evalsets.BENCHMARK_OUT[set_name].read_text())
    decs = json.loads(simulate.DYN_DECISIONS[set_name].read_text())
    cache = json.loads(LJ_OUT[set_name].read_text()) if LJ_OUT[set_name].exists() else {}
    todo = []
    for k, e in bench.items():
        if k in cache or e["id"] not in rows or e["id"] not in decs:
            continue
        todo.append((k, rows[e["id"]], e, decs[e["id"]]["pred"]))
    return todo, cache


def run(set_name: str, estimate_only: bool = False, workers: int = 8) -> None:
    todo, cache = _work(set_name)
    est = sum(est_cost(len(r["prompt"]), len(e["text"]), t) for _, r, e, t in todo)
    print(f"learning judge ({cfg()['id']}) on {set_name}: {len(todo)} answers to judge ({len(cache)} cached), ~${est:.2f}")
    if estimate_only or not todo:
        return
    check_budget(est, "learning-judge batch")
    os.environ.setdefault("DEMO_STEP", f"learning_judge.{set_name}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(judge, r["prompt"], e["text"], t): (k, t) for k, r, e, t in todo}
        for i, f in enumerate(as_completed(futs), 1):
            k, t = futs[f]
            try:
                cache[k] = {**f.result(), "type": t}
            except SystemExit as ex:  # budget stop: save, cancel the rest
                LJ_OUT[set_name].write_text(json.dumps(cache, indent=0))
                for g in futs:
                    g.cancel()
                print(f"STOP: {ex}", flush=True)
                raise
            except Exception as ex:  # keep going; a re-run fills the gaps
                print(k, "ERROR", ex)
            if i % 50 == 0:
                LJ_OUT[set_name].write_text(json.dumps(cache, indent=0))
                print(f"{i}/{len(todo)}", flush=True)
    LJ_OUT[set_name].write_text(json.dumps(cache, indent=0))
    print(f"wrote {LJ_OUT[set_name]}")


# ------------------------------------------------------------------ label-derived gold (where one exists)
_NUM = re.compile(r"-?\d[\d,]*\.?\d*")


def _last_number(text: str) -> float | None:
    nums = _NUM.findall(text.replace("$", ""))
    for n in reversed(nums):
        try:
            return float(n.replace(",", "").rstrip("."))
        except ValueError:
            continue
    return None


def gold_pass(row: dict, answer: str) -> bool | None:
    """Deterministic check from the dataset label, only where the label determines correctness:
    GSM8K (final number == reference) and CUAD (every annotated clause quoted, or empty list when none).
    Banking77 / CLINC labels are intents, not answers: None (no gold)."""
    if row["source"] == "gsm8k":
        ref = _last_number(str(row["expected"]))
        got = _last_number(answer)
        return ref is not None and got is not None and abs(ref - got) < 1e-6
    if row["source"] == "cuad":
        try:
            s, e = answer.find("{"), answer.rfind("}")
            out = json.loads(answer[s:e + 1])["clauses"]
        except Exception:
            return False
        exp = row["expected"]
        exp = json.loads(exp) if isinstance(exp, str) else exp
        ref = exp.get("clauses", []) if isinstance(exp, dict) else exp
        norm = lambda x: re.sub(r"\W+", " ", str(x)).lower().strip()
        if not ref:
            return len(out) == 0
        got = " || ".join(norm(q) for q in out)
        return all(norm(c)[:80] in got for c in ref)
    return None


def agreement(set_name: str, by: str = "pred") -> dict:
    """Per request type: learning judge vs GPT-5.6 Sol (reference verdict = final vote), and vs label-derived gold.
    `by`: "pred" = Decider-predicted type (what the router gates on), "slice" = true dataset slice (for slides)."""
    rows = {r["id"]: r for r in evalsets.load(set_name)}
    bench = json.loads(evalsets.BENCHMARK_OUT[set_name].read_text())
    lj = json.loads(LJ_OUT[set_name].read_text())
    res: dict[str, dict] = {}
    for k, v in lj.items():
        e, r = bench.get(k), rows.get(k.rsplit(":", 1)[0])
        if e is None or r is None:
            continue
        typ = v["type"] if by == "pred" else r["slice"]
        tier = e["tier"]
        for key in (typ, f"{typ}@{tier}"):
            d = res.setdefault(key, {"n": 0, "agree_sol": 0, "n_gold": 0, "agree_gold": 0, "sol_gold_n": 0,
                                     "sol_gold": 0, "lj_pass": 0, "sol_pass": 0, "unparseable": 0})
            lp = bool(v["pass"])
            d["unparseable"] += v["pass"] is None
            d["n"] += 1
            d["agree_sol"] += lp == bool(e["pass"])
            d["lj_pass"] += lp
            d["sol_pass"] += bool(e["pass"])
            g = gold_pass(r, e["text"])
            if g is not None:
                d["n_gold"] += 1
                d["agree_gold"] += lp == g
                d["sol_gold_n"] += 1
                d["sol_gold"] += bool(e["pass"]) == g
    for d in res.values():
        d["agreement_vs_sol"] = d["agree_sol"] / d["n"] if d["n"] else None
        d["agreement_vs_gold"] = d["agree_gold"] / d["n_gold"] if d["n_gold"] else None
        d["sol_vs_gold"] = d["sol_gold"] / d["sol_gold_n"] if d["sol_gold_n"] else None
    return res


def family_of(model_id: str) -> str | None:
    """Model family from config (learning judge, small candidates, cross-family checker, final judge)."""
    ms = [CONFIG["learning_judge"], CONFIG["cross_family_check"], CONFIG["judge"],
          *CONFIG.get("small_candidates", {}).get("models", [])]
    for m in ms:
        if model_id in (m.get("id"), m.get("base_model_id")):
            return m.get("family")
    return None


def needs_cross(judge_id: str) -> bool:
    """Same family as the final judge (Sol) -> the gate also needs agreement vs the cross-family checker."""
    return family_of(judge_id) == CONFIG["judge"].get("family", "OpenAI")


def gate_value(entry: dict | None, judge_id: str | None = None) -> float | None:
    """Agreement the 85% gate uses: vs Sol, or min(vs Sol, vs DeepSeek) for a judge in Sol's family (None if the
    cross-family agreement is missing: the gate stays closed)."""
    if not entry or entry.get("agreement_vs_sol") is None:
        return None
    if needs_cross(judge_id or CONFIG["learning_judge"]["id"]):
        x = entry.get("agreement_vs_cross")
        return None if x is None else min(entry["agreement_vs_sol"], x)
    return entry["agreement_vs_sol"]


def gate_ok(entry: dict | None, judge_id: str | None = None) -> bool:
    g = CONFIG["dynamic_router"]["agreement_gate"]
    v = gate_value(entry, judge_id)
    n = entry.get("n", 0) if entry else 0
    if entry and needs_cross(judge_id or CONFIG["learning_judge"]["id"]):
        n = min(n, entry.get("n_cross", n))
    return v is not None and n >= g["min_n"] and v >= g["min_agreement"]


def gate(set_name: str = "dev", judge_id: str | None = None) -> dict[str, bool]:
    """type -> True if the dynamic router may learn on it (gate_value on DEV >= min_agreement, n >= min_n)."""
    p = AGREE_OUT[set_name]
    if not p.exists():
        raise SystemExit(f"no {p.name}: run `learning_judge.py agreement --set {set_name}` first")
    a = json.loads(p.read_text())["by_pred"]
    return {t: gate_ok(a.get(t), judge_id) for t in CONFIG["dynamic_router"]["types"]}


def print_agreement(title: str, res: dict) -> None:
    print(f"\n{title}")
    print(f"{'type':<22}{'n':>5}{'LJ vs Sol':>11}{'n gold':>8}{'LJ vs gold':>12}{'Sol vs gold':>13}{'LJ pass':>9}{'Sol pass':>10}")
    for k in sorted(res):
        d = res[k]
        f = lambda x: "  n/a" if x is None else f"{x:6.1%}"
        print(f"{k:<22}{d['n']:>5}{f(d['agreement_vs_sol']):>11}{d['n_gold']:>8}{f(d['agreement_vs_gold']):>12}"
              f"{f(d['sol_vs_gold']):>13}{d['lj_pass'] / d['n']:>9.0%}{d['sol_pass'] / d['n']:>10.0%}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["run", "agreement"])
    ap.add_argument("--set", choices=["dev", "heldout"], default="dev")
    ap.add_argument("--estimate", action="store_true")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.set, a.estimate)
        return
    by_pred, by_slice = agreement(a.set, "pred"), agreement(a.set, "slice")
    AGREE_OUT[a.set].write_text(json.dumps({"judge": cfg()["id"], "by_pred": by_pred, "by_slice": by_slice}, indent=1))
    print_agreement(f"{a.set}: learning judge vs GPT-5.6 Sol / labels, by Decider-predicted type (gate)", by_pred)
    print_agreement(f"{a.set}: by true dataset slice (slides)", by_slice)
    if a.set == "dev":
        g = CONFIG["dynamic_router"]["agreement_gate"]
        print(f"\ngate (>= {g['min_agreement']:.0%} vs Sol, n >= {g['min_n']}): {gate('dev')}")


if __name__ == "__main__":
    main()
