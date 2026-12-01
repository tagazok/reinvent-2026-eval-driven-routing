"""Startup choices for the web UI: flags, or a short question wizard on a terminal.

Stdlib only (plus the stdlib-only router registry), so it runs in the light environment. Prompts use input() through an
injectable function, so the wizard is testable without a terminal. Nothing here arms live mode or spends money:
arming stays in the browser, behind the spend cap and the confirmation box.

The result is a dict {mode, decider, router, source, point} that becomes the URL hash the page opens with.
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

from routing_demo import paths
from routing_demo.routers import router_replay as rr
from routing_demo.web import versions

DECIDER_HOST, DECIDER_PORT = "127.0.0.1", 8765
DECIDER_MODEL = "StrandsAgents/strands-decider-2B-qwen3.5-v1-2610"  # same model as demo/decider.sh
DEFAULTS = {"mode": "recorded", "decider": "recorded", "router": versions.DEFAULT_ROUTER, "source": "gold", "point": "L50"}
FLAG_NAMES = ("mode", "decider", "version", "point", "mapping", "source")


def add_flags(ap) -> None:
    """The wizard's flags, shared by `python -m routing_demo.web.server` and `routing-demo web`."""
    ap.add_argument("--mode", choices=["recorded", "live"], help="data source the page opens in. live is paid once armed in the browser; launching never arms it")
    ap.add_argument("--decider", choices=["recorded", "live"], help="routing label for held-out items: recorded, or the local Decider (live mode only)")
    ap.add_argument("--version", choices=[v["id"] for v in versions.REGISTRY if v["available"]], help="router version to open")
    ap.add_argument("--point", choices=list(rr.POINTS), help="v3 dial position")
    ap.add_argument("--mapping", choices=["frozen"], help="v1 and v2 have one frozen tier map per dataset; nothing else is selectable")
    ap.add_argument("--source", choices=list(versions.SOURCES), help="v3 tuning source (default gold)")
    ap.add_argument("--app", action="store_true", help="the live web app (demo/app): Live mode, starts the Decider if it is installed, asks only for version and parameter")
    ap.add_argument("--no-decider", action="store_true", help="with --app: do not start the Decider; held-out items default to the recorded labels")
    ap.add_argument("--yes", action="store_true", help="no questions: use the flags given and the defaults for the rest")
    ap.add_argument("--no-prompt", action="store_true", help="never ask questions (implied when stdin is not a terminal)")


# ----------------------------------------------------------------------------- narration
def step(out, name: str, tag: str, msg: str) -> None:
    """One plain line per step: [ok  ] name  message. Tags: ok, run, wait, skip, warn, FAIL."""
    line = f"[{tag:<4}] {name:<12} {msg}"
    if out is print:
        print(line, flush=True)
    else:
        out(line)


def narrate_python(out=print) -> None:
    v = sys.version_info
    step(out, "python", "ok" if v >= (3, 10) else "FAIL", f"{v.major}.{v.minor}.{v.micro} (the web UI needs 3.10 or newer)")
    uv = shutil.which("uv") or (str(Path.home() / ".local" / "bin" / "uv") if (Path.home() / ".local" / "bin" / "uv").is_file() else None)
    step(out, "uv", "ok" if uv else "skip", uv or "not found: running on the system Python (fine for Recorded mode; Live and stage need uv)")


def narrate_aws(out=print, check=None) -> bool:
    """Live mode only: one free STS GetCallerIdentity call, through the web layer. Never raises."""
    from routing_demo.web import live
    step(out, "aws", "run", "checking credentials with one free STS GetCallerIdentity call (no Bedrock call)")
    try:
        r = (check or live.check_credentials)()
    except live.Refused as e:
        step(out, "aws", "FAIL", f"{e} Live runs will be refused until this is fixed; you can type a profile in the page.")
        return False
    except Exception as e:  # noqa: BLE001 - narration must never stop the server
        step(out, "aws", "FAIL", f"{type(e).__name__}: {str(e)[:160]}")
        return False
    step(out, "aws", "ok", f"signed in, account ending {r['account_suffix']}, profile {r['profile']}, region {r['region']}")
    return True


def narrate_config(st: dict, out=print) -> None:
    router = st["router"]
    detail = {"v3": f"v3, dial {st['point']}, tuned on {st['source']}", "v1": "v1, frozen tier map", "v2": "v2, frozen tier map", "static": "static, one fixed model per dataset"}[router]
    label = {"recorded": "recorded labels", "live": "live local Decider"}[st["decider"]] if router != "static" else "none (static does not classify)"
    step(out, "config", "ok", f"data source {st['mode']}, version {detail}, classification {label}")


