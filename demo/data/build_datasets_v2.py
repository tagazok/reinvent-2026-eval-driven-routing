"""Datasets v2: six NEW public request types for the "is Sonnet always fine?" check (Luca, 2026-11-03 22:28 Rome:
"Recuperiamo e proviamo altri dataset vari e differenti"). Pre-registration: ../../DATASETS-v2.md.

    uv run --group data python data/build_datasets_v2.py           # download (pinned) + write the sets
    uv run --group data python data/build_datasets_v2.py --check   # rebuild in memory, compare with disk

No model is called; $0. Every source is downloaded at a PINNED revision and checked against a pinned sha256 into
data/.cache/v2/ (gitignored).

Outputs
  data/dev_v2.jsonl            DEV items (committed). Tuning / inspection allowed.
  data/.cache/v2/out/heldout_v3.jsonl
                               HELD-OUT items. SEALED: gitignored, never printed, never opened for tuning. Only its
                               sha256, counts and item ids-hash go into the committed manifest. Rebuild from source.
  data/datasets_v2.manifest.json  sources, sha256s, counts, overlap checks (all must be 0).

Split rule (fixed before any result exists, seed SEED below):
  * Where the dataset has official splits, dev comes from TRAIN and held-out from the TEST / DEV split
    (BillSum train/test, MATH train/test, MBPP train/test, QuALITY train/dev).
  * Where it has none (MT-Bench-101, JRC-Acquis), whole dialogues / whole documents are assigned to dev or held-out
    by a seeded hash of their id, so no dialogue or document contributes to both.
  * Zero overlap is enforced by source id, by normalized prompt text and by cluster (article / dialogue / document).

Row format = the harness's existing request format (data/dev_calib_v1.jsonl): id, slice, prompt, expected, label,
set, split, source, source_split, source_id, cluster, rubric, domain, difficulty, plus:
  metric    how pass/fail is derived ("exact_match_letter", "math_equiv", "unit_tests", "judge", ...)
  messages  (multi_turn only) the conversation as [{"role": "user"|"assistant", "content": str}, ...]; `prompt` holds
            the same conversation flattened so the current single-turn ask() can run it unchanged.
  tests     (code only) the MBPP assert statements, for the local unit-test scorer (scorers_v2.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys
import urllib.request
import zipfile
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / ".cache" / "v2"
OUT_DEV = HERE / "dev_v2.jsonl"
OUT_HELDOUT = CACHE / "out" / "heldout_v3.jsonl"      # SEALED, gitignored
OUT_MANIFEST = HERE / "datasets_v2.manifest.json"

SEED = 20261103  # date the v2 sets were prepared; fixed before any v2 result exists

HF = "https://huggingface.co/datasets"
GH = "https://raw.githubusercontent.com"
# name -> (url, sha256). Revisions are pinned in the URL.
_BILLSUM = "FiscalNote/billsum/resolve/3d8510441c06a3d9dfb32eb0d7f80151730bcc4f/data"
_MATH = "EleutherAI/hendrycks_math/resolve/21a5633873b6a120296cce3e2df9d5550074f4a3"
_MBPP = "google-research-datasets/mbpp/resolve/4bb6404fdc6cacfda99d4ac4205087b89d32030c/full"
_QUALITY = "nyu-mll/quality/f84977c40dbfef70c9cab48037b7becfc8e45f73/data/v1.0.1"
SOURCES = {
    "billsum_train.parquet": (f"{HF}/{_BILLSUM}/train-00000-of-00001.parquet",
                              "7ca4e515ad7502ef579a055c2d64e6dfa0d64200017c15bca00f323a34cd2ae3"),
    "billsum_test.parquet": (f"{HF}/{_BILLSUM}/test-00000-of-00001.parquet",
                             "2733cb656a2a6fbff0fc012ca50bbf159615ff6451c0adb229884bbd474780b3"),
    "mbpp_train.parquet": (f"{HF}/{_MBPP}/train-00000-of-00001.parquet",
                           "09d125ca31edacb7800be8c67c45abff618faf0214ff551291817d06bdb914ae"),
    "mbpp_test.parquet": (f"{HF}/{_MBPP}/test-00000-of-00001.parquet",
                          "566fd53060ffba5766dace1d1e2f4c38906781526de222b0dfbdbc325b696c77"),
    "quality_train.jsonl": (f"{GH}/{_QUALITY}/QuALITY.v1.0.1.htmlstripped.train",
                            "4011e9952d5395beb8ff7637b963481a400630c1bbe2f40dc0d83f5d59f926ed"),
    "quality_dev.jsonl": (f"{GH}/{_QUALITY}/QuALITY.v1.0.1.htmlstripped.dev",
                          "99852d874994078e4b4112b71ceca4dd35aa3a24ff6d3a35c051be25295b4fef"),
    "mtbench101.jsonl": (f"{GH}/mtbench101/mt-bench-101/bc18b3e2c18c99164e11528f1a79c92083db5953/data/subjective/mtbench101.jsonl",
                         "1a1e433acf7e2ef013b5001b60fd8e48bc3e4202460727e25b2ea8575aae7d80"),
    "jrc_acquis_en-it.txt.zip": ("https://object.pouta.csc.fi/OPUS-JRC-Acquis/v3.0/moses/en-it.txt.zip",
                                 "df3344a55ed00c258c0b654c81fb134179991f2f357b6b078056405a68a096f6"),
}
_MATH_SHA = {
    ("algebra", "train"): "73347f5b55869f21ff094361025dbd12d291e971aa4d72142eacee10438e449f",
    ("algebra", "test"): "0e04a850dac9cfc758eac0c80afd2d0cc65e29ea72f916c8ac1045b12af937f5",
    ("counting_and_probability", "train"): "d37ae017930df41678edee50dcde18c17fb06afaff9eb505c1b95f1002bfcb31",
    ("counting_and_probability", "test"): "c324818949c75a6227c0328a8499d58023cbbf6757cfc1736f5ab24cc8d87966",
    ("geometry", "train"): "9dbf5e5b55499e696e0ba72da9d85d4f0be3acbf7eaa6cb014b0fc78bb63784f",
    ("geometry", "test"): "98720f3a8134ad9784fd8951195245264495df03ffc5c9485a9a54ff5ae2431a",
    ("intermediate_algebra", "train"): "0c87f3798ebdfb915b1f9b6fc13c1a8d064c3cb91631ccbe85b83ed5d71150f6",
    ("intermediate_algebra", "test"): "e859f72486c951c2017da880541ca729940eaa986b0364eb23e238983df9bfeb",
    ("number_theory", "train"): "81c08649149b39811f2d1d7ddf5dfccf6c4c8044a2e169cfb24db09160c941f4",
    ("number_theory", "test"): "ba156c9c9fa2040836ba12135fd964e6e67d6bccd8c469ec4a3ad941f8f6fbe9",
    ("prealgebra", "train"): "765b526fb5c0b8385cb7be2c16bf4f6f28cf71f2bc15c826abfbb5fa7f8616cc",
    ("prealgebra", "test"): "301e5d8ade5c7b5038032532e498bdc9dca799e7f1061a63f2e7d980803240cc",
    ("precalculus", "train"): "28bb1ff95525c8d32521509bef91de76339659f5467a381e6e8deea204538f0e",
    ("precalculus", "test"): "da37474ba3761ae5727af3844a7ba963a735bd6a14c65e6137593669a4fe3b9c",
}
for (_c, _s), _h in _MATH_SHA.items():
    SOURCES[f"math_{_c}_{_s}.parquet"] = (f"{HF}/{_MATH}/{_c}/{_s}-00000-of-00001.parquet", _h)
MATH_TYPES = sorted({c for c, _ in _MATH_SHA})

# Proposed sizes (dev = what we may run now; held-out = sealed, for one final run).
SIZES = {  # slice: (dev, heldout)
    "math_hard": (90, 150),
    "code": (80, 150),
    "long_doc_qa": (60, 115),   # held-out: the official DEV split has 115 articles, one question each
    "multi_turn": (78, 156),
    "summarization": (60, 150),
    "translation": (60, 150),
}

# DRAFT generic per-type rubrics for the PASS/FAIL judge (same text for every candidate model, no model-tuned
# wording). Pending Luca. The sealed held-out was not scored, so these strings are not the pass rule of any
# committed result. Local metrics are scorers_v2. Router v3 does not read them. Manifest key stays
# rubrics_v2_draft. Only the judge-scored types need one.
RUBRICS_V2 = {
    "summarization_bill": "PASS if the answer is a faithful summary of the bill: it states the bill's main purpose and its "
                          "key provisions found in the reference summary, and adds no claim the bill does not support. "
                          "Minor omissions of secondary details are acceptable; a wrong or invented provision is a FAIL.",
    "translation_legal_it": "PASS if the answer is a complete Italian translation of the English legal text that preserves "
                            "its legal meaning (obligations, conditions, references, numbers, dates and defined terms) and "
                            "uses standard EU legal Italian. Wording may differ from the reference. FAIL for any omission, "
                            "addition or meaning change, or if it is not in Italian.",
    "multi_turn": "PASS if the final reply correctly answers the user's LAST message while staying consistent with the "
                  "whole conversation (earlier facts, constraints, corrections and instructions). The reference is one "
                  "acceptable reply, not the only one. FAIL if it ignores or contradicts the earlier context, or is wrong.",
    "math_equiv": "PASS if the answer's final result is mathematically equivalent to the reference answer "
                  "(different but equivalent forms are fine). FAIL otherwise.",
}


# ------------------------------------------------------------------ download / io
def fetch(name: str) -> pathlib.Path:
    url, sha = SOURCES[name]
    p = CACHE / name
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"download {name}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=120) as r:
            p.write_bytes(r.read())
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != sha:
        raise SystemExit(f"sha256 mismatch for {name}: {got} != {sha}")
    return p


def read_parquet(name: str) -> list[dict]:
    import pyarrow.parquet as pq
    return pq.read_table(fetch(name)).to_pylist()


def read_jsonl(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").split("\n") if l.strip()]


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def rng_for(source: str, split: str) -> random.Random:
    return random.Random(f"{SEED}:{source}:{split}")


def hash_bucket(key: str, salt: str) -> float:
    return int(hashlib.sha256(f"{SEED}:{salt}:{key}".encode()).hexdigest()[:12], 16) / 16 ** 12


def allocate(total: int, keys: list[str]) -> dict[str, int]:
    base, rem = divmod(total, len(keys))
    return {k: base + (1 if i < rem else 0) for i, k in enumerate(keys)}


def row(set_name: str, slice_: str, n: int, **kw) -> dict:
    prefix = {"dev": "dv2", "heldout": "ho3"}[set_name]
    short = {"math_hard": "math", "code": "code", "long_doc_qa": "qual", "multi_turn": "mt",
             "summarization": "sum", "translation": "tr"}[slice_]
    r = {"id": f"{prefix}-{short}-{n:04d}", "slice": slice_, "set": set_name,
         "split": "train" if set_name == "dev" else "test"}
    r.update(kw)
    return r


# ------------------------------------------------------------------ builders
def last_boxed(s: str) -> str | None:
    i = s.rfind("\\boxed")
    if i < 0:
        i = s.rfind("\\fbox")
        if i < 0:
            return None
    j = s.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(s)):
        depth += {"{": 1, "}": -1}.get(s[k], 0)
        if depth == 0:
            return s[j + 1:k]
    return None


def build_math(set_name: str, n: int) -> list[dict]:
    """MATH (Hendrycks), Level 5 only, equal per subject. Reference = last \\boxed{} of the official solution."""
    split = "train" if set_name == "dev" else "test"
    rng = rng_for("math", split)
    per = allocate(n, MATH_TYPES)
    out = []
    for t in MATH_TYPES:
        pool = []
        for i, r in enumerate(read_parquet(f"math_{t}_{split}.parquet")):
            ans = last_boxed(r["solution"])
            if r["level"] == "Level 5" and ans and "[asy]" not in r["problem"]:
                pool.append((i, r, ans))
        for i, r, ans in sorted(rng.sample(pool, per[t]), key=lambda x: x[0]):
            out.append(dict(prompt=r["problem"], expected=ans, label=t, source="hendrycks_math",
                            source_split=split, source_id=f"{t}:{split}:{i}", cluster=f"math:{t}:{split}:{i}",
                            rubric="math_equiv", metric="math_equiv", domain="math", difficulty="hard"))
    return [row(set_name, "math_hard", k + 1, **x) for k, x in enumerate(out)]


def build_code(set_name: str, n: int) -> list[dict]:
    """MBPP (full). Standard MBPP prompt: task text + the three asserts. Pass = all asserts pass (local, $0)."""
    split = "train" if set_name == "dev" else "test"
    rng = rng_for("mbpp", split)
    rows = read_parquet(f"mbpp_{split}.parquet")
    pick = sorted(rng.sample(rows, n), key=lambda r: int(r["task_id"]))
    out = []
    for k, r in enumerate(pick):
        tests = list(r["test_list"])
        prompt = (f"{r['text'].strip()}\nWrite it in Python. Your code should pass these tests:\n\n" + "\n".join(tests)
                  + "\n\nReturn only the code in one ```python block.")
        out.append(row(set_name, "code", k + 1, prompt=prompt, expected=r["code"], label="mbpp", tests=tests,
                       test_setup_code=r.get("test_setup_code") or "", source="mbpp", source_split=split,
                       source_id=f"{split}:{r['task_id']}", cluster=f"mbpp:{r['task_id']}", rubric=None,
                       metric="unit_tests", domain="code", difficulty="medium"))
    return out


def build_quality(set_name: str, n: int) -> list[dict]:
    """QuALITY: whole article (~5k tokens) in context, 4-option question. One question per article, half from the
    'hard' subset. Dev from TRAIN, held-out from the official DEV split (test labels are not public)."""
    split = "train" if set_name == "dev" else "dev"
    rng = rng_for("quality", split)
    arts = {}
    for line in read_jsonl(fetch(f"quality_{split}.jsonl")):
        for q in line["questions"]:
            arts.setdefault(line["article_id"], (line, []))[1].append(q)
    ids = sorted(arts)
    rng.shuffle(ids)
    out, want_hard = [], n // 2
    nh = ne = 0
    for aid in ids:
        if len(out) == n:
            break
        line, qs = arts[aid]
        hard = [q for q in qs if q.get("difficult") == 1]
        easy = [q for q in qs if q.get("difficult") != 1]
        take_hard = nh < want_hard and hard
        if not take_hard and ne >= n - want_hard:
            if not hard:
                continue
            take_hard = True
        pool = hard if take_hard else (easy or hard)
        q = rng.choice(sorted(pool, key=lambda q: q["question_unique_id"]))
        nh += q.get("difficult") == 1
        ne += q.get("difficult") != 1
        opts = "\n".join(f"{'ABCD'[i]}. {o}" for i, o in enumerate(q["options"]))
        article = re.sub(r"\n{3,}", "\n\n", line["article"]).strip()
        prompt = (f"Read the document and answer the multiple-choice question.\n\n<document title=\"{line['title']}\">\n"
                  f"{article}\n</document>\n\nQuestion: {q['question'].strip()}\n{opts}\n\n"
                  "End with one line: 'Final answer: <letter>'.")
        out.append(row(set_name, "long_doc_qa", len(out) + 1, prompt=prompt, expected="ABCD"[q["gold_label"] - 1],
                       label="hard" if q.get("difficult") == 1 else "easy", source="quality", source_split=split,
                       source_id=q["question_unique_id"], cluster=f"quality:{aid}", rubric=None,
                       metric="exact_match_letter", domain="fiction_nonfiction",
                       difficulty="hard" if q.get("difficult") == 1 else "medium",
                       article_license=line.get("license", "")[:200]))
    return out


def mtb_flatten(msgs: list[dict]) -> str:
    lines = ["Continue this conversation. Earlier turns:"]
    for m in msgs[:-1]:
        lines.append(f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}")
    lines.append(f"\nReply as the assistant to the user's latest message:\nUser: {msgs[-1]['content']}")
    return "\n".join(lines)


def build_mtbench101(set_name: str, n: int) -> list[dict]:
    """MT-Bench-101: the dialogue's earlier turns are given (golden context); the model answers the LAST user turn.
    No official split: dialogues go to dev / held-out by a seeded hash of their id (40% / 60% of the pool),
    then sampled equally per task (13 tasks)."""
    rows = read_jsonl(fetch("mtbench101.jsonl"))
    want_dev = set_name == "dev"
    pool = defaultdict(list)
    for r in rows:
        if len(r["history"]) < 2:
            continue
        in_dev = hash_bucket(f"{r['task']}:{r['id']}", "mtbench101") < 0.4
        if in_dev == want_dev:
            pool[r["task"]].append(r)
    tasks = sorted(pool)
    per = allocate(n, tasks)
    rng = rng_for("mtbench101", set_name)
    out = []
    for t in tasks:
        for r in sorted(rng.sample(pool[t], per[t]), key=lambda r: r["id"]):
            msgs = []
            for turn in r["history"]:
                msgs += [{"role": "user", "content": turn["user"]}, {"role": "assistant", "content": turn["bot"]}]
            ref = msgs.pop()["content"]
            out.append(row(set_name, "multi_turn", len(out) + 1, prompt=mtb_flatten(msgs), messages=msgs,
                           expected=ref, label=t, source="mtbench101", source_split="none",
                           source_id=f"{t}:{r['id']}", cluster=f"mtbench101:{t}:{r['id']}", rubric="multi_turn",
                           metric="judge", domain="general", difficulty="medium", n_turns=len(r["history"])))
    return out


BILL_MIN, BILL_MAX = 3000, 12000   # characters of bill text: real bills, bounded cost


def build_billsum(set_name: str, n: int) -> list[dict]:
    split = "train" if set_name == "dev" else "test"
    rng = rng_for("billsum", split)
    rows = read_parquet(f"billsum_{split}.parquet")
    pool = [(i, r) for i, r in enumerate(rows) if BILL_MIN <= len(r["text"]) <= BILL_MAX]
    out = []
    for k, (i, r) in enumerate(sorted(rng.sample(pool, n), key=lambda x: x[0])):
        prompt = ("Summarize this US congressional bill in one paragraph for a non-lawyer: its purpose and its key "
                  f"provisions.\n\n<bill title=\"{r['title'].strip()}\">\n{r['text'].strip()}\n</bill>")
        out.append(row(set_name, "summarization", k + 1, prompt=prompt, expected=r["summary"].strip(), label="bill",
                       source="billsum", source_split=split, source_id=f"{split}:{i}", cluster=f"billsum:{split}:{i}",
                       rubric="summarization_bill", metric="judge+rougeL", domain="legal_us", difficulty="medium"))
    return out


_JRC_DOC = re.compile(r'fromDoc="en/(\d{4})/(jrc[^"]+)-en\.xml\.gz"')


def jrc_docs() -> dict[str, list[tuple[str, str]]]:
    """Map each JRC-Acquis document (CELEX-based file id) to its 1:1-aligned (en, it) sentence pairs, in order.
    The Moses files have one line per <link> of the XML, in document order."""
    z = zipfile.ZipFile(fetch("jrc_acquis_en-it.txt.zip"))
    en = z.read("JRC-Acquis.en-it.en").decode("utf-8").split("\n")
    it = z.read("JRC-Acquis.en-it.it").decode("utf-8").split("\n")
    xml = z.read("JRC-Acquis.en-it.xml").decode("utf-8")
    docs, cur, line = {}, None, 0
    for tok in re.finditer(r'<linkGrp[^>]*>|<link xtargets="([^"]*)"', xml):
        if tok.group(0).startswith("<linkGrp"):
            m = _JRC_DOC.search(tok.group(0))
            cur = f"{m.group(1)}/{m.group(2)}" if m else None
            docs.setdefault(cur, [])
            continue
        src, _, tgt = tok.group(1).partition(";")
        one_to_one = len(src.split()) == 1 and len(tgt.split()) == 1
        docs[cur].append((en[line], it[line]) if one_to_one else None)
        line += 1
    if line != len([x for x in en if x is not None]) - (1 if en and en[-1] == "" else 0):
        raise SystemExit(f"JRC alignment mismatch: {line} links vs {len(en)} lines")
    return docs


def jrc_passage(pairs, start: int, rng) -> tuple[str, str] | None:
    """3-6 consecutive 1:1 sentence pairs, 400-1,200 English characters, prose-like, sane length ratio."""
    k = rng.randint(3, 6)
    seg = pairs[start:start + k]
    if len(seg) < 3 or any(p is None for p in seg):
        return None
    e = " ".join(p[0].strip() for p in seg)
    i = " ".join(p[1].strip() for p in seg)
    if not 400 <= len(e) <= 1200 or not 0.85 <= len(i) / max(1, len(e)) <= 1.45:
        return None
    if sum(c.isalpha() for c in e) / len(e) < 0.7:   # skip tables / number lists
        return None
    return e, i


def build_jrc(set_name: str, n: int) -> list[dict]:
    """JRC-Acquis EN->IT. No official split: documents go to dev / held-out by a seeded hash of the document id
    (50/50), so no document contributes to both. One passage per document, documents from 2000 onwards."""
    docs = jrc_docs()
    want_dev = set_name == "dev"
    ids = sorted(d for d in docs if d and int(d[:4]) >= 2000 and (hash_bucket(d, "jrc") < 0.5) == want_dev)
    # EU boilerplate repeats across documents: refuse any passage containing a sentence that also occurs in a
    # document of the OTHER pool (symmetric, so the result does not depend on build order).
    other = {norm(p[0]) for d, ps in docs.items() if d and (hash_bucket(d, "jrc") < 0.5) != want_dev
             for p in ps if p}
    rng = rng_for("jrc_acquis", set_name)
    rng.shuffle(ids)
    out, seen = [], set()
    for d in ids:
        if len(out) == n:
            break
        pairs = docs[d]
        starts = list(range(2, max(2, len(pairs) - 3)))   # skip the title lines
        rng.shuffle(starts)
        for s in starts[:40]:
            p = jrc_passage(pairs, s, rng)
            if p and norm(p[0]) not in seen and not any(norm(x[0]) in other for x in pairs[s:s + 6] if x
                                                         and x[0].strip() and x[0].strip() in p[0]):
                seen.add(norm(p[0]))
                prompt = ("Translate this EU legal text from English into Italian. Keep the legal meaning, references "
                          f"and numbering exactly; return only the translation.\n\n{p[0]}")
                out.append(row(set_name, "translation", len(out) + 1, prompt=prompt, expected=p[1], label="en-it",
                               source="jrc_acquis", source_split="none", source_id=f"{d}:{s}",
                               cluster=f"jrc:{d}", rubric="translation_legal_it", metric="judge+chrF",
                               domain="legal_eu", difficulty="medium"))
                break
    if len(out) < n:
        raise SystemExit(f"JRC: only {len(out)} passages for {set_name}")
    return out


BUILDERS = {"math_hard": build_math, "code": build_code, "long_doc_qa": build_quality,
            "multi_turn": build_mtbench101, "summarization": build_billsum, "translation": build_jrc}


# ------------------------------------------------------------------ checks + main
def overlap_report(dev: list[dict], held: list[dict]) -> dict:
    f = lambda rows, k: {(r["source"], r[k]) for r in rows}
    t = lambda rows: {norm(r["prompt"]) for r in rows}
    return {"id": len(f(dev, "source_id") & f(held, "source_id")),
            "cluster": len(f(dev, "cluster") & f(held, "cluster")),
            "text": len(t(dev) & t(held)),
            "dev_internal_text_dups": len(dev) - len(t(dev)),
            "heldout_internal_text_dups": len(held) - len(t(held))}


def dump(rows: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n" for r in rows)


def build(slices) -> tuple[list[dict], list[dict], dict]:
    dev, held = [], []
    for s in slices:
        nd, nh = SIZES[s]
        dev += BUILDERS[s]("dev", nd)
        held += BUILDERS[s]("heldout", nh)
    rep = overlap_report(dev, held)
    if any(rep.values()):
        raise SystemExit(f"overlap check failed: {rep}")
    dev_txt, held_txt = dump(dev), dump(held)
    manifest = {
        "seed": SEED, "sizes": {s: {"dev": SIZES[s][0], "heldout": SIZES[s][1]} for s in slices},
        "sources": {k: {"url": u, "sha256": h} for k, (u, h) in sorted(SOURCES.items())},
        "dev": {"file": "data/dev_v2.jsonl", "n": len(dev), "sha256": hashlib.sha256(dev_txt.encode()).hexdigest(),
                "by_slice": dict(Counter(r["slice"] for r in dev))},
        "heldout": {"file": "data/.cache/v2/out/heldout_v3.jsonl (SEALED, gitignored; rebuild with this script)",
                    "n": len(held), "sha256": hashlib.sha256(held_txt.encode()).hexdigest(),
                    "by_slice": dict(Counter(r["slice"] for r in held)),
                    "ids_sha256": hashlib.sha256("\n".join(sorted(f"{r['source']}|{r['source_id']}" for r in held)).encode()).hexdigest()},
        "overlap": rep,
        "rubrics_v2_draft": RUBRICS_V2,
    }
    return dev, held, manifest


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the files on disk")
    ap.add_argument("--only", nargs="*", choices=list(SIZES), help="build only these slices (debug; no write)")
    a = ap.parse_args()
    slices = a.only or list(SIZES)
    dev, held, man = build(slices)
    if a.only:
        print(json.dumps({"dev": man["dev"], "heldout_n": man["heldout"]["n"], "overlap": man["overlap"]}, indent=1))
        return
    man_txt = json.dumps(man, indent=1, ensure_ascii=False) + "\n"
    if a.check:
        ok = (OUT_DEV.read_text(encoding="utf-8") == dump(dev) and OUT_MANIFEST.read_text(encoding="utf-8") == man_txt
              and (not OUT_HELDOUT.exists() or OUT_HELDOUT.read_text(encoding="utf-8") == dump(held)))
        print("check:", "OK (byte-identical)" if ok else "DIFFERENT")
        sys.exit(0 if ok else 1)
    OUT_DEV.write_text(dump(dev), encoding="utf-8")
    OUT_HELDOUT.parent.mkdir(parents=True, exist_ok=True)
    OUT_HELDOUT.write_text(dump(held), encoding="utf-8")
    OUT_MANIFEST.write_text(man_txt, encoding="utf-8")
    # Counts only: held-out content is never printed.
    print(json.dumps({"dev": man["dev"]["by_slice"], "heldout": man["heldout"]["by_slice"], "overlap": man["overlap"]}))


if __name__ == "__main__":
    main()
