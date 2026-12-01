"""AI2 ARC runner: three arms (routed / always-Opus / always-Sonnet) on dev_arc + heldout_arc.

Uses the FROZEN plan D headline router and the generic_matrix system prompt UNCHANGED. Scoring is
multiple-choice exact match (scorers_v2.score_letter); no judge is called. Written before any ARC
Bedrock answer exists.

    uv run python -m routing_demo.routers.v1.arc_run verify                  # $0, frozen router hash still reproduces
    uv run python -m routing_demo.routers.v1.arc_run plan                    # $0, sizes, splits, frozen hash
    uv run python -m routing_demo.routers.v1.arc_run estimate                # $0, low/expected/high USD from actual prompts
    uv run python -m routing_demo.routers.v1.arc_run dry-run                 # $0, ZERO Bedrock calls: build requests, score gold
    uv run python -m routing_demo.routers.v1.arc_run collect --set dev_arc --arm sonnet|opus|routed --confirm-paid --cap-usd N
    uv run python -m routing_demo.routers.v1.arc_run collect --set heldout_arc --arm sonnet|opus|routed \\
         --confirm-paid --heldout-authorised --confirm LUCA-AUTHORISED-HELDOUT-ONCE --cap-usd N
    uv run python -m routing_demo.routers.v1.arc_run analyse --set heldout_arc   # $0, accuracy + CI, answer cost, latency

ARC v2 criteria (DATASETS-arc.md amendment 2026-11-16; derive_criteria.py): the routed arm runs with the
Decider criteria derived from dev and the dev tier map, frozen in data/frozen_router.arc.v2.json:
    uv run python -m routing_demo.routers.v1.arc_run verify   --criteria v2      # $0, v2 frozen file reproduces from committed inputs
    uv run python -m routing_demo.routers.v1.arc_run estimate --criteria v2      # $0, routed-arm USD from measured ARC per-item costs
    uv run python -m routing_demo.routers.v1.arc_run collect  --criteria v2 --arm routed --set dev_arc|heldout_arc ...
    uv run python -m routing_demo.routers.v1.arc_run analyse  --criteria v2 --set heldout_arc
The v1 (plan D criteria) routed arm on ARC is superseded (data/arc/superseded_criteria_v1/) and refused.

collect is PAID (Bedrock, profile hero-main, us-east-1). The routed arm also needs the local Decider
($0). dry-run never constructs a Bedrock client.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics as st
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from routing_demo.routers.v1 import derive_criteria as dc
from routing_demo.core import evalsets
from routing_demo.harness import generic_matrix as gm
from routing_demo.harness import heldout_headline as hh
from routing_demo.harness import heldout_plan as hp
from routing_demo.core import models
from routing_demo.core import scorers_v2 as sc

SETS = ("dev_arc", "heldout_arc")
ARMS = hh.ARMS  # routed, opus, sonnet (plan D arms, used by the v1 estimate / dry-run)
CHEAP, STRONG = hh.CHEAP, hh.STRONG
LUNA = dc.CHEAP_V2  # gpt-6-luna:none, ARC v2 cheap tier (Luca 2026-11-16: "Evaluate Luna instead of sonnet")
ARC_ARMS = ARMS + ("luna",)
ARM_CELL = {"opus": STRONG, "sonnet": CHEAP, "luna": LUNA}
ANALYSE_ARMS_V2 = ("routed", "luna", "opus", "sonnet")  # sonnet = extra baseline
ARC_START_LEDGER = 226.0299  # historical: ledger total before the first ARC paid call (16 Nov 2026). Not the cap baseline.
ARC_SPEND_CAP = 10.0         # TalksBot/Luca: stop and report if cumulative ARC spend would pass $10


def arc_spent_usd() -> float:
    """USD already charged to ARC: ledger lines whose step name starts with 'arc.'.

    Later non-ARC calls share the same ledger. Subtracting a fixed start total from the
    whole ledger counts those calls as ARC spend and trips the $10 cap."""
    return sum(usd for what, usd in models.spend_by("what").items() if str(what).startswith("arc."))
EST_LUNA_JSON = evalsets.DATA_DIR / "estimate.arc_luna.json"
DIR = evalsets.DATA_DIR / "arc"
EST_JSON = evalsets.DATA_DIR / "estimate.arc.json"
EST_MD = evalsets.DATA_DIR / "estimate.arc.md"
DRY_OUT = DIR / "dry_run.json"
RESULT = DIR / "heldout_arc.result.json"
DECISIONS = {s: evalsets.DATA_DIR / f"router_decisions.dynamic.{s}.json" for s in SETS}
CRITERIA = ("v1", "v2")
DECISIONS_V2 = dc.DECISIONS_V2  # router_decisions.arc_v2.{set}.json
EST_V2_JSON = evalsets.DATA_DIR / "estimate.arc_v2.json"
EST_V2_MD = evalsets.DATA_DIR / "estimate.arc_v2.md"
ROUTED_V2 = "routed.arc_v2"
# Plan D reasoning (GSM8K) is the closest measured analogue: short questions, short answers, same
# cells (Opus 5.5 medium / Sonnet 5.5 medium), same generic prompt, no long document in context.
ANALOGUE_SLICE = "reasoning"
CAP_FLAG_USD = 50.0   # TalksBot / Luca: stop and flag if the expected projection exceeds ~$50
HIGH_MULT = 1.3       # same high = typical x 1.3 convention as plan D headline estimates


def load_frozen_file() -> dict:
    """The committed frozen file, checked for internal consistency.

    Unlike heldout_headline.load_frozen(), this does not re-derive the config from live code.
    Importing datasets_v2_run (and similar) extends models.RUBRICS in-process and would fail that
    stricter check; `verify` and paid `collect` still use the strict check in a fresh process.
    """
    if not hh.FROZEN.exists():
        raise SystemExit("refused: no frozen config; the plan D headline file is required")
    fz = json.loads(hh.FROZEN.read_text())
    if hh.config_hash(fz["router"]) != fz["router_config_sha256"]:
        raise SystemExit("refused: frozen file edited (hash mismatch)")
    return fz


def outdir(set_name: str) -> Path:
    return DIR / set_name


def arm_path(set_name: str, arm: str, criteria: str = "v1") -> Path:
    if arm == "routed" and criteria == "v2":
        return outdir(set_name) / f"{ROUTED_V2}.json"
    return outdir(set_name) / f"{arm}.json"


def _save(p: Path, rec: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def rows_of(set_name: str) -> list[dict]:
    if set_name not in SETS:
        raise SystemExit(f"refused: set must be one of {SETS}")
    return evalsets.load(set_name)


def request_kwargs(cell: str, prompt: str, fz: dict) -> dict:
    """The exact Converse kwargs the paid path will send (frozen shape + generic system prompt)."""
    c = fz["router"]["cells"][cell]
    inf, extra = (dict(x) for x in c["request_shape"])
    kw = {"modelId": c["model_id"], "system": [{"text": gm.G["system_prompt"]}],
          "messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": inf}
    if extra:
        kw["additionalModelRequestFields"] = extra
    return kw


def cellmap() -> dict:
    return hp._cellmap()


# ------------------------------------------------------------------ $0: verify / plan
def verify(criteria: str = "v1") -> dict:
    fz = hh.load_frozen()
    print(f"OK: frozen router config reproduced, sha256 {fz['router_config_sha256']}")
    if criteria == "v1":
        return fz
    c = dc.load_criteria()
    print(f"OK: criteria v2 re-parse from the saved raw response, sha256 {c['criteria_sha256']}")
    if not dc.FROZEN_V2.exists():
        raise SystemExit(f"phase B pending: {dc.FROZEN_V2.name} not frozen yet (needs dev v2 decisions from the Mac)")
    fz2 = dc.load_frozen_v2(strict=True)
    print(f"OK: v2 frozen router config reproduced, sha256 {fz2['router_config_sha256']}")
    return fz2


def plan() -> dict:
    fz = load_frozen_file()
    man = json.loads((evalsets.DATA_DIR / "arc.manifest.json").read_text())
    out = {
        "frozen_router_config_sha256": fz["router_config_sha256"],
        "frozen_config": fz["router"]["config"],
        "system_prompt_sha256": fz["router"]["answer_system_prompt_sha256"],
        "cells": {k: {"model_id": v["model_id"], "level": v["level"], "max_tokens": v["max_tokens"],
                      "price_in_out_per_1M": v["price_in_out_per_1M"]} for k, v in fz["router"]["cells"].items()},
        "arms": list(ARMS),
        "metric": "exact_match_letter",
        "judge": False,
        "sizes": man["sizes"],
        "dev_source_splits": man["dev_source_splits"],
        "heldout_source_splits": man["heldout_source_splits"],
        "dev": man["dev"],
        "heldout": man["heldout"],
        "seed": man["seed"],
        "aws_profile": models.CONFIG["aws_profile"],
        "region": models.CONFIG["region"],
        "budget_usd": models.budget_usd(),
        "ledger_spent_usd": models.spent_usd(),
    }
    print(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------ $0: cost estimate
def _fit_in(key: str, lv: str) -> tuple[float, float]:
    """inputTokens = a + b * prompt_chars, least squares on the 360 v1 dev answers of this cell."""
    v1 = {r["id"]: r for r in evalsets.load("dev")}
    d = json.loads((gm.DIR / f"{key}.{lv}.dev.json").read_text())
    xs = [len(v1[i]["prompt"]) for i in d]
    ys = [v["in"] for v in d.values()]
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def _heldout_v2_analogue() -> dict:
    """Measured plan D heldout_v2 answer tokens and costs on the analogue slice, plus overall rates."""
    rows = {r["id"]: r for r in evalsets.load("heldout_v2")}
    out = {"by_arm": {}, "routed_cell_share": {}}
    for arm in ARMS:
        d = json.loads((gm.DIR / "heldout_v2" / f"{arm}.json").read_text())
        vals = [v for i, v in d.items() if rows[i]["slice"] == ANALOGUE_SLICE]
        ins = [v["in"] for v in vals]
        outs = [v["out"] for v in vals]
        costs = [v["cost_usd"] for v in vals]
        out["by_arm"][arm] = {
            "n": len(vals),
            "mean_in": st.mean(ins), "mean_out": st.mean(outs),
            "p25_out": st.quantiles(outs, n=4)[0], "p50_out": st.median(outs),
            "p75_out": st.quantiles(outs, n=4)[2],
            "p95_out": sorted(outs)[int(0.95 * (len(outs) - 1))],
            "mean_usd": st.mean(costs),
        }
        if arm == "routed":
            cells = Counter(v["cell"] for v in d.values())
            n = sum(cells.values())
            out["routed_cell_share"] = {c: cells[c] / n for c in (CHEAP, STRONG)}
            # analogue slice only (almost all Sonnet under the frozen policy)
            ac = Counter(v["cell"] for v in vals)
            out["routed_analogue_cell_share"] = {c: ac[c] / len(vals) for c in (CHEAP, STRONG)}
    return out


def _pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = p * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def _cost(price_in: float, price_out: float, tin: float, tout: float) -> float:
    return (tin * price_in + tout * price_out) / 1e6


def estimate(write: bool = True) -> dict:
    """Low / expected / high USD for dev + held-out, all three arms, plus 10 warmup calls per arm.

    Input tokens: linear fit of Bedrock inputTokens on prompt characters, from the v1 dev matrix of
    the same cell (same method as estimate_datasets_v2.py). Applied to each actual ARC prompt.
    Output tokens: MEASURED plan D heldout_v2 distributions on the reasoning slice (closest analogue),
    same models and levels. expected = mean, low = p25, high = max(p95, expected * 1.3).
    Worst (every answer at the frozen 6000-token cap) is reported separately and is not the 'high'.
    Routed expected assumes Decider pred is reasoning or out_of_scope or faq (always_small -> Sonnet),
    which is the frozen policy for those types; high also prices a mix at the plan D overall Opus share.
    No judge.
    """
    fz = load_frozen_file()
    prices = {k: v["price_in_out_per_1M"] for k, v in fz["router"]["cells"].items()}
    cap = fz["router"]["cells"][STRONG]["max_tokens"]
    fits = {"opus-5.5:medium": _fit_in("opus-5.5", "medium"),
            "sonnet-5.5:medium": _fit_in("sonnet-5.5", "medium")}
    analogue = _heldout_v2_analogue()
    dev, held = rows_of("dev_arc"), rows_of("heldout_arc")
    all_rows = dev + held
    # per-cell input tokens on the actual ARC prompts
    tin = {}
    for cell, (a, b) in fits.items():
        tin[cell] = [a + b * len(r["prompt"]) for r in all_rows]
    warmup_n = gm.WARMUP_N

    def out_for(arm_key: str, which: str) -> float:
        m = analogue["by_arm"][arm_key]
        return {"low": m["p25_out"], "expected": m["mean_out"],
                "high": max(m["p95_out"], m["mean_out"] * HIGH_MULT)}[which]

    def arm_cost(cell: str, analogue_arm: str, n: int, which: str, extra_calls: int = 0) -> dict:
        pin, pout = prices[cell]
        mean_in = st.mean(tin[cell])
        tout = out_for(analogue_arm, which)
        calls = n + extra_calls
        usd = calls * _cost(pin, pout, mean_in, tout)
        return {"cell": cell, "calls": calls, "mean_in": mean_in, "out_tokens": tout,
                "usd": usd, "per_item_usd": _cost(pin, pout, mean_in, tout)}

    n_items = len(all_rows)
    # routed: expected = all Sonnet (frozen always_small for reasoning/faq/oos)
    # high-mix: plan D overall share of Opus (measured on heldout_v2, not ARC)
    opus_share = analogue["routed_cell_share"][STRONG]

    def routed_cost(which: str, mix_opus: float = 0.0) -> dict:
        n_opus = mix_opus * n_items
        n_son = (1 - mix_opus) * n_items
        # warmup: 10 on the cheap cell, as heldout_headline does for the routed arm
        son = arm_cost(CHEAP, "sonnet", n_son, which, extra_calls=warmup_n)
        opu = arm_cost(STRONG, "opus", n_opus, which, extra_calls=0)
        return {"sonnet_items": n_son, "opus_items": n_opus, "warmup_n": warmup_n,
                "usd": son["usd"] + opu["usd"], "sonnet": son, "opus": opu}

    def always(cell: str, analogue_arm: str, which: str) -> dict:
        return arm_cost(cell, analogue_arm, n_items, which, extra_calls=warmup_n)

    scenarios = {}
    for which in ("low", "expected", "high"):
        scenarios[which] = {
            "always-Opus 5.5 medium": always(STRONG, "opus", which),
            "always-Sonnet 5.5 medium": always(CHEAP, "sonnet", which),
            "routed (all Sonnet, frozen always_small assumption)": routed_cost(which, 0.0),
        }
        if which == "high":
            scenarios[which]["routed (plan D overall Opus share, sensitivity)"] = routed_cost(which, opus_share)

    def total(which: str, routed_key: str) -> float:
        s = scenarios[which]
        return (s["always-Opus 5.5 medium"]["usd"] + s["always-Sonnet 5.5 medium"]["usd"]
                + s[routed_key]["usd"])

    totals = {
        "low": total("low", "routed (all Sonnet, frozen always_small assumption)"),
        "expected": total("expected", "routed (all Sonnet, frozen always_small assumption)"),
        "high": total("high", "routed (plan D overall Opus share, sensitivity)"),
        "high_all_sonnet_routed": total("high", "routed (all Sonnet, frozen always_small assumption)"),
    }
    # worst: every answer (and warmup) at the frozen cap
    worst = 0.0
    for cell, n_call in ((STRONG, n_items + warmup_n), (CHEAP, n_items + warmup_n),
                         (CHEAP, n_items + warmup_n)):  # routed assumed all Sonnet at cap
        pin, pout = prices[cell]
        worst += n_call * _cost(pin, pout, st.mean(tin[cell]), cap)
    totals["worst_at_cap"] = worst

    # cross-check: plan D measured per-item reasoning cost * item counts (no input-token refit)
    xref = {}
    for arm, lab in (("opus", "always-Opus 5.5 medium"), ("sonnet", "always-Sonnet 5.5 medium"),
                     ("routed", "routed (analogue per-item)")):
        per = analogue["by_arm"][arm]["mean_usd"]
        extra = warmup_n * per
        xref[lab] = {"per_item_usd": per, "items": n_items, "warmup_n": warmup_n,
                     "usd": per * n_items + extra}
    xref["total_three_arms"] = sum(xref[k]["usd"] for k in xref if k != "total_three_arms")

    spent = models.spent_usd()
    cap_usd = models.budget_usd()
    out = {
        "_label": "ESTIMATE ($0): actual ARC prompts x v1-dev input-token fit x plan D heldout_v2 reasoning "
                  "output-token distributions; NOT RUN. No judge.",
        "n_dev": len(dev),
        "n_heldout": len(held),
        "n_items": n_items,
        "warmup_n_per_arm": warmup_n,
        "analogue": {"slice": ANALOGUE_SLICE, "source": "plan D heldout_v2 answers", **analogue},
        "input_token_fit": {c: {"intercept": fits[c][0], "per_char": fits[c][1],
                                "mean_prompt_chars": st.mean(len(r["prompt"]) for r in all_rows),
                                "mean_in": st.mean(tin[c])} for c in fits},
        "prices_per_1M": prices,
        "max_tokens_cap": cap,
        "scenarios": scenarios,
        "total": totals,
        "crosscheck_plan_d_per_item_reasoning": xref,
        "ledger_spent_usd": spent,
        "cap_usd": cap_usd,
        "remaining_usd": cap_usd - spent,
        "flag_expected_exceeds_50": totals["expected"] > CAP_FLAG_USD,
        "flag_high_exceeds_50": totals["high"] > CAP_FLAG_USD,
        "flag_worst_exceeds_50": totals["worst_at_cap"] > CAP_FLAG_USD,
        "frozen_router_config_sha256": fz["router_config_sha256"],
        "assumptions": [
            f"Output tokens taken from plan D heldout_v2 {ANALOGUE_SLICE} (GSM8K) answers of the same cell; "
            "ARC is also a short question with a short answer, under the same generic prompt and medium effort.",
            "Routed expected: frozen policy always_small for faq / reasoning / out_of_scope, so all Sonnet. "
            "ARC science QA is expected to be classified as reasoning or out_of_scope, not extraction.",
            f"Routed high sensitivity uses the plan D overall Opus share ({opus_share:.4f}), measured on "
            "heldout_v2 (driven by the extraction rule), not on ARC.",
            f"High output tokens = max(p95, mean x {HIGH_MULT}) of the analogue slice, same 1.3 multiplier as "
            "plan D headline estimates.",
            f"Worst case (every output at the frozen {cap}-token cap) is reported but is not the high estimate.",
            f"{warmup_n} discarded warmup calls per arm are included (same as heldout_headline.py).",
            "No Opus judge: ARC is scored by exact-match letter.",
        ],
    }
    if write:
        EST_JSON.write_text(json.dumps(out, indent=1) + "\n")
        EST_MD.write_text(_estimate_md(out))
        print(EST_MD.read_text())
    else:
        print(json.dumps({"total": totals, "ledger_spent_usd": spent, "cap_usd": cap_usd,
                          "flag_expected_exceeds_50": out["flag_expected_exceeds_50"]}, indent=1))
    return out


def estimate_v2(write: bool = True) -> dict:
    """Remaining routed-arm cost under criteria v2 (dev + held-out, 10 warmups), $0.

    Per item, the routed answer is priced at the MEASURED cost of the same item in the always-arm of the
    cell it is routed to (data/arc/{set}/{luna,opus}.json): same prompt, same model, same request shape.
    Before v2 decisions exist the split is unknown, so low = every item to Luna, high = every item to Opus.
    When v2 decisions and the v2 frozen file exist, expected uses the actual assignment; high stays all-Opus
    x 1.3 as the guard. Warmups: 10 dev items on the cheap cell, priced from the dev Luna records.
    """
    measured = {s: {a: json.loads(arm_path(s, a).read_text()) for a in ("luna", "opus")} for s in SETS}
    cell_arm = {LUNA: "luna", STRONG: "opus"}
    warm_ids = sorted(r["id"] for r in rows_of("dev_arc"))[:gm.WARMUP_N]
    warm = sum(measured["dev_arc"]["luna"][i]["cost_usd"] for i in warm_ids)
    per_set = {}
    have_split = dc.FROZEN_V2.exists() and all(DECISIONS_V2[s].exists() for s in SETS)
    fz2 = dc.load_frozen_v2(strict=False) if have_split else None
    for s in SETS:
        ids = sorted(r["id"] for r in rows_of(s))
        son = sum(measured[s]["luna"][i]["cost_usd"] for i in ids)
        opu = sum(measured[s]["opus"][i]["cost_usd"] for i in ids)
        e = {"n": len(ids), "all_luna_usd": son, "all_opus_usd": opu}
        if have_split:
            dec = json.loads(DECISIONS_V2[s].read_text())
            plan_ = {i: dc.route_v2(fz2, dec[i]["pred"], dec[i]["conf"]) for i in ids}
            e["expected_usd"] = sum(measured[s][cell_arm[plan_[i]]][i]["cost_usd"] for i in ids)
            e["cells"] = dict(Counter(plan_.values()))
        per_set[s] = e
    low = sum(e["all_luna_usd"] for e in per_set.values()) + 2 * warm
    high = (sum(e["all_opus_usd"] for e in per_set.values()) + 2 * warm) * HIGH_MULT
    exp = (sum(e["expected_usd"] for e in per_set.values()) + 2 * warm) if have_split else None
    spent, cap = models.spent_usd(), models.budget_usd()
    out = {"_label": "ESTIMATE ($0): ARC routed arm under criteria v2, dev + held-out, priced from the measured "
                     "always-arm cost of each item; NOT RUN.",
           "split_known": have_split, "per_set": per_set, "warmup_usd_per_set": warm,
           "total": {"low": low, "expected": exp, "high": high},
           "ledger_spent_usd": spent, "cap_usd": cap, "remaining_usd": cap - spent,
           "flag_high_exceeds_10": high > 10.0,
           "v2_router_config_sha256": fz2["router_config_sha256"] if fz2 else None}
    if write:
        EST_V2_JSON.write_text(json.dumps(out, indent=1) + "\n")
        t = out["total"]
        EST_V2_MD.write_text("\n".join([
            "# ARC routed arm, criteria v2: cost estimate (no Bedrock calls)", "", out["_label"], "",
            f"- low (all Luna): ${t['low']:.4f}",
            "- expected (actual v2 split): " + (f"${t['expected']:.4f}" if t["expected"] is not None
                                                 else "pending v2 decisions + freeze"),
            f"- high (all Opus x {HIGH_MULT}): ${t['high']:.4f}",
            f"- ledger ${spent:.2f} / ${cap:.2f}", ""]))
    print(json.dumps({"total": out["total"], "split_known": have_split, "ledger_spent_usd": spent}, indent=1))
    return out


def _estimate_md(e: dict) -> str:
    t = e["total"]
    flag = ("**FLAG: expected exceeds $50.**" if e["flag_expected_exceeds_50"]
            else f"Expected ${t['expected']:.2f} is under the ${CAP_FLAG_USD:.0f} flag.")
    lines = [
        "# ARC cost estimate (no Bedrock calls)",
        "",
        e["_label"],
        "",
        f"- Items: {e['n_dev']} dev + {e['n_heldout']} held-out = {e['n_items']}, plus "
        f"{e['warmup_n_per_arm']} warmup calls per arm.",
        f"- Arms: always-Opus 5.5 medium, always-Sonnet 5.5 medium, routed "
        f"(`{e['frozen_router_config_sha256'][:8]}…`, frozen plan D config).",
        "- Metric: multiple-choice exact match; no judge.",
        f"- Ledger now: ${e['ledger_spent_usd']:.2f} / ${e['cap_usd']:.2f} remaining "
        f"${e['remaining_usd']:.2f}.",
        f"- {flag}",
        "",
        "| total (dev + held-out, three arms, warmups) | USD |",
        "|---|---|",
        f"| low (analogue p25 output tokens) | {t['low']:.4f} |",
        f"| expected (analogue mean output tokens, routed = all Sonnet) | {t['expected']:.4f} |",
        f"| high (analogue p95 / ×1.3, routed mixes in plan D Opus share) | {t['high']:.4f} |",
        f"| high if routed stays all Sonnet | {t['high_all_sonnet_routed']:.4f} |",
        f"| worst (every output at the {e['max_tokens_cap']}-token cap) | {t['worst_at_cap']:.4f} |",
        "",
        "Per arm, expected:",
        "",
        "| arm | calls (items+warmup) | mean input tok | output tok | USD |",
        "|---|---|---|---|---|",
    ]
    exp = e["scenarios"]["expected"]
    for name, row in exp.items():
        if "calls" in row:
            lines.append(f"| {name} | {row['calls']} | {row['mean_in']:.1f} | {row['out_tokens']:.1f} | {row['usd']:.4f} |")
        else:
            lines.append(f"| {name} | sonnet {row['sonnet']['calls']:.0f} + opus {row['opus']['calls']:.0f} | "
                         f"{row['sonnet']['mean_in']:.1f} / {row['opus']['mean_in']:.1f} | "
                         f"{row['sonnet']['out_tokens']:.1f} / {row['opus']['out_tokens']:.1f} | {row['usd']:.4f} |")
    xref = e["crosscheck_plan_d_per_item_reasoning"]
    lines += [
        "",
        "Cross-check: plan D measured mean USD per reasoning item, times the same item counts "
        f"(no prompt-length refit): **${xref['total_three_arms']:.4f}** for the three arms.",
        "",
        "Assumptions:",
    ]
    lines += [f"- {a}" for a in e["assumptions"]]
    lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------ $0: dry-run (zero Bedrock calls)
class _Offline:
    """Temporarily refuse to construct a Bedrock client. Restores the originals on exit."""

    def __enter__(self):
        self._client, self._answer = models.client, gm.answer
        self._offline = os.environ.get("DEMO_OFFLINE")

        def blocked(*_a, **_k):
            raise RuntimeError("dry-run/offline: Bedrock client must not be constructed")

        models.client = blocked  # type: ignore[method-assign]
        gm.answer = blocked  # type: ignore[assignment]
        os.environ["DEMO_OFFLINE"] = "1"
        return self

    def __exit__(self, *exc):
        models.client = self._client
        gm.answer = self._answer
        if self._offline is None:
            os.environ.pop("DEMO_OFFLINE", None)
        else:
            os.environ["DEMO_OFFLINE"] = self._offline


def dry_run() -> dict:
    with _Offline():
        return _dry_run_body()


def _dry_run_body() -> dict:
    fz = load_frozen_file()
    est = estimate(write=True)
    dev, held = rows_of("dev_arc"), rows_of("heldout_arc")
    gold_fail = []
    for r in dev + held:
        ans = f"Final answer: {r['expected']}"
        if not sc.score_letter(ans, r["expected"]):
            gold_fail.append(r["id"])
        # also accept official numeric keys when present
        if r.get("official_answer_key") and not sc.score_letter(
                f"Final answer: {r['official_answer_key']}", r["expected"]):
            gold_fail.append(r["id"] + ":official")
    # build one request per arm on the first dev item (shape check, not sent)
    sample = dev[0]
    reqs = {arm: request_kwargs(CHEAP if arm != "opus" else STRONG, sample["prompt"], fz)
            for arm in ARMS}
    for arm, kw in reqs.items():
        cell = CHEAP if arm != "opus" else STRONG
        assert kw["modelId"] == fz["router"]["cells"][cell]["model_id"]
        assert kw["system"][0]["text"] == gm.G["system_prompt"]
        assert kw["inferenceConfig"]["maxTokens"] == fz["router"]["cells"][cell]["max_tokens"]
        # no unexpected keys that would indicate a different prompt path
        assert list(kw["messages"][0]["content"][0].keys()) == ["text"]
    out = {
        "offline": True,
        "bedrock_calls": 0,
        "frozen_router_config_sha256": fz["router_config_sha256"],
        "n_dev": len(dev),
        "n_heldout": len(held),
        "gold_self_score_failures": gold_fail,
        "sample_request_model_ids": {a: reqs[a]["modelId"] for a in ARMS},
        "sample_system_prompt_sha256": hh._sha(gm.G["system_prompt"].encode()),
        "estimate_total": est["total"],
        "flag_expected_exceeds_50": est["flag_expected_exceeds_50"],
        "ledger_spent_usd": est["ledger_spent_usd"],
        "cap_usd": est["cap_usd"],
    }
    if gold_fail:
        raise SystemExit(f"dry-run: gold answers failed exact-match on {gold_fail}")
    DRY_OUT.parent.mkdir(parents=True, exist_ok=True)
    DRY_OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------ paid collect (refuses without flags)
def _decisions(set_name: str, rows: list[dict], classify: bool, criteria: str = "v1") -> dict:
    if criteria == "v2":
        return _decisions_v2(set_name, rows)
    path = DECISIONS[set_name]
    if path.exists():
        d = json.loads(path.read_text())
    else:
        d = {}
    miss = [r["id"] for r in rows if r["id"] not in d]
    if not miss:
        return d
    if not classify:
        raise SystemExit(f"{path.name} missing {len(miss)} {set_name} decisions; start the local Decider "
                         f"and re-run, or run this arm after a $0 classify pass")
    from routing_demo.core import router
    if not router.decider_up():
        raise SystemExit("refused: local Decider is not up (http://127.0.0.1:8765); needed for the routed arm, $0")
    have = {r["id"]: r for r in rows}
    for i in miss:
        dec = router.classify(have[i]["prompt"], criteria=router.CRITERIA_DYNAMIC)
        d[i] = {"pred": dec.slice, "conf": dec.confidence, "probs": dec.probs, "latency_ms": dec.latency_ms}
    path.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    return d


def _decisions_v2(set_name: str, rows: list[dict]) -> dict:
    """v2 decisions come only from the Mac run (derive_criteria.py split); never classified on the box."""
    path = DECISIONS_V2[set_name]
    if not path.exists():
        raise SystemExit(f"{path.name} missing: run the v2 Decider bundle on the Mac, then "
                         "`derive_criteria.py split --decisions <decisions.json>` ($0)")
    d = json.loads(path.read_text())
    miss = [r["id"] for r in rows if r["id"] not in d]
    if miss:
        raise SystemExit(f"{path.name} missing {len(miss)} {set_name} decisions")
    sha = dc.load_criteria()["criteria_sha256"]
    bad = [r["id"] for r in rows if d[r["id"]].get("criteria_sha256") != sha]
    if bad:
        raise SystemExit(f"{path.name}: {len(bad)} decisions not made with criteria v2")
    return d


def load_frozen_for(criteria: str) -> dict:
    """Paid path: plan D strict check always; v2 adds the strict v2 check."""
    fz = hh.load_frozen()
    return fz if criteria == "v1" else dc.load_frozen_v2(strict=True)


def assignment(fz: dict, rows: list[dict], dec: dict | None, arm: str, criteria: str = "v1") -> dict[str, str]:
    if arm == "opus":
        return {r["id"]: STRONG for r in rows}
    if arm in ("sonnet", "luna"):
        return {r["id"]: ARM_CELL[arm] for r in rows}
    if dec is None:
        raise SystemExit("routed arm needs Decider decisions")
    route = dc.route_v2 if criteria == "v2" else hh.route
    return {r["id"]: route(fz, dec[r["id"]]["pred"], dec[r["id"]]["conf"]) for r in rows}


def guard_collect(set_name: str, confirm_paid: bool, heldout_ok: bool, confirm: str | None) -> None:
    if os.environ.get("DEMO_OFFLINE"):
        raise SystemExit("refused: DEMO_OFFLINE is set; collect would call Bedrock")
    if set_name not in SETS:
        raise SystemExit(f"refused: set must be one of {SETS}")
    if not confirm_paid:
        raise SystemExit("refused: PAID step. Re-run with --confirm-paid after AWS hero-main is logged in.")
    if set_name == "heldout_arc":
        if not heldout_ok:
            raise SystemExit("refused: heldout_arc conclusions set. Needs --heldout-authorised (and Luca's go).")
        if confirm != hp.CONFIRM:
            raise SystemExit("refused: held-out collection needs Luca's explicit authorisation "
                             f"(--confirm {hp.CONFIRM})")


def guard_criteria(arm: str, criteria: str) -> None:
    if criteria not in CRITERIA:
        raise SystemExit(f"refused: --criteria must be one of {CRITERIA}")
    if arm == "routed" and criteria == "v1":
        raise SystemExit("refused: the ARC routed arm under plan D criteria (v1) is superseded "
                         "(data/arc/superseded_criteria_v1/); use --criteria v2")
    if arm != "routed" and criteria == "v2":
        raise SystemExit("refused: --criteria v2 applies to the routed arm only")


def cell_shapes(fz: dict) -> dict:
    """Request shape per cell: plan D frozen cells, the v2 frozen cells, and the Luna candidate cell."""
    pd = json.loads(hh.FROZEN.read_text())["router"]["cells"]
    cells = {**pd, LUNA: dc.luna_cell(), **fz["router"]["cells"]}
    return {c: tuple(v["request_shape"]) for c, v in cells.items()}


def estimate_luna(write: bool = True) -> dict:
    """$0: always-Luna (gpt-6-luna:none) on dev + held-out + 10 warmups.

    Input tokens: linear fit on the v1 dev matrix of the same cell, applied to each ARC prompt. Output
    tokens: measured v1 dev reasoning-slice answers of the same cell (mean / p25 / max(p95, mean x 1.3)).
    Worst: every output at the cell cap.
    """
    a, b = _fit_in("gpt-6-luna", "none")
    m, lv = cellmap()[LUNA]
    rows = rows_of("dev_arc") + rows_of("heldout_arc")
    tin = st.mean(a + b * len(r["prompt"]) for r in rows)
    d = json.loads((gm.DIR / "gpt-6-luna.none.dev.json").read_text())
    outs = sorted(v["out"] for v in d.values() if v["slice"] == ANALOGUE_SLICE)
    tout = {"low": st.quantiles(outs, n=4)[0], "expected": st.mean(outs),
            "high": max(outs[int(0.95 * (len(outs) - 1))], st.mean(outs) * HIGH_MULT),
            "worst": dc.luna_cell()["max_tokens"]}
    n = len(rows) + gm.WARMUP_N
    tot = {k: n * _cost(m["in"], m["out"], tin, v) for k, v in tout.items()}
    out = {"_label": "ESTIMATE ($0): always-Luna (gpt-6-luna:none) on ARC dev + held-out; NOT RUN.",
           "model_id": m["id"], "price_in_out_per_1M": [m["in"], m["out"]], "calls": n, "mean_in": tin,
           "out_tokens": tout, "total": tot, "ledger_spent_usd": models.spent_usd(),
           "arc_spent_usd": arc_spent_usd()}
    if write:
        EST_LUNA_JSON.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return out


def guard_arc_cap(step_high: float) -> None:
    arc = arc_spent_usd()
    if arc + step_high > ARC_SPEND_CAP:
        raise SystemExit(f"refused: ARC spend ${arc:.2f} + step high ${step_high:.2f} > ARC cap ${ARC_SPEND_CAP:.2f}; "
                         "stop and report")


def collect(set_name: str, arm: str, confirm_paid: bool, heldout_ok: bool, confirm: str | None,
            cap_usd: float, workers: int = 6, criteria: str = "v1") -> None:
    guard_collect(set_name, confirm_paid, heldout_ok, confirm)
    if arm not in ARC_ARMS:
        raise SystemExit(f"refused: arm must be one of {ARC_ARMS}")
    guard_criteria(arm, criteria)
    if cap_usd <= 0:
        raise SystemExit("refused: --cap-usd must be a positive step cap")
    fz = load_frozen_for(criteria)
    rows = rows_of(set_name)
    dec = _decisions(set_name, rows, classify=True, criteria=criteria) if arm == "routed" else None
    plan_ = assignment(fz, rows, dec, arm, criteria)
    if criteria == "v2":
        est = estimate_v2(write=True)
    elif arm == "luna":
        est = estimate_luna(write=True)
    else:
        est = json.loads(EST_JSON.read_text()) if EST_JSON.exists() else estimate(write=True)
    # a rough per-arm high, used only as a pre-flight (the ledger cap still stops every call)
    high_total = est["total"]["high"]
    if models.spent_usd() + high_total + gm.HARD_MARGIN > models.budget_usd():
        raise SystemExit(f"refused: ledger ${models.spent_usd():.2f} + estimate high ${high_total:.2f} "
                         f"+ ${gm.HARD_MARGIN} > cap ${models.budget_usd():.2f}")
    guard_arc_cap(est["total"]["high"])
    cm = cellmap()
    shapes = cell_shapes(fz)
    p = arm_path(set_name, arm, criteria)
    rec = json.loads(p.read_text()) if p.exists() else {}
    start = models.spent_usd()
    os.environ["DEMO_STEP"] = f"arc.{set_name}.{arm}" + (".v2" if criteria == "v2" else "")
    cl = models.client()
    todo = sorted(i for i in plan_ if i not in rec)
    by = {r["id"]: r for r in rows}
    if todo:
        # warmup on ARC dev items, discarded (same count as plan D)
        warm_src = {r["id"]: r for r in rows_of("dev_arc")}
        warm_ids = sorted(warm_src)[:gm.WARMUP_N]
        warm_cell = ARM_CELL.get(arm) or (fz["router"]["policy_by_predicted_type"][
            next(iter(fz["router"]["policy_by_predicted_type"]))]["cheap"] if criteria == "v2" else CHEAP)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            m, lv = cm[warm_cell]
            list(pool.map(lambda i: gm.answer(m, lv, warm_src[i]["prompt"], shapes[warm_cell], cl), warm_ids))
            futs = {pool.submit(gm.answer, *cm[plan_[i]], by[i]["prompt"], shapes[plan_[i]], cl): i for i in todo}
            done = 0
            for f in as_completed(futs):
                i = futs[f]
                try:
                    a = f.result()
                except SystemExit:
                    _save(p, rec)
                    raise
                except Exception as e:  # noqa: BLE001
                    print(f"answer error {i}: {type(e).__name__}: {e}", flush=True)
                    continue
                passed = sc.score_letter(a["text"], by[i]["expected"])
                rec[i] = {**a, "slice": by[i]["slice"], "subset": by[i]["subset"], "cell": plan_[i],
                          "pass": passed, **({"pred": dec[i]["pred"], "conf": dec[i]["conf"]} if dec else {}),
                          **({"criteria": "v2"} if criteria == "v2" else {})}
                done += 1
                if done % 25 == 0:
                    _save(p, rec)
                    print(f"{set_name}.{arm}: {len(rec)}/{len(plan_)} answers, "
                          f"arm spend ${models.spent_usd() - start:.2f}", flush=True)
                if arc_spent_usd() > ARC_SPEND_CAP:
                    for x in futs:
                        x.cancel()
                    _save(p, rec)
                    raise SystemExit(f"stopped: cumulative ARC spend passed ${ARC_SPEND_CAP:.2f}")
                if models.spent_usd() - start > cap_usd:
                    for x in futs:
                        x.cancel()
                    _save(p, rec)
                    raise SystemExit(f"stopped: arm spend passed ${cap_usd:.2f}")
        _save(p, rec)
    print(f"{set_name}.{arm}: {len(rec)} answers, arm spend ${models.spent_usd() - start:.2f}, "
          f"ledger ${models.spent_usd():.2f}", flush=True)


def wilson(q: float, n: int, z: float = 1.96) -> list[float]:
    c = (q + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [c - h, c + h]


def analyse(set_name: str, boot: int = 2000, criteria: str = "v1") -> dict:
    from routing_demo.routers.per_type import frontier as fr
    if criteria == "v1":
        raise SystemExit("refused: the ARC routed arm under plan D criteria (v1) is superseded; use --criteria v2")
    fz = load_frozen_for(criteria)
    rows = {r["id"]: r for r in rows_of(set_name)}
    recs = {a: json.loads(arm_path(set_name, a, criteria).read_text()) for a in ANALYSE_ARMS_V2}
    ids = sorted(rows)
    for a, d in recs.items():
        miss = [i for i in ids if i not in d or "pass" not in d[i]]
        if miss:
            raise SystemExit(f"{a}: {len(miss)} items without a scored answer")
    per = {a: {i: (int(bool(d[i]["pass"])), d[i]["cost_usd"], d[i]["latency_ms"], False) for i in ids}
           for a, d in recs.items()}
    res = {"_label": f"{set_name} three-arm run, exact-match letter, no judge, routed criteria {criteria}",
           "n": len(ids), "criteria": criteria,
           "router_config_sha256": fz["router_config_sha256"], "arms": {}, "paired": {}, "by_subset": {}}
    if criteria == "v2":
        dec = _decisions_v2(set_name, list(rows.values()))
        res["routing_split"] = {"pred": dict(Counter(dec[i]["pred"] for i in ids)),
                                "cell": dict(Counter(recs["routed"][i]["cell"] for i in ids))}
    for a, d in recs.items():
        mt = fr.metrics(per[a], ids)
        ans = sum(d[i]["cost_usd"] for i in ids)
        q = mt["quality"]
        res["arms"][a] = {"pass_rate": q, "pass": sum(x[0] for x in per[a].values()),
                          "wilson95": wilson(q, len(ids)), "answers_usd": ans,
                          "p50_ms": mt["p50_ms"], "p95_ms": mt["p95_ms"],
                          "truncated": sum(d[i].get("stop") == "max_tokens" for i in ids),
                          "cells": dict(Counter(d[i]["cell"] for i in ids))}
        for sl in ("ARC-Easy", "ARC-Challenge"):
            s = [i for i in ids if rows[i]["subset"] == sl]
            res["by_subset"].setdefault(sl, {})[a] = {
                "n": len(s), "pass_rate": sum(per[a][i][0] for i in s) / len(s),
                "answers_usd": sum(d[i]["cost_usd"] for i in s)}
    for ref in ("opus", "luna", "sonnet"):
        b = fr.boot_point(per["routed"], per[ref], ids, boot)
        m_r, m_b = fr.metrics(per["routed"], ids), fr.metrics(per[ref], ids)
        res["paired"][f"routed_vs_{ref}"] = {**fr.rel_to(m_r, m_b), "ci95": b}
        for sl in res["by_subset"]:
            s = [i for i in ids if rows[i]["subset"] == sl]
            bs = fr.boot_point(per["routed"], per[ref], s, boot)
            res["by_subset"][sl][f"routed_vs_{ref}_dquality_pp"] = {
                "point": 100 * (sum(per["routed"][i][0] for i in s) - sum(per[ref][i][0] for i in s)) / len(s),
                "ci95": bs["dquality_pp"]}
    for x, y in (("luna", "opus"), ("sonnet", "opus"), ("luna", "sonnet")):
        b = fr.boot_point(per[x], per[y], ids, boot)
        res["paired"][f"{x}_vs_{y}"] = {**fr.rel_to(fr.metrics(per[x], ids), fr.metrics(per[y], ids)), "ci95": b}
    suffix = "" if criteria == "v1" else ".arc_v2"
    dest = outdir(set_name) / f"result{suffix}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(res, indent=1) + "\n")
    if set_name == "heldout_arc":
        RESULT.with_name(f"heldout_arc.result{suffix}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["verify", "plan", "estimate", "dry-run", "collect", "analyse"])
    ap.add_argument("--set", default="heldout_arc", choices=SETS)
    ap.add_argument("--arm", choices=ARC_ARMS)
    ap.add_argument("--confirm")
    ap.add_argument("--confirm-paid", action="store_true")
    ap.add_argument("--heldout-authorised", action="store_true")
    ap.add_argument("--cap-usd", type=float, default=0.0)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--criteria", default="v1", choices=CRITERIA,
                    help="Decider criteria for the routed arm: v1 = plan D (superseded on ARC), v2 = derived (ARC)")
    a = ap.parse_args()
    if a.cmd == "verify":
        verify(a.criteria)
    elif a.cmd == "plan":
        plan()
    elif a.cmd == "estimate":
        if a.criteria == "v2":
            estimate_v2()
        elif a.arm == "luna":
            estimate_luna()
        else:
            estimate()
    elif a.cmd == "dry-run":
        dry_run()
    elif a.cmd == "collect":
        collect(a.set, a.arm, a.confirm_paid, a.heldout_authorised, a.confirm, a.cap_usd, a.workers, a.criteria)
    else:
        analyse(a.set, criteria=a.criteria)


if __name__ == "__main__":
    main()
