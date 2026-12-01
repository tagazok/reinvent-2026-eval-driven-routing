"""frontier.py: Pareto fronts, relative metrics and held-out curve."""
import pytest

from routing_demo.routers.per_type import frontier as fr


def P(q, c, p50, p95):
    return {"quality": q, "cost": c, "p50_ms": p50, "p95_ms": p95}


def test_front_4d_and_qc():
    pts = {"opus": P(.9, 10, 5000, 9000), "cheap": P(.7, 1, 800, 2000), "dominated": P(.69, 2, 900, 2100),
           "slow_cheap": P(.7, 1, 900, 2000)}
    assert fr.front(pts) == {"opus", "cheap"}
    assert fr.front(pts, ("quality", "cost")) == {"opus", "cheap", "slow_cheap"}   # ties are not dominated
    assert fr.dominates(pts["cheap"], pts["slow_cheap"]) and not fr.dominates(pts["cheap"], pts["opus"])


def test_rel_to_is_relative_to_reference():
    d = fr.rel_to(P(.81, 5, 2500, 4500), P(.9, 10, 5000, 9000))
    assert d["dquality_pct"] == pytest.approx(-10) and d["dquality_pp"] == pytest.approx(-9)
    assert d["dcost_pct"] == pytest.approx(-50) and d["dp50_pct"] == pytest.approx(-50) and d["dp95_pct"] == pytest.approx(-50)


def test_metrics_exclude_warmup_from_latency_only_and_never_mean():
    per = {"a": (1, 1.0, 99999.0, True), "b": (0, 1.0, 100.0, False), "c": (1, 1.0, 300.0, False)}
    m = fr.metrics(per, ["a", "b", "c"])
    assert m["quality"] == pytest.approx(2 / 3) and m["n_latency"] == 2
    assert m["p50_ms"] == pytest.approx(200.0) and "mean" not in str(m)


def test_heldout_curve_pure_with_ci_and_refusal():
    ids = [f"r{i}" for i in range(40)]
    opus = {r: (1, 0.01, 1000.0 + i, False) for i, r in enumerate(ids)}
    cheap = {r: (i % 5 != 0, 0.001, 200.0 + i, False) for i, r in enumerate(ids)}
    out = fr.heldout_curve({fr.OPUS: opus, "always:x:none": cheap}, ids, boot=200)
    c = out["always:x:none"]
    assert c["dcost_pct"] == pytest.approx(-90)
    assert c["ci95_vs_opus"]["dquality_pp"]["lo95"] <= c["dquality_pp"] <= c["ci95_vs_opus"]["dquality_pp"]["hi95"]
    with pytest.raises(SystemExit, match="refused"):
        fr.heldout(None)


def test_no_uncertainty_filter_left():
    from routing_demo.routers.per_type import dynamic_router
    from routing_demo.routers.per_type import event_router
    from routing_demo.routers.per_type import simulate
    assert "dynamic_filter" not in event_router.STRATEGY_POLICIES and "dynamic_filter" not in simulate.STRATEGIES
    assert "filter_enabled" not in dynamic_router.Params.__dataclass_fields__
