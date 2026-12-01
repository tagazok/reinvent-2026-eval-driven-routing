"""Slide plots from a simulate.py run: cumulative candidate cost, judge cost, total cost, quality, and T_k.

  uv run --group plot python -m routing_demo.reports.plot_curves stream.heldout.replay     # -> data/sim/stream.heldout.replay.{png,svg}
  uv run --group plot python -m routing_demo.reports.plot_curves shift.heldout.replay      # traffic shift: GSM8K burst shaded

Total cost is drawn twice per strategy: solid = one-off dev setup as a fixed offset + running cost; dashed =
setup amortised over the run. Mock runs are stamped "SIMULATED" so they cannot end up on a slide by mistake.
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from routing_demo.core import evalsets
LABEL = {"always_small": "always Nova Micro", "always_large": "always Opus 5.5", "static": "static router",
         "dynamic": "dynamic router"}
TYPES = ["faq", "extraction", "reasoning", "out_of_scope"]


def main(stem: str) -> None:
    path = evalsets.DATA_DIR / "sim" / f"{stem}.csv"
    rows = list(csv.DictReader(open(path)))
    by = defaultdict(list)
    for r in rows:
        by[r["strategy"]].append(r)
    fig, ax = plt.subplots(5, 1, figsize=(10, 15), sharex=True)
    colors = {}
    for s, rs in by.items():
        x = [int(r["step"]) for r in rs]
        f = lambda k: [float(r[k]) for r in rs]
        (line,) = ax[0].plot(x, f("cum_candidate"), label=LABEL.get(s, s))
        colors[s] = line.get_color()
        ax[1].plot(x, f("cum_judge"), color=colors[s], label=LABEL.get(s, s))
        ax[2].plot(x, f("cum_total_offset"), color=colors[s], label=f"{LABEL.get(s, s)} (setup as offset)")
        ax[2].plot(x, f("cum_total_amortised"), color=colors[s], ls="--", lw=1)
        ax[3].plot(x, f("cum_quality"), color=colors[s], label=LABEL.get(s, s))
    ax[0].set_ylabel("candidate cost (USD)")
    ax[1].set_ylabel("judge cost (USD)\n(run-time judging)")
    ax[2].set_ylabel("total cost (USD)\nsolid: setup offset\ndashed: amortised")
    ax[3].set_ylabel("cumulative pass rate")
    ax[3].axhline(0.90, ls=":", lw=0.8, color="grey")
    ax[0].legend(loc="upper left")
    if "dynamic" in by:
        rs = by["dynamic"]
        x = [int(r["step"]) for r in rs]
        for k in TYPES:
            ax[4].step(x, [float(r[f"T_{k}"]) for r in rs], where="post", label=f"T_{k}")
        ax[4].set_ylim(0.28, 0.72)
        ax[4].legend(loc="upper left", ncol=4)
    ax[4].set_ylabel("dynamic thresholds T_k")
    if stem.startswith("shift"):
        src = [r["source"] for r in by[next(iter(by))]]
        start = src.index("gsm8k") + 1
        end = len(src) - src[::-1].index("gsm8k")
        for a in ax:
            a.axvspan(start, end, color="orange", alpha=0.12)
        ax[0].text(start, ax[0].get_ylim()[1] * 0.95, " GSM8K burst", va="top")
    ax[-1].set_xlabel("request # (same fixed order for every strategy)")
    fig.suptitle(stem + ("  —  SIMULATED (mock backend), not results" if ".mock" in stem else ""))
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(path.with_suffix(f".{ext}"), dpi=130)
    print(f"wrote {path.with_suffix('.png')} and .svg")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "stream.heldout.replay")
