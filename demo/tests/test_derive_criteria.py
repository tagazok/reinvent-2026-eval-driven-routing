"""ARC criteria v2: dev-only derivation, tier rule, freeze and runner wiring. No Bedrock calls."""
import hashlib
import json
import tarfile

import pytest

from routing_demo.routers.v1 import arc_run
from routing_demo.routers.v1 import derive_criteria as dc
from routing_demo.core import evalsets
from routing_demo.harness import heldout_headline as hh


def _crit():
    return {"a_kind": "one kind of request", "b_kind": "another kind", "c_kind": "a third kind"}


def test_parse_accepts_format_and_rejects_bad():
    raw = '```json\n{"categories": {"a_kind": "one  kind\\n of request", "b_kind": "x", "c_kind": "y"}}\n```'
    assert dc.parse_criteria(raw) == {"a_kind": "one kind of request", "b_kind": "x", "c_kind": "y"}
    with pytest.raises(ValueError):
        dc.parse_criteria('{"categories": {"a": "x", "b": "y"}}')  # too few
    with pytest.raises(ValueError):
        dc.parse_criteria('{"categories": {"Bad Name": "x", "b": "y", "c": "z"}}')
    with pytest.raises(ValueError):
        dc.parse_criteria(json.dumps({"categories": {f"c{i}": "x" for i in range(6)}}))  # too many


def test_derivation_input_is_dev_only():
    rows = dc.dev_rows()
    assert len(rows) == 40 and all(r["set"] == "dev" for r in rows)
    prompt = dc.derive_prompt(rows)
    held = evalsets.load("heldout_arc")
    assert not any(r["prompt"] in prompt for r in held)
    assert not any(r["id"] in prompt for r in held)
    for r in rows:
        assert r["prompt"] in prompt
        assert f"Final answer: {r['expected']}" not in prompt  # gold never shown
    assert dc.derive_worst_usd(prompt, dc.cheap_cell()) < dc.DERIVE_CAP_USD


def test_derive_refuses_without_flags(monkeypatch):
    with pytest.raises(SystemExit, match="PAID"):
        dc.derive(confirm_paid=False)
    with pytest.raises(SystemExit, match="exists"):
        dc.derive(confirm_paid=True)  # committed criteria file: derivation runs once
    monkeypatch.setenv("DEMO_OFFLINE", "1")
    with pytest.raises(SystemExit, match="DEMO_OFFLINE"):
        dc.derive(confirm_paid=True)


def test_derive_with_fake_client_records_spend(tmp_path, monkeypatch):
    monkeypatch.setattr(dc, "CRITERIA_FILE", tmp_path / "criteria.json")
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setenv("DEMO_SPEND_LEDGER", str(ledger))
    calls = []

    class Fake:
        def converse(self, **kw):
            calls.append(json.loads(json.dumps(kw)))
            if "temperature" in kw["inferenceConfig"]:
                raise RuntimeError("ValidationException: temperature is not supported")
            body = json.dumps({"categories": _crit()})
            return {"output": {"message": {"content": [{"text": body}]}}, "stopReason": "end_turn",
                    "usage": {"inputTokens": 5000, "outputTokens": 200}}

    monkeypatch.setattr("routing_demo.core.models.client", lambda: Fake())
    out = dc.derive(confirm_paid=True)
    assert len(calls) == 2 and "temperature" not in calls[1]["inferenceConfig"]
    assert out["criteria"] == _crit()
    assert out["cost_usd"] == pytest.approx((5000 * 2.0 + 200 * 10.0) / 1e6)
    e = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert len(e) == 1 and e[0]["what"] == dc.STEP
    saved = json.loads((tmp_path / "criteria.json").read_text())
    assert saved["criteria_sha256"] == hashlib.sha256(dc.canon(_crit()).encode()).hexdigest()


def test_committed_criteria_v2_reparse_and_sha():
    c = dc.load_criteria()
    assert 3 <= len(c["criteria"]) <= 5
    assert c["dev_ids"] == [r["id"] for r in dc.dev_rows()]
    assert c["model_id"] == hh.json.loads(hh.FROZEN.read_text())["router"]["cells"][hh.CHEAP]["model_id"]


