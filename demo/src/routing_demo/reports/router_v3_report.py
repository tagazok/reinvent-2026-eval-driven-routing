"""Router v3 held-out report ($0). Reads committed result files only. No Bedrock calls.

    uv run --project demo --group plot python -m routing_demo.reports.router_v3_report

Writes docs/benchmark/router_v3_tradeoff.png, docs/benchmark/router_v3_latency.png,
demo/data/summary/router_v3.md, demo/data/summary/router_v3.summary.json,
and the Router v3 section of BENCHMARK.md.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from routing_demo import paths

HERE = paths.DEMO_ROOT
ROOT = paths.REPO_ROOT
DATA = paths.DATA_DIR
OUT_DIR = ROOT / "docs" / "benchmark"
SUMMARY = DATA / "summary"

DS = [
    ("arc", "ARC", "ARC (Easy+Challenge)"),
    ("squad", "SQuAD 2.0", "SQuAD 2.0"),
    ("ifeval", "IFEval", "IFEval"),
    ("bcb", "BigCodeBench", "BigCodeBench (instruct, v0.1.4)"),
    ("mmlupro", "MMLU-Pro", "MMLU-Pro"),
    ("bbh", "BBH", "BIG-Bench Hard"),
    ("drop", "DROP", "DROP"),
    ("clinc", "CLINC150", "CLINC150 (plus)"),
    ("banking77", "Banking77", "Banking77"),
]
LAM = ("L50", "L60", "L70", "L80", "L86")
REFS = ("opus", "sonnet")
MINUS = "\u2212"
EN = "\u2013"
INK = "#1A1A1A"
GRID = "#D9D9D9"
GOLD_C = "#D55E00"
JUDGE_C = "#0072B2"
V1_C = "#7F7F7F"
V2_C = "#E69F00"
LUNA_C = "#009E73"
SONNET_C = "#56B4E9"
OPUS_C = "#000000"

# Method constants that ROUTER-V3.md states. Not held-out measurements.
METHOD_NUMBERS = {
    "5", "9", "10", "50", "60", "70", "80", "86", "95", "150",
    "0.65", "1000", "1,000", "2000", "2,000",
}


def fnum(x: float, d: int) -> str:
    s = f"{x:+.{d}f}"
    if float(s) == 0.0:
        s = f"{0:.{d}f}"
    return s.replace("-", MINUS)


def pct(x: float, d: int = 1) -> str:
    return fnum(x, d) + "%"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text())


def load() -> tuple[dict, dict, dict, dict]:
    rows, frozen = {}, {}
    for ds, _short, _long in DS:
        rows[ds] = load_json(DATA / ds / f"heldout_{ds}.result.v3.json")
        frozen[ds] = load_json(DATA / f"frozen_router.{ds}.router_v3.json")
        if rows[ds]["dataset"] != ds:
            raise SystemExit(f"{ds}: result dataset field is {rows[ds]['dataset']}")
        if frozen[ds]["router"]["dataset"] != ds:
            raise SystemExit(f"{ds}: frozen dataset field mismatch")
        if rows[ds]["router_v3_sha256"] != frozen[ds]["router_config_sha256"]:
            raise SystemExit(f"{ds}: held-out sha != frozen sha")
    audit = load_json(SUMMARY / "judge_audit_v3.json")
    dev = load_json(SUMMARY / "v3_dev.json")
    return rows, frozen, audit, dev


def policy(frozen: dict, ds: str, src: str, name: str) -> dict:
    return frozen[ds]["router"]["routers"][src][name]


def same_policy(frozen: dict, src: str, a: str, b: str) -> bool:
    return all(policy(frozen, ds, src, a) == policy(frozen, ds, src, b) for ds, _s, _l in DS)


def point_key(label: str) -> str:
    return "L80" if label == "L80=L86" else label


def labels_for(frozen: dict, src: str, ds: str | None) -> list[str]:
    if ds is None:
        same = same_policy(frozen, src, "L80", "L86")
    else:
        same = policy(frozen, ds, src, "L80") == policy(frozen, ds, src, "L86")
    if same:
        return ["L50", "L60", "L70", "L80=L86"]
    return list(LAM)


def assert_same_outcome(a: dict, b: dict, where: str) -> None:
    keys = ("pass_rate", "answers_usd", "p50_ms", "p95_ms", "mix")
    for k in keys:
        if a[k] != b[k]:
            raise SystemExit(f"{where}: {k} differs for L80 and L86")
    if a["paired"] != b["paired"]:
        raise SystemExit(f"{where}: paired stats differ for L80 and L86")


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def p50_change(p50: float, ref: float) -> float:
    return 100.0 * (p50 - ref) / ref


def bundle_of(rows: dict, frozen: dict, audit: dict, dev: dict) -> dict:
    if any(frozen[ds]["router"]["heldout_used"] for ds, _s, _l in DS):
        raise SystemExit("a frozen router records heldout_used true")
    gold_same = same_policy(frozen, "gold", "L80", "L86")
    per = {}
    for ds, short, long in DS:
        j = rows[ds]
        if gold_same:
            assert_same_outcome(j["points"]["gold.L80"], j["points"]["gold.L86"], f"gold {ds}")
        if policy(frozen, ds, "judge", "L80") == policy(frozen, ds, "judge", "L86"):
            assert_same_outcome(j["points"]["judge.L80"], j["points"]["judge.L86"], f"judge {ds}")
        per[ds] = {
            "short": short,
            "long": long,
            "n": j["n"],
            "sha": j["router_v3_sha256"],
            "arms": {a: j["arms"][a] for a in ("luna", "sonnet", "opus")},
            "v1": j["v1"],
            "v2": j["v2"],
            "v1_paired": j["v1_paired"],
            "v2_paired": j["v2_paired"],
            "points": j["points"],
            "gold_labels": labels_for(frozen, "gold", ds),
            "judge_labels": labels_for(frozen, "judge", ds),
        }
        for src in ("gold", "judge"):
            for name in LAM:
                p = j["points"][f"{src}.{name}"]["paired"]
                for ref in REFS:
                    dpp = p[ref]["ci95"]["dquality_pp"]
                    if dpp["lo95"] > dpp["hi95"]:
                        raise SystemExit(f"{ds} {src}.{name} vs {ref}: CI lo > hi")

    def levels(getter) -> dict[str, float]:
        return {ds: getter(per[ds]) for ds, _s, _l in DS}

    def pooled(pass_of, usd_of, p50_of) -> dict:
        acc = {ds: pass_of(per[ds]) for ds, _s, _l in DS}
        usd = {ds: usd_of(per[ds]) for ds, _s, _l in DS}
        p50 = {ds: p50_of(per[ds]) for ds, _s, _l in DS}
        return {"acc": acc, "usd": usd, "p50": p50,
                "mean_acc": mean(list(acc.values())), "usd_sum": sum(usd.values())}

    series: dict[str, dict] = {}
    series["luna"] = pooled(lambda r: r["arms"]["luna"]["pass_rate"], lambda r: r["arms"]["luna"]["answers_usd"],
                            lambda r: r["arms"]["luna"]["p50_ms"])
    series["sonnet"] = pooled(lambda r: r["arms"]["sonnet"]["pass_rate"], lambda r: r["arms"]["sonnet"]["answers_usd"],
                              lambda r: r["arms"]["sonnet"]["p50_ms"])
    series["opus"] = pooled(lambda r: r["arms"]["opus"]["pass_rate"], lambda r: r["arms"]["opus"]["answers_usd"],
                            lambda r: r["arms"]["opus"]["p50_ms"])
    series["v1"] = pooled(lambda r: r["v1"]["pass_rate"], lambda r: r["v1"]["answers_usd"], lambda r: r["v1"]["p50_ms"])
    series["v2"] = pooled(lambda r: r["v2"]["pass_rate"], lambda r: r["v2"]["answers_usd"], lambda r: r["v2"]["p50_ms"])
    for src in ("gold", "judge"):
        for name in LAM:
            key = f"{src}.{name}"

            def pass_of(r, key=key):
                return r["points"][key]["pass_rate"]

            def usd_of(r, key=key):
                return r["points"][key]["answers_usd"]

            def p50_of(r, key=key):
                return r["points"][key]["p50_ms"]

            series[key] = pooled(pass_of, usd_of, p50_of)

    def vs(key: str, ref: str) -> dict:
        arm, base = series[key], series[ref]
        d_pp = 100.0 * (arm["mean_acc"] - base["mean_acc"])
        d_cost = 100.0 * (arm["usd_sum"] / base["usd_sum"] - 1.0)
        d_p50 = mean([p50_change(arm["p50"][ds], base["p50"][ds]) for ds, _s, _l in DS])
        # Routers, v1, and v2 also store a paired dp50. It must match the p50 ratio.
        if key in ("v1", "v2") or key.startswith(("gold.", "judge.")):
            stored = []
            for ds, _s, _l in DS:
                if key in ("v1", "v2"):
                    stored.append(per[ds][f"{key}_paired"][ref]["dp50_pct"])
                else:
                    stored.append(per[ds]["points"][key]["paired"][ref]["dp50_pct"])
            if abs(mean(stored) - d_p50) > 1e-6:
                raise SystemExit(f"{key} vs {ref}: mean paired dp50 {mean(stored)} != p50 ratio {d_p50}")
            d_pp_stored = []
            for ds, _s, _l in DS:
                if key in ("v1", "v2"):
                    d_pp_stored.append(per[ds][f"{key}_paired"][ref]["dquality_pp"])
                else:
                    d_pp_stored.append(per[ds]["points"][key]["paired"][ref]["dquality_pp"])
            if abs(mean(d_pp_stored) - d_pp) > 1e-6:
                raise SystemExit(f"{key} vs {ref}: mean dquality_pp {mean(d_pp_stored)} != acc diff {d_pp}")
        return {"dquality_pp": d_pp, "dcost_pct_summed": d_cost, "dp50_pct_mean": d_p50,
                "points_given_up": -d_pp, "cost_saved": -d_cost, "latency_saved": -d_p50}

    compare = {key: {ref: vs(key, ref) for ref in REFS} for key in series}

    cv = {}
    for src in ("gold", "judge"):
        for name in LAM:
            k = f"{src}.{name}"
            block = dev["cv"][k]
            gap = 100.0 * (block["insample_acc"] - block["cv_acc"])
            cv[k] = {"insample_acc": block["insample_acc"], "cv_acc": block["cv_acc"],
                     "below_pp": gap, "insample_cost": block["insample_cost"],
                     "cv_cost_per_rep": block["cv_cost_per_rep"]}

    gaps = {}
    for ds, _s, _l in DS:
        gaps[ds] = {}
        for name in LAM:
            g = per[ds]["points"][f"gold.{name}"]["pass_rate"]
            j = per[ds]["points"][f"judge.{name}"]["pass_rate"]
            gaps[ds][name] = 100.0 * (j - g)

    gold_curve = dev["pooled"]["gold"]
    reaches_86 = any(p["cost_frac_of_opus"] >= 0.86 for p in gold_curve)
    return {
        "per": per,
        "series": series,
        "compare": compare,
        "cv": cv,
        "gaps": gaps,
        "audit": audit,
        "chosen": dev["chosen"],
        "gold_l80_l86_same": gold_same,
        "judge_l80_l86_same_all": same_policy(frozen, "judge", "L80", "L86"),
        "reaches_86": reaches_86,
        "n_items": sum(per[ds]["n"] for ds, _s, _l in DS),
        "n_datasets": len(DS),
        "gold_labels": labels_for(frozen, "gold", None),
        "judge_labels": labels_for(frozen, "judge", None),
    }


def audit_table(audit: dict) -> str:
    lines = [
        "| dataset | n | gold pass (all 3 arms) | AUC correctness | AUC mean of 5 | pointwise agreement | Luna-vs-Opus winner agreement (decisive n) | Luna-vs-Sonnet winner agreement (decisive n) | flag |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for ds, _short, long in DS:
        a = audit[ds]
        flag = "POOR" if a["flag_poor"] else ""
        lo, so = a["pair_luna-opus"], a["pair_luna-sonnet"]
        lines.append(
            f"| {long} | {a['n_items']} | {100 * a['gold_pass_rate']:.0f}% | {a['auc_correctness']:.2f} | "
            f"{a['auc_mean5']:.2f} | {100 * a['pointwise_agreement']:.0f}% | "
            f"{lo['winner_agreement']:.2f} ({lo['decisive_n']}) | "
            f"{so['winner_agreement']:.2f} ({so['decisive_n']}) | {flag} |"
        )
    return "\n".join(lines)


def poor_names(audit: dict) -> list[str]:
    return [short for ds, short, _l in DS if audit[ds]["flag_poor"]]


def fmt_pair(est: float, lo: float, hi: float, d: int, suffix: str = "") -> str:
    if lo > hi + 1e-9:
        raise SystemExit(f"CI ordered wrong: {lo} > {hi}")
    return f"{fnum(est, d)}{suffix} ({fnum(lo, d)}{suffix}, {fnum(hi, d)}{suffix})"


def saved_from_paired(paired: dict, field: str) -> tuple[float, float, float]:
    est = -paired[field]
    lo = -paired["ci95"][field]["hi95"]
    hi = -paired["ci95"][field]["lo95"]
    return est, lo, hi


def wilson_cell(rate: float, wilson: list[float]) -> str:
    lo, hi = wilson
    if not (lo - 1e-9 <= rate <= hi + 1e-9):
        raise SystemExit(f"Wilson {wilson} does not cover {rate}")
    return f"{100 * rate:.1f}% ({100 * lo:.1f}{EN}{100 * hi:.1f})"


def point_row(short: str, label: str, point: dict, ref: str) -> str:
    paired = point["paired"][ref]
    gu = saved_from_paired(paired, "dquality_pp")
    cs = saved_from_paired(paired, "dcost_pct")
    p50 = saved_from_paired(paired, "dp50_pct")
    p95 = saved_from_paired(paired, "dp95_pct")
    return (
        f"| {short} | {label} | {wilson_cell(point['pass_rate'], point['wilson95'])} | "
        f"{fmt_pair(*gu, 1)} | {fmt_pair(*cs, 1, '%')} | {fmt_pair(*p50, 1, '%')} | {fmt_pair(*p95, 1, '%')} |"
    )


def per_dataset_table(b: dict, src: str, ref: str) -> str:
    lines = [
        "| dataset | point | pass rate (Wilson 95%) | points given up (95% CI) | cost saved (95% CI) | median latency saved (95% CI) | p95 latency saved (95% CI) |",
        "|---|---|---|---|---|---|---|",
    ]
    key = f"{src}_labels"
    for ds, _short, _long in DS:
        r = b["per"][ds]
        for label in r[key]:
            lines.append(point_row(r["short"], label, r["points"][f"{src}.{point_key(label)}"], ref))
    return "\n".join(lines)


AGG_ORDER = (
    ("luna", "Luna", ""),
    ("sonnet", "Sonnet", ""),
    ("opus", "Opus", ""),
    ("v1", "routed v1", ""),
    ("v2", "routed v2", ""),
)


def lam_cell(b: dict, name: str) -> str:
    chosen = b["chosen"]
    if name == "L80=L86":
        return f"{json.dumps(chosen['L80'])} / ∞"
    if name == "L86" and chosen["L86"] is None:
        return "∞"
    return json.dumps(chosen[name])


def aggregate_rows(b: dict) -> list[tuple[str, str, str]]:
    """(key, display, lambda cell) in table order."""
    rows = [(k, disp, lam) for k, disp, lam in AGG_ORDER]
    for label in b["gold_labels"]:
        rows.append((f"gold.{point_key(label)}", f"gold {label}", lam_cell(b, label)))
    for label in b["judge_labels"]:
        rows.append((f"judge.{point_key(label)}", f"judge {label}", lam_cell(b, label)))
    # Judge L80 and L86 stay separate when the routers differ. labels_for already did that.
    if not b["judge_l80_l86_same_all"] and "judge.L86" not in {r[0] for r in rows}:
        rows.append(("judge.L86", "judge L86", lam_cell(b, "L86")))
    return rows


def aggregate_table(b: dict) -> str:
    lines = [
        "| point | λ | mean accuracy | total answer cost | vs Opus points given up | vs Opus cost saved | vs Opus median latency saved | vs Sonnet points given up | vs Sonnet cost saved | vs Sonnet median latency saved |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, disp, lam in aggregate_rows(b):
        s = b["series"][key]
        o, sn = b["compare"][key]["opus"], b["compare"][key]["sonnet"]
        lines.append(
            f"| {disp} | {lam} | {100 * s['mean_acc']:.1f}% | ${s['usd_sum']:.2f} | "
            f"{fnum(o['points_given_up'], 1)} | {pct(o['cost_saved'])} | {pct(o['latency_saved'])} | "
            f"{fnum(sn['points_given_up'], 1)} | {pct(sn['cost_saved'])} | {pct(sn['latency_saved'])} |"
        )
    return "\n".join(lines)


def cv_table(b: dict) -> str:
    lines = [
        "| point | in-sample accuracy | CV accuracy | in-sample − CV, pp |",
        "|---|---:|---:|---:|",
    ]
    for src in ("gold", "judge"):
        for name in LAM:
            k = f"{src}.{name}"
            c = b["cv"][k]
            lines.append(
                f"| {src} {name} | {100 * c['insample_acc']:.3f}% | {100 * c['cv_acc']:.3f}% | {fnum(c['below_pp'], 3)} |"
            )
    return "\n".join(lines)


def gap_table(b: dict) -> str:
    lines = [
        "| dataset | flag | L50 | L60 | L70 | L80 | L86 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for ds, short, _long in DS:
        flag = "POOR" if b["audit"][ds]["flag_poor"] else ""
        cells = " | ".join(fnum(b["gaps"][ds][name], 1) for name in LAM)
        lines.append(f"| {short} | {flag} | {cells} |")
    return "\n".join(lines)


def gap_sentence(b: dict) -> str:
    bits = []
    for ds, short, _long in DS:
        if not b["audit"][ds]["flag_poor"]:
            continue
        gs = [b["gaps"][ds][name] for name in LAM]
        lo, hi = min(gs), max(gs)
        if hi < 0:
            bits.append(f"{short} is lower for the judge-only router at every frozen λ ({fnum(lo, 1)} to {fnum(hi, 1)} pp)")
        else:
            bits.append(f"{short} ranges from {fnum(lo, 1)} to {fnum(hi, 1)} pp")
    others = [b["gaps"][ds][name] for ds, _s, _l in DS if not b["audit"][ds]["flag_poor"] for name in LAM]
    return (
        "Judge-only pass rate minus the gold router, same λ. "
        + "; ".join(bits)
        + f". The five datasets the audit does not flag span {fnum(min(others), 1)} to {fnum(max(others), 1)} pp."
    )


def cv_sentence(b: dict) -> str:
    gold = [(name, b["cv"][f"gold.{name}"]["below_pp"]) for name in LAM]
    judge = [(name, b["cv"][f"judge.{name}"]["below_pp"]) for name in LAM]
    if not all(g > 0 for _n, g in gold):
        raise SystemExit("gold CV is not below in-sample at every frozen λ; the caveat text would be wrong")
    lo = min(gold, key=lambda t: t[1])
    hi = max(gold, key=lambda t: t[1])
    j_lo = min(judge, key=lambda t: t[1])
    j_hi = max(judge, key=lambda t: t[1])
    positive = [name for name, g in judge if g > 0]
    pos = ", ".join(f"judge {name} ({fnum(b['cv'][f'judge.{name}']['below_pp'], 3)} pp)" for name in positive) or "none"
    lo_s, hi_s = f"{lo[1]:.3f}", f"{hi[1]:.3f}"
    band = ""
    if not (lo_s == "1.400" and hi_s == "2.300"):
        band = f" That range does not match a 1.4{EN}2.3 pp band."
    return (
        f"On the gold source, CV sits below the in-sample dev accuracy by {lo_s} pp ({lo[0]}) to "
        f"{hi_s} pp ({hi[0]}).{band} "
        f"On the judge source, in-sample minus CV runs from {fnum(j_lo[1], 3)} pp ({j_lo[0]}) to "
        f"{fnum(j_hi[1], 3)} pp ({j_hi[0]}); CV is below in-sample only at {pos}."
    )


def lam_sentence(b: dict) -> str:
    chosen = b["chosen"]
    parts = []
    for name in LAM:
        v = chosen[name]
        parts.append(f"{name} = {json.dumps(v) if v is not None else 'null'}")
    tail = (
        " No point on the gold dev curve, including λ = ∞, reaches 86% of always-Opus cost, so L86 is stored as null."
        if (not b["reaches_86"] and chosen["L86"] is None)
        else ""
    )
    same = (
        " Gold L80 and L86 are the same policy on every dataset, so the held-out gold curve has one point there."
        if b["gold_l80_l86_same"]
        else " Gold L80 and L86 are not the same policy; both are plotted."
    )
    judge = (
        " Judge L80 and L86 are the same policy on every dataset."
        if b["judge_l80_l86_same_all"]
        else " Judge L80 and L86 are not the same policy, so the judge curve keeps both points."
    )
    return "Frozen λ (USD per 1,000 answers per accuracy point), from `demo/data/summary/v3_dev.json`: " + ", ".join(parts) + "." + tail + same + judge


def ref_blurb(b: dict, ref: str, refl: str) -> str:
    show = (
        ("v1", "routed v1"),
        ("v2", "routed v2"),
        ("gold.L50", "gold L50"),
        ("gold.L80", "gold L80=L86"),
        ("judge.L50", "judge L50"),
        ("judge.L86", "judge L86"),
    )
    bits = []
    for key, disp in show:
        c = b["compare"][key][ref]
        bits.append(f"{disp} {fnum(c['points_given_up'], 1)} / {pct(c['cost_saved'])} / {pct(c['latency_saved'])}")
    return f"Against {refl}, points given up / cost saved / median latency saved: " + "; ".join(bits) + "."


def section_text(b: dict, audit_md: str) -> str:
    n = b["n_items"]
    shas = ", ".join(f"{b['per'][ds]['short']} `{b['per'][ds]['sha'][:8]}`" for ds, _s, _l in DS)
    poor_list = poor_names(b["audit"])
    if len(poor_list) == 4:
        poor_sentence = f"The audit file flags {poor_list[0]}, {poor_list[1]}, {poor_list[2]}, and {poor_list[3]} as POOR."
    else:
        poor_sentence = f"The audit file flags {', '.join(poor_list)} as POOR."
    lines = [
        "## Router v3 (λ rule over Luna, Sonnet, and Opus), held out once",
        "",
        "The router v1 and router v2 sections below are unchanged. Router v3 was pre-registered in "
        "[ROUTER-V3.md](docs/routers/ROUTER-V3.md) and frozen per dataset "
        "(`demo/data/frozen_router.<ds>.router_v3.json`) before any v3 held-out read. Held-out ran once, "
        "from the cached Luna, Sonnet, and Opus answers. The same figures are on one static page, "
        "[docs/benchmark/index.html](docs/benchmark/index.html), written by `demo/benchmark_html.py`.",
        "",
        "The method is an automated offline framework. Re-tune it when prices or models change.",
        "",
        "- Answer the dev set with every candidate model (done in v2: 150 items per dataset, Luna, Sonnet, and Opus).",
        "- The Decider judges every dev answer on the frozen rubric (`demo/data/judge_rubric.v3.json`): five 5-level "
        "scores (correctness, completeness, relevancy, recall, hallucination-free) and two pairwise verdicts with "
        "margin (Luna vs Opus, Luna vs Sonnet; order randomised per item). The judge never sees gold.",
        "- Audit the judge against ground truth. A dataset is flagged POOR when AUC(correctness) is below 0.65, or "
        "winner agreement is below 60% on at least 10 decisive pairs.",
        "- Categories are the v2 Decider categories and labels, reused unchanged. No re-derivation.",
        "- Per category, quality gain and extra cost are measured against Luna. The primary router uses gold "
        "pass/fail. The judge-only router uses the mean pairwise margin of each model over Luna. Categories with "
        "fewer than 5 dev items use the dataset-level choice. A label outside the policy goes to Opus.",
        "- The λ rule keeps the model that maximises Δq − 1,000·Δc/λ. Luna's quality gain and extra cost are both zero. "
        "The cheapest model is kept unless a pricier one buys points at no more than λ per point. Ties go to the cheaper model.",
        "- The five frozen λ values were chosen on dev only, gold source, pooled over the nine datasets: the "
        "smallest grid λ whose pooled dev answer cost reaches 50%, 60%, 70%, 80%, and 86% of always-Opus. The "
        "judge-only routers use those same five λ values. The labels are those dev targets, not the held-out cost.",
        "- Dev cross-validation is 5-fold and 10 repeats, stratified by category. Held-out stats are a Wilson 95% CI "
        "on each routed point and a paired bootstrap (2,000) against Luna, Sonnet, and Opus. Router v1 and router v2 "
        "are carried alongside.",
        "",
        lam_sentence(b),
        "",
        "### Judge versus ground truth",
        "",
        "Dev answers only. The flag column is the audit file's flag.",
        "",
        audit_md,
        "",
        poor_sentence,
        "",
        "### Held-out, nine datasets",
        "",
        f"Accuracy is the unweighted mean of the nine pass rates (each dataset once, including BigCodeBench). "
        f"Cost is the sum of held-out answer cost across {n:,} scored items; cost saved is the change in that sum, "
        f"flipped so a positive figure is money saved. Median latency saved is the unweighted mean of the nine "
        f"per-dataset changes in median latency, flipped the same way. The result files store paired 95% CIs per "
        f"dataset, not a pooled bootstrap, so this table has no 95% CI.",
        "",
        aggregate_table(b),
        "",
        ref_blurb(b, "opus", "Opus"),
        "",
        ref_blurb(b, "sonnet", "Sonnet"),
        "",
        "The figure uses the unflipped sign: cost change and accuracy change are routed minus the baseline "
        "(negative accuracy change is points given up; negative cost change is money saved). Gold is the solid "
        "curve. Judge-only is the dashed curve, labelled J50, J60, J70, J80, and J86. L80=L86 is one marker where "
        "those two λ values are the same policy.",
        "",
        "![Held-out cost change versus accuracy change](docs/benchmark/router_v3_tradeoff.png)",
        "",
        "Median latency change is the same unweighted mean of per-dataset median changes. Negative is time saved. "
        "This panel has no pooled CI.",
        "",
        "![Held-out median latency change](docs/benchmark/router_v3_latency.png)",
        "",
        "### Per dataset",
        "",
        "Positive points given up means a lower pass rate. Positive cost saved, median latency saved, and p95 "
        "latency saved means cheaper or faster. The 95% CI is the paired bootstrap stored on that comparison. "
        "The Wilson interval is on the pass rate. Gold L80 and L86 share a row where the frozen policies are equal. "
        "Judge L80 and L86 share a row only on the datasets where those policies are equal.",
        "",
        "**Against Opus**",
        "",
        "Gold source.",
        "",
        per_dataset_table(b, "gold", "opus"),
        "",
        "Judge-only source.",
        "",
        per_dataset_table(b, "judge", "opus"),
        "",
        "**Against Sonnet**",
        "",
        "Gold source.",
        "",
        per_dataset_table(b, "gold", "sonnet"),
        "",
        "Judge-only source.",
        "",
        per_dataset_table(b, "judge", "sonnet"),
        "",
        "### Judge-only minus gold",
        "",
        "Held-out pass rate of the judge-only router minus the gold router, in percentage points, at the same λ. "
        "A negative figure is a lower judge-only pass rate.",
        "",
        gap_table(b),
        "",
        gap_sentence(b),
        "",
        "### Dev cross-validation",
        "",
        "From `demo/data/summary/v3_dev.json`. In-sample and CV accuracy are the item-weighted rates stored there "
        "(BigCodeBench dev contributes 147 items, the other datasets 150). Positive in-sample minus CV means CV "
        "sits below in-sample.",
        "",
        cv_table(b),
        "",
        cv_sentence(b),
        "",
        "### Caveats",
        "",
        "- The held-out items, their v2 labels, and the always-arm held-out results were already seen when v2 was "
        "reported. v3 does not tune on them: the λ grid and the selection rule were fixed before the held-out read, "
        "and each frozen file records `heldout_used` false "
        "([ROUTER-V3.md](docs/routers/ROUTER-V3.md)).",
        "- Judge-only versus gold is not one gap. On the datasets the audit flags POOR, SQuAD 2.0 and BigCodeBench "
        "are lower for the judge-only router at every frozen λ; IFEval and DROP are not. The table above is the "
        "whole comparison.",
        "- " + cv_sentence(b),
        "",
        "Sources: `demo/data/<ds>/heldout_<ds>.result.v3.json`, `demo/data/frozen_router.<ds>.router_v3.json`, "
        "`demo/data/summary/judge_audit_v3.json`, `demo/data/summary/v3_dev.json`. "
        f"This section and the two figures are produced by `demo/router_v3_report.py` from those files. "
        f"Frozen router sha256, first eight hex characters: {shas}.",
        "",
    ]
    return "\n".join(lines)


def style_rc() -> None:
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": INK,
        "axes.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "figure.dpi": 140,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
        "savefig.facecolor": "white",
    })


def plot_records(b: dict) -> dict[str, list[dict]]:
    """One record per plotted point, per baseline. Curves are ordered."""
    out: dict[str, list[dict]] = {ref: [] for ref in REFS}
    specs = []
    for label in b["gold_labels"]:
        specs.append((f"gold.{point_key(label)}", label, f"gold {label}", "gold"))
    for label in b["judge_labels"]:
        short = "J" + point_key(label)[1:]
        specs.append((f"judge.{point_key(label)}", short, f"judge {label}", "judge"))
    specs.extend([
        ("v1", "v1", "v1", "v1"),
        ("v2", "v2", "v2", "v2"),
        ("luna", "Luna", "Luna", "luna"),
        ("sonnet", "Sonnet", "Sonnet", "sonnet"),
        ("opus", "Opus", "Opus", "opus"),
    ])
    for ref in REFS:
        for key, text, tick, kind in specs:
            c = b["compare"][key][ref]
            out[ref].append({
                "key": key,
                "text": text,
                "tick": tick,
                "kind": kind,
                "x": c["dcost_pct_summed"],
                "y": c["dquality_pp"],
                "lat": c["dp50_pct_mean"],
            })
    return out


def _shade(ax) -> None:
    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()
    ax.fill_between([xmin, 0], ymin, 0, color="#0072B2", alpha=0.05, zorder=0)
    ax.text(xmin + 0.03 * (xmax - xmin), ymin + 0.05 * (ymax - ymin),
            "points given up,\ncost saved", fontsize=8, color=INK, alpha=0.75)


def plot_tradeoff(records: dict[str, list[dict]], path: Path) -> None:
    fig, axs = plt.subplots(1, 2, figsize=(12.4, 5.8))
    kind_style = {
        "gold": dict(color=GOLD_C, marker="o", lw=1.7, ls="-", ms=7, z=4),
        "judge": dict(color=JUDGE_C, marker="s", lw=1.5, ls="--", ms=6, z=4),
        "v1": dict(color=V1_C, marker="D", ms=7),
        "v2": dict(color=V2_C, marker="^", ms=8),
        "luna": dict(color=LUNA_C, marker="o", ms=7),
        "sonnet": dict(color=SONNET_C, marker="o", ms=7),
        "opus": dict(color=OPUS_C, marker="o", ms=7),
    }
    for ax, ref, title in (
        (axs[0], "opus", "vs Opus"),
        (axs[1], "sonnet", "vs Sonnet"),
    ):
        pts = records[ref]
        for kind in ("gold", "judge"):
            curve = [p for p in pts if p["kind"] == kind]
            st = kind_style[kind]
            ax.plot([p["x"] for p in curve], [p["y"] for p in curve], color=st["color"], lw=st["lw"],
                    ls=st["ls"], zorder=st["z"] - 1)
            ax.scatter([p["x"] for p in curve], [p["y"] for p in curve], color=st["color"], marker=st["marker"],
                       s=st["ms"] ** 2, zorder=st["z"], edgecolor=INK, linewidth=0.4,
                       label=("gold λ" if kind == "gold" else "judge-only λ"))
        for kind, label in (("v1", "v1"), ("v2", "v2"), ("luna", "Luna"), ("sonnet", "Sonnet"), ("opus", "Opus")):
            p = next(r for r in pts if r["kind"] == kind)
            st = kind_style[kind]
            ax.scatter([p["x"]], [p["y"]], color=st["color"], marker=st["marker"], s=st["ms"] ** 2,
                       zorder=5, edgecolor=INK, linewidth=0.4, label=label)
        ax.axhline(0, color=INK, lw=0.8, zorder=1)
        ax.axvline(0, color=INK, lw=0.8, zorder=1)
        ax.grid(True, zorder=0)
        ax.set_xlabel("cost change, % (negative = cost saved)")
        ax.set_ylabel("accuracy change, percentage points (negative = points given up)")
        ax.set_title(title)
        xs = [p["x"] for p in pts]
        ys = [p["y"] for p in pts]
        pad_x = 0.12 * (max(xs) - min(xs))
        pad_y = 0.16 * (max(ys) - min(ys))
        ax.set_xlim(min(xs) - pad_x, max(xs) + pad_x)
        ax.set_ylim(min(ys) - pad_y, max(ys) + pad_y)
        _shade(ax)
        for p in pts:
            if p["kind"] in ("gold", "judge", "v1", "v2", "luna", "sonnet", "opus"):
                dx, dy, ha = _offset(ref, p["text"])
                ax.annotate(p["text"], (p["x"], p["y"]), textcoords="offset points", xytext=(dx, dy),
                            fontsize=7.5, ha=ha, va="center", color=INK,
                            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.82))
    handles, labels = axs[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=7, frameon=False, bbox_to_anchor=(0.5, 1.04), fontsize=8)
    fig.suptitle("Held-out cost change vs accuracy change  ·  nine datasets pooled", fontsize=11, y=1.08)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# Nudges after looking at the first render. Keys are (baseline, label).
OFFSETS = {
    ("opus", "Luna"): (8, 4),
    ("opus", "Sonnet"): (-50, 16),
    ("opus", "J50"): (-4, -20),
    ("opus", "J60"): (24, 14),
    ("opus", "J70"): (10, -18),
    ("opus", "v1"): (10, 14),
    ("opus", "L50"): (-32, 14),
    ("opus", "L60"): (12, 12),
    ("opus", "J80"): (14, -18),
    ("opus", "J86"): (16, 12),
    ("opus", "L70"): (-22, 14),
    ("opus", "v2"): (12, -18),
    ("opus", "L80=L86"): (-52, 16),
    ("opus", "Opus"): (8, -12),
    ("sonnet", "Luna"): (8, 6),
    ("sonnet", "J50"): (-40, -14),
    ("sonnet", "Sonnet"): (10, 16),
    ("sonnet", "J60"): (12, -16),
    ("sonnet", "J70"): (-28, 14),
    ("sonnet", "v1"): (10, -16),
    ("sonnet", "L50"): (-24, 14),
    ("sonnet", "J80"): (12, -18),
    ("sonnet", "L60"): (12, 14),
    ("sonnet", "J86"): (14, -16),
    ("sonnet", "L70"): (10, 12),
    ("sonnet", "v2"): (12, -18),
    ("sonnet", "L80=L86"): (-48, 16),
    ("sonnet", "Opus"): (-36, 14),
}


def _offset(ref: str, text: str) -> tuple[int, int, str]:
    dx, dy = OFFSETS.get((ref, text), (6, 6))
    ha = "left" if dx >= 0 else "right"
    return dx, dy, ha


def plot_latency(records: dict[str, list[dict]], path: Path) -> None:
    # One panel. Category order is the opus-panel record order, which is gold, judge, then references.
    names = [p["tick"] for p in records["opus"]]
    y = list(range(len(names)))
    fig, ax = plt.subplots(figsize=(10.2, 6.6))
    for ref, color, label, marker in (
        ("opus", OPUS_C, "vs Opus", "o"),
        ("sonnet", SONNET_C, "vs Sonnet", "s"),
    ):
        by = {p["tick"]: p["lat"] for p in records[ref]}
        xs = [by[name] for name in names]
        ax.scatter(xs, y, color=color, marker=marker, s=36, zorder=4, label=label, edgecolor=INK, linewidth=0.35)
    ax.axvline(0, color=INK, lw=0.8, zorder=1)
    ax.set_yticks(y, names)
    ax.set_xlabel("median latency change, % (negative = time saved)")
    ax.set_title("Median latency change, unweighted mean of the nine datasets")
    ax.grid(axis="x", zorder=0)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def splice(section: str) -> None:
    path = ROOT / "BENCHMARK.md"
    text = path.read_text()
    v2 = text.find("\n## Router v2")
    if v2 < 0:
        raise SystemExit("BENCHMARK.md has no Router v2 heading")
    start = text.find("\n## Router v3")
    block = "\n" + section.rstrip() + "\n"
    if 0 <= start < v2:
        text = text[:start] + block + text[v2:]
    else:
        text = text[:v2] + block + text[v2:]
    path.write_text(text)


def prose_numbers(section: str) -> list[str]:
    kept = []
    for line in section.splitlines():
        if line.startswith("|"):
            continue
        parts = line.split("`")
        prose = "".join(parts[i] for i in range(0, len(parts), 2))
        prose = prose.replace(MINUS, "-").replace(EN, " ")
        kept.extend(re.findall(r"(?<![A-Za-z0-9.])\d+(?:,\d{3})*(?:\.\d+)?", prose))
    return kept


def allowed_numbers(b: dict, section: str) -> set[str]:
    allow = set(METHOD_NUMBERS)
    allow.add("2.0")  # dataset name SQuAD 2.0, not a measurement
    allow.add(f"{b['n_items']:,}")
    allow.add(str(b["n_items"]))
    for name in LAM:
        v = b["chosen"][name]
        if v is not None:
            allow.add(json.dumps(v))
            allow.add(f"{v}")
    # Every formatted aggregate, CV, and judge−gold figure the prose is allowed to quote.
    for key, _disp, _lam in aggregate_rows(b):
        s = b["series"][key]
        allow.add(f"{100 * s['mean_acc']:.1f}")
        allow.add(f"{s['usd_sum']:.2f}")
        for ref in REFS:
            c = b["compare"][key][ref]
            for val, d in ((c["points_given_up"], 1), (c["cost_saved"], 1), (c["latency_saved"], 1),
                           (c["dquality_pp"], 1), (c["dcost_pct_summed"], 1), (c["dp50_pct_mean"], 1)):
                allow.add(f"{val:+.{d}f}")
                allow.add(f"{val:.{d}f}")
                allow.add(f"{abs(val):.{d}f}")
    for c in b["cv"].values():
        allow.add(f"{100 * c['insample_acc']:.3f}")
        allow.add(f"{100 * c['cv_acc']:.3f}")
        allow.add(f"{c['below_pp']:+.3f}")
        allow.add(f"{c['below_pp']:.3f}")
        allow.add(f"{abs(c['below_pp']):.3f}")
    for ds in b["gaps"]:
        for name in LAM:
            g = b["gaps"][ds][name]
            allow.add(f"{g:+.1f}")
            allow.add(f"{g:.1f}")
            allow.add(f"{abs(g):.1f}")
    for ds, _s, _l in DS:
        allow.add(str(b["per"][ds]["n"]))
        allow.add(b["per"][ds]["sha"][:8])
    # The mismatch sentence names the band that the file does not match.
    if "1.4" in section and "2.3" in section:
        allow.add("1.4")
        allow.add("2.3")
    # Dev item counts stated next to the CV table, read off v3_dev via the known scorable sizes
    # only if the CV block's costs are present. 147 and 150 are dev sizes in the audit file (n_items).
    for ds, _s, _l in DS:
        allow.add(str(b["audit"][ds]["n_items"]))
    return allow


def check(b: dict, section: str, audit_md: str) -> None:
    committed = (SUMMARY / "judge_audit_v3.md").read_text().strip("\n")
    if audit_md != committed:
        raise SystemExit("generated judge table does not match judge_audit_v3.md")
    if not b["gold_l80_l86_same"]:
        raise SystemExit("expected gold L80 and L86 to be one router; refusing a canned L80=L86 label")
    poor = poor_names(b["audit"])
    if poor != ["SQuAD 2.0", "IFEval", "BigCodeBench", "DROP"]:
        raise SystemExit(f"POOR flags are {poor}, not the four named in the task; the section must follow the file")
    for block in (aggregate_table(b), cv_table(b), gap_table(b), audit_md,
                  per_dataset_table(b, "gold", "opus"), per_dataset_table(b, "judge", "opus"),
                  per_dataset_table(b, "gold", "sonnet"), per_dataset_table(b, "judge", "sonnet")):
        if block not in section:
            raise SystemExit("a generated table is missing from the section")
    banned = re.compile(r"\b(win|wins|winner|loss|losses|better|worse|beat|beats|outperform)\b", re.I)
    # "winner agreement" is the audit column, inherited from the audit file.
    for line in section.splitlines():
        if line.startswith("|") or "winner agreement" in line:
            continue
        hit = banned.search(line)
        if hit:
            raise SystemExit(f"win/loss wording: {hit.group(0)!r} in {line}")
    allow = allowed_numbers(b, section)
    bad = []
    for tok in prose_numbers(section):
        plain = tok.replace(",", "")
        if tok in allow or plain in allow:
            continue
        bad.append(tok)
    if bad:
        raise SystemExit("prose numbers not produced from the result files or ROUTER-V3 method: " + ", ".join(bad))
    # Every plotted coordinate is the aggregate comparison, which the table also prints.
    records = plot_records(b)
    for ref in REFS:
        for rec in records[ref]:
            c = b["compare"][rec["key"]][ref]
            if rec["x"] != c["dcost_pct_summed"] or rec["y"] != c["dquality_pp"] or rec["lat"] != c["dp50_pct_mean"]:
                raise SystemExit(f"plotted point {rec['key']} vs {ref} is not the aggregated comparison")
    if b["gold_labels"] != ["L50", "L60", "L70", "L80=L86"]:
        raise SystemExit(f"gold curve labels {b['gold_labels']}")


def summary_json(b: dict, records: dict) -> dict:
    out = {
        "n_items": b["n_items"],
        "n_datasets": b["n_datasets"],
        "chosen_lambda": b["chosen"],
        "gold_L80_equals_L86_policy": b["gold_l80_l86_same"],
        "judge_L80_equals_L86_policy_all_datasets": b["judge_l80_l86_same_all"],
        "gold_dev_curve_reaches_0.86_of_opus": b["reaches_86"],
        "compare": b["compare"],
        "mean_acc": {k: v["mean_acc"] for k, v in b["series"].items()},
        "usd_sum": {k: v["usd_sum"] for k, v in b["series"].items()},
        "cv_below_insample_pp": {k: v["below_pp"] for k, v in b["cv"].items()},
        "judge_minus_gold_pp": b["gaps"],
        "plotted": records,
        "sha256": {ds: b["per"][ds]["sha"] for ds, _s, _l in DS},
    }
    return out


def main() -> None:
    rows, frozen, audit, dev = load()
    b = bundle_of(rows, frozen, audit, dev)
    audit_md = audit_table(audit)
    section = section_text(b, audit_md)
    check(b, section, audit_md)
    records = plot_records(b)
    style_rc()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    trade = OUT_DIR / "router_v3_tradeoff.png"
    late = OUT_DIR / "router_v3_latency.png"
    plot_tradeoff(records, trade)
    plot_latency(records, late)
    for p in (trade, late):
        if not p.exists() or p.stat().st_size < 5000:
            raise SystemExit(f"missing or tiny figure: {p}")
    (SUMMARY / "router_v3.md").write_text(section)
    (SUMMARY / "router_v3.summary.json").write_text(json.dumps(summary_json(b, records), indent=1) + "\n")
    splice(section)
    written = (ROOT / "BENCHMARK.md").read_text()
    if "## Router v3" not in written or section.strip() not in written:
        raise SystemExit("BENCHMARK.md does not contain the generated section")
    print(aggregate_table(b))
    print()
    print(cv_sentence(b))
    print(gap_sentence(b))
    print("wrote", trade, trade.stat().st_size)
    print("wrote", late, late.stat().st_size)


if __name__ == "__main__":
    main()
