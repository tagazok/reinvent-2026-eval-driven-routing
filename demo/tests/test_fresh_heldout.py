"""Fresh held-out (heldout_v2, build_heldout.py --fresh): no overlap with dev, with the already-used heldout_v1, or
with live50; right splits, sizes and stratification; v1/dev untouched. No network, no model calls."""
import hashlib
import json
from collections import Counter

from routing_demo.core import evalsets

import build_heldout as bh
NEW = evalsets.load("heldout_v2")
OLD = evalsets.load("heldout")
DEV = evalsets.load("dev")
LIVE = evalsets.load("live50")
MAN = json.loads((evalsets.DATA_DIR / "heldout_v2.manifest.json").read_text())


def test_no_overlap_with_dev_and_old_heldout_by_id():
    key = lambda r: (r["source"], r["source_split"], r["source_id"])
    new = {key(r) for r in NEW}
    assert len(new) == len(NEW)
    assert not new & {key(r) for r in OLD}
    assert not new & {key(r) for r in DEV}
    assert not {r["id"] for r in NEW} & {r["id"] for r in OLD + DEV + LIVE}


def test_no_overlap_with_dev_and_old_heldout_by_normalized_text():
    new = {bh.norm(r["prompt"]) for r in NEW}
    assert len(new) == len(NEW)
    for other in (OLD, DEV, LIVE):
        assert not new & {bh.norm(r["prompt"]) for r in other}


def test_no_cuad_excerpt_reshown():
    shown = {}
    for r in OLD:
        if r.get("contract"):
            shown.setdefault(r["contract"], []).append(tuple(r["excerpt_span"]))
    for r in NEW:
        if r.get("contract"):
            a, b = r["excerpt_span"]
            assert not any(a < y and x < b for x, y in shown.get(r["contract"], [])), r["id"]
    assert not {r["contract"] for r in NEW if r.get("contract")} & {r["contract"] for r in DEV if r.get("contract")}


def test_builder_report_all_zero():
    rep = bh.fresh_overlap_report(NEW, OLD, DEV, LIVE)
    assert all(v == 0 for v in rep.values()), rep
    assert MAN["overlap_check"] == rep


def test_sizes_splits_and_seed():
    c = Counter(r["source"] for r in NEW)
    assert c == {"banking77": 450, "clinc150": 300, "gsm8k": 300, "cuad": 300} and not MAN["shortfall"]
    assert all(r["split"] == "test" and r["source_split"] == "test" and r["set"] == "heldout_v2" for r in NEW)
    assert evalsets.is_test_split(NEW)
    assert MAN["seed"] == bh.FRESH_SEED != bh.DEFAULT_SEED


def test_stratification_like_v1():
    per_intent = Counter(r["label"] for r in NEW if r["source"] == "banking77")
    assert len(per_intent) == 77 and set(per_intent.values()) <= {5, 6}
    assert Counter(r["label"] for r in NEW if r["source"] == "gsm8k") == \
        Counter(r["label"] for r in OLD if r["source"] == "gsm8k")
    assert sum(r["positive"] for r in NEW if r["source"] == "cuad") == 240
    assert max(Counter(r["contract"] for r in NEW if r["source"] == "cuad").values()) <= 5
    for r in NEW:
        if r["source"] == "cuad":
            gold = json.loads(r["expected"])["clauses"]
            assert bool(gold) == r["positive"] and all(g.strip() in r["prompt"] or g in r["prompt"] for g in gold)


def test_files_match_manifests_and_v1_untouched():
    d = evalsets.DATA_DIR
    assert hashlib.sha256((d / "heldout_v2.jsonl").read_bytes()).hexdigest() == MAN["sha256"]["heldout_v2.jsonl"]
    v1 = json.loads((d / "heldout_v1.manifest.json").read_text())["sha256"]
    assert hashlib.sha256((d / "heldout_v1.jsonl").read_bytes()).hexdigest() == v1["heldout_v1.jsonl"]
    assert hashlib.sha256((d / "dev_calib_v1.jsonl").read_bytes()).hexdigest() == v1["dev_calib_v1.jsonl"]


def test_fresh_estimate_is_offline_and_consistent(monkeypatch):
    from routing_demo.harness import heldout_plan
    from routing_demo.core import models
    monkeypatch.setattr(models, "client", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no API calls")))
    r = heldout_plan.fresh_estimate()
    assert r["config"] == "routed:sonnet-5.5:medium@0.98" and r["decider_usd"] == 0.0
    assert r["heldout_v2_n"] == {"faq": 450, "out_of_scope": 300, "reasoning": 300, "extraction": 300}
    t = {(x["answers"], x["judging"]): x for x in r["table"]}
    for scope in ("routed only", "routed + always-Opus baseline"):
        both, sol, opus = (t[(scope, j)]["judge_usd"] for j in ("sol_and_opus", "sol_only", "opus_only"))
        assert abs(both - sol - opus) < 1e-9 and 0 < sol < opus
