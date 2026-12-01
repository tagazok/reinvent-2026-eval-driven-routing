"""Second judge on the mixed held-out answers, $0: models.judge is a fake."""
from __future__ import annotations

from routing_demo.harness import live_run as L
from routing_demo.harness import rejudge as RJ


def test_rejudge_records_sol_and_reports_the_protocol(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LIVE", tmp_path / "live")
    monkeypatch.setenv("DEMO_SPEND_LEDGER", str(tmp_path / "ledger.jsonl"))
    monkeypatch.setattr(L, "credentials_ok", lambda: "fake")
    from routing_demo.core import models
    monkeypatch.setattr(models, "judge", lambda prompt, text, sl, exp=None, rub=None, **k: {"pass": len(text) % 2 == 0,
                                                                                             "reason": "fake", "cost_usd": 0.001})
    assert RJ.main(["run", "--run", "r", "--run-cap", "100", "--confirm-paid"]) == 0
    s = RJ.summarise("r")
    assert set(s["arms"]) == set(RJ.ARMS) and all(v["n"] == 1350 for v in s["arms"].values())
    assert all(0 <= v["agree"] <= 1 and v["disagree_to_escalate"] == round(v["n"] * (1 - v["agree"])) for v in s["arms"].values())
    assert RJ.main(["run", "--run", "r", "--run-cap", "100", "--confirm-paid"]) == 0  # complete: $0
    assert L.run_spent("r") > 0


def test_rejudge_stops_at_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LIVE", tmp_path / "live")
    monkeypatch.setattr(L, "credentials_ok", lambda: "fake")
    from routing_demo.core import models
    monkeypatch.setattr(models, "judge", lambda *a, **k: {"pass": True, "reason": "", "cost_usd": 0.01})
    assert RJ.main(["run", "--run", "c", "--run-cap", "1", "--confirm-paid", "--workers", "1"]) == L.EXIT_CAP
    assert L.run_spent("c") <= 1.0
