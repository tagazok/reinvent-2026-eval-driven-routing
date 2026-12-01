# Documentation index

Start with the [top-level README](../README.md) for results and reproduction steps. This folder holds the reasoning behind them.

| Path | What it is |
|---|---|
| [`routers/ROUTER-V2.md`](routers/ROUTER-V2.md), [`routers/ROUTER-V3.md`](routers/ROUTER-V3.md) | Pre-registrations for router v2 and v3: what was frozen, and when, before any held-out read |
| [`datasets/`](datasets/) | One pre-registration per dataset (`DATASETS-<name>.md`): source, pinned revision, licence, split rule, scorer |
| [`DESIGN-eval-driven-cascade.md`](DESIGN-eval-driven-cascade.md) | Cascade design with a cheap first tier and a checker. Designed, never run on Bedrock |
| [`fresh-heldout-plan.md`](fresh-heldout-plan.md) | How the fresh 1,350-item held-out set for plan D was planned and costed |
| [`REPORT.md`](REPORT.md) | Report on the dev-set experiments of 31 Oct – 1 Nov 2026 |
| [`benchmark/`](benchmark/) | Static HTML results page and charts, written by `demo/src/routing_demo/reports/benchmark_html.py` |
| [`notebook/`](notebook/) | Raw working log: decisions and discussion notes, in order |

Held-out results are in the repo root: [`BENCHMARK.md`](../BENCHMARK.md), [`RESULTS.md`](../RESULTS.md), [`RESULTS-arc.md`](../RESULTS-arc.md) and [`RESULTS-more-datasets.md`](../RESULTS-more-datasets.md).
