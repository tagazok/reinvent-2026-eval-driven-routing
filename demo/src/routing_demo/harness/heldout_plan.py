"""Held-out plan for the frozen frontier curve: $0 cost estimate now, collection wired but REFUSED without Luca's
explicit authorisation (Luca 2026-11-01 00:51: "YES in principle, but FIRST only an estimate").

    uv run python -m routing_demo.harness.heldout_plan estimate          # $0, dev data only, opens NO held-out file
    uv run python -m routing_demo.harness.heldout_plan estimate-fresh    # $0, fresh held-out (heldout_v2) cost table; reads only the
                                                    # v2 MANIFEST (slice counts), the dev cells and the ledger
    uv run python -m routing_demo.harness.heldout_plan estimate-headline # $0, heldout_v2 headline run: routed Sonnet medium@0.98 vs
                                                    # always-Opus medium vs always-Sonnet medium, Opus judge
    uv run python -m routing_demo.harness.heldout_plan collect --confirm LUCA-AUTHORISED-HELDOUT-ONCE --scope a|b --cap-usd X   # PAID

Estimate method (assumptions labelled):
- Held-out size per slice = data/build_heldout.py defaults (faq 450 Banking77, extraction 300 CUAD, reasoning 300
  GSM8K, out_of_scope 300 CLINC = 1,350; the DISCUSSION.md held-out run had 2,700 answers = 2 tiers x 1,350).
  The held-out file and its manifest are NOT opened.
- Typical cost per item = the dev mean for the same cell and slice: answer + Sol verdict (+ DeepSeek verdict for
  OpenAI-family answers, final rule). High = typical x 1.3. Worst = every answer at its max_tokens cap and every
  verdict at 1,200 output tokens, with dev mean input tokens x 1.3.
- (a) routed per-type: items per type from the dev Decider confusion (slice -> predicted type) applied to the
  held-out slice counts; worst = each of the 4 cells answering all 1,350 items.
- Latency: measured on the collection itself, one cell at a time, 6 workers, answers first (no judge calls in
  flight), 10 warm-up calls per cell on DEV items, discarded. The only extra cost is those warm-up answers.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from routing_demo.harness import generic_matrix as gm

HELDOUT_N = {"faq": 450, "extraction": 300, "reasoning": 300, "out_of_scope": 300}   # build_heldout.py defaults
CONFIRM = "LUCA-AUTHORISED-HELDOUT-ONCE"
OUT = gm.DIR / "heldout_plan.estimate.json"
J_CAP = 1200


def _frozen() -> dict:
    return json.loads((gm.DIR / "frontier.frozen.json").read_text())


def _cellmap() -> dict:
    return {gm.cell_name(m, lv): (m, lv) for m, lv in gm.cells()}


def per_item(m: dict, lv: str, rule: str = "final") -> dict:
    """{slice: {"typ": $/item, "worst": $/item}} from the dev cell."""
    d = gm.load_cell(m, lv)
    j, xc = gm.CONFIG["judge"], gm.CONFIG["cross_family_check"]
    cap = gm.G["max_tokens_by_level"][lv]
    cross = m["family"] == gm.OPENAI or rule == "symmetric"
    xs = gm.sym_merge(m, lv, d) if rule == "symmetric" else d
    out = {}
    for sl in HELDOUT_N:
        es = [e for e in xs.values() if e["slice"] == sl]
        n = len(es)
        ans = sum(e["cost_usd"] for e in es) / n
        sol = sum(e["judge_cost_usd"] for e in es) / n
        if cross:
            have = [e["cross_cost_usd"] for e in es if e.get("cross_cost_usd") is not None]
            ds = (sum(have) / len(have)) if have else gm.sym_calibration() * sum(
                (e["judge_in"] * xc["in"] + xc.get("est_output_tokens", 66) * xc["out"]) / 1e6 for e in es) / n
        else:
            ds = 0.0
        tin = sum(e["in"] for e in es) / n * 1.3
        jin = sum(e["judge_in"] for e in es) / n * 1.3
        worst = (tin * m["in"] + cap * m["out"]) / 1e6 + (jin * j["in"] + J_CAP * j["out"]) / 1e6 \
            + ((jin * xc["in"] + J_CAP * xc["out"]) / 1e6 if cross else 0.0)
        out[sl] = {"typ": ans + sol + ds, "answer": ans, "worst": worst, "warm_answer": ans}
    return out


def confusion() -> dict:
    """Dev Decider: {slice: {pred_type: share}} (dev router decisions only)."""
    from routing_demo.routers.per_type import simulate
    dec = json.loads(simulate.DYN_DECISIONS["dev"].read_text())
    rows = gm.dev_rows()
    c: dict = {}
    for r in rows:
        c.setdefault(r["slice"], {}).setdefault(dec[r["id"]]["pred"], 0)
        c[r["slice"]][dec[r["id"]]["pred"]] += 1
    return {s: {t: k / sum(v.values()) for t, k in v.items()} for s, v in c.items()}


def warm_cost(pi: dict) -> float:
    """10 warm-up answers on dev items (answers only), at the cell's dev mean answer cost."""
    return gm.WARMUP_N * sum(pi[s]["answer"] * HELDOUT_N[s] for s in HELDOUT_N) / sum(HELDOUT_N.values())


