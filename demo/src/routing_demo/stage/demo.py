"""Live demo for the chalk talk.

From a clean checkout, one command at the repo root:

  ./demo/launch-offline.sh

That syncs this directory and runs the offline replay below. It reads no
environment variables, does not call Bedrock, and does not start Decider.

  uv run python -m routing_demo.stage.demo act2 --offline            # replay data/recorded_run.json (no network, $0)
  uv run python -m routing_demo.stage.demo act1                      # the router decides, 3 examples (needs the Decider server)
  uv run python -m routing_demo.stage.demo act2                      # PAID: all-Large vs routed on the 50 live-demo requests
  uv run python -m routing_demo.stage.demo act2 --router labels      # PAID answers; route on the known labels (no Decider)

`--offline` is the replay. The table title contains
"OFFLINE REPLAY of run recorded 2026-10-27 08:11". Pass rates come from
data/benchmark.json and are labelled "(cached)". The replay follows the
recorded timestamps (about 45 seconds).

The live act2 path (no `--offline`) calls Bedrock. It needs AWS credentials
for the profile in config.json. Override that profile name with
DEMO_AWS_PROFILE. Do not run it without a budget. Act 1 needs the local
Decider server (`./decider.sh`); it does not call Bedrock.
"""
from __future__ import annotations

import argparse
import json
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from rich.console import Console, Group
from rich.live import Live
from rich.table import Table
from rich.text import Text

from routing_demo import paths
from routing_demo.core import evalsets
from routing_demo.core.models import CONFIG, ask

ROOT = paths.DEMO_ROOT
# The stage demo ALWAYS runs on the 50 hand-written requests. They were also used to pick the policy and T,
# so they are NOT held out (storyboard C-1). Held-out evaluation lives in benchmark.py/bootstrap.py --set heldout.
DATA = evalsets.SETS["live50"]
BENCH = ROOT / "data" / "benchmark.json"
RECORD = ROOT / "data" / "recorded_run.json"
POLICY = CONFIG["policy"]
LABEL = {t: m["label"] for t, m in CONFIG["models"].items()}
console = Console()

ACT1 = [
    "What are your opening hours on Sunday?",
    "Compare our refund policy with the EU legal guarantee and tell me if a 40-day-old laptop with dead pixels can still be returned",
    "hmm the thing from last week, can you redo it",
]


# ---------------------------------------------------------------- routing
def route(decision_slice: str, confidence: float | None) -> tuple[str, bool]:
    """Policy lookup. Returns (tier, fell_back). Below threshold -> fallback (always UP to large)."""
    t = POLICY.get("confidence_threshold")
    if confidence is not None and t is not None and confidence < t:
        return POLICY["fallback"], True
    return POLICY.get(decision_slice, POLICY["fallback"]), False


# ---------------------------------------------------------------- act 1
def act1() -> None:
    from routing_demo.core.router import classify
    t = POLICY.get("confidence_threshold")
    console.rule("[bold]Act 1 — the router decides")
    console.print(f"Decider 2B, local · confidence threshold T = {t if t is not None else 'NOT CALIBRATED'}\n")
    for p in ACT1:
        console.print(f"[bold]> {p}[/bold]")
        d = classify(p)
        tier, fb = route(d.slice, d.confidence)
        note = f"[red]confidence {d.confidence:.2f} < T → fallback UP[/red]" if fb else f"confidence {d.confidence:.2f}"
        console.print(f"  slice = [cyan]{d.slice}[/cyan]  ·  {note}  ·  {d.latency_ms:.0f} ms")
        console.print(f"  → [bold green]{LABEL[tier]}[/bold green] ({tier})\n")
        time.sleep(0.6)


