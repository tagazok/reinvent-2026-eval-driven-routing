"""The startup wizard of the web UI: flags, terminal questions (injected input), the Decider branches, the start hash.
No terminal, no Decider and no network: probe, installed and start are injected."""
import argparse

import pytest

from routing_demo.web import launch, server


def _args(**kw):
    ap = argparse.ArgumentParser()
    launch.add_flags(ap)
    a = ap.parse_args([])
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def _inputs(*answers):
    it = iter(answers)
    seen = []

    def fn(prompt):
        seen.append(prompt)
        return next(it)
    fn.seen = seen
    return fn


KW = dict(points=lambda src: [(p, f"line {p}") for p in launch.rr.POINTS], mapping=lambda r: f"{r} map")


def resolve(args, inp=None, tty=True, probe=lambda: True, installed=lambda: True, start=lambda: True):
    out = []
    st = launch.resolve(args, input_fn=inp or _inputs(), is_tty=tty, out=out.append, probe=probe, installed=installed, start=start, **KW)
    return st, "\n".join(out)


def test_non_tty_never_prompts_and_uses_defaults():
    st, _ = resolve(_args(), inp=lambda p: pytest.fail("must not prompt"), tty=False)
    assert st == launch.DEFAULTS


@pytest.mark.parametrize("flag", [{"mode": "recorded"}, {"version": "v2"}, {"point": "L80"}, {"yes": True}, {"no_prompt": True}, {"source": "judge"}])
def test_any_flag_skips_the_prompts_on_a_terminal(flag):
    st, _ = resolve(_args(**flag), inp=lambda p: pytest.fail("must not prompt"))
    assert st["mode"] == "recorded"


def test_flags_fill_the_state():
    st, _ = resolve(_args(mode="recorded", version="v3", point="L80", source="judge"))
    assert (st["router"], st["point"], st["source"]) == ("v3", "L80", "judge")
    assert resolve(_args(point="L86"))[0]["router"] == "v3"  # --point alone implies v3
    with pytest.raises(SystemExit):
        resolve(_args(version="v1", point="L80"))
    with pytest.raises(SystemExit):
        resolve(_args(version="v3", mapping="frozen"))


def test_live_flag_defaults_to_the_live_decider_but_falls_back_when_not_installed(monkeypatch):
    st, out = resolve(_args(mode="live"))
    assert (st["mode"], st["decider"]) == ("live", "live") and "running" in out
    st, out = resolve(_args(mode="live"), probe=lambda: False, installed=lambda: False)
    assert st["decider"] == "recorded" and "not installed" in out
    st, out = resolve(_args(mode="live", decider="recorded"), probe=lambda: pytest.fail("not asked for"))
    assert st["decider"] == "recorded"


def test_wizard_defaults_with_enter_everywhere():
    st, out = resolve(_args(), inp=_inputs("", "", "", ""))
    assert st == launch.DEFAULTS and "Recorded answers ($0, no AWS)" in out and "not available" in out  # v4 listed as unavailable


def test_wizard_live_decider_v3_point():
    inp = _inputs("2", "2", "v3", "4")
    st, out = resolve(_args(), inp=inp)
    assert st == {"mode": "live", "decider": "live", "router": "v3", "source": "gold", "point": "L80"}
    assert "line L50" in out and "line L86" in out  # the real dial positions, one line each


def test_wizard_live_with_recorded_labels_v1():
    inp = _inputs("live", "1", "2")
    st, out = resolve(_args(), inp=inp, probe=lambda: pytest.fail("recorded labels need no Decider"))
    assert (st["mode"], st["decider"], st["router"]) == ("live", "recorded", "v1") and "v1 map" in out


def test_wizard_recorded_skips_the_classification_question_and_static_has_no_parameter():
    answers = iter(["", "static"])  # data source, version: no classification question, no parameter question
    st = launch.resolve(_args(), input_fn=lambda p: next(answers), is_tty=True, out=lambda s: None, **KW)
    assert (st["mode"], st["decider"], st["router"]) == ("recorded", "recorded", "static")


def test_wizard_rejects_bad_answers_and_unavailable_v4():
    answers = iter(["", "9", "v4", "v2"])
    msgs = []
    st = launch.resolve(_args(), input_fn=lambda p: next(answers), is_tty=True, out=msgs.append, **KW)
    assert st["router"] == "v2" and sum("not one of the choices" in m for m in msgs) == 2