def test_tier_rule():
    crit = _crit()
    dec = {f"a{k}": {"pred": "a_kind"} for k in range(3)} | {"b0": {"pred": "b_kind"}, "b1": {"pred": "b_kind"}}
    luna = {"a0": {"pass": False}, "a1": {"pass": False}, "a2": {"pass": True}, "b0": {"pass": False}, "b1": {"pass": True}}
    opus = {i: {"pass": True} for i in dec}
    pol = dc.tier_mapping(crit, dec, luna, opus)
    assert pol["a_kind"]["policy"] == "always_large"          # Opus beat Luna by 2 > 1
    assert pol["b_kind"]["policy"] == "always_small"          # by 1: not more than one -> Luna
    assert pol["c_kind"]["policy"] == "always_small"          # no dev evidence, plan D style
    assert all(p["cheap"] == dc.CHEAP_V2 for p in pol.values())
    fz = {"router": {"policy_by_predicted_type": pol}}
    assert dc.route_v2(fz, "a_kind", 0.99) == hh.STRONG
    assert dc.route_v2(fz, "b_kind", 0.10) == dc.CHEAP_V2   # no confidence fallback
    assert dc.route_v2(fz, "unknown", 0.99) == hh.STRONG


def test_threshold_is_plan_d():
    assert dc.plan_d_threshold() == 0.9


def _fake_dev_decisions(tmp_path, monkeypatch, sha):
    c = dc.load_criteria()
    cats = sorted(c["criteria"])
    d = {r["id"]: {"pred": cats[k % len(cats)], "conf": 0.95, "probs": {}, "latency_ms": 1.0,
                   "criteria_sha256": sha} for k, r in enumerate(dc.dev_rows())}
    p = tmp_path / "dev.json"
    p.write_text(json.dumps(d))
    monkeypatch.setitem(dc.DECISIONS_V2, "dev_arc", p)
    return d


def test_freeze_v2_end_to_end_leaves_plan_d_untouched(tmp_path, monkeypatch):
    plan_d_before = hh.FROZEN.read_bytes()
    monkeypatch.setattr(dc, "FROZEN_V2", tmp_path / "frozen.json")
    _fake_dev_decisions(tmp_path, monkeypatch, dc.load_criteria()["criteria_sha256"])
    out = dc.freeze_v2()
    r = out["router"]
    assert r["decider"]["criteria"] == dc.load_criteria()["criteria"]
    assert r["cells"][hh.STRONG] == json.loads(plan_d_before)["router"]["cells"][hh.STRONG]
    assert r["cells"][dc.CHEAP_V2]["model_id"] == "global.openai.gpt-6-luna"
    assert set(r["cells"]) == {dc.CHEAP_V2, hh.STRONG}
    assert r["answer_system_prompt_sha256"] == json.loads(plan_d_before)["router"]["answer_system_prompt_sha256"]
    assert r["derived_from"]["heldout_used"] is False
    assert out["router_config_sha256"] != json.loads(plan_d_before)["router_config_sha256"]
    assert dc.load_frozen_v2(strict=True)["router_config_sha256"] == out["router_config_sha256"]
    with pytest.raises(SystemExit, match="exists"):
        dc.freeze_v2()
    assert hh.FROZEN.read_bytes() == plan_d_before
    pd = json.loads(plan_d_before)
    assert hh.config_hash(pd["router"]) == pd["router_config_sha256"].strip()
    assert pd["router_config_sha256"].startswith("201743fe3dfe")
    fz = json.loads((tmp_path / "frozen.json").read_text())
    fz["router"]["policy_by_predicted_type"][sorted(fz["router"]["policy_by_predicted_type"])[0]]["policy"] = "x"
    (tmp_path / "frozen.json").write_text(json.dumps(fz))
    with pytest.raises(SystemExit, match="edited"):
        dc.load_frozen_v2()


def test_freeze_refuses_decisions_from_other_criteria(tmp_path, monkeypatch):
    monkeypatch.setattr(dc, "FROZEN_V2", tmp_path / "frozen.json")
    _fake_dev_decisions(tmp_path, monkeypatch, "old")
    with pytest.raises(SystemExit, match="criteria v2"):
        dc.freeze_v2()


