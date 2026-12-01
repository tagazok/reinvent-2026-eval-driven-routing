"""Router versions for the web UI: registry, one routing engine, per-version aggregates and their checks.

Every version is evaluated on the same held-out items (router_replay.heldout_ids), so versions compare like for like.
Nothing here imports boto3 or calls a model.

  static  one model per dataset, frozen on dev150 (live_routers.freeze_static). No committed held-out result file:
          its numbers are computed here from the cached always-arm answers.
  v1      frozen v1 tier map. The held-out answers are the recorded routed run (routed.json), which really happened.
  v2      frozen v2 policy over the recorded Decider labels, answered from the cached always-arm answers.
  v3      frozen lambda rule (gold or judge source, five dial points), same labels and answers as v2.
  v4      the cascade (internal id "cascade"). No recorded held-out run; listed, not available.

Verification (raises SystemExit on any disagreement, so the server refuses to start):
  v1      accuracy, cost, n, mix, p50 and Wilson interval against data/<ds>/heldout_<ds>.result.json
  v2      router_replay.replay("v2") (check_v2) and the engine rows against each other and the stored p50 / Wilson
  v3      router_replay.replay("v3") per dial point (in server.build_curve) and the engine rows against it
  static  no committed file: internal consistency, and equality with the committed always-<model> arm it points at
"""
from __future__ import annotations

import math
from functools import lru_cache

from routing_demo.routers import live_routers as lr
from routing_demo.routers import router_replay as rr

DATA = rr.DATA
ARMS = rr.ARMS
SOURCES = ("gold", "judge")
POINTS = rr.POINTS
LABELS = dict(rr.DATASETS)
DEFAULT_ROUTER = "v3"
INTERNAL_ID = {"v4": "cascade"}  # the web layer says v4; the rest of the repo keeps "cascade"

CASCADE_REASON = ("No recorded held-out run exists for the cascade. It needs paid tuning; see demo/LIVE-RUNS.md.")

# Status of each version, in one place. The page renders these strings from /api/versions, and demo/DEMO.md and demo/README.md
# carry the same wording (tests/test_web_live_decider.py checks that they do). Facts come from the frozen files and
# BENCHMARK.md: v3 is "the current router" there; v1 and v2 are "carried alongside" it, unchanged; README headline is v3.
STATUS_FIELDS = (("what", "What it is"), ("frozen", "What is frozen"), ("numbers", "Where its numbers come from"),
                 ("selectable", "What you can select"), ("live", "What a live run does"), ("role", "Status"))
_NOT_SELECTABLE = "The tier map is not selectable: it is frozen per category and dataset, and changing it would be a different router."
_LIVE_TIER = ("A live run classifies the request with the local Decider using {crit}, applies the frozen tier map to that label, "
              "and runs the chosen model on Bedrock. The recorded and the live label are shown side by side; with the Decider switch off, it uses the recorded label.")
