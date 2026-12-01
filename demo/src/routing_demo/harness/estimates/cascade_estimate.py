"""$0 cost / latency projection for an eval-driven cascade (first tier -> Sonnet 5.5 -> Opus 5.5) on ARC.

DESIGN ONLY (docs/DESIGN-eval-driven-cascade.md). No Bedrock / AWS call: stdlib only, never imports models.py
or boto3. The FIRST TIER is a parameter (Luca 16 Nov: "First tier could be haiku or luna"):

  * haiku-5.5   Claude Haiku 5.5, thinking off, global.anthropic.claude-haiku-5-5, $0.10 / $0.50 (config.json
                small_candidates). The Haiku option (Luca 16 Nov). Access: agreement NOT_AVAILABLE on hero-main at the
                last $0 check (2026-10-31); Luca is enabling model access. NO measured tokens anywhere in the repo.
  * haiku-4.5   Claude Haiku 4.5, thinking off, $1.00 / $5.00 (generic_matrix). FALLBACK only; invocable.
  * gpt-6-luna  GPT-6 Luna, effort low, global.openai.gpt-6-luna (base openai.gpt-6-luna), $0.10 / $0.50
                (small_candidates). AVAILABLE / AUTHORIZED on hero-main us-east-1.

Token sources, in order of preference:
  1. MEASURED ARC records for the first tier, data/arc/{dev_arc,heldout_arc}/<arc_file>.json, if present.
  2. ESTIMATE: Sonnet-on-ARC measured tokens x (tier / Sonnet ratio on the plan D dev matrix 'reasoning' slice, same
     80 items, same generic prompt), from data/generic/<matrix_file> vs sonnet-5.5.medium.dev.json. Haiku 5.5 has no
     matrix data, so it borrows Haiku 4.5 (off) ratios: an estimate of an estimate.

Other inputs: Sonnet / Opus ARC measured records; prices from config.json; check tokens = ARC prompt + checked answer +
CHECK_PREAMBLE_TOKENS (ASSUMPTION), output = cross_family_check.est_output_tokens (an assumption in config.json).
Escalation rates are SCENARIOS (assumptions); 19.52% = Kiro's DeepSWE v1.1 handoff share, a different benchmark.

    python -m routing_demo.harness.estimates.cascade_estimate            # writes data/estimate.cascade_arc.{json,md}
"""
from __future__ import annotations

import json
import statistics as st

from routing_demo import paths

ROOT = paths.DEMO_ROOT
DATA = ROOT / "data"
CFG = json.loads((ROOT / "config.json").read_text())
OUT_JSON = DATA / "estimate.cascade_arc.json"
OUT_MD = DATA / "estimate.cascade_arc.md"

N_DEV, N_HELDOUT = 40, 300
WARMUP_N = 10                 # same discarded warmups per arm as generic_matrix / arc_run
CHECK_PREAMBLE_TOKENS = 100   # ASSUMPTION: generic check instructions on top of question + answer
ANALOGUE_SLICE = "reasoning"
SCENARIOS = {                 # ASSUMPTIONS: e1 = first tier -> Sonnet, e2 = Sonnet -> Opus given escalated
    "low": {"tokens": "p25", "e1": 0.05, "e2": 0.0},
    "expected": {"tokens": "mean", "e1": 0.1952, "e2": 0.25},
    "high": {"tokens": "p95", "e1": 0.40, "e2": 0.50},
}
SENSITIVITY_E1 = [0.0, 0.05, 0.10, 0.1952, 0.30, 0.40, 0.60, 1.0]


def _sc(key):
    return next(m for m in CFG["small_candidates"]["models"] if m["key"] == key)


def _gm(key):
    return next(m for m in CFG["generic_matrix"]["models"] if m["key"] == key)


