"""$0 replay of the frozen dataset routers over cached held-out answers.

    uv run routing-demo run                  # router v3, gold L50 and L80 (the demo default)
    uv run routing-demo run --router v2      # frozen router v2 tier map

Reads frozen policies, cached Luna / Sonnet / Opus answers, and the v2 Decider labels.
Does not import the Bedrock client and does not score anything that is not already in those files.
Each row is checked against the committed held-out result file before it is printed.
"""
from __future__ import annotations

import json
from pathlib import Path

from routing_demo.core import evalsets

DATA = evalsets.DATA_DIR
DATASETS = (
    ("arc", "ARC"),
    ("squad", "SQuAD 2.0"),
    ("ifeval", "IFEval"),
    ("bcb", "BigCodeBench"),
    ("mmlupro", "MMLU-Pro"),
    ("bbh", "BBH"),
    ("drop", "DROP"),
    ("clinc", "CLINC150"),
    ("banking77", "Banking77"),
)
ARMS = ("luna", "sonnet", "opus")
POINTS = ("L50", "L60", "L70", "L80", "L86")
DEFAULT_POINTS = ("L50", "L80")


def load_json(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"refused: missing {path}")
    return json.loads(path.read_text())


def parse_points(text: str) -> tuple[str, ...]:
    points = tuple(p.strip() for p in text.split(",") if p.strip())
    bad = [p for p in points if p not in POINTS]
    if not points or bad:
        raise SystemExit(f"unknown v3 point {bad or text}; choose from {', '.join(POINTS)}")
    return points


def heldout_ids(ds: str) -> list[str]:
    ids = [r["id"] for r in evalsets.load(f"heldout_{ds}")]
    if ds != "bcb":
        return sorted(ids)
    mask = load_json(DATA / "bcb" / "gold_check.heldout_bcb.json")["per_item"]
    return sorted(i for i in ids if mask.get(i))


def answers(ds: str) -> dict[str, dict]:
    return {arm: load_json(DATA / ds / f"heldout_{ds}" / f"{arm}.json") for arm in ARMS}


def decisions(ds: str, rnd: int) -> dict:
    return load_json(DATA / f"router_decisions.v2.r{rnd}.heldout_{ds}.json")


def criteria_round(ds: str) -> int:
    frozen = load_json(DATA / f"frozen_router.{ds}.router_v2.json")
    return int(frozen["router"]["criteria_round"])


def v2_arm(policy: dict, pred: str) -> str:
    entry = policy.get(pred)
    if entry is None:
        return "opus"
    name = entry["policy"]
    if name == "always_large":
        return "opus"
    if name == "always_small":
        return "luna"
    raise SystemExit(f"unknown v2 policy {name}")


def score(ids: list[str], choice: dict[str, str], ans: dict[str, dict]) -> dict:
    routed_pass = routed_usd = opus_pass = opus_usd = 0.0
    mix = {arm: 0 for arm in ARMS}
    for i in ids:
        arm = choice[i]
        if arm not in ans or i not in ans[arm]:
            raise SystemExit(f"cached {arm} answer missing for {i}")
        if i not in ans["opus"]:
            raise SystemExit(f"cached opus answer missing for {i}")
        mix[arm] += 1
        routed_pass += int(bool(ans[arm][i]["pass"]))
        routed_usd += float(ans[arm][i]["cost_usd"])
        opus_pass += int(bool(ans["opus"][i]["pass"]))
        opus_usd += float(ans["opus"][i]["cost_usd"])
    n = len(ids)
    if n == 0 or opus_usd == 0:
        raise SystemExit("refused: empty replay")
    return {
        "n": n,
        "accuracy": routed_pass / n,
        "opus_accuracy": opus_pass / n,
        "routed_usd": routed_usd,
        "opus_usd": opus_usd,
        "cost_saved_usd": opus_usd - routed_usd,
        "cost_saved_pct": 100.0 * (opus_usd - routed_usd) / opus_usd,
        "luna": mix["luna"],
        "sonnet": mix["sonnet"],
        "opus": mix["opus"],
    }


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(b))


def check_v3(ds: str, source: str, point: str, row: dict, sha: str) -> None:
    stored = load_json(DATA / ds / f"heldout_{ds}.result.v3.json")
    if stored["router_v3_sha256"] != sha:
        raise SystemExit(f"{ds}: frozen v3 hash does not match the committed result")
    got = stored["points"][f"{source}.{point}"]
    mix = {k: v for k, v in (("luna", row["luna"]), ("sonnet", row["sonnet"]), ("opus", row["opus"])) if v}
    if (
        not _close(row["accuracy"], got["pass_rate"])
        or not _close(row["routed_usd"], got["answers_usd"])
        or not _close(row["opus_accuracy"], stored["arms"]["opus"]["pass_rate"])
        or not _close(row["opus_usd"], stored["arms"]["opus"]["answers_usd"])
        or mix != got["mix"]
        or not _close(row["cost_saved_pct"], -got["paired"]["opus"]["dcost_pct"])
    ):
        raise SystemExit(f"{ds} {source}.{point}: replay does not match heldout_{ds}.result.v3.json")


