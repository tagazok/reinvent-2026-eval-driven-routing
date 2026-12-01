"""ARC loader, exact-match scorer, dry-run and paid-path guards. No network, no Bedrock, no Decider."""
import json
from pathlib import Path

import pytest

from routing_demo import paths
from routing_demo.routers.v1 import arc_run
from routing_demo.core import evalsets
from routing_demo.harness import heldout_headline as hh
from routing_demo.harness import heldout_plan as hp
from routing_demo.core import scorers_v2 as sc

import build_arc as bard  # data/build_arc.py, on pytest's pythonpath

DEV = evalsets.load("dev_arc")
HELD = evalsets.load("heldout_arc")
MAN = json.loads((evalsets.DATA_DIR / "arc.manifest.json").read_text())


def test_counts_schema_and_splits():
    assert len(DEV) == 40 and len(HELD) == 300
    assert MAN["dev"]["by_subset"] == {"ARC-Easy": 20, "ARC-Challenge": 20} == {
        s: sum(r["subset"] == s for r in DEV) for s in bard.SUBSETS}
    assert MAN["heldout"]["by_subset"] == {"ARC-Easy": 150, "ARC-Challenge": 150}
    assert set(MAN["dev"]["by_source_split"]) <= set(bard.DEV_SPLITS)
    assert MAN["heldout"]["by_source_split"] == {"test": 300}
    for r in DEV:
        assert r["set"] == "dev" and r["split"] == "train" and r["id"].startswith("darc-")
        assert r["source_split"] in bard.DEV_SPLITS
        assert r["source"] == "ai2_arc" and r["metric"] == "exact_match_letter"
        assert r["slice"] == "arc" and r["prompt"] and r["expected"] in "ABCDE"
        assert r["official_answer_key"] and r["cluster"].startswith("ai2_arc:")
        assert "Final answer: <letter>" in r["prompt"]
    for r in HELD:
        assert r["set"] == "heldout" and r["split"] == "test" and r["id"].startswith("hoarc-")
        assert r["source_split"] == "test"
    assert len({r["id"] for r in DEV}) == len(DEV)
    assert len({r["id"] for r in HELD}) == len(HELD)


def test_manifest_overlap_zero_and_hashes():
    assert all(v == 0 for v in MAN["overlap"].values()), MAN["overlap"]
    dev_ids, ho_ids = {r["source_id"] for r in DEV}, {r["source_id"] for r in HELD}
    assert not (dev_ids & ho_ids)
    assert MAN["dev"]["sha256"] == bard.sha_text(evalsets.SETS["dev_arc"])
    assert MAN["heldout"]["sha256"] == bard.sha_text(evalsets.SETS["heldout_arc"])
    assert MAN["seed"] == bard.SEED == 20261116
    assert MAN["revision"] == bard.REV
    assert MAN["license"] == "CC BY-SA 4.0"
    assert MAN["judge"] is False


def test_rebuild_is_deterministic():
    pytest.importorskip("pyarrow")
    a = bard.build_set("dev")
    b = bard.build_set("dev")
    assert [r["id"] for r in a] == [r["id"] for r in b] == [r["id"] for r in DEV]
    assert a == b == DEV


def test_scorer_letters_and_numeric_aliases():
    assert sc.score_letter("blah A ... Final answer: C", "C")
    assert not sc.score_letter("Final answer: B", "C")
    assert sc.score_letter("Final answer: E", "E")
    assert not sc.score_letter("I think the answer is somewhere", "A")
    # official ARC keys 1-4 are canonicalized to A-D
    assert sc.canon_choice("1") == "A" and sc.canon_choice("4") == "D"
    assert sc.score_letter("Final answer: 1", "A")
    assert sc.score_letter("Final answer: A", "1")
    assert sc.score_letter("therefore\nFinal answer: B", "2")
    assert not sc.score_letter("Final answer: 2", "A")
    # without a Final-answer line, the last letter wins (same as the original A-D scorer)
    assert sc.score_letter("A then later D", "D")


def test_gold_answers_score_on_the_committed_sets():
    bad = [r["id"] for r in DEV + HELD if not sc.score_letter(f"Final answer: {r['expected']}", r["expected"])]
    assert bad == []
    # official raw keys (A-E or 1-5) also match the canonical expected letter
    bad2 = [r["id"] for r in DEV + HELD
            if not sc.score_letter(f"Final answer: {r['official_answer_key']}", r["expected"])]
    assert bad2 == []


