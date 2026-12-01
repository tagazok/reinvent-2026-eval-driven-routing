"""Small candidates (matrix math, refusals, family flags) and policy-selection CV (folds, bootstrap). No model calls."""
import pytest

from routing_demo.harness import candidates as cd
from routing_demo.core import models
from routing_demo.routers.per_type import select_policy as sp

TOK = {s: {t: {"n": 1, "in": 100, "out": 50, "j_in": 200, "j_out": 40, "lj_in": 300, "lj_out": 10}
           for t in ("small", "large")} for s in cd.DEV_N}


def _m(**kw):
    base = {"key": "x", "id": "x", "base_model_id": "x", "family": "Google", "in": 1.0, "out": 2.0,
            "availability": {"status": "invocable", "detail": ""}, "model_max_output_tokens": None,
            "reasoning": {"control": "none", "levels": ["none"], "default": "none"}}
    return {**base, **kw}


def test_matrix_math_answerer_and_judge():
    m = _m()
    e = cd.estimate(m, "none", "answerer", "dev", TOK)
    assert e["calls"] == 360
    assert e["candidate"] == pytest.approx(360 * (100 * 1 + 50 * 2) / 1e6)
    jc, lj = models.CONFIG["judge"], models.CONFIG["learning_judge"]
    over = 360 * ((200 * jc["in"] + 40 * jc["out"]) + (300 * lj["in"] + 10 * lj["out"])) / 1e6
    assert e["eval_overhead"] == pytest.approx(over)
    assert e["per_1k_reasoning"] == pytest.approx(360 * 1000 * 2 / 1e6)
    j = cd.estimate(m, "none", "judge", "heldout", TOK)
    assert j["calls"] == 2 * 1350
    assert j["candidate"] == pytest.approx(2700 * (300 * 1 + 10 * 2) / 1e6)
    assert j["eval_overhead"] == 0


def test_reasoning_tokens_raise_cost_and_caps_bound_worst():
    m = _m(reasoning={"control": "oss_effort", "levels": ["low", "high"], "default": "medium"})
    lo, hi = (cd.estimate(m, lv, "answerer", "dev", TOK) for lv in ("low", "high"))
    assert hi["typical"] > lo["typical"] and hi["worst"] >= hi["typical"]
    m2 = _m(reasoning={"control": "nova2", "levels": ["high"], "default": "off"}, model_max_output_tokens=64000)
    assert cd.estimate(m2, "high", "answerer", "dev", TOK)["max_tokens"] == 64000


def test_same_family_flags_and_cross_overhead():
    assert any("SAME FAMILY AS FINAL JUDGE" in f for f in cd.flags(_m(family="OpenAI"), "answerer"))
    assert any("learning judge" in f for f in cd.flags(_m(family="Mistral"), "answerer"))
    assert any("Nova Micro" in f for f in cd.flags(_m(family="Amazon"), "judge"))
    assert any("Opus" in f for f in cd.flags(_m(family="Anthropic"), "judge"))
    assert cd.flags(_m(family="Google"), "answerer") == [] and cd.flags(_m(family="Google"), "judge") == []
    g = cd.estimate(_m(), "none", "answerer", "dev", TOK)["eval_overhead"]
    o = cd.estimate(_m(family="OpenAI"), "none", "answerer", "dev", TOK)["eval_overhead"]
    assert o > g


def test_every_config_candidate_has_price_source_and_levels():
    for m in cd.cands().values():
        assert m["price_source"] and m["reasoning"]["levels"]
        for lv in m["reasoning"]["levels"]:
            assert lv in models.CONFIG["small_candidates"]["reasoning_tokens_assumption"]["answerer"]
    # agreements accepted 2026-10-31 23:03 (Luca 23:02) for Luna 5.6 / Luna 6 / Haiku 4.5; Haiku 5.5 not approved
    assert cd.cands()["gpt-5.6-luna"]["availability"]["status"] == "invocable"
    assert cd.cands()["haiku-5.5"]["availability"]["status"] == "needs_access"


def test_request_fields():
    c = cd.cands()
    inf, ex = cd.request_fields(c["nova-2-lite"], "high", "answerer")
    assert inf == {} and ex["reasoningConfig"]["maxReasoningEffort"] == "high"
    inf, ex = cd.request_fields(c["haiku-4.5"], "budget_1024", "answerer")
    assert "temperature" not in inf and ex["thinking"]["budget_tokens"] == 1024 and inf["maxTokens"] > 1024
    assert cd.request_fields(c["gpt-oss-20b"], "low", "judge")[1] == {"reasoning_effort": "low"}
    assert cd.request_fields(c["gemma-3-12b"], "none", "judge")[1] == {}


