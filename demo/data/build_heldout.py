"""Build the held-out evaluation set and the dev/calibration set from public labelled datasets.

    uv run --group data python data/build_heldout.py            # defaults below, writes data/*.jsonl
    uv run --group data python data/build_heldout.py --check    # rebuild in memory, fail if files differ
    uv run --group data python data/build_heldout.py --help     # all per-source options
    uv run --group data python data/build_heldout.py --fresh            # FRESH held-out v2 (see below), writes
                                                                        # data/heldout_v2.jsonl + manifest only
    uv run --group data python data/build_heldout.py --fresh --check    # rebuild v2 in memory, compare

No model is called. Every source file is downloaded from Hugging Face at a PINNED commit and checked against a
pinned sha256, so the same command always gives byte-identical output.

Split rule (fixed before any result exists):
  * HELD-OUT (data/heldout_v1.jsonl) is drawn ONLY from each dataset's official TEST split.
  * DEV/CALIBRATION (data/dev_calib_v1.jsonl) is drawn ONLY from the TRAIN splits, in the same source
    proportions as held-out. Router threshold calibration and any tuning use dev only.
  * Zero overlap is enforced and re-checked: by source id, by normalized text, and (CUAD) by contract.
  * data/demo_live_50.jsonl (the 50 hand-written demo requests) is untouched and is neither set.

Slice mapping (= routing tier in config.json "policy"):
  banking77  -> faq           (easy,     small)    intent label as reference
  clinc150   -> out_of_scope  (fallback, large)    only the official out-of-scope ("oos") class
  gsm8k      -> reasoning     (hard,     large)    final numeric answer as reference
  cuad       -> extraction    (medium,   medium)   CUAD clause spans as reference; excerpt-sized prompts
  synthetic  -> extraction    (alternative to cuad: deterministic templates with expected JSON)

FRESH held-out (--fresh, added 2026-11-02): heldout_v1 was evaluated once on 31 Oct 2026 and configurations were
chosen AFTER seeing it, so it is no longer clean. --fresh draws heldout_v2 with a NEW seed (FRESH_SEED) from the same
pinned TEST splits, excluding every item already used:
  * every heldout_v1 item, by source id AND by normalized text (and, for CUAD, any excerpt whose character span
    overlaps a heldout_v1 excerpt of the same contract, so no contract text is shown twice);
  * every dev item (TRAIN splits, so disjoint by construction; re-checked by id and text) and every live50 text.
Same per-source sizes as v1 when enough unused items exist; otherwise the maximum available (reported in the
manifest under "shortfall"). heldout_v1 / dev files are read, never rewritten. Nothing is called.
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
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE / ".cache"
OUT_HELDOUT = HERE / "heldout_v1.jsonl"
OUT_DEV = HERE / "dev_calib_v1.jsonl"
OUT_MANIFEST = HERE / "heldout_v1.manifest.json"
LIVE50 = HERE / "demo_live_50.jsonl"

DEFAULT_SEED = 20261202  # talk date; fixed before any held-out result was produced
# Fresh held-out v2 (--fresh): seed = the date it was prepared (2026-11-02), fixed before any v2 result exists.
FRESH_SEED = 20261102
FRESH_NAME = "heldout_v2"
FRESH_ID_PREFIX = "ho2"

# ------------------------------------------------------------------ pinned sources
SOURCES = {
    "banking77": {
        "repo": "PolyAI/banking77", "revision": "1846984189f2bc0ac51c6fc3a600fa9e1714e0c6",
        "license": "CC-BY-4.0",
        "files": {
            "test": ("data/test-00000-of-00001.parquet", "1f40f777c33f0edfa6c530ff84fe2878db6490838c12d22d036f626948905341"),
            "train": ("data/train-00000-of-00001.parquet", "8dc89b87a188509c42cce5a086e8f7c1ff4a225bdd9ae3f23e6cdfa5806e363a"),
        },
    },
    "clinc150": {
        "repo": "clinc/clinc_oos", "revision": "155b9c710419136e17307b80d0a13e68cd46b4ec", "config": "plus",
        "license": "CC-BY-3.0",
        "files": {
            "test": ("plus/test-00000-of-00001.parquet", "3e60e45b25bf86543aa5df8ba4fcc674114164e6184f0197690648c2908d0102"),
            "train": ("plus/train-00000-of-00001.parquet", "30188119cf9f86fc9db27e1c22442d091cb5cb0913c9496f945fe11e7a02a28f"),
        },
    },
    "gsm8k": {
        "repo": "openai/gsm8k", "revision": "740312add88f781978c0658806c59bc2815b9866", "config": "main",
        "license": "MIT",
        "files": {
            "test": ("main/test-00000-of-00001.parquet", "ee7b8da9e381df27b9e3f7758a159ab2bdaa4dbaa910546cbbc47e0cb44e4f59"),
            "train": ("main/train-00000-of-00001.parquet", "ea82612ea9582142387730c793eb67d3b12849002bc0b7fa6f8efafa7351419d"),
        },
    },
    # cuad-qa on the Hub is a loading script; the Hub's own parquet conversion is pinned instead. It is built
    # from CUAD v1 data.zip (train_separate_questions.json / test.json): the official CUAD train/test split.
    "cuad": {
        "repo": "theatticusproject/cuad-qa", "revision": "d9c4ee0250ae2eb97bdb5b50773ab14ea62d0631",
        "revision_note": "refs/convert/parquet of main@6d9a118fb629814c4384a1e63cfc84f5c01894b3",
        "license": "CC-BY-4.0",
        "files": {
            "test": ("default/test/0000.parquet", "f5ab125d0b96fa942d6e86b782e01feb5155f28a37684cbf7d1e260656c91130"),
            "train": [("default/train/0000.parquet", "0f0b3c241a3efbf7882465ab456d7bab0eae62d8526b3a52d9f36a4a56f42fa7"),
                      ("default/train/0001.parquet", "ec9b141749ae186ff10149530b77afe856264ab6c93db0f44c8e6048249e1305"),
                      ("default/train/0002.parquet", "dd06329e07dcb6202379d624430955ebc9d54ae3fb50af06dcda98d33c42d2be")],
        },
    },
}


def fetch(src: str, path: str, sha: str) -> pathlib.Path:
    s = SOURCES[src]
    dest = CACHE / s["repo"].replace("/", "__") / s["revision"][:12] / path
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/datasets/{s['repo']}/resolve/{s['revision']}/{path}"
        print(f"  downloading {url}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=120) as r:
            dest.write_bytes(r.read())
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    if got != sha:
        raise SystemExit(f"sha256 mismatch for {src}:{path}: {got} != pinned {sha}")
    return dest


def read_split(src: str, split: str) -> tuple[list[dict], dict]:
    import pyarrow.parquet as pq
    spec = SOURCES[src]["files"][split]
    rows, meta = [], {}
    for path, sha in (spec if isinstance(spec, list) else [spec]):
        p = fetch(src, path, sha)
        t = pq.read_table(p)
        rows += t.to_pylist()
        hf = (t.schema.metadata or {}).get(b"huggingface")
        if hf:
            meta = json.loads(hf)
    for i, r in enumerate(rows):
        r["_idx"] = i
    return rows, meta


def label_names(meta: dict, field: str) -> list[str]:
    return meta["info"]["features"][field]["names"]


# ------------------------------------------------------------------ helpers
def norm(text: str) -> str:
    """Normalized text for overlap checks: lowercase, alphanumerics only, single spaces."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def allocate(total: int, weights: dict[str, float]) -> dict[str, int]:
    """Largest-remainder allocation of `total` over keys (deterministic: ties broken by key)."""
    s = sum(weights.values())
    if total <= 0 or s == 0:
        return {k: 0 for k in weights}
    raw = {k: total * w / s for k, w in weights.items()}
    out = {k: int(v) for k, v in raw.items()}
    rest = total - sum(out.values())
    for k in sorted(raw, key=lambda k: (-(raw[k] - out[k]), k))[:rest]:
        out[k] += 1
    return out


