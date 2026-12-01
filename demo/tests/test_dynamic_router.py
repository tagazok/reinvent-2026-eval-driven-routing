"""Controller + harness tests. No model calls: mocked judge / mock backend only."""
import copy
import random

import pytest

from routing_demo.core import evalsets
from routing_demo.routers.per_type import dynamic_router, simulate
from routing_demo.routers.per_type.dynamic_router import DynamicRouter, Params

CHEAP = {"faq": "small", "extraction": "medium", "reasoning": "medium", "out_of_scope": "small"}


def params(**kw):
    base = dict(types=list(CHEAP), cheap_tier=CHEAP, strong_tier="large", t_init={k: 0.45 for k in CHEAP},
                window=10, min_samples=10, cooldown=1, step=0.02, explore_rate=0.0, judge_rate=1.0)
    base.update(kw)
    return Params(**base)


def test_config_defaults_load():
    p = Params.from_config()
    assert (p.t_min, p.t_max, p.floor, p.judge_rate, p.explore_rate) == (0.30, 0.70, 0.90, 0.10, 0.05)
    assert set(p.types) == set(CHEAP) and p.strong_tier == "large"
    # Luca 2026-10-31: Nova Micro is the cheap tier for every type, Opus 5.5 the strong tier
    assert set(p.cheap_tier.values()) == {"small"}
    from routing_demo.core.models import CONFIG
    assert CONFIG["models"]["small"]["id"] == "us.amazon.nova-micro-v1:0"
    assert CONFIG["models"]["large"]["id"] == "us.anthropic.claude-opus-5-5"
    assert CONFIG["eval_tiers"] == ["small", "large"] and CONFIG["aws_profile"] == "hero-main"


def test_threshold_rule():
    r = DynamicRouter(params())
    assert r.decide("faq", 0.45).tier == "small"
    assert r.decide("faq", 0.449).tier == "large"
    assert r.decide("reasoning", 0.9).tier == "medium"
    assert r.decide("unknown-type", 0.99).tier == "large"


def test_step_up_and_clamp_at_t_max():
    r = DynamicRouter(params())
    for _ in range(400):
        r.feedback("faq", "small", False)          # mocked judge: always FAIL
    assert r.t["faq"] == 0.70                      # clamped
    steps = [round(b - a, 6) for _, k, a, b in r.moves if k == "faq"]
    assert all(s == 0.02 for s in steps[:-1]) and 0 < steps[-1] <= 0.02
    assert r.t["extraction"] == 0.45               # other types untouched


def test_step_down_and_clamp_at_t_min():
    r = DynamicRouter(params())
    for _ in range(400):
        r.feedback("faq", "small", True)           # always PASS > floor + margin
    assert r.t["faq"] == 0.30


def test_dead_band_and_min_samples():
    r = DynamicRouter(params(window=20, min_samples=20))
    for i in range(19):
        r.feedback("faq", "small", False)
    assert r.t["faq"] == 0.45                      # not enough samples yet
    r2 = DynamicRouter(params(window=100, min_samples=100))
    for i in range(1000):                          # exactly 92% pass in every window: dead band
        r2.feedback("faq", "small", (i % 100) >= 8)
    assert r2.t["faq"] == 0.45 and not r2.moves


def test_cooldown_spaces_moves():
    r = DynamicRouter(params(cooldown=5))
    for _ in range(60):
        r.feedback("faq", "small", False)
    gaps = [b[0] - a[0] for a, b in zip(r.moves, r.moves[1:])]
    assert gaps and all(g >= 5 for g in gaps)


def test_strong_tier_verdicts_do_not_move_t():
    r = DynamicRouter(params())
    for _ in range(100):
        r.feedback("faq", "large", False)
        r.feedback("faq", "medium", False)         # not faq's cheap tier either
    assert r.t["faq"] == 0.45 and not r.moves