STATUS = {
    "static": {
        "what": "One fixed model per dataset, chosen on dev data only. No category, no Decider.",
        "frozen": "The model per dataset, in data/live/static.frozen.json (hash-checked) when present.",
        "numbers": "Computed here from the cached always-arm answers. No committed result file exists for it, so it is marked computed.",
        "selectable": "Nothing: there is no parameter.",
        "live": "A live run sends the request to the fixed model on Bedrock. Nothing is classified, so the Decider switch does not apply.",
        "role": "A baseline for comparison, not a candidate router.",
    },
    "v1": {
        "what": "The first category router. Criteria were derived from 40 dev prompts per dataset. The Decider sorts a request into a category and a tier map sends each category to Luna or to Opus.",
        "frozen": "Per dataset, before the held-out read: the criteria file (data/criteria.<ds>.json, ARC criteria.arc.v2.json), the tier map per category (always_small = Luna, always_large = Opus, with its dev counts) and the router hash in data/frozen_router.<ds>.json (ARC frozen_router.arc.v2.json). A category outside the map goes to Opus.",
        "numbers": "Committed held-out results from a real routed run: data/<ds>/heldout_<ds>.result.json, from the answers that run produced (routed.json). The page recomputes them and checks them against those files at startup.",
        "selectable": _NOT_SELECTABLE,
        "live": _LIVE_TIER.format(crit="v1's own criteria file"),
        "role": "Superseded by v3. BENCHMARK.md names v3 the current router and keeps v1 alongside, unchanged; the README headline results are v3. It is here for comparison.",
    },
    "v2": {
        "what": "The second category router. Criteria v3 were derived from 150 dev items per dataset together with each item's dev outcome. The same Luna-or-Opus tier map as v1, with a margin rule (Opus only if it beats Luna on a category by more than max(1, 5% of the category)).",
        "frozen": "Per dataset, before the Decider labelled any held-out item: the criteria file (data/criteria.<ds>.v3.r<round>.json, shared with v3), the tier map per category and the router hash in data/frozen_router.<ds>.router_v2.json.",
        "numbers": "A replay of the frozen rule over the cached always-Luna and always-Opus held-out answers (no new held-out call), checked by router_replay.check_v2 against data/<ds>/heldout_<ds>.result.v2.json. It is not a separate live run.",
        "selectable": _NOT_SELECTABLE,
        "live": _LIVE_TIER.format(crit="the v3 criteria file (the one v2 was frozen with)"),
        "role": "Superseded by v3. BENCHMARK.md names v3 the current router and keeps v2 alongside, unchanged; the README headline results are v3. It is here for comparison.",
    },
    "v3": {
        "what": "The Decider labels the request and a lambda rule over Luna, Sonnet and Opus picks one model per category. Lambda is the most you would pay, in dollars per 1,000 answers, for one more accuracy point.",
        "frozen": "Per dataset, before any v3 held-out read: the rule for each dial position (L50 to L86) and tuning source (gold or judge), in data/frozen_router.<ds>.router_v3.json, with its hash. It uses the v3 criteria file.",
        "numbers": "A replay over the cached Luna, Sonnet and Opus held-out answers, read once, checked by router_replay.check_v3 against data/<ds>/heldout_<ds>.result.v3.json for every dataset, source and point.",
        "selectable": "The dial position (L50 to L86) and the tuning source. Each position is a separate frozen rule.",
        "live": "A live run classifies the request with the local Decider using the v3 criteria file, applies the frozen rule for the chosen dial position, and runs the chosen model on Bedrock. The recorded and the live label are shown side by side.",
        "role": "The current router and the one behind the headline results in the README and BENCHMARK.md.",
    },
    "v4": {
        "what": "A cascade: Luna answers first and a check decides whether to escalate to Sonnet, then Opus.",
        "frozen": "Nothing: it has no frozen held-out run.",
        "numbers": "None recorded. It needs paid tuning (see demo/LIVE-RUNS.md).",
        "selectable": "Not selectable.",
        "live": "Not available.",
        "role": "Listed so the gap is visible; not part of the results.",
    },
}

