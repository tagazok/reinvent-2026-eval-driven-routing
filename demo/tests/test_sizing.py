"""sizing.py: Wilson bound, interval half-width, design effect and slice table."""
from routing_demo.core import sizing
from routing_demo.core import evalsets


def test_slide_number_28_of_30():
    # the talk's "28/30 -> lower bound 82%"
    assert round(sizing.wilson_lower(28, 30), 2) == 0.82


def test_halfwidth_shrinks_with_n():
    hw = [sizing.halfwidth(0.9, n) for n in (30, 100, 300, 1000)]
    assert hw == sorted(hw, reverse=True)
    assert 0.03 < sizing.halfwidth(0.9, 300) < 0.04


def test_design_effect_and_n_for_floor():
    assert sizing.design_effect(1, 0.3) == 1
    assert sizing.design_effect(6, 0.05) == 1.25
    assert sizing.n_for_floor(0.9, 0.9) is None
    n = sizing.n_for_floor(0.95, 0.9)
    assert sizing.wilson_lower(0.95 * n, n) >= 0.9 > sizing.wilson_lower(0.95 * (n - 1), n - 1)
    assert sizing.n_for_floor(0.95, 0.9, deff=1.5) > n
    target = 0.03
    m = sizing.n_for_halfwidth(0.9, target)
    assert sizing.halfwidth(0.9, m) <= target < sizing.halfwidth(0.9, m - 1)


def test_slice_table_on_heldout():
    t = {r["slice"]: r for r in sizing.slice_table(evalsets.load("heldout"), {"*": 0.9}, 0.9, 0.05)}
    assert set(t) == {"faq", "out_of_scope", "reasoning", "extraction"}
    assert t["faq"]["clusters"] == 77 and t["faq"]["deff"] > 1        # intents cluster
    assert t["reasoning"]["deff"] == 1                                # one cluster per GSM8K item
    assert all(r["hw95"] < 0.04 for r in t.values())                  # every slice: +-4 points or better at p=0.9
