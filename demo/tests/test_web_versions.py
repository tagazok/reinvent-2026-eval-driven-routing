"""Router versions in the web UI: registry, compare totals against the committed result files, item tallies, validation,
and the version-aware live routing path. No Bedrock call is made: live.run, live.worst_usd and live.classify are stubbed."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from routing_demo.web import server as web
from routing_demo.web import versions as V

rr = web.rr
DATA = rr.DATA
DATASETS = [d for d, _ in rr.DATASETS]
CELL = {"luna": "gpt-6-luna:none", "sonnet": "sonnet-5.5:medium", "opus": "opus-5.5:medium"}


def _mix(cells: dict) -> dict:
    return {a: cells.get(c, 0) for a, c in CELL.items()}


def test_versions_endpoint_lists_all_five_with_availability():
    reg = web.route("/api/versions", {})
    assert reg["default"] == "v3"
    ids = [v["id"] for v in reg["versions"]]
    assert ids == ["static", "v1", "v2", "v3", "v4"]
    by = {v["id"]: v for v in reg["versions"]}
    assert by["v4"]["label"] == "v4 (cascade)" and by["v4"]["available"] is False
    assert "LIVE-RUNS.md" in by["v4"]["reason"] and "paid tuning" in by["v4"]["reason"]
    assert all(by[i]["available"] and by[i]["reason"] is None for i in ("static", "v1", "v2", "v3"))
    assert by["static"]["verified"] is False and by["static"]["basis"] == "computed from cached answers"
    assert all(by[i]["verified"] for i in ("v1", "v2", "v3"))
    assert by["v3"]["params"] == ["source", "point"] and by["v1"]["params"] == []
    assert all(len(v["what"]) > 40 for v in reg["versions"])
    assert "ascade" in by["v4"]["what"] and "per item at run time" in by["v4"]["what"]


@pytest.mark.parametrize("source", ["gold", "judge"])
def test_compare_equals_committed_files_for_every_version(source):
    c = web.route("/api/compare", {"source": [source]})
    assert set(c["versions"]) == {"static", "v1", "v2", "v3"} and set(c["fixed"]) == {"luna", "sonnet", "opus"}
    n_total = 0
    for ds in DATASETS:
        res3 = json.loads((DATA / ds / f"heldout_{ds}.result.v3.json").read_text())
        n_total += res3["n"]
        # fixed arms
        for a in rr.ARMS:
            row = next(r for r in c["fixed"][a]["rows"] if r["dataset"] == ds)
            assert row["accuracy"] == res3["arms"][a]["pass_rate"] and row["usd"] == res3["arms"][a]["answers_usd"]
        # v1
        f = V.v1_files(ds)
        res1 = json.loads(f["result"].read_text())
        row = next(r for r in c["versions"]["v1"]["rows"] if r["dataset"] == ds)
        assert row["n"] == res1["n"]
        assert row["accuracy"] == pytest.approx(res1["arms"]["routed"]["pass_rate"], abs=1e-12)
        assert row["routed_usd"] == pytest.approx(res1["arms"]["routed"]["answers_usd"], rel=1e-9)
        assert row["mix"] == _mix(res1["routing_split"]["cell"])
        assert row["p50_ms"] == pytest.approx(res1["arms"]["routed"]["p50_ms"])
        # v2
        res2 = json.loads((DATA / ds / f"heldout_{ds}.result.v2.json").read_text())
        row = next(r for r in c["versions"]["v2"]["rows"] if r["dataset"] == ds)
        assert row["accuracy"] == pytest.approx(res2["arms"]["routed_v2"]["pass_rate"], abs=1e-12)
        assert row["routed_usd"] == pytest.approx(res2["arms"]["routed_v2"]["answers_usd"], rel=1e-9)
        assert row["mix"] == _mix(res2["routing_split_v2"]["cell"])
        # v3, all five points
        for p in rr.POINTS:
            row = next(r for r in c["versions"]["v3"]["points"][p]["rows"] if r["dataset"] == ds)
            got = res3["points"][f"{source}.{p}"]
            assert row["accuracy"] == pytest.approx(got["pass_rate"], abs=1e-12)
            assert row["routed_usd"] == pytest.approx(got["answers_usd"], rel=1e-9)
            assert {k: v for k, v in row["mix"].items() if v} == got["mix"]
        # static: no committed file; it equals the committed always-<model> arm it points at
        arm = c["versions"]["static"]["policy"][ds]
        row = next(r for r in c["versions"]["static"]["rows"] if r["dataset"] == ds)
        assert row["mix"][arm] == row["n"] and sum(row["mix"].values()) == row["n"]
        assert row["accuracy"] == pytest.approx(res3["arms"][arm]["pass_rate"], abs=1e-12)
        assert row["routed_usd"] == pytest.approx(res3["arms"][arm]["answers_usd"], rel=1e-9)
    assert c["n_items"] == n_total == 2697
    # pooled = mean of per-dataset accuracy, sum of cost, for every version
    for v in ("static", "v1", "v2"):
        e = c["versions"][v]
        assert e["pooled"]["accuracy"] == pytest.approx(sum(r["accuracy"] for r in e["rows"]) / 9)
        assert e["pooled"]["usd"] == pytest.approx(sum(r["routed_usd"] for r in e["rows"]))
        assert sum(e["pooled"]["mix"].values()) == 2697
    assert c["versions"]["static"]["verified"] is False and c["versions"]["static"]["basis"] == "computed from cached answers"
    assert c["versions"]["v1"]["verified"] is True


def test_v3_numbers_are_the_existing_curve_and_pooling_is_unchanged():
    curve = web.build_curve("gold")
    cmp_ = web.route("/api/compare", {"source": ["gold"]})
    assert cmp_["versions"]["v3"]["points"] == curve
    # the original inline arithmetic, kept here as the reference
    for p, cur in curve.items():
        rows, k = cur["rows"], len(cur["rows"])
        acc = sum(x["accuracy"] for x in rows) / k
        usd = sum(x["routed_usd"] for x in rows)
        opus_acc = sum(x["arms"]["opus"]["accuracy"] for x in rows) / k
        opus_usd = sum(x["arms"]["opus"]["usd"] for x in rows)
        P = cur["pooled"]
        assert P["accuracy"] == acc and P["usd"] == usd
        assert P["points_below_opus"] == 100 * (opus_acc - acc)
        assert P["cost_saved_vs_opus_pct"] == 100 * (opus_usd - usd) / opus_usd


@pytest.mark.parametrize("router,source,point", [("static", "gold", "L50"), ("v1", "gold", "L50"), ("v2", "gold", "L50"),
                                                 ("v3", "gold", "L50"), ("v3", "judge", "L86")])
def test_item_tallies_equal_the_aggregates_for_every_dataset(router, source, point):
    cmp_ = web.build_compare(source)
    for ds in DATASETS:
        items = web.build_items(ds, source, point, router)
        rows = cmp_["versions"]["v3"]["points"][point]["rows"] if router == "v3" else cmp_["versions"][router]["rows"]
        row = next(r for r in rows if r["dataset"] == ds)
        used = [it["routed_run"] if "routed_run" in it else it["answers"][it["chosen"]] for it in items["items"]]
        assert items["n"] == row["n"] == len(used)
        assert sum(u["pass"] for u in used) / len(used) == pytest.approx(row["accuracy"], abs=1e-12)
        assert sum(u["usd"] for u in used) == pytest.approx(row["routed_usd"], rel=1e-9)
        mix = {a: sum(it["chosen"] == a for it in items["items"]) for a in rr.ARMS}
        assert mix == row["mix"]
        assert (router == "v1") == all("routed_run" in it for it in items["items"])


def test_items_carry_the_fields_each_version_needs():
    s = web.build_items("banking77", "gold", "L50", "static")
    assert s["version_info"]["arm"] == V._static()["policy"]["banking77"] and all(it["category"] is None and it["why"] == "static" for it in s["items"])
    for r in ("v1", "v2"):
        d = web.build_items("banking77", "gold", "L50", r)
        assert d["router"] == r and d["version_info"]["table"]
        for it in d["items"]:
            assert it["why"] == "policy" and it["policy_info"]["dev_n"] and it["scores"] is None
            assert it["chosen"] == d["policy"][it["category"]]
    d3 = web.build_items("banking77", "gold", "L50")
    assert d3["router"] == "v3" and d3["lambda"] == 1.0 and any(it["scores"] for it in d3["items"])


def test_v1_item_uses_the_recorded_routed_run_not_the_cached_arm():
    ds = "ifeval"
    routed = json.loads(V.v1_files(ds)["routed"].read_text())
    items = web.build_items(ds, "gold", "L50", "v1")["items"]
    differs = 0
    for it in items:
        rec = routed[it["id"]]
        assert it["routed_run"]["usd"] == rec["cost_usd"] and it["routed_run"]["pass"] == bool(rec["pass"])
        assert it["category"] == rec["pred"] and it["confidence"] == rec["conf"]
        differs += it["routed_run"]["pass"] != it["answers"][it["chosen"]]["pass"]
    assert differs > 0  # the recorded run and the cached always-arm answer are different samples


def test_route_rejects_unknown_and_unavailable_input():
    for q in ({"ds": ["arc"], "router": ["v9"]}, {"ds": ["arc"], "router": ["cascade"]}, {"ds": ["arc"], "router": ["v4"]},
              {"ds": ["arc"], "router": ["v3"]}, {"ds": ["arc"], "router": ["v3"], "source": ["x"], "point": ["L50"]},
              {"ds": ["arc"], "router": ["v3"], "source": ["gold"], "point": ["L99"]},
              {"ds": ["arc"], "router": ["v1"], "source": ["x"]}, {"ds": ["arc"], "router": ["v2"], "point": ["L1"]}):
        with pytest.raises(ValueError):
            web.route("/api/items", q)
    with pytest.raises(ValueError):
        web.route("/api/compare", {"source": ["x"]})
    with pytest.raises(ValueError):
        web.route("/api/compare", {})
    with pytest.raises(ValueError, match="paid tuning"):
        V.check_router("v4")
    assert web.route("/api/items", {"ds": ["arc"], "source": ["gold"], "point": ["L50"]})["router"] == "v3"  # default router


@pytest.fixture()
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    srv.verbose = False
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def _get(base, path):
    try:
        with urllib.request.urlopen(base + path) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def _post(base, path, body, token=web.TOKEN, host=None, origin=None, ctype="application/json"):
    headers = {"Content-Type": ctype}
    if token is not None:
        headers["X-Demo-Token"] = token
    if host:
        headers["Host"] = host
    if origin:
        headers["Origin"] = origin
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_http_get_endpoints_validate(server):
    assert _get(server, "/api/versions")[0] == 200
    assert _get(server, "/api/compare?source=gold")[0] == 200
    assert _get(server, "/api/compare?source=nope")[0] == 400
    assert _get(server, "/api/items?ds=arc&router=v1")[0] == 200
    assert _get(server, "/api/items?ds=arc&router=v4")[0] == 400
    assert _get(server, "/api/items?ds=arc&router=zzz")[0] == 400
    assert _get(server, "/api/items?ds=arc&router=v3&source=gold")[0] == 400  # v3 needs source and point


def test_guards_still_apply_to_router_payloads(server):
    body = {"router": "v1", "ds": "banking77", "mode": "custom", "prompt": "I lost my card", "category": ""}
    assert _post(server, "/api/live/route", body, token=None)[0] == 403
    assert _post(server, "/api/live/route", body, token="wrong")[0] == 403
    assert _post(server, "/api/live/route", body, ctype="text/plain")[0] == 403
    assert _post(server, "/api/live/route", body, origin="http://evil.example")[0] == 403
    assert _post(server, "/api/live/route", body, host="evil.example")[0] == 403


def test_live_posts_reject_bad_router_and_category(server, monkeypatch):
    calls = []
    monkeypatch.setattr(web.live, "run", lambda *a, **k: calls.append(a) or {"results": [], "session": {}})
    base = {"ds": "banking77", "mode": "custom", "prompt": "x"}
    assert _post(server, "/api/live/route", {**base, "router": "v4", "category": ""})[0] == 400
    assert _post(server, "/api/live/route", {**base, "router": "cascade", "category": ""})[0] == 400
    assert _post(server, "/api/live/route", {**base, "router": 3, "category": ""})[0] == 400
    assert _post(server, "/api/live/route", {**base, "router": "static", "category": "general_info_query"})[0] == 400
    assert _post(server, "/api/live/route", {**base, "router": "v1", "category": "card_pin_atm"})[0] == 400  # a v2/v3 category, not v1
    assert _post(server, "/api/live/route", {**base, "router": "v1", "source": "x", "category": ""})[0] == 400
    assert not calls


@pytest.mark.parametrize("router", ["static", "v1", "v2", "v3"])
@pytest.mark.parametrize("ds", ["banking77", "arc"])
def test_live_item_mode_uses_the_versions_recorded_decision_and_the_full_prompt(server, monkeypatch, router, ds):
    seen = {}

    def fake_run(d, arms, prompt, row=None):
        seen.update(ds=d, arms=arms, prompt=prompt, row=row)
        return {"results": [], "worst_usd": 0.0, "session": {"spent": 0, "cap": 1, "calls": 0}}

    monkeypatch.setattr(web.live, "run", fake_run)
    monkeypatch.setattr(web.live, "worst_usd", lambda *a, **k: 0.01)
    monkeypatch.setattr(web.live, "classify", lambda *a, **k: pytest.fail("item mode must not call the Decider"))
    rows = web._heldout_rows(ds)
    ids = list(V._ids(ds))[:25]
    for rid in ids:
        seen.clear()
        status, out = _post(server, "/api/live/run", {"router": router, "ds": ds, "source": "gold", "point": "L70", "mode": "item", "id": rid,
                                                       "compare_opus": True})
        assert status == 200 and out["router"] == router
        rec = V.route_items(router, ds, "gold", "L70")[rid]
        assert out["chosen"] == rec["arm"] and out["category"] == rec["pred"] and out["how"] == "recorded"
        # the frozen policy of this version names the same arm
        if router == "v1":
            pol = V._v1_frozen(ds)["router"]["policy_by_predicted_type"]
            assert out["chosen"] == rr.v2_arm(pol, rec["pred"])
            assert out["policy_info"]["policy"] == pol[rec["pred"]]["policy"]
        elif router == "v2":
            pol = V._v2_frozen(ds)["router"]["policy_by_predicted_type"]
            assert out["chosen"] == rr.v2_arm(pol, rec["pred"])
        elif router == "static":
            assert out["chosen"] == V._static()["policy"][ds] and out["category"] is None
        else:
            assert out["chosen"] == web.Rule(ds, "gold", "L70").pick(out["category"])[0]
        want = [out["chosen"]] + (["opus"] if out["chosen"] != "opus" else [])
        assert seen["arms"] == want  # Opus appended when asked, never duplicated
        assert seen["prompt"] == rows[rid]["prompt"] and seen["row"]["id"] == rid  # full prompt, not the clipped display


def test_live_custom_mode_classifies_with_each_versions_criteria_file(server, monkeypatch):
    calls = []

    def fake_classify(ds, prompt, criteria_file=None):
        calls.append((ds, criteria_file))
        cat = {"v1": V.TierRule("v1", ds).categories[0], "v2": V.TierRule("v2", ds).categories[0]}.get(want_router[0]) or web.Rule(ds, "gold", "L50").categories[0]
        return {"category": cat, "confidence": 0.9, "latency_ms": 1.0}

    monkeypatch.setattr(web.live, "classify", fake_classify)
    monkeypatch.setattr(web.live, "worst_usd", lambda *a, **k: 0.01)
    seen = {}
    monkeypatch.setattr(web.live, "run", lambda d, arms, prompt, row=None: seen.update(arms=arms, prompt=prompt, row=row) or
                        {"results": [], "worst_usd": 0.0, "session": {"spent": 0, "cap": 1, "calls": 0}})
    want_router = [None]
    text = "  my own request " + "x" * 3000  # longer than the display clip: the whole text must reach live.run
    for ds in ("banking77", "arc"):
        for router in ("v1", "v2", "v3"):
            want_router[0] = router
            calls.clear()
            status, out = _post(server, "/api/live/run", {"router": router, "ds": ds, "source": "gold", "point": "L50", "mode": "custom",
                                                           "prompt": text, "category": "", "compare_opus": True})
            assert status == 200 and out["how"] == "decider" and out["router"] == router
            (cds, crit), = calls
            if router == "v1":
                assert crit == V.v1_files(ds)["criteria"]
                assert crit.name == ("criteria.arc.v2.json" if ds == "arc" else f"criteria.{ds}.json")
                pol = V._v1_frozen(ds)["router"]["policy_by_predicted_type"]
                assert out["chosen"] == rr.v2_arm(pol, out["category"]) and set(out["categories"]) == set(pol)
            elif router == "v2":
                assert crit.name == f"criteria.{ds}.v3.r{rr.criteria_round(ds)}.json"
                pol = V._v2_frozen(ds)["router"]["policy_by_predicted_type"]
                assert out["chosen"] == rr.v2_arm(pol, out["category"]) and set(out["categories"]) == set(pol)
            else:
                assert crit is None  # v3 keeps its original call
                assert out["chosen"] == web.Rule(ds, "gold", "L50").pick(out["category"])[0]
            assert seen["prompt"] == text.strip() and seen["row"] is None
            assert seen["arms"][0] == out["chosen"] and (seen["arms"][-1] == "opus")


def test_live_custom_static_does_not_classify_and_manual_category_is_per_version(server, monkeypatch):
    monkeypatch.setattr(web.live, "classify", lambda *a, **k: pytest.fail("static must not classify"))
    monkeypatch.setattr(web.live, "worst_usd", lambda *a, **k: 0.01)
    status, out = _post(server, "/api/live/route", {"router": "static", "ds": "drop", "mode": "custom", "prompt": "hello", "category": ""})
    assert status == 200 and out["chosen"] == V._static()["policy"]["drop"] and out["how"] == "static" and out["categories"] == [] and out["category"] is None
    monkeypatch.setattr(web.live, "classify", lambda *a, **k: pytest.fail("a chosen category must not call the Decider"))
    cat = V.TierRule("v1", "banking77").categories[0]
    status, out = _post(server, "/api/live/route", {"router": "v1", "ds": "banking77", "mode": "custom", "prompt": "hello", "category": cat})
    assert status == 200 and out["how"] == "manual" and out["category"] == cat and out["policy_info"]["policy"] in ("always_small", "always_large")


def test_live_custom_without_decider_asks_for_a_category_of_that_version(server, monkeypatch):
    def refuse(*a, **k):
        raise web.live.Refused("The Decider server is not running")

    monkeypatch.setattr(web.live, "classify", refuse)
    status, out = _post(server, "/api/live/route", {"router": "v1", "ds": "arc", "mode": "custom", "prompt": "hello", "category": ""})
    assert status == 200 and out["need_category"] and set(out["categories"]) == set(V.TierRule("v1", "arc").categories)


def test_v4_is_mapped_to_the_cascade_only_inside_the_web_layer():
    assert V.INTERNAL_ID == {"v4": "cascade"}
    assert "cascade" not in V.BY_ID and "v4" in V.BY_ID