class _Boom:
    def __getattr__(self, k):
        raise AssertionError("no AWS call allowed in this test")


def test_run_refusals(monkeypatch):
    monkeypatch.setattr(models, "client", lambda: _Boom())
    with pytest.raises(SystemExit, match="confirm-paid"):
        cd.run("gemma-3-12b:none", "answerer", confirm=False)
    with pytest.raises(SystemExit, match="DEV only"):
        cd.run("gemma-3-12b:none", "judge", confirm=True, set_name="heldout")
    with pytest.raises(SystemExit, match="needs model access"):
        cd.run("haiku-5.5:low", "answerer", confirm=True, ctl=_Boom())
    with pytest.raises(SystemExit, match="not in"):
        cd.run("gemma-3-12b:high", "answerer", confirm=True, ctl=_Boom())

    class Ctl:
        def get_foundation_model_availability(self, modelId):
            return {"agreementAvailability": {"status": "NOT_AVAILABLE"}, "authorizationStatus": "AUTHORIZED",
                    "entitlementAvailability": "AVAILABLE", "regionAvailability": "AVAILABLE"}
    with pytest.raises(SystemExit, match="not invocable"):
        cd.run("gemma-3-12b:none", "answerer", confirm=True, ctl=Ctl())
    monkeypatch.setenv("DEMO_BUDGET_USD", "0.01")

    class Ok(Ctl):
        def get_foundation_model_availability(self, modelId):
            return {**super().get_foundation_model_availability(modelId), "agreementAvailability": {"status": "AVAILABLE"}}
    with pytest.raises(SystemExit, match="budget"):
        cd.run("gemma-3-12b:none", "answerer", confirm=True, ctl=Ok())


# ------------------------------------------------------------------ CV
def _toy(n=200, seed=1):
    import random
    rnd = random.Random(seed)
    ids = [f"r{i}" for i in range(n)]
    typ = {r: sp.TYPES[i % 4] for i, r in enumerate(ids)}
    items = {"always_large": {r: (1 if rnd.random() < 0.85 else 0, 1.0) for r in ids},
             "always_small": {r: (1 if rnd.random() < 0.6 else 0, 0.01) for r in ids},
             "static": {r: (1 if rnd.random() < 0.85 else 0, 0.9) for r in ids},
             "cascade": {r: (1, 0.02) for r in ids}}
    return ids, typ, items


def test_folds_stratified_deterministic_and_partition():
    ids, typ, _ = _toy()
    f1, f2 = sp.folds(ids, typ, 5, 7), sp.folds(ids, typ, 5, 7)
    assert f1 == f2 and f1 != sp.folds(ids, typ, 5, 8)
    assert sorted(r for f in f1 for r in f) == sorted(ids)
    for f in f1:
        counts = {t: sum(typ[r] == t for r in f) for t in sp.TYPES}
        assert max(counts.values()) - min(counts.values()) <= 1


def test_select_respects_gate_and_quality_floor():
    ids, typ, items = _toy()
    ch = sp.select(items, typ, ids, 1.0, {t: False for t in sp.TYPES})
    assert all(v != "cascade" for v in ch.values())
    ch = sp.select(items, typ, ids, 1.0, {t: True for t in sp.TYPES})
    assert set(ch.values()) == {"cascade"}      # perfect and cheapest once the gate allows it


def test_bootstrap_ci():
    a, b = [1] * 50 + [0] * 50, [1] * 50 + [0] * 50
    r = sp.boot_ci(a, b, n=500)
    assert r["diff"] == 0 and r["lo95"] == 0 == r["hi95"]
    r = sp.boot_ci([1] * 100, [0] * 100, n=200)
    assert r["lo95"] == 1 and r["p_le_0"] == 0
    a = [1, 0] * 50
    r1, r2 = sp.boot_ci(a, [0, 1] * 50, n=300, seed=3), sp.boot_ci(a, [0, 1] * 50, n=300, seed=3)
    assert r1 == r2 and r1["lo95"] < 0 < r1["hi95"]


def test_cv_on_recorded_dev_reproduces_in_sample_composite():
    c = sp.context("recorded")
    res = sp.cv(c, repeats=1)
    assert res["policy_by_type"] == {"faq": "static:0.65", "extraction": "always_large", "reasoning": "static:0.85",
                                    "out_of_scope": "static"}
    assert res["in_sample"]["quality"] == pytest.approx(301 / 360)
    assert res["in_sample"]["cost"] == pytest.approx(3.165, abs=0.001)
    assert res["folds"]["static"]["cost_per_360"]["mean"] == pytest.approx(3.544, abs=0.002)


def test_select_policy_refuses_heldout():
    with pytest.raises(SystemExit, match="DEV"):
        sp.context("recorded", "heldout")
