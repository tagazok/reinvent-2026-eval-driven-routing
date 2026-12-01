"""Event-driven router tests. No model calls: synthetic recorded data, or the recorded dev files on disk ($0)."""
import json
import random

import pytest

from routing_demo.routers.per_type import event_router as er
from routing_demo.core import evalsets
from routing_demo.core import models
from routing_demo.routers.per_type.dynamic_router import DynamicRouter, Params
from routing_demo.routers.per_type.events import EventBus, EventLog, fold_policy, validate

TYPES = er.TYPES


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a test tried to create a Bedrock client")
    monkeypatch.setattr(models, "client", boom)


def params(**kw):
    base = dict(types=TYPES, cheap_tier={k: "small" for k in TYPES}, strong_tier="large",
                t_init={k: 0.5 for k in TYPES}, window=4, min_samples=4, cooldown=1, step=0.1, explore_rate=0.0,
                judge_rate=1.0, t_max=0.9)
    base.update(kw)
    return Params(**base)


def synthetic(n=12, nova_pass=False, lj_pass=False, typ="reasoning"):
    rows = [{"id": f"r{i}", "slice": typ, "prompt": "p"} for i in range(n)]
    dec = {r["id"]: {"pred": typ, "conf": 0.95} for r in rows}
    bench, lj = {}, {}
    for r in rows:
        bench[f"{r['id']}:small"] = {"cost_usd": 0.001, "latency_ms": 1, "output_tokens": 5, "pass": nova_pass}
        bench[f"{r['id']}:large"] = {"cost_usd": 0.1, "latency_ms": 1, "output_tokens": 50, "pass": True}
        lj[f"{r['id']}:small"] = {"pass": lj_pass, "cost_usd": 0.0001, "type": typ}
        lj[f"{r['id']}:large"] = {"pass": True, "cost_usd": 0.0001, "type": typ}
    return rows, dec, er.Recorded("dev", bench=bench, lj=lj)


AGREE_OK = {k: {"agreement_vs_sol": 0.9, "n": 100} for k in TYPES}
AGREE_LOW = {k: {"agreement_vs_sol": 0.6, "n": 100} for k in TYPES}


def test_schema_rejects_bad_events():
    with pytest.raises(ValueError):
        validate({"event": "Nope"})
    with pytest.raises(ValueError):
        validate({"event": "PolicyUpdated", "type": "faq"})
    ev = dict(event="JudgmentRecorded", request_id="x", step=1, tier="small", type="faq", judge="final",
              judge_id="sol", verdict=True, cost_usd=0.0, weight=1.0, used_for="learning")
    with pytest.raises(ValueError):          # the final vote may never be a learning signal
        validate(ev)
    validate({**ev, "used_for": "score"})
    with pytest.raises(ValueError):
        validate({**ev, "used_for": "score", "label": "leak"})   # unknown field


def test_learning_verdicts_raise_threshold_and_log_replays(tmp_path):
    rows, dec, rec = synthetic(nova_pass=False, lj_pass=False)
    path = tmp_path / "log.jsonl"
    log = er.run(rows, dec, rec, params(), 0.5, {k: "dynamic" for k in TYPES}, AGREE_OK, EventLog(path, run="t"))
    ups = log.of("PolicyUpdated")
    assert ups and all(e["new"] > e["old"] for e in ups) and "< floor" in ups[0]["reason"]
    assert log.final_T["reasoning"] == 0.9 and "clamped" in ups[-1]["reason"]
    # the JSONL file alone rebuilds the router state (projection)
    events = EventLog.read(path)
    t, learning = fold_policy(events, {k: 0.5 for k in TYPES})
    assert t == log.final_T and learning["reasoning"] is True
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))


def test_final_and_escalation_verdicts_never_move_threshold():
    bus = EventBus()
    r = er.EventRouter(params(), {k: "dynamic" for k in TYPES}, 0.5, bus, random.Random(1), require_agreement=False)
    for i in range(10):
        for used, judge in (("score", "final"), ("escalation", "learning")):
            bus.publish("JudgmentRecorded", request_id=f"x{i}", step=i, tier="small", type="faq", judge=judge,
                        judge_id="j", verdict=False, cost_usd=0.0, weight=1.0, used_for=used)
    assert r.dyn.t["faq"] == 0.5 and not bus.log.of("PolicyUpdated")


def test_gate_consumer_falls_back_to_static():
    bus = EventBus()
    r = er.EventRouter(params(), {k: "dynamic" for k in TYPES}, 0.7, bus, random.Random(1))
    assert r.effective("faq") == "static"            # no agreement measured yet: no learning
    er.publish_agreement(bus, {"faq": {"agreement_vs_sol": 0.86, "n": 50}, "reasoning": {"agreement_vs_sol": 0.84, "n": 50}})
    g = {e["type"]: e for e in bus.log.of("GateChanged")}
    assert g["faq"]["learning"] and not g["reasoning"]["learning"] and "static rule" in g["reasoning"]["reason"]
    assert r.effective("faq") == "dynamic" and r.effective("reasoning") == "static"
    assert r.route(1, "q", "reasoning", 0.69).tier == "large" and r.route(2, "q2", "reasoning", 0.71).tier == "small"
    # re-measured above the gate -> learning switched on, one GateChanged event
    n = len(bus.log.of("GateChanged"))
    er.publish_agreement(bus, {"reasoning": {"agreement_vs_sol": 0.9, "n": 50}})
    assert len(bus.log.of("GateChanged")) == n + 1 and r.effective("reasoning") == "dynamic"


