"""Self-contained COM322 benchmark page. Reads committed files only. No Bedrock calls.

    python -m routing_demo.reports.benchmark_html

Writes docs/benchmark/index.html. Prose follows the COM322 benchmark canvas.
Held-out figures come from the v3 result files, router_v3.summary.json, v3_dev.json,
and judge_audit_v3.json. v1 and v2 routing counts come from heldout_<ds>.result.v2.json.
A figure is hardcoded only when no committed file has it, and the constant says so.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from pathlib import Path

from routing_demo import paths

HERE = Path(__file__).resolve().parent   # reports/ (benchmark_html.js lives here)
ROOT = paths.REPO_ROOT
DATA = paths.DATA_DIR
OUT = ROOT / "docs" / "benchmark" / "index.html"
MINUS = "\u2212"
EN = "\u2013"

DS = [
    ("arc", "ARC", "ARC"),
    ("squad", "SQuAD 2.0", "SQuAD 2.0"),
    ("ifeval", "IFEval", "IFEval"),
    ("bcb", "BigCodeBench", "BigCodeBench"),
    ("mmlupro", "MMLU-Pro", "MMLU-Pro"),
    ("bbh", "BBH", "BBH"),
    ("drop", "DROP", "DROP"),
    ("clinc", "CLINC150", "CLINC150"),
    ("banking77", "Banking77", "Banking77"),
]
LAM = ("L50", "L60", "L70", "L80", "L86")
POINTS = ("goldL50", "goldL80", "judgeL50", "judgeL86")
POINT_KEY = {
    "goldL50": "gold.L50",
    "goldL80": "gold.L80",
    "judgeL50": "judge.L50",
    "judgeL86": "judge.L86",
}

# Canvas prose, commit 59809dc ("Decider-as-judge scores on dev150 (6750 calls, ...)").
# Not a field in the result JSON. 9 x 150 x 5 = 6750.
JUDGE_CALLS = 6750
# Canvas prose. The repo records the pre-v2 ledger (LEDGER_START in ds_v2.py) and says v3
# added nothing, but it does not store one "v2 added" total. Kept from the benchmark canvas.
V2_ADDED_USD = 14.01
# RESULTS-more-datasets.md and BENCHMARK.md: HotpotQA dev projection versus the cap.
HOTPOT_USD = 11.81
HOTPOT_CAP = 10

_FIXED: list[tuple[float, int, str]] = []


def load_json(path: Path) -> dict:
    return json.loads(path.read_text())


def js_fixed(x: float, d: int) -> str:
    """Round like Number.toFixed (half away from zero on the decimal repr)."""
    ax = abs(float(x))
    quant = Decimal(1).scaleb(-d)
    rounded = Decimal(repr(ax)).quantize(quant, rounding=ROUND_HALF_UP)
    sign = "-" if float(x) < 0 and rounded != 0 else ""
    text = sign + format(rounded, f".{d}f")
    _FIXED.append((float(x), d, text))
    return text


def sg(x: float, d: int = 1) -> str:
    mag = js_fixed(abs(x), d)
    if float(mag) == 0:
        return js_fixed(0, d)
    return ("+" if x > 0 else MINUS) + mag


def num(x: float, d: int = 1) -> str:
    mag = js_fixed(abs(x), d)
    if float(mag) == 0:
        return js_fixed(0, d)
    return (MINUS if x < 0 else "") + mag


def pct(x: float, d: int = 1) -> str:
    return sg(x, d) + "%"


def usd(x: float) -> str:
    return "$" + js_fixed(x, 4 if x < 0.1 else 2)


def sec(seconds: float) -> str:
    return js_fixed(seconds, 2 if seconds < 10 else 1) + " s"


def share(count: int, n: int) -> str:
    text = js_fixed(100 * count / n, 1)
    if text in ("0.0", "100.0"):
        return text[:-2]
    return text


def mix_pct(counts: list[int], n: int) -> str:
    return " / ".join(share(c, n) for c in counts)


def pr(rate: float) -> str:
    return js_fixed(rate * 100, 1) + "%"


def vec(paired: dict) -> list[float]:
    ci = paired["ci95"]
    return [
        paired["dquality_pp"], ci["dquality_pp"]["lo95"], ci["dquality_pp"]["hi95"],
        paired["dcost_pct"], ci["dcost_pct"]["lo95"], ci["dcost_pct"]["hi95"],
        paired["dp50_pct"], ci["dp50_pct"]["lo95"], ci["dp50_pct"]["hi95"],
        paired["dp95_pct"],
    ]


def cell_count(split: dict, cell: str) -> int:
    return int((split or {}).get("cell", {}).get(cell, 0))


def ledger_start() -> float:
    text = (paths.PACKAGE_DIR / "routers" / "v2" / "ds_v2.py").read_text()
    match = re.search(r"^LEDGER_START = ([0-9.]+)", text, re.M)
    if not match:
        raise SystemExit("LEDGER_START is not in routers/v2/ds_v2.py")
    return float(match.group(1))


def build() -> dict:
    summary = load_json(DATA / "summary" / "router_v3.summary.json")
    # v3_dev.json stores λ = ∞ as the bare token Infinity, which json.loads rejects.
    dev = json.loads((DATA / "summary" / "v3_dev.json").read_text().replace("Infinity", "null"))
    audit = load_json(DATA / "summary" / "judge_audit_v3.json")
    plan_d = load_json(DATA / "generic" / "heldout_v2.headline.result.json")
    datasets = []
    for ds, short, _v1_name in DS:
        row = load_json(DATA / ds / f"heldout_{ds}.result.v3.json")
        frozen = load_json(DATA / f"frozen_router.{ds}.router_v3.json")
        if row["router_v3_sha256"] != frozen["router_config_sha256"]:
            raise SystemExit(f"{ds}: held-out sha != frozen sha")
        if frozen["router"]["heldout_used"]:
            raise SystemExit(f"{ds}: frozen router records heldout_used true")
        old = load_json(DATA / ds / f"heldout_{ds}.result.v2.json")
        if ds == "arc":
            v1_file = load_json(DATA / "arc" / "heldout_arc.result.arc_v2.json")
        else:
            v1_file = load_json(DATA / ds / f"heldout_{ds}.result.json")
        if row["points"]["gold.L80"]["mix"] != row["points"]["gold.L86"]["mix"]:
            raise SystemExit(f"{short}: gold L80 and L86 mixes differ")
        if row["points"]["gold.L80"]["pass_rate"] != row["points"]["gold.L86"]["pass_rate"]:
            raise SystemExit(f"{short}: gold L80 and L86 pass rates differ")
        points = {}
        for name, key in POINT_KEY.items():
            point = row["points"][key]
            points[name] = {
                "pr": point["pass_rate"],
                "w": point["wilson95"],
                "usd": point["answers_usd"],
                "p50": point["p50_ms"] / 1000,
                "p95": point["p95_ms"] / 1000,
                "mix": [point["mix"].get("luna", 0), point["mix"].get("sonnet", 0), point["mix"].get("opus", 0)],
                "o": vec(point["paired"]["opus"]),
                "s": vec(point["paired"]["sonnet"]),
            }
        arms = {}
        for arm in ("luna", "sonnet", "opus"):
            a = row["arms"][arm]
            arms[arm] = {
                "pr": a["pass_rate"],
                "usd": a["answers_usd"],
                "p50": a["p50_ms"] / 1000,
                "p95": a["p95_ms"] / 1000,
            }
        datasets.append({
            "id": ds,
            "name": short,
            "n": row["n"],
            "sha8": row["router_v3_sha256"][:8],
            "v1sha8": v1_file["router_config_sha256"][:8],
            "v2sha8": old["router_v2_sha256"][:8],
            "arms": arms,
            "v1": {"pr": row["v1"]["pass_rate"], "usd": row["v1"]["answers_usd"]},
            "v2": {"pr": row["v2"]["pass_rate"], "usd": row["v2"]["answers_usd"]},
            "toOpus": [
                cell_count(old.get("routing_split_v1"), "opus-5.5:medium"),
                cell_count(old["routing_split_v2"], "opus-5.5:medium"),
            ],
            "mixV1": [
                cell_count(old.get("routing_split_v1"), "gpt-6-luna:none"),
                cell_count(old.get("routing_split_v1"), "sonnet-5.5:medium"),
                cell_count(old.get("routing_split_v1"), "opus-5.5:medium"),
            ],
            "mixV2": [
                cell_count(old["routing_split_v2"], "gpt-6-luna:none"),
                cell_count(old["routing_split_v2"], "sonnet-5.5:medium"),
                cell_count(old["routing_split_v2"], "opus-5.5:medium"),
            ],
            "deciderP50s": old["decider_latency_ms_p50"] / 1000,
            "points": points,
        })

    n_items = sum(d["n"] for d in datasets)
    if n_items != summary["n_items"]:
        raise SystemExit(f"item count {n_items} != summary {summary['n_items']}")

    def mix_sum(key: str) -> list[int]:
        total = [0, 0, 0]
        for ds in datasets:
            raw = load_json(DATA / ds["id"] / f"heldout_{ds['id']}.result.v3.json")
            mix = raw["points"][key]["mix"]
            total[0] += mix.get("luna", 0)
            total[1] += mix.get("sonnet", 0)
            total[2] += mix.get("opus", 0)
        if sum(total) != n_items:
            raise SystemExit(f"{key} mix sums to {sum(total)}, not {n_items}")
        return total

    mix_v1 = [0, 0, 0]
    mix_v2 = [0, 0, 0]
    for ds in datasets:
        for i in range(3):
            mix_v1[i] += ds["mixV1"][i]
            mix_v2[i] += ds["mixV2"][i]
    if sum(mix_v1) != n_items or sum(mix_v2) != n_items:
        raise SystemExit("v1 or v2 routing split does not cover every held-out item")

    order = [
        ("luna", "Always-Luna", ""),
        ("sonnet", "Always-Sonnet", ""),
        ("opus", "Always-Opus", ""),
        ("gold.L50", "v3 gold L50", "L50"),
        ("gold.L60", "v3 gold L60", "L60"),
        ("gold.L70", "v3 gold L70", "L70"),
        ("gold.L80", "v3 gold L80 = L86", "L80=L86"),
        ("judge.L50", "v3 judge L50", "L50"),
        ("judge.L60", "v3 judge L60", "L60"),
        ("judge.L70", "v3 judge L70", "L70"),
        ("judge.L80", "v3 judge L80", "L80"),
        ("judge.L86", "v3 judge L86", "L86"),
        ("v1", "Router v1", ""),
        ("v2", "Router v2", ""),
    ]
    mix_for = {
        "luna": [n_items, 0, 0],
        "sonnet": [0, n_items, 0],
        "opus": [0, 0, n_items],
        "v1": mix_v1,
        "v2": mix_v2,
        "gold.L50": mix_sum("gold.L50"),
        "gold.L60": mix_sum("gold.L60"),
        "gold.L70": mix_sum("gold.L70"),
        "gold.L80": mix_sum("gold.L80"),
        "judge.L50": mix_sum("judge.L50"),
        "judge.L60": mix_sum("judge.L60"),
        "judge.L70": mix_sum("judge.L70"),
        "judge.L80": mix_sum("judge.L80"),
        "judge.L86": mix_sum("judge.L86"),
    }
    agg = []
    for key, name, _lam in order:
        compare = summary["compare"][key]
        agg.append({
            "key": key,
            "name": name,
            "acc": summary["mean_acc"][key],
            "usd": summary["usd_sum"][key],
            "oUp": compare["opus"]["points_given_up"],
            "oSaved": compare["opus"]["cost_saved"],
            "oLat": compare["opus"]["latency_saved"],
            "sUp": compare["sonnet"]["points_given_up"],
            "sSaved": compare["sonnet"]["cost_saved"],
            "sLat": compare["sonnet"]["latency_saved"],
            "mix": mix_for[key],
        })
    mix_totals = [
        {"label": "Router v1", "values": mix_v1},
        {"label": "Router v2", "values": mix_v2},
        {"label": "Gold L50", "values": mix_for["gold.L50"]},
        {"label": "Gold L60", "values": mix_for["gold.L60"]},
        {"label": "Gold L70", "values": mix_for["gold.L70"]},
        {"label": "Gold L80 = L86", "values": mix_for["gold.L80"]},
        {"label": "Judge L50", "values": mix_for["judge.L50"]},
        {"label": "Judge L60", "values": mix_for["judge.L60"]},
        {"label": "Judge L70", "values": mix_for["judge.L70"]},
        {"label": "Judge L80", "values": mix_for["judge.L80"]},
        {"label": "Judge L86", "values": mix_for["judge.L86"]},
    ]
    clinc_v1 = load_json(DATA / "clinc" / "heldout_clinc.result.json")
    clinc_v2 = load_json(DATA / "clinc" / "heldout_clinc.result.v2.json")
    audit_rows = []
    for ds, short, _name in DS:
        a = audit[ds]
        audit_rows.append({
            "name": short,
            "n": a["n_items"],
            "aucC": a["auc_correctness"],
            "auc5": a["auc_mean5"],
            "point": a["pointwise_agreement"],
            "opusA": a["pair_luna-opus"]["winner_agreement"],
            "opusN": a["pair_luna-opus"]["decisive_n"],
            "sonnetA": a["pair_luna-sonnet"]["winner_agreement"],
            "sonnetN": a["pair_luna-sonnet"]["decisive_n"],
            "poor": bool(a["flag_poor"]),
        })
    cv = {}
    for src in ("gold", "judge"):
        for name in LAM:
            key = f"{src}.{name}"
            block = dev["cv"][key]
            cv[key] = {
                "below": (block["insample_acc"] - block["cv_acc"]) * 100,
                "stability": block["category_choice_stability"],
            }
    plan_sha = plan_d["router_config_sha256"]
    return {
        "datasets": datasets,
        "agg": agg,
        "mixTotals": mix_totals,
        "audit": audit_rows,
        "nItems": n_items,
        "lambdas": dev["chosen"],
        "cv": cv,
        "clinc": {
            "v1Oos": clinc_v1["routing_split"]["pred"]["out_of_scope"],
            "v2Oos": clinc_v2["routing_split_v2"]["pred"]["general_knowledge_oos"],
            "goldOos": clinc_v1["by_subset"]["oos"]["luna"]["n"],
        },
        "deciderP50": [min(d["deciderP50s"] for d in datasets), max(d["deciderP50s"] for d in datasets)],
        "ledgerStart": ledger_start(),
        "planD": plan_sha[:8] + "\u2026" + plan_sha[-7:],
        "v1HashLabel": {
            "BBH": "BIG-Bench Hard",
        },
    }


def by_name(model: dict, name: str) -> dict:
    for ds in model["datasets"]:
        if ds["name"] == name:
            return ds
    raise SystemExit(name)


def agg_of(model: dict, key: str) -> dict:
    for row in model["agg"]:
        if row["key"] == key:
            return row
    raise SystemExit(key)


def lam_cell(model: dict, which: str) -> str:
    chosen = model["lambdas"]
    if which == "L80=L86":
        return js_fixed(chosen["L80"], 2) + " / \u221e"
    if which == "L86" or chosen.get(which) is None:
        return "\u221e"
    value = chosen[which]
    if float(value) == 1:
        return "1.0"
    return js_fixed(value, 2)


def check_formatter() -> None:
    node = shutil.which("node")
    if not node:
        return
    payload = json.dumps([[repr(x), d, text] for x, d, text in _FIXED])
    script = (
        "let bad=0; const pairs=JSON.parse(require('fs').readFileSync(0,'utf8'));"
        "for (const [repr,d,py] of pairs) { const got=Number(repr).toFixed(d);"
        " if (got!==py) { console.log(repr,d,py,got); bad++; } }"
        "if (bad) process.exit(1);"
    )
    ran = subprocess.run([node, "-e", script], input=payload, text=True, capture_output=True, check=False)
    if ran.returncode != 0:
        raise SystemExit("formatter disagrees with Number.toFixed:\n" + ran.stdout + ran.stderr)


def td(text: str, align: str, cls: str = "") -> str:
    klass = align if not cls else align + " " + cls
    return f'<td class="{klass}">{text}</td>'


def table(cols: list[str], rows: list[list[str]], align: list[str]) -> str:
    head = "".join(f'<th class="{a}">{escape(c)}</th>' for c, a in zip(cols, align))
    body = "".join("<tr>" + "".join(td(cell, a) for cell, a in zip(row, align)) + "</tr>" for row in rows)
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def selector() -> str:
    buttons = [
        ("goldL50", "Gold L50"),
        ("goldL80", "Gold L80 = L86"),
        ("judgeL50", "Judge L50"),
        ("judgeL86", "Judge L86"),
    ]
    inner = "".join(
        f'<button type="button" data-pt="{value}" aria-pressed="false">{label}</button>'
        for value, label in buttons
    )
    return f'<div class="seg" role="group" aria-label="Operating point">{inner}</div>'


def e(text: str) -> str:
    return escape(text, quote=False)


CSS = r"""
:root {
  --bg: #f4f0e6; --paper: #fffdf8; --text: #1c1915; --muted: #5c564c; --faint: #8a8378;
  --line: #e3dcd0; --line-strong: #1c1915; --shade: #efe8da; --accent: #9a3412;
  --accent-soft: #f8ece3; --on-accent: #fff; --warn: #92400e; --warn-bg: #fef3c7;
  --luna: #0f766e; --sonnet: #0369a1; --opus: #1c1915; --gold: #c2410c; --judge: #1d4ed8;
  --v12: #57534e; --ref: #b45309; --font: "Segoe UI", system-ui, sans-serif;
  --serif: Georgia, "Iowan Old Style", Palatino, "Palatino Linotype", serif;
  color-scheme: light;
}
:root[data-theme="dark"] {
  --bg: #141210; --paper: #1e1b17; --text: #f6f1e8; --muted: #c9c0b4; --faint: #9c9488;
  --line: #3a342c; --line-strong: #f6f1e8; --shade: #2a261f; --accent: #fdba74;
  --accent-soft: #3a2a20; --on-accent: #1c1915; --warn: #fcd34d; --warn-bg: #3b2f12;
  --luna: #5eead4; --sonnet: #7dd3fc; --opus: #f6f1e8; --gold: #fdba74; --judge: #93c5fd;
  --v12: #d6d3d1; --ref: #fbbf24; color-scheme: dark;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #141210; --paper: #1e1b17; --text: #f6f1e8; --muted: #c9c0b4; --faint: #9c9488;
    --line: #3a342c; --line-strong: #f6f1e8; --shade: #2a261f; --accent: #fdba74;
    --accent-soft: #3a2a20; --on-accent: #1c1915; --warn: #fcd34d; --warn-bg: #3b2f12;
    --luna: #5eead4; --sonnet: #7dd3fc; --opus: #f6f1e8; --gold: #fdba74; --judge: #93c5fd;
    --v12: #d6d3d1; --ref: #fbbf24; color-scheme: dark;
  }
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; background: var(--bg); color: var(--text); font-family: var(--font); line-height: 1.5; }
.skip { position: absolute; left: -999px; }
.skip:focus { left: 8px; top: 8px; background: var(--paper); padding: 6px 10px; z-index: 5; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 28px 20px 88px; }
header.page { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }
h1 { font-family: var(--serif); font-weight: 600; font-size: 2rem; line-height: 1.2; margin: 0 0 10px; }
h2 { font-family: var(--serif); font-weight: 600; font-size: 1.55rem; margin: 0 0 6px; }
h3 { font-size: 1.05rem; margin: 0 0 8px; }
.lede { font-size: 1.05rem; max-width: 78ch; }
.layout { display: grid; grid-template-columns: 210px minmax(0, 1fr); gap: 28px; align-items: start; margin-top: 22px; }
nav.toc { position: sticky; top: 12px; max-height: calc(100vh - 24px); overflow: auto; font-size: 13px; }
nav.toc a { display: block; color: var(--muted); text-decoration: none; padding: 3px 0; }
nav.toc a.d1 { padding-left: 12px; }
nav.toc a:hover, nav.toc a:focus { color: var(--text); }
section { margin: 8px 0 32px; scroll-margin-top: 12px; }
section section { margin: 16px 0; }
.caption { color: var(--muted); margin: 0 0 12px; }
.section-head { display: flex; flex-wrap: wrap; gap: 10px; justify-content: space-between; align-items: flex-end; }
p { max-width: 78ch; }
.callout { border-left: 3px solid var(--accent); background: var(--accent-soft); padding: 10px 14px; max-width: 78ch; }
.callout strong { display: block; }
blockquote { border-left: 3px solid var(--line-strong); margin: 12px 0; padding: 2px 14px; font-family: var(--serif); font-size: 1.15rem; max-width: 70ch; }
blockquote cite { display: block; margin-top: 6px; font-style: normal; font-family: var(--font); font-size: 13px; color: var(--muted); }
.theme { border: 1px solid var(--line-strong); background: var(--paper); color: var(--text); border-radius: 999px; padding: 6px 12px; cursor: pointer; font: inherit; }
.seg { display: inline-flex; flex-wrap: wrap; border: 1px solid var(--line-strong); border-radius: 999px; overflow: hidden; }
.seg button { border: 0; background: transparent; color: var(--text); padding: 6px 10px; font: inherit; font-size: 13px; cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--accent); color: var(--on-accent); }
.metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 12px 0; }
.metric { background: var(--paper); border: 1px solid var(--line); padding: 12px; }
.metric b { display: block; font-size: 1.35rem; font-variant-numeric: tabular-nums; }
.metric span, .metric small { display: block; color: var(--muted); }
.cards, .charts { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.card { border: 1px solid var(--line); background: var(--paper); padding: 12px 14px; }
.table-wrap { overflow-x: auto; margin: 10px 0 14px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { padding: 6px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
th.start, td.start { text-align: left; }
th.end, td.end { text-align: right; white-space: nowrap; }
th { font-size: 11px; color: var(--muted); font-weight: 650; }
td.poor { background: var(--warn-bg); color: var(--warn); font-weight: 700; }
.legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; color: var(--muted); margin: 8px 0; }
.swatch { width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-right: 5px; }
svg.chart { width: 100%; height: auto; display: block; }
.flow { display: flex; flex-direction: column; align-items: center; gap: 0; margin: 8px 0 14px; }
.flow .node, .runtime .node { border: 1.5px solid var(--line-strong); background: var(--paper); border-radius: 12px; padding: 8px 12px; width: min(100%, 520px); }
.flow .node b, .runtime .node b { display: block; }
.flow .node span, .runtime .node span { display: block; color: var(--muted); font-size: 13px; }
.flow .node.terminal { background: var(--shade); }
.flow .node.dashed { border-style: dashed; }
.flow .edge { color: var(--faint); font-size: 12px; text-align: center; padding: 5px 0; }
.flow .split, .flow .join { display: grid; gap: 14px; width: 100%; }
.flow .split { grid-template-columns: 1fr 1fr; }
.flow .join { grid-template-columns: 0.8fr 1.2fr; align-items: stretch; }
.flow .split .node, .flow .join .node { width: auto; }
.runtime { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: center; margin: 8px 0 14px; }
.runtime .node { width: auto; max-width: 260px; }
.models { display: flex; flex-wrap: wrap; gap: 8px; }
#top-link { position: fixed; right: 16px; bottom: 16px; background: var(--paper); color: var(--text); border: 1px solid var(--line-strong); border-radius: 999px; padding: 8px 12px; text-decoration: none; }
.sources { color: var(--muted); font-size: 13px; }
.sources li { margin: 4px 0; }
details summary { cursor: pointer; font-weight: 650; margin: 10px 0; }
details summary h3 { display: inline; }
@media (max-width: 860px) {
  .layout, .cards, .charts, .metrics, .flow .split, .flow .join { grid-template-columns: 1fr; }
  nav.toc { position: static; max-height: none; }
  h1 { font-size: 1.6rem; }
}
"""

def require(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(msg)


def hash_line(model: dict, field: str, bbh: str) -> str:
    parts = []
    for ds in model["datasets"]:
        name = bbh if ds["name"] == "BBH" else ds["name"]
        parts.append(name + " " + ds[field])
    return ", ".join(parts)


def node(title: str, detail: str, kind: str = "") -> str:
    klass = "node" if not kind else "node " + kind
    return f'<div class="{klass}"><b>{e(title)}</b><span>{e(detail)}</span></div>'


def edge(label: str, dashed: bool = False) -> str:
    klass = "edge dashed" if dashed else "edge"
    return f'<div class="{klass}">{e(label)}</div>'


def body(model: dict) -> str:
    bcb = by_name(model, "BigCodeBench")
    drop = by_name(model, "DROP")
    bbh = by_name(model, "BBH")
    mmlu = by_name(model, "MMLU-Pro")
    clinc = by_name(model, "CLINC150")
    squad = by_name(model, "SQuAD 2.0")
    arc = by_name(model, "ARC")
    bank = by_name(model, "Banking77")
    luna, sonnet, opus = agg_of(model, "luna"), agg_of(model, "sonnet"), agg_of(model, "opus")
    v1, v2 = agg_of(model, "v1"), agg_of(model, "v2")
    g50, g80 = agg_of(model, "gold.L50"), agg_of(model, "gold.L80")
    j50, j86 = agg_of(model, "judge.L50"), agg_of(model, "judge.L86")
    bcb_dev = next(a["n"] for a in model["audit"] if a["name"] == "BigCodeBench")
    chosen = model["lambdas"]
    cheap_less, dearer = [], []
    for ds in model["datasets"]:
        diff = ds["points"]["goldL50"]["s"]
        if diff[0] < 0 and diff[3] < 0:
            cheap_less.append(ds["name"])
        elif diff[0] > 0 and diff[3] > 0:
            dearer.append(ds["name"])
        require(ds["points"]["goldL50"]["o"][3] < 0, ds["name"] + " gold L50 is not cheaper than Opus")
    require(cheap_less == ["ARC", "CLINC150"], "gold L50 vs Sonnet cheap-and-lower set changed: " + str(cheap_less))
    require(len(dearer) == 7, "gold L50 vs Sonnet dearer set changed: " + str(dearer))
    bcb_s = bcb["points"]["goldL50"]["s"]
    require(bcb_s[0] == max(ds["points"]["goldL50"]["s"][0] for ds in model["datasets"]), "BigCodeBench is not the largest accuracy gap vs Sonnet")
    require(all(a["poor"] == (a["name"] in ("SQuAD 2.0", "IFEval", "BigCodeBench", "DROP")) for a in model["audit"]), "POOR flags changed")

    def gap(ds: dict, arm: str) -> str:
        return js_fixed((ds["arms"]["opus"]["pr"] - ds[arm]["pr"]) * 100, 1)

    def mag(point: dict, side: str, idx: int) -> str:
        return js_fixed(abs(point[side][idx]), 1)

    lam50 = "1.0" if float(chosen["L50"]) == 1 else js_fixed(chosen["L50"], 4)
    lam60, lam70, lam80 = js_fixed(chosen["L60"], 4), js_fixed(chosen["L70"], 4), js_fixed(chosen["L80"], 4)
    held_ratio = js_fixed(100 * g50["usd"] / opus["usd"], 1)
    gold_below = [model["cv"][f"gold.{name}"]["below"] for name in LAM]
    gold_stab = [model["cv"][f"gold.{name}"]["stability"] for name in LAM]
    judge_below = {name: model["cv"][f"judge.{name}"]["below"] for name in LAM}
    j_lo = min(judge_below, key=judge_below.get)
    j_hi = max(judge_below, key=judge_below.get)
    dec_lo, dec_hi = model["deciderP50"]
    v2_opus_pct = js_fixed(100 * v2["mix"][2] / model["nItems"], 0)

    def metric(value: str, label: str, detail: str) -> str:
        return f'<div class="metric"><b>{value}</b><span>{e(label)}</span><small>{e(detail)}</small></div>'

    evo_rows = []
    for key, dev_n, models, rule, source in (
        ("v1", "40", "Luna + Opus", "margin over 1 item", "ground truth"),
        ("v2", "150", "Luna + Opus", "margin max(1, 5% of category)", "ground truth"),
        ("gold.L50", "150", "Luna + Sonnet + Opus", "\u03bb = " + lam_cell(model, "L50"), "ground truth"),
        ("gold.L80", "150", "Luna + Sonnet + Opus", "\u03bb = " + js_fixed(chosen["L80"], 2), "ground truth"),
        ("judge.L50", "150", "Luna + Sonnet + Opus", "\u03bb = " + lam_cell(model, "L50"), "Decider judge"),
        ("judge.L86", "150", "Luna + Sonnet + Opus", "\u03bb = \u221e", "Decider judge"),
    ):
        row = agg_of(model, key)
        label = {"v1": "v1", "v2": "v2"}.get(key, row["name"].replace("v3 ", ""))
        evo_rows.append([
            label, dev_n, models, rule, source, pr(row["acc"]), usd(row["usd"]),
            num(row["oUp"]), num(row["oSaved"]) + "%", mix_pct(row["mix"], model["nItems"]),
        ])
    detail_rows = []
    for ds in model["datasets"]:
        detail_rows.append([
            ds["name"], pr(ds["arms"]["luna"]["pr"]), pr(ds["arms"]["sonnet"]["pr"]), pr(ds["arms"]["opus"]["pr"]),
            pr(ds["v1"]["pr"]), pr(ds["v2"]["pr"]), pr(ds["points"]["goldL50"]["pr"]), pr(ds["points"]["goldL80"]["pr"]),
            f'{ds["toOpus"][0]} / {ds["toOpus"][1]} / {ds["points"]["goldL50"]["mix"][2]} of {ds["n"]}',
        ])
    op_rows = []
    lam_for = {
        "luna": "", "sonnet": "", "opus": "", "v1": "", "v2": "",
        "gold.L50": lam_cell(model, "L50"), "gold.L60": lam_cell(model, "L60"),
        "gold.L70": lam_cell(model, "L70"), "gold.L80": lam_cell(model, "L80=L86"),
        "judge.L50": lam_cell(model, "L50"), "judge.L60": lam_cell(model, "L60"),
        "judge.L70": lam_cell(model, "L70"), "judge.L80": lam_cell(model, "L80"),
        "judge.L86": lam_cell(model, "L86"),
    }
    for row in model["agg"]:
        op_rows.append([
            row["name"], lam_for[row["key"]], pr(row["acc"]), usd(row["usd"]),
            num(row["oUp"]), num(row["oSaved"]) + "%", num(row["oLat"]) + "%",
            num(row["sUp"]), num(row["sSaved"]) + "%", mix_pct(row["mix"], model["nItems"]),
        ])
    pass_rows = []
    for ds in model["datasets"]:
        pass_rows.append([
            ds["name"], str(ds["n"]), pr(ds["arms"]["luna"]["pr"]), pr(ds["arms"]["sonnet"]["pr"]),
            pr(ds["arms"]["opus"]["pr"]), pr(ds["points"]["goldL50"]["pr"]), pr(ds["points"]["goldL80"]["pr"]),
            pr(ds["points"]["judgeL50"]["pr"]), pr(ds["points"]["judgeL86"]["pr"]),
        ])
    judge_body = []
    for a in model["audit"]:
        flag_cls = "start poor" if a["poor"] else "start"
        flag = "poor" if a["poor"] else "ok"
        judge_body.append(
            "<tr>"
            + td(e(a["name"]), "start")
            + td(js_fixed(a["aucC"], 2), "end")
            + td(js_fixed(a["auc5"], 2), "end")
            + td(js_fixed(a["point"] * 100, 0) + "%", "end")
            + td(js_fixed(a["opusA"], 2) + f' ({a["opusN"]})', "end")
            + td(js_fixed(a["sonnetA"], 2) + f' ({a["sonnetN"]})', "end")
            + td(flag, flag_cls)
            + "</tr>"
        )
    judge_html = (
        '<div class="table-wrap"><table><thead><tr>'
        + "".join(f'<th class="{a}">{e(c)}</th>' for c, a in zip(
            ["Dataset", "AUC correctness", "AUC mean of 5", "Pointwise agreement",
             "Luna vs Opus winner agreement (decisive n)", "Luna vs Sonnet winner agreement (decisive n)",
             "Judge quality"],
            ["start", "end", "end", "end", "end", "end", "start"]))
        + "</tr></thead><tbody>" + "".join(judge_body) + "</tbody></table></div>"
    )
    align9 = ["start", "end", "end", "end", "end", "end", "end", "end", "end"]
    g50p = {ds["name"]: ds["points"]["goldL50"] for ds in model["datasets"]}
    sq_mix = squad["points"]["goldL50"]["mix"]
    cl_mix = clinc["points"]["goldL50"]["mix"]
    arc_mix = arc["points"]["goldL50"]["mix"]
    drop_mix = drop["points"]["goldL50"]["mix"]
    bbh_mix = bbh["points"]["goldL50"]["mix"]
    bank_mix = bank["points"]["goldL50"]["mix"]
    bcb_mix = bcb["points"]["goldL50"]["mix"]
    cl80 = clinc["points"]["goldL80"]["mix"][2]
    bcb_p95 = bcb["arms"]["opus"]["p95"]
    poor_auc = [a for a in model["audit"] if a["name"] in ("SQuAD 2.0", "BigCodeBench", "DROP")]
    auc_lo = min(a["aucC"] for a in poor_auc)
    auc_hi = max(a["aucC"] for a in poor_auc)
    ife_auc = next(a["aucC"] for a in model["audit"] if a["name"] == "IFEval")
    parts: list[str] = []
    add = parts.append
    add('<div class="wrap" id="top">')
    add('<header class="page"><div>')
    add("<h1>COM322 Benchmark: Routed vs Sonnet and Routed vs Opus</h1>")
    add('<p class="lede">Router v3 sends each item to Luna, Sonnet or Opus by Decider category, using a cost-per-point rule (\u03bb) tuned on dev and frozen before one held-out run. This page shows its difference against always-Sonnet and always-Opus on nine datasets, and how v1 and v2 led to it. Whether a few points are worth the saving is for the reader to decide.</p>')
    add("</div>")
    add('<button type="button" class="theme" id="theme">Dark</button>')
    add("</header>")
    add('<div class="layout"><nav class="toc" aria-label="Contents">')
    for label, sid, depth in (
        ("Router architecture", "architecture", 0),
        ("Offline tuning pipeline", "arch-offline", 1),
        ("Runtime path", "arch-runtime", 1),
        ("Components and why each is there", "arch-components", 1),
        ("How we got to v3: v1 and v2", "evolution", 0),
        ("Router v3: operating points", "router-v3", 0),
        ("Points given up vs money saved", "tradeoff", 0),
        ("Routed vs Sonnet", "vs-sonnet", 0),
        ("Routed vs Opus", "vs-opus", 0),
        ("Accuracy", "accuracy", 0),
        ("Cost", "cost", 0),
        ("Latency", "latency", 0),
        ("Pass rates", "pass-rates", 0),
        ("Routing split", "routing", 0),
        ("Aggregates", "aggregates", 0),
        ("Judge audit", "judge", 0),
        ("Caveats", "caveats", 0),
        ("Reproducibility", "repro", 0),
    ):
        klass = ' class="d1"' if depth else ""
        add(f"<a{klass} href=\"#{sid}\">{e(label)}</a>")
    add('</nav><main id="content">')

    add('<section id="architecture"><h2>Router architecture</h2>')
    add('<p class="caption">How router v3 is built, tuned and used. v1 and v2 were earlier steps towards it; see the next section.</p>')
    add("<p>The router is eval-driven. For every request it picks exactly one model and returns that model's answer: there is no cascade, no retry and no escalation to a stronger model after a weak answer. All tuning happens offline on a dev set. The result is frozen into a routing table, used as-is at runtime, and re-tuned only when prices or the models change.</p>")
    add('<div class="callout"><strong>Why this matters</strong> Always picking the most powerful model is a habit from flat-rate desktop plans, where a stronger model costs nothing extra. When every token is billed, cost and accuracy trade against each other. The hard part is tuning the router automatically, so that the tradeoff it makes is the one the reader chose.</div>')
    add("<blockquote><p>I know that accuracy is worse, but I can give in a few points if I save a lot on the cost.</p><cite>Luca Bianchi, COM322</cite></blockquote>")

    add('<section id="arch-offline"><h3>Offline tuning pipeline</h3>')
    add('<p class="caption">Runs on the dev set only. Held-out data is touched once, at the end, after the router is frozen.</p>')
    add('<div class="flow">')
    add(node("Dev set", "150 items per dataset, disjoint from held-out", "terminal"))
    add('<div class="split"><div>')
    add(edge("answers"))
    add(node("Answer with every candidate model", "Luna (gpt-6-luna, effort none) \u00b7 Sonnet 5.5 medium \u00b7 Opus 5.5 medium, on Bedrock"))
    add(edge("quality signal"))
    add(node("Ground-truth grader", "exact answers, unit tests, instruction checks, where they exist"))
    add("</div><div>")
    add(edge("prompts"))
    add(node("Decider categorisation", "category criteria derived from dev items only"))
    add(edge("quality signal", dashed=True))
    add(node("Decider as judge", "correctness, completeness, relevancy, recall, hallucination + Luna-vs-Opus and Luna-vs-Sonnet verdicts with a margin", "dashed"))
    add("</div></div>")
    add(edge("categories and both quality signals"))
    add(node("Per-category quality gain and cost", "accuracy points and USD per 1,000 answers, per model, against Luna"))
    add('<div class="join"><div>')
    add(edge("set up front"))
    add(node("\u03bb, set up front", "USD per 1,000 answers that one accuracy point is worth"))
    add("</div><div>")
    add(edge("with the gain"))
    add(node("Cost-per-point rule", "cheapest model unless a pricier one adds enough points at \u03bb", "decision"))
    add("</div></div>")
    add(edge("one model per category"))
    add(node("Frozen router", "routing table as JSON, sha256-hashed, committed"))
    add(edge(""))
    add(node("Held-out evaluation, once", "300 items per dataset, never used for tuning", "terminal"))
    add("</div>")
    add("<p><strong>How to read this.</strong> Read top to bottom. The two quality sources are alternatives: the solid path uses the dataset's own ground truth (the \"gold\" routers), the dashed path uses the Decider as the only judge (the \"judge-only\" routers). Every box above the frozen router sees dev items only; the held-out set enters only at the last step.</p>")
    add(f"<p><strong>Comment.</strong> The pipeline is a one-off tuning job, not something that runs per request. Its only paid step is answering the dev items with each candidate model; grading, categorisation and the rule are local or arithmetic. v3 reused dev and held-out answers already paid for in earlier runs and ran the {JUDGE_CALLS:,} Decider judge calls locally on the Mac, so it added $0 in new spend.</p>")
    add("</section>")

    add('<section id="arch-runtime"><h3>Runtime path</h3>')
    add('<p class="caption">What happens to one request once the router is frozen.</p>')
    add('<div class="runtime">')
    add(node("Request", "one item", "terminal"))
    add('<span class="edge">\u2192</span>')
    add(node("Decider assigns a category", "local 2B model (StrandsAgents/strands-decider-2B) on a Mac"))
    add('<span class="edge">category \u2192</span>')
    add(node("Lookup in frozen routing table", "category \u2192 model, at the chosen \u03bb", "decision"))
    add("</div><div class=\"runtime models\">")
    add(node("Luna", "cheapest"))
    add(node("Sonnet", "middle"))
    add(node("Opus", "strongest"))
    add('<span class="edge">\u2192</span>')
    add(node("Answer", "the chosen model's answer only", "terminal"))
    add("</div>")
    add("<p><strong>How to read this.</strong> Each request takes exactly one path from left to right. Changing \u03bb swaps the routing table, not the path.</p>")
    add(f"<p><strong>Comment.</strong> At runtime the only extra work is one Decider call and one table lookup. The Decider's own time (median {js_fixed(dec_lo, 1)} to {js_fixed(dec_hi, 1)} s per item on the Mac) is not included in the routed latency reported on this page, so routed latency here is the chosen model's latency only.</p>")
    add("</section>")

    add('<section id="arch-components"><h3>Components and why each one is there</h3><div class="cards">')
    add('<div class="card"><h3>1. Dev / held-out split and pre-registration</h3>')
    add(f"<p><strong>What it does.</strong> Each dataset is split into a dev set (150 items) and a held-out set (300 items; {bcb['n']} scorable on BigCodeBench) with no overlap. The plan, the judge rubric and the \u03bb selection rule are committed before any result they affect is read (ROUTER-V3.md; rubric in 24a80c8). Held-out is run once.</p>")
    add("<p><strong>Why it is in the architecture.</strong> A router tuned on the items it is reported on would look better than it is on new traffic. Committing the rule first prevents adjusting it after seeing the outcome, so the held-out numbers are an honest estimate.</p></div>")
    add('<div class="card"><h3>2. Candidate model pool</h3>')
    add("<p><strong>What it does.</strong> Supplies the models the router can choose from: Luna (GPT-6 Luna, effort none), the cheapest; Sonnet 5.5 medium, the middle; Opus 5.5 medium, the strongest; all on Bedrock us-east-1.</p>")
    add(f"<p><strong>Why it is in the architecture.</strong> A router can only trade cost for accuracy if the pool spans price points. On the held-out set the always-one-model costs are {usd(luna['usd'])} (Luna), {usd(sonnet['usd'])} (Sonnet) and {usd(opus['usd'])} (Opus) for all {model['nItems']:,} items. The middle tier matters where Sonnet is close to Opus for less money, for example DROP ({pr(drop['arms']['sonnet']['pr'])} vs {pr(drop['arms']['opus']['pr'])}) and BIG-Bench Hard ({pr(bbh['arms']['sonnet']['pr'])} vs {pr(bbh['arms']['opus']['pr'])}). v1 and v2 had no middle tier.</p></div>")
    add('<div class="card"><h3>3. Quality signal</h3>')
    add("<p><strong>What it does.</strong> Says how good each dev answer is. The primary routers use ground truth (exact answers or unit tests exist for all nine datasets). The judge-only routers use the Decider: five 5-level scores (correctness, completeness, relevancy, recall, hallucination-free) and Luna-vs-Opus and Luna-vs-Sonnet verdicts with a margin, order randomised per item; the judge never sees gold.</p>")
    add("<p><strong>Why it is in the architecture.</strong> Ground truth is objective, so it overrides the judge when it exists. The judge shows what the method does with no ground truth at all, automatically and for free. It is audited against ground truth and a dataset is flagged poor if AUC(correctness) is below 0.65, or winner agreement is below 60% on at least 10 decisive pairs.</p></div>")
    add('<div class="card"><h3>4. Decider categoriser</h3>')
    add("<p><strong>What it does.</strong> A small local model (StrandsAgents/strands-decider-2B, running on a Mac) puts each item into one category. Criteria were derived from dev items only in v2 (using each dev item's outcome and, on CLINC150, a tight out-of-scope definition); v3 reuses those categories and labels unchanged.</p>")
    add("<p><strong>Why it is in the architecture.</strong> It is cheap, local, fast and gives consistent labels. Categories are the unit of routing: each decision reads as \"this kind of item goes to this model\", which is easy to explain, and pooling items per category gives each decision enough dev evidence to stay stable with small dev sets.</p></div>")
    add('<div class="card"><h3>5. Cost-per-point rule (\u03bb)</h3>')
    add("<p><strong>What it does.</strong> Per category, it measures each model's quality gain over Luna (\u0394q, accuracy points) and extra cost over Luna (\u0394c, USD per item) on dev, and picks the model that maximises \u0394q \u2212 1,000 \u00d7 \u0394c / \u03bb. Luna scores 0, so a pricier model is chosen only if it buys points at no more than \u03bb per point. Ties go to the cheaper model; categories with fewer than 5 dev items use the dataset-level choice; a label outside the policy goes to Opus.</p>")
    add("<p><strong>Why it is in the architecture.</strong> It makes the tradeoff explicit and chosen by the reader. Sweeping \u03bb traces the cost/accuracy curve. The v1 and v2 margin rule only asked \"is Opus better?\"; \u03bb asks \"is it better by enough to pay for?\".</p></div>")
    add('<div class="card"><h3>6. Freezing and hashing</h3>')
    add("<p><strong>What it does.</strong> Writes each dataset's routers (every \u03bb, both quality sources) to demo/data/frozen_router.&lt;ds&gt;.router_v3.json, records its sha256 and commits it before any held-out label or answer is read by the v3 code (42b2f8f). Each file records heldout_used false.</p>")
    add("<p><strong>Why it is in the architecture.</strong> Reproducibility: anyone can check that the router reported is the router that was frozen (hashes in Reproducibility). It also rules out silent re-tuning between runs.</p></div>")
    add('<div class="card"><h3>7. Paired statistics</h3>')
    add("<p><strong>What it does.</strong> Every arm answers the same held-out items, so differences are computed item by item. Pass rates get Wilson 95% CIs; per-dataset differences in accuracy, cost and latency get paired-bootstrap 95% CIs from 2,000 resamples.</p>")
    add("<p><strong>Why it is in the architecture.</strong> With 300 items, a few points can be noise. Pairing removes item-difficulty variance, and reporting differences with intervals, rather than wins and losses, lets the reader judge which gaps are real.</p></div>")
    add("</div></section></section>")

    add('<section id="evolution"><h2>How we got to v3: v1 and v2</h2>')
    add(f'<p class="caption">v1 and v2 were preparatory steps. Each one exposed a problem that the next version addresses. All rows are on the same {model["nItems"]:,} held-out items.</p>')
    add("<ul>")
    add(f"<li>Router v1: Luna or Opus, 40 dev items, a category goes to Opus if Opus beats Luna on dev by more than 1 item. Large saving ({num(v1['oSaved'])}% less than Opus) but {num(v1['oUp'])} points below Opus. With so few dev items, real Opus advantages were missed: MMLU-Pro and BIG-Bench Hard were {gap(mmlu, 'v1')} and {gap(bbh, 'v1')} points below Opus, and on CLINC150 {model['clinc']['v1Oos']} items were labelled out-of-scope against {model['clinc']['goldOos']} in the gold set.</li>")
    add(f"<li>Router v2: 150 dev items, a category goes to Opus if Opus beats Luna by more than max(1, 5% of the category). Only {num(v2['oUp'])} points below Opus, but {v2_opus_pct}% of items went to Opus and the saving fell to {num(v2['oSaved'])}%. The rule asked \"is Opus better?\", not \"is it worth the price?\", and with more evidence Opus was better almost everywhere.</li>")
    add("<li>Router v3: adds Sonnet as a middle option and replaces the margin with the \u03bb cost-per-point rule, so the tradeoff becomes a dial the reader sets in advance.</li>")
    add("</ul>")
    add(table(
        ["Router", "Dev items", "Models", "Rule", "Quality source", "Mean accuracy", "Answer cost", "Points below Opus", "Cost saved vs Opus", "Mix L / S / O (%)"],
        evo_rows, ["start", "end", "start", "start", "start", "end", "end", "end", "end", "end"]))
    add('<div class="legend"><span><i class="swatch" style="background:var(--gold)"></i>v3, gold quality (\u03bb curve L50 to L80)</span><span><i class="swatch" style="background:var(--judge)"></i>v3, Decider judge only (J50 to J86)</span><span><i class="swatch" style="background:var(--v12)"></i>Router v1 and v2</span><span><i class="swatch" style="background:var(--ref)"></i>Always-Sonnet</span></div>')
    add('<div id="journey"></div>')
    add(f"<p><strong>How to read this.</strong> Further right is cheaper than always-Opus; higher is closer to Opus accuracy. Each dot is one frozen router over all nine datasets (mean accuracy, summed cost). The solid line joins the v3 gold operating points; the dashed line joins the v3 judge-only points. Always-Luna ({num(luna['oUp'])} points below, {num(luna['oSaved'])}% saved) is off the chart.</p>")
    add(f"<p><strong>Comment.</strong> At a similar saving, the v3 gold points sit closer to Opus than v1 or v2: L50 is {num(g50['oUp'])} points below for {num(g50['oSaved'])}% less (v1: {num(v1['oUp'])} for {num(v1['oSaved'])}%), L80 is {num(g80['oUp'])} below for {num(g80['oSaved'])}% less (v2: {num(v2['oUp'])} for {num(v2['oSaved'])}%). Much of that comes from the middle tier: v3 sends a third of the items to Sonnet at L50. These are averages and have not been significance-tested. The judge-only routers are cheaper but further from Opus, mostly because of the datasets where the judge is poor (see Judge audit).</p>")
    add('<details id="evolution-detail"><summary><h3>Per dataset: v1, v2 and v3 pass rates</h3></summary>')
    add(table(
        ["Dataset", "Luna", "Sonnet", "Opus", "v1", "v2", "v3 gold L50", "v3 gold L80", "To Opus v1 / v2 / v3 L50"],
        detail_rows, align9))
    add(f"<p><strong>Comment.</strong> v2 fixed MMLU-Pro ({pr(mmlu['v1']['pr'])} to {pr(mmlu['v2']['pr'])}) and BIG-Bench Hard ({pr(bbh['v1']['pr'])} to {pr(bbh['v2']['pr'])}) with more dev data. CLINC150 moved the other way in v2 ({pr(clinc['v1']['pr'])} to {pr(clinc['v2']['pr'])}): the tighter out-of-scope definition cut items sent to Opus from {model['clinc']['v1Oos']} to {clinc['toOpus'][1]}, and Luna is {js_fixed((clinc['arms']['opus']['pr'] - clinc['arms']['luna']['pr']) * 100, 0)} points behind Opus there. v3 gold L50 routes CLINC150 much like v2 ({cl_mix[2]} items to Opus, {cl_mix[0]} to Luna, {cl_mix[1]} to Sonnet); at L80 it sends {cl80} of {clinc['n']} to Opus and matches Opus. Full v1 and v2 per-dataset tables with CIs are in <a href=\"../../BENCHMARK.md\">BENCHMARK.md</a>.</p>")
    add("</details></section>")

    add('<section id="router-v3"><h2>Router v3: operating points</h2>')
    add('<p class="caption">Pre-registered in ROUTER-V3.md, judge rubric frozen before any score (24a80c8), routers frozen per \u03bb before any held-out read (42b2f8f), held-out run once from cached answers (ffe39d7), $0 new spend.</p>')
    add('<div class="metrics">')
    add(metric(num(g50["oUp"]) + " pts", "below Opus, gold L50", pr(g50["acc"]) + " vs " + pr(opus["acc"]) + " mean accuracy"))
    add(metric(num(g50["oSaved"]) + "%", "cheaper than Opus, gold L50", usd(g50["usd"]) + " vs " + usd(opus["usd"])))
    add(metric(num(g80["oUp"]) + " pts", "below Opus, gold L80 = L86", pr(g80["acc"]) + " mean accuracy"))
    add(metric(num(g80["oSaved"]) + "%", "cheaper than Opus, gold L80 = L86", usd(g80["usd"])))
    add("</div>")
    add(f"<p><strong>What \u03bb and the L-labels mean.</strong> \u03bb is the price of one accuracy point, in USD per 1,000 answers. As defined in ROUTER-V3.md, the label Lxx is the smallest \u03bb on the pre-registered grid (61 geometric values from 0.001 to 1,000, plus \u03bb = \u221e) whose pooled dev answer cost, gold source, over the nine datasets reaches xx% of always-Opus dev cost. The frozen values (v3_dev.json) are L50 = {lam50}, L60 = {lam60}, L70 = {lam70}, L80 = {lam80}. L86 is stored as null: no point on the gold dev curve, including \u03bb = \u221e, reaches 86% of Opus cost, so gold L86 is the same policy as gold L80 on every dataset, and judge L86 runs at \u03bb = \u221e. 50% and 86% were picked to mirror the v1 and v2 held-out cost ratios (50% and 86% of Opus). The judge-only routers use the same five \u03bb values. The labels are dev targets, not held-out cost: gold L50 costs {held_ratio}% of Opus on held-out.</p>")
    add(table(
        ["Operating point", "\u03bb", "Mean accuracy", "Answer cost", "Points given up vs Opus", "Cost saved vs Opus", "Median latency saved vs Opus", "Points given up vs Sonnet", "Cost saved vs Sonnet", "Mix L / S / O (%)"],
        op_rows, ["start", "end", "end", "end", "end", "end", "end", "end", "end", "end"]))
    add("<p><strong>How to read this.</strong> Positive \"given up\" means routed is less accurate; positive \"saved\" means cheaper or faster; negative values are the opposite. Accuracy is the equal-weight mean of the nine pass rates; cost is the summed held-out answer cost over " + f"{model['nItems']:,}" + " items; median latency saved is the mean of the nine per-dataset changes. The result files store per-dataset CIs, not a pooled bootstrap, so this table has no CI.</p>")
    add(f"<p><strong>Comment.</strong> Going down the gold rows, \u03bb rises and the router buys accuracy with money: from {num(g50['oUp'])} points below Opus for {num(g50['oSaved'])}% less, to {num(g80['oUp'])} below for {num(g80['oSaved'])}% less. Against Sonnet, every gold point is more accurate ({js_fixed(abs(g50['sUp']), 1)} to {js_fixed(abs(g80['sUp']), 1)} points) and costs more ({js_fixed(abs(g50['sSaved']), 1)}% to {js_fixed(abs(g80['sSaved']), 1)}%). The judge-only rows reach lower costs, down to about Sonnet's price at L50, but give up more accuracy. The sections below show one operating point at a time; use the selector to switch.</p>")
    add("</section>")

    add('<section id="tradeoff"><div class="section-head"><div><h2>Points given up vs money saved</h2>')
    add('<p class="caption">One dot per dataset for the selected v3 operating point. Whiskers are paired-bootstrap 95% CIs. The shaded quadrant is where accuracy is given up and money is saved.</p></div>')
    add(selector() + "</div>")
    add('<div class="charts"><section id="tradeoff-sonnet"><h3>Routed vs Sonnet</h3><div id="scatter-s"></div></section>')
    add('<section id="tradeoff-opus"><h3>Routed vs Opus</h3><div id="scatter-o"></div></section></div>')
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>. Left of the vertical axis is cheaper than the baseline; below the horizontal axis is less accurate. Dots in the shaded quadrant trade points for money; dots above the axis and to the right buy accuracy at extra cost.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> Against Opus every dataset is cheaper. The largest savings are ARC ({mag(g50p['ARC'], 'o', 3)}% for {mag(g50p['ARC'], 'o', 0)} points), CLINC150 ({mag(g50p['CLINC150'], 'o', 3)}% for {mag(g50p['CLINC150'], 'o', 0)}), IFEval ({mag(g50p['IFEval'], 'o', 3)}% for {mag(g50p['IFEval'], 'o', 0)}) and DROP ({mag(g50p['DROP'], 'o', 3)}% for {mag(g50p['DROP'], 'o', 0)}). SQuAD 2.0 saves only {mag(g50p['SQuAD 2.0'], 'o', 3)}% because {sq_mix[2]} of {squad['n']} items stay on Opus. Against Sonnet, ARC and CLINC150 are cheaper and less accurate; the other seven are more accurate and cost more, BigCodeBench most of all ({sg(bcb_s[0])} points, {pct(bcb_s[3])} cost).</p>")
    add("</section>")

    add('<section id="vs-sonnet"><div class="section-head"><div><h2>Routed vs Sonnet</h2>')
    add('<p class="caption">Routed minus always-Sonnet on the same items. USD saved per 1,000 answers = (Sonnet cost \u2212 routed cost) / n \u00d7 1,000; negative is extra spend. The exchange rate is n/a unless routed is both less accurate and cheaper.</p></div>')
    add(selector() + "</div><div id=\"diff-s\"></div>")
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>. Mix is how many held-out items went to Luna, Sonnet and Opus. A CI that crosses zero means the accuracy difference is not distinguishable from noise on 300 items.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> Routed is more accurate than Sonnet on seven datasets, with CIs above zero on SQuAD 2.0, BigCodeBench, MMLU-Pro and Banking77. On DROP and BBH it is within 2 points of Sonnet while sending most items to Sonnet itself ({drop_mix[1]} and {bbh_mix[1]}). ARC is the clearest saving: {mag(g50p['ARC'], 's', 3)}% cheaper for {mag(g50p['ARC'], 's', 0)} points, because {arc_mix[0]} of {arc['n']} items go to Luna.</p>")
    add("</section>")

    add('<section id="vs-opus"><div class="section-head"><div><h2>Routed vs Opus</h2>')
    add('<p class="caption">Routed minus always-Opus on the same items. USD saved per 1,000 answers = (Opus cost \u2212 routed cost) / n \u00d7 1,000.</p></div>')
    add(selector() + "</div><div id=\"diff-o\"></div>")
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>. Negative \u0394pp is accuracy given up; negative cost \u0394% is money saved; the last column is percent of cost saved per point given up.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> The best exchanges are BBH ({mag(g50p['BBH'], 'o', 3)}% saved for {mag(g50p['BBH'], 'o', 0)} points) and ARC ({mag(g50p['ARC'], 'o', 3)}% saved for {mag(g50p['ARC'], 'o', 0)} points); DROP saves {mag(g50p['DROP'], 'o', 3)}% with no measured accuracy change, so its exchange rate is n/a. The largest gaps are CLINC150 ({mag(g50p['CLINC150'], 'o', 0)} points, where {cl_mix[0]} items go to Luna) and BigCodeBench ({mag(g50p['BigCodeBench'], 'o', 0)} points). Switching to gold L80 = L86 closes CLINC150 and BigCodeBench to {num(clinc['points']['goldL80']['o'][0])} and {num(bcb['points']['goldL80']['o'][0])} points, at much smaller savings ({mag(clinc['points']['goldL80'], 'o', 3)}% and {mag(bcb['points']['goldL80'], 'o', 3)}%).</p>")
    add("</section>")

    add('<section id="accuracy"><div class="section-head"><div><h2>Accuracy</h2>')
    add('<p class="caption">Paired-bootstrap 95% CI on routed minus the baseline, in percentage points. Negative is points given up. Pass rates carry Wilson 95% intervals.</p></div>')
    add(selector() + "</div><div class=\"charts\">")
    add('<section id="accuracy-sonnet"><h3>Routed vs Sonnet</h3><div id="ci-acc-s"></div></section>')
    add('<section id="accuracy-opus"><h3>Routed vs Opus</h3><div id="ci-acc-o"></div></section></div>')
    add('<div id="acc-table"></div>')
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>. Bars are the point estimate; whiskers are the 95% CI. A whisker that crosses zero means no clear difference on these items.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> Against Opus, DROP and Banking77 have CIs that include zero, and SQuAD 2.0 and BBH are within {mag(g50p['SQuAD 2.0'], 'o', 0)} points. CLINC150 and BigCodeBench are the clearest gaps. The judge-only selections show the judge's failure mode: at judge L50 BigCodeBench goes entirely to Luna and is {js_fixed(abs(bcb['points']['judgeL50']['o'][0]), 1)} points below Opus, and SQuAD 2.0 goes entirely to Sonnet and is {js_fixed(abs(squad['points']['judgeL50']['o'][0]), 1)} below.</p>")
    add("</section>")

    add('<section id="cost"><div class="section-head"><div><h2>Cost</h2>')
    add('<p class="caption">Held-out answer cost only (summed over the n items of each dataset), not dev spend. A negative \u0394% is money saved.</p></div>')
    add(selector() + "</div><div class=\"charts\">")
    add('<section id="cost-sonnet"><h3>Routed vs Sonnet</h3><div id="ci-cost-s"></div></section>')
    add('<section id="cost-opus"><h3>Routed vs Opus</h3><div id="ci-cost-o"></div></section></div>')
    add('<div id="cost-table"></div>')
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>. Cost follows the routing mix: Opus answers cost many times more than Luna answers, with Sonnet in between.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> ARC saves {mag(g50p['ARC'], 'o', 3)}% against Opus because {arc_mix[0]} of {arc['n']} items go to Luna. DROP and BBH save {mag(g50p['DROP'], 'o', 3)}% and {mag(g50p['BBH'], 'o', 3)}% mainly by using Sonnet ({drop_mix[1]} and {bbh_mix[1]} items) rather than Luna. SQuAD 2.0 and BigCodeBench save least ({mag(g50p['SQuAD 2.0'], 'o', 3)}% and {mag(g50p['BigCodeBench'], 'o', 3)}%), because on dev Opus's gain over the cheaper models was worth more than \u03bb = {lam50} per point in most of their categories.</p>")
    add("</section>")

    add('<section id="latency"><div class="section-head"><div><h2>Latency</h2>')
    add('<p class="caption">Median (p50) latency change with paired-bootstrap 95% CI; p95 in the table. Negative is time saved. The Decider\'s own time is not included.</p></div>')
    add(selector() + "</div><div class=\"charts\">")
    add('<section id="latency-sonnet"><h3>Routed vs Sonnet</h3><div id="ci-lat-s"></div></section>')
    add('<section id="latency-opus"><h3>Routed vs Opus</h3><div id="ci-lat-o"></div></section></div>')
    add('<div id="lat-table"></div>')
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>. Latency is the chosen model\'s response time per item.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> Latency follows the mix. Datasets with many Luna or Sonnet items are much faster than Opus (ARC {mag(g50p['ARC'], 'o', 6)}%, IFEval {mag(g50p['IFEval'], 'o', 6)}%, CLINC150 {mag(g50p['CLINC150'], 'o', 6)}% lower median). SQuAD 2.0 is unchanged because it stays on Opus. The large p95 saving on BigCodeBench ({mag(g50p['BigCodeBench'], 'o', 9)}%) reflects a long Opus tail: {sec(bcb_p95)} at p95 for always-Opus.</p>")
    add("</section>")

    add('<section id="pass-rates"><div class="section-head"><h2>Pass rates</h2>' + selector() + "</div>")
    add('<div id="pass-chart"></div>')
    add(table(
        ["Dataset", "n", "Luna", "Sonnet", "Opus", "v3 gold L50", "v3 gold L80 = L86", "v3 judge L50", "v3 judge L86"],
        pass_rows, align9))
    add("<p><strong>How to read this.</strong> The chart shows the three always-one-model arms and the selected v3 point; the table lists all four v3 points. The space between Luna and Opus is what routing can recover.</p>")
    add(f"<p><strong>Comment.</strong> ARC is at the ceiling (Luna {pr(arc['arms']['luna']['pr'])}, Opus {pr(arc['arms']['opus']['pr'])}), so the gold routers keep it almost entirely on Luna. BigCodeBench and DROP show the opposite gap (Luna {pr(bcb['arms']['luna']['pr'])} and {pr(drop['arms']['luna']['pr'])}, Opus {pr(bcb['arms']['opus']['pr'])} and {pr(drop['arms']['opus']['pr'])}). On DROP, Sonnet ({pr(drop['arms']['sonnet']['pr'])}) is almost level with Opus, so v3 can close that gap at Sonnet's price; on BigCodeBench Sonnet is {js_fixed((bcb['arms']['opus']['pr'] - bcb['arms']['sonnet']['pr']) * 100, 0)} points behind Opus, so v3 pays for Opus.</p>")
    add("</section>")

    add('<section id="routing"><div class="section-head"><h2>Routing split</h2>' + selector() + "</div>")
    add('<div id="route-chart"></div><div id="route-table"></div>')
    add('<p><strong>How to read this.</strong> Showing <span class="pt-long"></span>: how many held-out items the frozen router sent to each model, by dataset.</p>')
    add(f"<p><strong>Comment (gold L50).</strong> Each dataset gets a different mix: ARC is mostly Luna ({arc_mix[0]}), DROP, BBH and Banking77 are mostly Sonnet ({drop_mix[1]}, {bbh_mix[1]}, {bank_mix[1]}), SQuAD 2.0 and BigCodeBench are mostly Opus ({sq_mix[2]}, {bcb_mix[2]}), and CLINC150 splits between Luna ({cl_mix[0]}) and Opus ({cl_mix[2]}). The judge-only routers send almost nothing to Luna at L80 and L86, and at L50 send all of BigCodeBench to Luna.</p>")
    add("</section>")

    add('<section id="aggregates"><h2>Aggregates</h2>')
    add(f'<p class="caption">All nine datasets, {model["nItems"]:,} held-out items. Item counts per model, summed from the nine result.v3 files; v1 and v2 counts from their earlier results.</p>')
    add('<div id="agg-chart"></div>')
    add("<p><strong>How to read this.</strong> Each bar is one router over all " + f"{model['nItems']:,}" + " held-out items; segments are the number of items answered by each model. The cost and accuracy of each bar are in the operating-point table above.</p>")
    add(f"<p><strong>Comment.</strong> v1 and v2 could only split between Luna and Opus, and v2 sent {v2['mix'][2]:,} items to Opus. v3 gold L50 sends {g50['mix'][1]:,} items to Sonnet and {g50['mix'][2]:,} to Opus; as \u03bb rises to L80 the Opus share grows to {g80['mix'][2]:,}. The judge-only routers lean on Sonnet ({j86['mix'][1]:,} to {j50['mix'][1]:,} items), which is why they cost less but give up more points.</p>")
    add("</section>")

    add('<section id="judge"><h2>Judge audit</h2>')
    add(f'<p class="caption">Dev answers only (150 items per dataset, {bcb_dev} on BigCodeBench), from judge_audit_v3.json. Poor = AUC(correctness) below 0.65, or winner agreement below 60% on at least 10 decisive pairs.</p>')
    add(judge_html)
    add("<p><strong>How to read this.</strong> AUC measures how well the Decider's score separates right answers from wrong ones: 0.5 is chance, 1.0 is perfect. Winner agreement is how often its pairwise verdict matches ground truth on pairs where ground truth separates the two models (count in brackets).</p>")
    add(f"<p><strong>Comment.</strong> The judge is near chance on SQuAD 2.0, BigCodeBench and DROP (AUC {js_fixed(auc_lo, 2)} to {js_fixed(auc_hi, 2)}) and weak on IFEval ({js_fixed(ife_auc, 2)}). These tasks are hard for a 2B judge reading text: SQuAD needs an exact extracted span or a correct \"no answer\", DROP needs numeric reasoning over a passage, IFEval needs strict checks such as word counts or formats, and BigCodeBench needs the code to be run against tests. On held-out, SQuAD 2.0 and BigCodeBench are lower for the judge-only router at every frozen \u03bb; IFEval and DROP are not. Where the judge is poor, ground truth should be the quality source.</p>")
    add("</section>")

    add('<section id="caveats"><h2>Caveats</h2><ul>')
    add("<li>v3 compared with v1 and v2 is not significance-tested: the nine-dataset figures are means and sums, and the result files store paired CIs per dataset only, not a pooled bootstrap.</li>")
    add(f"<li>Dev cross-validation (5-fold \u00d7 10, stratified by category) puts gold accuracy {js_fixed(min(gold_below), 1)} to {js_fixed(max(gold_below), 1)} points below in-sample ({js_fixed(min(gold_below), 3)} pp at L86 to {js_fixed(max(gold_below), 3)} pp at L50); per-category choices match the full-dev choice {js_fixed(min(gold_stab) * 100, 0)}% to {js_fixed(max(gold_stab) * 100, 0)}% of the time. On the judge source, in-sample minus CV runs from {sg(judge_below[j_lo], 3)} pp ({j_lo}) to {sg(judge_below[j_hi], 3)} pp ({j_hi}).</li>")
    add("<li>The held-out items, their v2 labels and the always-arm held-out results were already seen when v2 was reported. v3 was not tuned on them: the \u03bb grid and selection rule were fixed before the held-out read, and each frozen file records heldout_used false.</li>")
    add("<li>L50 to L86 are dev cost targets; held-out cost ratios differ. Gold L80 and L86 are the same policy; judge L80 and L86 are not.</li>")
    add(f"<li>The Decider's own time (median {js_fixed(dec_lo, 1)} to {js_fixed(dec_hi, 1)} s per item on the Mac) is not included in routed latency.</li>")
    add(f"<li>BigCodeBench n = {bcb['n']} of 300: three canonical solutions fail offline and are masked in every arm. HotpotQA was stopped at dev (projected ${js_fixed(HOTPOT_USD, 2)}, above the ${HOTPOT_CAP} cap). GPQA was skipped because the dataset is gated.</li>")
    add("<li>Model cells: Luna = GPT-6 Luna, effort none; Sonnet = Sonnet 5.5 medium; Opus = Opus 5.5 medium, on Bedrock us-east-1. Tables use held-out answer cost, not criteria or dev spend.</li>")
    add(f"<li>Ledger: about ${js_fixed(model['ledgerStart'], 2)} before router v2; v2 added ${js_fixed(V2_ADDED_USD, 2)} (dev answers and criteria); v3 added $0.</li>")
    add("</ul>")
    add("<p><strong>Comment.</strong> The v3 advantage over v1 and v2 at similar savings (about 4 points against v1, about 1 point against v2) is the main claim on this page, and it is an average without a pooled test. The per-dataset CIs in the sections above are the place to judge individual gaps.</p>")
    add("</section>")

    add('<section id="repro"><h2>Reproducibility</h2><ul>')
    add("<li>Repo: aletheia/reinvent-2026-eval-driven-routing (fork), branch feat/router-v3. Commits: 24a80c8 (judge rubric frozen), 05c6181 (pre-registration), 78c4849 (ds_v3.py: \u03bb sweep, CV, freeze, held-out eval), 59809dc (Decider judge scores on dev and audit), 42b2f8f (freeze before held-out), ffe39d7 (held-out once, $0), cafa283 (report and figures).</li>")
    add("<li>v3 sources: demo/data/&lt;ds&gt;/heldout_&lt;ds&gt;.result.v3.json, demo/data/frozen_router.&lt;ds&gt;.router_v3.json, demo/data/summary/router_v3.summary.json, v3_dev.json, judge_audit_v3.json. This page is written by demo/benchmark_html.py. The v3 section of BENCHMARK.md and the tradeoff figures are produced by demo/router_v3_report.py.</li>")
    add("<li>Router v3 frozen config sha256 (first 8): " + e(hash_line(model, "sha8", "BBH")) + ".</li>")
    add("<li>Router v2: feat/router-v2, freeze a9d5b8e, held-out 87c66e6; frozen sha256 (first 8): " + e(hash_line(model, "v2sha8", "BBH")) + ".</li>")
    add("<li>Router v1: feat/more-datasets at 140c1b7 (eight datasets) and feat/arc-dataset at 08c4744 (ARC); frozen sha256 (first 8): " + e(hash_line(model, "v1sha8", "BIG-Bench Hard")) + ". The plan D frozen router " + e(model["planD"]) + " was left untouched.</li>")
    add("<li>Statistics: Wilson 95% CI on pass rates; paired bootstrap, 2,000 resamples, on per-dataset differences. Cheap tier gpt-6-luna:none, middle sonnet-5.5:medium, strong opus-5.5:medium; Bedrock us-east-1.</li>")
    add("</ul></section>")

    add('<section id="sources"><h2>Sources</h2><ul class="sources">')
    add("<li>aletheia/reinvent-2026-eval-driven-routing, feat/router-v3 @cafa283: demo/data/&lt;ds&gt;/heldout_&lt;ds&gt;.result.v3.json (per-dataset v3, v1, v2 and arm numbers)</li>")
    add("<li>feat/router-v3: demo/data/summary/router_v3.summary.json (nine-dataset aggregates), v3_dev.json (\u03bb values, dev CV), judge_audit_v3.json (judge audit), ROUTER-V3.md (pre-registration, L-label definition)</li>")
    add("<li>feat/router-v2 @87c66e6 and feat/more-datasets @140c1b7 / feat/arc-dataset @08c4744: v1 and v2 routing splits</li>")
    add("<li>No Bedrock calls were made to build this page ($0).</li>")
    add("</ul><p class=\"sources\">Open this file in a browser. It does not fetch a network, a font, or a script. Regenerate it with <code>python demo/benchmark_html.py</code>.</p>")
    add("</section>")
    add('<a id="top-link" href="#top">Back to top</a>')
    add("</main></div></div>")
    return "".join(parts)


def assemble(model: dict) -> str:
    payload = json.dumps(model, ensure_ascii=False).replace("<", "\\u003c")
    js = (HERE / "benchmark_html.js").read_text()
    if "</script>" in js.lower():
        raise SystemExit("inline script would close early")
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
        '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>COM322 Benchmark: Routed vs Sonnet and Routed vs Opus</title>\n"
        "<script>try{var s=localStorage.getItem('com322-theme');"
        "if(s==='light'||s==='dark')document.documentElement.dataset.theme=s;}catch(e){}</script>\n"
        "<style>\n" + CSS + "\n</style>\n</head>\n<body>\n"
        '<a class="skip" href="#content">Skip to content</a>\n'
        + body(model)
        + "\n<script>const DATA = " + payload + ";</script>\n<script>\n" + js + "\n</script>\n"
        "</body>\n</html>\n"
    )


def main() -> None:
    model = build()
    html = assemble(model)
    check_formatter()
    if re.search(r"https?://|fonts\.google|cdnjs|unpkg|jsdelivr", html, re.I):
        raise SystemExit("page references a remote URL")
    needed = [
        'id="architecture"', 'id="arch-offline"', 'id="arch-runtime"', 'id="arch-components"',
        'id="evolution"', 'id="router-v3"', 'id="tradeoff"', 'id="vs-sonnet"', 'id="vs-opus"',
        'id="accuracy"', 'id="cost"', 'id="latency"', 'id="pass-rates"', 'id="routing"',
        'id="aggregates"', 'id="judge"', 'id="caveats"', 'id="repro"', "Gold L80 = L86",
        "Luca Bianchi",
    ]
    missing = [n for n in needed if n not in html]
    if missing:
        raise SystemExit("page is missing " + ", ".join(missing))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
