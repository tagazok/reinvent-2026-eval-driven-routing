"""New small candidates (Luca 2026-10-31): cost matrix ($0) and a dev-only paid run gated by --confirm-paid.

config.json "small_candidates" holds, per model: Bedrock id, family, price + source, availability on hero-main
(us-east-1) and how reasoning is configured (from the AWS model cards / docs; unverified paths are labelled).

  uv run python -m routing_demo.harness.candidates matrix
      -> data/estimate.small_candidates.json + .md. Model x reasoning level, dev pass (360 items) and held-out pass
         (1,350 items), as cheap answerer and as small judge. Token lengths are the measured dev means; reasoning
         tokens are a labelled ASSUMPTION, so every row also carries the slope ($ per +1k reasoning tokens per call)
         and a worst case (every call hits the max_tokens cap).
  uv run python -m routing_demo.harness.candidates run --role answerer --candidates gpt-oss-20b:low,nova-lite:none --confirm-paid
  uv run python -m routing_demo.harness.candidates run --role judge    --candidates gemma-3-12b:none --confirm-paid
      PAID. Refuses without --confirm-paid, on any set but dev, for models whose agreement is not accepted
      (re-checked on the free control plane first), and over budget. Selection on dev only; held-out once, frozen.

Roles. Answerer: the candidate replaces Nova Micro as the small tier on the 360 dev items; each answer is graded by
GPT-5.6 Sol (final vote) and Ministral 3 14B (learning judge); OpenAI-family answerers (same family as Sol) also get
the DeepSeek V3.2 cross-family verdict on every answer. Judge: the candidate grades the 720 recorded dev answers
(Nova Micro + Opus 5.5) with the learning-judge prompt; agreement vs the Sol verdicts on disk costs $0. A judge in
Sol's family (OpenAI: GPT-5.6 Luna, GPT-6 Luna, gpt-oss) also needs a DeepSeek V3.2 verdict on ALL 720 answers
(Sol's reference-based prompt; cached in data/candidates/cross.deepseek.dev.json, so paid once for all OpenAI judges)
and its 85% gate per type is min(agreement vs Sol, agreement vs DeepSeek) (learning_judge.gate_ok).
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo.core import evalsets

DEV_N = {"faq": 120, "extraction": 80, "reasoning": 80, "out_of_scope": 80}            # dev_calib_v1, 360
HELDOUT_N = {"faq": 450, "out_of_scope": 300, "reasoning": 300, "extraction": 300}     # DECISIONS #3, 1,350
SETS = {"dev": DEV_N, "heldout": HELDOUT_N}
OUT_JSON = evalsets.DATA_DIR / "estimate.small_candidates.json"
OUT_MD = evalsets.DATA_DIR / "estimate.small_candidates.md"
RUN_DIR = evalsets.DATA_DIR / "candidates"
FINAL_FAMILY, LJ_FAMILY, CROSS_FAMILY = "OpenAI", "Mistral", "DeepSeek"
CANDIDATE_FAMILIES = {"small": "Amazon", "large": "Anthropic"}   # Nova Micro, Opus 5.5
CROSS_CACHE = RUN_DIR / "cross.deepseek.dev.json"   # DeepSeek verdicts on the 720 recorded dev answers (shared)


def config() -> dict:
    from routing_demo.core.models import CONFIG
    return CONFIG


def cands() -> dict:
    return {m["key"]: m for m in config()["small_candidates"]["models"]}


# ------------------------------------------------------------------ measured dev token means (no model calls)
def measured(bench: dict | None = None, lj: dict | None = None) -> dict:
    """{slice: {tier: {...means}}} from the recorded dev run: candidate in/out (Nova Micro / Opus tokenizers), Sol
    judge in/out, learning-judge in/out (Ministral tokenizer)."""
    from routing_demo.routers.per_type import learning_judge
    bench = bench if bench is not None else json.loads(evalsets.BENCHMARK_OUT["dev"].read_text())
    lj = lj if lj is not None else json.loads(learning_judge.LJ_OUT["dev"].read_text())
    acc: dict = {}
    for k, v in bench.items():
        tier = k.rsplit(":", 1)[1]
        a = acc.setdefault(v["slice"], {}).setdefault(tier, {"n": 0, "in": 0, "out": 0, "j_in": 0, "j_out": 0,
                                                             "lj_in": 0, "lj_out": 0})
        a["n"] += 1
        a["in"] += v["input_tokens"]
        a["out"] += v["output_tokens"]
        a["j_in"] += v.get("judge_input_tokens", 0)
        a["j_out"] += v.get("judge_output_tokens", 0)
        e = lj.get(k, {})
        a["lj_in"] += e.get("in", 0)
        a["lj_out"] += e.get("out", 0)
    return {s: {t: {f: (x if f == "n" else x / a["n"]) for f, x in a.items()} for t, a in d.items()}
            for s, d in acc.items()}


# ------------------------------------------------------------------ family flags
def flags(m: dict, role: str) -> list[str]:
    f = m["family"]
    out = []
    if role == "answerer":
        if f == FINAL_FAMILY:
            out.append("SAME FAMILY AS FINAL JUDGE (Sol, OpenAI): DeepSeek V3.2 cross-family verdict on every answer")
        if f == LJ_FAMILY:
            out.append("same family as the learning judge (Ministral): LJ verdicts on its answers may self-prefer")
        if f == CROSS_FAMILY:
            out.append("same family as the cross-family checker (DeepSeek): a cross-check would need a 4th family")
    else:
        if f == CANDIDATE_FAMILIES["small"]:
            out.append("judges Nova Micro answers (Amazon): DeepSeek V3.2 cross-check on the 360 small-tier answers")
        if f == CANDIDATE_FAMILIES["large"]:
            out.append("judges Opus 5.5 answers (Anthropic): DeepSeek V3.2 cross-check on the 360 large-tier answers")
        if f == FINAL_FAMILY:
            out.append("SAME FAMILY AS FINAL JUDGE (Sol, OpenAI): DeepSeek V3.2 verdict on ALL answers; the 85% gate "
                       "uses min(agreement vs Sol, agreement vs DeepSeek)")
        if f == CROSS_FAMILY:
            out.append("is the cross-family checker's family: pick another checker before using it as a judge")
    return out


def _cross_cost(tok: dict, slices: dict, tiers, n_override: int | None = None) -> float:
    """DeepSeek V3.2 second verdict with the Sol (reference-based) prompt: measured Sol judge input tokens; output =
    config est_output_tokens (assumption)."""
    xc = config()["cross_family_check"]
    per = []
    for s, n in slices.items():
        for t in tiers:
            per.append((n, (tok[s][t]["j_in"] * xc["in"] + xc.get("est_output_tokens", 66) * xc["out"]) / 1e6))
    total_n = sum(n for n, _ in per)
    usd = sum(n * c for n, c in per)
    return usd if n_override is None else usd / total_n * n_override


def estimate(m: dict, level: str, role: str, set_name: str, tok: dict) -> dict:
    """USD for one pass. Typical = measured tokens + ASSUMED reasoning tokens; slope = +1k reasoning tokens/call;
    worst = every call emits max_tokens (or the model max where the cap must be unset)."""
    sc = config()["small_candidates"]
    pin, pout = m["in"], m["out"]
    if pin is None or pout is None:
        return {"typical": None, "note": "price unknown"}
    slices = SETS[set_name]
    rtok = sc["reasoning_tokens_assumption"][role][level]
    cap = sc["max_tokens_by_level"][role][level]
    if m["reasoning"]["control"] == "nova2" and level == "high":
        cap = m.get("model_max_output_tokens") or 64000      # docs: do not set maxTokens with high
    if m.get("model_max_output_tokens"):
        cap = min(cap, m["model_max_output_tokens"])
    cand = slope = worst = overhead = cross = 0.0
    calls = 0
    if role == "answerer":
        jc, ljc = config()["judge"], config()["learning_judge"]
        for s, n in slices.items():
            t = tok[s]["small"]          # Nova Micro measured tokens as the length proxy (labelled)
            cand += n * (t["in"] * pin + (t["out"] + rtok) * pout) / 1e6
            worst += n * (t["in"] * pin + cap * pout) / 1e6
            overhead += n * ((t["j_in"] * jc["in"] + t["j_out"] * jc["out"]) +
                             (t["lj_in"] * ljc["in"] + t["lj_out"] * ljc["out"])) / 1e6
            calls += n
        if m["family"] == FINAL_FAMILY:
            cross += _cross_cost(tok, slices, ["small"])
    else:
        for s, n in slices.items():
            for tier in ("small", "large"):
                t = tok[s][tier]
                cand += n * (t["lj_in"] * pin + (t["lj_out"] + rtok) * pout) / 1e6
                worst += n * (t["lj_in"] * pin + cap * pout) / 1e6
                calls += n
        if m["family"] == CANDIDATE_FAMILIES["small"]:
            cross += _cross_cost(tok, slices, ["small"])
        if m["family"] == CANDIDATE_FAMILIES["large"]:
            cross += _cross_cost(tok, slices, ["large"])
        if m["family"] == FINAL_FAMILY:
            cross += _cross_cost(tok, slices, ["small", "large"])    # every answer judged (720 dev / 2,700 held-out)
    overhead += cross
    slope = calls * 1000 * pout / 1e6
    return {"calls": calls, "reasoning_tokens_assumed": rtok, "max_tokens": cap, "candidate": cand,
            "eval_overhead": overhead, "typical": cand + overhead, "per_1k_reasoning": slope,
            "worst": worst + overhead, "cross_check": cross}


def matrix(tok: dict | None = None) -> dict:
    tok = tok or measured()
    rows = []
    for k, m in cands().items():
        for level in m["reasoning"]["levels"]:
            for role in ("answerer", "judge"):
                r = {"key": k, "id": m["id"], "family": m["family"], "level": level, "role": role,
                     "availability": m["availability"]["status"], "flags": flags(m, role),
                     "price_is_proxy": bool(m.get("price_is_proxy")),
                     "reasoning_official": m["reasoning"].get("official")}
                for s in SETS:
                    r[s] = estimate(m, level, role, s, tok)
                rows.append(r)
    res = {"_label": "ESTIMATE, no model called. Token lengths: measured dev means (answerer: Nova Micro's visible "
                     "answer as a length proxy; judge: Ministral learning-judge prompt lengths). Reasoning tokens: "
                     "ASSUMPTION from config small_candidates.reasoning_tokens_assumption. Held-out: dev per-slice "
                     "means x DECISIONS #3 counts (held-out files not opened).",
           "sets": SETS, "measured": tok, "rows": rows}
    return res


def md(res: dict) -> str:
    L = ["## Small candidates: cost matrix (ESTIMATE, $0)", "", res["_label"], "",
         "typical = candidate tokens + eval overhead (answerer: Sol + Ministral LJ [+ DeepSeek for OpenAI family]; "
         "judge: DeepSeek cross-check where flagged; OpenAI-family judges: DeepSeek on all answers, column 'cross'). +1k = extra $ per +1,000 reasoning tokens per call. worst = every "
         "call at max_tokens.", "",
         "| model | access | level | role | dev: model only | dev cross | dev typical | dev +1k | dev worst | held-out: model only | held-out cross | held-out typical | held-out worst | flags |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        d, h = r["dev"], r["heldout"]
        fl = "; ".join(x.split(":")[0] for x in r["flags"]) + (" [price proxy]" if r["price_is_proxy"] else "")
        cx = lambda e: f"${e['cross_check']:.2f}" if e.get("cross_check") else "-"
        L.append(f"| {r['key']} | {r['availability']} | {r['level']} | {r['role']} | ${d['candidate']:.2f} | {cx(d)} | ${d['typical']:.2f} | "
                 f"${d['per_1k_reasoning']:.2f} | ${d['worst']:.2f} | ${h['candidate']:.2f} | {cx(h)} | ${h['typical']:.2f} | "
                 f"${h['worst']:.2f} | {fl} |")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ paid run (dev only, gated)
def request_fields(m: dict, level: str, role: str) -> tuple[dict, dict]:
    """-> (inferenceConfig, additionalModelRequestFields) for Converse. Unverified paths are checked by the first
    call of the run (a rejected field raises; nothing is retried with a different shape)."""
    sc = config()["small_candidates"]
    cap = sc["max_tokens_by_level"][role][level]
    if m.get("model_max_output_tokens"):
        cap = min(cap, m["model_max_output_tokens"])
    inf, extra = {"maxTokens": cap, "temperature": 0}, {}
    c = m["reasoning"]["control"]
    if c == "nova2" and level != "off":
        extra = {"reasoningConfig": {"type": "enabled", "maxReasoningEffort": level}}
        if level == "high":
            inf = {}
    elif c == "anthropic_budget" and level != "off":
        extra = {"thinking": {"type": "enabled", "budget_tokens": int(level.split("_")[1])}}
        inf.pop("temperature")
    elif c == "anthropic_effort":
        if level == "off":
            extra = {"thinking": {"type": "disabled"}}
        else:
            extra = {"output_config": {"effort": level}}
            inf.pop("temperature")
    elif c == "openai_effort":
        extra = {"reasoning": {"effort": level}}
    elif c == "oss_effort":
        extra = {"reasoning_effort": level}
    return inf, extra


def converse(m: dict, level: str, role: str, system: str | None, text: str, cl=None) -> dict:
    from routing_demo.core.models import check_budget, client, record_spend
    check_budget(what=f"call to {m['id']}")
    inf, extra = request_fields(m, level, role)
    kw = {"modelId": m["id"], "messages": [{"role": "user", "content": [{"text": text}]}]}
    if inf:
        kw["inferenceConfig"] = inf
    if extra:
        kw["additionalModelRequestFields"] = extra
    if system:
        kw["system"] = [{"text": system}]
    r = (cl or client()).converse(**kw)
    out = "".join(x.get("text", "") for x in r["output"]["message"]["content"] if "text" in x).strip()
    u = r.get("usage", {})
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    usd = (tin * m["in"] + tout * m["out"]) / 1e6
    record_spend(m["id"], usd, os.environ.get("DEMO_STEP", f"candidates.{role}.{m['key']}.{level}"), tin, tout)
    return {"text": out, "in": tin, "out": tout, "cost_usd": usd}


def live_access(m: dict, ctl=None) -> str:
    """Free control-plane re-check: 'invocable' or a refusal reason."""
    if ctl is None:
        import boto3
        from routing_demo.core.models import aws_profile
        ctl = boto3.Session(profile_name=aws_profile()).client("bedrock", region_name=config()["region"])
    a = ctl.get_foundation_model_availability(modelId=m["base_model_id"])
    bad = {k: v for k, v in (("agreement", a["agreementAvailability"]["status"]), ("authorization", a["authorizationStatus"]),
                             ("entitlement", a["entitlementAvailability"]), ("region", a["regionAvailability"]))
           if v not in ("AVAILABLE", "AUTHORIZED")}
    return "invocable" if not bad else f"not invocable: {bad}"


def parse_selection(spec: str) -> list[tuple[dict, str]]:
    cs, out = cands(), []
    for part in [p for p in spec.split(",") if p]:
        k, _, level = part.partition(":")
        if k not in cs:
            raise SystemExit(f"unknown candidate {k}; known: {', '.join(cs)}")
        level = level or cs[k]["reasoning"]["default"].split()[0]
        if level not in cs[k]["reasoning"]["levels"]:
            raise SystemExit(f"{k}: level {level} not in {cs[k]['reasoning']['levels']}")
        out.append((cs[k], level))
    return out


def run(spec: str, role: str, confirm: bool, set_name: str = "dev", limit: int | None = None, workers: int = 4,
        ctl=None) -> None:
    if not confirm:
        raise SystemExit("refused: PAID pass. Re-run with --confirm-paid only after Luca's explicit OK.")
    if set_name != "dev":
        raise SystemExit("refused: candidate selection runs on DEV only; held-out is used once, with the pick frozen.")
    sel = parse_selection(spec)
    for m, _ in sel:
        if m["availability"]["status"] != "invocable":
            raise SystemExit(f"refused: {m['key']} needs model access ({m['availability']['detail']})")
        s = live_access(m, ctl)
        if s != "invocable":
            raise SystemExit(f"refused: {m['key']} {s}")
    from routing_demo.core.models import check_budget
    tok = measured()
    total = sum(estimate(m, lv, role, "dev", tok)["typical"] for m, lv in sel)
    check_budget(total, f"small-candidate {role} dev pass ~${total:.2f}")
    from routing_demo.routers.per_type import learning_judge
    from routing_demo.routers.per_type import simulate
    from routing_demo.core.models import judge, system_prompt
    rows = evalsets.load("dev")[:limit] if limit else evalsets.load("dev")
    dec = json.loads(simulate.DYN_DECISIONS["dev"].read_text())
    bench = json.loads(evalsets.BENCHMARK_OUT["dev"].read_text())
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    xc = config()["cross_family_check"]
    for m, level in sel:
        os.environ["DEMO_STEP"] = f"candidates.{role}.{m['key']}.{level}.dev"
        out_p = RUN_DIR / f"{m['key']}.{level}.{role}.dev.json"
        done = json.loads(out_p.read_text()) if out_p.exists() else {}
        if role == "answerer":
            def one(r):
                ty = dec[r["id"]]["pred"]
                a = converse(m, level, role, system_prompt("small", r.get("domain"), ty), r["prompt"])
                v = judge(r["prompt"], a["text"], r["slice"], r.get("expected"), r.get("rubric"))
                lj = learning_judge.judge(r["prompt"], a["text"], ty)
                e = {**a, "slice": r["slice"], "pred": ty, "pass": v["pass"], "reason": v.get("reason"),
                     "judge_cost_usd": v.get("judge_cost_usd"), "lj_pass": lj["pass"], "lj_cost_usd": lj["cost_usd"]}
                if m["family"] == FINAL_FAMILY:
                    x = judge(r["prompt"], a["text"], r["slice"], r.get("expected"), r.get("rubric"), model=xc)
                    e["cross_pass"], e["cross_cost_usd"] = x["pass"], x.get("judge_cost_usd")
                return r["id"], e
            work = [r for r in rows if r["id"] not in done]
        else:
            ids = {r["id"] for r in rows}
            by_id = {r["id"]: r for r in rows}

            def one(k):
                rid = k.rsplit(":", 1)[0]
                ty = dec[rid]["pred"]
                a = converse(m, level, role, None, learning_judge.prompt_for(by_id[rid]["prompt"], bench[k]["text"], ty))
                return k, {**a, "pass": learning_judge.parse(a["text"]), "sol_pass": bool(bench[k]["pass"]), "type": ty}
            work = [k for k in sorted(bench) if k.rsplit(":", 1)[0] in ids and k not in done]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(one, w) for w in work]
            for i, f in enumerate(as_completed(futs), 1):
                try:
                    k, e = f.result()
                    done[k] = e
                except SystemExit:
                    for g in futs:
                        g.cancel()
                    out_p.write_text(json.dumps(done, indent=1))
                    raise
                if i % 20 == 0:
                    out_p.write_text(json.dumps(done, indent=1))
        out_p.write_text(json.dumps(done, indent=1))
        if role == "answerer":
            q = sum(bool(e["pass"]) for e in done.values()) / max(1, len(done))
            print(f"{m['key']}:{level} answerer: Sol pass {q:.1%} on {len(done)} dev items, "
                  f"${sum(e['cost_usd'] for e in done.values()):.3f} candidate cost")
        else:
            cross = None
            if m["family"] == FINAL_FAMILY:
                os.environ["DEMO_STEP"] = "candidates.cross.deepseek.dev"
                cross = json.loads(CROSS_CACHE.read_text()) if CROSS_CACHE.exists() else {}

                def xone(k):
                    r = by_id[k.rsplit(":", 1)[0]]
                    x = judge(r["prompt"], bench[k]["text"], r["slice"], r.get("expected"), r.get("rubric"), model=xc)
                    return k, {"pass": bool(x["pass"]), "cost_usd": x.get("judge_cost_usd")}
                todo = [k for k in done if k not in cross]
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futs = [pool.submit(xone, k) for k in todo]
                    try:
                        for f in as_completed(futs):
                            k, e = f.result()
                            cross[k] = e
                    finally:
                        CROSS_CACHE.write_text(json.dumps(cross, indent=1))
            res = judge_agreement(done, cross, m["id"])
            (RUN_DIR / f"{m['key']}.{level}.judge.dev.agreement.json").write_text(json.dumps(res, indent=1) + "\n")
            for t, a in res.items():
                x = "" if a.get("agreement_vs_cross") is None else f", vs DeepSeek {a['agreement_vs_cross']:.1%}"
                print(f"{m['key']}:{level} judge [{t}]: vs Sol {a['agreement_vs_sol']:.1%}{x} (n={a['n']}) "
                      f"-> gate {'open' if a['gate'] else 'CLOSED'}")


def judge_agreement(done: dict, cross: dict | None, judge_id: str) -> dict:
    """Per routed type: agreement of the candidate judge with Sol and (when given) with DeepSeek on the SAME answers;
    gate per learning_judge.gate_ok (min of the two for a judge in Sol's family)."""
    from routing_demo.routers.per_type import learning_judge
    out: dict = {}
    for k, e in done.items():
        a = out.setdefault(e["type"], {"n": 0, "agree_sol": 0, "n_cross": 0, "agree_cross": 0})
        a["n"] += 1
        a["agree_sol"] += bool(e["pass"]) == bool(e["sol_pass"])
        if cross is not None and k in cross:
            a["n_cross"] += 1
            a["agree_cross"] += bool(e["pass"]) == bool(cross[k]["pass"])
    for a in out.values():
        a["agreement_vs_sol"] = a["agree_sol"] / a["n"]
        a["agreement_vs_cross"] = a["agree_cross"] / a["n_cross"] if a["n_cross"] else None
        a["gate_value"] = learning_judge.gate_value(a, judge_id)
        a["gate"] = learning_judge.gate_ok(a, judge_id)
    return dict(sorted(out.items()))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["matrix", "run"])
    ap.add_argument("--role", choices=["answerer", "judge"], default="answerer")
    ap.add_argument("--candidates", default="")
    ap.add_argument("--set", default="dev")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--confirm-paid", action="store_true")
    a = ap.parse_args()
    if a.cmd == "matrix":
        res = matrix()
        OUT_JSON.write_text(json.dumps(res, indent=1) + "\n")
        OUT_MD.write_text(md(res))
        print(OUT_MD.read_text())
    else:
        run(a.candidates, a.role, a.confirm_paid, a.set, a.limit, a.workers)


if __name__ == "__main__":
    main()
