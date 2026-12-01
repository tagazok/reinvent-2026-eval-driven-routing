"""The subcommands of `routing-demo` that start things: web UI, stage demo, Decider, setup, preflight, doctor.

Stdlib only at import time, so `routing-demo web` and `routing-demo doctor` run in the light environment (no torch).
Every subcommand delegates to the module or script that already does the work; nothing is reimplemented here.
`demo/run` is the shell bootstrap that picks the right environment and execs `routing-demo`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from routing_demo import paths

DEMO = paths.DEMO_ROOT
COMMANDS = ("web", "stage", "decider", "setup", "preflight", "doctor")

OVERVIEW = """\
configurations (cost, what each needs, command):
  1 web, recorded answers   free   no AWS, no Decider   routing-demo web            (./demo/launch-web.sh)
  2 web, live Bedrock       PAID   AWS credentials; Decider optional   routing-demo web --app    (./demo/app)
  3 stage, offline replay   free   no AWS, no Decider   routing-demo stage act2 --offline   (./demo/launch-stage-offline.sh)
  4 stage, live             PAID   AWS credentials + Decider   routing-demo stage act1|act2 --yes   (./demo/launch-stage-live.sh)
  5 Decider server          free   local model (setup downloads it)   routing-demo decider start|stop|status
  6 router replay CLI       free   no AWS, no Decider   routing-demo run | list
  7 setup and preflight     PAID (cents)   AWS credentials   routing-demo setup | preflight
  check this machine        free, read-only   routing-demo doctor [--aws]

