"""Router v3, step 1-2: the local Decider (strands-decider-2B on Luca's Mac, $0) as a JUDGE of the 150 dev answers.

    uv run python -m routing_demo.routers.v3.ds_v3_judge rubric                  # write + hash data/judge_rubric.v3.json (frozen, before scoring)
    uv run python -m routing_demo.routers.v3.ds_v3_judge bundle --dest DIR       # items.jsonl (one state per request) + rubric + run_judge.py
    uv run python -m routing_demo.routers.v3.ds_v3_judge ingest --results FILE   # -> data/<ds>/dev150_<ds>/judge_v3.json
    uv run python -m routing_demo.routers.v3.ds_v3_judge audit                   # judge vs ground truth, per dataset -> data/summary/judge_audit_v3.*

The judge never sees the gold answer: it reads the task and the answer(s) only. Ground truth (exact gold / unit tests,
which all nine datasets have) is used afterwards to audit it and, for routing, overrides it (ROUTER-V3.md).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from routing_demo import paths
from routing_demo.routers.v2 import ds_v2 as V

DATA = V.DATA
RUBRIC = DATA / "judge_rubric.v3.json"
ARMS = ("luna", "sonnet", "opus")
PAIRS = (("luna", "opus"), ("luna", "sonnet"))
P_HEAD, P_TAIL, A_HEAD, A_TAIL = 2500, 3500, 1000, 2500

LEVELS = {
    "correctness": ("Is the assistant's final answer correct for the task?",
                    ["wrong", "mostly wrong", "partly correct", "mostly correct", "fully correct"]),
    "completeness": ("Does the answer address every part of the task, including all requested items and constraints?",
                     ["addresses almost nothing", "misses most parts", "misses some parts", "misses a minor detail",
                      "addresses every part"]),
    "relevancy": ("Is the answer on-topic and responsive to exactly what the task asked?",
                  ["off-topic", "mostly off-topic", "partly relevant", "mostly relevant", "fully relevant"]),
    "recall": ("Does the answer contain the key information or facts the task needs?",
               ["none of the key information", "little of it", "about half of it", "most of it", "all of it"]),
    "hallucination": ("How free is the answer of invented, unsupported or false claims?",
                      ["mostly invented or false", "several unsupported claims", "some unsupported claims",
                       "one minor unsupported claim", "no unsupported or false claims"]),
}
PAIR_Q = ("Compare the two answers to the same task. Which answer is better (more correct and complete, without "
          "invented claims), and by how much?")
PAIR_OPTS = {"first_much_better": "The first answer is clearly better: it is correct where the second is wrong, or far more complete.",
             "first_better": "The first answer is somewhat better.",
             "tie": "Both answers are about equally good, or equally bad.",
             "second_better": "The second answer is somewhat better.",
             "second_much_better": "The second answer is clearly better: it is correct where the first is wrong, or far more complete."}


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def rubric():
    if RUBRIC.exists():
        raise SystemExit(f"refused: {RUBRIC.name} exists (frozen)")
    point = {k: {"type": "score", "instructions": q, "criteria": lv} for k, (q, lv) in LEVELS.items()}
    pair = {"pairwise": {"type": "choice", "instructions": PAIR_Q, "criteria": PAIR_OPTS}}
    body = {"pointwise_questions": point, "pairwise_questions": pair,
            "state_format": {"pointwise": "TASK:\n<prompt>\n\nASSISTANT ANSWER:\n<answer>",
                             "pairwise": "TASK:\n<prompt>\n\nFIRST ANSWER:\n<a>\n\nSECOND ANSWER:\n<b>",
                             "prompt_cut_chars": [P_HEAD, P_TAIL], "answer_cut_chars": [A_HEAD, A_TAIL],
                             "pair_order": "first/second swapped when sha256(item_id|pair) is odd (position-bias control)",
                             "gold_shown": False},
            "pairs": [list(p) for p in PAIRS],
            "score_readout": "expected level index 0..4 (Decider score answer), normalised to 0..1 by /4",
            "judge_model": "StrandsAgents/strands-decider-2B (local, Luca's Mac, MPS), endpoint /v1/systemone"}
    out = {"_label": "FROZEN router v3 judge rubric, written before any judge score. Do not edit.",
           "rubric": body, "rubric_sha256": hashlib.sha256(canon(body).encode()).hexdigest()}
    RUBRIC.write_text(json.dumps(out, indent=1) + "\n")
    print(out["rubric_sha256"])


def load_rubric():
    r = json.loads(RUBRIC.read_text())
    if hashlib.sha256(canon(r["rubric"]).encode()).hexdigest() != r["rubric_sha256"]:
        raise SystemExit("rubric edited")
    return r


def cut(t, h, tl):
    t = t or ""
    return t if len(t) <= h + tl else t[:h] + "\n[...]\n" + t[-tl:]


def swapped(i, pair):
    return int(hashlib.sha256(f"{i}|{pair[0]}-{pair[1]}".encode()).hexdigest(), 16) % 2 == 1


def bundle(dest):
    r = load_rubric()
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    with (dest / "items.jsonl").open("w") as f:
        for ds in V.DS:
            s = V.dev_set(ds)
            rows = {x["id"]: x for x in V.rows(s)}
            ans = {a: V.load(V.arm_path(ds, s, a)) for a in ARMS}
            for i, row in rows.items():
                p = cut(row["prompt"], P_HEAD, P_TAIL)
                for a in ARMS:
                    st = f"TASK:\n{p}\n\nASSISTANT ANSWER:\n{cut(ans[a][i]['text'], A_HEAD, A_TAIL)}"
                    f.write(json.dumps({"key": f"{ds}|{i}|point|{a}", "kind": "pointwise", "state": st}) + "\n")
                    n += 1
                for pair in PAIRS:
                    x, y = (pair[1], pair[0]) if swapped(i, pair) else pair
                    st = (f"TASK:\n{p}\n\nFIRST ANSWER:\n{cut(ans[x][i]['text'], A_HEAD, A_TAIL)}\n\n"
                          f"SECOND ANSWER:\n{cut(ans[y][i]['text'], A_HEAD, A_TAIL)}")
                    f.write(json.dumps({"key": f"{ds}|{i}|pair|{pair[0]}-{pair[1]}|{x}-{y}", "kind": "pairwise",
                                        "state": st}) + "\n")
                    n += 1
    (dest / "rubric.json").write_text(json.dumps(r, indent=1) + "\n")
    shutil.copy(paths.DECIDER_BUNDLE_DIR / "run_judge.py", dest / "run_judge.py")
    print(f"{n} requests -> {dest}")


def ingest(path):
    r = load_rubric()
    res = json.loads(Path(path).read_text())
    by = {}
    for k, v in res.items():
        if v.get("rubric_sha256") != r["rubric_sha256"]:
            raise SystemExit(f"{k}: not scored with the frozen rubric")
        ds, i, kind, *rest = k.split("|")
        e = by.setdefault(ds, {}).setdefault(i, {"point": {}, "pair": {}, "latency_ms": 0.0})
        e["latency_ms"] += v["latency_ms"]
        if kind == "point":
            e["point"][rest[0]] = {q: v["answers"][q]["score"] / 4 for q in LEVELS}
        else:
            pair, order = rest
            first, second = order.split("-")
            pr = v["answers"]["pairwise"]["probabilities"]
            # signed margin in favour of the CHEAP model (pair[0]): +2 much better ... -2 much worse
            w = {"first_much_better": 2, "first_better": 1, "tie": 0, "second_better": -1, "second_much_better": -2}
            exp = sum(w[o] * p for o, p in pr.items())
            choice = v["answers"]["pairwise"]["choice"]
            sign = 1 if first == pair.split("-")[0] else -1
            e["pair"][pair] = {"cheap_margin": sign * exp, "cheap_verdict": sign * w[choice],
                               "order": order, "probs": pr}
    for ds, d in by.items():
        p = V.arm_path(ds, V.dev_set(ds), "judge_v3")
        V.save(p, d)
        print(ds, len(d))


def auc(pos, neg):
    if not pos or not neg:
        return None
    s = 0.0
    for x in pos:
        for y in neg:
            s += 1 if x > y else 0.5 if x == y else 0
    return s / (len(pos) * len(neg))


def audit():
    out, lines = {}, []
    for ds in V.DS:
        s = V.dev_set(ds)
        j = V.load(V.arm_path(ds, s, "judge_v3"))
        ans = {a: V.load(V.arm_path(ds, s, a)) for a in ARMS}
        ids = V.scorable(ds, s, j)
        res = {"n_items": len(ids)}
        for q in LEVELS:
            pos = [j[i]["point"][a][q] for i in ids for a in ARMS if ans[a][i]["pass"]]
            neg = [j[i]["point"][a][q] for i in ids for a in ARMS if not ans[a][i]["pass"]]
            res[f"auc_{q}"] = auc(pos, neg)
        qual = lambda i, a: sum(j[i]["point"][a].values()) / len(LEVELS)  # noqa: E731
        pos = [qual(i, a) for i in ids for a in ARMS if ans[a][i]["pass"]]
        neg = [qual(i, a) for i in ids for a in ARMS if not ans[a][i]["pass"]]
        res["auc_mean5"] = auc(pos, neg)
        # binary agreement at correctness >= 0.5 (level 'partly correct' or better)
        agree = [(j[i]["point"][a]["correctness"] >= 0.5) == bool(ans[a][i]["pass"]) for i in ids for a in ARMS]
        res["pointwise_agreement"] = sum(agree) / len(agree)
        res["gold_pass_rate"] = sum(bool(ans[a][i]["pass"]) for i in ids for a in ARMS) / len(agree)
        for pair in ("luna-opus", "luna-sonnet"):
            c, e = pair.split("-")
            dec = [i for i in ids if bool(ans[c][i]["pass"]) != bool(ans[e][i]["pass"])]
            hit = [(j[i]["pair"][pair]["cheap_margin"] > 0) == bool(ans[c][i]["pass"]) for i in dec]
            ties = [i for i in ids if i not in dec]
            res[f"pair_{pair}"] = {"decisive_n": len(dec), "winner_agreement": (sum(hit) / len(hit)) if hit else None,
                                   "mean_abs_margin_on_gold_ties": (sum(abs(j[i]["pair"][pair]["cheap_margin"]) for i in ties) / len(ties)) if ties else None}
        res["flag_poor"] = bool((res["auc_correctness"] is not None and res["auc_correctness"] < 0.65) or
                                any((res[f"pair_{p}"]["winner_agreement"] or 1) < 0.6 and res[f"pair_{p}"]["decisive_n"] >= 10
                                    for p in ("luna-opus", "luna-sonnet")))
        res["judge_latency_ms_mean_per_item"] = sum(j[i]["latency_ms"] for i in ids) / len(ids)
        out[ds] = res
    V.save(DATA / "summary" / "judge_audit_v3.json", out)
    L = lines.append
    L("| dataset | n | gold pass (all 3 arms) | AUC correctness | AUC mean of 5 | pointwise agreement | Luna-vs-Opus winner agreement (decisive n) | Luna-vs-Sonnet winner agreement (decisive n) | flag |")
    L("|---|---|---|---|---|---|---|---|---|")
    fm = lambda x: "n/a" if x is None else f"{x:.2f}"  # noqa: E731
    for ds, r in out.items():
        po, ps = r["pair_luna-opus"], r["pair_luna-sonnet"]
        L(f"| {V.LABEL[ds]} | {r['n_items']} | {100*r['gold_pass_rate']:.0f}% | {fm(r['auc_correctness'])} | {fm(r['auc_mean5'])} | "
          f"{100*r['pointwise_agreement']:.0f}% | {fm(po['winner_agreement'])} ({po['decisive_n']}) | "
          f"{fm(ps['winner_agreement'])} ({ps['decisive_n']}) | {'POOR' if r['flag_poor'] else ''} |")
    (DATA / "summary" / "judge_audit_v3.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["rubric", "bundle", "ingest", "audit"])
    ap.add_argument("--dest")
    ap.add_argument("--results")
    a = ap.parse_args()
    {"rubric": rubric, "audit": audit}.get(a.cmd, lambda: None)() if a.cmd in ("rubric", "audit") else \
        (bundle(a.dest) if a.cmd == "bundle" else ingest(a.results))


if __name__ == "__main__":
    main()
