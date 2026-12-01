"""Router v2 dev sets: 150 dev items per dataset (Luca 16 Nov 2026: bigger dev set, "All datasets, cap to 250$").

    uv run --group data python data/build_dev150.py [--only <ds>]

No model is called; $0. Written before any v2 dev answer exists (ROUTER-V2.md section 2).

Rule, per dataset (seed SEED2, fixed before any v2 result):
  * the existing 40 v1 dev items are kept unchanged (same ids, so their v1 always-arm answers are reused);
  * 110 new items are drawn from the dataset's NON-held-out pool (the training / validation split where one exists),
    excluding every held-out item and every v1 dev item by source id AND by normalized prompt text (and by passage /
    message text where the dataset has one);
  * new items are stratified so the 150 follow the held-out stratum mix (largest remainder), seeded shuffle per stratum;
  * zero overlap with held-out is CHECKED (source id, normalized prompt, extra keys) and written to the manifest.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ds_build_util as u  # noqa: E402
from build_ifeval import allocate  # noqa: E402

HERE = u.HERE
SEED2 = 20261117
N = 150
DATASETS = ("arc", "squad", "ifeval", "bcb", "mmlupro", "bbh", "drop", "clinc", "banking77")
PREFIX = {"arc": "darc2", "squad": "dsq2", "ifeval": "dife2", "bcb": "dbcb2", "mmlupro": "dmmp2", "bbh": "dbbh2",
          "drop": "ddrop2", "clinc": "dclinc2", "banking77": "dbank2"}


def jl(name):
    return u.read_jsonl(HERE / name)


def wsnorm(t):
    return " ".join(t.lower().split())


def pool_arc():
    import build_arc as b
    out = []
    for sub in b.SUBSETS:
        for split, rec in b.load_pool(sub, b.DEV_SPLITS):
            out.append(b.make_row("dev", sub, 0, split, rec))
    return out, "train+validation (ARC-Easy, ARC-Challenge)", {}


def pool_squad():
    import build_squad as b
    recs = b.load(b.DEV_SPLIT)
    out = [{**b.make_row("dev", b.stratum(r), 0, b.DEV_SPLIT, r), "_passage": r["context"]} for r in recs]
    return out, "train", {"passage": "_passage"}


def pool_ifeval():
    import build_ifeval as b
    return [b.make_row("dev", 0, r) for r in b.load()], "train (IFEval has one 541-item split; carved from the non-held-out remainder)", {}


def pool_bcb():
    import build_bigcodebench as b
    full = b.load("full_v0.1.4.parquet")
    hard = {r["task_id"] for r in b.load("hard_v0.1.4.parquet")}
    return [b.make_row("dev", "hard" if r["task_id"] in hard else "other", 0, r) for r in full], \
        "v0.1.4 (one split; carved from the non-held-out remainder)", {}


def pool_mmlupro():
    import build_mmlu_pro as b
    out = [b.make_row("dev", 0, "validation", r) for r in b.load("validation")]
    out += [b.make_row("dev", 0, "test", r) for r in b.load("test")]
    return out, "validation (70, all used first) then test minus held-out (MMLU-Pro validation is only 70 items)", \
        {"_prefer_split": "validation"}


def pool_bbh():
    import build_bbh as b
    out = []
    for t, exs in b.load().items():
        for i, e in enumerate(exs):
            import re
            if re.fullmatch(b.fmt(t)[1], e["target"]):
                out.append(b.make_row("dev", 0, t, i, e))
    return out, "bbh (one split; carved from the non-held-out remainder)", {}


def pool_drop():
    import build_drop as b
    train = b.load("train")
    out = []
    for sid, p, q in b.pick(train, "dev2"):
        out.append({**b.make_row("dev", 0, "train", sid, p, q), "_passage": p})
    return out, "train (one question per passage)", {"passage": "_passage"}


def _pool_intents(name):
    import build_intents as b
    c = b.CFG[name]
    split = c["dev_split"]
    rows, names = b.load(name, split)
    out = []
    for r in rows:
        out.append({"id": "", "slice": name, "set": "dev", "split": "train", "subset": b.stratum(name, r["label"]),
                    "prompt": b.format_prompt(name, r["text"], names), "expected": r["label"],
                    "label": r["label"], "source": name, "source_split": split,
                    "source_id": f"{split}:{r['idx']}", "origin": c["dataset"],
                    "cluster": f"{name}:{split}:{r['idx']}", "rubric": None, "metric": b.METRIC,
                    "domain": r["label"], "difficulty": name, "license": c["license"], "_passage": r["text"]})
    return out, split, {"passage": "_passage"}


POOLS = {"arc": pool_arc, "squad": pool_squad, "ifeval": pool_ifeval, "bcb": pool_bcb, "mmlupro": pool_mmlupro,
         "bbh": pool_bbh, "drop": pool_drop, "clinc": lambda: _pool_intents("clinc"),
         "banking77": lambda: _pool_intents("banking77")}


def pnorm(name, t):
    return wsnorm(t) if name == "bbh" else u.norm(t)


def build(name):
    dev40, held = jl(f"dev_{name}.jsonl"), jl(f"heldout_{name}.jsonl")
    pool, src_desc, extra = POOLS[name]()
    held_sid = {r["source_id"] for r in held}
    held_txt = {pnorm(name, r["prompt"]) for r in held}
    dev_sid = {r["source_id"] for r in dev40}
    dev_txt = {pnorm(name, r["prompt"]) for r in dev40}
    pkey = extra.get("passage")
    held_pass, dev_pass = set(), set()
    if pkey:
        # passage / message text of held-out + v1 dev (rebuilt from the same pool definitions where needed)
        if name in ("clinc", "banking77"):
            held_pass = {u.norm(r["prompt"].split("Message: ", 1)[1].split("\n\nAnswer with", 1)[0]) for r in held}
            dev_pass = {u.norm(r["prompt"].split("Message: ", 1)[1].split("\n\nAnswer with", 1)[0]) for r in dev40}
        else:
            def passage(r):
                if name == "squad":
                    return u.norm(r["prompt"].split("Question:")[0])
                return u.norm(r["prompt"].split("Question:")[0])
            held_pass, dev_pass = {passage(r) for r in held}, {passage(r) for r in dev40}

    def ok(r):
        if r["source_id"] in held_sid or r["source_id"] in dev_sid:
            return False
        t = pnorm(name, r["prompt"])
        if t in held_txt or t in dev_txt:
            return False
        if pkey:
            if name in ("clinc", "banking77"):
                pt = u.norm(r[pkey])
            else:
                pt = u.norm(r["prompt"].split("Question:")[0])
            if pt in held_pass or pt in dev_pass:
                return False
        return True

    cand = [r for r in pool if ok(r)]
    # one item per passage / per normalized prompt inside the new draw
    seen, uniq = set(), []
    for r in sorted(cand, key=lambda r: r["source_id"]):
        k = u.norm(r["prompt"].split("Question:")[0]) if pkey and name in ("squad", "drop") else pnorm(name, r["prompt"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    cand = uniq
    target = allocate(dict(Counter(r["subset"] for r in held)), N)
    have = Counter(r["subset"] for r in dev40)
    need = {g: max(0, target[g] - have.get(g, 0)) for g in target}
    avail = Counter(r["subset"] for r in cand)
    capped = {g: need[g] - avail.get(g, 0) for g in need if need[g] > avail.get(g, 0)}
    need = {g: min(need[g], avail.get(g, 0)) for g in need}
    gap = (N - len(dev40)) - sum(need.values())
    order = sorted(target, key=lambda g: (-target[g], g))
    k = 0
    while gap != 0:  # deterministic: biggest held-out strata first
        g = order[k % len(order)]
        if gap > 0 and need[g] < avail.get(g, 0):
            need[g] += 1
            gap -= 1
        elif need[g] > 0:
            need[g] -= 1
            gap += 1
        k += 1
        if k > 100000:
            raise SystemExit(f"{name}: cannot fill {N}")
    new = []
    for g in sorted(need):
        p = [r for r in cand if r["subset"] == g]
        if extra.get("_prefer_split"):
            pref = [r for r in p if r["source_split"] == extra["_prefer_split"]]
            rest = [r for r in p if r["source_split"] != extra["_prefer_split"]]
            pick = u.seeded_sample(pref, min(len(pref), need[g]), SEED2, f"dev150:{name}:{g}:pref",
                                   key=lambda r: r["source_id"])
            pick += u.seeded_sample(rest, need[g] - len(pick), SEED2, f"dev150:{name}:{g}",
                                    key=lambda r: r["source_id"])
        else:
            pick = u.seeded_sample(p, need[g], SEED2, f"dev150:{name}:{g}", key=lambda r: r["source_id"])
        new += pick
    new.sort(key=lambda r: (r["subset"], r["source_id"]))
    rows = list(dev40)
    for n, r in enumerate(new, 41):
        r = {k: v for k, v in r.items() if not k.startswith("_")}
        r["id"] = f"{PREFIX[name]}-{n:04d}"
        r["set"] = "dev"
        r["v2_added"] = True
        rows.append(r)
    if len(rows) != N:
        raise SystemExit(f"{name}: built {len(rows)} != {N}")
    ov = {
        "source_id_overlap_with_heldout": len({r["source_id"] for r in rows} & held_sid),
        "prompt_norm_overlap_with_heldout": len({pnorm(name, r["prompt"]) for r in rows} & held_txt),
        "id_dupes": len(rows) - len({r["id"] for r in rows}),
        "source_id_dupes": len(rows) - len({r["source_id"] for r in rows}),
        "prompt_norm_dupes": len(rows) - len({pnorm(name, r["prompt"]) for r in rows}),
        "heldout_id_overlap": len({r["id"] for r in rows} & {r["id"] for r in held}),
    }
    if pkey:
        if name in ("clinc", "banking77"):
            ptxt = {u.norm(r["prompt"].split("Message: ", 1)[1].split("\n\nAnswer with", 1)[0]) for r in rows}
        else:
            ptxt = {u.norm(r["prompt"].split("Question:")[0]) for r in rows}
        ov["passage_or_message_overlap_with_heldout"] = len(ptxt & held_pass)
    if any(ov.values()):
        raise SystemExit(f"{name}: overlap check failed {ov}")
    return rows, {"n": len(rows), "kept_v1_dev": len(dev40), "added": len(new), "new_source": src_desc,
                  "new_source_splits": dict(Counter(r["source_split"] for r in new)),
                  "by_subset": dict(sorted(Counter(r["subset"] for r in rows).items())),
                  "heldout_by_subset": dict(sorted(Counter(r["subset"] for r in held).items())),
                  "overlap_check": ov, "strata_short_of_target": capped, "heldout_sha256": u.sha_file(HERE / f"heldout_{name}.jsonl")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    manp = HERE / "dev150.manifest.json"
    man = json.loads(manp.read_text()) if manp.exists() else {"seed": SEED2, "n": N, "datasets": {}}
    for name in a.only or DATASETS:
        rows, info = build(name)
        out = HERE / f"dev150_{name}.jsonl"
        u.write_jsonl(out, rows)
        info.update({"sha256": u.sha_file(out), "ids_sha256": u.ids_sha(rows)})
        man["datasets"][name] = info
        print(name, json.dumps({k: info[k] for k in ("n", "added", "new_source_splits", "overlap_check")}))
    manp.write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
