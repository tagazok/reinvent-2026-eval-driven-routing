"""Datasets v2 invariants and the $0 scorers. No network, no model calls."""
import json
import sys

import pytest

import evalsets
import scorers_v2 as sc

sys.path.insert(0, str(evalsets.DATA_DIR))
import build_datasets_v2 as b2  # noqa: E402

DEV = evalsets.load("dev_v2")
MAN = json.loads((evalsets.DATA_DIR / "datasets_v2.manifest.json").read_text())


def test_counts_schema():
    by = {s: sum(r["slice"] == s for r in DEV) for s in evalsets.V2_SLICES}
    assert by == {s: b2.SIZES[s][0] for s in evalsets.V2_SLICES} == MAN["dev"]["by_slice"]
    for r in DEV:
        assert r["set"] == "dev" and r["split"] == "train" and r["id"].startswith("dv2-")
        assert r["prompt"] and r["expected"] and r["metric"] and r["cluster"]
        assert r["source_split"] in ("train", "none")
        if r["slice"] == "multi_turn":
            assert r["messages"][-1]["role"] == "user"
        if r["metric"].startswith("judge"):
            assert r["rubric"] in b2.RUBRICS_V2
    assert len({r["id"] for r in DEV}) == len(DEV)


def test_manifest_overlap_zero():
    assert all(v == 0 for v in MAN["overlap"].values()), MAN["overlap"]


@pytest.mark.skipif(not evalsets.SETS["heldout_v3"].exists(), reason="sealed held-out not built on this machine")
def test_sealed_heldout_disjoint():
    held = evalsets.load("heldout_v3")   # automated check only: nothing is printed
    rep = b2.overlap_report(DEV, held)
    assert all(v == 0 for v in rep.values()), rep
    assert all(r["id"].startswith("ho3-") and r["set"] == "heldout" for r in held)


def test_scorers():
    assert sc.score_letter("blah A ... Final answer: C", "C") and not sc.score_letter("Final answer: B", "C")
    assert sc.score_math("so \\boxed{\\dfrac{1}{2}}", "\\frac12") and sc.score_math("Final answer: 1,000", "1000")
    assert not sc.score_math("\\boxed{3}", "9")
    assert sc.score_code("```python\ndef f(x):\n    return x+1\n```", ["assert f(1) == 2"])
    assert not sc.score_code("def f(x):\n    return x", ["assert f(1) == 2"])
    assert sc.chrf("il gatto", "il gatto") == pytest.approx(100) and sc.chrf("abc", "xyz") == 0
    assert sc.rouge_l("a b c d", "a b x d") == pytest.approx(0.75)
