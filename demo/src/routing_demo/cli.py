"""COM322 stage demo: eval-driven LLM routing, as a projector-friendly CLI (rich).

  uv run routing-demo run                                      # DEFAULT: router v3, gold L50 and L80, $0
  uv run routing-demo run --router v2                          # same replay on the frozen router v2 tier map
  uv run routing-demo run --point L50                          # one v3 operating point
  uv run routing-demo run --source judge --point L80          # judge-only v3 policy
  uv run routing-demo list                                     # older per-type configs
  uv run routing-demo run --config no-nova                     # older per-type REPLAY: $0, cached dev data
  uv run routing-demo run --config headline                    # routed Sonnet 5.5 medium @0.98
  uv run routing-demo run --config old-nova --speed 1.5        # stage pacing: seconds per request

The default run reads frozen router v3 (the λ dial) and cached held-out Luna, Sonnet, and Opus answers.
It does not call Bedrock. `--router v2` keeps the frozen v2 tier map selectable.

`--config` is the earlier per-type stage demo. That replay reads only DEV files: the dev set
(evalsets "dev"), the router's cached predictions (data/router_decisions.dynamic.dev.json), the cached
dev answers of each cell (data/generic/<cell>.dev.json), the cached Sol verdicts (in those files) and
the Opus 5.5 verdicts (data/generic/opus_judge/). No network. Held-out files are never opened (guarded).

LIVE (`--live`) makes real Bedrock calls (AWS profile from config.json, hero-main): the chosen model answers, then
Sol and Opus judge. It REFUSES unless `--confirm-paid` AND `--max-spend USD` are given; every call goes to the spend
ledger (data/spend_ledger.jsonl) and the run hard-stops before a request whose worst case would exceed --max-spend
or the ledger budget. Live still routes on the router's cached dev predictions (the Decider server is not needed).
"""
from __future__ import annotations

import argparse
import io
import json
import os
import pathlib
import random
import sys
import time


try:
    from rich.console import Console, Group
    from rich.live import Live
    from rich.panel import Panel
    from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn
    from rich.table import Table
    from rich.text import Text
except ImportError:  # light environment: web, stage hand-off, decider, doctor need no rich; run and list say so
    Console = Group = Live = Panel = BarColumn = MofNCompleteColumn = Progress = TextColumn = TimeElapsedColumn = Table = Text = None
from routing_demo import launcher, paths
from routing_demo.routers import router_replay
ROOT = paths.DEMO_ROOT
GEN = ROOT / "data" / "generic"
ROUTER = ROOT / "data" / "router_decisions.dynamic.dev.json"
NO_NOVA = GEN / "no_nova.dev.json"
TYPES = ("faq", "extraction", "reasoning", "out_of_scope")
RULES = {"sol": "Sol only", "opus": "Opus only", "sol_and_opus": "Sol AND Opus", "sol_or_opus": "Sol OR Opus"}
WIDTH = 120
SEED = 20261101
OPUS_CELL = ("opus-5.5", "medium")

S, H, L, N, NV = ("sonnet-5.5", "low"), ("sonnet-5.5", "high"), ("gpt-6-luna", "none"), ("nova-micro", "none"), None
SM = ("sonnet-5.5", "medium")
FRONTIER_OPUS = GEN / "frontier.dev.opus_only.json"            # Opus-judge frontier: source of the headline figures
FRONTIER_OPUS_NO_NOVA = GEN / "frontier.dev.no_nova.opus_only.json"
HEADLINE_POINT = "routed:sonnet-5.5:medium@0.98"


class Static:
    """A per-type static rule (frontier.py / event_router.py "static:T"): cheap cell if the Decider confidence >= T,
    else the strong cell. The confidence is the cached Decider confidence of the predicted type."""

    def __init__(self, cheap, strong, t: float):
        self.cheap, self.strong, self.t = cheap, strong, float(t)

    def cell(self, conf: float):
        return self.cheap if conf >= self.t else self.strong

    def cells(self):
        return [self.cheap, self.strong]

    def __str__(self):
        return f"{cname(self.cheap)} if conf>={self.t:.2f} else {cname(self.strong)}"


