"""Local web UI for the router replay: static, v1, v2, v3 (v4, the cascade, is listed but has no recorded run).

    ./demo/launch-web.sh                   # opens http://127.0.0.1:8780 (python -m routing_demo.web.server)

Recorded mode (the default) replays a frozen router over the cached held-out Luna, Sonnet and Opus answers (v1: over
its recorded routed run). versions.py holds the registry and the engine; every aggregate is checked against the
committed result files (v1, v2, v3) before it is served; static has no committed file and is marked "computed".
In this mode nothing imports boto3, reads credentials or calls a model: cost is $0.

Live mode is opt-in from the browser (see live.py): the user arms it with a session spend cap, and each request
then calls Amazon Bedrock. State-changing endpoints exist only under /api/live/, need a per-process token that only
the served page carries, and check the Host and Origin headers. The server binds to 127.0.0.1 only.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import random
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from routing_demo import paths
from routing_demo.routers import router_replay as rr
from routing_demo.web import launch, live, versions  # stdlib only at import time; boto3 is loaded lazily when live mode is used

STATIC = paths.WEB_STATIC_DIR

DATA = rr.DATA
LABELS = dict(rr.DATASETS)
SOURCES = ("gold", "judge")
ARMS = rr.ARMS
TOKEN = secrets.token_urlsafe(24)  # per process; only the page this process serves carries it
SHUFFLE_SEED = 20261202  # fixed, so the replay order is the same on every run
CLIP_TEXT = 700
CLIP_REF = 240

_cache: dict = {}
_lock = threading.RLock()


def _load(path: Path) -> dict:
    return json.loads(path.read_text())


def _clip(value, n: int) -> tuple[str, bool]:
    s = "" if value is None else str(value)
    return (s[:n], True) if len(s) > n else (s, False)


def _clip_mid(value, head: int = 400, tail: int = 500) -> tuple[str, bool]:
    """Keep the start and the end of a long prompt: the instruction is at the start, the item at the end."""
    s = "" if value is None else str(value)
    if len(s) <= head + tail:
        return s, False
    return s[:head] + "\n[... middle of the prompt omitted ...]\n" + s[-tail:], True


def _result(ds: str) -> dict:
    return _load(DATA / ds / f"heldout_{ds}.result.v3.json")


def _frozen(ds: str) -> dict:
    return versions.frozen_v3(ds)


Rule = versions.Rule  # the frozen v3 rule; kept importable from here


def build_overview() -> dict:
    """Arms, dial and verification facts. Everything comes from committed files."""
    audit = _load(DATA / "summary" / "judge_audit_v3.json")
    arms_by_ds, datasets = {}, []
    lam = None
    for ds, label in rr.DATASETS:
        res, frozen = _result(ds), _frozen(ds)
        lam = lam or frozen["router"]["lambda_usd_per_1000_answers_per_point"]
        arms_by_ds[ds] = res["arms"]
        datasets.append(
            {
                "id": ds,
                "label": label,
                "n": res["n"],
                "arms": res["arms"],
                "router_sha256": frozen["router_config_sha256"],
                "frozen_at": frozen["frozen_at"],
                "judge_poor": bool(audit[ds]["flag_poor"]),
                "categories": list(frozen["router"]["dev_evidence"]["gold"]),
            }
        )
    pooled = {}
    for arm in ARMS:
        pooled[arm] = {
            "accuracy": sum(a[arm]["pass_rate"] for a in arms_by_ds.values()) / len(arms_by_ds),
            "usd": sum(a[arm]["answers_usd"] for a in arms_by_ds.values()),
            "p50_ms_mean": sum(a[arm]["p50_ms"] for a in arms_by_ds.values()) / len(arms_by_ds),
        }
    version_categories = {
        "static": {ds: [] for ds, _ in rr.DATASETS},
        "v1": {ds: versions.TierRule("v1", ds).categories for ds, _ in rr.DATASETS},
        "v2": {ds: versions.TierRule("v2", ds).categories for ds, _ in rr.DATASETS},
        "v3": {d["id"]: d["categories"] for d in datasets},
    }
    return {
        "datasets": datasets,
        "version_categories": version_categories,
        "n_items": sum(d["n"] for d in datasets),
        "pooled_arms": pooled,
        "points": list(rr.POINTS),
        "lambdas": lam,
    }


def build_curve(source: str) -> dict:
    """One entry per dial position: the nine verified per-dataset rows plus pooled totals."""
    out = {}
    for point in rr.POINTS:
        res = rr.replay("v3", source, (point,))  # raises SystemExit if a row disagrees with the committed result
        rows = []
        for r in res["rows"]:
            stored = _result(r["dataset"])
            got = stored["points"][f"{source}.{point}"]
            arms = stored["arms"]
            rows.append(
                {
                    "dataset": r["dataset"],
                    "label": r["label"],
                    "n": r["n"],
                    "accuracy": r["accuracy"],
                    "routed_usd": r["routed_usd"],
                    "p50_ms": got["p50_ms"],
                    "wilson95": got["wilson95"],
                    "mix": {"luna": r["luna"], "sonnet": r["sonnet"], "opus": r["opus"]},
                    "cost_saved_pct_vs_opus": r["cost_saved_pct"],
                    "arms": {a: {"accuracy": arms[a]["pass_rate"], "usd": arms[a]["answers_usd"]} for a in ARMS},
                }
            )
        pooled = versions.pool(rows)
        out[point] = {"lambda": res["lambdas"][point], "rows": rows, "pooled": pooled}
    return out


def _answer_view(rec: dict) -> dict:
    text, t_cut = _clip(rec.get("text"), CLIP_TEXT)
    return {"pass": bool(rec["pass"]), "usd": float(rec["cost_usd"]), "ms": float(rec["latency_ms"]), "text": text, "cut": t_cut}


def _version_info(router: str, rule) -> dict | None:
    """What the UI needs to explain a version's rule: the tier table (v1, v2) or the static choice."""
    if router in ("v1", "v2"):
        table = {c: {**rule.info(c), "arm": rule.pick(c)[0]} for c in rule.categories}
        return {"sha256": rule.sha, "table": table, "not_in_policy": rule.not_in_policy}
    if router == "static":
        st = versions._static()
        return {"sha256": st["router_config_sha256"], "config_source": st["config_source"], "tolerance_pp": st["tolerance_pp"],
                "rule": st["rule"], **rule.info()}
    return None