REGISTRY = (
    {
        "id": "static", "label": "Static", "short": "Static",
        "what": "A fixed model per dataset, frozen before the held-out read. There is no category and no Decider.",  # replaced from the frozen config
        "how": "Every request of a dataset goes to that dataset's model.",
        "scope": "Nine datasets, 2,697 held-out requests.",
        "artefacts": ["routers/live_routers.py: freeze_static (computed with write=False; dev answers only)", "data/live/static.frozen.json (read when present and hash-valid)"],
        "params": [], "available": True, "reason": None,
        "verified": False, "basis": "computed from cached answers",
        "verification": ("No committed held-out result file exists for this version. Its numbers are computed here from the cached "
                         "always-arm answers; they equal the committed always-<model> arm of the model it points at."),
    },
    {
        "id": "v1", "label": "v1", "short": "v1",
        "what": ("First category router. Criteria were derived from 40 dev prompts per dataset. The Decider sorts a request into "
                 "a category and a frozen tier map sends each category to Luna or to Opus. Its held-out answers were run live at the time."),
        "how": ("Per predicted category the dev pass counts of Luna and Opus fix a policy (always_small: Luna, always_large: Opus). "
                "A category outside the policy goes to Opus."),
        "scope": "Nine datasets, 2,697 held-out requests.",
        "artefacts": ["data/frozen_router.<ds>.json (ARC: frozen_router.arc.v2.json)", "data/criteria.<ds>.json (ARC: criteria.arc.v2.json)",
                      "data/<ds>/heldout_<ds>/routed.json (ARC: routed.arc_v2.json)",
                      "data/<ds>/heldout_<ds>.result.json (ARC: heldout_arc.result.arc_v2.json)"],
        "params": [], "available": True, "reason": None,
        "verified": True, "basis": "checked against the committed held-out result files",
        "verification": "Accuracy, cost, n, routing mix, p50 and Wilson interval equal data/<ds>/heldout_<ds>.result.json for all nine datasets.",
    },
    {
        "id": "v2", "label": "v2", "short": "v2",
        "what": ("Same Luna-or-Opus tier map as v1, built on 150 dev items per dataset with criteria (v3 criteria) derived from dev outcomes. "
                 "Its routed answers reuse the cached always-arm answers, so replaying it costs $0."),
        "how": ("The Decider labels a request, the frozen policy for that category names Luna or Opus. A category outside the policy "
                "goes to Opus."),
        "scope": "Nine datasets, 2,697 held-out requests.",
        "artefacts": ["data/frozen_router.<ds>.router_v2.json", "data/criteria.<ds>.v3.r<round>.json",
                      "data/router_decisions.v2.r<round>.heldout_<ds>.json", "data/<ds>/heldout_<ds>.result.v2.json"],
        "params": [], "available": True, "reason": None,
        "verified": True, "basis": "checked against the committed held-out result files",
        "verification": "router_replay.check_v2 against data/<ds>/heldout_<ds>.result.v2.json, plus the stored p50 and Wilson interval.",
    },
    {
        "id": "v3", "label": "v3", "short": "v3",
        "what": ("The Decider labels each request, and a lambda rule over three models (Luna, Sonnet, Opus) picks one model per category. "
                 "Lambda is the most you would pay, in dollars per 1,000 answers, for one more accuracy point. Five dial positions, L50 to L86, "
                 "tuned on gold labels or on an LLM judge."),
        "how": ("Score of a model in a category = dev accuracy gain over Luna minus extra cost converted to points at lambda. "
                "The highest score wins; ties go to the cheaper model. Categories with fewer than 5 dev requests use the dataset-level choice."),
        "scope": "Nine datasets, 2,697 held-out requests.",
        "artefacts": ["data/frozen_router.<ds>.router_v3.json", "data/<ds>/heldout_<ds>.result.v3.json"],
        "params": ["source", "point"], "available": True, "reason": None,
        "verified": True, "basis": "checked against the committed held-out result files",
        "verification": "router_replay.check_v3 for every dataset, source and dial position against data/<ds>/heldout_<ds>.result.v3.json.",
    },
    {
        "id": "v4", "label": "v4 (cascade)", "short": "v4",
        "what": ("Cascade: Luna answers first, a check decides whether to escalate to Sonnet and then Opus, so the model is chosen per item "
                 "at run time. It is not a frozen-policy router, and it has no recorded held-out results yet."),
        "how": "Luna, then a check, then Sonnet, then a check, then Opus.",
        "scope": "None recorded.",
        "artefacts": [], "params": [], "available": False, "reason": CASCADE_REASON,
        "verified": False, "basis": "no recorded run", "verification": CASCADE_REASON,
    },
)
BY_ID = {v["id"]: v for v in REGISTRY}
ROUTERS = tuple(v["id"] for v in REGISTRY if v["available"])  # the ones that can be routed and aggregated


def _static_text() -> tuple[str, str]:
    """What the static router is, read from its frozen config so the text cannot drift from the code that freezes it."""
    st = _static()
    arms = sorted(set(st["policy"].values()))
    if len(arms) == 1:
        name = {"luna": "Luna", "sonnet": "Sonnet", "opus": "Opus"}[arms[0]]
        return (f"Every request of every dataset goes to {name}, the safe model without knowing the traffic. There is no category and no Decider, so its numbers equal always-{name}. Rule in the frozen config: {st['rule']}.",
                f"One fixed model ({name}); nothing is decided per request.")
    tol = st.get("tolerance_pp")
    return (f"One fixed model per dataset, chosen on dev data only. Rule in the frozen config: {st['rule']}. There is no category and no Decider.",
            "Every request of a dataset goes to that dataset's model." + (f" The choice is within {tol} points of the best dev pass rate." if tol else ""))


