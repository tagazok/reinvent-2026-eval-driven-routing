"""Same-family judge gate (min of agreement vs Sol and vs DeepSeek) and joint model/level/judge selection inside CV.
All mocked: no model calls, no held-out data."""
import json
import random

import pytest

from routing_demo.harness import candidates as cd
from routing_demo.routers.per_type import event_router as er
from routing_demo.routers.per_type import learning_judge as lj
from routing_demo.core import models
from routing_demo.routers.per_type import select_policy as sp
from routing_demo.routers.per_type.events import EventBus

TYPES = er.TYPES
OSS = cd.cands()["gpt-oss-20b"]["id"]                     # OpenAI family = Sol's family
MINI = models.CONFIG["learning_judge"]["id"]               # Mistral
SOL, DS = models.CONFIG["judge"]["id"], models.CONFIG["cross_family_check"]["id"]


def test_family_and_gate_value():
    assert lj.family_of(OSS) == "OpenAI" and lj.needs_cross(OSS)
    assert lj.family_of(MINI) == "Mistral" and not lj.needs_cross(MINI)
    for k in ("gpt-5.6-luna", "gpt-6-luna", "gpt-oss-120b"):
        assert lj.needs_cross(cd.cands()[k]["id"])
    e = {"agreement_vs_sol": 0.92, "agreement_vs_cross": 0.84, "n": 50, "n_cross": 50}
    assert lj.gate_value(e, MINI) == 0.92 and lj.gate_ok(e, MINI)            # other family: vs Sol only
    assert lj.gate_value(e, OSS) == 0.84 and not lj.gate_ok(e, OSS)          # Sol's family: min
    assert lj.gate_ok({**e, "agreement_vs_cross": 0.86}, OSS)
    assert lj.gate_value({"agreement_vs_sol": 0.99, "n": 50}, OSS) is None   # no DeepSeek verdicts: closed
    assert not lj.gate_ok({"agreement_vs_sol": 0.99, "n": 50}, OSS)
    assert not lj.gate_ok({**e, "agreement_vs_cross": 0.9, "n_cross": 5}, OSS)  # n uses the smaller sample


def _router():
    from test_event_router import params
    bus = EventBus()
    return bus, er.EventRouter(params(), {k: "dynamic" for k in TYPES}, 0.7, bus, random.Random(1))


def test_event_consumer_needs_both_and_takes_min():
    bus, r = _router()
    er.publish_agreement(bus, {"faq": {"agreement_vs_sol": 0.95, "n": 50}}, judge_id=OSS)
    g = bus.log.of("GateChanged")[-1]
    assert not g["learning"] and "awaiting" in g["reason"] and DS in g["reason"] and r.effective("faq") == "static"
    er.publish_agreement(bus, {"faq": {"agreement_vs_sol": 0.95, "agreement_vs_cross": 0.84, "n": 50}}, judge_id=OSS)
    assert r.effective("faq") == "static"                     # min(0.95, 0.84) < 0.85
    a = [e for e in bus.log.of("AgreementMeasured") if e["reference_id"] == DS]
    assert a and a[-1]["judge_id"] == OSS
    er.publish_agreement(bus, {"faq": {"agreement_vs_sol": 0.95, "agreement_vs_cross": 0.88, "n": 50}}, judge_id=OSS)
    g = bus.log.of("GateChanged")[-1]
    assert g["learning"] and "min(" in g["reason"] and "88.0%" in g["reason"] and r.effective("faq") == "dynamic"
    # Ministral (other family): Sol alone opens it, as before
    bus2, r2 = _router()
    er.publish_agreement(bus2, {"faq": {"agreement_vs_sol": 0.9, "n": 50}}, judge_id=MINI)
    assert r2.effective("faq") == "dynamic"


def test_judge_agreement_min_gate():
    done, cross = {}, {}
    for i in range(40):
        k = f"r{i}:small"
        done[k] = {"type": "faq", "pass": True, "sol_pass": True}           # 100% vs Sol
        cross[k] = {"pass": i >= 8}                                          # 80% vs DeepSeek
    a = cd.judge_agreement(done, cross, OSS)["faq"]
    assert a["agreement_vs_sol"] == 1.0 and a["agreement_vs_cross"] == pytest.approx(0.8)
    assert a["gate_value"] == pytest.approx(0.8) and not a["gate"]
    b = cd.judge_agreement(done, None, MINI)["faq"]
    assert b["gate"] and b["agreement_vs_cross"] is None


