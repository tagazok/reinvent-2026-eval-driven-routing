"""The paid path of the web UI. Nothing here runs until the user arms live mode in the browser.

Armed means: boto3 is importable, the AWS profile answers an STS call, the user typed a session spend cap, and the user
ticked the confirmation box. Every call is then checked before it is made:

  * session spend + the request's worst-case cost must stay within the session cap, and
  * the ledger check in models.check_budget (data/spend_ledger.jsonl, config.json budget_usd) must pass.

Real cost comes from the response's token usage and is appended to the same ledger as every other paid run.
The module reuses the exact request shape of the recorded runs (ds_common.cells + generic_matrix.answer) and the
repo's own scorers, so a live answer is comparable with the recorded one. Calls are serialised.
boto3, httpx and the paid modules are imported lazily, so replay mode never loads them.
"""
from __future__ import annotations

import os
import re
import threading
from functools import cache

from routing_demo.routers import router_replay as rr

MAX_CAP_USD = 25.0
MAX_PROMPT_CHARS = 8000
CLIP_ANSWER = 3000
CHARS_PER_TOKEN_WORST = 3.0  # deliberately low, so the worst-case input estimate is high

_state = {"armed": False, "cap": 0.0, "spent": 0.0, "calls": 0}
_lock = threading.Lock()


class Refused(Exception):
    """A request the live path declines. The message is safe to show to the user."""


def _models():
    try:
        from routing_demo.core import models
    except ImportError as e:  # boto3 missing
        raise Refused(f"Live mode needs the AWS SDK for Python ({e.name}). Start the UI with ./demo/launch-web.sh, which provides it.") from e
    return models


def _guard(fn):
    """The repo's own guards raise SystemExit. Turn those into a normal refusal instead of killing the server."""
    def wrapped(*a, **k):
        try:
            return fn(*a, **k)
        except SystemExit as e:
            raise Refused(str(e) or "refused") from e
    wrapped.__name__ = fn.__name__
    return wrapped


# ----------------------------------------------------------------------------- status and arming
def decider_up() -> bool:
    try:
        from routing_demo.core import router
        return bool(router.decider_up())
    except Exception:  # noqa: BLE001 - httpx missing or server down: both mean "not available"
        return False


def status() -> dict:
    out = {**_state, "max_cap": MAX_CAP_USD, "available": True, "reason": None, "decider": decider_up()}
    try:
        m = _models()
    except Refused as e:
        out.update(available=False, reason=str(e))
        return out
    out.update(profile=m.aws_profile() or m.DEFAULT_CHAIN, profiles=_profiles(), region=m.aws_region(), ledger_spent=m.spent_usd(), ledger_budget=m.budget_usd())
    return out


_PROFILE_RE = re.compile(r"[A-Za-z0-9_.@+=,:/-]{1,128}")


def _profiles() -> list[str]:
    import boto3
    return sorted(boto3.Session().available_profiles)


def select_profile(name: str) -> dict:
    """Set the AWS profile for this server process. Empty or ``default-chain`` means boto3's default credential chain.

    Any profile name is accepted, typed by the user; whether it exists is checked by the free login check.
    """
    m = _models()
    name = (name or "").strip() or m.DEFAULT_CHAIN
    if name != m.DEFAULT_CHAIN and not _PROFILE_RE.fullmatch(name):
        raise Refused("Profile names use letters, digits and . _ - @ + = , : / only (at most 128 characters).")
    with _lock:
        if _state["armed"]:
            raise Refused("Disarm live mode before changing the AWS profile.")
        os.environ["DEMO_AWS_PROFILE"] = name
        m.client.cache_clear()
    return status()


def check_credentials() -> dict:
    """Free: one STS GetCallerIdentity. Shows only the last four digits of the account id."""
    m = _models()
    import boto3
    prof, region = m.aws_profile(), m.aws_region()
    label = prof or "the default credential chain"
    try:
        ident = boto3.Session(profile_name=prof).client("sts", region_name=region).get_caller_identity()
    except Exception as e:  # noqa: BLE001
        hint = (f" If you use SSO, run: aws sso login --profile {prof}" if prof else
                " Set AWS_PROFILE or AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or pick a profile above.")
        raise Refused(f"AWS credentials from {label} did not authenticate ({type(e).__name__}).{hint}") from e
    want = os.environ.get("DEMO_AWS_ACCOUNT_ID")
    if want and ident["Account"] != want:
        raise Refused("The signed-in AWS account is not the one set in DEMO_AWS_ACCOUNT_ID.")
    return {"ok": True, "profile": prof or m.DEFAULT_CHAIN, "account_suffix": ident["Account"][-4:], "region": region}


def arm(cap_usd, confirmed: bool) -> dict:
    if not confirmed:
        raise Refused("Live mode needs your explicit confirmation.")
    try:
        cap = float(cap_usd)
    except (TypeError, ValueError):
        raise Refused("Enter a session spend cap in USD.") from None
    if not (0 < cap <= MAX_CAP_USD):
        raise Refused(f"The session cap must be above $0 and at most ${MAX_CAP_USD:.0f}.")
    check_credentials()
    with _lock:
        _state.update(armed=True, cap=cap, spent=0.0, calls=0)
    return status()