def stratified(rows: list[dict], key, n: int, rng: random.Random, equal: bool = False) -> list[dict]:
    """Sample n rows stratified by key(row): proportional to stratum size, or equal per stratum."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    weights = {k: (1 if equal else len(v)) for k, v in groups.items()}
    alloc = allocate(n, weights)
    # an equal allocation can exceed a small stratum: re-spread the overflow proportionally
    overflow = sum(max(0, alloc[k] - len(groups[k])) for k in groups)
    alloc = {k: min(alloc[k], len(groups[k])) for k in groups}
    if overflow:
        spare = {k: len(groups[k]) - alloc[k] for k in groups if len(groups[k]) > alloc[k]}
        for k, extra in allocate(overflow, spare).items():
            alloc[k] += min(extra, spare[k])
    out = []
    for k in sorted(groups):
        g = sorted(groups[k], key=lambda r: r["_idx"])
        out += rng.sample(g, alloc[k])
    if len(out) < n:
        raise SystemExit(f"asked for {n} rows, only {len(out)} available")
    return out


# ------------------------------------------------------------------ per-source builders
def build_banking77(split: str, n: int, rng, exclude: set[str], exclude_ids=frozenset(), clamp: bool = False) -> list[dict]:
    rows, meta = read_split("banking77", split)
    names = label_names(meta, "label")
    rows = [r for r in rows if norm(r["text"]) not in exclude and f"{split}:{r['_idx']}" not in exclude_ids]
    rows = dedupe_text(rows, "text")
    if clamp:
        n = min(n, len(rows))
    pick = stratified(rows, lambda r: names[r["label"]], n, rng, equal=True)  # ~equal per intent (77)
    return [{
        "slice": "faq", "prompt": r["text"].strip(), "expected": names[r["label"]], "label": names[r["label"]],
        "source": "banking77", "source_split": split, "source_id": f"{split}:{r['_idx']}",
        "cluster": f"banking77:{names[r['label']]}", "rubric": "faq_banking", "domain": "banking",
        "difficulty": "easy",
    } for r in pick]


def build_clinc_oos(split: str, n: int, rng, exclude: set[str], exclude_ids=frozenset(), clamp: bool = False) -> list[dict]:
    rows, meta = read_split("clinc150", split)
    oos = label_names(meta, "intent").index("oos")
    rows = [r for r in rows if r["intent"] == oos and norm(r["text"]) not in exclude
            and f"{split}:{r['_idx']}" not in exclude_ids]
    rows = dedupe_text(rows, "text")
    if clamp:
        n = min(n, len(rows))
    if n > len(rows):
        raise SystemExit(f"clinc150 {split} has only {len(rows)} out-of-scope rows, asked for {n}")
    pick = rng.sample(sorted(rows, key=lambda r: r["_idx"]), n)
    # OOS has no sub-labels: each request is its own cluster (one cluster would make the bootstrap degenerate)
    return [{
        "slice": "out_of_scope", "prompt": r["text"].strip(), "expected": "out_of_scope", "label": "oos",
        "source": "clinc150", "source_split": split, "source_id": f"{split}:{r['_idx']}",
        "cluster": f"clinc150:oos:{split}:{r['_idx']}", "rubric": "out_of_scope", "domain": "retail",
        "difficulty": "fallback",
    } for r in pick]


def gsm_steps(answer: str) -> str:
    k = answer.count("<<")
    return "1-2" if k <= 2 else ("3" if k == 3 else ("4" if k == 4 else "5+"))


def build_gsm8k(split: str, n: int, rng, exclude: set[str], exclude_ids=frozenset(), clamp: bool = False) -> list[dict]:
    rows, _ = read_split("gsm8k", split)
    rows = [r for r in rows if norm(r["question"]) not in exclude and f"{split}:{r['_idx']}" not in exclude_ids]
    rows = dedupe_text(rows, "question")
    if clamp:
        n = min(n, len(rows))
    pick = stratified(rows, lambda r: gsm_steps(r["answer"]), n, rng)  # proportional by #calc steps
    out = []
    for r in pick:
        final = r["answer"].split("####")[-1].strip().replace(",", "")
        out.append({
            "slice": "reasoning", "prompt": r["question"].strip(), "expected": final, "label": f"steps:{gsm_steps(r['answer'])}",
            "source": "gsm8k", "source_split": split, "source_id": f"{split}:{r['_idx']}",
            "cluster": f"gsm8k:{split}:{r['_idx']}", "rubric": "reasoning_numeric", "domain": "general",
            "difficulty": "hard",
        })
    return out


CUAD_Q = re.compile(r'related to "(?P<cat>[^"]+)".*?Details: (?P<det>.*)$', re.S)


def cuad_window(ctx: str, center: int, length: int, rng) -> tuple[int, int]:
    start = max(0, min(center - length // 2, len(ctx) - length))
    end = min(len(ctx), start + length)
    # snap to whitespace so the excerpt does not start or end mid-word
    while start > 0 and not ctx[start - 1].isspace():
        start -= 1
    while end < len(ctx) and not ctx[end].isspace():
        end += 1
    return start, end


def _overlaps(a: int, b: int, spans) -> bool:
    return any(a < y and x < b for x, y in spans)


def build_cuad(split: str, n: int, rng, neg_frac: float, window: int, exclude_contracts: set[str],
               exclude_ids=frozenset(), avoid_spans: dict | None = None) -> list[dict]:
    """avoid_spans {contract: [(a, b), ...]}: excerpts already shown (fresh mode). Positive rows whose excerpt would
    overlap one are dropped from the pool; negative rows re-draw their random window (bounded tries) and are dropped
    if none fits. With the defaults (v1 build) the RNG stream and the output are unchanged."""
    avoid_spans = avoid_spans or {}
    rows, _ = read_split("cuad", split)
    rows = [r for r in rows if r["title"] not in exclude_contracts and r["id"] not in exclude_ids]
    free_centers: dict = {}   # fresh mode: contract -> centers whose no-clause window avoids every shown excerpt
    if avoid_spans:
        keep = []
        for r in rows:
            sp = avoid_spans.get(r["title"])
            if sp and r["answers"]["text"]:
                t0, s0 = r["answers"]["text"][0], r["answers"]["answer_start"][0]
                if _overlaps(*cuad_window(r["context"], s0 + len(t0) // 2, max(window, len(t0) + 400), rng), sp):
                    continue
            if sp and not r["answers"]["text"]:
                if r["title"] not in free_centers:
                    ctx = r["context"]
                    free_centers[r["title"]] = [c for c in range(0, len(ctx), 50)
                                                if not _overlaps(*cuad_window(ctx, c, window, rng), sp)]
                if not free_centers[r["title"]]:
                    continue
            keep.append(r)
        rows = keep
    for r in rows:
        m = CUAD_Q.search(r["question"])
        r["_cat"], r["_det"] = m["cat"], m["det"].strip()
    contracts = sorted({r["title"] for r in rows})
    cap = max(1, -(-n // len(contracts)) + 1)  # at most ceil(n / #contracts) + 1 items per contract
    n_neg = round(n * neg_frac)
    n_pos = n - n_neg
    pos = [r for r in rows if r["answers"]["text"]]
    neg = [r for r in rows if not r["answers"]["text"]]
    per_contract: Counter = Counter()

    def pick(pool: list[dict], k: int) -> list[dict]:
        # round-robin over categories (shuffled), contract cap enforced -> stratified by category, spread by contract
        by_cat: dict[str, list[dict]] = defaultdict(list)
        for r in sorted(pool, key=lambda r: r["_idx"]):
            by_cat[r["_cat"]].append(r)
        for v in by_cat.values():
            rng.shuffle(v)
        cats = sorted(by_cat)
        rng.shuffle(cats)
        chosen: list[dict] = []
        while len(chosen) < k and any(by_cat.values()):
            for c in cats:
                while by_cat[c]:
                    r = by_cat[c].pop()
                    if per_contract[r["title"]] < cap:
                        per_contract[r["title"]] += 1
                        chosen.append(r)
                        break
                if len(chosen) == k:
                    break
        if len(chosen) < k:
            raise SystemExit(f"cuad {split}: only {len(chosen)} items under the per-contract cap {cap}, asked for {k}")
        return chosen

    out = []
    for r in pick(pos, n_pos) + pick(neg, n_neg):
        ctx = r["context"]
        spans = list(zip(r["answers"]["text"], r["answers"]["answer_start"]))
        if spans:
            t0, s0 = spans[0]
            length = max(window, len(t0) + 400)
            a, b = cuad_window(ctx, s0 + len(t0) // 2, length, rng)
            expected = [t for t, s in spans if s >= a and s + len(t) <= b]
        else:
            length = window
            if avoid_spans.get(r["title"]):   # fresh mode: random window among those that avoid shown excerpts
                a, b = cuad_window(ctx, rng.choice(free_centers[r["title"]]), length, rng)
            else:
                a, b = cuad_window(ctx, rng.randrange(len(ctx)), length, rng)
            expected = []
        excerpt = ctx[a:b].strip()
        prompt = (f'From the contract excerpt below, extract every clause related to "{r["_cat"]}" '
                  f'({r["_det"]}). Return only JSON: {{"clauses": ["<exact quote>", ...]}}, or {{"clauses": []}} '
                  f"if the excerpt has none.\n\nExcerpt:\n\"\"\"\n{excerpt}\n\"\"\"")
        out.append({
            "slice": "extraction", "prompt": prompt, "expected": json.dumps({"clauses": expected}, ensure_ascii=False),
            "label": r["_cat"], "source": "cuad", "source_split": split, "source_id": r["id"],
            "contract": r["title"], "excerpt_span": [a, b], "positive": bool(expected),
            "cluster": f"cuad:{r['title']}", "rubric": "extraction_cuad", "domain": "legal", "difficulty": "medium",
        })
    return out


# Synthetic extraction (alternative to CUAD). Value pools are split by index parity: TEST uses even entries,
# DEV odd entries, so no dev item can share a value with a held-out one.
SYN_POOLS = {
    "name": ["Maria Lopez", "Jonas Weber", "Aiko Tanaka", "Liam O'Brien", "Sofia Rossi", "Noah Dubois", "Elena Petrova",
             "Omar Haddad", "Grace Kim", "Pedro Alves", "Hanna Nowak", "Lucas Martin", "Chiara Conti", "Ines Garcia",
             "Mateo Silva", "Freya Larsen"],
    "city": [("Lyon", "69003", "France", "14 Rue des Lilas"), ("Munich", "80331", "Germany", "Marienplatz 8"),
             ("Turin", "10121", "Italy", "Via Roma 21"), ("Porto", "4000-322", "Portugal", "Rua das Flores 5"),
             ("Ghent", "9000", "Belgium", "Veldstraat 44"), ("Krakow", "31-008", "Poland", "ul. Florianska 3"),
             ("Seville", "41001", "Spain", "Calle Sierpes 12"), ("Utrecht", "3511 LX", "Netherlands", "Oudegracht 99")],
    "product": ["X2 headphones", "BX-300 blender", "trail backpack 30L", "smart kettle K5", "wool socks", "desk lamp L-40",
                "e-reader Lumo 7", "yoga mat Pro"],
    "defect": ["stopped charging", "leaks from the bottom", "zip broke", "lid does not close", "arrived scratched",
               "flickers constantly", "screen froze", "smells of chemicals"],
    "month": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"],
    "mailuser": ["billing", "returns", "support", "press", "orders", "help", "claims", "sales"],
    "maildomain": ["shop.example", "store.example", "market.example", "outlet.example"],
    "season": ["SPRING", "SUMMER", "AUTUMN", "WINTER"],
}
SYN_TEMPLATES = ["order", "address", "complaint", "coupon", "orders_status", "emails"]


def build_synthetic(split: str, n: int, rng) -> list[dict]:
    par = 0 if split == "test" else 1
    pool = {k: v[par::2] for k, v in SYN_POOLS.items()}

    def num(a: int, b: int) -> int:  # numbers with the split's parity: dev and test never share one
        return rng.randrange(a, b) // 2 * 2 + par

    out, seen, i, tries = [], set(), 0, 0
    while len(out) < n:
        tries += 1
        if tries > 50 * n:
            raise SystemExit(f"synthetic: could not generate {n} distinct items")
        t = SYN_TEMPLATES[i % len(SYN_TEMPLATES)]
        if t == "order":
            order_no = f"A-{num(10000, 99998)}"
            day, mon = rng.randrange(1, 28), rng.choice(pool["month"])
            tot = f"{rng.randrange(10, 900)}.{rng.randrange(0, 99):02d}"
            p = f"Extract the order number, date and total as JSON from this email: 'Thanks for your purchase! Order #{order_no} placed on {day} {mon} 2026. Total charged: EUR {tot}.'"
            exp = {"order_number": order_no, "date": f"{day} {mon} 2026", "total": f"EUR {tot}"}
        elif t == "address":
            city, pc, country, street = rng.choice(pool["city"])
            apt = f"apartment {num(2, 98)}"
            p = f"Pull out the shipping address as JSON with fields street, apartment, city, postal_code, country: 'Please send it to {street}, {apt}, {pc} {city}, {country}.'"
            exp = {"street": street, "apartment": apt, "city": city, "postal_code": pc, "country": country}
        elif t == "complaint":
            name, prod, dfc = rng.choice(pool["name"]), rng.choice(pool["product"]), rng.choice(pool["defect"])
            mon = rng.choice(pool["month"])
            p = f"Return a JSON object with the fields customer, product, defect, purchase_month from: 'Hi, {name} here. Bought the {prod} back in {mon} and it {dfc}.'"
            exp = {"customer": name, "product": prod, "defect": dfc, "purchase_month": mon}
        elif t == "coupon":
            code = f"{rng.choice(pool['season'])}-{num(5, 60)}"
            dd, mm = rng.randrange(1, 28), rng.randrange(1, 13)
            p = f"Extract the coupon code and its expiry date as JSON: 'Use {code} at checkout, valid until {dd:02d}/{mm:02d}/2026.'"
            exp = {"coupon_code": code, "expiry_date": f"{dd:02d}/{mm:02d}/2026"}
        elif t == "orders_status":
            ids = sorted(rng.sample(range(1000 + par, 9999, 2), 3))
            st = rng.sample(["shipped", "waiting for payment", "cancelled by customer", "delivered", "in transit"], 3)
            p = "Give me the order numbers and their status as JSON: '" + ", ".join(f"Order {a} {s}" for a, s in zip(ids, st)) + ".'"
            exp = {str(a): s for a, s in zip(ids, st)}
        else:
            users = rng.sample(pool["mailuser"], 2)
            dom = rng.choice(pool["maildomain"])
            p = f"Extract every email address from this text as a JSON array: 'Write to {users[0]}@{dom} or, for anything else, {users[1]}@{dom}.'"
            exp = [f"{users[0]}@{dom}", f"{users[1]}@{dom}"]
        if norm(p) in seen:
            continue  # duplicate draw: try again with the same template
        seen.add(norm(p))
        i += 1
        out.append({
            "slice": "extraction", "prompt": p, "expected": json.dumps(exp, ensure_ascii=False), "label": t,
            "source": "synthetic", "source_split": "synthetic-" + split, "source_id": f"{split}:{i - 1}",
            "cluster": f"synthetic:{t}", "rubric": "extraction_ref", "domain": "retail", "difficulty": "medium",
        })
    return out


def dedupe_text(rows: list[dict], field: str) -> list[dict]:
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r["_idx"]):
        k = norm(r[field])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


# ------------------------------------------------------------------ overlap check (also used by tests)
def overlap_report(dev: list[dict], heldout: list[dict], live50: list[dict]) -> dict:
    def ids(rows):
        return {(r["source"], r["source_split"].replace("synthetic-", ""), r["source_id"]) for r in rows}
    def texts(rows):
        return {norm(r["prompt"]) for r in rows}
    hd_contracts = {r["contract"] for r in heldout if r.get("contract")}
    dv_contracts = {r["contract"] for r in dev if r.get("contract")}
    return {
        "dev_x_heldout_source_ids": len(ids(dev) & ids(heldout)),
        "dev_x_heldout_text": len(texts(dev) & texts(heldout)),
        "dev_x_heldout_cuad_contracts": len(dv_contracts & hd_contracts),
        "live50_x_heldout_text": len(texts(live50) & texts(heldout)),
        "live50_x_dev_text": len(texts(live50) & texts(dev)),
        "heldout_internal_text_dupes": len(heldout) - len(texts(heldout)),
        "dev_internal_text_dupes": len(dev) - len(texts(dev)),
        "heldout_non_test_rows": sum(r["source_split"] not in ("test", "synthetic-test") for r in heldout),
        "dev_test_rows": sum(r["source_split"] in ("test", "synthetic-test") for r in dev),
    }


def fresh_overlap_report(new: list[dict], old: list[dict], dev: list[dict], live50: list[dict]) -> dict:
    """Fresh held-out (v2) vs everything already used. Every value must be 0."""
    def ids(rows):
        return {(r["source"], r["source_id"]) for r in rows}
    def texts(rows):
        return {norm(r["prompt"]) for r in rows}
    old_spans: dict = defaultdict(list)
    for r in old:
        if r.get("contract"):
            old_spans[r["contract"]].append(tuple(r["excerpt_span"]))
    return {
        "new_x_old_heldout_source_ids": len(ids(new) & ids(old)),
        "new_x_old_heldout_text": len(texts(new) & texts(old)),
        "new_x_old_heldout_cuad_excerpt_overlap": sum(
            _overlaps(*r["excerpt_span"], old_spans.get(r["contract"], [])) for r in new if r.get("contract")),
        "new_x_dev_source_ids": len({(r["source"], r["source_split"], r["source_id"]) for r in new}
                                    & {(r["source"], r["source_split"], r["source_id"]) for r in dev}),
        "new_x_dev_text": len(texts(new) & texts(dev)),
        "new_x_dev_cuad_contracts": len({r["contract"] for r in new if r.get("contract")}
                                        & {r["contract"] for r in dev if r.get("contract")}),
        "new_x_live50_text": len(texts(new) & texts(live50)),
        "new_internal_text_dupes": len(new) - len(texts(new)),
        "new_internal_source_id_dupes": len(new) - len(ids(new)),
        "new_non_test_rows": sum(r["source_split"] != "test" for r in new),
    }


def read_jsonl(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def build_fresh(args) -> tuple[list[dict], dict, dict]:
    """Fresh held-out from TEST rows not used by heldout_v1 nor dev. -> (rows, overlap report, size info)."""
    if args.extraction_source != "cuad":
        raise SystemExit("--fresh supports the default CUAD extraction source only")
    old = read_jsonl(HERE / OUT_HELDOUT.name)
    dev = read_jsonl(HERE / OUT_DEV.name)
    live50 = read_jsonl(LIVE50)
    exclude = {norm(r["prompt"]) for r in old + dev + live50}
    old_ids = defaultdict(set)
    spans: dict = defaultdict(list)
    for r in old:
        old_ids[r["source"]].add(r["source_id"])
        if r.get("contract"):
            spans[r["contract"]].append(tuple(r["excerpt_span"]))
    asked = {"banking77": args.banking77, "clinc150": args.clinc_oos, "gsm8k": args.gsm8k, "cuad": args.extraction}
    rows: list[dict] = []
    for src, n in asked.items():
        if not n:
            continue
        rng = random.Random(f"{args.seed}:{src}:test:fresh")   # independent stream per source; "fresh" tag
        if src == "banking77":
            rows += build_banking77("test", n, rng, exclude, old_ids[src], clamp=True)
        elif src == "clinc150":
            rows += build_clinc_oos("test", n, rng, exclude, old_ids[src], clamp=True)
        elif src == "gsm8k":
            rows += build_gsm8k("test", n, rng, exclude, old_ids[src], clamp=True)
        else:
            rows += build_cuad("test", n, rng, args.cuad_neg_frac, args.cuad_window, set(), old_ids[src], spans)
    counters: Counter = Counter()
    for r in rows:
        counters[r["source"]] += 1
        r["id"] = f"{FRESH_ID_PREFIX}-{r['source'][:4]}-{counters[r['source']]:04d}"
        r["set"] = FRESH_NAME
        r["split"] = "test"
    rep = fresh_overlap_report(rows, old, dev, live50)
    got = dict(Counter(r["source"] for r in rows))
    sizes = {s: {"asked": n, "got": got.get(s, 0)} for s, n in asked.items()}
    return rows, rep, sizes


def main_fresh(args) -> None:
    f_new, f_man = HERE / f"{FRESH_NAME}.jsonl", HERE / f"{FRESH_NAME}.manifest.json"
    rows, rep, sizes = build_fresh(args)
    bad = {k: v for k, v in rep.items() if v}
    if bad:
        raise SystemExit(f"fresh overlap check FAILED: {bad}")
    if args.check:
        same = f_new.exists() and f_new.read_text() == dump(rows)
        print("reproducible: files match" if same else "MISMATCH: committed heldout_v2 differs from a fresh build")
        sys.exit(0 if same else 1)
    manifest = {
        "builder": "demo/data/build_heldout.py --fresh",
        "status": "PREPARED, NOT RUN (no model has seen these items in this project)",
        "seed": args.seed,
        "rng_stream": "random.Random(f'{seed}:{source}:test:fresh')",
        "excludes": {"heldout_v1.jsonl": "source id + normalized text + overlapping CUAD excerpt span",
                     "dev_calib_v1.jsonl": "normalized text (TRAIN split, so ids are disjoint by construction)",
                     "demo_live_50.jsonl": "normalized text"},
        "args": {k: v for k, v in vars(args).items() if k not in ("check", "out_dir", "fresh", "dev_size")},
        "sizes": sizes,
        "shortfall": {s: v for s, v in sizes.items() if v["got"] < v["asked"]},
        "counts": {
            "total": len(rows),
            "by_source_slice": dict(Counter(f"{r['source']}/{r['slice']}" for r in rows)),
            "clusters": len({r["cluster"] for r in rows}),
            "cuad_contracts": len({r["contract"] for r in rows if r.get("contract")}),
            "cuad_positive": sum(bool(r.get("positive")) for r in rows if r["source"] == "cuad"),
            "cuad_contracts_also_in_v1": len({r["contract"] for r in rows if r.get("contract")}
                                             & {r["contract"] for r in read_jsonl(HERE / OUT_HELDOUT.name)
                                                if r.get("contract")}),
        },
        "overlap_check": rep,
        "sha256": {f"{FRESH_NAME}.jsonl": hashlib.sha256(dump(rows).encode()).hexdigest()},
    }
    f_new.write_text(dump(rows))
    f_man.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"sizes": sizes, "counts": manifest["counts"]}, indent=2))
    print("overlap check:", rep)


# ------------------------------------------------------------------ main
def build(args) -> tuple[list[dict], list[dict], dict]:
    held_n = {"banking77": args.banking77, "clinc150": args.clinc_oos, "gsm8k": args.gsm8k,
              args.extraction_source: args.extraction if args.extraction_source != "none" else 0}
    held_n = {k: v for k, v in held_n.items() if k != "none" and v > 0}
    dev_n = allocate(args.dev_size, held_n) if args.dev_size else {k: 0 for k in held_n}

    live50 = [json.loads(l) for l in LIVE50.read_text().splitlines() if l.strip()]
    live_texts = {norm(r["prompt"]) for r in live50}

    def one(split: str, counts: dict, exclude: set[str], exclude_contracts: set[str]) -> list[dict]:
        rows: list[dict] = []
        for src in ["banking77", "clinc150", "gsm8k", "cuad", "synthetic"]:
            n = counts.get(src, 0)
            if not n:
                continue
            rng = random.Random(f"{args.seed}:{src}:{split}")  # independent stream per source and split
            if src == "banking77":
                rows += build_banking77(split, n, rng, exclude)
            elif src == "clinc150":
                rows += build_clinc_oos(split, n, rng, exclude)
            elif src == "gsm8k":
                rows += build_gsm8k(split, n, rng, exclude)
            elif src == "cuad":
                rows += build_cuad(split, n, rng, args.cuad_neg_frac, args.cuad_window, exclude_contracts)
            else:
                rows += build_synthetic(split, n, rng)
        return rows

    heldout = one("test", held_n, live_texts, set())
    # dev excludes every held-out text and every held-out CUAD contract (CUAD train/test contracts are already
    # disjoint by construction; the exclusion makes it a checked guarantee, not an assumption)
    dev = one("train", dev_n, live_texts | {norm(r["prompt"]) for r in heldout},
              {r["contract"] for r in heldout if r.get("contract")}) if args.dev_size else []

    for prefix, rows, set_name in [("ho1", heldout, "heldout"), ("dv1", dev, "dev")]:
        counters: Counter = Counter()
        for r in rows:
            counters[r["source"]] += 1
            r["id"] = f"{prefix}-{r['source'][:4]}-{counters[r['source']]:04d}"
            r["set"] = set_name
            r["split"] = "test" if set_name == "heldout" else "train"
    rep = overlap_report(dev, heldout, live50)
    return heldout, dev, rep


FIELD_ORDER = ["id", "slice", "prompt", "expected", "label", "set", "split", "source", "source_split", "source_id",
               "cluster", "rubric", "domain", "difficulty", "contract", "excerpt_span", "positive"]


def dump(rows: list[dict]) -> str:
    return "".join(json.dumps({k: r[k] for k in FIELD_ORDER if k in r}, ensure_ascii=False) + "\n" for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--banking77", type=int, default=450, help="held-out FAQ items from Banking77 test (0 = off)")
    ap.add_argument("--clinc-oos", type=int, default=300, help="held-out out-of-scope items from CLINC150 test (0 = off)")
    ap.add_argument("--gsm8k", type=int, default=300, help="held-out reasoning items from GSM8K test (0 = off)")
    ap.add_argument("--extraction-source", choices=["cuad", "synthetic", "none"], default="cuad")
    ap.add_argument("--extraction", type=int, default=300, help="held-out extraction items")
    ap.add_argument("--cuad-neg-frac", type=float, default=0.2, help="share of CUAD items whose excerpt has no clause")
    ap.add_argument("--cuad-window", type=int, default=3000, help="CUAD excerpt length in characters")
    ap.add_argument("--dev-size", type=int, default=360, help="dev/calibration items from TRAIN splits, same proportions")
    ap.add_argument("--out-dir", type=pathlib.Path, default=HERE,
                    help="where to write; use another dir for non-default configurations (evalsets.py reads data/)")
    ap.add_argument("--check", action="store_true", help="rebuild and fail if the committed files differ")
    ap.add_argument("--fresh", action="store_true",
                    help=f"build the FRESH held-out ({FRESH_NAME}) from TEST rows unused by heldout_v1 and dev; "
                         f"default seed {FRESH_SEED}; never rewrites v1/dev")
    args = ap.parse_args()
    if args.fresh:
        if args.seed == DEFAULT_SEED:
            args.seed = FRESH_SEED
        main_fresh(args)
        return
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    f_held, f_dev, f_man = out_dir / OUT_HELDOUT.name, out_dir / OUT_DEV.name, out_dir / OUT_MANIFEST.name

    heldout, dev, rep = build(args)
    bad = {k: v for k, v in rep.items() if v}
    if bad:
        raise SystemExit(f"overlap/split check FAILED: {bad}")

    manifest = {
        "builder": "demo/data/build_heldout.py",
        "args": {k: v for k, v in vars(args).items() if k not in ("check", "out_dir")},
        "sources": {k: {kk: vv for kk, vv in v.items() if kk != "files"} | {
            "files": {sp: f for sp, f in v["files"].items()}} for k, v in SOURCES.items()},
        "counts": {
            "heldout": dict(Counter(f"{r['source']}/{r['slice']}" for r in heldout)),
            "dev": dict(Counter(f"{r['source']}/{r['slice']}" for r in dev)),
            "heldout_total": len(heldout), "dev_total": len(dev),
            "heldout_clusters": len({r["cluster"] for r in heldout}),
            "cuad_heldout_contracts": len({r["contract"] for r in heldout if r.get("contract")}),
            "cuad_dev_contracts": len({r["contract"] for r in dev if r.get("contract")}),
            "cuad_heldout_positive": sum(bool(r.get("positive")) for r in heldout if r["source"] == "cuad"),
        },
        "overlap_check": rep,
        "sha256": {"heldout_v1.jsonl": hashlib.sha256(dump(heldout).encode()).hexdigest(),
                   "dev_calib_v1.jsonl": hashlib.sha256(dump(dev).encode()).hexdigest()},
    }
    if args.check:
        same = f_held.read_text() == dump(heldout) and f_dev.read_text() == dump(dev)
        print("reproducible: files match" if same else "MISMATCH: committed files differ from a fresh build")
        sys.exit(0 if same else 1)
    f_held.write_text(dump(heldout))
    f_dev.write_text(dump(dev))
    f_man.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(manifest["counts"], indent=2))
    print("overlap check:", rep)


if __name__ == "__main__":
    main()