def test_split_checks_sha_and_categories(tmp_path, monkeypatch):
    c = dc.load_criteria()
    cat = sorted(c["criteria"])[0]
    for s in dc.SETS:
        monkeypatch.setitem(dc.DECISIONS_V2, s, tmp_path / f"{s}.json")
    allrows = [r for s in dc.SETS for r in evalsets.load(s)]
    d = {r["id"]: {"pred": cat, "conf": 0.9, "probs": {}, "latency_ms": 1.0, "set": r["set"],
                   "criteria_sha256": c["criteria_sha256"]} for r in allrows}
    src = tmp_path / "decisions.json"
    src.write_text(json.dumps(d))
    assert dc.split_decisions(src) == {"dev_arc": 40, "heldout_arc": 300}
    d[allrows[0]["id"]]["criteria_sha256"] = "old"
    src.write_text(json.dumps(d))
    with pytest.raises(SystemExit, match="not made with criteria v2"):
        dc.split_decisions(src)


def test_runner_criteria_guards_and_paths():
    with pytest.raises(SystemExit, match="superseded"):
        arc_run.guard_criteria("routed", "v1")
    with pytest.raises(SystemExit, match="routed arm only"):
        arc_run.guard_criteria("opus", "v2")
    arc_run.guard_criteria("routed", "v2")
    assert arc_run.arm_path("heldout_arc", "routed", "v2").name == "routed.arc_v2.json"
    assert arc_run.arm_path("heldout_arc", "routed").name == "routed.json"
    assert arc_run.DECISIONS_V2["heldout_arc"].name == "router_decisions.arc_v2.heldout_arc.json"
    pol = dc.tier_mapping(_crit(), {}, {}, {})
    fz = {"router": {"policy_by_predicted_type": pol}}
    rows = [{"id": "x"}]
    assert arc_run.assignment(fz, rows, {"x": {"pred": "a_kind", "conf": 0.1}}, "routed", "v2") == {"x": dc.CHEAP_V2}
    assert arc_run.assignment(fz, rows, {"x": {"pred": "zzz", "conf": 1.0}}, "routed", "v2") == {"x": hh.STRONG}
    assert arc_run.assignment(fz, rows, None, "luna") == {"x": "gpt-6-luna:none"}
    assert arc_run.ARM_CELL["luna"] == "gpt-6-luna:none"


def test_luna_cell_from_repo_tables():
    c = dc.luna_cell()
    assert c["model_id"] == "global.openai.gpt-6-luna" and c["price_in_out_per_1M"] == [0.1, 0.5]
    assert c["request_shape"] == [{"maxTokens": 1500}, {"reasoning": {"effort": "none"}}]


def test_arc_cap_guard(monkeypatch):
    monkeypatch.setattr("routing_demo.core.models.spend_by", lambda key="what": {"arc.dev_arc.luna": 9.5})
    with pytest.raises(SystemExit, match="ARC cap"):
        arc_run.guard_arc_cap(1.0)
    arc_run.guard_arc_cap(0.4)


def test_arc_cap_ignores_non_arc_ledger_lines(monkeypatch):
    """Non-ARC lines must not count. Total-minus-$226.0299 would already be over $10."""
    monkeypatch.setattr("routing_demo.core.models.spend_by", lambda key="what": {
        "arc.heldout_arc.luna": 2.33,
        "v2.squad.dev150.opus": 70.0,
    })
    assert arc_run.arc_spent_usd() == pytest.approx(2.33)
    arc_run.guard_arc_cap(7.0)  # 2.33 + 7 <= 10
    with pytest.raises(SystemExit, match="ARC cap"):
        arc_run.guard_arc_cap(8.0)


def test_estimate_v2_bounds(tmp_path, monkeypatch):
    monkeypatch.setattr(arc_run, "EST_V2_JSON", tmp_path / "e.json")
    monkeypatch.setattr(arc_run, "EST_V2_MD", tmp_path / "e.md")
    e = arc_run.estimate_v2(write=True)
    assert 0 < e["total"]["low"] < e["total"]["high"] < 10.0


def test_bundle_has_only_id_prompt_set(tmp_path):
    tgz = dc.bundle(tmp_path / "arc_decider_v2")
    items = [json.loads(x) for x in (tmp_path / "arc_decider_v2" / "items.jsonl").read_text().splitlines()]
    assert len(items) == 340 and all(set(i) == {"id", "prompt", "set"} for i in items)
    spec = json.loads((tmp_path / "arc_decider_v2" / "criteria.json").read_text())
    assert spec["criteria_sha256"] == dc.load_criteria()["criteria_sha256"]
    names = tarfile.open(tgz).getnames()
    for f in ("items.jsonl", "criteria.json", "router_box.py", "run_decider.py"):
        assert f"arc_decider_v2/{f}" in names
    compile((tmp_path / "arc_decider_v2" / "run_decider.py").read_text(), "run_decider.py", "exec")
