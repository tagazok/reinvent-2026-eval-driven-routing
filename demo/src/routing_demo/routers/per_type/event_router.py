"""Event-driven router: the routing state is a projection of the event log (events.py), maintained by consumers.

Per request (one publish per arrow; see events.SCHEMA):
  Decider (type, confidence) -> RequestRouted (policy of that type picks the tier) -> AnswerProduced
    dynamic policy : sampled answers -> JudgmentRecorded(judge=learning, used_for=learning)
                     -> ThresholdConsumer[type] -> PolicyUpdated(field=threshold, reason)
    cascade policy : every cheap answer -> JudgmentRecorded(used_for=escalation); fail -> Escalated -> AnswerProduced
    harness        : JudgmentRecorded(judge=final, used_for=score) = GPT-5.6 Sol final vote, for scoring and audit;
                     no consumer of the router subscribes to it (labels never reach routing).
  At start (and whenever re-measured): AgreementMeasured(type, learning judge vs Sol on DEV) -> GateConsumer
    -> GateChanged: a type below the 85% gate may not use a judge-dependent policy (dynamic, cascade); it falls back
    to the static rule (DECISIONS.md 18).

Policies per request type ("router per conversation type"): always_small | always_large | static | static:<T> |
dynamic | cascade. `policy_by_type` maps each Decider type to one of them.

The decision rule and the controller update are dynamic_router.DynamicRouter's (same RNG stream, same numbers as
simulate.py). Offline replay (`Recorded`) reads cached dev answers + verdicts: zero model calls.

  uv run python -m routing_demo.routers.per_type.event_router replay --set dev            # sanity check vs simulate.py, writes data/events/*.jsonl
  uv run python -m routing_demo.routers.per_type.event_router coverage --set dev          # are both tiers + both judges recorded for every item?
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from dataclasses import dataclass, replace

from routing_demo.core import evalsets
from routing_demo.routers.per_type.dynamic_router import DynamicRouter, Params
from routing_demo.routers.per_type.events import EventBus, EventLog

EVENTS_DIR = evalsets.DATA_DIR / "events"
TYPES = ["faq", "extraction", "reasoning", "out_of_scope"]
JUDGE_DEPENDENT = ("dynamic", "cascade")
SLICE_TYPE = {"faq": "faq", "extraction": "extraction", "reasoning": "reasoning", "out_of_scope": "out_of_scope"}


# ------------------------------------------------------------------ recorded data (offline replay, $0)
class Recorded:
    """Cached answers (benchmark.<set>.json: text, cost, Sol final vote) + learning-judge verdicts
    (learning_judge.<set>.json, keyed id:tier, judged with the Decider-predicted type)."""

    def __init__(self, set_name: str, strict_type: bool = True, bench: dict | None = None, lj: dict | None = None):
        from routing_demo.routers.per_type import learning_judge
        self.set = set_name
        self.bench = bench if bench is not None else json.loads(evalsets.BENCHMARK_OUT[set_name].read_text())
        self.lj = lj if lj is not None else json.loads(learning_judge.LJ_OUT[set_name].read_text())
        self.strict = strict_type
        from routing_demo.core.models import CONFIG
        self.model_id = {t: m["id"] for t, m in CONFIG["models"].items()}
        self.lj_id = CONFIG["learning_judge"]["id"]
        self.final_id = CONFIG["judge"]["id"]

    def answer(self, rid: str, tier: str) -> dict:
        b = self.bench.get(f"{rid}:{tier}")
        if b is None:
            raise SystemExit(f"no recorded answer {rid}:{tier} (offline replay never calls a model)")
        return b

    def final(self, rid: str, tier: str) -> bool:
        return bool(self.answer(rid, tier)["pass"])

    def learning(self, rid: str, tier: str, type_: str) -> tuple[bool, float]:
        e = self.lj.get(f"{rid}:{tier}")
        if e is None or (self.strict and e.get("type") != type_):
            raise SystemExit(f"no recorded learning-judge verdict {rid}:{tier} for type {type_}")
        return bool(e["pass"]), float(e.get("cost_usd") or 0.0)


def coverage(set_name: str, tiers=("small", "large")) -> dict:
    """Which (item, tier) answers / Sol verdicts / learning-judge verdicts are missing for an offline replay."""
    from routing_demo.routers.per_type import learning_judge
    rows = evalsets.load(set_name)
    bench = json.loads(evalsets.BENCHMARK_OUT[set_name].read_text())
    lj = json.loads(learning_judge.LJ_OUT[set_name].read_text()) if learning_judge.LJ_OUT[set_name].exists() else {}
    keys = [f"{r['id']}:{t}" for r in rows for t in tiers]
    miss_a = [k for k in keys if k not in bench]
    miss_s = [k for k in keys if k in bench and not isinstance(bench[k].get("pass"), bool)]
    miss_l = [k for k in keys if k not in lj or lj[k].get("pass") is None]
    return {"set": set_name, "items": len(rows), "tiers": list(tiers), "answers": len(keys),
            "missing_answers": miss_a, "missing_final_verdicts": miss_s, "missing_or_unparseable_learning": miss_l,
            "complete": not (miss_a or miss_s or miss_l)}


# ------------------------------------------------------------------ the projection
@dataclass
class Route:
    tier: str
    policy: str
    judge: bool
    weight: float


class EventRouter:
    """Routing state = thresholds (DynamicRouter) + gate + policy per type. Changed only by consuming events."""

    def __init__(self, params: Params, policy_by_type: dict[str, str], static_t: float, bus: EventBus,
                 rng: random.Random, min_agreement: float = 0.85, min_n: int = 20, require_agreement: bool = True):
        self.dyn = DynamicRouter(replace(params, static_types={}), rng)
        self.policy = {k: policy_by_type.get(k, "static") for k in params.types}
        self.static_t = static_t
        self.bus = bus
        self.min_agreement, self.min_n = min_agreement, min_n
        # no measured agreement yet -> judge-dependent policies are not allowed (unless the gate is switched off)
        self.learning = {k: not require_agreement for k in params.types}
        self.step = 0
        self._sync_static()
        bus.subscribe("AgreementMeasured", self.on_agreement)
        for k in params.types:
            bus.subscribe("JudgmentRecorded", self._threshold_consumer(k))

    # ---- consumers
    def _threshold_consumer(self, k: str):
        def handle(ev: dict) -> None:
            if ev["type"] != k or ev["judge"] != "learning" or ev["used_for"] != "learning":
                return   # final-vote (Sol) and escalation verdicts never move a threshold
            if self.effective(k) != "dynamic":
                return
            old = self.dyn.t[k]
            self.dyn.feedback(k, ev["tier"], ev["verdict"], ev["weight"])
            new = self.dyn.t[k]
            if new != old:
                q = self.dyn.quality(k)
                floor = self.dyn.p.floor_by_type.get(k, self.dyn.p.floor)
                why = (f"learning-judge window quality {q:.2f} < floor {floor:.2f}" if new > old else
                       f"learning-judge window quality {q:.2f} > floor {floor:.2f} + margin {self.dyn.p.margin:.2f}")
                self.bus.publish("PolicyUpdated", type=k, step=ev["step"], field="threshold", old=old, new=new,
                                 reason=f"{why} (n={len(self.dyn.win[k])})" +
                                        (" [clamped at t_max]" if new == self.dyn.p.t_max else ""))
        return handle

    def on_agreement(self, ev: dict) -> None:
        """Gate per type. A judge in the final judge's family (Sol = OpenAI) needs AgreementMeasured vs Sol AND vs the
        cross-family checker (DeepSeek V3.2); the gate uses the minimum (and the smaller n). Until both are in, closed."""
        from routing_demo.routers.per_type import learning_judge
        from routing_demo.core.models import CONFIG
        k = ev["type"]
        if k not in self.learning:
            return
        self._agr = getattr(self, "_agr", {})
        self._agr.setdefault((k, ev["judge_id"]), {})[ev["reference_id"]] = ev
        refs = [CONFIG["judge"]["id"]] + ([CONFIG["cross_family_check"]["id"]]
                                          if learning_judge.needs_cross(ev["judge_id"]) else [])
        got = self._agr[(k, ev["judge_id"])]
        have = [got[r] for r in refs if r in got]
        if len(have) < len(refs):
            ok = False
            why = (f"{ev['judge_id']} is in the final judge's family: awaiting agreement vs "
                   f"{', '.join(r for r in refs if r not in got)}")
        else:
            agr, n = min(h["agreement"] for h in have), min(h["n"] for h in have)
            ok = n >= self.min_n and agr >= self.min_agreement
            why = ("learning judge " + ("min(" if len(refs) > 1 else "") +
                   ", ".join(f"vs {h['reference_id']} {h['agreement']:.1%}" for h in have) +
                   (")" if len(refs) > 1 else "") + f" on {ev['set']}: {agr:.1%} (n={n}) "
                   f"{'>=' if ok else '<'} gate {self.min_agreement:.0%}")
        first = not getattr(self, "_seen", set()).__contains__(k)
        self._seen = getattr(self, "_seen", set()) | {k}
        if ok != self.learning[k] or first:
            self.learning[k] = ok
            self._sync_static()
            self.bus.publish("GateChanged", type=k, step=self.step, learning=ok,
                             reason=why + ("" if ok else f"; {self.policy[k]} -> static rule"
                                           if self.policy[k] in JUDGE_DEPENDENT else ""))

    def _sync_static(self) -> None:
        self.dyn.p.static_types = {k: self.static_t for k in self.policy if self.effective(k) not in ("dynamic",)}

    # ---- routing
    def effective(self, k: str) -> str:
        if k not in self.policy:
            return "always_large"
        p = self.policy[k]
        return "static" if p in JUDGE_DEPENDENT and not self.learning[k] else p

    def route(self, step: int, rid: str, k: str, conf: float) -> Route:
        self.step = step
        dec = self.dyn.decide(k, conf)          # always called: identical RNG stream whatever the policies
        cheap, strong = self.dyn.p.cheap_tier.get(k, self.dyn.p.strong_tier), self.dyn.p.strong_tier
        pol = self.effective(k)
        thr, judge, weight, explored, chosen = None, False, 1.0, False, None
        if pol == "dynamic":
            tier, judge, weight, explored, chosen, thr = dec.tier, dec.judge, dec.weight, dec.explored, dec.chosen, self.dyn.t[k]
        elif pol.startswith("static"):
            thr = float(pol.split(":")[1]) if ":" in pol else self.static_t
            tier = cheap if conf >= thr else strong
        elif pol == "always_small":
            tier = cheap
        elif pol == "always_large":
            tier = strong
        elif pol == "cascade":
            tier, judge = cheap, True
        else:
            raise ValueError(f"unknown policy {pol}")
        self.bus.publish("RequestRouted", request_id=rid, step=step, type=k, confidence=round(conf, 4), policy=pol,
                         tier=tier, chosen=chosen or tier, explored=bool(explored), threshold=thr, judge=bool(judge),
                         weight=round(weight, 4))
        return Route(tier, pol, judge, weight)


# ------------------------------------------------------------------ pipeline
def publish_agreement(bus: EventBus, agreement: dict, set_name: str = "dev", judge_id: str | None = None) -> None:
    """One AgreementMeasured per type vs Sol, plus one vs the cross-family checker when the entry has it
    (agreement_vs_cross / n_cross: required for a judge in Sol's family)."""
    from routing_demo.core.models import CONFIG
    jid = judge_id or CONFIG["learning_judge"]["id"]
    for k in TYPES:
        a = agreement.get(k)
        if a and a.get("agreement_vs_sol") is not None:
            bus.publish("AgreementMeasured", type=k, judge_id=jid, reference_id=CONFIG["judge"]["id"],
                        agreement=round(a["agreement_vs_sol"], 4), n=a["n"], set=set_name)
        if a and a.get("agreement_vs_cross") is not None:
            bus.publish("AgreementMeasured", type=k, judge_id=jid, reference_id=CONFIG["cross_family_check"]["id"],
                        agreement=round(a["agreement_vs_cross"], 4), n=a.get("n_cross", a["n"]), set=set_name)


def run(rows: list[dict], decisions: dict, rec: Recorded, params: Params, static_t: float,
        policy_by_type: dict[str, str], agreement: dict | None = None, log: EventLog | None = None,
        type_source: str = "pred", rng_key: str = "dynamic") -> EventLog:
    """Drive one strategy over `rows` (fixed order) through the bus. Returns the event log (the run's only output)."""
    from routing_demo.core.models import CONFIG
    if params.feedback_delay:
        raise NotImplementedError("event pipeline delivers verdicts immediately (feedback_delay must be 0)")
    gate = CONFIG["dynamic_router"]["agreement_gate"]
    bus = EventBus(log or EventLog())
    router = EventRouter(params, policy_by_type, static_t, bus, random.Random(f"{params.seed}:{rng_key}"),
                         gate["min_agreement"], gate["min_n"], require_agreement=agreement is not None)
    if agreement is not None:
        publish_agreement(bus, agreement, judge_id=rec.lj_id)
    strong = params.strong_tier
    for step, item in enumerate(rows, 1):
        rid = item["id"]
        d = decisions[rid]
        k = d["pred"] if type_source == "pred" else SLICE_TYPE[item["slice"]]
        r = router.route(step, rid, k, d["conf"])
        tier = r.tier
        a = rec.answer(rid, tier)
        bus.publish("AnswerProduced", request_id=rid, step=step, tier=tier, model_id=rec.model_id.get(tier, tier),
                    cost_usd=float(a["cost_usd"]), latency_ms=float(a["latency_ms"]),
                    output_tokens=int(a.get("output_tokens") or 0))
        if r.policy == "cascade":
            v, c = rec.learning(rid, tier, k)
            bus.publish("JudgmentRecorded", request_id=rid, step=step, tier=tier, type=k, judge="learning",
                        judge_id=rec.lj_id, verdict=v, cost_usd=c, weight=1.0, used_for="escalation")
            if not v and tier != strong:
                bus.publish("Escalated", request_id=rid, step=step, type=k, from_tier=tier, to_tier=strong,
                            reason="learning judge: cheap answer judged incorrect")
                tier = strong
                a = rec.answer(rid, tier)
                bus.publish("AnswerProduced", request_id=rid, step=step, tier=tier, model_id=rec.model_id.get(tier, tier),
                            cost_usd=float(a["cost_usd"]), latency_ms=float(a["latency_ms"]),
                            output_tokens=int(a.get("output_tokens") or 0))
        elif r.judge:
            v, c = rec.learning(rid, tier, k)
            bus.publish("JudgmentRecorded", request_id=rid, step=step, tier=tier, type=k, judge="learning",
                        judge_id=rec.lj_id, verdict=v, cost_usd=c, weight=r.weight, used_for="learning")
        bus.publish("JudgmentRecorded", request_id=rid, step=step, tier=tier, type=k, judge="final",
                    judge_id=rec.final_id, verdict=rec.final(rid, tier), cost_usd=0.0, weight=1.0, used_for="score")
    bus.log.close()
    bus.log.final_T = dict(router.dyn.t)     # convenience for callers; also recoverable with events.fold_policy
    return bus.log


def summarize(log: EventLog, rows: list[dict] | None = None, by: str = "type") -> dict:
    """Quality and cost from the events alone. Per request: the LAST AnswerProduced is the served answer, the
    final-vote JudgmentRecorded scores it; cost = every AnswerProduced + every learning-judge JudgmentRecorded.
    by="type": routed (Decider) type; by="slice": true dataset slice (needs rows)."""
    slice_of = {r["id"]: r["slice"] for r in rows} if rows else {}
    per: dict[str, dict] = {}
    tot = {"n": 0, "pass": 0, "cand": 0.0, "judge": 0.0, "judged": 0, "escalated": 0, "explored": 0, "tiers": Counter()}
    key_of: dict[str, str] = {}
    for e in log.events:
        kind = e["event"]
        if kind == "RequestRouted":
            key_of[e["request_id"]] = e["type"] if by == "type" else slice_of[e["request_id"]]
        rid = e.get("request_id")
        if rid is None:
            continue
        g = per.setdefault(key_of[rid], {"n": 0, "pass": 0, "cand": 0.0, "judge": 0.0, "judged": 0, "escalated": 0,
                                         "explored": 0, "tiers": Counter()})
        for d in (g, tot):
            if kind == "RequestRouted":
                d["n"] += 1
                d["explored"] += e["explored"]
            elif kind == "AnswerProduced":
                d["cand"] += e["cost_usd"]
            elif kind == "JudgmentRecorded" and e["judge"] == "learning":
                d["judge"] += e["cost_usd"]
                d["judged"] += 1
            elif kind == "JudgmentRecorded" and e["judge"] == "final":
                d["pass"] += e["verdict"]
                d["tiers"][e["tier"]] += 1
            elif kind == "Escalated":
                d["escalated"] += 1
    out = {}
    for name, d in [("ALL", tot)] + sorted(per.items()):
        out[name] = {"n": d["n"], "quality": d["pass"] / d["n"] if d["n"] else None, "passes": d["pass"],
                     "cost_candidate": d["cand"], "cost_judge": d["judge"], "cost_running": d["cand"] + d["judge"],
                     "judged": d["judged"], "escalated": d["escalated"], "explored": d["explored"],
                     "tiers": dict(d["tiers"]),
                     "cheap_share": (d["n"] - d["tiers"].get("large", 0)) / d["n"] if d["n"] else None}
    out["ALL"]["T_moves"] = sum(1 for e in log.events if e["event"] == "PolicyUpdated")
    out["ALL"]["final_T"] = getattr(log, "final_T", None)
    return out


# ------------------------------------------------------------------ dev setup shared by replay + what-ifs
def dev_context(set_name: str = "dev"):
    """(stream rows, decisions, recorded data, tuned params, static T, dev agreement) for an offline replay."""
    from routing_demo.routers.per_type import learning_judge
    from routing_demo.routers.per_type import simulate
    if set_name != "dev":
        raise SystemExit("refused: offline replay / what-ifs of the event router run on the DEV set only")
    from routing_demo.core.models import CONFIG
    rows = evalsets.load("dev")
    seed = CONFIG["dynamic_router"]["seed"]
    stream = simulate.order(rows, "stream", seed)
    decisions = json.loads(simulate.DYN_DECISIONS["dev"].read_text())
    agreement = json.loads(learning_judge.AGREE_OUT["dev"].read_text())["by_pred"]
    return stream, decisions, Recorded("dev"), simulate.load_params(True, seed=seed), simulate.static_threshold(), agreement


STRATEGY_POLICIES = {
    "always_small": "always_small", "always_large": "always_large", "static": "static",
    "dynamic": "dynamic",
}


def replay_strategies(set_name: str = "dev", write: bool = True) -> dict:
    """The four simulate.py strategies through the event pipeline (gate on, as in DISCUSSION.md §8)."""
    stream, decisions, rec, params, st, agreement = dev_context(set_name)
    out = {}
    for strat, pol in STRATEGY_POLICIES.items():
        p = params
        log = EventLog(EVENTS_DIR / f"{set_name}.stream.{strat}.jsonl" if write else None, run=f"{set_name}.stream.{strat}")
        log = run(stream, decisions, rec, p, st, {k: pol for k in TYPES}, agreement, log)
        out[strat] = summarize(log)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["replay", "coverage"])
    ap.add_argument("--set", default="dev", choices=["dev", "heldout"])
    a = ap.parse_args()
    if a.cmd == "coverage":
        c = coverage(a.set)
        print(json.dumps({k: (f"{len(v)} missing: {v[:10]}" if k.startswith("missing") else v) for k, v in c.items()}, indent=1))
        return
    from routing_demo.routers.per_type import simulate
    ref_path = simulate.SIM_DIR / f"stream.{a.set}.replay.summary.json"
    ref = json.loads(ref_path.read_text())["summary"] if ref_path.exists() else {}
    res = replay_strategies(a.set)
    print(f"event-pipeline replay, {a.set} stream (offline, $0) vs simulate.py ({ref_path.name})")
    print(f"{'strategy':<15}{'quality':>9}{'ref':>9}{'cand $':>9}{'ref':>9}{'judge $':>9}{'ref':>9}{'judged':>7}{'ref':>5}  match")
    for s, v in res.items():
        a_, r = v["ALL"], ref.get(s, {})
        ok = (r and abs(a_["quality"] - r["quality"]) < 1e-9 and abs(a_["cost_candidate"] - r["cost_candidate"]) < 1e-9
              and abs(a_["cost_judge"] - r["cost_judge"]) < 1e-9 and a_["judged"] == r["judged"]
              and (r.get("final_T") is None or a_["final_T"] == r["final_T"]))
        print(f"{s:<15}{a_['quality']:>9.2%}{r.get('quality', float('nan')):>9.2%}{a_['cost_candidate']:>9.4f}"
              f"{r.get('cost_candidate', float('nan')):>9.4f}{a_['cost_judge']:>9.5f}{r.get('cost_judge', float('nan')):>9.5f}"
              f"{a_['judged']:>7}{r.get('judged', -1):>5}  {'OK' if ok else 'DIFF'}")
    print(f"event logs -> {EVENTS_DIR}/{a.set}.stream.<strategy>.jsonl")


if __name__ == "__main__":
    main()