def test_clamp_initial_values():
    r = DynamicRouter(params(t_init={"faq": 0.1, "extraction": 0.9, "reasoning": 0.5, "out_of_scope": 0.5}))
    assert r.t["faq"] == 0.30 and r.t["extraction"] == 0.70


def test_exploration_and_judge_rates():
    r = DynamicRouter(params(explore_rate=0.05, judge_rate=0.10, judge_explored=True), random.Random(7))
    ds = [r.decide("faq", 0.9) for _ in range(20000)]
    ex = sum(d.explored for d in ds) / len(ds)
    assert 0.045 < ex < 0.055
    assert all(d.tier == "large" and d.chosen == "small" for d in ds if d.explored)
    assert all(d.judge for d in ds if d.explored)
    jr = sum(d.judge for d in ds if not d.explored) / sum(not d.explored for d in ds)
    assert 0.09 < jr < 0.11
    low = [r.decide("faq", 0.1) for _ in range(5000)]   # below T: explores DOWN to the cheap tier
    assert all(d.tier == "small" for d in low if d.explored) and any(d.explored for d in low)


def test_seeded_reproducible():
    a = [DynamicRouter(params(explore_rate=0.05, judge_rate=0.1), random.Random(1)).decide("faq", 0.5)
         for _ in range(1)]
    r1, r2 = (DynamicRouter(params(explore_rate=0.05, judge_rate=0.1), random.Random(1)) for _ in range(2))
    assert [r1.decide("faq", 0.5) for _ in range(500)] == [r2.decide("faq", 0.5) for _ in range(500)] and a


def test_latency_fallback_is_a_stub():
    with pytest.raises(NotImplementedError):
        DynamicRouter(params(latency_fallback={"enabled": True}))


# ------------------------------------------------------------------ no label leakage
def test_controller_rejects_items_and_dicts():
    r = DynamicRouter(params())
    item = evalsets.load("dev")[0]
    with pytest.raises(TypeError):
        r.decide(item, 0.9)
    with pytest.raises(TypeError):
        r.decide("faq", item)
    with pytest.raises(TypeError):
        r.feedback("faq", "small", item)


def test_controller_module_does_not_touch_datasets():
    src = open(dynamic_router.__file__).read()
    for bad in ("evalsets", "expected", "jsonl", "\"slice\"", "['slice']", "source"):
        assert bad not in src.split('"""', 2)[2], bad


class _ById:
    """Backend wrapper: answers/scores from the ORIGINAL items, so poisoned labels only reach the router path."""
    def __init__(self, inner, originals):
        self.inner, self.orig = inner, {r["id"]: r for r in originals}

    def respond(self, item, tier):
        return self.inner.respond(self.orig[item["id"]], tier)

    def final_pass(self, item, tier):
        return self.inner.final_pass(self.orig[item["id"]], tier)

    def judge_free(self, prompt, resp, type_):
        return self.inner.judge_free(prompt, resp, type_)


def _run(rows, originals, seed=5):
    dec = simulate.mock_decisions(originals, seed)
    p = Params.from_config(seed=seed)
    log, summ = simulate.run(rows, dec, _ById(simulate.MockBackend(seed), originals), p, 0.45, ("dynamic",))
    return [(r["tier"], r["judged"], r["explored"], tuple(r[f"T_{k}"] for k in simulate.TYPES)) for r in log], summ


def test_poisoned_labels_do_not_change_routing():
    rows = simulate.order(evalsets.load("dev"), "stream", 5)
    poisoned = copy.deepcopy(rows)
    rnd = random.Random(0)
    for r in poisoned:
        r["slice"] = rnd.choice(["faq", "reasoning", "extraction", "out_of_scope"])
        r["expected"] = "POISON"
        r["rubric"] = "POISON"
        r["domain"] = "POISON"
        r["cluster"] = "POISON"
    a, sa = _run(rows, rows)
    b, sb = _run(poisoned, rows)
    assert a == b
    assert sa["dynamic"]["final_T"] == sb["dynamic"]["final_T"]