def test_estimate_cross_check_on_all_answers():
    from test_candidates_cv import TOK, _m
    full_dev = cd._cross_cost(TOK, cd.DEV_N, ["small", "large"])
    xc = models.CONFIG["cross_family_check"]
    per = (200 * xc["in"] + xc["est_output_tokens"] * xc["out"]) / 1e6
    assert full_dev == pytest.approx(720 * per)
    e = cd.estimate(_m(family="OpenAI"), "none", "judge", "dev", TOK)
    assert e["cross_check"] == pytest.approx(720 * per) and e["eval_overhead"] == pytest.approx(720 * per)
    assert cd.estimate(_m(family="OpenAI"), "none", "judge", "heldout", TOK)["cross_check"] == pytest.approx(2700 * per)
    assert cd.estimate(_m(family="Amazon"), "none", "judge", "dev", TOK)["cross_check"] == pytest.approx(360 * per)
    assert cd.estimate(_m(family="Google"), "none", "judge", "dev", TOK)["cross_check"] == 0
    assert any("min(agreement vs Sol" in f for f in cd.flags(_m(family="OpenAI"), "judge"))


def test_run_judge_same_family_gets_deepseek_on_every_answer(monkeypatch, tmp_path):
    monkeypatch.setattr(cd, "RUN_DIR", tmp_path)
    monkeypatch.setattr(cd, "CROSS_CACHE", tmp_path / "cross.deepseek.dev.json")
    monkeypatch.setattr(models, "check_budget", lambda *a, **k: None)
    monkeypatch.setattr(cd, "converse", lambda *a, **k: {"text": '{"correct": true}', "in": 1, "out": 1, "cost_usd": 0.0})
    calls = []

    def fake_judge(prompt, ans, slc, exp=None, rub=None, model=None):
        assert model is not None and model["id"] == DS      # only the DeepSeek cross-check goes through here
        calls.append(ans)
        return {"pass": True, "judge_cost_usd": 0.0}
    monkeypatch.setattr(models, "judge", fake_judge)

    class Ok:
        def get_foundation_model_availability(self, modelId):
            return {"agreementAvailability": {"status": "AVAILABLE"}, "authorizationStatus": "AUTHORIZED",
                    "entitlementAvailability": "AVAILABLE", "regionAvailability": "AVAILABLE"}
    cd.run("gpt-oss-20b:low", "judge", confirm=True, limit=3, workers=1, ctl=Ok())
    done = json.loads((tmp_path / "gpt-oss-20b.low.judge.dev.json").read_text())
    cross = json.loads((tmp_path / "cross.deepseek.dev.json").read_text())
    assert len(done) == 6 and set(cross) == set(done) and len(calls) == 6
    agr = json.loads((tmp_path / "gpt-oss-20b.low.judge.dev.agreement.json").read_text())
    assert all(a["agreement_vs_cross"] is not None and a["n_cross"] == a["n"] for a in agr.values())
    cd.run("gpt-oss-20b:low", "judge", confirm=True, limit=3, workers=1, ctl=Ok())
    assert len(calls) == 6                                    # cached: DeepSeek paid once per answer


# ------------------------------------------------------------------ joint selection, mocked arms
def _items(ids, typ, small_cost, small_q, rnd):
    big = {r: (1 if rnd.random() < 0.9 else 0, 1.0) for r in ids}
    small = {r: (1 if rnd.random() < small_q else 0, small_cost) for r in ids}
    return {"always_large": big, "always_small": small, "static": {r: big[r] if typ[r] == "faq" else small[r] for r in ids},
            "cascade": {r: (big[r][0], small_cost * 0.1) for r in ids}}


def _arms():
    ids = [f"r{i}" for i in range(200)]
    typ = {r: TYPES[i % 4] for i, r in enumerate(ids)}
    rnd = random.Random(5)
    base = _items(ids, typ, 0.20, 0.95, rnd)
    big = base["always_large"]

    def like(cost, q, seed):
        it = _items(ids, typ, cost, q, random.Random(seed))
        it["always_large"] = big
        it["static"] = {r: big[r] if typ[r] == "faq" else it["always_small"][r] for r in ids}
        it["cascade"] = {r: (big[r][0], cost * 0.1) for r in ids}
        return it
    closed = {t: False for t in TYPES}
    arms = [sp.arm("nova-micro:none+mini", "nova-micro:none", "mini:none", base, closed),
            sp.arm("oss:low+mini", "gpt-oss-20b:low", "mini:none", like(0.05, 0.95, 6), closed),
            sp.arm("oss:high+mini", "gpt-oss-20b:high", "mini:none", like(0.01, 0.30, 7), closed)]
    return arms, typ, ids


def test_joint_global_picks_cheapest_arm_meeting_floor_and_counts_wins():
    arms, typ, ids = _arms()
    res = sp.cv_joint(arms, typ, ids, rel=0.95, k=5, repeats=2, seed=1, boot=200)
    assert res["procedure"] == "select_policy.cv_joint" and res["full_dev_pick"]["arm"] == "oss:low+mini"
    assert res["wins"]["cheap_model"] == {"gpt-oss-20b": 1.0}
    assert res["wins"]["cheap_level"] == {"gpt-oss-20b:low": 1.0} and sum(res["wins"]["combo"].values()) == pytest.approx(1)
    assert res["fold_diff_vs_static"]["n_folds"] == 10
    for k in ("vs_static", "vs_always_opus"):
        assert res["oof"][k]["cost"]["hi95"] < 0 and res["in_sample"][k]["cost"]["diff"] < 0
    assert res["folds"]["composite"]["cost_per_360"]["mean"] < res["folds"]["always_opus"]["cost_per_360"]["mean"]
    assert "cascade" not in res["policy_by_type"].values()          # every arm's gate closed
    again = sp.cv_joint(arms, typ, ids, rel=0.95, k=5, repeats=2, seed=1, boot=200)
    assert again["wins"] == res["wins"] and again["folds"] == res["folds"]