def route(spec, conf: float):
    """The cell a mapping entry sends a request to: a fixed cell, or a Static rule evaluated on the confidence."""
    return spec.cell(conf) if isinstance(spec, Static) else spec


def spec_cells(mapping: dict) -> list:
    out = []
    for v in mapping.values():
        out += v.cells() if isinstance(v, Static) else [v]
    return out


def spec_name(spec) -> str:
    return str(spec) if isinstance(spec, Static) else cname(spec)


CONFIGS = {
    "old-nova": ("old_per_type_0.92_nova", "Old frozen per-type@0.92 (OOS -> Nova Micro)",
                 {"faq": S, "extraction": H, "reasoning": L, "out_of_scope": N}),
    "no-nova": ("a_per_type_luna_oos", "Per-type, Nova removed (OOS -> GPT-6 Luna) - Luca 2026-11-01",
                {"faq": S, "extraction": H, "reasoning": L, "out_of_scope": L}),
    "luna-ext-sonnet": ("b_luna_ext_sonnet", "GPT-6 Luna everywhere, extraction Sonnet high",
                        {"faq": L, "extraction": H, "reasoning": L, "out_of_scope": L}),
    "luna-faq-ext-sonnet": ("c_luna_faq_ext_sonnet", "GPT-6 Luna, faq Sonnet medium + extraction Sonnet high",
                            {"faq": ("sonnet-5.5", "medium"), "extraction": H, "reasoning": L, "out_of_scope": L}),
    "always-luna": ("d_always_luna6_none", "Always GPT-6 Luna (none)", {t: L for t in TYPES}),
    "always-sonnet": ("e_always_sonnet_best", "Always Sonnet 5.5 medium", {t: ("sonnet-5.5", "medium") for t in TYPES}),
    "best-mix-opus": ("f_best_opus", "Best Luna/Sonnet mix picked on the Opus judge (in-sample)",
                      {"faq": ("sonnet-5.5", "medium"), "extraction": ("gpt-6-luna", "medium"),
                       "reasoning": ("gpt-6-luna", "low"), "out_of_scope": ("sonnet-5.5", "medium")}),
    "always-opus": ("always_opus_medium", "Always Opus 5.5 medium (reference)", {t: OPUS_CELL for t in TYPES}),
    # Headline route = frontier.dev.opus_only.json "recommended" (routed:sonnet-5.5:medium@0.98). 0.98 is the per-type
    # quality target (>= 98% of always-Opus on dev), NOT a confidence threshold; the only confidence rule is
    # extraction static:0.9 (Sonnet medium if Decider conf >= 0.90, else Opus medium).
    "headline": (HEADLINE_POINT, "Headline: routed Sonnet 5.5 medium @0.98 (frontier recommended, Opus judge)",
                 {"faq": SM, "extraction": Static(SM, OPUS_CELL, 0.90), "reasoning": SM, "out_of_scope": SM}),
}


def cname(c) -> str:
    return f"{c[0]}:{c[1]}"


def _dev_only(p: pathlib.Path) -> pathlib.Path:
    if "heldout" in p.name.lower() or "held_out" in p.name.lower():
        raise SystemExit(f"refused: {p.name} is a held-out file; the demo is DEV ONLY")
    return p


def _read(p: pathlib.Path):
    return json.loads(_dev_only(p).read_text())


