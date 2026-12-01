"""The one CLI entry point: help map, delegation, cost refusals and warnings, doctor. Nothing is executed for real:
the child-process runner and the web server are stubbed, and doctor never calls the network."""
import json
import os
import socket
import stat

import pytest

from routing_demo import cli, launcher, paths

SUBCOMMANDS = ["web", "stage", "decider", "setup", "preflight", "doctor", "run", "list"]


def test_help_lists_every_subcommand_and_the_configuration_map(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    for sub in SUBCOMMANDS:
        assert f"\n    {sub} " in out
    assert "configurations (cost" in out and "PAID" in out and "free" in out
    for n in ("1 web, recorded", "2 web, live", "3 stage, offline", "4 stage, live", "5 Decider server", "6 router replay", "7 setup and preflight"):
        assert n in out


@pytest.mark.parametrize("sub,word", [("web", "PAID"), ("stage", "PAID"), ("decider", "free"), ("setup", "PAID"), ("preflight", "PAID"), ("doctor", "free")])
def test_each_subcommand_help_says_free_or_paid(sub, word, capsys):
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    help_text = capsys.readouterr().out
    line = help_text[help_text.index(f"    {sub} "):].split("\n\n")[0]
    assert word in line.replace("\n", " ")


def test_unknown_subcommand_exits_2(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["frobnicate"])
    assert e.value.code == 2


@pytest.fixture()
def calls(monkeypatch):
    got = []
    monkeypatch.setattr(launcher, "run_cmd", lambda cmd: got.append(cmd) or 0)
    return got


def test_stage_offline_delegates_without_cost_gate(calls, capsys):
    cli.main(["stage", "act2", "--offline"])
    (cmd,) = calls
    assert cmd[1:4] == ["-m", "routing_demo.stage.demo", "act2"] and "--offline" in cmd
    assert "WARNING" not in capsys.readouterr().err


@pytest.mark.parametrize("act", ["act1", "act2"])
def test_stage_live_warns_and_refuses_without_yes(calls, capsys, act):
    with pytest.raises(SystemExit) as e:
        cli.main(["stage", act])
    assert e.value.code == 2 and calls == []
    err = capsys.readouterr().err
    assert "PAID" in err and "--yes" in err


def test_stage_live_with_yes_warns_once_then_delegates_without_the_yes_flag(calls, capsys):
    cli.main(["stage", "act2", "--yes", "--router", "labels"])
    (cmd,) = calls
    assert "--offline" not in cmd and "--yes" not in cmd and cmd[-4:-2] == ["--router", "labels"] or "labels" in cmd
    assert capsys.readouterr().err.count("WARNING") == 1


def test_decider_setup_preflight_delegate_to_the_scripts_and_pass_args_through(calls, capsys):
    cli.main(["decider", "status"])
    cli.main(["setup"])
    cli.main(["preflight", "--rebench"])
    assert [os.path.basename(c[0]) for c in calls] == ["decider.sh", "setup.sh", "preflight.sh"]
    assert calls[0][1] == "status" and calls[2][1:] == ["--rebench"]
    err = capsys.readouterr().err
    assert err.count("WARNING") == 2  # setup and preflight are paid, the Decider is not


def test_child_exit_code_is_returned(monkeypatch):
    monkeypatch.setattr(launcher, "run_cmd", lambda cmd: 3)
    with pytest.raises(SystemExit) as e:
        cli.main(["decider", "stop"])
    assert e.value.code == 3


def test_web_live_prints_the_cost_note_and_does_not_arm(monkeypatch, capsys):
    from routing_demo.web import live, server
    seen = {}
    monkeypatch.setattr(server, "main", lambda argv: seen.setdefault("argv", argv))
    monkeypatch.setattr(live, "arm", lambda *a, **k: pytest.fail("launching must not arm live mode"))
    cli.main(["web", "--live", "--port", "8801", "--no-open"])
    assert seen["argv"][:3] == ["--port", "8801", "--no-open"] and seen["argv"][-2:] == ["--mode", "live"]
    err = capsys.readouterr().err
    assert "Live mode is paid" in err and "spend cap" in err and "browser" in err
    assert live._state["armed"] is False


def test_web_recorded_has_no_warning_and_live_conflicts_with_recorded(monkeypatch, capsys):
    from routing_demo.web import server
    monkeypatch.setattr(server, "main", lambda argv: None)
    cli.main(["web", "--no-open"])
    assert "WARNING" not in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main(["web", "--live", "--mode", "recorded"])


def test_delegate_targets_exist():
    for script in ("decider.sh", "setup.sh", "preflight.sh", "run", "launch-web.sh", "app", "launch-stage-offline.sh",
                   "launch-stage-live.sh", "launch-offline.sh"):
        f = paths.DEMO_ROOT / script
        assert f.is_file() and f.stat().st_mode & stat.S_IXUSR, script
    import importlib
    for mod in ("routing_demo.web.server", "routing_demo.web.launch", "routing_demo.launcher"):
        importlib.import_module(mod)
    assert importlib.util.find_spec("routing_demo.stage.demo") is not None  # not imported: it needs rich, boto3 and httpx


def test_doctor_is_offline_and_returns_the_expected_structure(monkeypatch, capsys):
    from routing_demo.web import launch, live

    def no_network(*a, **k):
        raise AssertionError("doctor must not open a connection")
    monkeypatch.setattr(socket, "create_connection", no_network)  # the Decider probe would call this: patch it one level up
    monkeypatch.setattr(launch, "decider_up", lambda: False)
    monkeypatch.setattr(live, "check_credentials", lambda: pytest.fail("no AWS call without --aws"))
    rep = launcher.doctor()
    assert set(rep) == {"checks", "configurations", "aws_checked"} and rep["aws_checked"] is False
    for key in ("python", "uv", "boto3", "httpx", "rich", "data", "decider_server", "bcb_sandbox", "disk_free_gb", "aws"):
        assert {"ok", "detail"} <= set(rep["checks"][key])
    assert rep["checks"]["aws"]["ok"] is None and "--aws" in rep["checks"]["aws"]["detail"]
    ids = [c["id"] for c in rep["configurations"]]
    assert ids == [1, 2, 3, 4, 5, 6, 7]
    assert all(c["ready"] in ("yes", "no", "unknown") and c["cost"] in ("free", "paid") for c in rep["configurations"])
    by = {c["id"]: c for c in rep["configurations"]}
    assert by[2]["ready"] != "yes" and "aws" in by[2]["unchecked"] + by[2]["missing"]  # live is never "ready" before the AWS check
    cli.main(["doctor", "--json"])
    assert json.loads(capsys.readouterr().out)["configurations"][0]["id"] == 1
    cli.main(["doctor"])
    assert "What can run now" in capsys.readouterr().out


def test_doctor_aws_makes_the_single_sts_check_through_the_web_layer(monkeypatch):
    from routing_demo.web import launch, live
    n = []
    monkeypatch.setattr(launch, "decider_up", lambda: True)
    monkeypatch.setattr(launcher, "_have", lambda m: True)
    monkeypatch.setattr(live, "check_credentials", lambda: n.append(1) or {"account_suffix": "1234", "profile": "p", "region": "r"})
    rep = launcher.doctor(aws=True)
    assert n == [1] and rep["checks"]["aws"]["ok"] is True and "1234" in rep["checks"]["aws"]["detail"]
    assert {c["id"]: c for c in rep["configurations"]}[4]["ready"] == "yes"


def test_run_and_list_still_work(capsys):
    cli.main(["run", "--router", "v2"])
    assert "v2" in capsys.readouterr().out
    cli.main(["list"])
    assert "no-nova" in capsys.readouterr().out


def test_stray_arguments_are_rejected_except_for_setup_and_preflight():
    with pytest.raises(SystemExit) as e:
        cli.main(["doctor", "--rebench"])
    assert e.value.code == 2


def test_app_is_the_renamed_live_launcher_and_calls_the_one_entry_point():
    app = (paths.DEMO_ROOT / "app").read_text()
    assert app.startswith("#!/usr/bin/env bash") and "set -euo pipefail" in app and 'CDPATH= cd "$(dirname "$0")"' in app
    assert "exec ./run web --app" in app and "PAID" in app and "--no-decider" in app
    assert not (paths.DEMO_ROOT / ("launch-web-" + "live.sh")).exists()


def test_no_stale_mention_of_the_old_launcher_name():
    root = paths.REPO_ROOT
    for rel in ("README.md", "AGENTS.md", "demo/README.md", "demo/DEMO.md", "demo/RUNBOOK.md", ".cursor/rules/shell.mdc", "demo/launch-web.sh",
                "demo/run", "demo/app", "demo/src/routing_demo/launcher.py", "demo/src/routing_demo/web/launch.py", "demo/tests/test_cli_entry.py"):
        text = (root / rel).read_text()
        assert "launch-web-" + "live" not in text, rel


def test_web_app_flag_goes_through_the_cli_and_warns_that_live_is_paid(monkeypatch, capsys):
    from routing_demo.web import live, server
    seen = {}
    monkeypatch.setattr(server, "main", lambda argv: seen.setdefault("argv", argv))
    monkeypatch.setattr(live, "arm", lambda *a, **k: pytest.fail("launching must not arm live mode"))
    cli.main(["web", "--app", "--no-decider", "--yes"])
    assert "--app" in seen["argv"] and "--no-decider" in seen["argv"] and "--yes" in seen["argv"]
    assert "Live mode is paid" in capsys.readouterr().err