def test_learning_judge_gets_no_reference(monkeypatch, tmp_path):
    calls = []
    from routing_demo.routers.per_type import learning_judge
    monkeypatch.setattr(learning_judge, "judge", lambda req, ans, t: calls.append((req, ans, t)) or
                        {"pass": True, "raw": '{"correct": true}', "in": 10, "out": 5, "cost_usd": 3e-6})
    b = simulate.ReplayBackend.__new__(simulate.ReplayBackend)
    b.jf, b.jf_path, b.allow, b.judge_calls, b.judged = {}, tmp_path / "lj.json", True, 0, set()
    v, c = b.judge_free("p", simulate.Resp("answer", 0.0, 0.0, "x:small"), "extraction")
    assert calls == [("p", "answer", "extraction")] and v is True and c == 3e-6
    assert b.jf["x:small"]["type"] == "extraction"
    text = learning_judge.prompt_for("req", "ans", "extraction")
    assert "Reference" not in text and "req" in text and "ans" in text
    from routing_demo.core import models
    assert models.LABEL_FREE_RUBRIC.keys() == set(simulate.TYPES)
    assert all("Reference" not in models.RUBRICS[v] for v in models.LABEL_FREE_RUBRIC.values())


def test_learning_judge_config_is_another_family():
    from routing_demo.core.models import CONFIG
    lj = CONFIG["learning_judge"]
    assert lj["family"] not in ("Qwen", "Amazon", "Anthropic", "OpenAI")
    assert lj["id"] not in {CONFIG["judge"]["id"], *(m["id"] for m in CONFIG["models"].values())}
    assert float(lj["in"]) > 0 and float(lj["out"]) > 0 and "Price List" in lj["price_source"]


def test_learning_judge_parse():
    from routing_demo.routers.per_type import learning_judge as lj
    assert lj.parse('{"correct": true}') is True
    assert lj.parse('blah {"correct": false} trailing') is False
    assert lj.parse("no json here") is None


def test_gold_pass_gsm8k_and_cuad():
    from routing_demo.routers.per_type import learning_judge as lj
    g = {"source": "gsm8k", "expected": "1900"}
    assert lj.gold_pass(g, "so the answer is 1,900") is True
    assert lj.gold_pass(g, "1900 then 12") is False
    c = {"source": "cuad", "expected": '{"clauses": ["The Licensee shall pay royalties."]}'}
    assert lj.gold_pass(c, '{"clauses": ["the licensee shall pay royalties"]}') is True
    assert lj.gold_pass(c, '{"clauses": []}') is False
    e = {"source": "cuad", "expected": '{"clauses": []}'}
    assert lj.gold_pass(e, '{"clauses": []}') is True and lj.gold_pass(e, '{"clauses": ["x"]}') is False
    assert lj.gold_pass({"source": "banking77", "expected": "card_arrival"}, "anything") is None


def test_uniform_judge_sample_no_uncertainty_filter():
    # DECISIONS.md 19 filter dropped (2026-10-31): low confidence does NOT force judging
    r = DynamicRouter(params(judge_rate=0.1, explore_rate=0.0), random.Random(1))
    unc = [r.decide("faq", 0.3) for _ in range(4000)]
    judged = [d for d in unc if d.judge]
    assert 0.07 < len(judged) / len(unc) < 0.13
    assert all(abs(d.weight - 10.0) < 1e-9 for d in judged)
    assert not hasattr(r.p, "filter_enabled")


def test_hajek_mean_reweights_window():
    r = DynamicRouter(params(window=10, min_samples=100))
    for _ in range(4):
        r.feedback("faq", "small", True, 1.0)       # explored items, judged with pi = 1
    r.feedback("faq", "small", False, 20.0)         # one sampled failure at pi = 0.05 stands for 20 items
    assert abs(r.quality("faq") - 4 / 24) < 1e-9
    with pytest.raises(TypeError):
        r.feedback("faq", "small", True, 0.0)