def estimate(rule: str = "final") -> dict:
    fz = _frozen()
    cm = _cellmap()
    ref = "opus-5.5:medium"
    # (b) whole frozen curve: every needed cell on all 1,350 items
    b_rows = {}
    for c in fz["cells_needed_on_heldout"]:
        pi = per_item(*cm[c], rule=rule)
        t = sum(pi[s]["typ"] * n for s, n in HELDOUT_N.items()) + warm_cost(pi)
        w = sum(pi[s]["worst"] * n for s, n in HELDOUT_N.items()) + warm_cost(pi)
        b_rows[c] = {"typical": t, "high": t * 1.3, "worst": w}
    # (a) recommended per-type + always-Opus
    pick = {t: v[0].split("+")[0] for t, v in fz["recommended"]["pick"].items()}
    conf = confusion()
    n_type = {t: sum(HELDOUT_N[s] * conf.get(s, {}).get(t, 0) for s in HELDOUT_N) for t in pick}
    a_rows = {}
    for t, c in pick.items():
        pi = per_item(*cm[c], rule=rule)
        typ = sum(HELDOUT_N[s] * conf.get(s, {}).get(t, 0) * pi[s]["typ"] for s in HELDOUT_N) + warm_cost(pi)
        a_rows[f"{t} -> {c}"] = {"items": n_type[t], "typical": typ, "high": typ * 1.3,
                                 "worst_all_items": sum(pi[s]["worst"] * n for s, n in HELDOUT_N.items()) + warm_cost(pi)}
    a_rows["always-Opus reference -> " + ref] = {"items": sum(HELDOUT_N.values()), **(b_rows.get(ref) or {})}
    a_rows["always-Opus reference -> " + ref]["worst_all_items"] = a_rows["always-Opus reference -> " + ref].pop("worst")
    tot = lambda rows, k: sum(r[k] for r in rows.values())
    res = {"_label": "ESTIMATE ($0; dev token counts and PRICING.md / config.json rates; held-out files not opened)",
           "rule": rule, "heldout_n": HELDOUT_N, "dev_confusion": conf,
           "a": {"rows": a_rows, "typical": tot(a_rows, "typical"), "high": tot(a_rows, "high"),
                 "worst": tot(a_rows, "worst_all_items")},
           "b": {"rows": b_rows, "typical": tot(b_rows, "typical"), "high": tot(b_rows, "high"),
                 "worst": tot(b_rows, "worst")},
           "ledger": gm.models.spent_usd(), "cap": gm.models.budget_usd()}
    return res


# ------------------------------------------------------------------ fresh held-out (heldout_v2) estimate, $0
FRESH_OUT = gm.DIR / "heldout_v2.estimate.json"
FRESH_CONFIG = "routed:sonnet-5.5:medium@0.98"
FRESH_SOURCE = gm.DIR / "frontier.dev.no_nova.opus_only.json"   # RESULTS.md section 5, out of fold, Opus-only rule
SRC_SLICE = {"banking77": "faq", "clinc150": "out_of_scope", "gsm8k": "reasoning", "cuad": "extraction"}


def fresh_counts() -> dict:
    from routing_demo.core import evalsets
    man = json.loads((evalsets.DATA_DIR / "heldout_v2.manifest.json").read_text())
    return {SRC_SLICE[s]: v["got"] for s, v in man["sizes"].items()}