# ------------------------------------------------------------------ data
class Replay:
    """Cached dev answers + Sol / Opus verdicts for the cells a config needs (and always-Opus for the comparison)."""

    def __init__(self, cells):
        from routing_demo.core import evalsets
        rows = evalsets.load("dev")
        if evalsets.is_test_split(rows):
            raise SystemExit("refused: not the dev split")
        self.rows = {r["id"]: r for r in rows}
        self.router = _read(ROUTER)
        self.cells = {}
        for c in set(cells) | {OPUS_CELL}:
            d = _read(GEN / f"{c[0]}.{c[1]}.dev.json")
            op = GEN / "opus_judge" / f"{c[0]}.{c[1]}.json"
            o = _read(op) if op.exists() else {}
            self.cells[c] = {r: {**e, "opus_pass": (bool(o[r]["pass"]) if r in o else None),
                                 "opus_reason": o.get(r, {}).get("reason", "")} for r, e in d.items()}

    def item(self, rid: str, cell) -> dict:
        e, r, d = self.cells[cell][rid], self.rows[rid], self.router[rid]
        return {"id": rid, "slice": r["slice"], "prompt": r["prompt"], "pred": d["pred"], "conf": d["conf"],
                "cell": cname(cell), "answer": e["text"], "sol": bool(e["pass"]), "opus": e["opus_pass"],
                "cost": float(e["cost_usd"]), "latency_ms": float(e["latency_ms"]), "sol_reason": e.get("reason", ""),
                "opus_reason": e["opus_reason"]}


def pick_ids(rows: dict, n: int, seed: int) -> list:
    """Deterministic, stratified by dataset slice (round-robin), then shuffled with the seed."""
    rnd = random.Random(seed)
    by = {t: sorted(r for r, x in rows.items() if x["slice"] == t) for t in TYPES}
    for t in TYPES:
        rnd.shuffle(by[t])
    out, i = [], 0
    while len(out) < min(n, len(rows)):
        t = TYPES[i % 4]
        if by[t]:
            out.append(by[t].pop())
        i += 1
    rnd.shuffle(out)
    return out


def verdict(x: dict, rule: str) -> bool:
    s, o = x["sol"], bool(x["opus"])
    return {"sol": s, "opus": o, "sol_and_opus": s and o, "sol_or_opus": s or o}[rule]


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def summarize(items: list, ref: list, seed: int, boot: int = 2000) -> dict:
    """Config vs always-Opus on the same requests: quality per rule with a paired-bootstrap 95% CI of the delta."""
    n = len(items)
    rnd = random.Random(seed)
    idx = [[rnd.randrange(n) for _ in range(n)] for _ in range(boot)]
    out = {"n": n, "rules": {}}
    for rule in RULES:
        a = [int(verdict(x, rule)) for x in items]
        b = [int(verdict(x, rule)) for x in ref]
        qs = sorted(sum(a[i] for i in s) / n for s in idx)
        ds = sorted(100 * (sum(a[i] for i in s) - sum(b[i] for i in s)) / n for s in idx)
        lo, hi = int(.025 * boot), int(.975 * boot) - 1
        out["rules"][rule] = {"q": sum(a) / n, "q_lo": qs[lo], "q_hi": qs[hi], "ref_q": sum(b) / n,
                              "dq_pp": 100 * (sum(a) - sum(b)) / n, "dq_lo": ds[lo], "dq_hi": ds[hi]}
    c, rc = sum(x["cost"] for x in items), sum(x["cost"] for x in ref)
    out.update(cost_360=c * 360 / n, ref_cost_360=rc * 360 / n, savings_pct=100 * (1 - c / rc) if rc else 0.0,
               p50=pct([x["latency_ms"] for x in items], .5), p95=pct([x["latency_ms"] for x in items], .95),
               ref_p50=pct([x["latency_ms"] for x in ref], .5), ref_p95=pct([x["latency_ms"] for x in ref], .95))
    return out


# ------------------------------------------------------------------ rendering
def clip(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 3] + "..."


def badge(ok, name: str) -> Text:
    if ok is None:
        return Text(f" {name} n/a ", style="bold black on grey50")
    return Text(f" {name} {'PASS' if ok else 'FAIL'} ", style="bold white on green4" if ok else "bold white on red3")