def build_items(ds: str, source: str, point: str, router: str = "v3") -> dict:
    """Held-out items with the chosen model and the three recorded answers. source and point apply to v3 only."""
    rule = versions.rule_for(router, ds, source, point)
    recs = versions.route_items(router, ds, source, point)
    ans = rr.answers(ds)
    rows = {r["id"]: r for r in rr.evalsets.load(f"heldout_{ds}")}
    ids = rr.heldout_ids(ds)
    random.Random(SHUFFLE_SEED).shuffle(ids)
    items = []
    for i in ids:
        d = recs[i]
        row = rows[i]
        prompt, p_cut = _clip_mid(row.get("prompt"))
        ref, _ = _clip(row.get("expected"), CLIP_REF)
        item = {
            "id": i, "subset": row.get("subset") or row.get("label") or "", "prompt": prompt, "prompt_cut": p_cut,
            "reference": ref, "metric": row.get("metric", ""), "category": d["pred"], "confidence": d["conf"],
            "chosen": d["arm"], "why": d["why"], "scores": d["scores"], "category_dev_n": d["dev_n"],
            "answers": {a: _answer_view(ans[a][i]) for a in ARMS}, "policy_info": d["info"],
        }
        if router == "v1":  # the answer that was really given in the recorded routed run (it can differ from the cached arm)
            item["routed_run"] = _answer_view(d["used"])
        items.append(item)
    is3 = router == "v3"
    return {"router": router, "router_label": versions.BY_ID[router]["label"], "dataset": ds, "label": LABELS[ds],
            "source": source if is3 else None, "point": point if is3 else None, "lambda": rule.lam if is3 else None,
            "dataset_level_choice": rule.dataset_choice if is3 else None,
            "policy": rule.policy if is3 else {c: rule.pick(c)[0] for c in rule.categories},
            "version_info": _version_info(router, rule), "n": len(items), "items": items}


