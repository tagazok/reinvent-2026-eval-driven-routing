"""Which model answers each held-out item, per router version. $0: reads frozen policies and recorded Decider labels.

Router versions, in talk order:

  static   dataset -> model mapping set by the user; unmapped datasets use the dev default (freeze_static)
  v1       frozen v1 tier map: the per-item cell of the recorded routed run (routed.json; ARC: routed.arc_v2.json)
  v2       frozen v2 policy over the v2 Decider labels (same rule as router_replay.v2_arm)
  v3_L50   frozen v3 λ policy, gold source, point L50
  v3_L80   frozen v3 λ policy, gold source, point L80
  cascade  Luna -> check -> Sonnet -> check -> Opus, decided per item at run time (live_cascade.py)

The Decider labels are the recorded ones from the frozen runs: the Decider is local and free, so the live part of a
live run is the model answer, its cost and its latency. That keeps every version's routing identical to the frozen
config it was hashed with.
"""
from __future__ import annotations

import hashlib
import json

from routing_demo.routers import router_replay as rr

ROUTERS = ("static", "v1", "v2", "v3_L50", "v3_L80", "cascade")
ARM_OF_CELL = {"gpt-6-luna:none": "luna", "sonnet-5.5:medium": "sonnet", "opus-5.5:medium": "opus"}
PRICE_ORDER = ("luna", "sonnet", "opus")  # cheapest first, from config.json prices (0.10/0.50, 2/10, 4.4/22)
STATIC_FILE = rr.DATA / "live" / "static.frozen.json"
STATIC_MAP = rr.DATA / "live" / "static.mapping.json"
STATIC_TOLERANCE_PP = 2.0
CHECK_USD_PER_CALL_ESTIMATE = 0.0008  # DeepSeek V3.2 check, ~1k in / 120 out at $0.62 / $1.85 per 1M (upper side)


def sha256_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _dev_answers(ds: str) -> dict[str, dict]:
    return {arm: rr.load_json(rr.DATA / ds / f"dev150_{ds}" / f"{arm}.json") for arm in rr.ARMS}


def dev_default_mapping() -> tuple[dict, dict]:
    """Per dataset, the cheapest model whose dev150 pass rate is within STATIC_TOLERANCE_PP of the best (dev only)."""
    policy, evidence = {}, {}
    for ds, _ in rr.DATASETS:
        ans = _dev_answers(ds)
        ids = sorted(set(ans["luna"]) & set(ans["sonnet"]) & set(ans["opus"]))
        rates = {a: sum(int(bool(ans[a][i]["pass"])) for i in ids) / len(ids) for a in rr.ARMS}
        best = max(rates.values())
        policy[ds] = next(a for a in PRICE_ORDER if 100 * (best - rates[a]) <= STATIC_TOLERANCE_PP + 1e-9)
        evidence[ds] = {"n_dev": len(ids), "dev_pass_rate": rates}
    return policy, evidence


def parse_mapping(text: str) -> dict:
    """'arc=luna,drop=sonnet' or 'all=sonnet' -> {dataset: model}. Refuses unknown datasets or models."""
    out = {}
    known = {d for d, _ in rr.DATASETS}
    for part in (p.strip() for p in (text or "").split(",") if p.strip()):
        ds, _, model = part.partition("=")
        ds, model = ds.strip().lower(), model.strip().lower()
        if model not in rr.ARMS:
            raise SystemExit(f"refused: static mapping '{part}': model must be one of {', '.join(rr.ARMS)}")
        if ds == "all":
            out.update({d: model for d in known})
        elif ds in known:
            out[ds] = model
        else:
            raise SystemExit(f"refused: static mapping '{part}': dataset must be 'all' or one of {', '.join(sorted(known))}")
    return out