def card(i: int, n: int, x: dict, step_log: bool = True) -> Group:
    hit = x["pred"] == x["slice"]
    head = Text.assemble((f"#{i:>3}/{n} ", "bold"), (f" {x['slice']} ", "bold black on grey70"), "  router -> ",
                         (f"{x['pred']}", "bold cyan" if hit else "bold yellow"), f" ({x['conf']:.2f})",
                         ("" if hit else "  MISROUTED", "bold yellow"), "  ->  model ", (x["cell"], "bold magenta"))
    q = Text.assemble(("  Q  ", "bold"), clip(x["prompt"], WIDTH - 8))
    a = Text.assemble(("  A  ", "bold"), (clip(x["answer"], WIDTH - 8), "italic"))
    v = Text.assemble("     ", badge(x["sol"], "Sol"), "  ", badge(x["opus"], "Opus"),
                      f"    cost ${x['cost']:.5f}    latency {x['latency_ms'] / 1000:.2f} s")
    out = [head, q, a, v]
    if x["opus"] is not None and x["sol"] != bool(x["opus"]):   # judges disagree: show both one-line reasons
        out.append(Text.assemble(("     Sol:  ", "dim bold"), (clip(x["sol_reason"], WIDTH - 12), "dim")))
        out.append(Text.assemble(("     Opus: ", "dim bold"), (clip(x["opus_reason"], WIDTH - 12), "dim")))
    return Group(*out, Text(""))


def frontier_point(path: pathlib.Path, config: str) -> dict | None:
    if not path.exists():
        return None
    d = _read(path)
    p = next((x for x in d["points"] if x["config"] == config), None)
    if p is None:
        return None
    return {"ref": d["reference_metrics"], "point": p, "recommended": d.get("recommended", {}).get("config"),
            "file": path.name}


def headline_panel(sel_key: str) -> Panel | None:
    """Full-dev figures of a frontier point, QUOTED from the frontier file (Opus judge); nothing recomputed here."""
    fp = frontier_point(FRONTIER_OPUS, sel_key)
    if fp is None:
        return None
    p, ref, o = fp["point"], fp["ref"], fp["point"]["oof"]
    ci = p.get("ci95_oof_vs_opus", {}).get("dquality_pp", {})
    t = Table(expand=True, header_style="bold")
    for c in ("full dev, n=360", "quality", "delta vs always-Opus", "$ / 360", "cost vs Opus",
              "p50 s", "p95 s"):
        t.add_column(c)
    t.add_row("always-Opus 5.5 medium", f"{ref['quality']:.1%}", "", f"${ref['cost']:.3f}", "",
              f"{ref['p50_ms'] / 1000:.2f}", f"{ref['p95_ms'] / 1000:.2f}")
    civ = f" [{ci['lo95']:+.1f}, {ci['hi95']:+.1f}]" if ci else ""
    t.add_row(Text("this route", style="bold"), f"{o['quality']:.1%}", Text(f"{o['dquality_pp']:+.1f} pp{civ} (OOF)", style="bold"),
              f"${o['cost']:.3f}", Text(f"{o['dcost_pct']:+.0f}%", style="bold green"),
              f"{o['p50_ms'] / 1000:.2f} ({o['dp50_pct']:+.1f}%)", f"{o['p95_ms'] / 1000:.2f} ({o['dp95_pct']:+.1f}%)")
    rec = " (recommended)" if fp["recommended"] == sel_key else ""
    note = Text(f"{sel_key}, quoted from data/generic/{fp['file']}{rec}: out-of-fold (5x5 nested CV) quality delta with its 95% CI; "
                f"latency = clean pass, warm-up excluded (n_latency {o.get('n_latency', p['n_latency'])}).", style="dim")
    return Panel(Group(t, note), title="[bold]Headline figures (frontier file, Opus 5.5 judge)", border_style="green")


