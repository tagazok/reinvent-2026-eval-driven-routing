"""The web replay UI: aggregates reconcile with the committed results, inputs are validated, GET only."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from routing_demo.web import server as web_server


@pytest.fixture(scope="module")
def web():
    return web_server


def test_overview_covers_nine_datasets(web):
    ov = web.build_overview()
    assert len(ov["datasets"]) == 9
    assert ov["n_items"] == sum(d["n"] for d in ov["datasets"])
    assert set(ov["pooled_arms"]) == {"luna", "sonnet", "opus"}
    assert ov["pooled_arms"]["luna"]["usd"] < ov["pooled_arms"]["sonnet"]["usd"] < ov["pooled_arms"]["opus"]["usd"]


@pytest.mark.parametrize("source", ["gold", "judge"])
def test_curve_has_every_dial_position(web, source):
    curve = web.build_curve(source)  # replay raises SystemExit if a row disagrees with the committed result
    assert list(curve) == ["L50", "L60", "L70", "L80", "L86"]
    for point in curve.values():
        assert len(point["rows"]) == 9
        assert sum(point["pooled"]["mix"].values()) == sum(r["n"] for r in point["rows"])


def test_items_reconcile_with_the_curve(web):
    items = web.build_items("banking77", "gold", "L50")
    row = next(r for r in web.build_curve("gold")["L50"]["rows"] if r["dataset"] == "banking77")
    chosen = [it["answers"][it["chosen"]] for it in items["items"]]
    assert items["n"] == row["n"]
    assert sum(c["pass"] for c in chosen) / len(chosen) == pytest.approx(row["accuracy"])
    assert sum(c["usd"] for c in chosen) == pytest.approx(row["routed_usd"])


def test_rule_scores_pick_the_chosen_model(web):
    for it in web.build_items("banking77", "gold", "L50")["items"]:
        if it["why"] == "rule":
            best = max(it["scores"].values())
            assert it["scores"][it["chosen"]] == pytest.approx(best)


def test_route_rejects_unknown_parameters(web):
    for query in ({"ds": ["../etc"], "source": ["gold"], "point": ["L50"]},
                  {"ds": ["arc"], "source": ["x"], "point": ["L50"]},
                  {"ds": ["arc"], "source": ["gold"], "point": ["L99"]}):
        with pytest.raises(ValueError):
            web.route("/api/items", query)


def test_http_is_read_only_and_confined_to_static(web):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    srv.verbose = False
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert b"Eval-driven LLM routing" in urllib.request.urlopen(base + "/").read()
        assert json.load(urllib.request.urlopen(base + "/api/overview"))["n_items"] > 0
        for path, code in (("/../server.py", 404), ("/api/curve?source=nope", 400)):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + path)
            assert e.value.code == code
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(base + "/api/overview", data=b"{}", method="POST"))
        assert e.value.code == 405
    finally:
        srv.shutdown()


def test_frozen_policies_equal_the_rule_for_every_dataset_point_and_source(web):
    """argmax of (dq - 1000*dc/lambda) over Luna, Sonnet, Opus reproduces all 440 frozen category choices."""
    rr = web.rr
    checked = 0
    for ds, _ in rr.DATASETS:
        router = web._frozen(ds)["router"]
        for source in web.SOURCES:
            for point in rr.POINTS:
                lam = router["lambda_usd_per_1000_answers_per_point"][point]
                block = router["routers"][source][point]
                for cat, ev in router["dev_evidence"][source].items():
                    score = {"luna": 0.0}
                    for m in ("sonnet", "opus"):
                        score[m] = ev[f"dq_{m}"] - (0.0 if lam is None else 1000.0 * ev[f"dc_{m}_usd"] / lam)
                    best = max(score.values())
                    pick = next(m for m in rr.ARMS if abs(score[m] - best) < 1e-12)  # ties go to the cheaper model
                    want = block["policy"][cat] if ev["n"] >= 5 else block["dataset_level_choice"]
                    assert pick == want, (ds, source, point, cat)
                    checked += 1
    assert checked == 440


# ---- live mode: no real Bedrock call is ever made here; `live.run` is replaced by a stub ----

@pytest.fixture()
def server(web):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    srv.verbose = False
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", srv.server_address[1]
    srv.shutdown()


def _post(base, path, body, token=None, host=None, origin=None, ctype="application/json"):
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


def test_page_carries_a_token_and_live_posts_need_it(web, server):
    base, port = server
    html = urllib.request.urlopen(base + "/").read().decode()
    assert web.TOKEN in html and "__DEMO_TOKEN__" not in html
    body = {"ds": "banking77", "source": "gold", "point": "L70", "mode": "custom", "prompt": "I lost my card", "category": ""}
    assert _post(base, "/api/live/route", body)[0] == 403                                   # no token
    assert _post(base, "/api/live/route", body, token="wrong")[0] == 403                    # wrong token
    assert _post(base, "/api/live/route", body, token=web.TOKEN, ctype="text/plain")[0] == 403
    assert _post(base, "/api/live/route", body, token=web.TOKEN, origin="http://evil.example")[0] == 403
    assert _post(base, "/api/live/route", body, token=web.TOKEN, host="evil.example")[0] == 403  # DNS rebinding


def test_live_posts_validate_input_and_refuse_without_arming(web, server, monkeypatch):
    base, _ = server
    calls = []
    monkeypatch.setattr(web.live, "run", lambda *a, **k: calls.append(a) or {"results": [], "session": {}})
    ok = {"ds": "banking77", "source": "gold", "point": "L70", "mode": "custom", "prompt": "x", "category": "not-a-category"}
    assert _post(base, "/api/live/route", ok, token=web.TOKEN)[0] == 400                    # unknown category
    assert _post(base, "/api/live/route", {**ok, "ds": "nope", "category": ""}, token=web.TOKEN)[0] == 400
    assert _post(base, "/api/live/route", {**ok, "prompt": "", "category": ""}, token=web.TOKEN)[0] == 400
    assert _post(base, "/api/live/route", {**ok, "mode": "item", "id": "nope"}, token=web.TOKEN)[0] == 400
    assert _post(base, "/api/live/nothing", {}, token=web.TOKEN)[0] == 404
    assert not calls


def test_live_run_uses_the_rule_pick_and_the_full_prompt(web, server, monkeypatch):
    base, _ = server
    seen = {}

    def fake_run(ds, arms, prompt, row=None):
        seen.update(ds=ds, arms=arms, prompt=prompt, row=row)
        return {"results": [], "worst_usd": 0.0, "session": {"spent": 0, "cap": 1, "calls": 0}}

    monkeypatch.setattr(web.live, "run", fake_run)
    monkeypatch.setattr(web.live, "worst_usd", lambda *a, **k: 0.01)
    ds, source, point = "banking77", "gold", "L70"
    rid = next(iter(web._heldout_rows(ds)))
    status, out = _post(base, "/api/live/run", {"ds": ds, "source": source, "point": point, "mode": "item", "id": rid,
                                               "compare_opus": True}, token=web.TOKEN)
    assert status == 200
    rule = web.Rule(ds, source, point)
    assert out["chosen"] == rule.pick(out["category"])[0]
    assert seen["arms"][0] == out["chosen"] and (seen["arms"] == [out["chosen"]] or seen["arms"][-1] == "opus")
    assert seen["prompt"] == web._heldout_rows(ds)[rid]["prompt"]                            # full prompt, not the clipped display
    assert seen["row"]["id"] == rid


def test_live_status_never_leaks_the_token_or_account(web, server):
    base, _ = server
    txt = urllib.request.urlopen(base + "/api/live/status").read().decode()
    assert web.TOKEN not in txt
    assert json.loads(txt)["armed"] is False


def test_arm_requires_confirmation_and_a_sane_cap(web, server, monkeypatch):
    base, _ = server
    monkeypatch.setattr(web.live, "check_credentials", lambda: {"ok": True})
    for body in ({"cap": 1.0}, {"cap": 1.0, "confirm": False}, {"cap": -1, "confirm": True}, {"cap": 10**6, "confirm": True}, {"confirm": True}):
        status, _ = _post(base, "/api/live/arm", body, token=web.TOKEN)
        assert status in (400, 409), body
    assert web.live.status()["armed"] is False


def test_profile_is_typed_validated_and_never_requires_the_authors_profile(web, server, monkeypatch):
    base, _ = server
    m = web.live._models()
    monkeypatch.delenv("DEMO_AWS_PROFILE", raising=False)
    monkeypatch.setitem(m.CONFIG, "aws_profile", "no-such-profile-on-this-machine")
    assert m.aws_profile() is None                                   # falls back to the default credential chain
    monkeypatch.setenv("DEMO_AWS_PROFILE", "my-sso")
    assert m.aws_profile() == "my-sso"
    monkeypatch.setenv("DEMO_AWS_PROFILE", m.DEFAULT_CHAIN)
    assert m.aws_profile() is None
    assert _post(base, "/api/live/profile", {"profile": "bad profile; rm -rf"}, token=web.TOKEN)[0] == 409
    assert _post(base, "/api/live/profile", {"profile": "x" * 200}, token=web.TOKEN)[0] == 409
    assert _post(base, "/api/live/profile", {"profile": "team-dev.1"}, token=web.TOKEN)[1]["profile"] == "team-dev.1"
    assert _post(base, "/api/live/profile", {"profile": ""}, token=web.TOKEN)[1]["profile"] == m.DEFAULT_CHAIN