def test_decider_not_running_offers_to_start_and_waits():
    started = []
    st, out = resolve(_args(), inp=_inputs("2", "2", "", "", "y"), probe=lambda: False, installed=lambda: True, start=lambda: started.append(1) or True)
    assert started == [1] and st["decider"] == "live"
    st, out = resolve(_args(), inp=_inputs("2", "2", "", "", "n"), probe=lambda: False, installed=lambda: True, start=lambda: pytest.fail("declined"))
    assert st["decider"] == "live" and "disabled" in out  # the page shows the switch off with the reason
    st, out = resolve(_args(), inp=_inputs("2", "2", "", "", "y"), probe=lambda: False, installed=lambda: True, start=lambda: False)
    assert st["decider"] == "recorded" and "did not start" in out


def test_decider_not_installed_falls_back_after_confirmation_or_stops():
    st, out = resolve(_args(), inp=_inputs("2", "2", "", "", ""), probe=lambda: False, installed=lambda: False)
    assert st["decider"] == "recorded" and "not installed" in out
    with pytest.raises(SystemExit):
        resolve(_args(), inp=_inputs("2", "2", "", "", "n"), probe=lambda: False, installed=lambda: False)


def test_start_hash_is_what_the_page_reads():
    h = launch.start_hash({"mode": "live", "decider": "live", "router": "v3", "source": "judge", "point": "L80"})
    assert h == "#tab=router&router=v3&source=judge&point=L80&mode=live&decider=live"
    assert launch.start_hash({"mode": "recorded", "decider": "recorded", "router": "v1", "source": "gold", "point": "L50"}) == "#tab=router&router=v1&mode=recorded&decider=recorded"


def test_real_option_lists_come_from_the_registry_and_the_replay():
    assert [p for p, _ in launch.point_options("gold")] == list(launch.rr.POINTS)
    assert all("accuracy" in line for _, line in launch.point_options("gold"))
    assert "Luna" in launch.mapping_summary("v2") and "Opus" in launch.mapping_summary("v1")
    assert ("v4", "v4 (cascade)") == launch.version_options()[-1][:2] and launch.version_options()[-1][2]


def test_server_main_wires_the_wizard_flags(monkeypatch):
    got = {}
    monkeypatch.setattr(server, "build_overview", lambda: {"n_items": 1})
    monkeypatch.setattr(server, "cached", lambda k, fn: None)
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda *a, **k: type("S", (), {"serve_forever": lambda self: got.setdefault("served", True)})())
    server.main(["--no-open", "--mode", "recorded", "--version", "v2", "--yes"])
    assert got["served"]


# ----------------------------------------------------------------------------- demo/app: the live web app
def _app(**kw):
    return _args(app=True, **kw)


def test_app_never_asks_about_the_decider_or_the_data_source_and_starts_it_without_a_prompt():
    answers = iter(["", ""])  # version, parameter only
    asked = []

    def inp(prompt):
        asked.append(prompt)
        return next(answers)
    started = []
    out = []
    st = launch.resolve(_app(), input_fn=inp, is_tty=True, out=out.append, probe=lambda: False, installed=lambda: True,
                        start=lambda: started.append(1) or True, **KW)
    text = "\n".join(out)
    assert started == [1] and len(asked) == 2  # no "Start it now?" question
    assert (st["mode"], st["decider"], st["router"]) == ("live", "live", "v3")
    assert "1) Data source" not in text and "2) Classification" not in text and "3) Router version" in text and "4) Parameter" in text
    assert "./demo/decider.sh start" in text and "ready on 127.0.0.1:8765" in text


def test_app_decider_not_installed_continues_without_a_prompt():
    out = []
    st = launch.resolve(_app(yes=True), input_fn=lambda p: pytest.fail("no prompt"), is_tty=True, out=out.append,
                        probe=lambda: False, installed=lambda: False, start=lambda: pytest.fail("not installed"), **KW)
    text = "\n".join(out)
    assert st["mode"] == "live" and st["decider"] == "live"  # the page keeps the switch, disabled because the Decider is down
    assert "not installed" in text and "switch will be disabled" in text


def test_app_no_decider_skips_the_start_and_defaults_to_recorded_labels():
    out = []
    st = launch.resolve(_app(no_decider=True, yes=True), input_fn=lambda p: pytest.fail("no prompt"), is_tty=True, out=out.append,
                        probe=lambda: pytest.fail("not probed"), installed=lambda: pytest.fail("not checked"), start=lambda: pytest.fail("not started"), **KW)
    assert st["decider"] == "recorded" and "--no-decider" in "\n".join(out)