def test_cascade_escalates_and_counts_both_costs():
    rows, dec, rec = synthetic(n=3, nova_pass=False, lj_pass=False)
    log = er.run(rows, dec, rec, params(), 0.5, {k: "cascade" for k in TYPES}, AGREE_OK)
    s = er.summarize(log)["ALL"]
    assert s["escalated"] == 3 and s["quality"] == 1.0 and s["tiers"] == {"large": 3}
    assert s["cost_candidate"] == pytest.approx(3 * 0.101) and s["cost_judge"] == pytest.approx(3 * 0.0001)
    # low agreement -> cascade is judge-dependent -> static rule, no escalation
    log2 = er.run(rows, dec, rec, params(), 0.5, {k: "cascade" for k in TYPES}, AGREE_LOW)
    assert er.summarize(log2)["ALL"]["escalated"] == 0 and not log2.of("Escalated")


def test_static_policy_with_own_threshold():
    rows, dec, rec = synthetic(n=2)
    log = er.run(rows, dec, rec, params(), 0.5, {k: "static:0.96" for k in TYPES}, None)
    assert {e["tier"] for e in log.of("RequestRouted")} == {"large"}


def test_floor_by_type():
    r = DynamicRouter(params(floor_by_type={"faq": 0.5}, judge_rate=1.0))
    for _ in range(4):
        r.feedback("faq", "small", True)
        r.feedback("faq", "small", False)
    assert r.t["faq"] == 0.5            # 50% >= per-type floor 0.5 (and <= floor+margin): no move
    for _ in range(4):
        r.feedback("extraction", "small", False)
    assert r.t["extraction"] > 0.5


DEV_FILES = [evalsets.BENCHMARK_OUT["dev"], evalsets.DATA_DIR / "learning_judge.dev.json",
             evalsets.DATA_DIR / "router_decisions.dynamic.dev.json", evalsets.DATA_DIR / "agreement.dev.json"]


@pytest.mark.skipif(not all(p.exists() for p in DEV_FILES), reason="recorded dev run not on disk")
def test_event_pipeline_reproduces_simulate_on_recorded_dev():
    from routing_demo.routers.per_type import simulate
    stream, dec, rec, p, st, agr = er.dev_context("dev")
    gated, _ = simulate.apply_gate(p, st, True)
    _, ref = simulate.run(stream, dec, simulate.ReplayBackend("dev", False), gated, st)
    for strat, pol in er.STRATEGY_POLICIES.items():
        log = er.run(stream, dec, rec, p, st,
                     {k: pol for k in TYPES}, agr)
        s = er.summarize(log)["ALL"]
        r = ref[strat]
        assert s["quality"] == pytest.approx(r["quality"]) and s["cost_candidate"] == pytest.approx(r["cost_candidate"])
        assert s["cost_judge"] == pytest.approx(r["cost_judge"]) and s["judged"] == r["judged"]
        if r["final_T"]:
            assert log.final_T == r["final_T"]


@pytest.mark.skipif(not all(p.exists() for p in DEV_FILES), reason="recorded dev run not on disk")
def test_dev_coverage_complete():
    c = er.coverage("dev")
    assert c["complete"] and c["answers"] == 720


def test_heldout_refused():
    from routing_demo.routers.per_type import prompt_fix
    from routing_demo.routers.per_type import whatif
    with pytest.raises(SystemExit):
        er.dev_context("heldout")
    with pytest.raises(SystemExit):
        prompt_fix.plan("heldout")
    with pytest.raises(SystemExit):
        prompt_fix.run(False, 1, 0)        # no --confirm-paid -> refused before any call
    assert whatif.TYPES == TYPES


def test_prompt_variant_by_predicted_type():
    base = models.system_prompt("small", "general")
    assert models.system_prompt("small", "general", "reasoning") == base         # no variant: unchanged
    v = models.system_prompt("small", "general", "reasoning", "v2")
    assert "Final answer: <number>" in v and "{business}" not in v
    o = models.system_prompt("large", "banking", "out_of_scope", "v2")
    assert "bank" in o and "can't help" in o
    assert models.system_prompt("small", "banking", "faq", "v2") == models.system_prompt("small", "banking")


def test_cross_family_sample_includes_same_family(monkeypatch):
    from routing_demo.routers.per_type import prompt_fix
    cfg = json.loads(json.dumps(models.CONFIG))
    cfg["judge"]["family"] = "Amazon"                  # pretend the final judge were an Amazon model
    monkeypatch.setattr(prompt_fix, "CONFIG", cfg)
    keys = [f"r{i}:{t}" for i in range(10) for t in ("small", "large")]
    s = prompt_fix.cross_sample(keys, 3)
    assert {k for k in keys if k.endswith(":small")} <= set(s) and len(s) == 13
    monkeypatch.setattr(prompt_fix, "CONFIG", models.CONFIG)
    assert prompt_fix.families()["same_family_as_final_judge"] == []      # today: Nova=Amazon, Opus=Anthropic, Sol=OpenAI