def fresh_estimate() -> dict:
    """$ for ONE run of heldout_v2, from measured dev per-item costs (answers incl. the Ministral learning-judge
    call of the routed config, Sol verdicts, Opus 5.5 verdicts). Per slice: dev mean cost per item x v2 items, so
    the dev Decider misrouting mix is carried over as measured. Decider = local, $0. High = typical x 1.3."""
    from routing_demo.routers.per_type import frontier as fr
    n = fresh_counts()
    cm = _cellmap()
    pick = {t: tuple(v) for t, v in json.loads(FRESH_SOURCE.read_text())["recommended"]["pick"].items()}
    rec = json.loads(FRESH_SOURCE.read_text())["recommended"]["config"]
    if rec != FRESH_CONFIG:
        raise SystemExit(f"{FRESH_SOURCE.name} recommends {rec}, not {FRESH_CONFIG}")
    complete, _ = gm.complete_cells()
    complete = {c: d for c, d in complete.items() if c[0] != "nova-micro"}
    always, typ, arms, ids = fr.outcomes(complete)
    for a in arms:
        a["full"] = fr.arm_items(a)
    routed = fr.pick_items(arms, pick, typ, ids)
    son, opu = cm["sonnet-5.5:medium"], cm["opus-5.5:medium"]
    d_son, d_opu = gm.load_cell(*son), gm.load_cell(*opu)
    oj = {c: json.loads((gm.DIR / "opus_judge" / f"{m['key']}.{lv}.json").read_text())
          for c, (m, lv) in (("sonnet-5.5:medium", son), ("opus-5.5:medium", opu))}
    rows = {r["id"]: r for r in gm.dev_rows()}

    def served(rid):   # routed answer served by Opus when it cost more than Sonnet + Ministral (escalated)
        e = d_son[rid]
        return "opus-5.5:medium" if routed[rid][1] > e["cost_usd"] + (e.get("lj_cost_usd") or 0) + 1e-12 \
            else "sonnet-5.5:medium"

    cells = {"sonnet-5.5:medium": d_son, "opus-5.5:medium": d_opu}
    per = {"routed_answers": {}, "opus_answers": {}, "sol_judge_routed": {}, "opus_judge_routed": {},
           "sol_judge_opus": {}, "opus_judge_opus": {}, "escalated_share": {}}
    for sl in HELDOUT_N:
        rs = [r for r in ids if rows[r]["slice"] == sl]
        k = len(rs)
        sv = {r: served(r) for r in rs}
        per["routed_answers"][sl] = sum(routed[r][1] for r in rs) / k
        per["opus_answers"][sl] = sum(d_opu[r]["cost_usd"] for r in rs) / k
        per["sol_judge_routed"][sl] = sum(cells[sv[r]][r]["judge_cost_usd"] for r in rs) / k
        per["opus_judge_routed"][sl] = sum(oj[sv[r]][r]["judge_cost_usd"] for r in rs) / k
        per["sol_judge_opus"][sl] = sum(d_opu[r]["judge_cost_usd"] for r in rs) / k
        per["opus_judge_opus"][sl] = sum(oj["opus-5.5:medium"][r]["judge_cost_usd"] for r in rs) / k
        per["escalated_share"][sl] = sum(v == "opus-5.5:medium" for v in sv.values()) / k
    tot = {k: sum(v[sl] * n[sl] for sl in n) for k, v in per.items() if k != "escalated_share"}
    warm = {c: gm.WARMUP_N * sum(cells[c][r]["cost_usd"] for r in ids) / len(ids) for c in cells}
    tot["warmup_routed"] = warm["sonnet-5.5:medium"]          # 10 warm-up DEV answers per answering cell, discarded
    tot["warmup_opus"] = warm["opus-5.5:medium"]
    judges = {"opus_only": ("opus_judge",), "sol_only": ("sol_judge",), "sol_and_opus": ("sol_judge", "opus_judge")}
    spent, cap = gm.models.spent_usd(), gm.models.budget_usd()
    left = cap - spent
    table = []
    for scope, parts in (("routed only", ("routed",)), ("routed + always-Opus baseline", ("routed", "opus"))):
        for jn, js in judges.items():
            ans = sum(tot[f"{p}_answers"] + tot[f"warmup_{p}"] for p in parts)
            jud = sum(tot[f"{j}_{p}"] for j in js for p in parts)
            t = ans + jud
            table.append({"answers": scope, "judging": jn, "answer_usd": ans, "judge_usd": jud, "typical_usd": t,
                          "high_usd": t * 1.3, "fits_typical": t <= left, "fits_high": t * 1.3 <= left,
                          "fits_guard": t * 1.3 + gm.HARD_MARGIN <= left,   # collect()'s own refusal rule
                          "spent_after_high": spent + t * 1.3})
    return {"_label": "ESTIMATE ($0): dev measured per-item costs x heldout_v2 slice counts; NOT RUN",
            "config": FRESH_CONFIG, "pick": pick, "source": str(FRESH_SOURCE.relative_to(gm.DIR.parent.parent)), "heldout_v2_n": n, "per_item_dev_mean": per,
            "totals_by_component": tot, "decider_usd": 0.0, "ledger_spent_usd": spent, "cap_usd": cap,
            "remaining_usd": left, "table": table}