def test_static_types_gate_bypasses_learning():
    r = DynamicRouter(params(static_types={"faq": 0.6}, window=5, min_samples=5, cooldown=1))
    d = r.decide("faq", 0.65)
    assert d.static and d.tier == "small" and not d.judge and not d.explored
    assert r.decide("faq", 0.55).tier == "large"
    for _ in range(20):
        r.feedback("faq", "small", False)
    assert r.t["faq"] == 0.45 and not r.moves


def test_budget_ledger_refuses(monkeypatch, tmp_path):
    from routing_demo.core import models
    monkeypatch.setenv("DEMO_SPEND_LEDGER", str(tmp_path / "ledger.jsonl"))
    monkeypatch.setenv("DEMO_BUDGET_USD", "1.0")
    models.record_spend("m", 0.7, "test", 1, 1)
    models.check_budget(0.2)
    with pytest.raises(SystemExit):
        models.check_budget(0.4)
    assert abs(models.spent_usd() - 0.7) < 1e-12 and models.spend_by()["test"] == 0.7


def test_stress_burst_is_confident_and_wrong_on_cheap():
    rows = evalsets.load("dev")
    dec = simulate.get_decisions("mock", "dev", rows, 7)
    be = simulate.make_backend("mock", "dev", 7)
    order, info = simulate.stress_order(rows, dec, be, 7, 0.8)
    burst = [r for r in order if r["source"] == "gsm8k"]
    assert len(burst) == info["burst"] > 0
    assert all(dec[r["id"]]["conf"] >= 0.8 and not be.final_pass(r, "small") for r in burst)
    assert order[0]["source"] == "banking77" and order[-1]["source"] == "banking77"


def test_replay_without_allow_calls_refuses_to_call(tmp_path):
    b = simulate.ReplayBackend.__new__(simulate.ReplayBackend)
    b.jf, b.jf_path, b.allow, b.judge_calls, b.judged = {}, tmp_path / "jf.json", False, 0, set()
    with pytest.raises(SystemExit):
        b.judge_free("p", simulate.Resp("a", 0, 0, "x:small"), "faq")


# ------------------------------------------------------------------ harness
def test_harness_same_order_and_decide_before_feedback():
    rows = evalsets.load("dev")
    s1, s2 = simulate.order(rows, "stream", 3), simulate.order(rows, "stream", 3)
    assert [r["id"] for r in s1] == [r["id"] for r in s2] and len(s1) == len(rows)
    log, summ = simulate.run(s1, simulate.mock_decisions(rows, 3), simulate.MockBackend(3),
                             Params.from_config(seed=3, feedback_delay=10), 0.45)
    for s in ("always_small", "always_large", "static", "dynamic"):
        assert [r["id"] for r in log if r["strategy"] == s] == [r["id"] for r in s1]
    assert summ["always_small"]["tiers"] == {"small": len(rows)}
    assert summ["always_large"]["tiers"] == {"large": len(rows)}
    assert summ["always_small"]["cost_running"] < summ["dynamic"]["cost_running"] < summ["always_large"]["cost_running"]


def test_shift_scenario_shape():
    rows = evalsets.load("heldout")
    s = simulate.order(rows, "shift", 1)
    src = [r["source"] for r in s]
    i, j = src.index("gsm8k"), len(src) - src[::-1].index("gsm8k")
    assert set(src[:i]) == {"banking77"} and set(src[i:j]) == {"gsm8k"} and set(src[j:]) == {"banking77"}
    assert j - i == 150 and len(s) == 600


def test_tune_refuses_heldout():
    class A:
        set, backend, seed = "heldout", "mock", 1
    with pytest.raises(SystemExit, match="refused"):
        simulate.tune(A())


