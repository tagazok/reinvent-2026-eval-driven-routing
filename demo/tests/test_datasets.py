"""Dataset invariants (C-1): dev and held-out are separated, from the right splits, with no overlap. No network."""
import json
import random
import sys

import pytest

import evalsets

sys.path.insert(0, str(evalsets.DATA_DIR))
import build_heldout as bh  # noqa: E402

HELD = evalsets.load("heldout")
DEV = evalsets.load("dev")
LIVE = evalsets.load("live50")


def test_counts_and_sources():
    assert len(HELD) == 1350 and len(DEV) == 360 and len(LIVE) == 50
    c = lambda rows: {s: sum(r["source"] == s for r in rows) for s in ("banking77", "clinc150", "gsm8k", "cuad")}
    assert c(HELD) == {"banking77": 450, "clinc150": 300, "gsm8k": 300, "cuad": 300}
    assert c(DEV) == {"banking77": 120, "clinc150": 80, "gsm8k": 80, "cuad": 80}


def test_splits():
    assert all(r["split"] == "test" and r["source_split"] == "test" and r["set"] == "heldout" for r in HELD)
    assert all(r["split"] == "train" and r["source_split"] == "train" and r["set"] == "dev" for r in DEV)
    assert evalsets.is_test_split(HELD) and not evalsets.is_test_split(DEV) and not evalsets.is_test_split(LIVE)


def test_no_overlap():
    rep = bh.overlap_report(DEV, HELD, LIVE)
    assert all(v == 0 for v in rep.values()), rep
    ids = [r["id"] for r in HELD + DEV + LIVE]
    assert len(ids) == len(set(map(str, ids)))


def test_schema_and_slices():
    slice_of = {"banking77": "faq", "clinc150": "out_of_scope", "gsm8k": "reasoning", "cuad": "extraction"}
    for r in HELD + DEV:
        assert r["slice"] == slice_of[r["source"]]
        assert r["expected"] not in (None, "") and r["cluster"] and r["rubric"]
        if r["source"] == "cuad":
            gold = json.loads(r["expected"])["clauses"]
            assert bool(gold) == r["positive"]
            assert all(g.strip() in r["prompt"] or g in r["prompt"] for g in gold)  # reference spans are in the excerpt
        if r["source"] == "gsm8k":
            float(r["expected"])


def test_stratification():
    from collections import Counter
    per_intent = Counter(r["label"] for r in HELD if r["source"] == "banking77")
    assert len(per_intent) == 77 and set(per_intent.values()) <= {5, 6}
    per_contract = Counter(r["contract"] for r in HELD if r["source"] == "cuad")
    assert max(per_contract.values()) <= 5 and len(per_contract) >= 90
    assert sum(r["positive"] for r in HELD if r["source"] == "cuad") == 240


def test_live50_untouched_schema():
    assert [r["id"] for r in LIVE] == list(range(1, 51))
    assert {r["slice"] for r in LIVE} == {"faq", "extraction", "reasoning", "ambiguous"}


def test_allocate_and_norm():
    assert bh.allocate(360, {"a": 450, "b": 300, "c": 300, "d": 300}) == {"a": 120, "b": 80, "c": 80, "d": 80}
    assert bh.norm("  What's   THE fee?! ") == "what s the fee"


def test_synthetic_option_is_deterministic_and_disjoint():
    a = bh.build_synthetic("test", 60, random.Random("x"))
    b = bh.build_synthetic("test", 60, random.Random("x"))
    d = bh.build_synthetic("train", 60, random.Random("x"))
    assert a == b
    assert not ({bh.norm(r["prompt"]) for r in a} & {bh.norm(r["prompt"]) for r in d})
    assert all(json.loads(r["expected"]) for r in a)


def test_calibrate_refuses_heldout(monkeypatch):
    import calibrate
    monkeypatch.setattr(sys, "argv", ["calibrate.py", "--set", "heldout"])
    monkeypatch.setattr(calibrate, "run_router", lambda rows: pytest.fail("router must not run on held-out"))
    with pytest.raises(SystemExit, match="refused"):
        calibrate.main()