def collect(confirm: str | None, scope: str, cap_usd: float, workers: int = 6) -> None:
    """PAID. The ONE held-out collection. Refuses unless Luca's explicit authorisation is passed. Only after that
    check does it open the held-out request set (prompts) and the held-out Decider decisions; it never opens the
    earlier held-out benchmark answers."""
    if confirm != CONFIRM:
        raise SystemExit("refused: held-out collection needs Luca's explicit authorisation (not given). Nothing opened.")
    if scope not in ("a", "b"):
        raise SystemExit("scope must be a or b")
    est = estimate()[scope]
    if est["high"] > cap_usd or gm.models.spent_usd() + est["high"] + gm.HARD_MARGIN > gm.models.budget_usd():
        raise SystemExit(f"refused: high estimate ${est['high']:.2f} does not fit the step cap / ledger cap")
    from routing_demo.core import evalsets
    from routing_demo.routers.per_type import learning_judge  # noqa: F401  (not used: Ministral gate closed, no judge-dependent frozen policy)
    from routing_demo.routers.per_type import simulate
    rows = {r["id"]: r for r in evalsets.load("heldout")}
    dec = json.loads(simulate.DYN_DECISIONS["heldout"].read_text())
    fz = _frozen()
    cm = _cellmap()
    if scope == "a":
        pick = {t: v[0].split("+")[0] for t, v in fz["recommended"]["pick"].items()}
        plan = {c: [r for r in rows if dec[r]["pred"] == t] for t, c in pick.items()}
        plan["opus-5.5:medium"] = list(rows)
    else:
        plan = {c: list(rows) for c in fz["cells_needed_on_heldout"]}
    hd = gm.DIR / "heldout"
    hd.mkdir(exist_ok=True)
    warm_ids, _ = gm.latency_sample()
    dev = {r["id"]: r for r in gm.dev_rows()}
    start = gm.models.spent_usd()
    xc = gm.CONFIG["cross_family_check"]
    for c, ids in plan.items():
        m, lv = cm[c]
        p = hd / f"{m['key']}.{lv}.json"
        rec = json.loads(p.read_text()) if p.exists() else {}
        os.environ["DEMO_STEP"] = f"generic.heldout.{m['key']}.{lv}"
        cl = gm.models.client()
        todo = [i for i in ids if i not in rec]
        if todo:   # answers only, one cell at a time; warm-up on dev items, discarded
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(lambda i: gm.answer(m, lv, dev[i]["prompt"], None, cl), warm_ids[:gm.WARMUP_N]))
                futs = {pool.submit(gm.answer, m, lv, rows[i]["prompt"], None, cl): i for i in todo}
                for f in as_completed(futs):
                    if gm.models.spent_usd() - start > cap_usd:
                        p.write_text(json.dumps(rec, indent=1))
                        raise SystemExit(f"stopped: held-out step spent more than ${cap_usd:.2f}")
                    rec[futs[f]] = {**f.result(), "slice": rows[futs[f]]["slice"], "pred": dec[futs[f]]["pred"]}
            p.write_text(json.dumps(rec, indent=1))

        def judge(i):   # after all answers of the cell: no judge call overlaps the latency measurement
            r, e = rows[i], rec[i]
            v = gm.models.judge(r["prompt"], e["text"], r["slice"], r.get("expected"), r.get("rubric"))
            e.update({"pass": v["pass"], "judge_cost_usd": v.get("judge_cost_usd"), "reason": v.get("reason")})
            if m["family"] == gm.OPENAI:
                x = gm.models.judge(r["prompt"], e["text"], r["slice"], r.get("expected"), r.get("rubric"), model=xc)
                e.update({"cross_pass": x["pass"], "cross_cost_usd": x.get("judge_cost_usd")})
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(judge, [i for i in rec if "pass" not in rec[i]]))
        p.write_text(json.dumps(rec, indent=1))
        print(f"{c}: {len(rec)} answers, step spend ${gm.models.spent_usd() - start:.2f}", flush=True)
    print("collected; next: frontier.heldout_curve() on the frozen picks (not wired to auto-run).")


