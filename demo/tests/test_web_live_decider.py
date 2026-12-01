"""Item mode with the live local Decider (`live_decider`): recorded vs live label, routing on the live label, and the
refusals. live.classify, live.run and live.worst_usd are stubbed: no Decider, no Bedrock call."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from routing_demo.web import server as web
from routing_demo.web import versions as V

SEEN: dict = {}


@pytest.fixture()
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    srv.verbose = False
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def _post(base, path, body):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Demo-Token": web.TOKEN})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


@pytest.fixture()
def stubs(monkeypatch):
    SEEN.clear()
    SEEN["run"] = []
    SEEN["classify"] = []
    monkeypatch.setattr(web.live, "worst_usd", lambda *a, **k: 0.01)
    monkeypatch.setattr(web.live, "run", lambda d, arms, prompt, row=None: SEEN["run"].append((arms, prompt)) or
                        {"results": [], "worst_usd": 0.0, "session": {"spent": 0, "cap": 1, "calls": 0}})
    return monkeypatch


def _setup(router, ds="banking77", need_other=True):
    """An item, its recorded decision, and a category of the same policy that routes to a different model."""
    rule = V.rule_for(router, ds, "gold", "L50")
    recs = V.route_items(router, ds, "gold", "L50")
    for rid, rec in recs.items():
        for cat in rule.categories:
            if cat != rec["pred"] and rule.pick(cat)[0] != rec["arm"]:
                return rid, rec, cat, rule
    if not need_other:
        rid, rec = next(iter(recs.items()))
        return rid, rec, None, rule
    pytest.skip("no category routes to a different model")


def _body(router, ds, rid, **extra):
    return {"router": router, "ds": ds, "source": "gold", "point": "L50", "mode": "item", "id": rid, **extra}


def _stub_classify(mp, category, conf=0.8):
    def fake(ds, prompt, criteria_file=None):
        SEEN["classify"].append((ds, prompt, criteria_file))
        return {"category": category, "confidence": conf, "latency_ms": 12.3}
    mp.setattr(web.live, "classify", fake)


@pytest.mark.parametrize("router", ["v1", "v2", "v3"])
@pytest.mark.parametrize("ds", ["banking77", "arc"])
def test_agree_keeps_the_routing_and_reports_both_labels(server, stubs, router, ds):
    rid, rec, _, rule = _setup(router, ds, need_other=False)
    _stub_classify(stubs, rec["pred"])
    status, out = _post(server, "/api/live/run", _body(router, ds, rid, live_decider=True))
    assert status == 200 and out["how"] == "decider" and out["chosen"] == rec["arm"]
    assert out["recorded"] == {"category": rec["pred"], "confidence": rec["conf"], "chosen": rec["arm"]}
    lv = out["live_decider"]
    assert lv["agree"] is True and lv["same_model"] is True and lv["latency_ms"] == 12.3 and lv["chosen"] == rec["arm"]
    (arms, _), = SEEN["run"]
    assert arms == [rec["arm"]]


@pytest.mark.parametrize("router", ["v1", "v2", "v3"])
def test_disagree_routes_on_the_live_label_and_returns_both(server, stubs, router):
    rid, rec, other, rule = _setup(router)
    _stub_classify(stubs, other)
    status, out = _post(server, "/api/live/run", _body(router, "banking77", rid, live_decider=True))
    live_arm = rule.pick(other)[0]
    assert status == 200 and out["category"] == other and out["chosen"] == live_arm != rec["arm"]
    assert out["recorded"]["category"] == rec["pred"] and out["recorded"]["chosen"] == rec["arm"]
    assert out["live_decider"]["agree"] is False and out["live_decider"]["chosen"] == live_arm
    (arms, _), = SEEN["run"]
    assert arms[0] == live_arm  # the paid call follows the live label
    status, prev = _post(server, "/api/live/route", _body(router, "banking77", rid, live_decider=True))
    assert status == 200 and prev["chosen"] == live_arm and prev["worst_usd"] and prev["live_decider"]["agree"] is False


def test_full_prompt_and_the_versions_criteria_file_reach_the_decider(server, stubs):
    for router in ("v1", "v2", "v3"):
        for ds in ("banking77", "arc"):
            rid, rec, _, _ = _setup(router, ds, need_other=False)
            SEEN["classify"].clear()
            _stub_classify(stubs, rec["pred"])
            status, _ = _post(server, "/api/live/route", _body(router, ds, rid, live_decider=True))
            assert status == 200
            (cds, prompt, crit), = SEEN["classify"]
            assert prompt == web._heldout_rows(ds)[rid]["prompt"]  # not the clipped display text
            if router == "v1":
                assert crit == V.v1_files(ds)["criteria"]
            elif router == "v2":
                assert crit == V.criteria_path("v2", ds)
            else:
                assert crit is None  # default file of live.classify, which is the v3 criteria


def test_decider_down_is_409_and_nothing_runs(server, stubs):
    rid, _, _, _ = _setup("v3")

    def down(*a, **k):
        raise web.live.Refused("The Decider server is not running on 127.0.0.1:8765.")
    stubs.setattr(web.live, "classify", down)
    for path in ("/api/live/run", "/api/live/route"):
        status, out = _post(server, path, _body("v3", "banking77", rid, live_decider=True))
        assert status == 409 and "Decider" in out["error"]
    assert SEEN["run"] == []


def test_category_outside_the_policy_is_409_and_nothing_runs(server, stubs):
    rid, _, _, _ = _setup("v2")
    _stub_classify(stubs, "not_a_category")
    status, out = _post(server, "/api/live/run", _body("v2", "banking77", rid, live_decider=True))
    assert status == 409 and "not in" in out["error"]
    assert SEEN["run"] == []


@pytest.mark.parametrize("bad", ["true", 1, 0, None, [], {}, "yes"])
def test_live_decider_must_be_a_boolean(server, stubs, bad):
    rid, _, _, _ = _setup("v3")
    stubs.setattr(web.live, "classify", lambda *a, **k: pytest.fail("not reached"))
    for router in ("v3", "static"):  # validated for static too
        status, out = _post(server, "/api/live/run", _body(router, "banking77", rid, live_decider=bad))
        assert status == 400 and "live_decider" in out["error"]
    assert SEEN["run"] == []


def test_static_ignores_the_flag(server, stubs):
    stubs.setattr(web.live, "classify", lambda *a, **k: pytest.fail("static must not classify"))
    rid = next(iter(V.route_items("static", "banking77")))
    status, out = _post(server, "/api/live/run", _body("static", "banking77", rid, live_decider=True))
    assert status == 200 and out["category"] is None and out["how"] == "recorded"
    assert "live_decider" not in out and "recorded" not in out


@pytest.mark.parametrize("extra", [{}, {"live_decider": False}])
def test_omitted_or_false_keeps_the_recorded_label(server, stubs, extra):
    stubs.setattr(web.live, "classify", lambda *a, **k: pytest.fail("recorded label must not call the Decider"))
    rid, rec, _, _ = _setup("v3")
    status, out = _post(server, "/api/live/run", _body("v3", "banking77", rid, **extra))
    assert status == 200 and out["how"] == "recorded" and out["category"] == rec["pred"] and out["chosen"] == rec["arm"]
    assert "live_decider" not in out and "recorded" not in out


@pytest.mark.parametrize("field,value", [("router", "v9"), ("router", "v4"), ("router", "cascade"), ("point", "L99"), ("source", "both"), ("ds", "nope")])
def test_unknown_version_parameter_values_are_400_and_run_nothing(server, stubs, field, value):
    rid, _, _, _ = _setup("v3")
    stubs.setattr(web.live, "classify", lambda *a, **k: pytest.fail("not reached"))
    status, out = _post(server, "/api/live/run", {**_body("v3", "banking77", rid, live_decider=True), field: value})
    assert status == 400 and "error" in out
    assert SEEN["run"] == []


def test_decision_view_names_the_effective_configuration(server, stubs):
    rid, rec, _, _ = _setup("v3")
    _stub_classify(stubs, rec["pred"])
    status, out = _post(server, "/api/live/route", {**_body("v3", "banking77", rid, live_decider=True), "point": "L80", "source": "judge"})
    assert status == 200 and (out["router"], out["source"], out["point"]) == ("v3", "judge", "L80")
    rid1, rec1, _, _ = _setup("v1")
    _stub_classify(stubs, rec1["pred"])
    status, out = _post(server, "/api/live/route", _body("v1", "banking77", rid1, live_decider=True))
    assert status == 200 and out["point"] is None and out["source"] is None


# ----------------------------------------------------------------------------- version status text (UI and docs share one source)
def test_api_versions_carries_the_status_block_for_every_version():
    reg = web.route("/api/versions", {})
    by = {v["id"]: v for v in reg["versions"]}
    for vid in ("static", "v1", "v2", "v3", "v4"):
        keys = [x["key"] for x in by[vid]["status"]]
        assert keys == ["what", "frozen", "numbers", "selectable", "live", "role"], vid
    v1 = {x["key"]: x["text"] for x in by["v1"]["status"]}
    v2 = {x["key"]: x["text"] for x in by["v2"]["status"]}
    assert "heldout_<ds>.result.json" in v1["numbers"] and "real routed run" in v1["numbers"]
    assert "check_v2" in v2["numbers"] and "heldout_<ds>.result.v2.json" in v2["numbers"] and "not a separate live run" in v2["numbers"]
    for t in (v1, v2):
        assert "not selectable" in t["selectable"] and "classifies the request with the local Decider" in t["live"] and "Superseded by v3" in t["role"]
        assert "side by side" in t["live"]
    assert "current router" in {x["key"]: x["text"] for x in by["v3"]["status"]}["role"]


def test_docs_carry_the_same_status_wording_as_the_ui():
    from routing_demo import paths
    for rel in ("demo/DEMO.md", "demo/README.md"):
        text = (paths.REPO_ROOT / rel).read_text()
        for vid, block in V.STATUS.items():
            for key, title in V.STATUS_FIELDS:
                assert f"- {title}: {block[key]}" in text, (rel, vid, key)