def freeze_static(mapping: dict | None = None, write: bool = True) -> dict:
    """Static router: every request of a dataset goes to the model mapped to that dataset.

    The mapping is the user's: `--static-map arc=luna,drop=sonnet` (or 'all=sonnet'), or data/live/static.mapping.json.
    Datasets the user did not map get the dev default (cheapest model within STATIC_TOLERANCE_PP of the best dev150
    pass rate). Frozen with a hash before any static held-out call."""
    if mapping is None and STATIC_MAP.exists():
        mapping = json.loads(STATIC_MAP.read_text())
    mapping = parse_mapping(",".join(f"{k}={v}" for k, v in (mapping or {}).items()))
    default, evidence = dev_default_mapping()
    body = {
        "router": "static",
        "rule": "every request of a dataset goes to the model mapped to it; the mapping is set by the user, and "
                f"unmapped datasets use the dev default (cheapest within {STATIC_TOLERANCE_PP} pp of the best dev150 "
                "pass rate)",
        "policy": {**default, **mapping},
        "user_mapping": mapping,
        "dev_default": default,
        "dev_evidence": evidence,
    }
    out = {**body, "router_config_sha256": sha256_json(body)}
    if write:
        STATIC_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATIC_FILE.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
        STATIC_MAP.write_text(json.dumps(mapping, indent=1, sort_keys=True) + "\n")
    return out


def load_static() -> dict:
    frozen = rr.load_json(STATIC_FILE)
    body = {k: v for k, v in frozen.items() if k != "router_config_sha256"}
    if sha256_json(body) != frozen["router_config_sha256"]:
        raise SystemExit("refused: data/live/static.frozen.json does not match its hash")
    return frozen


def config_sha(router: str, ds: str) -> str:
    if router == "static":
        return load_static()["router_config_sha256"]
    if router == "v1":
        name = "frozen_router.arc.v2.json" if ds == "arc" else f"frozen_router.{ds}.json"
        return rr.load_json(rr.DATA / name)["router_config_sha256"]
    if router == "v2":
        return rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v2.json")["router_config_sha256"]
    if router.startswith("v3_"):
        return rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v3.json")["router_config_sha256"]
    raise SystemExit(f"no static config for {router}")


def choose(router: str, ds: str, ids: list[str]) -> dict[str, str]:
    """item id -> arm (luna / sonnet / opus). Not for the cascade, which decides at run time."""
    if router == "static":
        arm = load_static()["policy"][ds]
        return {i: arm for i in ids}
    if router == "v1":
        name = "routed.arc_v2.json" if ds == "arc" else "routed.json"
        rec = rr.load_json(rr.DATA / ds / f"heldout_{ds}" / name)
        return {i: ARM_OF_CELL[rec[i]["cell"]] for i in ids}
    dec = rr.decisions(ds, rr.criteria_round(ds))
    if router == "v2":
        policy = rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v2.json")["router"]["policy_by_predicted_type"]
        return {i: rr.v2_arm(policy, dec[i]["pred"]) for i in ids}
    if router in ("v3_L50", "v3_L80"):
        point = router.split("_")[1]
        frozen = rr.load_json(rr.DATA / f"frozen_router.{ds}.router_v3.json")
        policy = frozen["router"]["routers"]["gold"][point]["policy"]
        return {i: policy.get(dec[i]["pred"], "opus") for i in ids}
    raise SystemExit(f"unknown router {router}")


def decision_label(router: str, ds: str, item: str) -> dict:
    """The recorded Decider label behind a routing choice, for the audit trail."""
    if router == "static":
        return {"pred": None, "conf": None, "source": "static per-dataset policy"}
    if router == "v1":
        name = "routed.arc_v2.json" if ds == "arc" else "routed.json"
        r = rr.load_json(rr.DATA / ds / f"heldout_{ds}" / name)[item]
        return {"pred": r.get("pred"), "conf": r.get("conf"), "source": f"recorded v1 Decider label ({name})"}
    d = rr.decisions(ds, rr.criteria_round(ds))[item]
    return {"pred": d["pred"], "conf": d.get("conf"), "source": f"recorded v2 Decider label (r{rr.criteria_round(ds)})"}


if __name__ == "__main__":
    f = freeze_static()
    print(json.dumps({"policy": f["policy"], "sha": f["router_config_sha256"]}, indent=1))