`./demo/run <subcommand>` does the same and picks the lightest environment for you."""

COST = {
    "web_live": "Live mode is paid: each request calls Amazon Bedrock. Nothing is armed from here; you arm it in the browser with a session spend cap (max $25) and the ledger budget in demo/config.json applies.",
    "stage": "PAID: stage {act} without --offline calls Amazon Bedrock (act2 about $0.17) and needs the local Decider. Spend is written to data/spend_ledger.jsonl.",
    "setup": "setup.sh makes one Nova Micro call and one judge call (well under $0.01) and downloads about 4.5 GB.",
    "preflight": "preflight.sh runs one full Act 2 on Bedrock (about $0.17); --rebench adds about $1.",
}


# ----------------------------------------------------------------------------- argparse
def add_subparsers(sub) -> None:
    w = sub.add_parser("web", help="web UI for the router replay. Free in recorded mode; --live is PAID once armed in the browser",
                       description="Web UI on 127.0.0.1. With no flags on a terminal it asks four questions (data source, classification, version, parameter); flags skip them.")
    w.add_argument("--live", action="store_true", help="open in Live mode (same as --mode live). Paid; arming stays in the browser")
    w.add_argument("--port", type=int, default=8780)
    w.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    w.add_argument("--verbose", action="store_true")
    from routing_demo.web import launch
    launch.add_flags(w)

    s = sub.add_parser("stage", help="stage demo (rich). act2 --offline is free; anything else is PAID and needs the Decider",
                       description="Delegates to routing_demo.stage.demo without changing its flags. Without --offline it calls Bedrock, so --yes is required.")
    s.add_argument("act", choices=["act1", "act2"])
    s.add_argument("--offline", action="store_true", help="replay data/recorded_run.json: free, no AWS, no Decider")
    s.add_argument("--router", choices=["decider", "labels"], default="decider")
    s.add_argument("--workers", type=int, default=5)
    s.add_argument("--yes", action="store_true", help="accept the cost warning (required without --offline)")

    d = sub.add_parser("decider", help="local Decider server: start | stop | status (free; wraps decider.sh)")
    d.add_argument("action", choices=["start", "stop", "status"])

    for name, text in (("setup", "one-time setup: environment, Decider download (4.5 GB), AWS check (PAID, under $0.01); wraps setup.sh"),
                       ("preflight", "check before a rehearsal or the talk (PAID, about $0.17); wraps preflight.sh")):
        sub.add_parser(name, help=text, description=text + ". Extra arguments (for example preflight --rebench) go to the script unchanged.")

    c = sub.add_parser("doctor", help="what can run on this machine now (free, read-only)",
                       description="Read-only. Checks Python, uv, packages, data, the Decider, the BigCodeBench sandbox and disk, then lists which configuration can run. "
                                   "The AWS check (one free STS call) runs only with --aws.")
    c.add_argument("--aws", action="store_true", help="also check AWS credentials with one STS GetCallerIdentity call (free)")
    c.add_argument("--json", action="store_true", help="print the result as JSON")


# ----------------------------------------------------------------------------- delegation
def run_cmd(cmd: list[str]) -> int:
    """Run a child process (script or module) and return its exit code. The single place that starts processes."""
    env = dict(os.environ)
    src = str(paths.PACKAGE_DIR.parent)
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return subprocess.call(cmd, cwd=DEMO, env=env)


def _warn(msg: str) -> None:
    print("WARNING: " + msg, file=sys.stderr, flush=True)


def web_argv(a) -> list[str]:
    argv = ["--port", str(a.port)]
    if a.no_open:
        argv.append("--no-open")
    if a.verbose:
        argv.append("--verbose")
    if a.live and a.mode == "recorded":
        raise SystemExit("--live and --mode recorded contradict each other.")
    for name in ("mode", "decider", "version", "point", "mapping", "source"):
        v = getattr(a, name)
        if v:
            argv += [f"--{name}", v]
    if a.live and not a.mode:
        argv += ["--mode", "live"]
    for flag in ("app", "no_decider", "yes", "no_prompt"):
        if getattr(a, flag):
            argv.append("--" + flag.replace("_", "-"))
    return argv


def stage_cmd(a) -> list[str]:
    cmd = [sys.executable, "-m", "routing_demo.stage.demo", a.act, "--router", a.router, "--workers", str(a.workers)]
    return cmd + (["--offline"] if a.offline else [])


def dispatch(a) -> int:
    if a.cmd == "web":
        argv = web_argv(a)
        if a.live or a.app or a.mode == "live":
            _warn(COST["web_live"])
        from routing_demo.web import server
        server.main(argv)
        return 0
    if a.cmd == "stage":
        if not a.offline:
            _warn(COST["stage"].format(act=a.act))
            if not a.yes:
                print("Refused: add --yes to run the paid stage demo, or --offline for the free replay.", file=sys.stderr)
                return 2
        return run_cmd(stage_cmd(a))
    if a.cmd == "decider":
        return run_cmd([str(DEMO / "decider.sh"), a.action])
    if a.cmd in ("setup", "preflight"):
        _warn(COST[a.cmd])
        return run_cmd([str(DEMO / f"{a.cmd}.sh"), *a.args])
    if a.cmd == "doctor":
        rep = doctor(aws=a.aws)
        print(json.dumps(rep, indent=2) if a.json else format_doctor(rep))
        return 0
    raise SystemExit(f"unknown subcommand {a.cmd}")


# ----------------------------------------------------------------------------- doctor
def _have(mod: str) -> bool:
    try:
        return importlib.util.find_spec(mod) is not None
    except (ImportError, ValueError):
        return False


def _uv() -> str | None:
    return shutil.which("uv") or (str(p) if (p := Path.home() / ".local" / "bin" / "uv").is_file() else None)


def check_aws() -> dict:
    """One free STS GetCallerIdentity, through the web layer's own check (shows the last four digits of the account only)."""
    from routing_demo.web import live
    try:
        r = live.check_credentials()
        return {"ok": True, "detail": f"signed in, account ending {r['account_suffix']}, profile {r['profile']}, region {r['region']}"}
    except live.Refused as e:
        return {"ok": False, "detail": str(e)}