FIRST_TIERS = {
    "haiku-5.5": {"label": "Claude Haiku 5.5 (thinking off)", "id": _sc("haiku-5.5")["id"], "family": "Anthropic",
                  "price": (_sc("haiku-5.5")["in"], _sc("haiku-5.5")["out"]), "level": "off",
                  "arc_file": "haiku-5.5", "matrix_file": "haiku-4.5.off.dev.json",
                  "matrix_note": "no Haiku 5.5 data in the repo: Haiku 4.5 (off) ratios used (estimate of an estimate)",
                  "access": _sc("haiku-5.5")["availability"]["status"], "role": "Haiku option (Luca 16 Nov)"},
    "haiku-4.5": {"label": "Claude Haiku 4.5 (thinking off)", "id": _gm("haiku-4.5")["id"], "family": "Anthropic",
                  "price": (_gm("haiku-4.5")["in"], _gm("haiku-4.5")["out"]), "level": "off",
                  "arc_file": "haiku-4.5", "matrix_file": "haiku-4.5.off.dev.json",
                  "matrix_note": "Haiku 4.5 (off) measured on the dev matrix", "access": "invocable",
                  "role": "fallback only"},
    "gpt-6-luna": {"label": "GPT-6 Luna (effort low)", "id": _sc("gpt-6-luna")["id"], "family": "OpenAI",
                   "price": (_sc("gpt-6-luna")["in"], _sc("gpt-6-luna")["out"]), "level": "low",
                   "arc_file": "luna", "matrix_file": "gpt-6-luna.low.dev.json",
                   "matrix_note": "GPT-6 Luna (low) measured on the dev matrix; 'low' = best overall dev-matrix pass "
                                  "of the Luna levels (273/360 vs none 268, medium 261), a generic choice",
                   "access": _sc("gpt-6-luna")["availability"]["status"], "role": "alternative first tier"},
}
DEFAULT_FIRST_TIERS = ("haiku-5.5", "gpt-6-luna")

CHECKERS = {   # independent check candidates; picked per checked answer by family (choose_checker)
    "deepseek-v3.2": {"id": CFG["cross_family_check"]["id"], "family": CFG["cross_family_check"]["family"],
                      "price": (CFG["cross_family_check"]["in"], CFG["cross_family_check"]["out"])},
    "gpt-6-luna": {"id": _sc("gpt-6-luna")["id"], "family": "OpenAI",
                   "price": (_sc("gpt-6-luna")["in"], _sc("gpt-6-luna")["out"])},
}
CHECKER_PRIORITY = ("deepseek-v3.2", "gpt-6-luna")   # DeepSeek = repo's cross-family check (prior default)


def choose_checker(checked_family: str, exclude_families=(), allow_cheaper: bool = False) -> str:
    """Checker for an answer of `checked_family`: never the same family as the answer (or any excluded family).
    Default = first in CHECKER_PRIORITY that qualifies; allow_cheaper = cheapest qualifying (still needs the dev gate)."""
    ok = [k for k in CHECKER_PRIORITY
          if CHECKERS[k]["family"] != checked_family and CHECKERS[k]["family"] not in exclude_families]
    if not ok:
        raise ValueError(f"no cross-family checker for {checked_family}")
    if allow_cheaper:
        return min(ok, key=lambda k: CHECKERS[k]["price"][1])
    return ok[0]


def pct(xs, p):
    xs = sorted(xs)
    i = (len(xs) - 1) * p
    lo = int(i)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def stat(xs, which):
    return {"p25": pct(xs, 0.25), "mean": st.mean(xs), "p50": pct(xs, 0.5), "p95": pct(xs, 0.95)}[which]


def usd(p, tin, tout):
    return (tin * p[0] + tout * p[1]) / 1e6


def _load_arc(arm):
    out = []
    for s in ("dev_arc", "heldout_arc"):
        p = DATA / "arc" / s / f"{arm}.json"
        if not p.exists():
            return None
        out += list(json.loads(p.read_text()).values())
    return out


def frozen_prices():
    fz = json.loads((DATA / "generic" / "heldout_v2.headline.frozen.json").read_text())["router"]["cells"]
    return tuple(fz["sonnet-5.5:medium"]["price_in_out_per_1M"]), tuple(fz["opus-5.5:medium"]["price_in_out_per_1M"])


def matrix_ratios(matrix_file):
    g = DATA / "generic"
    h = json.loads((g / matrix_file).read_text())
    s = json.loads((g / "sonnet-5.5.medium.dev.json").read_text())
    ks = [k for k in s if s[k].get("slice") == ANALOGUE_SLICE and k in h]
    return {
        "n_items": len(ks),
        "in_ratio": sum(h[k]["in"] for k in ks) / sum(s[k]["in"] for k in ks),
        "out_ratio": sum(h[k]["out"] for k in ks) / sum(s[k]["out"] for k in ks),
        "latency_p50_ratio": st.median(h[k]["latency_ms"] for k in ks) / st.median(s[k]["latency_ms"] for k in ks),
        "pass_tier": sum(bool(h[k]["pass"]) for k in ks), "pass_sonnet": sum(bool(s[k]["pass"]) for k in ks),
        "source": f"data/generic/{matrix_file} vs sonnet-5.5.medium.dev.json, slice '{ANALOGUE_SLICE}'",
    }


