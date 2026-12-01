"""Live runner, $0: Bedrock is replaced by fakes that replay the cached held-out answers."""
from __future__ import annotations

import json

import pytest

from routing_demo.routers import live_cascade as lc
from routing_demo.routers import live_routers as lr
from routing_demo.harness import live_run as L
from routing_demo.routers import router_replay as rr


@pytest.fixture()
def fake(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_SPEND_LEDGER", str(tmp_path / "ledger.jsonl"))
    monkeypatch.setattr(L, "LIVE", tmp_path / "live")
    monkeypatch.setattr(lc, "DEV_CHECKS", tmp_path / "live" / "cascade" / "dev_checks.jsonl")
    monkeypatch.setattr(lc, "FROZEN", tmp_path / "live" / "cascade.frozen.json")
    from routing_demo.core import models
    monkeypatch.setattr(models, "client", lambda: object())
    cache = {ds: rr.answers(ds) for ds in ("arc", "clinc")}
    by_prompt = {}
    for ds in cache:
        for r in L.heldout_rows(ds):
            by_prompt[r["prompt"]] = (ds, r["id"])
    arm_of = {"gpt-6-luna": "luna", "claude-sonnet-5-5": "sonnet", "claude-opus-5-5": "opus"}

    def answer(m, lv, prompt, shape, cl):
        ds, i = by_prompt[prompt]
        arm = next(v for k, v in arm_of.items() if k in m["id"])
        a = cache[ds][arm][i]
        return {k: a[k] for k in ("text", "in", "out", "cost_usd", "latency_ms", "stop")} | {"t_start": 0.0}

    from routing_demo.harness import generic_matrix as gm
    monkeypatch.setattr(gm, "answer", answer)
    monkeypatch.setattr(lc, "RATING", tmp_path / "live" / "cascade" / "checker_rating.json")
    monkeypatch.setattr(lc, "check", lambda prompt, text, cl=None, model=None: {
        "model": "fake", "verdict": "PASS", "confidence": 0.85 if len(text) % 2 else 0.4, "cost_usd": 0.0001,
        "latency_ms": 10.0, "in": 1, "out": 1})
    monkeypatch.setattr(L, "preflight", lambda ds: None)
    monkeypatch.setattr(L, "credentials_ok", lambda: "fake")
    return tmp_path


def test_static_router_is_hashed():
    f = lr.freeze_static(write=False)
    assert set(f["policy"]) == {d for d, _ in rr.DATASETS}
    body = {k: v for k, v in f.items() if k != "router_config_sha256"}
    assert lr.sha256_json(body) == f["router_config_sha256"]


def test_run_records_resumes_and_replays_the_cached_answers(fake):
    assert L.main(["run", "--router", "v2", "--datasets", "clinc", "--run", "t", "--run-cap", "50", "--confirm-paid"]) == 0
    recs = L.read_jsonl(L.rec_path("t", "v2", "clinc"))
    assert len(recs) == len(rr.heldout_ids("clinc"))
    # replaying the cached answers through the live path reproduces the frozen v2 held-out result
    stored = json.loads((rr.DATA / "clinc" / "heldout_clinc.result.v2.json").read_text())["arms"]
    choice = lr.choose("v2", "clinc", [r["id"] for r in recs])
    cached = rr.answers("clinc")
    assert sum(r["pass"] for r in recs) == sum(int(bool(cached[choice[r["id"]]][r["id"]]["pass"])) for r in recs)
    assert stored  # result file present
    # second run pays for nothing
    assert L.main(["run", "--router", "v2", "--datasets", "clinc", "--run", "t", "--run-cap", "50", "--confirm-paid"]) == 0
    assert len(L.read_jsonl(L.rec_path("t", "v2", "clinc"))) == len(recs)


def test_cap_stops_with_exit_code_3_and_keeps_records(fake):
    code = L.main(["run", "--router", "static", "--datasets", "clinc", "--run", "c", "--run-cap", "0.3", "--confirm-paid"])
    assert code == L.EXIT_CAP
    assert L.run_spent("c") <= 0.3


def test_cascade_escalates_upward_only_and_counts_checks(fake):
    sim = {"n": 1, "always_sonnet_accuracy": 0.0, "grid": []}
    lc.freeze(sim, {"tau1": 0.8, "tau2": 0.8, "accuracy": 0.0, "usd_per_item": 0.0, "meets_rule": True})
    assert L.main(["run", "--router", "cascade", "--datasets", "arc", "--run", "k", "--run-cap", "50", "--confirm-paid"]) == 0
    recs = L.read_jsonl(L.rec_path("k", "cascade", "arc"))
    assert recs
    order = {"gpt-6-luna:none": 0, "sonnet-5.5:medium": 1, "opus-5.5:medium": 2}
    for r in recs:
        tiers = [order[p["tier"]] for p in r["path"]]
        assert tiers == sorted(tiers) and tiers[0] == 0
        assert r["total_usd"] >= r["answers_usd"]
    s = L.summarise("k")
    assert s["routers"]["cascade"]["per_dataset"]["arc"]["n"] == len(recs)


def test_paid_commands_refuse_without_confirmation(fake):
    with pytest.raises(SystemExit):
        L.main(["run", "--router", "v1", "--run-cap", "1"])


def test_complete_router_is_skipped_without_credentials(fake, monkeypatch):
    assert L.main(["run", "--router", "v1", "--datasets", "clinc", "--run", "s", "--run-cap", "50", "--confirm-paid"]) == 0

    def boom():
        raise AssertionError("must not touch AWS for a complete router")
    monkeypatch.setattr(L, "credentials_ok", boom)
    assert L.main(["run", "--router", "v1", "--datasets", "clinc", "--run", "s", "--run-cap", "50", "--confirm-paid"]) == 0


def test_frozen_cascade_skips_tuning(fake, monkeypatch):
    lc.freeze({"n": 1, "always_sonnet_accuracy": 0.0, "grid": []},
              {"tau1": 0.7, "tau2": 0.7, "accuracy": 0.0, "usd_per_item": 0.0, "meets_rule": True})
    monkeypatch.setattr(L, "credentials_ok", lambda: (_ for _ in ()).throw(AssertionError("no AWS")))
    assert L.main(["tune-cascade", "--cap-usd", "1", "--confirm-paid"]) == 0


def test_static_mapping_is_the_users_with_dev_default(fake):
    f = lr.freeze_static(lr.parse_mapping("arc=sonnet,drop=opus"), write=False)
    assert f["policy"]["arc"] == "sonnet" and f["policy"]["drop"] == "opus"
    assert f["policy"]["squad"] == f["dev_default"]["squad"]
    assert set(lr.freeze_static(lr.parse_mapping("all=luna"), write=False)["policy"].values()) == {"luna"}
    with pytest.raises(SystemExit):
        lr.parse_mapping("arc=gpt5")


def test_static_refuses_a_second_mapping_in_the_same_run(fake, monkeypatch):
    monkeypatch.setattr(lr, "STATIC_FILE", fake / "live" / "static.frozen.json")
    monkeypatch.setattr(lr, "STATIC_MAP", fake / "live" / "static.mapping.json")
    args = ["run", "--router", "static", "--datasets", "clinc", "--run", "m", "--run-cap", "50", "--confirm-paid"]
    assert L.main(args + ["--static-map", "clinc=sonnet"]) == 0
    assert {r["final_arm"] for r in L.read_jsonl(L.rec_path("m", "static", "clinc"))} == {"sonnet"}
    with pytest.raises(SystemExit):
        L.main(args + ["--static-map", "clinc=luna"])


def test_tune_rates_every_checker_and_freezes_the_selected_one(fake, monkeypatch):
    # three fake checkers: one separates right from wrong answers, one is blind, one is inverted
    def fake_check(prompt, text, cl=None, model=None):
        n = model["name"]
        right = fake_check.gold.get(text, True)
        conf = {"deepseek": 0.5, "qwen235": 0.95 if right else 0.1, "qwen-next": 0.1 if right else 0.95}[n]
        return {"model": model["id"], "verdict": "PASS", "confidence": conf, "cost_usd": 0.00001, "latency_ms": 5.0,
                "in": 1, "out": 1}
    fake_check.gold = {}
    for ds, _ in rr.DATASETS:
        ans = lr._dev_answers(ds)
        for tier in ("luna", "sonnet"):
            for a in ans[tier].values():
                fake_check.gold[a.get("text")] = bool(a["pass"])
    monkeypatch.setattr(lc, "check", fake_check)
    assert L.main(["tune-cascade", "--cap-usd", "50", "--confirm-paid"]) == 0
    rating = json.loads(lc.RATING.read_text())
    assert set(rating["checkers"]) == set(lc.CHECKERS)
    r = rating["checkers"]
    assert r["qwen235"]["auroc"] > 0.9 > r["deepseek"]["auroc"] > r["qwen-next"]["auroc"]
    fz = lc.load_frozen()
    assert fz["check_model"]["name"] == rating["selected"]
    assert fz["checker_selection"]["candidates"] == sorted(lc.CHECKERS)
    # resumable: a second call is $0 and does not re-tune
    assert L.main(["tune-cascade", "--cap-usd", "50", "--confirm-paid"]) == 0


def test_auroc():
    assert lc._auroc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert lc._auroc([0.5], [0.5]) == 0.5
    assert lc._auroc([], [0.1]) is None