def build_compare(source: str) -> dict:
    """Every version side by side, from recorded data. v3 carries all five dial positions for the chosen source."""
    curve = cached(("curve", source), lambda: build_curve(source))
    versions.verify_v3_against_engine(curve, source)
    ov = cached(("overview",), build_overview)
    v3 = {k: versions.BY_ID["v3"][k] for k in ("id", "label", "verified", "basis", "verification")}
    return {
        "source": source, "n_items": ov["n_items"], "points": list(rr.POINTS), "lambdas": ov["lambdas"],
        "fixed": versions.fixed_arms(),
        "versions": {"static": {**versions.version_rows("static"), "policy": versions._static()["policy"], "rule": versions._static()["rule"]}, "v1": versions.version_rows("v1"), "v2": versions.version_rows("v2"),
                     "v3": {**v3, "source": source, "points": curve}},
    }


def cached(key, fn):
    with _lock:
        if key not in _cache:
            _cache[key] = fn()
        return _cache[key]


def route(path: str, q: dict):
    def one(name, allowed):
        v = (q.get(name) or [""])[0]
        if v not in allowed:
            raise ValueError(f"bad {name}")
        return v

    if path == "/api/overview":
        return cached(("overview",), build_overview)
    if path == "/api/curve":
        src = one("source", SOURCES)
        return cached(("curve", src), lambda: build_curve(src))
    if path == "/api/live/status":
        return live.status()
    if path == "/api/versions":
        return cached(("versions",), versions.registry)
    if path == "/api/compare":
        src = one("source", SOURCES)
        return cached(("compare", src), lambda: build_compare(src))
    if path == "/api/items":
        ds = one("ds", LABELS)
        rt = versions.check_router((q.get("router") or [versions.DEFAULT_ROUTER])[0])  # 400 for unknown or unavailable (v4)
        if rt == "v3":
            src = one("source", SOURCES)
            pt = one("point", rr.POINTS)
            return cached(("items", ds, src, pt), lambda: build_items(ds, src, pt))
        for name, allowed in (("source", SOURCES), ("point", rr.POINTS)):  # unused by this version, but still whitelisted if sent
            if name in q:
                one(name, allowed)
        return cached(("items", ds, rt), lambda: build_items(ds, "gold", "L50", rt))
    return None


def _enum(body: dict, name: str, allowed) -> str:
    v = body.get(name)
    if not isinstance(v, str) or v not in allowed:
        raise ValueError(f"bad {name}")
    return v


def _heldout_rows(ds: str) -> dict:
    return cached(("rows", ds), lambda: {r["id"]: r for r in rr.evalsets.load(f"heldout_{ds}")})


def _live_label(router: str, ds: str, prompt: str, rule) -> dict:
    """Classify the full prompt with the local Decider and the criteria file of this version.

    Raises live.Refused when the Decider is down or answers with a category outside the version's policy. v3 keeps
    its default criteria file (the same file as v2's), so custom and item mode make the identical call.
    """
    c = live.classify(ds, prompt) if router == "v3" else live.classify(ds, prompt, versions.criteria_path(router, ds))
    if c["category"] not in rule.categories:
        raise live.Refused(f"The Decider returned the category {c['category']!r}, which is not in the {versions.BY_ID[router]['label']} policy for this dataset. Nothing was run.")
    return c


