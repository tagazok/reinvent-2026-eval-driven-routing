"""Build BENCHMARK.md and docs/benchmark/*.png from held-out result JSONs.

$0: no Bedrock calls. Reads already-written analyse outputs only.

    uv run --project demo --group plot python -m routing_demo.reports.benchmark_report

Sources:
  demo/data/summary/arc.result.arc_v2.08c4744.json   (feat/arc-dataset @08c4744)
  demo/data/<ds>/heldout_<ds>.result.json            (feat/more-datasets)
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from routing_demo import paths

HERE = paths.DEMO_ROOT
ROOT = paths.REPO_ROOT
OUT_MD = ROOT / "BENCHMARK.md"
OUT_DIR = ROOT / "docs" / "benchmark"

ROWS = [
    ("arc", "ARC", "ARC (Easy+Challenge)", HERE / "data/summary/arc.result.arc_v2.08c4744.json"),
    ("squad", "SQuAD 2.0", "SQuAD 2.0", HERE / "data/squad/heldout_squad.result.json"),
    ("ifeval", "IFEval", "IFEval", HERE / "data/ifeval/heldout_ifeval.result.json"),
    ("bcb", "BigCodeBench", "BigCodeBench (instruct, v0.1.4)", HERE / "data/bcb/heldout_bcb.result.json"),
    ("mmlupro", "MMLU-Pro", "MMLU-Pro", HERE / "data/mmlupro/heldout_mmlupro.result.json"),
    ("bbh", "BBH", "BIG-Bench Hard", HERE / "data/bbh/heldout_bbh.result.json"),
    ("drop", "DROP", "DROP", HERE / "data/drop/heldout_drop.result.json"),
    ("clinc", "CLINC150", "CLINC150 (plus)", HERE / "data/clinc/heldout_clinc.result.json"),
    ("banking77", "Banking77", "Banking77", HERE / "data/banking77/heldout_banking77.result.json"),
]

ARMS = ("luna", "sonnet", "opus", "routed")
ARM_LABEL = {"luna": "Luna", "sonnet": "Sonnet", "opus": "Opus", "routed": "Routed"}
ARM_COLOR = {
    "luna": "#009E73",
    "sonnet": "#0072B2",
    "opus": "#000000",
    "routed": "#E69F00",
}
BAR = "#0072B2"
P50_COLOR = "#0072B2"
P95_COLOR = "#E69F00"
INK = "#1A1A1A"
GRID = "#D9D9D9"
MINUS = "\u2212"


def minusify(s: str) -> str:
    return s.replace("-", MINUS)


def pp(x: float) -> str:
    return minusify(f"{x:+.2f}")


def pct1(x: float) -> str:
    return minusify(f"{x:+.1f}%")


def ci_pp(lo: float, hi: float) -> str:
    return f"[{pp(lo)}, {pp(hi)}]"


def ci_pct(lo: float, hi: float) -> str:
    return f"[{pct1(lo)}, {pct1(hi)}]"


def rate(x: float) -> str:
    return f"{100 * x:.1f}%"


def usd(x: float) -> str:
    if abs(x) < 0.1:
        return f"${x:.4f}"
    return f"${x:.2f}"


def usd1000(x: float) -> str:
    # Signed dollars: positive = saved relative to the baseline, per 1,000 answers.
    sign = "+" if x >= 0 else MINUS
    return f"{sign}${abs(x):.2f}"


def sec(ms: float) -> str:
    s = ms / 1000.0
    if s < 10:
        return f"{s:.2f} s"
    return f"{s:.1f} s"


def exchange_rate(dpp: float, dcost: float) -> float | None:
    """% cost saved per accuracy point given up.

    Only defined when Routed is both less accurate (dpp < 0) and cheaper
    (dcost < 0). Otherwise None (rendered as n/a). Never invented.
    """
    if dpp < 0 and dcost < 0:
        return (-dcost) / (-dpp)
    return None


def fmt_exchange(x: float | None) -> str:
    if x is None:
        return "n/a"
    return minusify(f"{x:.1f}% / pp")


def n_opus(cells: dict) -> int:
    return sum(v for k, v in cells.items() if k.startswith("opus"))


def load_row(key: str, short: str, label: str, path: Path) -> dict:
    j = json.loads(path.read_text())
    arms = j["arms"]
    paired = j["paired"]
    cells = arms["routed"]["cells"]
    to_opus = n_opus(cells)
    row = {
        "key": key,
        "short": short,
        "label": label,
        "path": path,
        "n": j["n"],
        "n_items_total": j.get("n_items_total", j["n"]),
        "router_config_sha256": j["router_config_sha256"],
        "to_opus": to_opus,
        "to_opus_share": to_opus / j["n"],
        "arms": {},
        "vs": {},
    }
    for a in ARMS:
        arm = arms[a]
        row["arms"][a] = {
            "pass": arm["pass"],
            "pass_rate": arm["pass_rate"],
            "wilson95": arm["wilson95"],
            "answers_usd": arm["answers_usd"],
            "p50_ms": arm["p50_ms"],
            "p95_ms": arm["p95_ms"],
            "cells": arm["cells"],
        }
    for baseline in ("sonnet", "opus"):
        p = paired[f"routed_vs_{baseline}"]
        ci = p["ci95"]
        dpp = p["dquality_pp"]
        dcost = p["dcost_pct"]
        saved = (arms[baseline]["answers_usd"] - arms["routed"]["answers_usd"]) / j["n"] * 1000
        row["vs"][baseline] = {
            "dquality_pp": dpp,
            "dquality_pp_lo": ci["dquality_pp"]["lo95"],
            "dquality_pp_hi": ci["dquality_pp"]["hi95"],
            "dcost_pct": dcost,
            "dcost_lo": ci["dcost_pct"]["lo95"],
            "dcost_hi": ci["dcost_pct"]["hi95"],
            "dp50_pct": p["dp50_pct"],
            "dp50_lo": ci["dp50_pct"]["lo95"],
            "dp50_hi": ci["dp50_pct"]["hi95"],
            "dp95_pct": p["dp95_pct"],
            "dp95_lo": ci["dp95_pct"]["lo95"],
            "dp95_hi": ci["dp95_pct"]["hi95"],
            "usd_per_1000": saved,
            "exchange": exchange_rate(dpp, dcost),
        }
    return row


def load_all() -> list[dict]:
    rows = []
    for key, short, label, path in ROWS:
        if not path.exists():
            raise FileNotFoundError(path)
        rows.append(load_row(key, short, label, path))
    return rows


def aggregates(rows: list[dict]) -> dict:
    tot_usd = {a: sum(r["arms"][a]["answers_usd"] for r in rows) for a in ARMS}
    mean_pr = {a: sum(r["arms"][a]["pass_rate"] for r in rows) / len(rows) for a in ARMS}
    tot_n = sum(r["n"] for r in rows)
    vs = {}
    for b in ("sonnet", "opus"):
        dpp = 100 * (mean_pr["routed"] - mean_pr[b])
        dcost = 100 * (tot_usd["routed"] / tot_usd[b] - 1)
        saved = (tot_usd[b] - tot_usd["routed"]) / tot_n * 1000
        vs[b] = {
            "dquality_pp": dpp,
            "dcost_pct": dcost,
            "usd_per_1000": saved,
            "exchange": exchange_rate(dpp, dcost),
        }
    return {"usd": tot_usd, "mean_pr": mean_pr, "n": tot_n, "n_datasets": len(rows), "vs": vs}


def style_rc() -> None:
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": INK,
        "axes.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "figure.dpi": 140,
        "savefig.dpi": 160,
        "savefig.bbox": "tight",
        "savefig.facecolor": "white",
    })


def plot_delta_panels(rows: list[dict], field: str, lo: str, hi: str, xlabel: str,
                      path: Path, fmt) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 5.4), sharey=True)
    labels = [r["short"] for r in rows][::-1]
    y = list(range(len(rows)))
    for ax, baseline, title in (
        (axes[0], "sonnet", "Routed vs Sonnet"),
        (axes[1], "opus", "Routed vs Opus"),
    ):
        vals = [r["vs"][baseline][field] for r in rows][::-1]
        los = [r["vs"][baseline][lo] for r in rows][::-1]
        his = [r["vs"][baseline][hi] for r in rows][::-1]
        xerr = [[v - l for v, l in zip(vals, los)], [h - v for v, h in zip(vals, his)]]
        ax.barh(y, vals, color=BAR, height=0.66, zorder=3)
        ax.errorbar(vals, y, xerr=xerr, fmt="none", ecolor=INK, elinewidth=0.9,
                    capsize=2.4, capthick=0.9, zorder=4)
        ax.axvline(0, color=INK, lw=0.8, zorder=2)
        ax.set_yticks(y, labels)
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        ax.grid(axis="x", zorder=0)
        for yi, v, l, h in zip(y, vals, los, his):
            edge = h if v >= 0 else l
            ha = "left" if v >= 0 else "right"
            ax.annotate(fmt(v), (edge, yi), xytext=(6 if v >= 0 else -6, 0),
                        textcoords="offset points", ha=ha, va="center", fontsize=8, color=INK)
        xmin = min(los + [0])
        xmax = max(his + [0])
        pad = 0.18 * (xmax - xmin if xmax != xmin else 1)
        ax.set_xlim(xmin - pad, xmax + pad)
    fig.suptitle(xlabel + "  \u00b7  whiskers are paired-bootstrap 95% CI", fontsize=11, y=1.02)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_latency_panels(rows: list[dict], path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 6.2), sharey=True)
    labels = [r["short"] for r in rows][::-1]
    y = list(range(len(rows)))
    offset = 0.18
    height = 0.32
    series = [
        ("p50 (median)", "dp50_pct", "dp50_lo", "dp50_hi", P50_COLOR),
        ("p95", "dp95_pct", "dp95_lo", "dp95_hi", P95_COLOR),
    ]
    for ax, baseline, title in (
        (axes[0], "sonnet", "Routed vs Sonnet"),
        (axes[1], "opus", "Routed vs Opus"),
    ):
        for i, (name, field, lo, hi, color) in enumerate(series):
            sign = -1 if i == 0 else 1
            ys = [yi + sign * offset for yi in y]
            vals = [r["vs"][baseline][field] for r in rows][::-1]
            los = [r["vs"][baseline][lo] for r in rows][::-1]
            his = [r["vs"][baseline][hi] for r in rows][::-1]
            xerr = [[v - l for v, l in zip(vals, los)], [h - v for v, h in zip(vals, his)]]
            ax.barh(ys, vals, color=color, height=height, zorder=3, label=name)
            ax.errorbar(vals, ys, xerr=xerr, fmt="none", ecolor=INK, elinewidth=0.8,
                        capsize=2.0, capthick=0.8, zorder=4)
        ax.axvline(0, color=INK, lw=0.8, zorder=2)
        ax.set_yticks(y, labels)
        ax.set_xlabel("latency change, % (left of zero = time saved)")
        ax.set_title(title)
        ax.grid(axis="x", zorder=0)
        all_lo = [r["vs"][baseline][k] for r in rows for k in ("dp50_lo", "dp95_lo")]
        all_hi = [r["vs"][baseline][k] for r in rows for k in ("dp50_hi", "dp95_hi")]
        xmin, xmax = min(all_lo + [0]), max(all_hi + [0])
        pad = 0.12 * (xmax - xmin if xmax != xmin else 1)
        ax.set_xlim(xmin - pad, xmax + pad)
    handles, labels_ = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels_, loc="upper center", ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 1.01), fontsize=9)
    fig.suptitle("Latency change, % for p50 and p95  \u00b7  whiskers are paired-bootstrap 95% CI",
                 fontsize=11, y=1.06)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(path)
    plt.close(fig)


def plot_tradeoff_scatter(rows: list[dict], path: Path) -> None:
    """Accuracy \u0394pp vs cost \u0394%, with paired-bootstrap 95% CI whiskers."""
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 5.8), sharey=False)
    offsets = {
        ("sonnet", "ARC"): (-28, -12),
        ("sonnet", "SQuAD 2.0"): (6, 6),
        ("sonnet", "IFEval"): (-8, 10),
        ("sonnet", "BigCodeBench"): (-78, 6),
        ("sonnet", "MMLU-Pro"): (6, -12),
        ("sonnet", "BBH"): (6, -12),
        ("sonnet", "DROP"): (6, -12),
        ("sonnet", "CLINC150"): (6, -12),
        ("sonnet", "Banking77"): (6, -14),
        ("opus", "ARC"): (6, 6),
        ("opus", "SQuAD 2.0"): (6, -14),
        ("opus", "IFEval"): (-40, -14),
        ("opus", "BigCodeBench"): (-78, -12),
        ("opus", "MMLU-Pro"): (6, -12),
        ("opus", "BBH"): (6, -12),
        ("opus", "DROP"): (6, 6),
        ("opus", "CLINC150"): (6, 6),
        ("opus", "Banking77"): (6, 6),
    }
    for ax, baseline, title in (
        (axes[0], "sonnet", "Routed vs Sonnet"),
        (axes[1], "opus", "Routed vs Opus"),
    ):
        xs = [r["vs"][baseline]["dcost_pct"] for r in rows]
        ys = [r["vs"][baseline]["dquality_pp"] for r in rows]
        xlo = [r["vs"][baseline]["dcost_lo"] for r in rows]
        xhi = [r["vs"][baseline]["dcost_hi"] for r in rows]
        ylo = [r["vs"][baseline]["dquality_pp_lo"] for r in rows]
        yhi = [r["vs"][baseline]["dquality_pp_hi"] for r in rows]
        ax.axvline(0, color=INK, lw=0.8, zorder=1)
        ax.axhline(0, color=INK, lw=0.8, zorder=1)
        ax.errorbar(
            xs, ys,
            xerr=[[x - a for x, a in zip(xs, xlo)], [b - x for x, b in zip(xs, xhi)]],
            yerr=[[y - a for y, a in zip(ys, ylo)], [b - y for y, b in zip(ys, yhi)]],
            fmt="o", color=ARM_COLOR["routed"], ecolor=INK, elinewidth=0.7,
            capsize=2.0, capthick=0.7, markersize=7, zorder=3,
            markeredgecolor=INK, markeredgewidth=0.4,
        )
        for r, x, y in zip(rows, xs, ys):
            dx, dy = offsets[(baseline, r["short"])]
            ax.annotate(r["short"], (x, y), textcoords="offset points", xytext=(dx, dy),
                        fontsize=8, color=INK)
        ax.set_xlabel("cost change, % (left of zero = money saved)")
        ax.set_ylabel("accuracy change, pp (below zero = points given up)")
        ax.set_title(title)
        ax.grid(True, zorder=0)
        xmin, xmax = ax.get_xlim()
        ymin, ymax = ax.get_ylim()
        ax.set_xlim(min(xmin, -5), max(xmax, 5))
        ax.set_ylim(min(ymin, -2), max(ymax, 2))
        xmin, xmax = ax.get_xlim()
        ymin, ymax = ax.get_ylim()
        # The quadrant Luca is asking about: points given up, money saved.
        ax.fill_between([xmin, 0], ymin, 0, color=BAR, alpha=0.06, zorder=0)
        ax.text(xmin + 0.04 * (xmax - xmin), ymin + 0.06 * (ymax - ymin),
                "points given up,\nmoney saved", fontsize=8, color=INK, alpha=0.7)
    fig.suptitle("Points given up vs money saved  \u00b7  whiskers are paired-bootstrap 95% CI",
                 fontsize=11, y=1.02)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_pass_rates(rows: list[dict], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(11.2, 5.6))
    n = len(rows)
    x = list(range(n))
    width = 0.18
    offsets = [-1.5, -0.5, 0.5, 1.5]
    for off, arm in zip(offsets, ARMS):
        vals = [100 * r["arms"][arm]["pass_rate"] for r in rows]
        ax.bar([i + off * width for i in x], vals, width=width, color=ARM_COLOR[arm],
               label=ARM_LABEL[arm], zorder=3)
    ax.set_xticks(x, [r["short"] for r in rows], rotation=20, ha="right")
    ax.set_ylabel("pass rate (%)")
    ax.set_ylim(0, 105)
    ax.grid(axis="y", zorder=0)
    ax.set_title("Held-out pass rate by arm")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=4, frameon=False)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.22)
    fig.savefig(path)
    plt.close(fig)


def plot_routing_split(rows: list[dict], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.4, 5.2))
    labels = [r["short"] for r in rows][::-1]
    shares = [100 * r["to_opus_share"] for r in rows][::-1]
    y = list(range(len(rows)))
    ax.barh(y, shares, color=ARM_COLOR["opus"], height=0.66, zorder=3)
    ax.set_yticks(y, labels)
    ax.set_xlabel("share of held-out items sent to Opus 5.5 medium (%)")
    ax.set_xlim(0, 100)
    ax.grid(axis="x", zorder=0)
    for yi, r in zip(y, rows[::-1]):
        ax.annotate(f"{r['to_opus']}/{r['n']}", (100 * r["to_opus_share"], yi),
                    xytext=(6, 0), textcoords="offset points", ha="left", va="center",
                    fontsize=8, color=INK)
    ax.set_title("Routing split: items sent to Opus (the rest went to Luna)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def md_diff_table(rows: list[dict], baseline: str, baseline_label: str) -> list[str]:
    lines = [
        "| dataset | n | Acc. \u0394pp | 95% CI | Cost \u0394% | 95% CI | USD saved / 1,000 answers | p50 \u0394% | 95% CI | p95 \u0394% | % cost saved per pp given up |",
        "|---|---:|---:|---|---:|---|---:|---:|---|---:|---|",
    ]
    for r in rows:
        v = r["vs"][baseline]
        lines.append(
            f"| {r['label']} | {r['n']} | {pp(v['dquality_pp'])} | "
            f"{ci_pp(v['dquality_pp_lo'], v['dquality_pp_hi'])} | {pct1(v['dcost_pct'])} | "
            f"{ci_pct(v['dcost_lo'], v['dcost_hi'])} | {usd1000(v['usd_per_1000'])} | "
            f"{pct1(v['dp50_pct'])} | {ci_pct(v['dp50_lo'], v['dp50_hi'])} | "
            f"{pct1(v['dp95_pct'])} | {fmt_exchange(v['exchange'])} |"
        )
    return lines


def write_markdown(rows: list[dict], agg: dict, images: dict[str, str]) -> str:
    hash_bits = ", ".join(f"{r['label']} `{r['router_config_sha256'][:8]}`" for r in rows)
    headline = (
        "This report is about the difference, not about winning or losing. "
        "An automatically tuned router \u2014 Luna or Opus, never Sonnet, with rules frozen from 40 "
        "dev items \u2014 is compared with always-Sonnet and always-Opus on nine held-out datasets. "
        "For each dataset the tables show how many accuracy points Routed gives up (\u0394pp, with a "
        "95% CI), how much cost changes (\u0394%, and dollars saved per 1,000 answers), and how much "
        "latency changes (p50 and p95 \u0394%). Where Routed is both less accurate and cheaper, an "
        "exchange rate is given: the percent of cost saved per accuracy point given up. Elsewhere "
        "that cell is n/a. Whether a few points of accuracy are worth the saving is for the reader "
        "to decide."
    )
    lines = [
        "# COM322 Benchmark: Routed vs Sonnet and Routed vs Opus",
        "",
        "Measured held-out numbers only. No new Bedrock calls. Differences are Routed minus the baseline: "
        "a negative accuracy \u0394pp is points given up; a negative cost or latency \u0394% is money or time saved. "
        "USD saved per 1,000 answers is scaled from held-out `answers_usd` and n; a negative dollar figure is extra spend. "
        "The exchange rate is computed only when both the accuracy point estimate and the cost point estimate are lower for Routed.",
        "",
        headline,
        "",
        "## Points given up vs money saved",
        "",
        "One point per dataset. Horizontal and vertical whiskers are the paired-bootstrap 95% CI on cost \u0394% and accuracy \u0394pp. "
        "The shaded region is where accuracy is given up and money is saved. "
        "Left of the vertical axis is a cost saving; below the horizontal axis is a lower pass rate.",
        "",
        f"![Points given up vs money saved]({images['scatter']})",
        "",
        "Exchange rate: percent of cost saved per accuracy point given up. n/a when Routed is not both less accurate and cheaper.",
        "",
        "### Routed vs Sonnet",
        "",
        "| dataset | Acc. \u0394pp | Cost \u0394% | USD saved / 1,000 answers | % cost saved per pp given up |",
        "|---|---:|---:|---:|---|",
    ]
    for r in rows:
        v = r["vs"]["sonnet"]
        lines.append(
            f"| {r['label']} | {pp(v['dquality_pp'])} | {pct1(v['dcost_pct'])} | "
            f"{usd1000(v['usd_per_1000'])} | {fmt_exchange(v['exchange'])} |"
        )
    lines += [
        "",
        "### Routed vs Opus",
        "",
        "| dataset | Acc. \u0394pp | Cost \u0394% | USD saved / 1,000 answers | % cost saved per pp given up |",
        "|---|---:|---:|---:|---|",
    ]
    for r in rows:
        v = r["vs"]["opus"]
        lines.append(
            f"| {r['label']} | {pp(v['dquality_pp'])} | {pct1(v['dcost_pct'])} | "
            f"{usd1000(v['usd_per_1000'])} | {fmt_exchange(v['exchange'])} |"
        )

    lines += [
        "",
        "## Routed vs Sonnet, per dataset",
        "",
        "Held-out answer cost only. USD saved per 1,000 answers = (Sonnet cost \u2212 Routed cost) / n \u00d7 1,000.",
        "",
    ]
    lines += md_diff_table(rows, "sonnet", "Sonnet")
    lines += [
        "",
        "## Routed vs Opus, per dataset",
        "",
        "Held-out answer cost only. USD saved per 1,000 answers = (Opus cost \u2212 Routed cost) / n \u00d7 1,000.",
        "",
    ]
    lines += md_diff_table(rows, "opus", "Opus")

    lines += [
        "",
        "## Accuracy",
        "",
        "Paired-bootstrap 95% CI on Routed \u2212 baseline, in percentage points. A negative value is points given up.",
        "",
        f"![Accuracy \u0394pp]({images['accuracy']})",
        "",
        "### Routed vs Sonnet",
        "",
        "| dataset | n | Routed | Sonnet | \u0394pp | 95% CI |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        v = r["vs"]["sonnet"]
        lines.append(
            f"| {r['label']} | {r['n']} | {rate(r['arms']['routed']['pass_rate'])} | "
            f"{rate(r['arms']['sonnet']['pass_rate'])} | {pp(v['dquality_pp'])} | "
            f"{ci_pp(v['dquality_pp_lo'], v['dquality_pp_hi'])} |"
        )
    lines += [
        "",
        "### Routed vs Opus",
        "",
        "| dataset | n | Routed | Opus | \u0394pp | 95% CI |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for r in rows:
        v = r["vs"]["opus"]
        lines.append(
            f"| {r['label']} | {r['n']} | {rate(r['arms']['routed']['pass_rate'])} | "
            f"{rate(r['arms']['opus']['pass_rate'])} | {pp(v['dquality_pp'])} | "
            f"{ci_pp(v['dquality_pp_lo'], v['dquality_pp_hi'])} |"
        )

    lines += [
        "",
        "## Cost",
        "",
        "Held-out answer cost only (the 300 answers, or 297 on BigCodeBench), not phase-A or dev spend. "
        "A negative \u0394% is money saved. USD saved per 1,000 answers is the same difference, scaled.",
        "",
        f"![Cost \u0394%]({images['cost']})",
        "",
        "### Routed vs Sonnet",
        "",
        "| dataset | n | Routed $ | Sonnet $ | \u0394% | 95% CI | USD saved / 1,000 answers |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    for r in rows:
        v = r["vs"]["sonnet"]
        lines.append(
            f"| {r['label']} | {r['n']} | {usd(r['arms']['routed']['answers_usd'])} | "
            f"{usd(r['arms']['sonnet']['answers_usd'])} | {pct1(v['dcost_pct'])} | "
            f"{ci_pct(v['dcost_lo'], v['dcost_hi'])} | {usd1000(v['usd_per_1000'])} |"
        )
    lines += [
        "",
        "### Routed vs Opus",
        "",
        "| dataset | n | Routed $ | Opus $ | \u0394% | 95% CI | USD saved / 1,000 answers |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    for r in rows:
        v = r["vs"]["opus"]
        lines.append(
            f"| {r['label']} | {r['n']} | {usd(r['arms']['routed']['answers_usd'])} | "
            f"{usd(r['arms']['opus']['answers_usd'])} | {pct1(v['dcost_pct'])} | "
            f"{ci_pct(v['dcost_lo'], v['dcost_hi'])} | {usd1000(v['usd_per_1000'])} |"
        )

    lines += [
        "",
        "## Latency",
        "",
        "Median (p50) and 95th percentile (p95) latency as \u0394% of the baseline, with paired-bootstrap 95% CI. "
        "A negative value is time saved.",
        "",
        f"![Latency \u0394% for p50 and p95]({images['latency']})",
        "",
        "### Routed vs Sonnet",
        "",
        "| dataset | n | Routed p50 | Sonnet p50 | p50 \u0394% | 95% CI | Routed p95 | Sonnet p95 | p95 \u0394% | 95% CI |",
        "|---|---:|---:|---:|---:|---|---:|---:|---:|---|",
    ]
    for r in rows:
        a_r, a_b, v = r["arms"]["routed"], r["arms"]["sonnet"], r["vs"]["sonnet"]
        lines.append(
            f"| {r['label']} | {r['n']} | {sec(a_r['p50_ms'])} | {sec(a_b['p50_ms'])} | "
            f"{pct1(v['dp50_pct'])} | {ci_pct(v['dp50_lo'], v['dp50_hi'])} | "
            f"{sec(a_r['p95_ms'])} | {sec(a_b['p95_ms'])} | {pct1(v['dp95_pct'])} | "
            f"{ci_pct(v['dp95_lo'], v['dp95_hi'])} |"
        )
    lines += [
        "",
        "### Routed vs Opus",
        "",
        "| dataset | n | Routed p50 | Opus p50 | p50 \u0394% | 95% CI | Routed p95 | Opus p95 | p95 \u0394% | 95% CI |",
        "|---|---:|---:|---:|---:|---|---:|---:|---:|---|",
    ]
    for r in rows:
        a_r, a_b, v = r["arms"]["routed"], r["arms"]["opus"], r["vs"]["opus"]
        lines.append(
            f"| {r['label']} | {r['n']} | {sec(a_r['p50_ms'])} | {sec(a_b['p50_ms'])} | "
            f"{pct1(v['dp50_pct'])} | {ci_pct(v['dp50_lo'], v['dp50_hi'])} | "
            f"{sec(a_r['p95_ms'])} | {sec(a_b['p95_ms'])} | {pct1(v['dp95_pct'])} | "
            f"{ci_pct(v['dp95_lo'], v['dp95_hi'])} |"
        )

    lines += [
        "",
        "## Pass rates, all four arms",
        "",
        f"![Pass rates for Luna, Sonnet, Opus, and Routed]({images['pass_rates']})",
        "",
        "| dataset | n | Luna | Sonnet | Opus | Routed |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['label']} | {r['n']} | {rate(r['arms']['luna']['pass_rate'])} | "
            f"{rate(r['arms']['sonnet']['pass_rate'])} | {rate(r['arms']['opus']['pass_rate'])} | "
            f"{rate(r['arms']['routed']['pass_rate'])} |"
        )

    lines += [
        "",
        "## Routing split",
        "",
        "The router picks only Luna or Opus. Share sent to Opus 5.5 medium; the rest went to GPT-6 Luna (none).",
        "",
        f"![Share sent to Opus]({images['routing']})",
        "",
        "| dataset | n | to Opus | to Luna | share to Opus |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['label']} | {r['n']} | {r['to_opus']} | {r['n'] - r['to_opus']} | "
            f"{100 * r['to_opus_share']:.1f}% |"
        )

    a = agg["vs"]
    lines += [
        "",
        "## Aggregates, as differences",
        "",
        "Total cost is the sum of held-out answer costs across all nine datasets (2,697 scorable items). "
        "Mean pass rate is unweighted: each dataset counts once, including BigCodeBench (n = 297). "
        "USD saved per 1,000 answers uses the same 2,697 items.",
        "",
        "| arm | total held-out answer cost | unweighted mean pass rate |",
        "|---|---:|---:|",
        f"| Luna | {usd(agg['usd']['luna'])} | {rate(agg['mean_pr']['luna'])} |",
        f"| Sonnet | {usd(agg['usd']['sonnet'])} | {rate(agg['mean_pr']['sonnet'])} |",
        f"| Routed | {usd(agg['usd']['routed'])} | {rate(agg['mean_pr']['routed'])} |",
        f"| Opus | {usd(agg['usd']['opus'])} | {rate(agg['mean_pr']['opus'])} |",
        "",
        "| comparison | Acc. \u0394pp (unweighted mean) | Cost \u0394% (summed) | USD saved / 1,000 answers | % cost saved per pp given up |",
        "|---|---:|---:|---:|---|",
        f"| Routed vs Sonnet | {pp(a['sonnet']['dquality_pp'])} | {pct1(a['sonnet']['dcost_pct'])} | "
        f"{usd1000(a['sonnet']['usd_per_1000'])} | {fmt_exchange(a['sonnet']['exchange'])} |",
        f"| Routed vs Opus | {pp(a['opus']['dquality_pp'])} | {pct1(a['opus']['dcost_pct'])} | "
        f"{usd1000(a['opus']['usd_per_1000'])} | {fmt_exchange(a['opus']['exchange'])} |",
        "",
        "## Caveats",
        "",
        "- The router picks only Luna or Opus, never Sonnet.",
        "- Each router was derived from 40 dev items and frozen before any held-out routed answer. Held-out ran once.",
        "- MMLU-Pro and BIG-Bench Hard have a taxonomy issue: categories in which Opus has the held-out lead were tiered to Luna on the dev evidence, and Routed is 14 to 17 points behind Opus.",
        "- On CLINC150 the Decider labelled 188 of 300 items `out_of_scope`; the gold set has 55 out-of-scope items, so the routed arm is Opus-heavy.",
        "- ARC is at ceiling (Sonnet 300/300, Opus 299/300, Luna and Routed 292/300), so the accuracy gap is small and the cost gap is large.",
        "- HotpotQA was stopped at dev (projected $11.81, above the $10 cap). GPQA was skipped because the dataset is gated. BigCodeBench n = 297 of 300; three canonical solutions fail offline and are masked in every arm.",
        "- Model cells: Luna = GPT-6 Luna, effort none; Opus = Opus 5.5 medium; Sonnet = Sonnet 5.5 medium. All on Bedrock `us-east-1`. Tables use held-out answer cost, not criteria or dev spend. Ledger: ARC \u2248 $2.33, other datasets $56.79, running total \u2248 $285.13 of $500.",
        "",
        "## Reproducibility",
        "",
        "- Repo: `aletheia/reinvent-2026-eval-driven-routing` (fork).",
        "- Result sources: `feat/more-datasets` at `140c1b7` for SQuAD 2.0, IFEval, BigCodeBench, MMLU-Pro, BIG-Bench Hard, DROP, CLINC150, and Banking77 "
        "(`demo/data/<ds>/heldout_<ds>.result.json`); ARC from `feat/arc-dataset` at `08c4744` "
        "(`demo/data/arc/heldout_arc/result.arc_v2.json`, copied to `demo/data/summary/arc.result.arc_v2.08c4744.json`).",
        "- This report and the figures under `docs/benchmark/` are produced by `demo/benchmark_report.py` from those JSONs ($0).",
        "- Analysis scripts: `demo/ds_run.py analyse --set heldout_<ds>` (paired bootstrap, 2,000 resamples; Wilson 95% CI on each arm) and, for ARC, `demo/arc_run.py analyse --criteria v2 --set heldout_arc`. Cross-dataset summary: `demo/summarise_more_datasets.py`.",
        f"- Frozen router config sha256: {hash_bits}.",
        "- The plan D frozen router `201743fe\u2026f024c27` was left untouched.",
        "- Cheap tier: `gpt-6-luna:none`. Strong tier: `opus-5.5:medium`. Sonnet baseline: `sonnet-5.5:medium`. Region: Bedrock `us-east-1`.",
        "- Pre-registrations: `DATASETS-arc.md` and `DATASETS-*.md`. Method notes: `RESULTS-arc.md`, `RESULTS-more-datasets.md`.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    rows = load_all()
    agg = aggregates(rows)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    style_rc()
    images = {
        "accuracy": "docs/benchmark/accuracy-delta.png",
        "cost": "docs/benchmark/cost-delta.png",
        "latency": "docs/benchmark/latency-delta.png",
        "scatter": "docs/benchmark/scatter-accuracy-vs-cost.png",
        "pass_rates": "docs/benchmark/pass-rates.png",
        "routing": "docs/benchmark/routing-split.png",
    }
    plot_delta_panels(rows, "dquality_pp", "dquality_pp_lo", "dquality_pp_hi",
                      "accuracy change, pp (below zero = points given up)",
                      OUT_DIR / "accuracy-delta.png", fmt=pp)
    plot_delta_panels(rows, "dcost_pct", "dcost_lo", "dcost_hi",
                      "cost change, % (left of zero = money saved)",
                      OUT_DIR / "cost-delta.png", fmt=pct1)
    plot_latency_panels(rows, OUT_DIR / "latency-delta.png")
    plot_tradeoff_scatter(rows, OUT_DIR / "scatter-accuracy-vs-cost.png")
    plot_pass_rates(rows, OUT_DIR / "pass-rates.png")
    plot_routing_split(rows, OUT_DIR / "routing-split.png")
    stale = OUT_DIR / "scorecard.png"
    if stale.exists():
        stale.unlink()
        print("removed docs/benchmark/scorecard.png")
    OUT_MD.write_text(write_markdown(rows, agg, images), encoding="utf-8")
    print(f"wrote {OUT_MD.relative_to(ROOT)}")
    for name in images.values():
        print(f"wrote {name}")


if __name__ == "__main__":
    main()