def summary_panel(cfg: str, sm: dict, mode: str, rule: str) -> Panel:
    t = Table(show_header=True, header_style="bold", expand=True, pad_edge=False)
    for col in ("verdict rule", "config quality [95% CI]", "always-Opus", "delta vs Opus [95% CI]"):
        t.add_column(col)
    for r, lab in RULES.items():
        x = sm["rules"][r]
        st = "bold" if r == rule else ""
        d = x["dq_pp"]
        t.add_row(Text(lab, style=st), f"{x['q']:.1%}  [{x['q_lo']:.1%}, {x['q_hi']:.1%}]", f"{x['ref_q']:.1%}",
                  Text(f"{d:+.1f} pp  [{x['dq_lo']:+.1f}, {x['dq_hi']:+.1f}]", style="green" if d >= 0 else "red"))
    k = Table.grid(padding=(0, 3))
    k.add_row(Text(f"cost per 360 requests: ${sm['cost_360']:.3f} vs ${sm['ref_cost_360']:.3f}", style="bold"),
              Text(f"savings {sm['savings_pct']:.0f}%", style="bold green"),
              f"latency p50 {sm['p50'] / 1000:.2f} s vs {sm['ref_p50'] / 1000:.2f} s",
              f"p95 {sm['p95'] / 1000:.2f} s vs {sm['ref_p95'] / 1000:.2f} s")
    note = Text(f"n = {sm['n']} dev requests, {mode}. Paired bootstrap (2,000 resamples). Latency here = recorded per-answer "
                "latency of these requests; full-dev clean-pass numbers below.", style="dim")
    return Panel(Group(t, Text(""), k, note), title=f"[bold]Result: {cfg} vs always-Opus 5.5 medium", border_style="cyan")


def reference_table(sel_key: str) -> Panel | None:
    """Full-dev (n = 360) numbers from no_nova.py (clean latency pass) for every config."""
    if not NO_NOVA.exists():
        return None
    res = _read(NO_NOVA)["configs"]
    t = Table(expand=True, header_style="bold")
    t.add_column("config (full dev, n=360)")
    for r in ("sol", "opus"):
        t.add_column(f"{RULES[r]}: quality / delta")
    t.add_column("$ / 360")
    t.add_column("cost vs Opus")
    t.add_column("p50 / p95 s")
    inv = {v[0]: k for k, v in CONFIGS.items()}
    for key, row in res.items():
        if key not in inv:
            continue
        x = row["rules"]
        st = "bold reverse" if key == sel_key else ""
        t.add_row(Text(inv[key], style=st), *[f"{x[r]['quality']:.1%} / {x[r]['dquality_pp']:+.1f} pp" for r in ("sol", "opus")],
                  f"${x['sol']['cost']:.3f}", f"{x['sol']['dcost_pct']:+.0f}%",
                  f"{x['sol']['p50_ms'] / 1000:.2f} / {x['sol']['p95_ms'] / 1000:.2f}")
    return Panel(t, title="[bold]Full dev set, clean latency pass (no_nova.py)", border_style="blue")


def chart(sel_key: str, rule: str) -> Panel | None:
    """Cost and quality bars per config (full dev), plain block characters, readable on a projector."""
    if not NO_NOVA.exists():
        return None
    res = _read(NO_NOVA)["configs"]
    inv = {v[0]: k for k, v in CONFIGS.items()}
    rows = [(inv[k], v["rules"][rule]["quality"], v["rules"][rule]["cost"]) for k, v in res.items() if k in inv]
    rows.sort(key=lambda r: r[2])
    cmax = max(r[2] for r in rows)
    lo, hi = 0.50, 0.85   # quality axis 50%..85% so differences are visible (labelled)
    t = Table.grid(padding=(0, 2))
    t.add_column(width=22)
    t.add_column(width=46)
    t.add_column(width=46)
    t.add_row(Text("config", style="bold"), Text(f"quality, {RULES[rule]} (axis {lo:.0%}-{hi:.0%})", style="bold"),
              Text("cost per 360 requests (axis $0-max)", style="bold"))
    for name, q, c in rows:
        sel = CONFIGS[name][0] == sel_key
        qb = "#" * max(1, int(round((min(max(q, lo), hi) - lo) / (hi - lo) * 36)))
        cb = "#" * max(1, int(round(c / cmax * 36)))
        t.add_row(Text(name, style="bold reverse" if sel else ""),
                  Text.assemble((qb, "green"), f" {q:.1%}"), Text.assemble((cb, "yellow"), f" ${c:.3f}"))
    return Panel(t, title="[bold]Cost vs quality (full dev)", border_style="magenta")