def _resolve(body: dict) -> dict:
    """Decide which model a request goes to. Free: uses recorded decisions, the local Decider, or a chosen category.

    `router` is static, v1, v2 or v3 (default v3). source and point apply to v3 only. In item mode `live_decider: true`
    (v1, v2, v3) classifies the full held-out prompt with the local Decider now and routes on that label; the recorded
    label is returned next to it. A Decider failure is a 409, never a silent fallback to the recorded label.
    """
    router = body.get("router", versions.DEFAULT_ROUTER)
    if not isinstance(router, str):
        raise ValueError("bad router")
    versions.check_router(router)
    ds = _enum(body, "ds", LABELS)
    if router == "v3":
        source, point = _enum(body, "source", SOURCES), _enum(body, "point", rr.POINTS)
    else:
        source = _enum(body, "source", SOURCES) if "source" in body else "gold"
        point = _enum(body, "point", rr.POINTS) if "point" in body else "L50"
    mode = _enum(body, "mode", ("item", "custom"))
    live_decider = body.get("live_decider", False)
    if not isinstance(live_decider, bool):
        raise ValueError("bad live_decider")
    rule = versions.rule_for(router, ds, source, point)
    row, confidence = None, None
    recorded = live_view = None
    if mode == "item":
        rid = body.get("id")
        rows = _heldout_rows(ds)
        if not isinstance(rid, str) or rid not in rows:
            raise ValueError("bad id")
        row, prompt = rows[rid], rows[rid]["prompt"]
        rec = versions.route_items(router, ds, source, point).get(rid)
        if rec is not None:
            category, confidence, how = rec["pred"], rec["conf"], "recorded"
        elif router == "v3":  # an item outside the scorable held-out set (BigCodeBench): same decision as before
            d = rr.decisions(ds, rr.criteria_round(ds))[rid]
            category, confidence, how = d["pred"], d.get("conf"), "recorded"
        else:
            raise ValueError("bad id")
        if live_decider and router != "static":  # static has no classification: the flag changes nothing
            rec_arm = rec["arm"] if rec is not None else rule.pick(category)[0]
            recorded = {"category": category, "confidence": confidence, "chosen": rec_arm}
            c = _live_label(router, ds, prompt, rule)  # raises live.Refused -> 409; nothing is run
            live_arm = rule.pick(c["category"])[0]
            live_view = {"category": c["category"], "confidence": c["confidence"], "latency_ms": c["latency_ms"], "chosen": live_arm,
                         "agree": c["category"] == category, "same_model": live_arm == rec_arm}
            category, confidence, how = c["category"], c["confidence"], "decider"
    else:
        prompt = body.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > live.MAX_PROMPT_CHARS:
            raise ValueError(f"the request must be 1 to {live.MAX_PROMPT_CHARS} characters")
        prompt = prompt.strip()
        category = body.get("category") or None
        if router == "static":  # one model per dataset: nothing to classify
            if category:
                raise ValueError("bad category")
            how = "static"
        elif category:
            if category not in rule.categories:
                raise ValueError("bad category")
            how = "manual"
        else:
            try:
                c = _live_label(router, ds, prompt, rule)
            except live.Refused as e:
                return {"need_category": True, "categories": rule.categories, "reason": str(e)}
            category, confidence, how = c["category"], c["confidence"], "decider"
    arm, why, scores, dev_n = rule.pick(category)
    return {"router": router, "ds": ds, "source": source, "point": point, "mode": mode, "prompt": prompt, "row": row,
            "lam": rule.lam, "categories": rule.categories, "policy_info": rule.info(category),
            "category": category, "confidence": confidence, "how": how, "chosen": arm, "why": why, "scores": scores,
            "dev_n": dev_n, "recorded": recorded, "live_decider": live_view}


def _decision_view(r: dict) -> dict:
    out = {k: r[k] for k in ("router", "category", "confidence", "how", "chosen", "why", "scores", "dev_n", "categories", "policy_info")} | {
        "lambda": r["lam"], "router_label": versions.BY_ID[r["router"]]["label"],
        "source": r["source"] if r["router"] == "v3" else None, "point": r["point"] if r["router"] == "v3" else None}
    if r.get("live_decider"):  # only when the live Decider was asked for: recorded vs live label side by side
        out["recorded"], out["live_decider"] = r["recorded"], r["live_decider"]
    return out


