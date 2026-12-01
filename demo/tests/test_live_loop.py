"""Feedback loops (A offline retune, B online), $0: Bedrock and both judges are fakes."""
from __future__ import annotations

import json

import pytest

from routing_demo.harness import live_loop as LL
from routing_demo.harness import live_run as L
from routing_demo.routers import live_cascade as lc
from routing_demo.routers import router_replay as rr
from test_live_run import fake  # noqa: F401 - shared fixture


@pytest.mark.parametrize("point", ["L50", "L80"])
def test_offline_retune_on_dev150_reproduces_frozen_v3(point):
    for ds, _ in rr.DATASETS:
        f = rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v3.json")["router"]
        ev = LL.category_evidence(ds)
        pol = LL.lambda_policy(ev, f["lambda_usd_per_1000_answers_per_point"][point])
        for c, e in ev.items():
            if e["n"] < 5:
                pol[c] = f["routers"]["gold"][point]["dataset_level_choice"]
        assert pol == f["routers"]["gold"][point]["policy"], ds


def test_retune_versions_and_extra_items_move_the_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(LL, "LOOP", tmp_path / "loop")
    assert LL.main(["retune", "--router", "v3"]) == 0
    v1 = json.loads((tmp_path / "loop" / "v3.v1.frozen.json").read_text())
    assert v1["parent_sha256"] is None and v1["version"] == 1
    assert LL.main(["retune", "--router", "v3"]) == 0  # same eval set: no new version
    assert not (tmp_path / "loop" / "v3.v2.frozen.json").exists()
    # 60 new eval items where Luna fails and Opus passes in one ARC category: that category must move off Luna
    cat = next(c for c, a in v1["policy"]["arc"].items() if a == "luna")
    extra = tmp_path / "extra.jsonl"
    extra.write_text("".join(json.dumps({"dataset": "arc", "cat": cat, "p_luna": 0, "p_sonnet": 1, "p_opus": 1,
                                         "c_luna": 0.00003, "c_sonnet": 0.0017, "c_opus": 0.004}) + "\n" for _ in range(60)))
    assert LL.main(["retune", "--router", "v3", "--extra", str(extra), "--trigger", "new eval items"]) == 0
    v2 = json.loads((tmp_path / "loop" / "v3.v2.frozen.json").read_text())
    assert v2["parent_sha256"] == v1["router_config_sha256"] and v2["policy"]["arc"][cat] != "luna"


def _fake_judges(monkeypatch, verdict):
    def j(name, prompt, answer, cl):
        return {"model": name, "verdict": verdict(name, answer), "cost_usd": 0.001, "latency_ms": 1.0, "raw": ""}
    monkeypatch.setattr(LL, "judge", j)


def test_v3_online_moves_a_category_up_when_judges_agree_it_fails(fake, monkeypatch):  # noqa: F811
    _fake_judges(monkeypatch, lambda name, answer: "FAIL")
    args = ["run", "--router", "v3_online", "--datasets", "clinc", "--run", "o", "--run-cap", "50", "--confirm-paid"]
    assert LL.main(args) == 0
    ev = L.read_jsonl(L.run_dir("o") / "v3_online" / "policy_events.jsonl")
    assert ev and all(LL.TIERS.index(e["to"]) == LL.TIERS.index(e["from"]) + 1 for e in ev)
    recs = L.read_jsonl(L.rec_path("o", "v3_online", "clinc"))
    assert len(recs) == len(rr.heldout_ids("clinc")) and all(r["judge_usd"] > 0 for r in recs)
    assert LL.main(args) == 0  # complete: $0


def test_disagreeing_judges_give_no_signal(fake, monkeypatch):  # noqa: F811
    _fake_judges(monkeypatch, lambda name, answer: "PASS" if name == "opus" else "FAIL")
    assert LL.main(["run", "--router", "v3_online", "--datasets", "clinc", "--run", "d", "--run-cap", "50",
                    "--confirm-paid"]) == 0
    assert not L.read_jsonl(L.run_dir("d") / "v3_online" / "policy_events.jsonl")
    recs = L.read_jsonl(L.rec_path("d", "v3_online", "clinc"))
    assert all(r["judges"]["signal"] is None and r["judges"]["escalate_to"] for r in recs)


def test_cascade_online_raises_tau_when_released_answers_fail(fake, monkeypatch):  # noqa: F811
    lc.freeze({"n": 1, "always_sonnet_accuracy": 0.0, "grid": []},
              {"tau1": 0.6, "tau2": 0.6, "accuracy": 0.0, "usd_per_item": 0.0, "meets_rule": True})
    _fake_judges(monkeypatch, lambda name, answer: "FAIL")
    assert LL.main(["run", "--router", "cascade_online", "--datasets", "arc", "--run", "c", "--run-cap", "50",
                    "--confirm-paid"]) == 0
    ev = L.read_jsonl(L.run_dir("c") / "cascade_online" / "policy_events.jsonl")
    assert ev and all(e["to"] > e["from"] for e in ev) and max(e["to"] for e in ev) <= LL.TAU_MAX


def test_online_refuses_without_confirmation(fake):  # noqa: F811
    with pytest.raises(SystemExit):
        LL.main(["run", "--router", "v3_online", "--run-cap", "5"])