# ------------------------------------------------------------------ cast recording (asciinema v2)
class Tee(io.TextIOBase):
    def __init__(self, out, cast: bool):
        self.out, self.t0, self.events, self.cast = out, time.time(), [], cast

    def write(self, s):
        if self.cast and s:
            self.events.append([round(time.time() - self.t0, 4), "o", s])
        return self.out.write(s)

    def flush(self):
        self.out.flush()

    def isatty(self):
        return True


# ------------------------------------------------------------------ live (paid) mode
def live_guard(a) -> float:
    if not a.confirm_paid or a.max_spend is None:
        raise SystemExit("refused: --live makes PAID Bedrock calls. It needs BOTH --confirm-paid AND --max-spend USD.")
    if a.max_spend <= 0:
        raise SystemExit("refused: --max-spend must be > 0")
    return float(a.max_spend)


def live_answer(rid: str, cell, rows: dict, router: dict) -> tuple[dict, float]:
    from routing_demo.harness import generic_matrix as gm
    from routing_demo.core import models
    from routing_demo.harness import opus_judge
    os.environ["DEMO_STEP"] = "demo.cli.live"
    m = gm.mods()[cell[0]]
    r = rows[rid]
    ans = gm.answer(m, cell[1], r["prompt"])
    sol = models.judge(r["prompt"], ans["text"], r["slice"], r.get("expected"), r.get("rubric"))
    op = models.judge(r["prompt"], ans["text"], r["slice"], r.get("expected"), r.get("rubric"), model=opus_judge.OPUS_JUDGE)
    spent = ans["cost_usd"] + float(sol.get("judge_cost_usd") or 0) + float(op.get("judge_cost_usd") or 0)
    d = router[rid]
    return ({"id": rid, "slice": r["slice"], "prompt": r["prompt"], "pred": d["pred"], "conf": d["conf"], "cell": cname(cell),
             "answer": ans["text"], "sol": bool(sol["pass"]), "opus": bool(op["pass"]), "cost": ans["cost_usd"],
             "latency_ms": ans["latency_ms"], "sol_reason": sol.get("reason", ""), "opus_reason": op.get("reason", "")}, spent)


def live_worst(cell) -> float:
    from routing_demo.harness import generic_matrix as gm
    from routing_demo.core import models
    from routing_demo.harness import opus_judge
    m = gm.mods()[cell[0]]
    cap = gm.smoke_ok()[gm.cell_name(m, cell[1])]["shape"][0].get("maxTokens", 4000)
    pin, pout = models.judge_price()
    sol = (3000 * pin + models.CONFIG["judge"].get("max_tokens", 1200) * pout) / 1e6
    return (3000 * m["in"] + cap * m["out"]) / 1e6 + sol + opus_judge.WORST_CALL