def doctor(aws: bool = False) -> dict:
    """Read-only. No model call, no AWS call unless aws=True (then one STS call), nothing downloaded."""
    from routing_demo.web import launch
    py = sys.version_info
    free_gb = shutil.disk_usage(DEMO).free / 1e9
    bcb_env = os.environ.get("BCB_PYTHON")
    decider_up = launch.decider_up()
    data_ok = (DEMO / "data" / "summary" / "judge_audit_v3.json").is_file() and (DEMO / "data" / "banking77").is_dir()
    recorded = (DEMO / "data" / "recorded_run.json").is_file()
    uv = _uv()
    c = {
        "python": {"ok": py >= (3, 10), "detail": f"{py.major}.{py.minor}.{py.micro} (the web UI needs 3.10+, the full project 3.12+)"},
        "uv": {"ok": bool(uv), "detail": uv or "not found: https://astral.sh/uv"},
        "boto3": {"ok": _have("boto3"), "detail": "importable here" if _have("boto3") else "not in this interpreter; launchers add it through uv"},
        "httpx": {"ok": _have("httpx"), "detail": "importable here" if _have("httpx") else "not in this interpreter; launchers add it through uv"},
        "rich": {"ok": _have("rich"), "detail": "importable here" if _have("rich") else "not in this interpreter; stage and run add it through uv"},
        "strands_decider": {"ok": _have("strands_decider"), "detail": "importable here" if _have("strands_decider") else "only in the full project environment"},
        "data": {"ok": data_ok, "detail": "recorded results present" if data_ok else "demo/data is incomplete"},
        "recorded_run": {"ok": recorded, "detail": "data/recorded_run.json present" if recorded else "data/recorded_run.json missing"},
        "decider_server": {"ok": decider_up, "detail": "running on 127.0.0.1:8765" if decider_up else
                           ("not running; installed, start with: routing-demo decider start" if launch.decider_installed() else "not running and not installed (routing-demo setup)")},
        "bcb_sandbox": {"ok": bool(bcb_env and Path(bcb_env).exists() and shutil.which("bwrap")),
                        "detail": ("BCB_PYTHON set and bwrap found" if bcb_env and Path(bcb_env).exists() and shutil.which("bwrap") else
                                   "needs BCB_PYTHON (demo/setup_bcb_env.sh) and bubblewrap; only for scoring BigCodeBench answers in live mode")},
        "disk_free_gb": {"ok": free_gb >= 6, "detail": f"{free_gb:.1f} GB free ({'enough' if free_gb >= 6 else 'the Decider model needs about 4.5 GB'})"},
        "aws": {"ok": None, "detail": "not checked (add --aws for one free STS call)"},
    }
    if aws:
        if _have("boto3"):
            c["aws"] = check_aws()
        else:
            c["aws"] = {"ok": False, "detail": "boto3 is not importable here; run ./demo/run doctor --aws, which provides it"}
    aws_ok = c["aws"]["ok"]  # True, False or None (unknown)
    light = c["python"]["ok"] and (c["uv"]["ok"] or all(c[k]["ok"] for k in ("boto3", "httpx")))

    def cfg(i, name, cost, need: dict) -> dict:
        missing = [k for k, v in need.items() if v is False]
        unknown = [k for k, v in need.items() if v is None]
        return {"id": i, "name": name, "cost": cost, "ready": "no" if missing else "unknown" if unknown else "yes", "missing": missing, "unchecked": unknown}

    configs = [
        cfg(1, "web, recorded answers", "free", {"python_or_uv": light, "data": c["data"]["ok"]}),
        cfg(2, "web, live Bedrock", "paid", {"python_or_uv": light, "data": c["data"]["ok"], "aws": aws_ok}),
        cfg(3, "stage, offline replay", "free", {"uv": c["uv"]["ok"], "recorded_run": c["recorded_run"]["ok"]}),
        cfg(4, "stage, live", "paid", {"uv": c["uv"]["ok"], "aws": aws_ok, "decider_server": c["decider_server"]["ok"]}),
        cfg(5, "decider server (start|stop|status)", "free", {"uv": c["uv"]["ok"], "decider_installed": launch.decider_installed() or decider_up}),
        cfg(6, "router replay CLI (run|list)", "free", {"python_or_uv": light, "data": c["data"]["ok"]}),
        cfg(7, "setup and preflight", "paid", {"uv": c["uv"]["ok"], "aws_cli": bool(shutil.which("aws")), "aws": aws_ok}),
    ]
    return {"checks": c, "configurations": configs, "aws_checked": aws}


def format_doctor(rep: dict) -> str:
    lines = ["routing-demo doctor (read-only)", ""]
    mark = {True: "ok     ", False: "no     ", None: "?      "}
    for k, v in rep["checks"].items():
        lines.append(f"  {mark[v['ok']]} {k:<16} {v['detail']}")
    lines += ["", "What can run now:"]
    for c in rep["configurations"]:
        why = ""
        if c["missing"]:
            why = "  needs: " + ", ".join(c["missing"])
        elif c["unchecked"]:
            why = "  not checked: " + ", ".join(c["unchecked"]) + (" (run doctor --aws)" if "aws" in c["unchecked"] else "")
        lines.append(f"  {c['id']} {c['name']:<36} {c['cost']:<5} {c['ready']:<8}{why}")
    return "\n".join(lines)
