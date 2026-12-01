"""heldout_plan.py: collection refuses to run without authorisation."""
import builtins

import pytest

from routing_demo.harness import heldout_plan


def test_collect_refuses_without_authorisation_and_opens_nothing(monkeypatch):
    opened = []
    real = builtins.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (opened.append(str(f)), real(f, *a, **k))[1])
    with pytest.raises(SystemExit, match="refused"):
        heldout_plan.collect(None, "a", 100.0)
    assert not [f for f in opened if "heldout" in f]


def test_estimate_uses_dev_only():
    r = heldout_plan.estimate()
    assert sum(r["heldout_n"].values()) == 1350
    assert 0 < r["a"]["typical"] < r["b"]["typical"] < r["b"]["worst"]
