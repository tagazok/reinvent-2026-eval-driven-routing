"""$0 tests for the v2 runner: guards, equal per-type caps, truncation counting. No network, no held-out read."""
import json

import pytest

from routing_demo.harness import datasets_v2_run as run
from routing_demo.core import evalsets


def dev():
    return evalsets.load("dev_v2")


def test_caps_cover_every_type_and_are_model_independent():
    rows = dev()
    assert set(run.CAP) == {r["slice"] for r in rows}
    by_type = {}
    for s in run.CAP:
        r = next(x for x in rows if x["slice"] == s)
        caps = {run.request(*run.cell(c), r)["inferenceConfig"]["maxTokens"] for c in run.V2["cells"] + ["haiku-4.5:off"]}
        by_type[s] = caps
        assert caps == {run.CAP[s]}, (s, caps)


def test_multi_turn_sent_as_turns():
    r = next(x for x in dev() if x["slice"] == "multi_turn")
    kw = run.request(*run.cell("opus-5.5:medium"), r)
    assert len(kw["messages"]) == len(r["messages"]) and kw["messages"][-1]["role"] == "user"


@pytest.mark.parametrize("argv", [["answer", "--set", "dev_v2"], ["judge", "--set", "dev_v2"],
                                  ["answer", "--set", "heldout_v3", "--confirm-paid"],
                                  ["second-judge", "--set", "heldout_v3", "--confirm-paid"],
                                  ["answer", "--set", "dev"]])
def test_guards_refuse(argv, monkeypatch):
    monkeypatch.setattr("sys.argv", ["x", *argv])
    with pytest.raises(SystemExit):
        run.main()


def test_heldout_needs_frozen_routing(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "ROUTING", tmp_path / "routing_choice.json")
    with pytest.raises(SystemExit, match="freeze"):
        run.guard("heldout_v3", True, True, True)


def test_sample_fixed_seed_and_per_type():
    a = run.sample(dev(), 7, "s")
    assert [r["id"] for r in a] == [r["id"] for r in run.sample(dev(), 7, "s")]
    assert len(a) == 7 * len(run.CAP)
    sj = run.second_judge_rows(dev())
    assert {r["slice"] for r in sj} == set(run.V2["second_judge"]["types"])


def test_truncation_counted_per_model_and_type(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "DIR", tmp_path)
    rows = dev()
    code = [r for r in rows if r["slice"] == "code"][:3]
    summ = [r for r in rows if r["slice"] == "summarization"][:2]
    d = {code[0]["id"]: {"text": "x", "stop": "max_tokens", "pass": False},
         code[1]["id"]: {"text": "x", "stop": "end_turn", "pass": True},
         code[2]["id"]: {"text": "x", "stop": "end_turn", "pass": False},
         summ[0]["id"]: {"text": "x", "stop": "max_tokens", "opus_judge": {"pass": True}},
         summ[1]["id"]: {"text": "x", "stop": "end_turn", "opus_judge": {"pass": False}}}
    run.save("dev_v2", "opus-5.5:medium", d)
    t = run.truncation_table("dev_v2", rows, ["opus-5.5:medium", "sonnet-5.5:medium"])
    assert t["opus-5.5:medium"]["code"] == {"n": 3, "truncated": 1, "pass": 1}
    assert t["opus-5.5:medium"]["summarization"] == {"n": 2, "truncated": 1, "pass": 1}
    assert t["sonnet-5.5:medium"] == {}
    run.report("dev_v2", rows, ["opus-5.5:medium"])
    assert json.loads((tmp_path / "dev_v2" / "truncation.json").read_text())["opus-5.5:medium"]["code"]["truncated"] == 1


def test_estimator_plans_use_equal_caps_and_manifest_counts():
    e = json.loads((evalsets.DATA_DIR / "estimate.datasets_v2.json").read_text())
    assert e["plans"]["left_usd"] == 43.95
    for name, v in e["plans"]["plans"].items():   # every plan includes the original-4-types held-out run
        assert any(x.startswith("ORIGINAL held-out") for x in v["parts"]), name
    assert any(k.startswith("D ") for k in e["plans"]["plans"])
    for c in e["cells"].values():
        for s, v in c["per_type"].items():
            assert v["cap"] == run.CAP[s]


def test_crosscheck_auc_and_kappa():
    assert run.auc([0.9, 0.8], [0.1, 0.2]) == 1.0 and run.auc([0.1], [0.9]) == 0.0
    assert run.kappa([True, False, True], [True, False, True]) == 1.0
    assert run.auc([], [0.1]) is None


def test_headline_estimate_matches_pr5_and_adds_sonnet():
    h = json.loads((evalsets.DATA_DIR / "generic" / "heldout_v2.headline.estimate.json").read_text())
    f = json.loads((evalsets.DATA_DIR / "generic" / "heldout_v2.estimate.json").read_text())
    pr5 = next(t for t in f["table"] if t["answers"] == "routed + always-Opus baseline" and t["judging"] == "opus_only")
    a = h["arms"]
    assert abs(a["routed Sonnet 5.5 medium@0.98"]["typical"] + a["always-Opus 5.5 medium"]["typical"]
               - pr5["typical_usd"]) < 0.01
    assert a["always-Sonnet 5.5 medium"]["typical"] > 0 and h["heldout_v2_n"] == f["heldout_v2_n"]