def narrate_server(url: str, port: int, mode: str, out=print) -> None:
    step(out, "server", "ok", f"{url} (127.0.0.1 only; GET is read-only; POST /api/live/* needs a per-process token that only this page carries, plus Host, Origin and JSON checks)")
    if mode == "live":
        step(out, "cost", "warn", "Live runs are PAID (Amazon Bedrock). Nothing is armed: arm it in the browser with a session spend cap (at most $25); the ledger budget in demo/config.json also applies.")
    else:
        step(out, "cost", "ok", "Recorded mode: $0, no model calls. Live mode stays off until you arm it in the browser.")
    step(out, "stop", "ok", "press Ctrl-C in this terminal")


# ----------------------------------------------------------------------------- the local Decider (probe, installed, start)
def decider_up() -> bool:
    try:
        with socket.create_connection((DECIDER_HOST, DECIDER_PORT), timeout=1):
            return True
    except OSError:
        return False


def decider_installed() -> bool:
    """True when decider.sh exists and the Decider model is in the Hugging Face cache (what setup.sh downloads)."""
    if not (paths.DEMO_ROOT / "decider.sh").is_file():
        return False
    hub = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    return (hub / ("models--" + DECIDER_MODEL.replace("/", "--"))).is_dir()


def decider_start() -> bool:
    """Run `decider.sh start`, which waits for the server to answer; then check the port."""
    rc = subprocess.run([str(paths.DEMO_ROOT / "decider.sh"), "start"]).returncode
    return rc == 0 and decider_up()


# ----------------------------------------------------------------------------- options shown to the user
def point_options(source: str = "gold") -> list[tuple[str, str]]:
    """(dial position, one line) from the verified replay aggregates; falls back to the bare lambda when they are unavailable."""
    try:
        from routing_demo.web import server
        curve = server.cached(("curve", source), lambda: server.build_curve(source))
        return [(p, f"lambda {curve[p]['lambda']}: pooled accuracy {100 * curve[p]['pooled']['accuracy']:.1f}%, answer cost ${curve[p]['pooled']['usd']:.2f} over {server.build_overview()['n_items']} requests")
                for p in rr.POINTS]
    except Exception:  # noqa: BLE001 - the wizard must not fail on a missing aggregate
        return [(p, "dial position") for p in rr.POINTS]


def mapping_summary(router: str) -> str:
    """What the frozen v1 or v2 tier map does, over the nine datasets. Informational: it is not selectable."""
    n = {"luna": 0, "opus": 0}
    for ds, _ in rr.DATASETS:
        t = versions.TierRule(router, ds)
        for cat in t.categories:
            n[t.pick(cat)[0]] += 1
    return f"{router} tier map, frozen per category: {n['luna']} categories go to Luna, {n['opus']} go to Opus (nine datasets); a category outside the map goes to Opus. Not selectable."


def version_options() -> list[tuple[str, str, str | None]]:
    return [(v["id"], v["label"], None if v["available"] else v["reason"]) for v in versions.REGISTRY]


# ----------------------------------------------------------------------------- the wizard
def _ask(input_fn, out, prompt: str, valid, default: str) -> str:
    while True:
        raw = (input_fn(prompt) or "").strip().lower()
        if not raw:
            return default
        if raw in valid:
            return valid[raw]
        out(f"  '{raw}' is not one of the choices.")


def _yes(input_fn, out, prompt: str, default: bool = True) -> bool:
    raw = (input_fn(prompt + (" [Y/n] " if default else " [y/N] ")) or "").strip().lower()
    return default if not raw else raw in ("y", "yes")


