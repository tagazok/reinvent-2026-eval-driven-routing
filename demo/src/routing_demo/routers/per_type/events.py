"""Event schema + in-process event bus for the event-driven router (DISCUSSION.md §9).

The router is a PROJECTION of an append-only event log: every routing decision, answer, verdict and policy change is
an event; consumers react to events and may publish new ones. The log doubles as the audit trail (shown on stage).
Swap `EventBus` for a real bus later (EventBridge, Kinesis, SQS, Kafka): producers and consumers only use
`publish(kind, **fields)` and `subscribe(kind, handler)`; the payloads are plain JSON.

Event kinds (names agreed in the re:Invent room, 2026-10-31):
  RequestRouted     request_id, step, type, confidence, policy, tier, chosen, explored, threshold, judge, weight
  AnswerProduced    request_id, step, tier, model_id, cost_usd, latency_ms, output_tokens
  JudgmentRecorded  request_id, step, tier, type, judge (learning|final), judge_id, verdict, cost_usd, weight, used_for
                    used_for: learning (sampled, feeds a threshold consumer) | escalation (cascade check) |
                    score (harness-only final vote; NEVER consumed by the router: labels stay out of routing)
  Escalated         request_id, step, type, from_tier, to_tier, reason          (cascade policy)
  PolicyUpdated     type, step, field (threshold|policy), old, new, reason
  AgreementMeasured type, judge_id, reference_id, agreement, n, set
  GateChanged       type, step, learning (bool), reason
"""
from __future__ import annotations

import json
import pathlib
from collections import defaultdict
from collections.abc import Callable, Iterable

SCHEMA: dict[str, tuple[str, ...]] = {
    "RequestRouted": ("request_id", "step", "type", "confidence", "policy", "tier", "chosen", "explored", "threshold",
                      "judge", "weight"),
    "AnswerProduced": ("request_id", "step", "tier", "model_id", "cost_usd", "latency_ms", "output_tokens"),
    "JudgmentRecorded": ("request_id", "step", "tier", "type", "judge", "judge_id", "verdict", "cost_usd", "weight",
                         "used_for"),
    "Escalated": ("request_id", "step", "type", "from_tier", "to_tier", "reason"),
    "PolicyUpdated": ("type", "step", "field", "old", "new", "reason"),
    "AgreementMeasured": ("type", "judge_id", "reference_id", "agreement", "n", "set"),
    "GateChanged": ("type", "step", "learning", "reason"),
}
JUDGES = ("learning", "final")
USED_FOR = ("learning", "escalation", "score")


def validate(ev: dict) -> dict:
    kind = ev.get("event")
    if kind not in SCHEMA:
        raise ValueError(f"unknown event kind {kind!r}")
    missing = [f for f in SCHEMA[kind] if f not in ev]
    if missing:
        raise ValueError(f"{kind} missing fields {missing}")
    extra = set(ev) - set(SCHEMA[kind]) - {"event", "seq", "run"}
    if extra:
        raise ValueError(f"{kind} has unknown fields {sorted(extra)}")
    if kind == "JudgmentRecorded":
        if ev["judge"] not in JUDGES or ev["used_for"] not in USED_FOR or not isinstance(ev["verdict"], bool):
            raise ValueError(f"bad JudgmentRecorded {ev}")
        if ev["judge"] == "final" and ev["used_for"] != "score":
            raise ValueError("final-vote (Sol) verdicts are harness-only: used_for must be 'score'")
    return ev


class EventLog:
    """Append-only, in memory; optionally mirrored to a JSONL file. seq is the global order."""

    def __init__(self, path: pathlib.Path | None = None, run: str = ""):
        self.events: list[dict] = []
        self.run = run
        self.path = path
        self._fh = None
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = open(path, "w")

    def append(self, ev: dict) -> dict:
        ev = {"seq": len(self.events) + 1, **({"run": self.run} if self.run else {}), **ev}
        validate(ev)
        self.events.append(ev)
        if self._fh:
            self._fh.write(json.dumps(ev, separators=(",", ":")) + "\n")
        return ev

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None

    def of(self, kind: str) -> list[dict]:
        return [e for e in self.events if e["event"] == kind]

    @staticmethod
    def read(path: pathlib.Path) -> list[dict]:
        return [validate(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


class EventBus:
    """Synchronous in-process bus: publish appends to the log, then delivers to subscribers in subscription order.
    Handlers may publish (delivery is depth-first, so a PolicyUpdated lands right after the verdict that caused it)."""

    def __init__(self, log: EventLog | None = None):
        self.log = log or EventLog()
        self.subs: dict[str, list[Callable[[dict], None]]] = defaultdict(list)

    def subscribe(self, kind: str, handler: Callable[[dict], None]) -> None:
        if kind not in SCHEMA:
            raise ValueError(f"unknown event kind {kind!r}")
        self.subs[kind].append(handler)

    def publish(self, kind: str, **fields) -> dict:
        ev = self.log.append({"event": kind, **fields})
        for h in list(self.subs[kind]):
            h(ev)
        return ev


def fold_policy(events: Iterable[dict], t_init: dict[str, float]) -> tuple[dict[str, float], dict[str, bool]]:
    """Rebuild the router's state (thresholds, learning gate) from a log alone: the projection, for audit/replay."""
    t, learning = dict(t_init), {}
    for e in events:
        if e["event"] == "PolicyUpdated" and e["field"] == "threshold":
            t[e["type"]] = e["new"]
        elif e["event"] == "GateChanged":
            learning[e["type"]] = e["learning"]
    return t, learning
