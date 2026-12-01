"""Validate the judge against CUAD's expert annotations BEFORE the full benchmark ("validate your judge").

On a stratified sample of ~50 CUAD extraction items from the DEV set (TRAIN split: validating and fixing the
rubric is a tuning step, so it must not touch held-out), we build two candidate answers per item whose
correct verdict is known from the CUAD annotation:
  * PASS candidate: exactly the annotated clause(s) as JSON (or {"clauses": []} for a no-clause excerpt);
  * FAIL candidate: deterministic corruption: the clause dropped, a wrong sentence from the same excerpt
    quoted instead, or (no-clause excerpt) an unrelated sentence claimed as a clause.
The judge (config.json "judge", same rubric "extraction_cuad" as the benchmark) scores each one; we report
agreement with the annotation-derived label, Cohen's kappa, the confusion matrix and a Wilson CI.

  uv run python -m routing_demo.harness.judge_agreement --dry-run          # show the sample and the call count; no calls
  uv run python -m routing_demo.harness.judge_agreement                    # 2 x 50 = 100 judge calls on Bedrock, ~1-2 min
  uv run python -m routing_demo.harness.judge_agreement --from-benchmark   # 0 new calls: re-use cached dev benchmark answers and
                                                      # label them with CUAD token-F1 >= 0.5 (CUAD-style match)
Output: data/judge_agreement.dev_calib_v1.json
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from routing_demo.core import evalsets
from routing_demo.core.models import CONFIG
from routing_demo.core.sizing import wilson_interval

OUT = evalsets.DATA_DIR / "judge_agreement.dev_calib_v1.json"


def sample(rows: list[dict], n: int, seed: int, pos_share: float = 0.7) -> list[dict]:
    """Stratified: ~pos_share positive excerpts, spread over categories, at most one item per contract."""
    rng = random.Random(seed)
    cuad = sorted((r for r in rows if r["source"] == "cuad"), key=lambda r: r["id"])
    out, used = [], set()
    for want_pos, k in [(True, round(n * pos_share)), (False, n - round(n * pos_share))]:
        by_cat = defaultdict(list)
        for r in cuad:
            if r["positive"] == want_pos:
                by_cat[r["label"]].append(r)
        cats = sorted(by_cat)
        rng.shuffle(cats)
        for c in cats:
            rng.shuffle(by_cat[c])
        got = 0
        while got < k and any(by_cat.values()):
            for c in cats:
                while by_cat[c] and got < k:
                    r = by_cat[c].pop()
                    if r["contract"] not in used:
                        used.add(r["contract"])
                        out.append(r)
                        got += 1
                        break
    return out


def excerpt_of(row: dict) -> str:
    return row["prompt"].split('Excerpt:\n"""\n', 1)[1].rsplit('\n"""', 1)[0]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.;:])\s+", text) if len(s.strip()) > 40]


def candidates(row: dict, rng: random.Random) -> list[dict]:
    gold = json.loads(row["expected"])["clauses"]
    sents = [s for s in sentences(excerpt_of(row)) if not any(s in g or g in s for g in gold)]
    good = {"text": json.dumps({"clauses": gold}), "label": True, "kind": "gold"}
    if gold:
        kind = rng.choice(["dropped", "wrong_sentence"]) if sents else "dropped"
        bad = {"clauses": []} if kind == "dropped" else {"clauses": [rng.choice(sents)]}
    else:
        kind = "false_positive"
        bad = {"clauses": [rng.choice(sents) if sents else excerpt_of(row)[:200]]}
    return [good, {"text": json.dumps(bad), "label": False, "kind": kind}]


def token_f1(a: str, b: str) -> float:
    ta, tb = re.findall(r"\w+", a.lower()), re.findall(r"\w+", b.lower())
    if not ta or not tb:
        return float(ta == tb)
    common = sum((Counter(ta) & Counter(tb)).values())
    if common == 0:
        return 0.0
    p, r = common / len(ta), common / len(tb)
    return 2 * p * r / (p + r)


def annotation_label(answer_text: str, gold: list[str], thr: float = 0.5) -> bool:
    """CUAD-style: every gold clause matched by some returned quote with token F1 >= thr; empty gold -> empty answer."""
    m = re.search(r"\{.*\}", answer_text, re.S)
    try:
        got = json.loads(m.group(0))["clauses"] if m else None
    except Exception:
        got = None
    if got is None:
        return False
    if not gold:
        return len(got) == 0
    return all(any(token_f1(q, g) >= thr for q in got) for g in gold)


def kappa(pairs: list[tuple[bool, bool]]) -> float:
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def report(results: list[dict]) -> dict:
    pairs = [(r["label"], r["judge"]) for r in results if r.get("judge") is not None]
    n = len(pairs)
    agree = sum(a == b for a, b in pairs)
    lo, hi = wilson_interval(agree, n)
    cm = Counter((("pass" if a else "fail"), ("pass" if b else "fail")) for a, b in pairs)
    out = {"n": n, "agreement": agree / n, "agreement_ci95": [lo, hi], "kappa": kappa(pairs),
           "confusion_label_vs_judge": {f"{a}->{b}": v for (a, b), v in sorted(cm.items())},
           "by_kind": {k: f"{sum(r['label'] == r['judge'] for r in results if r['kind'] == k)}/"
                          f"{sum(r['kind'] == k for r in results)}" for k in sorted({r['kind'] for r in results})}}
    print(json.dumps(out, indent=2))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--from-benchmark", action="store_true")
    a = ap.parse_args()

    rows = evalsets.load("dev")
    picked = sample(rows, a.n, a.seed)
    if a.from_benchmark:
        bench = json.loads(evalsets.BENCHMARK_OUT["dev"].read_text())
        results = []
        for r in picked:
            for tier in CONFIG.get("eval_tiers", ["small", "large"]):
                v = bench.get(f"{r['id']}:{tier}")
                if v:
                    results.append({"id": r["id"], "tier": tier, "kind": f"model:{tier}", "judge": bool(v["pass"]),
                                    "label": annotation_label(v["text"], json.loads(r["expected"])["clauses"])})
        OUT.write_text(json.dumps({"mode": "from-benchmark", "results": results, "summary": report(results)}, indent=1))
        return
    rng = random.Random(a.seed)
    jobs = [(r, c) for r in picked for c in candidates(r, rng)]
    print(f"{len(picked)} CUAD dev items ({sum(r['positive'] for r in picked)} with a clause, "
          f"{len({r['label'] for r in picked})} categories, {len({r['contract'] for r in picked})} contracts) "
          f"-> {len(jobs)} judge calls")
    from routing_demo.core.models import judge_cost_estimate, require_prices
    require_prices([])  # judge price must be set
    est = sum(judge_cost_estimate(len(r["prompt"]), len(c["text"]), "extraction_cuad", len(r["expected"])) for r, c in jobs)
    worst = sum(judge_cost_estimate(len(r["prompt"]), len(c["text"]), "extraction_cuad", len(r["expected"]),
                                    output_tokens=CONFIG["judge"].get("max_output_tokens", 1200)) for r, c in jobs)
    print(f"estimated judge cost ~${est:.2f} (worst case ${worst:.2f} at the maxTokens cap)")
    if a.dry_run:
        for r, c in jobs[:6]:
            print(r["id"], r["label"], c["kind"], c["text"][:100])
        return
    from routing_demo.core.models import judge
    with ThreadPoolExecutor(6) as pool:
        verdicts = list(pool.map(lambda rc: judge(rc[0]["prompt"], rc[1]["text"], "extraction", rc[0]["expected"],
                                                  "extraction_cuad"), jobs))
    results = [{"id": r["id"], "category": r["label"], "kind": c["kind"], "label": c["label"], "judge": v["pass"],
                "reason": v["reason"]} for (r, c), v in zip(jobs, verdicts)]
    OUT.write_text(json.dumps({"mode": "constructed", "results": results, "summary": report(results)}, indent=1))


if __name__ == "__main__":
    main()