def resolve(args, *, input_fn=input, is_tty=None, out=print, probe=decider_up, installed=decider_installed, start=decider_start,
            points=point_options, mapping=mapping_summary) -> dict:
    """Turn flags (and, on a terminal with no flags, answers) into the startup state. Raises SystemExit on a bad combination.

    With --app (demo/app) the mode is live, the Decider is never asked about (it is started when installed, unless
    --no-decider) and only the version and parameter questions are asked.
    """
    g = lambda n: getattr(args, n, None)  # noqa: E731
    app, no_decider = bool(g("app")), bool(g("no_decider"))
    if no_decider and not app:
        raise SystemExit("--no-decider belongs to the live web app: use it with `routing-demo web --app` (demo/app).")
    if app and g("mode") == "recorded":
        raise SystemExit("--app is the Live web app; for recorded answers use ./demo/launch-web.sh.")
    flags = ("version", "point", "mapping", "source") if app else FLAG_NAMES
    explicit = any(g(n) not in (None, False) for n in flags)
    tty = sys.stdin.isatty() if is_tty is None else is_tty
    ask = tty and not explicit and not g("yes") and not g("no_prompt")
    st = dict(DEFAULTS)
    if g("source"):
        st["source"] = g("source")
    if g("version"):
        st["router"] = g("version")
    elif g("point"):
        st["router"] = "v3"
    if g("point"):
        if st["router"] != "v3":
            raise SystemExit("--point is the v3 dial position; use --version v3 (v1 and v2 have a frozen tier map, static a fixed model).")
        st["point"] = g("point")
    if g("mapping") and st["router"] not in ("v1", "v2"):
        raise SystemExit("--mapping applies to v1 and v2 only.")
    if g("source") and st["router"] != "v3":
        raise SystemExit("--source is the v3 tuning source; use --version v3.")
    if app:
        st["mode"] = "live"
    elif g("mode"):
        st["mode"] = g("mode")
    if g("decider"):
        st["decider"] = g("decider")
    elif app:
        st["decider"] = "recorded" if no_decider else "live"
    elif st["mode"] == "live":
        st["decider"] = "live"  # live mode defaults to the live Decider (the page disables the switch if it is down)
    if ask:
        out("Routing demo web UI. Press Enter to accept the default in brackets.\n")
        if not app:
            out("1) Data source\n   [1] Recorded answers ($0, no AWS)\n   [2] Live LLM calls (paid Bedrock; you still arm it with a spend cap in the browser)")
            st["mode"] = _ask(input_fn, out, "   choice [1]: ", {"1": "recorded", "recorded": "recorded", "2": "live", "live": "live"}, "recorded")
            if st["mode"] == "live":
                out("\n2) Classification of held-out requests\n   [1] Recorded Decider labels\n   [2] Live local Decider (free, 127.0.0.1:8765)")
                st["decider"] = _ask(input_fn, out, "   choice [2]: ", {"1": "recorded", "recorded": "recorded", "2": "live", "live": "live"}, "live")
            else:
                out("\n2) Classification: recorded Decider labels (the live Decider only applies in Live mode)")
                st["decider"] = "recorded"
        else:
            out("Live web app. The Decider is not asked about: the page has a per-run switch for it.")
        out("\n3) Router version")
        opts = version_options()
        valid = {}
        for i, (vid, label, why) in enumerate(opts, 1):
            out(f"   [{i}] {label}" + (f"  (not available: {why})" if why else ""))
            if not why:
                valid[str(i)] = valid[vid] = vid
        st["router"] = _ask(input_fn, out, f"   choice [{[o[0] for o in opts].index(DEFAULTS['router']) + 1}]: ", valid, DEFAULTS["router"])
        out(f"\n4) Parameter of {st['router']}")
        if st["router"] == "v3":
            pts = points(st["source"])
            for i, (p, line) in enumerate(pts, 1):
                out(f"   [{i}] {p}  {line}")
            valid = {**{str(i): p for i, (p, _) in enumerate(pts, 1)}, **{p.lower(): p for p, _ in pts}}
            st["point"] = _ask(input_fn, out, "   choice [1]: ", valid, DEFAULTS["point"])
        elif st["router"] in ("v1", "v2"):
            out("   " + mapping(st["router"]))
        else:
            out("   Static: one fixed model per dataset; nothing to choose.")
        out("")
    _decider_step(st, app, no_decider, ask, input_fn, out, probe, installed, start)
    narrate_config(st, out)
    return st


def _decider_step(st, app, no_decider, ask, input_fn, out, probe, installed, start) -> None:
    """Probe the Decider, start it when that is asked for or allowed, and say what happened."""
    if app and no_decider:
        step(out, "decider", "skip", "--no-decider: not started. Held-out items default to the recorded labels; the page switch works if you start it yourself")
        return
    if not (st["mode"] == "live" and st["decider"] == "live"):
        step(out, "decider", "skip", "not needed: held-out items use the recorded labels")
        return
    where = f"{DECIDER_HOST}:{DECIDER_PORT}"
    if probe():
        step(out, "decider", "ok", f"running on {where}")
    elif installed():
        if app or (ask and _yes(input_fn, out, "The local Decider is not running. Start it now (loads a 2B model, 10 to 60 s)?")):
            step(out, "decider", "run", "not running, installed: running ./demo/decider.sh start (loads a 2B model; log demo/logs/decider.log)")
            step(out, "decider", "wait", f"waiting for the server to answer on {where}, up to 3 minutes")
            if start():
                step(out, "decider", "ok", f"ready on {where}")
            else:
                step(out, "decider", "FAIL", "did not start; see demo/logs/decider.log. The switch in the page will be disabled" if app else "did not start; see demo/logs/decider.log. Using recorded labels.")
                if not app:
                    st["decider"] = "recorded"
        else:
            step(out, "decider", "warn", "not running. The page shows the switch as disabled; start it with: routing-demo decider start")
    else:
        step(out, "decider", "skip" if app else "warn", "not installed (run: routing-demo setup)" + ("; continuing, the live Decider switch will be disabled" if app else ""))
        if not app:
            if ask and not _yes(input_fn, out, "Continue with recorded Decider labels?"):
                raise SystemExit("Stopped. Install the Decider with `routing-demo setup`, then run again.")
            st["decider"] = "recorded"


def start_hash(st: dict) -> str:
    q = {"tab": "router", "router": st["router"]}
    if st["router"] == "v3":
        q.update(source=st["source"], point=st["point"])
    q.update(mode=st["mode"], decider=st["decider"])
    return "#" + urlencode(q)