# ------------------------------------------------------------------ run
def run(a) -> dict:
    if a.config not in CONFIGS:
        raise SystemExit(f"unknown config {a.config}; try: {', '.join(CONFIGS)}")
    key, title, mapping = CONFIGS[a.config]
    max_spend = live_guard(a) if a.live else 0.0
    tee = Tee(sys.stdout, cast=bool(a.export))
    con = Console(file=tee, width=WIDTH, height=40, record=bool(a.export), no_color=a.no_color, force_terminal=not a.no_color,
                  color_system=None if a.no_color else "truecolor", highlight=False)
    mode = "LIVE (paid, capped)" if a.live else "REPLAY ($0, cached dev answers and verdicts)"
    con.print(Panel(Text.assemble((f"{title}\n", "bold"),
                                  ("Routing: " + "   ".join(f"{t} -> {spec_name(c)}" for t, c in mapping.items()), "cyan"),
                                  f"\nMode: {mode}   Rule highlighted: {RULES[a.rule]}   Seed {a.seed}"),
                    title="[bold]COM322  Eval-driven LLM routing", border_style="cyan"))
    step = lambda s: con.print(Text.assemble((f"[{time.strftime('%H:%M:%S')}] ", "dim"), s))  # noqa: E731
    step("Loading the dev set, the router's cached predictions and cached answers ...")
    rp = Replay(spec_cells(mapping))
    ids = pick_ids(rp.rows, a.limit, a.seed)
    step(f"Picked {len(ids)} dev requests (stratified by type, seed {a.seed}). Router = local Decider classifier "
         "(predicted type, not the dataset label).")
    items, ref, spent = [], [], 0.0
    prog = Progress(TextColumn("[bold]{task.description}"), BarColumn(bar_width=50), MofNCompleteColumn(),
                    TextColumn("{task.fields[stats]}"), TimeElapsedColumn(), console=con)
    task = prog.add_task("requests", total=len(ids), stats="")
    with Live(prog, console=con, refresh_per_second=8, transient=True):
        for i, rid in enumerate(ids, 1):
            pred = rp.router[rid]["pred"]
            cell = route(mapping[pred], rp.router[rid]["conf"])
            if a.speed > 0:   # stage pacing: show what the pipeline is doing, phase by phase
                for ph in (f"#{i} routing: router says {pred} ({rp.router[rid]['conf']:.2f})",
                           f"#{i} answering with {cname(cell)}", f"#{i} judging with Sol and Opus"):
                    prog.update(task, description=ph)
                    time.sleep(a.speed / 3)
            if a.live:
                from routing_demo.core import models
                w = live_worst(cell)
                if spent + w > max_spend:
                    step(Text(f"HARD STOP: next request worst case ${w:.3f} would exceed --max-spend ${max_spend:.2f} "
                              f"(spent ${spent:.4f}).", style="bold red"))
                    break
                models.check_budget(w, "demo.cli live request")
                x, c = live_answer(rid, cell, rp.rows, rp.router)
                spent += c
            else:
                x = rp.item(rid, cell)
            items.append(x)
            ref.append(rp.item(rid, OPUS_CELL))
            con.print(card(i, len(ids), x))
            ok = sum(verdict(y, a.rule) for y in items)
            prog.update(task, advance=1, stats=f"{RULES[a.rule]} pass {ok}/{len(items)}   spend ${sum(y['cost'] for y in items):.4f}")
    if not items:
        raise SystemExit("no request processed")
    step("Scoring against always-Opus 5.5 medium on the same requests (cached), bootstrap 95% CI ...")
    sm = summarize(items, ref, a.seed)
    con.print(summary_panel(a.config, sm, mode, a.rule))
    for p in (headline_panel(key), reference_table(key), chart(key, a.rule)):
        if p is not None:
            con.print(p)
    if a.live:
        step(f"Live spend this run: ${spent:.4f} (ledger updated).")
    if a.export:
        base = pathlib.Path(a.export)
        base.parent.mkdir(parents=True, exist_ok=True)
        con.save_svg(str(base.with_suffix(".svg")), title=f"COM322 demo: {a.config}", clear=False)
        con.save_html(str(base.with_suffix(".html")), clear=False)
        hdr = {"version": 2, "width": WIDTH, "height": 40, "timestamp": int(tee.t0), "env": {"TERM": "xterm-256color"},
               "title": f"COM322 demo: {a.config}"}
        base.with_suffix(".cast").write_text("\n".join([json.dumps(hdr)] + [json.dumps(e) for e in tee.events]) + "\n")
        print(f"exported {base.with_suffix('.svg')}, .html, .cast", file=sys.stderr)
    return {"items": items, "summary": sm, "spent": spent}