def build():
    P_S, P_O = frozen_prices()
    son, opu = _load_arc("sonnet"), _load_arc("opus")
    s_in, s_out, o_out = [r["in"] for r in son], [r["out"] for r in son], [r["out"] for r in opu]
    check_out = CFG["cross_family_check"]["est_output_tokens"]
    check_cap = CFG["cross_family_check"]["max_tokens"]
    s_meas = st.mean(r["cost_usd"] for r in _load_arc_set("heldout_arc", "sonnet"))
    o_meas = st.mean(r["cost_usd"] for r in _load_arc_set("heldout_arc", "opus"))
    s_p50 = pct([r["latency_ms"] for r in son], 0.5)
    o_p50 = pct([r["latency_ms"] for r in opu], 0.5)

    measured = {}
    for s in ("dev_arc", "heldout_arc"):
        for arm in ("sonnet", "opus"):
            rows = _load_arc_set(s, arm)
            measured[f"{s}/{arm}"] = {
                "n": len(rows), "pass": sum(bool(r["pass"]) for r in rows),
                "usd_sum": round(sum(r["cost_usd"] for r in rows), 6),
                "usd_per_answer": round(st.mean(r["cost_usd"] for r in rows), 6),
                "in_mean": round(st.mean(r["in"] for r in rows), 1), "out_mean": round(st.mean(r["out"] for r in rows), 1),
                "latency_p50_ms": round(pct([r["latency_ms"] for r in rows], 0.5)),
                "latency_p95_ms": round(pct([r["latency_ms"] for r in rows], 0.95))}

    sonnet_checker = choose_checker("Anthropic")
    tiers = {}
    for key, ft in FIRST_TIERS.items():
        rec = _load_arc(ft["arc_file"])
        if rec:
            src = {"kind": "MEASURED", "source": f"data/arc/*/{ft['arc_file']}.json", "n": len(rec)}
            f_in = lambda w, rec=rec: stat([r["in"] for r in rec], w)        # noqa: E731
            f_out = lambda w, rec=rec: stat([r["out"] for r in rec], w)      # noqa: E731
            f_p50 = pct([r["latency_ms"] for r in rec], 0.5)
        else:
            mr = matrix_ratios(ft["matrix_file"])
            src = {"kind": "ESTIMATE", "note": ft["matrix_note"], **mr}
            f_in = lambda w, mr=mr: stat(s_in, w) * mr["in_ratio"]          # noqa: E731
            f_out = lambda w, mr=mr: stat(s_out, w) * mr["out_ratio"]       # noqa: E731
            f_p50 = s_p50 * mr["latency_p50_ratio"]
        chk = choose_checker(ft["family"])
        chk_cheap = choose_checker(ft["family"], allow_cheaper=True)

        def per_call(w, chk=chk):
            tin_s, tout_s, tout_o, tin_f, tout_f = stat(s_in, w), stat(s_out, w), stat(o_out, w), f_in(w), f_out(w)
            c = {"first": usd(ft["price"], tin_f, tout_f), "sonnet": usd(P_S, tin_s, tout_s),
                 "opus": usd(P_O, tin_s, tout_o),
                 "check_on_first": usd(CHECKERS[chk]["price"], tin_s + tout_f + CHECK_PREAMBLE_TOKENS, check_out),
                 "check_on_sonnet": usd(CHECKERS[sonnet_checker]["price"], tin_s + tout_s + CHECK_PREAMBLE_TOKENS, check_out)}
            tok = {"first_in": tin_f, "first_out": tout_f, "sonnet_in": tin_s, "sonnet_out": tout_s, "opus_out": tout_o,
                   "check_out_assumed": check_out}
            return c, tok

        def item(c, e1, e2):
            return c["first"] + c["check_on_first"] + e1 * (c["sonnet"] + c["check_on_sonnet"]) + e1 * e2 * c["opus"]

        scen = {}
        for name, sc in SCENARIOS.items():
            c, tok = per_call(sc["tokens"])
            held = N_HELDOUT * item(c, sc["e1"], sc["e2"])
            dev = N_DEV * (c["first"] + c["check_on_first"] + c["check_on_sonnet"])   # dev Sonnet/Opus answers reused
            warm = WARMUP_N * c["first"]
            scen[name] = {"assumptions": sc, "per_call_usd": {k: round(v, 7) for k, v in c.items()},
                          "tokens": {k: round(v, 1) for k, v in tok.items()},
                          "per_item_heldout_usd": round(item(c, sc["e1"], sc["e2"]), 7),
                          "dev_usd": round(dev, 4), "warmup_usd": round(warm, 4), "heldout_usd": round(held, 4),
                          "total_usd": round(dev + warm + held, 4),
                          "check_overhead_share_heldout": round(
                              N_HELDOUT * (c["check_on_first"] + sc["e1"] * c["check_on_sonnet"]) / held, 3)}
        cm, _ = per_call("mean")
        cm_cheap, _ = per_call("mean", chk_cheap)
        always_first = cm["first"]
        step = cm["sonnet"] + cm["check_on_sonnet"] + 0.25 * cm["opus"]
        base = cm["first"] + cm["check_on_first"]
        sens = [{"e1": e1, "per_item_usd": round(item(cm, e1, 0.25), 7),
                 "vs_always_sonnet_measured": round(item(cm, e1, 0.25) / s_meas, 3),
                 "vs_always_opus_measured": round(item(cm, e1, 0.25) / o_meas, 3)} for e1 in SENSITIVITY_E1]
        caps = (CFG["generic_matrix"]["max_tokens_by_level"].get(ft["level"], 6000), 6000, 6000, check_cap)
        tmax = max(s_in)
        worst_item = (usd(ft["price"], tmax, caps[0]) + usd(CHECKERS[chk]["price"], tmax + caps[0] + CHECK_PREAMBLE_TOKENS, caps[3])
                      + usd(P_S, tmax, caps[1]) + usd(CHECKERS[sonnet_checker]["price"], tmax + caps[1] + CHECK_PREAMBLE_TOKENS, caps[3])
                      + usd(P_O, tmax, caps[2]))
        lj = f_p50   # check latency UNMEASURED: placeholder = first-tier p50
        no_esc, one = f_p50 + lj, f_p50 + lj + s_p50 + lj
        two = one + o_p50
        tiers[key] = {
            "label": ft["label"], "id": ft["id"], "family": ft["family"], "price_per_1M": ft["price"],
            "role": ft["role"], "access_status_in_config": ft["access"], "token_source": src,
            "checker_on_first_tier": chk, "checker_on_sonnet": sonnet_checker, "cheapest_allowed_checker": chk_cheap,
            "scenarios": scen, "sensitivity_e1_expected_tokens_e2_25pct": sens,
            "per_item_expected_with_cheapest_checker_e1_19.52": round(item(cm_cheap, 0.1952, 0.25), 7),
            "always_first_tier_per_item_usd_est": round(always_first, 7),
            "breakeven_e1_vs_always_sonnet": round((s_meas - base) / step, 4),
            "breakeven_e1_vs_always_opus": round((o_meas - base) / step, 4),
            "always_first_tier_note": "the cascade always costs more than always-<first tier> (it adds a check, "
                                      "and escalations); its case vs always-<first tier> is accuracy only",
            "worst_case_all_caps_all_escalate_usd": round((N_HELDOUT + N_DEV) * worst_item + WARMUP_N * usd(ft["price"], tmax, caps[0]), 2),
            "latency_est_ms": {"first_tier_p50": round(f_p50), "no_escalation": round(no_esc),
                               "escalated_to_sonnet": round(one), "escalated_to_opus": round(two),
                               "expected_by_scenario": {n: round((1 - s["e1"]) * no_esc + s["e1"] * (1 - s["e2"]) * one
                                                                + s["e1"] * s["e2"] * two) for n, s in SCENARIOS.items()},
                               "check_latency": "UNMEASURED; placeholder = first-tier p50"},
        }
    # Luna-as-baseline: Haiku-5.5-first vs always-Luna (both estimates)
    luna_always = tiers["gpt-6-luna"]["always_first_tier_per_item_usd_est"]
    for k, t in tiers.items():
        exp = t["scenarios"]["expected"]["per_item_heldout_usd"]
        t["expected_vs_always_luna_est"] = round(exp / luna_always, 3)
    return {
        "_label": "ESTIMATE ($0, no Bedrock call). Cascade <first tier> -> Sonnet 5.5 medium -> Opus 5.5 medium on ARC "
                  "dev 40 + held-out 300, independent cross-family check. First-tier figures are ESTIMATES unless "
                  "token_source.kind == MEASURED; escalation rates are ASSUMED scenarios.",
        "default_first_tiers": list(DEFAULT_FIRST_TIERS), "first_tiers": tiers, "measured_arc": measured,
        "baselines_per_item_usd": {"always_sonnet_measured": round(s_meas, 6), "always_opus_measured": round(o_meas, 6),
                                   "always_luna_low_est": luna_always},
        "check_preamble_tokens_assumption": CHECK_PREAMBLE_TOKENS, "warmup_n": WARMUP_N,
        "latency_measured_p50_ms": {"sonnet_arc": round(s_p50), "opus_arc": round(o_p50)},
    }