def disarm() -> dict:
    with _lock:
        _state.update(armed=False)
    return status()


# ----------------------------------------------------------------------------- cells, cost, scoring
@cache
@_guard
def arm_cell(ds: str, arm_name: str):
    """(cell name, model dict, level, request shape) exactly as the recorded run for this dataset sent it."""
    from routing_demo.harness import ds_common as C
    from routing_demo.harness import heldout_plan as hp
    cells = C.cells(ds if ds in C.DATASETS else None)
    cell = C.ARM_CELL[arm_name]
    m, lv = hp._cellmap()[cell]
    return cell, m, lv, tuple(cells[cell]["request_shape"])


@_guard
def worst_usd(ds: str, arm_name: str, prompt: str) -> float:
    from routing_demo.harness import generic_matrix as gm
    _, m, _, shape = arm_cell(ds, arm_name)
    tokens_in = (len(gm.G["system_prompt"]) + len(prompt)) / CHARS_PER_TOKEN_WORST + 50
    return (tokens_in * m["in"] + shape[0]["maxTokens"] * m["out"]) / 1e6


def _score(row: dict | None, text: str) -> dict:
    if row is None:
        return {"pass": None, "scored": False, "score_note": "Your own text has no reference answer, so it is not scored."}
    try:
        from routing_demo.core import scorers_ds as sc
        bcb = sc.bcb_python() if row.get("metric") == "bcb_unit_tests_pass@1" else None
        return {"pass": bool(sc.score_row(row, text, bcb)["pass"]), "scored": True}
    except BaseException as e:  # noqa: BLE001 - a missing optional scorer must not lose a paid answer
        return {"pass": None, "scored": False, "score_note": f"Not scored on this machine: {str(e)[:160]}"}


# ----------------------------------------------------------------------------- classify (free) and run (paid)
@_guard
def classify(ds: str, prompt: str, criteria_file=None) -> dict:
    """Local Decider call against the dataset's frozen criteria. Free, but the Decider server must be running.

    criteria_file is the criteria of the router version in use (v1 has its own); the default is the v3/v2 criteria.
    """
    try:
        import httpx
        from routing_demo.core import router
    except ImportError as e:
        raise Refused(f"The local Decider client needs {e.name or 'httpx'}. Start the UI with ./demo/launch-web.sh, or pick a category by hand.") from e
    if not router.decider_up():
        raise Refused("The Decider server is not running on 127.0.0.1:8765. Start it with ./demo/decider.sh start, or pick a category by hand.")
    spec = rr.load_json(criteria_file or rr.DATA / f"criteria.{ds}.v3.r{rr.criteria_round(ds)}.json")
    with httpx.Client(timeout=120) as http:
        d = router.classify(prompt, http, spec["criteria"], spec["question"])
    if d.slice not in spec["criteria"]:
        raise Refused(f"The Decider returned an unknown category ({d.slice}).")
    return {"category": d.slice, "confidence": d.confidence, "latency_ms": round(d.latency_ms, 1)}


def run(ds: str, arms: list[str], prompt: str, row: dict | None = None) -> dict:
    m = _models()
    if not prompt or len(prompt) > MAX_PROMPT_CHARS:
        raise Refused(f"The request must be 1 to {MAX_PROMPT_CHARS} characters.")
    with _lock:
        if not _state["armed"]:
            raise Refused("Live mode is not armed. Switch to Live and arm it first.")
        plan = [(a, *arm_cell(ds, a)) for a in arms]
        worst = sum(worst_usd(ds, a, prompt) for a in arms)
        left = _state["cap"] - _state["spent"]
        if worst > left:
            raise Refused(f"This could cost up to ${worst:.4f} and ${left:.4f} is left of your ${_state['cap']:.2f} session cap. Raise the cap or stay on recorded data.")
        try:
            m.check_budget(worst, "web live")
        except SystemExit as e:
            raise Refused(str(e)) from e
        from routing_demo.harness import generic_matrix as gm
        os.environ["DEMO_STEP"] = "web.live"
        client = m.client()
        results = []
        for arm_name, cell, mod, lv, shape in plan:
            try:
                a = gm.answer(mod, lv, prompt, shape, client)
            except BaseException as e:  # noqa: BLE001 - report per arm; a failed call is not billed
                msg = str(e) if isinstance(e, SystemExit) else f"{type(e).__name__}: {str(e)[:300]}"
                results.append({"arm": arm_name, "cell": cell, "error": msg})
                continue
            _state["spent"] += a["cost_usd"]
            _state["calls"] += 1
            text = a["text"]
            results.append({
                "arm": arm_name, "cell": cell, "usd": a["cost_usd"], "ms": a["latency_ms"], "in": a["in"], "out": a["out"],
                "stop": a.get("stop"), "text": text[:CLIP_ANSWER], "cut": len(text) > CLIP_ANSWER, **_score(row, text),
            })
        return {"results": results, "worst_usd": worst, "session": {k: _state[k] for k in ("cap", "spent", "calls")}}