def list_configs() -> None:
    con = Console(width=WIDTH, height=40)
    con.print("Default `run` (no --config) replays router v3, gold L50 and L80, from cached held-out answers ($0).")
    con.print("`--router v2` selects the frozen router v2 tier map. `--config` below is the earlier per-type demo.")
    t = Table(title="Configs", header_style="bold")
    t.add_column("--config")
    t.add_column("description")
    t.add_column("routing (faq / extraction / reasoning / out_of_scope)")
    for k, (_, title, mp) in CONFIGS.items():
        t.add_row(k, title, " / ".join(spec_name(mp[x]) for x in TYPES))
    con.print(t)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="routing-demo", description=__doc__, epilog=launcher.OVERVIEW, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="<subcommand>")
    launcher.add_subparsers(sub)
    sub.add_parser("list", help="older per-type configs (free, offline)")
    r = sub.add_parser("run", help="router replay over cached answers (free, offline); --config for the earlier per-type demo")
    r.add_argument("--config", default=None, help="earlier per-type stage config. Omit to replay the dataset router.")
    r.add_argument("--router", choices=["v3", "v2"], default=None, help="dataset router. Default v3; v2 stays selectable.")
    r.add_argument("--point", default=None, help="v3 operating points, comma-separated (default L50,L80)")
    r.add_argument("--source", choices=["gold", "judge"], default=None, help="v3 quality source (default gold)")
    m = r.add_mutually_exclusive_group()
    m.add_argument("--replay", action="store_true", default=True, help="default: $0, offline, cached answers")
    m.add_argument("--live", action="store_true", help="PAID, --config only: real Bedrock calls; needs --confirm-paid and --max-spend")
    r.add_argument("--confirm-paid", action="store_true")
    r.add_argument("--max-spend", type=float)
    r.add_argument("--limit", type=int, default=12, help="--config only: requests to show (default 12; 360 = whole dev set)")
    r.add_argument("--speed", type=float, default=0.0, help="--config only: seconds to pause after each request (stage pacing)")
    r.add_argument("--rule", choices=list(RULES), default="sol_and_opus", help="--config only: verdict rule highlighted in the progress/chart")
    r.add_argument("--seed", type=int, default=SEED)
    r.add_argument("--no-color", action="store_true")
    r.add_argument("--export", help="path stem: router replay writes <stem>.txt; --config writes <stem>.svg, .html and .cast")
    return ap


def run_router(a) -> str:
    if a.live:
        raise SystemExit("router replay is offline only ($0). It does not call Bedrock. Drop --live.")
    router = a.router or "v3"
    if router == "v2" and (a.point or a.source):
        raise SystemExit("router v2 has no λ dial. Drop --point and --source, or run router v3.")
    source = a.source or "gold"
    points = router_replay.parse_points(a.point or "L50,L80")
    text = router_replay.format_report(router_replay.replay(router, source, points if router == "v3" else ()))
    print(text, end="")
    if a.export:
        base = pathlib.Path(a.export)
        base.parent.mkdir(parents=True, exist_ok=True)
        base.with_suffix(".txt").write_text(text)
        print(f"exported {base.with_suffix('.txt')}", file=sys.stderr)
    return text


def main(argv=None) -> None:
    ap = parser()
    a, extra = ap.parse_known_args(argv)
    if extra and a.cmd not in ("setup", "preflight"):
        ap.error("unrecognized arguments: " + " ".join(extra))
    if a.cmd in launcher.COMMANDS:
        a.args = extra  # setup and preflight pass their extra arguments to the script unchanged
        code = launcher.dispatch(a)
        if code:
            raise SystemExit(code)
        return
    if Console is None and (a.cmd == "list" or a.config):
        raise SystemExit("This needs the rich package. Run it through ./demo/run, which provides it.")
    if a.cmd == "list":
        list_configs()
        return
    if a.config and (a.router or a.point or a.source):
        raise SystemExit("--config is the earlier per-type demo. --router selects v3 (default) or v2. Pass one.")
    if a.config:
        run(a)
    else:
        run_router(a)


if __name__ == "__main__":
    main()