def test_frozen_router_still_reproduces():
    fz = arc_run.load_frozen_file()
    assert fz["router_config_sha256"] == "201743fe3dfe43685adf3836bdb5bbf81bc2abb421031736c803787f3f024c27"
    assert fz["router"]["config"] == "routed:sonnet-5.5:medium@0.98"
    # strict code-hash check in a fresh process (imports of other test modules can mutate models.RUBRICS)
    import os
    import subprocess
    import sys
    src = str(Path(arc_run.__file__).resolve().parents[3])   # <demo>/src, so the child imports the same package
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [src, os.environ.get("PYTHONPATH", "")]))}
    r = subprocess.run([sys.executable, "-m", "routing_demo.routers.v1.arc_run", "verify"],
                       cwd=str(paths.DEMO_ROOT), env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "201743fe3dfe43685adf3836bdb5bbf81bc2abb421031736c803787f3f024c27" in r.stdout


def test_dry_run_is_offline_and_builds_frozen_requests(tmp_path, monkeypatch):
    monkeypatch.setattr(arc_run, "EST_JSON", tmp_path / "estimate.arc.json")
    monkeypatch.setattr(arc_run, "EST_MD", tmp_path / "estimate.arc.md")
    monkeypatch.setattr(arc_run, "DRY_OUT", tmp_path / "dry_run.json")
    called = {"client": 0}

    def boom(*_a, **_k):
        called["client"] += 1
        raise AssertionError("Bedrock client constructed during dry-run")

    monkeypatch.setattr("routing_demo.core.models.client", boom)
    monkeypatch.setattr("routing_demo.harness.generic_matrix.answer", boom)
    out = arc_run.dry_run()
    assert out["bedrock_calls"] == 0 and out["offline"] is True
    assert out["n_dev"] == 40 and out["n_heldout"] == 300
    assert out["gold_self_score_failures"] == []
    assert called["client"] == 0
    assert out["estimate_total"]["expected"] > 0
    assert out["flag_expected_exceeds_50"] is False
    # frozen shapes: maxTokens 6000, generic system prompt, the two headline model ids
    r = DEV[0]
    fz = arc_run.load_frozen_file()
    kw = arc_run.request_kwargs("sonnet-5.5:medium", r["prompt"], fz)
    assert kw["modelId"] == "global.anthropic.claude-sonnet-5-5"
    assert kw["inferenceConfig"]["maxTokens"] == 6000
    assert hh._sha(kw["system"][0]["text"].encode()) == fz["router"]["answer_system_prompt_sha256"]


def test_collect_guards_refuse_without_flags(monkeypatch):
    with pytest.raises(SystemExit, match="confirm-paid"):
        arc_run.collect("dev_arc", "sonnet", False, False, None, 10.0)
    with pytest.raises(SystemExit, match="heldout-authorised"):
        arc_run.collect("heldout_arc", "sonnet", True, False, hp.CONFIRM, 10.0)
    with pytest.raises(SystemExit, match="authorisation"):
        arc_run.collect("heldout_arc", "sonnet", True, True, "nope", 10.0)
    monkeypatch.setenv("DEMO_OFFLINE", "1")
    with pytest.raises(SystemExit, match="DEMO_OFFLINE"):
        arc_run.collect("dev_arc", "sonnet", True, False, None, 10.0)


def test_estimate_stays_under_flag_and_matches_ledger():
    e = arc_run.estimate(write=False)
    assert e["n_dev"] == 40 and e["n_heldout"] == 300 and e["n_items"] == 340
    t = e["total"]
    assert 0 < t["low"] < t["expected"] < t["high"] < t["worst_at_cap"]
    assert e["flag_expected_exceeds_50"] is False
    # ledger grows with every paid ARC step; the estimate must report the live ledger
    from routing_demo.core import models
    assert e["ledger_spent_usd"] == pytest.approx(models.spent_usd(), abs=5e-4)
    assert e["ledger_spent_usd"] >= 226.0299
    assert e["cap_usd"] == 700.0
    # three arms are priced; expected is well under $50 on this short-form analogue
    assert t["expected"] < 50
    xref = e["crosscheck_plan_d_per_item_reasoning"]["total_three_arms"]
    # the prompt-refit total and the plan D per-item cross-check should be the same order of magnitude
    assert 0.2 * xref < t["expected"] < 5 * xref