def test_joint_gate_and_per_type_scope():
    arms, typ, ids = _arms()
    arms[2]["gate"] = {t: True for t in TYPES}                      # cheap-but-bad arm with an open gate: cascade
    pick = sp.select_joint(arms, typ, ids, 0.95, "per_type")
    assert all(p == ("oss:high+mini", "cascade") for p in pick.values())
    arms[2]["gate"] = {t: t == "faq" for t in TYPES}
    pick = sp.select_joint(arms, typ, ids, 0.95, "per_type")
    assert pick["faq"] == ("oss:high+mini", "cascade") and all(pick[t][0] == "oss:low+mini" for t in TYPES if t != "faq")
    res = sp.cv_joint(arms, typ, ids, rel=0.95, k=5, repeats=1, seed=2, scope="per_type", boot=100)
    assert res["full_dev_pick"]["arm"] is None and res["wins"]["arm"]["oss:high+mini"] == 1.0


def test_frozen_must_come_from_joint_procedure(monkeypatch, tmp_path):
    arms, typ, ids = _arms()
    res = sp.cv_joint(arms, typ, ids, rel=0.95, k=5, repeats=1, seed=1, boot=50)

    class R:
        bench, lj = {"a": 1}, {"b": 2}
    f = sp.frozen_record(res, (None, None, R()), arms, "recorded")
    assert f["procedure"] == "select_policy.cv_joint" and f["by_type"]["faq"]["cheap"] == "gpt-oss-20b:low"
    with pytest.raises(SystemExit, match="cv_joint"):
        sp.frozen_record({**res, "procedure": "manual"}, (None, None, R()), arms, "recorded")
    p = tmp_path / "policy.frozen.recorded.json"
    monkeypatch.setattr(sp, "FROZEN", {"recorded": p})
    with pytest.raises(SystemExit, match="no policy.frozen"):
        sp.load_frozen("recorded")
    p.write_text(json.dumps({"policy_by_type": {"faq": "static"}}))
    with pytest.raises(SystemExit, match="joint CV"):
        sp.load_frozen("recorded")
    p.write_text(json.dumps(f))
    assert sp.load_frozen("recorded")["arm"] == "oss:low+mini"


def test_arms_from_disk_with_mocked_candidate_passes(tmp_path):
    c = sp.context("recorded")
    stream, dec, rec = c[0], c[1], c[2]
    ids = [r["id"] for r in stream]
    # mocked answerer pass: Nova Micro's own recorded answers at half the cost (stands in for a cheaper candidate)
    ans = {r: {"text": rec.bench[f"{r}:small"]["text"], "cost_usd": rec.bench[f"{r}:small"]["cost_usd"] / 2,
               "pass": rec.bench[f"{r}:small"]["pass"], "in": 1, "out": 1, "pred": dec[r]["pred"],
               "lj_pass": rec.lj[f"{r}:small"]["pass"], "lj_cost_usd": rec.lj[f"{r}:small"]["cost_usd"]} for r in ids}
    (tmp_path / "gpt-oss-20b.low.answerer.dev.json").write_text(json.dumps(ans))
    (tmp_path / "nova-lite.none.answerer.dev.json").write_text(json.dumps(dict(list(ans.items())[:10])))
    # mocked judge pass from an OpenAI-family judge with no DeepSeek verdicts: its gate must stay closed
    jd = {k: {"pass": v["pass"], "cost_usd": 0.0, "type": v["type"], "sol_pass": rec.bench[k]["pass"]}
          for k, v in rec.lj.items()}
    (tmp_path / "gpt-5.6-luna.low.judge.dev.json").write_text(json.dumps(jd))
    arms, typ, notes = sp.arms_from_disk(c, tmp_path)
    names = [a["name"] for a in arms]
    assert names[0] == f"{sp.BASE_CHEAP}+{sp.BASE_JUDGE}" and "gpt-oss-20b:low+" + sp.BASE_JUDGE in names
    assert any("nova-lite" in n and "missing" in n for n in notes)
    assert arms[0]["gate"] == sp.gate_from(rec.bench, rec.lj, MINI)            # computed gate == agreement.dev.json
    luna = next(a for a in arms if a["judge"] == "gpt-5.6-luna:low")
    assert not any(luna["gate"].values())
    res = sp.cv(c, repeats=1, arms=(arms, typ))
    assert res["full_dev_pick"]["arm"] == "gpt-oss-20b:low+" + sp.BASE_JUDGE
    assert res["wins"]["cheap_level"].get("gpt-oss-20b:low") == 1.0