def _load_arc_set(s, arm):
    return list(json.loads((DATA / "arc" / s / f"{arm}.json").read_text()).values())


def md(e):
    L = ["# ARC cascade projection by first tier (estimate, $0, no Bedrock call)", "", e["_label"], "",
         f"Baselines per held-out item: always-Sonnet ${e['baselines_per_item_usd']['always_sonnet_measured']} (measured), "
         f"always-Opus ${e['baselines_per_item_usd']['always_opus_measured']} (measured), "
         f"always-Luna (low) ${e['baselines_per_item_usd']['always_luna_low_est']} (ESTIMATE).", ""]
    for k, t in e["first_tiers"].items():
        L += [f"## {t['label']} ({k}, {t['role']}; access in config: {t['access_status_in_config']}; tokens: {t['token_source']['kind']})",
              f"Checker on first-tier answers: {t['checker_on_first_tier']}; on Sonnet answers: {t['checker_on_sonnet']}.", "",
              "| scenario | tokens | e1 | e2 | $/item held-out | dev | warmup | held-out | total | check share |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for n, s in t["scenarios"].items():
            a = s["assumptions"]
            L.append(f"| {n} | {a['tokens']} | {a['e1']:.2%} | {a['e2']:.0%} | {s['per_item_heldout_usd']:.6f} | "
                     f"{s['dev_usd']:.4f} | {s['warmup_usd']:.4f} | {s['heldout_usd']:.4f} | {s['total_usd']:.4f} | "
                     f"{s['check_overhead_share_heldout']:.0%} |")
        L += ["", f"Break-even e1 vs always-Sonnet: {t['breakeven_e1_vs_always_sonnet']:.1%}; vs always-Opus: "
              f"{t['breakeven_e1_vs_always_opus']:.1%} (mean tokens, e2 = 25%). Expected vs always-Luna: "
              f"{t['expected_vs_always_luna_est']}x. Worst case: ${t['worst_case_all_caps_all_escalate_usd']}.", ""]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    est = build()
    OUT_JSON.write_text(json.dumps(est, indent=1) + "\n")
    OUT_MD.write_text(md(est))
    for k, t in est["first_tiers"].items():
        print(k, t["token_source"]["kind"], "checker", t["checker_on_first_tier"],
              {n: (s["per_item_heldout_usd"], s["total_usd"], s["check_overhead_share_heldout"]) for n, s in t["scenarios"].items()},
              "BE sonnet", t["breakeven_e1_vs_always_sonnet"], "BE opus", t["breakeven_e1_vs_always_opus"],
              "always", t["always_first_tier_per_item_usd_est"], "vsLuna", t["expected_vs_always_luna_est"],
              "cheapchk", t["cheapest_allowed_checker"], t["per_item_expected_with_cheapest_checker_e1_19.52"],
              "worst", t["worst_case_all_caps_all_escalate_usd"], t["latency_est_ms"])
        print("  sens", [(x["e1"], x["per_item_usd"], x["vs_always_sonnet_measured"]) for x in t["sensitivity_e1_expected_tokens_e2_25pct"]])
        print("  tok", t["scenarios"]["expected"]["tokens"], t["scenarios"]["expected"]["per_call_usd"])
    print(est["baselines_per_item_usd"])