# ---------------------------------------------------------------- act 2
class Lane:
    def __init__(self, name: str):
        self.name = name
        self.done = 0
        self.cost = 0.0
        self.latencies: list[float] = []
        self.router_ms: list[float] = []
        self.tiers: dict[str, int] = {}
        self.fallbacks = 0
        self.passes = 0
        self.judged = 0
        self.lock = threading.Lock()

    def add(self, ev: dict, bench: dict) -> None:
        with self.lock:
            self.done += 1
            self.cost += ev["cost_usd"]
            self.latencies.append(ev["total_ms"])
            if ev.get("router_ms"):
                self.router_ms.append(ev["router_ms"])
            self.tiers[ev["tier"]] = self.tiers.get(ev["tier"], 0) + 1
            self.fallbacks += int(ev.get("fallback", False))
            b = bench.get(f"{ev['id']}:{ev['tier']}")
            if b is not None:
                self.judged += 1
                self.passes += int(b["pass"])


def pct(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def render(base: Lane, routed: Lane, n: int, mode_note: str) -> Group:
    tb = Table(title=f"{n} demo requests (same set as benchmark + calibration, not held-out) · {mode_note}", title_style="bold", expand=True, show_lines=True)
    tb.add_column("", style="bold")
    tb.add_column(f"ALL → {LABEL['large']}", justify="right")
    tb.add_column("ROUTED", justify="right")
    tb.add_column("Δ", justify="right")

    def delta(a: float, b: float) -> str:
        if routed.done == 0:
            return ""
        return f"[green]▼ {(1 - b / a):.0%}[/green]" if a > 0 and b < a else ("—" if a == 0 else f"[red]▲ {(b / a - 1):.0%}[/red]")

    tb.add_row("requests", f"{base.done} / {n}", f"{routed.done} / {n}", "")
    tb.add_row("cost (USD)", f"${base.cost:.4f}", f"${routed.cost:.4f}", delta(base.cost, routed.cost))
    b50, r50 = statistics.median(base.latencies) if base.latencies else 0, statistics.median(routed.latencies) if routed.latencies else 0
    tb.add_row("p50 latency", f"{b50/1000:.2f} s", f"{r50/1000:.2f} s", delta(b50, r50))
    b95, r95 = pct(base.latencies, .95), pct(routed.latencies, .95)
    tb.add_row("p95 latency", f"{b95/1000:.2f} s", f"{r95/1000:.2f} s", delta(b95, r95))
    rt = f"incl. router {statistics.median(routed.router_ms):.0f} ms" if routed.router_ms else "no router overhead (label routing)"
    tb.add_row("", "", f"[dim]{rt}[/dim]", "")
    bp = f"{base.passes/base.judged:.0%}" if base.judged else "—"
    rp = f"{routed.passes/routed.judged:.0%}" if routed.judged else "—"
    tb.add_row("pass rate [dim](cached)[/dim]", bp, rp, "")
    hist = " │ ".join(f"{LABEL[t].split()[1]} {routed.tiers.get(t, 0)}" for t in ["small", "medium", "large"])
    tb.add_row("routing", "—", f"{hist}\nfallback {routed.fallbacks}", "")
    foot = Text("pass rate (cached) = replayed from the pre-talk judge run on these same requests, NOT computed live.\n"
                f"Prices: public on-demand list prices as of {CONFIG['price_date']} · synthetic requests, not production data.",
                style="dim", end="\n")
    return Group(tb, foot)


def act2(router_mode: str, offline: bool, workers: int) -> None:
    rows = [json.loads(l) for l in DATA.read_text().splitlines() if l.strip()]
    bench = json.loads(BENCH.read_text()) if BENCH.exists() else {}
    base, routed = Lane("base"), Lane("routed")

    # Recorded replay: data/recorded_run.json plus cached pass rates. No model call.
    if offline:
        rec = json.loads(RECORD.read_text())
        events = sorted(rec["events"], key=lambda e: e["t_end"])
        note = f"OFFLINE REPLAY of run recorded {rec['recorded_at']} ({rec['router']})"
        with Live(render(base, routed, len(rows), note), console=console, refresh_per_second=8) as live:
            t0 = time.perf_counter()
            for ev in events:
                time.sleep(max(0.0, ev["t_end"] - (time.perf_counter() - t0)))
                (base if ev["lane"] == "base" else routed).add(ev, bench)
                live.update(render(base, routed, len(rows), note))
        return

    classify = None
    if router_mode == "decider":
        from routing_demo.core.router import classify  # noqa: F811
        import httpx
        http = httpx.Client(timeout=60)
    events: list[dict] = []
    elock = threading.Lock()
    rlock = threading.Lock()  # one local model: the Decider server drops concurrent connections, so serialize
    t0 = time.perf_counter()

    def do_base(row: dict) -> dict:
        a = ask("large", row["prompt"])
        return {"lane": "base", "id": row["id"], "tier": "large", "cost_usd": a.cost_usd,
                "total_ms": a.latency_ms, "router_ms": 0.0}

    def do_routed(row: dict) -> dict:
        if router_mode == "decider":
            with rlock:
                d = classify(row["prompt"], http)
            tier, fb = route(d.slice, d.confidence)
            rms, sl, conf = d.latency_ms, d.slice, d.confidence
        else:  # oracle labels: the "we know the slice" table from the board -- for testing only
            tier, fb = route(row["slice"] if row["slice"] in POLICY else "fallback", None)
            if row["slice"] == "ambiguous":
                tier, fb = POLICY["fallback"], True
            rms, sl, conf = 0.0, row["slice"], None
        a = ask(tier, row["prompt"])
        return {"lane": "routed", "id": row["id"], "tier": tier, "cost_usd": a.cost_usd, "fallback": fb,
                "slice_pred": sl, "confidence": conf, "router_ms": rms, "total_ms": rms + a.latency_ms}

    note = f"LIVE · router = {'Strands Decider 2B (local)' if router_mode == 'decider' else 'known labels (test mode)'}"

    def submit(pool, fn, row, lane):
        def wrapped():
            ev = fn(row)
            ev["t_end"] = round(time.perf_counter() - t0, 3)
            with elock:
                events.append(ev)
            lane.add(ev, bench)
        return pool.submit(wrapped)

    with Live(render(base, routed, len(rows), note), console=console, refresh_per_second=8) as live:
        with ThreadPoolExecutor(workers) as pb, ThreadPoolExecutor(workers) as pr:
            futs = [submit(pb, do_base, r, base) for r in rows] + [submit(pr, do_routed, r, routed) for r in rows]
            while any(not f.done() for f in futs):
                live.update(render(base, routed, len(rows), note))
                time.sleep(0.15)
            live.update(render(base, routed, len(rows), note))
            errors = [f.exception() for f in futs if f.exception()]
    if errors:
        console.print(f"[red]{len(errors)} requests failed, first error: {errors[0]}[/red]")
        console.print("[red]not recorded: the previous recorded_run.json (offline backup) is kept[/red]")
        return
    RECORD.write_text(json.dumps({"recorded_at": time.strftime("%Y-%m-%d %H:%M"), "router": note, "events": events}, indent=1))
    console.print(f"[dim]recorded to {RECORD.name} — replay with: uv run python -m routing_demo.stage.demo act2 --offline[/dim]")


# ./launch-offline.sh is the clean-checkout entry: uv sync, then act2 --offline.
# That path reads no env vars. act2 without --offline is paid and needs AWS
# credentials (config.json aws_profile, or DEMO_AWS_PROFILE). act1 needs Decider.
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("act", choices=["act1", "act2"])
    ap.add_argument("--router", choices=["decider", "labels"], default="decider")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    needs_decider = a.act == "act1" or (a.router == "decider" and not a.offline)
    if needs_decider:
        from routing_demo.core.router import decider_up
        if not decider_up():
            console.print(
                "[bold red]The Strands Decider server is not running on 127.0.0.1:8765.[/bold red]\n"
                "Start it in a SEPARATE terminal tab and leave it open (wait for 'Application startup complete'):\n"
                "  uv run strands-decider serve StrandsAgents/strands-decider-2B-qwen3.5-v1-2610 "
                "--host 127.0.0.1 --port 8765 --device mps\n"
                "The 'causal_conv1d ... falling back' line it prints is a harmless warning.\n"
                "No server? Run act2 with --router labels, or replay with --offline."
            )
            raise SystemExit(1)
    act1() if a.act == "act1" else act2(a.router, a.offline, a.workers)
