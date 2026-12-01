"""Dynamic router: minimum-quality floor at the lowest cost, learned online from a sampled judge.

Per request:
  1. The Decider gives a predicted type k (faq / extraction / reasoning / out_of_scope) and a confidence.
  2. Route to cheap_tier[k] if confidence >= T_k, else to strong_tier (Opus 5.5).
  3. With probability explore_rate, send the request to the OTHER tier instead (exploration), so the
     controller keeps seeing the cheap tier on low-confidence traffic and can detect recovery.
  4. After answering, the LEARNING JUDGE (learning_judge.py: a second small model from another family, not the
     Decider) scores a sample of responses. It is LABEL-FREE: it sees the request, the answer and the predicted
     type only. Sampling: a uniform judge_rate sample (inclusion probability pi = judge_rate); explored responses
     are always judged (pi = 1) when judge_explored. (The Decider-uncertainty filter of DECISIONS.md 19 was
     DROPPED on Luca's instruction, 2026-10-31 23:10 Rome; see DECISIONS.md Open items.)
     Each verdict carries weight 1/pi (inverse inclusion probability).
  5. Cheap-tier verdicts for type k go into a sliding window. Once the window has min_samples and at least
     cooldown new verdicts since the last move, the window quality is the weighted (Hajek / Horvitz-Thompson)
     mean sum(w*v)/sum(w): quality < floor -> T_k += step; quality > floor + margin -> T_k -= step.
     T_k is clamped to [t_min, t_max].
  6. Agreement gate (DECISIONS.md 18): a type whose learning judge agrees < 85% with GPT-5.6 Sol on DEV is listed
     in `static_types` {type: T}: it is routed by the static rule with that fixed T, never explored, never judged.

The controller never receives a dataset item: only (type, confidence) to decide and (type, tier, verdict) as
feedback. Dataset labels are used by the evaluation harness (simulate.py) for final scoring only.
All parameters live in config.json "dynamic_router"; all randomness comes from one seeded RNG.
"""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Params:
    types: list[str]
    cheap_tier: dict[str, str]
    strong_tier: str
    t_init: dict[str, float]
    t_min: float = 0.30
    t_max: float = 0.70
    step: float = 0.02
    floor: float = 0.90
    margin: float = 0.03
    window: int = 30
    min_samples: int = 15
    cooldown: int = 5
    judge_rate: float = 0.10
    judge_explored: bool = True
    explore_rate: float = 0.05
    feedback_delay: int = 0
    seed: int = 20261202
    latency_fallback: dict = field(default_factory=lambda: {"enabled": False})
    static_types: dict = field(default_factory=dict)   # agreement-gated types -> fixed static T
    floor_by_type: dict = field(default_factory=dict)  # optional per-type floor (learning-judge units); else floor

    @classmethod
    def from_config(cls, cfg: dict | None = None, **overrides) -> Params:
        if cfg is None:
            from routing_demo.core.models import CONFIG
            cfg = CONFIG["dynamic_router"]
        known = cls.__dataclass_fields__
        kw = {k: v for k, v in cfg.items() if k in known}
        kw.update(overrides)
        return cls(**kw)


def _features_only(type_, confidence) -> None:
    """Guard against label leakage: the controller accepts a predicted-type string and a float, nothing else
    (no dataset item, dict or object that could carry a label, a reference or an id)."""
    if not isinstance(type_, str) or isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise TypeError("DynamicRouter takes router features only: (predicted type: str, confidence: float)")


@dataclass
class Decision:
    tier: str          # tier actually used
    chosen: str        # tier the threshold rule chose (before exploration)
    explored: bool
    judge: bool        # whether this response will be sent to the label-free judge
    type: str
    confidence: float
    weight: float = 1.0  # 1 / inclusion probability of the judgement (used only if judge)
    static: bool = False  # agreement-gated type: static rule, no learning


class DynamicRouter:
    def __init__(self, params: Params, rng: random.Random | None = None):
        if params.latency_fallback.get("enabled"):
            raise NotImplementedError("latency/throttling fallback is a stub (config dynamic_router.latency_fallback)")
        self.p = params
        self.rng = rng or random.Random(params.seed)
        self.t = {k: self._clamp(params.t_init.get(k, 0.45)) for k in params.types}
        self.win = {k: deque(maxlen=params.window) for k in params.types}
        self.since = {k: 0 for k in params.types}
        self.moves: list[tuple[int, str, float, float]] = []  # (feedback #, type, old T, new T)
        self.n_feedback = 0

    def _clamp(self, t: float) -> float:
        return round(min(self.p.t_max, max(self.p.t_min, t)), 6)

    def decide(self, type_: str, confidence: float) -> Decision:
        """Routing decision from router features only. Draws exactly two random numbers per call (stable streams)."""
        _features_only(type_, confidence)
        # an unknown type has no threshold: it goes to the strong tier and is never explored
        cheap, strong = self.p.cheap_tier.get(type_, self.p.strong_tier), self.p.strong_tier
        r_explore, r_judge = self.rng.random(), self.rng.random()
        if type_ in self.p.static_types:
            tier = cheap if confidence >= self.p.static_types[type_] else strong
            return Decision(tier, tier, False, False, type_, confidence, 1.0, True)
        chosen = cheap if (type_ in self.t and confidence >= self.t[type_]) else strong
        explored = cheap != strong and r_explore < self.p.explore_rate
        tier = (strong if chosen == cheap else cheap) if explored else chosen
        if explored and self.p.judge_explored:
            judge, pi = True, 1.0
        else:
            judge, pi = r_judge < self.p.judge_rate, self.p.judge_rate
        return Decision(tier, chosen, explored, judge, type_, confidence, 1.0 / pi if pi > 0 else 0.0)

    def feedback(self, type_: str, tier: str, passed: bool, weight: float = 1.0) -> None:
        """A label-free judge verdict on one response, weighted by 1/inclusion probability.
        Only cheap-tier verdicts move T_k."""
        if not isinstance(passed, bool) or not isinstance(tier, str):
            raise TypeError("feedback takes (type, tier, judge verdict: bool, weight: float) only")
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or weight <= 0:
            raise TypeError("weight must be a positive float (1 / inclusion probability)")
        _features_only(type_, 0.0)
        self.n_feedback += 1
        if type_ not in self.t or tier != self.p.cheap_tier.get(type_) or tier == self.p.strong_tier:
            return
        if type_ in self.p.static_types:
            return
        w = self.win[type_]
        w.append((bool(passed), float(weight)))
        self.since[type_] += 1
        if len(w) < self.p.min_samples or self.since[type_] < self.p.cooldown:
            return
        q = self._q(w)
        old = self.t[type_]
        floor = self.p.floor_by_type.get(type_, self.p.floor)
        if q < floor:
            new = self._clamp(old + self.p.step)
        elif q > floor + self.p.margin:
            new = self._clamp(old - self.p.step)
        else:
            return
        self.since[type_] = 0
        if new != old:
            self.t[type_] = new
            self.moves.append((self.n_feedback, type_, old, new))

    @staticmethod
    def _q(w) -> float:
        """Hajek (normalised Horvitz-Thompson) estimate of the cheap tier's pass rate from weighted verdicts."""
        tw = sum(x for _, x in w)
        return sum(x for v, x in w if v) / tw if tw else 0.0

    def quality(self, type_: str) -> float | None:
        w = self.win.get(type_)
        return self._q(w) if w else None