def check_v2(ds: str, row: dict, sha: str) -> None:
    stored = load_json(DATA / ds / f"heldout_{ds}.result.v2.json")
    if stored["router_v2_sha256"] != sha:
        raise SystemExit(f"{ds}: frozen v2 hash does not match the committed result")
    arm = stored["arms"]["routed_v2"]
    cells = stored["routing_split_v2"]["cell"]
    split = {
        "luna": cells.get("gpt-6-luna:none", 0),
        "sonnet": cells.get("sonnet-5.5:medium", 0),
        "opus": cells.get("opus-5.5:medium", 0),
    }
    if (
        not _close(row["accuracy"], arm["pass_rate"])
        or not _close(row["routed_usd"], arm["answers_usd"])
        or not _close(row["opus_accuracy"], stored["arms"]["opus"]["pass_rate"])
        or not _close(row["opus_usd"], stored["arms"]["opus"]["answers_usd"])
        or split != {"luna": row["luna"], "sonnet": row["sonnet"], "opus": row["opus"]}
        or not _close(row["cost_saved_pct"], -stored["paired"]["routed_v2_vs_opus"]["dcost_pct"])
    ):
        raise SystemExit(f"{ds}: replay does not match heldout_{ds}.result.v2.json")


def replay(router: str, source: str = "gold", points: tuple[str, ...] = DEFAULT_POINTS) -> dict:
    if router not in ("v3", "v2"):
        raise SystemExit(f"unknown router {router}")
    if router == "v3" and source not in ("gold", "judge"):
        raise SystemExit(f"unknown source {source}")
    rows = []
    lambdas = None
    for ds, label in DATASETS:
        rnd = criteria_round(ds)
        dec = decisions(ds, rnd)
        ans = answers(ds)
        ids = heldout_ids(ds)
        if router == "v3":
            frozen = load_json(DATA / f"frozen_router.{ds}.router_v3.json")
            sha = frozen["router_config_sha256"]
            lam = frozen["router"]["lambda_usd_per_1000_answers_per_point"]
            if lambdas is None:
                lambdas = {p: lam[p] for p in points}
            elif any(lam[p] != lambdas[p] for p in points):
                raise SystemExit(f"{ds}: frozen λ differs from the other datasets")
            for point in points:
                policy = frozen["router"]["routers"][source][point]["policy"]
                choice = {}
                for i in ids:
                    if i not in dec:
                        raise SystemExit(f"{ds}: no v2 decision for {i}")
                    choice[i] = policy.get(dec[i]["pred"], "opus")
                row = {"dataset": ds, "label": label, "point": point, **score(ids, choice, ans)}
                check_v3(ds, source, point, row, sha)
                rows.append(row)
        else:
            frozen = load_json(DATA / f"frozen_router.{ds}.router_v2.json")
            policy = frozen["router"]["policy_by_predicted_type"]
            choice = {}
            for i in ids:
                if i not in dec:
                    raise SystemExit(f"{ds}: no v2 decision for {i}")
                choice[i] = v2_arm(policy, dec[i]["pred"])
            row = {"dataset": ds, "label": label, "point": "", **score(ids, choice, ans)}
            check_v2(ds, row, frozen["router_config_sha256"])
            rows.append(row)
    return {"router": router, "source": source if router == "v3" else "", "rows": rows, "lambdas": lambdas or {}}


def _num(x: float) -> str:
    return f"{x:.12g}"


def format_report(res: dict) -> str:
    lines = [
        f"router={res['router']} source={res['source'] or '-'} mode=REPLAY cost_usd=0",
        "path=cached held-out answers and frozen policies; no Bedrock call",
    ]
    if res["router"] == "v3":
        lam = " ".join(
            f"{name}={'inf' if value is None else json.dumps(value)}" for name, value in res["lambdas"].items()
        )
        lines.append(f"lambda_usd_per_1000_answers_per_point {lam}")
        lines.append("checked_against=demo/data/<ds>/heldout_<ds>.result.v3.json")
    else:
        lines.append("checked_against=demo/data/<ds>/heldout_<ds>.result.v2.json")
    lines.append("dataset\tpoint\tn\taccuracy\topus_accuracy\tcost_saved_pct\tcost_saved_usd\tluna\tsonnet\topus")
    for row in res["rows"]:
        lines.append(
            "\t".join(
                [
                    row["label"],
                    row["point"] or "-",
                    str(row["n"]),
                    _num(row["accuracy"]),
                    _num(row["opus_accuracy"]),
                    _num(row["cost_saved_pct"]),
                    _num(row["cost_saved_usd"]),
                    str(row["luna"]),
                    str(row["sonnet"]),
                    str(row["opus"]),
                ]
            )
        )
        lines.append(
            "RESULT "
            f"dataset={row['label']} router={res['router']} point={row['point'] or '-'} "
            f"n={row['n']} accuracy={_num(row['accuracy'])} opus_accuracy={_num(row['opus_accuracy'])} "
            f"cost_saved_pct={_num(row['cost_saved_pct'])} cost_saved_usd={_num(row['cost_saved_usd'])} "
            f"luna={row['luna']} sonnet={row['sonnet']} opus={row['opus']}"
        )
    return "\n".join(lines) + "\n"
