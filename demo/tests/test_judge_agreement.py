"""Judge-agreement sampling and statistics (judge_agreement.py)."""
import json
import random

from routing_demo.core import evalsets
from routing_demo.harness import judge_agreement as ja


def test_sample_is_dev_stratified_one_per_contract():
    s = ja.sample(evalsets.load("dev"), 50, 20261202)
    assert len(s) == 50 and all(r["set"] == "dev" and r["source"] == "cuad" for r in s)
    assert len({r["contract"] for r in s}) == 50
    assert sum(r["positive"] for r in s) == 35


def test_constructed_candidates_have_correct_labels():
    rng = random.Random(0)
    for r in ja.sample(evalsets.load("dev"), 50, 20261202):
        gold = json.loads(r["expected"])["clauses"]
        good, bad = ja.candidates(r, rng)
        assert ja.annotation_label(good["text"], gold) is True and good["label"] is True
        assert ja.annotation_label(bad["text"], gold) is False and bad["label"] is False


def test_kappa():
    assert ja.kappa([(True, True), (False, False)] * 5) == 1.0
    assert abs(ja.kappa([(True, True), (True, False), (False, True), (False, False)])) < 1e-9