HEADLINE_OUT = gm.DIR / "heldout_v2.headline.estimate.json"


def headline_estimate() -> dict:
    """$0. The queued ORIGINAL-4-types held-out run (heldout_v2, 1,350) that confirms the talk headline: routed
    Sonnet 5.5 medium@0.98 vs always-Opus 5.5 medium vs always-Sonnet 5.5 medium, all judged by Opus 5.5 only.
    Typical = fresh_estimate() method (dev measured per-item cost x v2 slice counts, +10 warm-ups per cell), plus the
    always-Sonnet medium baseline from the same dev cell (plain answer, no Ministral call) and its Opus verdicts.
    High = typical x 1.3 (repo convention). Worst = every answer at the medium cap (generic_matrix 6,000 tokens) with
    dev mean input x 1.3, every Opus verdict at 1,200 output tokens; routed extraction worst = Sonnet + Ministral +
    Opus escalation on every item. Reads only the v2 manifest (counts), dev cells and the ledger."""
    f = fresh_estimate()
    n = f["heldout_v2_n"]
    cm = _cellmap()
    son, opu = cm["sonnet-5.5:medium"], cm["opus-5.5:medium"]
    d_son = gm.load_cell(*son)
    oj = {c: json.loads((gm.DIR / "opus_judge" / f"{m['key']}.{lv}.json").read_text())
          for c, (m, lv) in (("sonnet-5.5:medium", son), ("opus-5.5:medium", opu))}
    rows = {r["id"]: r for r in gm.dev_rows()}
    big, lj = gm.CONFIG["models"]["large"], gm.CONFIG["learning_judge"]
    cap = gm.G["max_tokens_by_level"]["medium"]

    def mean(xs):
        xs = list(xs)
        return sum(xs) / len(xs)

    def worst_cell(c, sl):
        m, lv = cm[c]
        d = gm.load_cell(m, lv)
        es = [(rid, e) for rid, e in d.items() if rows.get(rid, {}).get("slice") == sl]
        tin = mean(e["in"] for _, e in es) * 1.3
        jin = mean(oj[c][rid]["judge_input_tokens"] for rid, _ in es if rid in oj[c]) * 1.3
        return (tin * m["in"] + cap * m["out"]) / 1e6, (jin * big["in"] + J_CAP * big["out"]) / 1e6, tin

    per = {"sonnet_answers": {}, "opus_judge_sonnet": {}}
    worst = {"routed": 0.0, "opus": 0.0, "sonnet": 0.0}
    for sl in n:
        rs = [r for r, e in d_son.items() if rows.get(r, {}).get("slice") == sl]
        per["sonnet_answers"][sl] = mean(d_son[r]["cost_usd"] for r in rs)
        per["opus_judge_sonnet"][sl] = mean(oj["sonnet-5.5:medium"][r]["judge_cost_usd"] for r in rs)
        sa, sj, stin = worst_cell("sonnet-5.5:medium", sl)
        oa, ojw, _ = worst_cell("opus-5.5:medium", sl)
        ljw = ((stin + cap) * lj["in"] + lj["max_tokens"] * lj["out"]) / 1e6
        worst["sonnet"] += n[sl] * (sa + sj)
        worst["opus"] += n[sl] * (oa + ojw)
        worst["routed"] += n[sl] * (sa + ljw + max(sj, ojw) + (oa if sl == "extraction" else 0.0))
    T = f["totals_by_component"]
    son_ans = sum(per["sonnet_answers"][sl] * n[sl] for sl in n)
    son_j = sum(per["opus_judge_sonnet"][sl] * n[sl] for sl in n)
    warm_son = gm.WARMUP_N * mean(e["cost_usd"] for r, e in d_son.items() if r in rows)
    arms = {
        "routed Sonnet 5.5 medium@0.98": {"answers": T["routed_answers"] + T["warmup_routed"],
                                          "opus_judge": T["opus_judge_routed"], "worst": worst["routed"]},
        "always-Opus 5.5 medium": {"answers": T["opus_answers"] + T["warmup_opus"], "opus_judge": T["opus_judge_opus"],
                                   "worst": worst["opus"]},
        "always-Sonnet 5.5 medium": {"answers": son_ans + warm_son, "opus_judge": son_j, "worst": worst["sonnet"]},
    }
    for a in arms.values():
        a["typical"] = a["answers"] + a["opus_judge"]
        a["high"] = a["typical"] * 1.3
    # Option (needs Luca's OK): the routed run already calls Sonnet 5.5 medium first on EVERY item (always_small on
    # faq / reasoning / out_of_scope, first tier of the static:0.9 cascade on extraction). If collect() keeps that
    # first-tier answer, always-Sonnet needs no new answers; only the escalated items' Sonnet answers need an Opus
    # verdict (the routed run judges the Opus answer there).
    esc = f["per_item_dev_mean"]["escalated_share"]
    reuse = {sl: esc[sl] * n[sl] * per["opus_judge_sonnet"][sl] for sl in n}
    tot = {k: sum(a[k] for a in arms.values()) for k in ("typical", "high", "worst")}
    sonnet_reuse = sum(reuse.values())
    return {"_label": "ESTIMATE ($0): dev measured per-item costs x heldout_v2 slice counts; NOT RUN",
            "basis": "heldout_plan.fresh_estimate (PR #5, docs/fresh-heldout-plan.md) + always-Sonnet medium",
            "heldout_v2_n": n, "per_item_dev_mean": per, "arms": arms, "total": tot,
            "always_sonnet_if_reusing_routed_sonnet_answers": {
                "typical": sonnet_reuse, "high": sonnet_reuse * 1.3,
                "note": "routed run's Sonnet-medium first-tier answers reused; only escalated items get a new Opus "
                        "verdict; same answers in two arms (paired), changes the procedure, needs Luca's OK"},
            "ledger_spent_usd": f["ledger_spent_usd"], "cap_usd": f["cap_usd"], "remaining_usd": f["remaining_usd"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["estimate", "estimate-fresh", "estimate-headline", "collect"])
    ap.add_argument("--rule", default="final", choices=["final", "symmetric"])
    ap.add_argument("--scope", default="a")
    ap.add_argument("--cap-usd", type=float, default=0.0)
    ap.add_argument("--confirm")
    a = ap.parse_args()
    if a.cmd == "estimate-headline":
        r = headline_estimate()
        HEADLINE_OUT.write_text(json.dumps(r, indent=1) + "\n")
        for k, v in r["arms"].items():
            print(f"  {k:32s} answers ${v['answers']:6.2f} + Opus judge ${v['opus_judge']:6.2f} = ${v['typical']:6.2f}"
                  f"  high ${v['high']:6.2f}  worst ${v['worst']:7.2f}")
        t = r["total"]
        print(f"  total typical ${t['typical']:.2f}  high ${t['high']:.2f}  worst ${t['worst']:.2f};"
              f" always-Sonnet with reuse ${r['always_sonnet_if_reusing_routed_sonnet_answers']['typical']:.2f}")
        print(f"ledger ${r['ledger_spent_usd']:.2f} / cap ${r['cap_usd']:.2f}, remaining ${r['remaining_usd']:.2f}")
        return
    if a.cmd == "estimate-fresh":
        r = fresh_estimate()
        FRESH_OUT.write_text(json.dumps(r, indent=1) + "\n")
        print(f"{r['config']} on heldout_v2 {r['heldout_v2_n']}  (ESTIMATE, not run)")
        for t in r["table"]:
            print(f"  {t['answers']:30s} judge {t['judging']:13s} answers ${t['answer_usd']:6.2f} + judge "
                  f"${t['judge_usd']:6.2f} = ${t['typical_usd']:6.2f} (high ${t['high_usd']:6.2f})  "
                  f"fits: {'yes' if t['fits_guard'] else ('high' if t['fits_high'] else ('typical only' if t['fits_typical'] else 'NO'))}")
        print(f"ledger ${r['ledger_spent_usd']:.2f} / cap ${r['cap_usd']:.2f}, remaining ${r['remaining_usd']:.2f}")
        return
    if a.cmd == "estimate":
        r = estimate(a.rule)
        OUT.write_text(json.dumps(r, indent=1) + "\n")
        for k in ("a", "b"):
            print(f"({k}) typical ${r[k]['typical']:.2f}  high ${r[k]['high']:.2f}  worst ${r[k]['worst']:.2f}")
            for n, v in r[k]["rows"].items():
                print(f"    {n:45s} " + "  ".join(f"{x} {v[x]:.2f}" for x in v if isinstance(v[x], float)))
        print(f"ledger ${r['ledger']:.2f} / cap ${r['cap']:.2f}")
    else:
        collect(a.confirm, a.scope, a.cap_usd)


if __name__ == "__main__":
    main()