def live_api(path: str, body: dict):
    if path == "/api/live/check":
        return live.check_credentials()
    if path == "/api/live/arm":
        return live.arm(body.get("cap"), body.get("confirm") is True)
    if path == "/api/live/profile":
        return live.select_profile(body.get("profile") if isinstance(body.get("profile"), str) else "")
    if path == "/api/live/disarm":
        return live.disarm()
    if path in ("/api/live/route", "/api/live/run"):
        r = _resolve(body)
        if r.get("need_category"):
            return r
        view = _decision_view(r)
        arms = [r["chosen"]] + (["opus"] if body.get("compare_opus") is True and r["chosen"] != "opus" else [])
        if path == "/api/live/route":
            try:
                worst = {a: live.worst_usd(r["ds"], a, r["prompt"]) for a in dict.fromkeys(arms + ["opus"])}
            except live.Refused:
                worst = None
            return {**view, "worst_usd": worst}
        return {**view, **live.run(r["ds"], arms, r["prompt"], r["row"])}
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "RoutingDemo/1.0"
    MAX_BODY = 64 * 1024

    def _hosts(self) -> set:
        port = self.server.server_address[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _host_ok(self) -> bool:
        return (self.headers.get("Host") or "") in self._hosts()  # defeats DNS rebinding

    def _post_trusted(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {f"http://{h}" for h in self._hosts()}:
            return False
        tok = self.headers.get("X-Demo-Token") or ""
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        return self._host_ok() and ctype == "application/json" and secrets.compare_digest(tok, TOKEN)

    def log_message(self, fmt, *args):  # quiet by default
        if self.server.verbose:  # type: ignore[attr-defined]
            super().log_message(fmt, *args)

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            try:
                payload = route(url.path, parse_qs(url.query))
            except ValueError as e:
                return self._send(400, json.dumps({"error": str(e)}).encode(), "application/json")
            except SystemExit as e:  # a replay row disagreed with the committed result
                return self._send(500, json.dumps({"error": str(e)}).encode(), "application/json")
            if payload is None:
                return self._send(404, b'{"error":"not found"}', "application/json")
            return self._send(200, json.dumps(payload).encode(), "application/json")
        name = "index.html" if url.path in ("", "/") else url.path.lstrip("/")
        f = (STATIC / name).resolve()
        if STATIC not in f.parents or not f.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        data = f.read_bytes()
        if f.name == "index.html":  # only a page served by this process carries the token
            data = data.replace(b"__DEMO_TOKEN__", TOKEN.encode())
        self._send(200, data, ctype)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_POST(self):
        path = urlparse(self.path).path
        if not path.startswith("/api/live/"):
            return self._send(405, b"read-only", "text/plain")
        if not self._post_trusted():
            return self._json(403, {"error": "forbidden"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= self.MAX_BODY:
                return self._json(413, {"error": "request too large"})
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
            out = live_api(path, body)
        except (ValueError, json.JSONDecodeError) as e:
            return self._json(400, {"error": str(e)})
        except live.Refused as e:
            return self._json(409, {"error": str(e)})
        except SystemExit as e:
            return self._json(409, {"error": str(e) or "refused"})
        except Exception as e:  # noqa: BLE001
            print(f"live api error: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            return self._json(500, {"error": "internal error; see the server log"})
        if out is None:
            return self._json(404, {"error": "not found"})
        self._json(200, out)

    do_PUT = do_DELETE = do_PATCH = lambda self: self._send(405, b"read-only", "text/plain")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    ap.add_argument("--verbose", action="store_true")
    launch.add_flags(ap)
    a = ap.parse_args(argv)
    launch.narrate_python()
    start = launch.resolve(a)  # flags, or questions on a terminal; never arms live mode
    if start["mode"] == "live":
        launch.narrate_aws()
    else:
        launch.step(print, "aws", "skip", "not needed in Recorded mode (no credentials are read)")
    # Build and verify everything before serving, so a broken checkout fails here and not in the browser.
    launch.step(print, "data", "run", "recomputing static, v1, v2 and v3 from the per-request records and checking them against the committed result files")
    cached(("overview",), build_overview)
    for s in SOURCES:
        cached(("curve", s), lambda s=s: build_curve(s))
        cached(("compare", s), lambda s=s: build_compare(s))  # verifies static, v1, v2 and the v3 engine too
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    srv.verbose = a.verbose  # type: ignore[attr-defined]
    url = f"http://127.0.0.1:{a.port}/"
    open_url = url + launch.start_hash(start)
    launch.step(print, "data", "ok", "all aggregates match the committed results")
    launch.narrate_server(url, a.port, start["mode"])
    launch.step(print, "page", "ok", f"start page {open_url}" + (" (not opened: --no-open)" if a.no_open else ""))
    if not a.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(open_url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
