"""no_nova.py: composition, selection and replay never route to Nova."""
import pytest

from routing_demo.routers.per_type import frontier
from routing_demo.routers.per_type import no_nova as nn


def _alw():
    ids = ["r1", "r2", "r3", "r4"]
    typ = {"r1": "faq", "r2": "extraction", "r3": "reasoning", "r4": "out_of_scope"}
    alw = {c: {r: (0, 0.01, 100.0, False) for r in ids} for c in nn.POOL + [nn.OPUS, nn.NOVA]}
    for r in ids:
        alw[nn.OPUS][r] = (1, 1.0, 900.0, False)
        alw[("sonnet-5.5", "high")][r] = (1, 0.5, 500.0, False)
        alw[("sonnet-5.5", "low")][r] = (1, 0.2, 300.0, False)
    return alw, typ, ids


def test_compose_routes_by_predicted_type():
    alw, typ, ids = _alw()
    mp = {"faq": nn.L6, "extraction": nn.OPUS, "reasoning": nn.L6, "out_of_scope": nn.L6}
    per = nn.compose(alw, mp, typ, ids)
    assert per["r2"] == alw[nn.OPUS]["r2"] and per["r4"] == alw[nn.L6]["r4"]


def test_select_cheapest_matching_and_best_never_pick_nova():
    alw, typ, ids = _alw()
    cheap = nn.select(alw, typ, ids, "cheap")
    assert all(c == ("sonnet-5.5", "low") for c in cheap.values())
    best = nn.select(alw, typ, ids, "best")
    assert nn.NOVA not in best.values() and nn.OPUS not in best.values()


def test_excluded_run_never_freezes():
    with pytest.raises(SystemExit):
        frontier.dev(freeze=True, exclude=("nova-micro",))
    assert frontier._ex(("nova-micro",)) == ".no_nova"
