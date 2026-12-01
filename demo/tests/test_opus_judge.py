"""opus_judge.py: kappa and verdict views."""
from routing_demo.harness import generic_matrix as gm
from routing_demo.harness import opus_judge


def test_kappa_perfect_and_chance():
    assert opus_judge.kappa([(1, 1), (0, 0)])["kappa"] == 1.0
    k = opus_judge.kappa([(1, 1), (1, 0), (0, 1), (0, 0)])
    assert k["agree"] == 0.5 and abs(k["kappa"]) < 1e-9


def test_opus_verdict_views():
    e = {"pass": True, "opus_pass": False}
    try:
        for v, want in (("opus", False), ("sol_and_opus", False), ("sol_or_opus", True)):
            gm.VERDICT = v
            assert gm.final_verdict(e, "Anthropic") is want
    finally:
        gm.VERDICT = "final"
    assert gm.final_verdict(e, "Anthropic") is True


def test_stop_rule_bound_is_conservative():
    assert opus_judge.WORST_CALL >= (3000 * 4.4 + 1200 * 22) / 1e6 - 1e-12