def test_app_decider_already_up_and_start_failure():
    out = []
    st = launch.resolve(_app(yes=True), is_tty=False, out=out.append, probe=lambda: True, **KW)
    assert st["decider"] == "live" and "running on 127.0.0.1:8765" in "\n".join(out)
    out.clear()
    st = launch.resolve(_app(yes=True), is_tty=False, out=out.append, probe=lambda: False, installed=lambda: True, start=lambda: False, **KW)
    assert "FAIL" in "\n".join(out) and st["decider"] == "live"  # the page shows the switch disabled


def test_app_flags_skip_the_version_questions_and_recorded_mode_is_refused():
    st = launch.resolve(_app(version="v2"), input_fn=lambda p: pytest.fail("flags skip prompts"), is_tty=True, out=lambda s: None,
                        probe=lambda: True, **KW)
    assert st["router"] == "v2" and st["mode"] == "live"
    with pytest.raises(SystemExit):
        launch.resolve(_app(mode="recorded"), is_tty=False, out=lambda s: None, **KW)
    with pytest.raises(SystemExit):
        launch.resolve(_args(no_decider=True), is_tty=False, out=lambda s: None, **KW)  # --no-decider belongs to the app


def test_narration_lines_have_a_step_name_and_a_status():
    out = []
    launch.narrate_python(out.append)
    launch.narrate_config({"mode": "live", "decider": "live", "router": "v3", "source": "gold", "point": "L80"}, out.append)
    launch.narrate_server("http://127.0.0.1:8780/", 8780, "live", out.append)
    text = "\n".join(out)
    assert out[0].startswith("[ok  ] python") and "uv" in text
    assert "version v3, dial L80, tuned on gold, classification live local Decider" in text
    assert "per-process token" in text and "PAID" in text and "arm it in the browser" in text and "at most $25" in text and "Ctrl-C" in text
    rec = []
    launch.narrate_server("http://127.0.0.1:8780/", 8780, "recorded", rec.append)
    assert "Recorded mode: $0" in "\n".join(rec) and "PAID" not in "\n".join(rec)


def test_narrate_aws_reports_account_suffix_or_the_reason_and_never_raises():
    from routing_demo.web import live
    out = []
    assert launch.narrate_aws(out.append, check=lambda: {"account_suffix": "1234", "profile": "p", "region": "r"}) is True
    assert "free STS" in out[0] and "account ending 1234" in out[1]
    out.clear()

    def bad():
        raise live.Refused("AWS credentials from p did not authenticate (X).")
    assert launch.narrate_aws(out.append, check=bad) is False and "FAIL" in out[1] and "did not authenticate" in out[1]


def test_server_main_narrates_every_step_without_aws_in_recorded_mode(monkeypatch, capsys):
    monkeypatch.setattr(server, "build_overview", lambda: {"n_items": 1})
    monkeypatch.setattr(server, "cached", lambda k, fn: None)
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda *a, **k: type("S", (), {"serve_forever": lambda self: None})())
    from routing_demo.web import live
    monkeypatch.setattr(live, "check_credentials", lambda: pytest.fail("recorded mode makes no AWS call"))
    server.main(["--no-open", "--yes", "--port", "8123"])
    out = capsys.readouterr().out
    for name in ("python", "uv", "config", "aws", "data", "server", "cost", "stop", "page"):
        assert f"] {name}" in out, name
    assert "not needed in Recorded mode" in out and "http://127.0.0.1:8123/" in out and "#tab=router&router=v3" in out


def test_server_main_live_checks_aws_once_with_the_free_call(monkeypatch, capsys):
    from routing_demo.web import live
    n = []
    monkeypatch.setattr(server, "build_overview", lambda: {"n_items": 1})
    monkeypatch.setattr(server, "cached", lambda k, fn: None)
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda *a, **k: type("S", (), {"serve_forever": lambda self: None})())
    monkeypatch.setattr(launch, "decider_up", lambda: True)
    monkeypatch.setattr(live, "check_credentials", lambda: n.append(1) or {"account_suffix": "9876", "profile": "prof", "region": "us-east-1"})
    server.main(["--no-open", "--app", "--yes"])
    out = capsys.readouterr().out
    assert n == [1] and "account ending 9876" in out and "PAID" in out
