"""Clustered bootstrap on the real held-out clusters with synthetic (simulated) pass vectors. No model calls."""
import random

from routing_demo.core import bootstrap
from routing_demo.core import evalsets

HELD = evalsets.load("heldout")


def simulate(cluster_effect: bool, seed: int = 1):
    rng = random.Random(seed)
    cl_fail = {c: rng.random() < 0.1 for c in {r["cluster"] for r in HELD}}
    out = []
    for r in HELD:
        p = (0.0 if cl_fail[r["cluster"]] else 1.0) if cluster_effect else (rng.random() < 0.9)
        out.append((r["slice"], r["cluster"], float(p)))
    return out


def width(res, s):
    return res[s]["hi"] - res[s]["lo"]


def test_point_estimate_and_bounds():
    items = simulate(False)
    res = bootstrap.clustered_bootstrap(items, b=400, seed=3)
    for s, v in res.items():
        assert v["lo"] <= v["mean"] <= v["hi"]
    assert abs(res["_overall"]["mean"] - sum(v for *_, v in items) / len(items)) < 1e-12


def test_reproducible_with_seed():
    items = simulate(True)
    assert bootstrap.clustered_bootstrap(items, b=200, seed=7) == bootstrap.clustered_bootstrap(items, b=200, seed=7)


def test_clustered_wider_than_iid_when_clusters_fail_together():
    items = simulate(True)
    cl = bootstrap.clustered_bootstrap(items, b=1000, seed=5)
    iid = bootstrap.iid_bootstrap(items, b=1000, seed=5)
    # Banking77 intents (77 clusters of ~6) and CUAD contracts: clustering must widen the interval
    assert width(cl, "faq") > 1.5 * width(iid, "faq")
    assert width(cl, "extraction") > 1.2 * width(iid, "extraction")
    # one cluster per item (GSM8K): same interval up to Monte Carlo noise
    assert abs(width(cl, "reasoning") - width(iid, "reasoning")) < 0.02


def test_routed_tiers_rule():
    policy = {"faq": "small", "extraction": "medium", "reasoning": "large", "fallback": "large"}
    rows = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    decs = {"a": {"pred": "faq", "conf": 0.9}, "b": {"pred": "faq", "conf": 0.2}, "c": {"pred": "extraction", "conf": 0.5}}
    assert bootstrap.routed_tiers(rows, decs, 0.45, policy) == {"a": "small", "b": "large", "c": "medium"}