# ------------------------------------------------------------------ cost accounting + prices
def test_costs_include_judge_and_setup():
    rows = simulate.order(evalsets.load("dev"), "stream", 4)
    setup = {"static": {"total": 3.0}, "dynamic": {"total": 5.0}}
    log, summ = simulate.run(rows, simulate.mock_decisions(rows, 4), simulate.MockBackend(4),
                             Params.from_config(seed=4), 0.45, setup=setup)
    n = len(rows)
    for s, v in summ.items():
        rs = [r for r in log if r["strategy"] == s]
        assert v["cost_running"] == pytest.approx(v["cost_candidate"] + v["cost_judge"])
        assert v["cost_judge"] == pytest.approx(sum(r["cost_judge"] for r in rs))
        assert rs[-1]["cum_total_offset"] == pytest.approx(v["cost_total_with_setup"])
        assert rs[-1]["cum_total_amortised"] == pytest.approx(v["cost_total_with_setup"])   # fully amortised at N
        assert rs[0]["cum_total_amortised"] == pytest.approx(rs[0]["cum_running"] + setup.get(s, {"total": 0})["total"] / n)
    assert summ["dynamic"]["cost_judge"] > 0 and summ["dynamic"]["judged"] > 0
    assert all(summ[s]["cost_judge"] == 0 for s in ("always_small", "always_large", "static"))
    assert summ["static"]["setup"]["total"] == 3.0 and summ["always_small"]["setup"]["total"] == 0.0
    assert summ["dynamic"]["first_move_step"] is None or summ["dynamic"]["first_move_step"] >= 1


def test_always_small_uses_cheap_tier_map():
    rows = evalsets.load("dev")[:50]
    p = Params.from_config(seed=1, cheap_tier={"faq": "small", "extraction": "medium", "reasoning": "medium",
                                               "out_of_scope": "small"})
    dec = simulate.mock_decisions(rows, 1)
    log, _ = simulate.run(rows, dec, simulate.MockBackend(1), p, 0.45, ("always_small",))
    assert all(r["tier"] == p.cheap_tier[dec[r["id"]]["pred"]] for r in log)


def test_placeholder_prices_block_paid_and_cost_runs(monkeypatch):
    import copy as _c
    from routing_demo.core import models
    cfg = _c.deepcopy(models.CONFIG)
    cfg["judge"]["in"] = None
    monkeypatch.setattr(models, "CONFIG", cfg)
    with pytest.raises(SystemExit, match="refused"):
        models.require_prices(["small"])
    with pytest.raises(SystemExit, match="refused"):
        models.judge("p", "a", "faq")                  # refuses before any client/network use
    cfg2 = _c.deepcopy(models.CONFIG)
    cfg2["judge"]["in"] = 4.0
    cfg2["models"]["large"]["in"] = None
    monkeypatch.setattr(models, "CONFIG", cfg2)
    with pytest.raises(SystemExit, match="refused"):
        models.ask("large", "hello")


def test_judge_price_matches_documented_source():
    from routing_demo.core.models import CONFIG
    j = CONFIG["judge"]
    assert j["id"].startswith("global.") and (j["in"], j["out"]) == (4.0, 20.0)   # Global CRIS row of the model card
    assert (CONFIG["models"]["large"]["in"], CONFIG["models"]["large"]["out"]) == (4.4, 22.0)  # us. = geo rate
    assert (CONFIG["models"]["small"]["in"], CONFIG["models"]["small"]["out"]) == (0.035, 0.14)


def test_mock_tune_tradeoff_grid(capsys):
    class A:
        set, backend, seed = "dev", "mock", 20261202
    rec = simulate.tune(A())
    assert {r["judge_rate"] for r in rec["grid"]} == {0.1, 0.2, 0.3}
    assert all("filter" not in r for r in rec["grid"])
    assert {r["min_samples"] for r in rec["grid"]} >= {5, 10, 15}
    assert all(r["total_cost"] == pytest.approx(r["candidate_cost"] + r["judge_cost"]) for r in rec["grid"])
    assert not simulate.TUNED.exists() or "mock" not in simulate.TUNED.read_text()  # mock never writes params
    assert "SIMULATED" in capsys.readouterr().out