def registry() -> dict:
    out = []
    for v in REGISTRY:
        v = dict(v)
        v["status"] = [{"key": k, "title": t, "text": STATUS[v["id"]][k]} for k, t in STATUS_FIELDS]
        if v["id"] == "static":
            v["what"], v["how"] = _static_text()
        out.append(v)
    return {"default": DEFAULT_ROUTER, "versions": out}


def check_router(name: str) -> str:
    """Whitelist a router id for the API. v4 is known but not available."""
    v = BY_ID.get(name)
    if v is None:
        raise ValueError("bad router")
    if not v["available"]:
        raise ValueError(f"router {name} is not available: {v['reason']}")
    return name


# ----------------------------------------------------------------------------- small numeric helpers
def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(b))


def pctl(xs: list, q: float) -> float:
    """Linear-interpolation percentile; reproduces the p50 stored in the committed result files."""
    s = sorted(xs)
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (k - lo)


def wilson(q: float, n: int, z: float = 1.96) -> list[float]:
    c = (q + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(q * (1 - q) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [c - h, c + h]


# ----------------------------------------------------------------------------- cached inputs
@lru_cache(maxsize=None)
def frozen_v3(ds: str) -> dict:
    return rr.load_json(DATA / f"frozen_router.{ds}.router_v3.json")


@lru_cache(maxsize=None)
def _answers(ds: str) -> dict:
    return rr.answers(ds)


@lru_cache(maxsize=None)
def _decisions(ds: str) -> dict:
    return rr.decisions(ds, rr.criteria_round(ds))


@lru_cache(maxsize=None)
def _ids(ds: str) -> tuple:
    return tuple(rr.heldout_ids(ds))


def v1_files(ds: str) -> dict:
    arc = ds == "arc"
    return {
        "frozen": DATA / ("frozen_router.arc.v2.json" if arc else f"frozen_router.{ds}.json"),
        "criteria": DATA / ("criteria.arc.v2.json" if arc else f"criteria.{ds}.json"),
        "routed": DATA / ds / f"heldout_{ds}" / ("routed.arc_v2.json" if arc else "routed.json"),
        "result": DATA / ds / ("heldout_arc.result.arc_v2.json" if arc else f"heldout_{ds}.result.json"),
    }


@lru_cache(maxsize=None)
def _v1_frozen(ds: str) -> dict:
    return rr.load_json(v1_files(ds)["frozen"])


@lru_cache(maxsize=None)
def _v1_routed(ds: str) -> dict:
    return rr.load_json(v1_files(ds)["routed"])


@lru_cache(maxsize=None)
def _v2_frozen(ds: str) -> dict:
    return rr.load_json(DATA / f"frozen_router.{ds}.router_v2.json")


@lru_cache(maxsize=None)
def _static() -> dict:
    """The frozen static config. The on-disk file (hash-valid) wins, so the UI matches the live runs, which read it through
    load_static(); only when it is absent is the config computed from dev answers (freeze_static(write=False))."""
    try:
        frozen, source = lr.load_static(), "data/live/static.frozen.json"
    except SystemExit as e:
        if "missing" not in str(e):
            raise  # a file that exists but fails its hash is an error, not a reason to fall back
        frozen, source = lr.freeze_static(write=False), "computed by freeze_static(write=False)"
    ev = frozen.get("dev_evidence") or frozen.get("dev_evidence_reference_only") or {}
    return {**frozen, "dev_evidence": ev, "config_source": source, "tolerance_pp": getattr(lr, "STATIC_TOLERANCE_PP", None)}


def criteria_path(router: str, ds: str):
    """The criteria file the local Decider uses for this version, for a custom request."""
    if router == "v1":
        return v1_files(ds)["criteria"]
    return DATA / f"criteria.{ds}.v3.r{rr.criteria_round(ds)}.json"  # v2 and v3 share the v3 criteria


# ----------------------------------------------------------------------------- rules (one per version and dataset)
class Rule:
    """The frozen v3 rule for one dataset, source and dial position."""

    router = "v3"

    def __init__(self, ds: str, source: str, point: str):
        router = frozen_v3(ds)["router"]
        self.lam = router["lambda_usd_per_1000_answers_per_point"][point]
        block = router["routers"][source][point]
        self.policy, self.dataset_choice = block["policy"], block["dataset_level_choice"]
        self.evidence = router["dev_evidence"][source]

    @property
    def categories(self) -> list:
        return list(self.evidence)

    def scores(self, cat: str) -> dict:
        e = self.evidence[cat]
        s = {"luna": 0.0}
        for m in ("sonnet", "opus"):
            s[m] = e[f"dq_{m}"] - (0.0 if self.lam is None else 1000.0 * e[f"dc_{m}_usd"] / self.lam)
        return s

    def pick(self, cat: str) -> tuple[str, str, dict | None, int | None]:
        """(model, reason, per-model scores, dev items in the category). Same decision as router_replay."""
        ev = self.evidence.get(cat)
        if ev is None:
            return "opus", "unknown_category", None, None
        if ev["n"] < 5:
            return self.dataset_choice, "thin_category", self.scores(cat), ev["n"]
        return self.policy[cat], "rule", self.scores(cat), ev["n"]

    def info(self, cat) -> None:
        return None


class TierRule:
    """The frozen v1 or v2 tier map for one dataset: per category, Luna or Opus."""

    lam = None

    def __init__(self, router: str, ds: str):
        self.router = router
        frozen = _v1_frozen(ds) if router == "v1" else _v2_frozen(ds)
        self.table = frozen["router"]["policy_by_predicted_type"]
        self.sha = frozen["router_config_sha256"]
        self.not_in_policy = frozen["router"].get("type_not_in_policy")

    @property
    def categories(self) -> list:
        return list(self.table)

    def info(self, cat) -> dict | None:
        e = self.table.get(cat)
        if e is None:
            return None
        ev = e.get("dev_evidence") or {}
        return {"policy": e["policy"], "reason": e.get("reason"), "dev_n": ev.get("dev_n"),
                "dev_luna_pass": ev.get("dev_luna_pass"), "dev_opus_pass": ev.get("dev_opus_pass")}

    def pick(self, cat) -> tuple[str, str, None, int | None]:
        e = self.table.get(cat)
        if e is None:
            return "opus", "unknown_category", None, None  # type_not_in_policy: strong
        return rr.v2_arm(self.table, cat), "policy", None, (e.get("dev_evidence") or {}).get("dev_n")


class StaticRule:
    router = "static"
    lam = None
    categories: list = []

    def __init__(self, ds: str):
        s = _static()
        self.arm = s["policy"][ds]
        self.evidence = s["dev_evidence"][ds]

    def info(self, cat=None) -> dict:
        return {"arm": self.arm, "n_dev": self.evidence["n_dev"], "dev_pass_rate": self.evidence["dev_pass_rate"]}

    def pick(self, cat=None):
        return self.arm, "static", None, None


def rule_for(router: str, ds: str, source: str = "gold", point: str = "L50"):
    if router == "v3":
        return Rule(ds, source, point)
    if router in ("v1", "v2"):
        return TierRule(router, ds)
    if router == "static":
        return StaticRule(ds)
    raise ValueError("bad router")


# ----------------------------------------------------------------------------- the engine
def route_items(router: str, ds: str, source: str = "gold", point: str = "L50") -> dict:
    """item id -> {arm, pred, conf, why, scores, dev_n, info, used}, in sorted id order, for every held-out item.

    `used` is the answer record behind the chosen arm: for v1 the routed.json record (that run really happened),
    otherwise the cached always-arm answer. source and point matter for v3 only.
    """
    check_router(router)
    if router != "v3":
        source, point = "gold", "L50"
    return _route_items(router, ds, source, point)


@lru_cache(maxsize=None)
def _route_items(router: str, ds: str, source: str, point: str) -> dict:
    ids, ans = _ids(ds), _answers(ds)
    rule = rule_for(router, ds, source, point)
    out = {}
    if router == "v1":
        routed = _v1_routed(ds)
        for i in ids:
            r = routed[i]
            arm = lr.ARM_OF_CELL[r["cell"]]
            pick = rule.pick(r["pred"])
            if pick[0] != arm:
                raise SystemExit(f"{ds} {i}: recorded v1 cell {r['cell']} disagrees with the frozen v1 policy for {r['pred']}")
            out[i] = {"arm": arm, "pred": r["pred"], "conf": r.get("conf"), "why": pick[1], "scores": None, "dev_n": pick[3],
                      "info": rule.info(r["pred"]), "used": r}
        return out
    dec = _decisions(ds) if router != "static" else None
    for i in ids:
        if dec is not None:
            if i not in dec:
                raise SystemExit(f"{ds}: no v2 decision for {i}")
            pred, conf = dec[i]["pred"], dec[i].get("conf")
        else:
            pred = conf = None
        arm, why, scores, dev_n = rule.pick(pred)
        out[i] = {"arm": arm, "pred": pred, "conf": conf, "why": why, "scores": scores, "dev_n": dev_n,
                  "info": rule.info(pred), "used": ans[arm][i]}
    return out


# ----------------------------------------------------------------------------- aggregates
def _arm_stats(ds: str) -> dict:
    ans, ids = _answers(ds), _ids(ds)
    return {a: {"accuracy": sum(bool(ans[a][i]["pass"]) for i in ids) / len(ids),
                "usd": sum(float(ans[a][i]["cost_usd"]) for i in ids)} for a in ARMS}


def row_for(router: str, ds: str, source: str = "gold", point: str = "L50") -> dict:
    """One per-dataset row, same keys as server.build_curve rows."""
    recs = route_items(router, ds, source, point)
    ids = _ids(ds)
    n = len(ids)
    k = sum(bool(recs[i]["used"]["pass"]) for i in ids)
    usd = sum(float(recs[i]["used"]["cost_usd"]) for i in ids)
    mix = {a: sum(recs[i]["arm"] == a for i in ids) for a in ARMS}
    arms = _arm_stats(ds)
    return {
        "dataset": ds, "label": LABELS[ds], "n": n, "accuracy": k / n, "routed_usd": usd,
        "p50_ms": pctl([float(recs[i]["used"]["latency_ms"]) for i in ids], 0.5), "wilson95": wilson(k / n, n),
        "mix": mix, "cost_saved_pct_vs_opus": 100.0 * (arms["opus"]["usd"] - usd) / arms["opus"]["usd"], "arms": arms,
    }


def pool(rows: list) -> dict:
    """Mean of per-dataset accuracy, sum of cost. Same arithmetic as server.build_curve."""
    k = len(rows)
    pooled = {
        "accuracy": sum(x["accuracy"] for x in rows) / k,
        "usd": sum(x["routed_usd"] for x in rows),
        "mix": {m: sum(x["mix"][m] for x in rows) for m in ARMS},
    }
    opus_acc = sum(x["arms"]["opus"]["accuracy"] for x in rows) / k
    opus_usd = sum(x["arms"]["opus"]["usd"] for x in rows)
    sonnet_acc = sum(x["arms"]["sonnet"]["accuracy"] for x in rows) / k
    sonnet_usd = sum(x["arms"]["sonnet"]["usd"] for x in rows)
    pooled["points_below_opus"] = 100 * (opus_acc - pooled["accuracy"])
    pooled["cost_saved_vs_opus_pct"] = 100 * (opus_usd - pooled["usd"]) / opus_usd
    pooled["points_vs_sonnet"] = 100 * (pooled["accuracy"] - sonnet_acc)
    pooled["cost_vs_sonnet_pct"] = 100 * (pooled["usd"] - sonnet_usd) / sonnet_usd
    return pooled


def _same_arms(row: dict, ds: str) -> None:
    """The always-arm numbers computed from the cached answers must equal the committed ones."""
    stored = rr.load_json(DATA / ds / f"heldout_{ds}.result.v3.json")["arms"]
    for a in ARMS:
        if not _close(row["arms"][a]["accuracy"], stored[a]["pass_rate"]) or not _close(row["arms"][a]["usd"], stored[a]["answers_usd"]):
            raise SystemExit(f"{ds}: cached {a} answers do not match heldout_{ds}.result.v3.json")


def verify_row(router: str, row: dict) -> None:
    ds = row["dataset"]
    _same_arms(row, ds)
    n = row["n"]
    if sum(row["mix"].values()) != n:
        raise SystemExit(f"{ds} {router}: routing mix does not sum to n")
    if router == "v1":
        f = v1_files(ds)
        stored = rr.load_json(f["result"])
        arm = stored["arms"]["routed"]
        cells = stored["routing_split"]["cell"]
        split = {a: cells.get(c, 0) for c, a in lr.ARM_OF_CELL.items()}
        if (stored["n"] != n or not _close(row["accuracy"], arm["pass_rate"]) or not _close(row["routed_usd"], arm["answers_usd"])
                or split != row["mix"] or not _close(row["p50_ms"], arm["p50_ms"])
                or any(not _close(a, b) for a, b in zip(row["wilson95"], arm["wilson95"]))):
            raise SystemExit(f"{ds}: v1 replay does not match {f['result'].name}")
        if stored["router_config_sha256"] != _v1_frozen(ds)["router_config_sha256"]:
            raise SystemExit(f"{ds}: frozen v1 hash does not match {f['result'].name}")
    elif router == "v2":
        stored = rr.load_json(DATA / ds / f"heldout_{ds}.result.v2.json")["arms"]["routed_v2"]
        if (not _close(row["p50_ms"], stored["p50_ms"]) or any(not _close(a, b) for a, b in zip(row["wilson95"], stored["wilson95"]))):
            raise SystemExit(f"{ds}: v2 p50 or Wilson interval does not match heldout_{ds}.result.v2.json")
    elif router == "static":
        arm = _static()["policy"][ds]
        stored = rr.load_json(DATA / ds / f"heldout_{ds}.result.v3.json")["arms"][arm]
        if (row["mix"][arm] != n or not _close(row["accuracy"], stored["pass_rate"]) or not _close(row["routed_usd"], stored["answers_usd"])):
            raise SystemExit(f"{ds}: static numbers differ from the committed always-{arm} arm")


def _meta(router: str) -> dict:
    v = BY_ID[router]
    return {"id": v["id"], "label": v["label"], "verified": v["verified"], "basis": v["basis"], "verification": v["verification"]}


@lru_cache(maxsize=None)
def version_rows(router: str) -> dict:
    """Per-dataset rows and pooled totals for static, v1 or v2 (fixed operating point), verified before they are returned."""
    if router not in ("static", "v1", "v2"):
        raise ValueError("bad router")
    rows = []
    for ds, _ in rr.DATASETS:
        row = row_for(router, ds)
        verify_row(router, row)
        rows.append(row)
    if router == "v2":  # the replay raises SystemExit if a row disagrees with the committed v2 result
        for got, want in zip(rows, rr.replay("v2")["rows"]):
            if (got["dataset"] != want["dataset"] or not _close(got["accuracy"], want["accuracy"])
                    or not _close(got["routed_usd"], want["routed_usd"]) or got["mix"] != {a: want[a] for a in ARMS}):
                raise SystemExit(f"{got['dataset']}: v2 engine and router_replay disagree")
    return {**_meta(router), "rows": rows, "pooled": pool(rows)}


def verify_v3_against_engine(curve: dict, source: str) -> None:
    """The engine's v3 rows must equal the committed-and-replayed curve rows (accuracy, cost, mix)."""
    for point, cur in curve.items():
        for want in cur["rows"]:
            got = row_for("v3", want["dataset"], source, point)
            if (not _close(got["accuracy"], want["accuracy"]) or not _close(got["routed_usd"], want["routed_usd"])
                    or got["mix"] != want["mix"] or not _close(got["p50_ms"], want["p50_ms"])):
                raise SystemExit(f"{want['dataset']} v3 {source}.{point}: engine and committed replay disagree")


def fixed_arms() -> dict:
    """Always-Luna / Sonnet / Opus, per dataset and pooled, straight from the committed result files."""
    out = {a: {"rows": []} for a in ARMS}
    for ds, label in rr.DATASETS:
        res = rr.load_json(DATA / ds / f"heldout_{ds}.result.v3.json")
        for a in ARMS:
            x = res["arms"][a]
            out[a]["rows"].append({"dataset": ds, "label": label, "n": res["n"], "accuracy": x["pass_rate"], "usd": x["answers_usd"],
                                   "p50_ms": x["p50_ms"], "wilson95": wilson(x["pass_rate"], res["n"])})
    for a in ARMS:
        rows = out[a]["rows"]
        out[a]["pooled"] = {"accuracy": sum(r["accuracy"] for r in rows) / len(rows), "usd": sum(r["usd"] for r in rows),
                            "p50_ms_mean": sum(r["p50_ms"] for r in rows) / len(rows)}
    return out
