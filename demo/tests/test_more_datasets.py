"""SQuAD 2.0 / IFEval / BigCodeBench: sets, scorers, criteria/tier rule, runner guards. No Bedrock, no Decider."""
import json
import os
import shutil

import pytest

from routing_demo.harness import ds_common as C
from routing_demo.routers.v1 import ds_criteria as dcr
from routing_demo.routers.v1 import ds_run
from routing_demo.core import evalsets
from routing_demo.core import scorers_ds as sc

import build_bigcodebench as bbcb
import build_ifeval as bife
import build_squad as bsq
import build_mmlu_pro as bmmp
import build_bbh as bbbh
import build_drop as bdrop
import build_hotpotqa as bhp
import build_intents as bint
class _Intent:
    def __init__(self, name):
        self.SEED, self.REV = bint.SEED, bint.CFG[name]["rev"]


BUILDERS = {"squad": bsq, "ifeval": bife, "bcb": bbcb, "mmlupro": bmmp, "bbh": bbbh, "drop": bdrop, "hotpotqa": bhp,
            "clinc": _Intent("clinc"), "banking77": _Intent("banking77")}


@pytest.mark.parametrize("name", list(C.DATASETS))
def test_sets_sizes_overlap_and_manifest(name):
    d = C.ds(name)
    dev, held = C.rows(d["dev"]), C.rows(d["heldout"])
    man = json.loads((evalsets.DATA_DIR / d["manifest"]).read_text())
    assert len(dev) == 40 and len(held) == 300
    assert all(r["set"] == "dev" for r in dev) and all(r["set"] == "heldout" for r in held)
    assert not ({r["source_id"] for r in dev} & {r["source_id"] for r in held})
    assert not ({r["prompt"] for r in dev} & {r["prompt"] for r in held})
    assert all(v == 0 for v in man["overlap"].values())
    b = BUILDERS[name]
    assert man["seed"] == b.SEED == 20261116 and man["revision"] == b.REV
    assert man["dev"]["sha256"] == sc.hashlib.sha256(evalsets.SETS[d["dev"]].read_bytes()).hexdigest()
    assert man["heldout"]["sha256"] == sc.hashlib.sha256(evalsets.SETS[d["heldout"]].read_bytes()).hexdigest()
    assert {r["metric"] for r in dev + held} == {d["metric"]}
    assert {r["subset"] for r in dev + held} <= set(d["strata"])


def test_strata():
    assert {s: sum(r["subset"] == s for r in C.rows("heldout_squad")) for s in bsq.STRATA} == {
        "answerable": 150, "unanswerable": 150}
    assert {s: sum(r["subset"] == s for r in C.rows("heldout_bcb")) for s in bbcb.STRATA} == {"hard": 100, "other": 200}
    assert {r["title"] for r in C.rows("dev_squad")}.isdisjoint({r["title"] for r in C.rows("heldout_squad")})
    assert sum(bife.allocate({"a": 10, "b": 30}, 4).values()) == 4


def test_squad_official_metric():
    assert sc.normalize_answer("The  Eiffel-Tower!") == "eiffeltower"
    assert sc.score_squad("Final answer: the Eiffel Tower", ["Eiffel Tower"])["em"] == 1
    s = sc.score_squad("Final answer: Paris, France", ["France"])
    assert s["em"] == 0 and 0 < s["f1"] < 0.8 and not s["pass"]
    assert sc.score_squad("It is not in the text.\nFinal answer: unanswerable", [])["pass"]
    assert not sc.score_squad("Final answer: 1912", [])["pass"]          # answered an unanswerable question
    assert not sc.score_squad("Final answer: unanswerable", ["1912"])["pass"]
    assert sc.score_squad("Final answer: “1912”", ["1912"])["pass"]
    assert sc.squad_prediction("Final answer: ‘combs’ – groups") == "‘combs’ – groups"   # inner marks kept


def test_ifeval_official_checker():
    pytest.importorskip("nltk")
    r = next(x for x in C.rows("dev_ifeval"))
    out = sc.score_ifeval(r, "")
    assert out["pass"] is False and len(out["strict_instr"]) == len(r["instruction_id_list"])
    row = {"source_id": "1", "prompt": "Write in all lowercase.", "instruction_id_list": ["change_case:english_lowercase"],
           "kwargs": [{}]}
    assert sc.score_ifeval(row, "hello there, all lowercase.")["pass"]
    assert not sc.score_ifeval(row, "Hello There")["pass"]


def test_bcb_code_extraction():
    a = "Here:\n```python\nimport os\ndef task_func():\n    return 1\n```\nDone."
    assert sc.extract_code(a).startswith("import os")
    assert sc.extract_code("def f(): pass") == "def f(): pass"


needs_bcb = pytest.mark.skipif(not (shutil.which("bwrap") and os.environ.get(sc.BCB_PYTHON_ENV)),
                               reason="BigCodeBench sandbox env not configured (BCB_PYTHON)")


@needs_bcb
def test_bcb_sandbox_runs_gold_and_blocks_network_and_home():
    r = next(x for x in C.rows("dev_bcb") if x["id"] == "dbcb-other-0001")
    assert sc.score_bcb(r, "", code=r["code_prompt"] + "\n" + r["canonical_solution"])["pass"]
    assert not sc.score_bcb(r, "```python\ndef task_func(*a, **k):\n    return None\n```")["pass"]
    probe = {"test": "import unittest, os, socket\nclass TestCases(unittest.TestCase):\n"
                     "    def test_home(self):\n        self.assertFalse(os.path.exists(os.path.expanduser('~box/.aws')))\n"
                     "    def test_net(self):\n        with self.assertRaises(OSError):\n"
                     "            socket.create_connection(('1.1.1.1', 443), timeout=3)\n"}
    assert sc.score_bcb(probe, "```python\nx = 1\n```")["pass"]


def test_criteria_dev_only_and_tier_rule():
    for name in C.DATASETS:
        rows = dcr.dev_rows(name)
        p = dcr.derive_prompt(name, rows)
        held = C.rows(C.sets(name)[1])
        assert not any(r["id"] in p or r["prompt"] in p for r in held)
        assert dcr.derive_worst_usd(p, dcr.phase_a_cell()) < dcr.DERIVE_CAP_USD
    crit = {"a": "x", "b": "y", "c": "z"}
    dec = {"1": {"pred": "a"}, "2": {"pred": "a"}, "3": {"pred": "b"}, "4": {"pred": "b"}, "5": {"pred": "b"}}
    luna = {"1": {"pass": True}, "2": {"pass": False}, "3": {"pass": False}, "4": {"pass": False}, "5": {"pass": False}}
    opus = {k: {"pass": True} for k in dec}
    pol = dcr.tier_mapping(crit, dec, luna, opus)
    assert pol["a"]["policy"] == "always_small"     # 2 vs 1: margin 1, not more than one
    assert pol["b"]["policy"] == "always_large"     # 3 vs 0
    assert pol["c"]["policy"] == "always_small"     # no evidence -> cheap (same as ARC 2026-11-16b)
    fz = {"router": {"policy_by_predicted_type": pol}}
    assert dcr.route(fz, "a") == C.LUNA and dcr.route(fz, "b") == C.STRONG and dcr.route(fz, "zzz") == C.STRONG


def test_derive_refuses_without_flags(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "criteria_file", lambda n: tmp_path / f"criteria.{n}.json")
    with pytest.raises(SystemExit, match="PAID"):
        dcr.derive("squad", confirm_paid=False)
    monkeypatch.setenv("DEMO_OFFLINE", "1")
    with pytest.raises(SystemExit, match="DEMO_OFFLINE"):
        dcr.derive("squad", confirm_paid=True)


def test_collect_guards(monkeypatch):
    monkeypatch.delenv("DEMO_OFFLINE", raising=False)
    with pytest.raises(SystemExit, match="PAID"):
        ds_run.guard_collect("dev_squad", "luna", False, False, None, 5)
    with pytest.raises(SystemExit, match="heldout-authorised"):
        ds_run.guard_collect("heldout_squad", "luna", True, False, None, 5)
    with pytest.raises(SystemExit, match="authorisation"):
        ds_run.guard_collect("heldout_squad", "luna", True, True, "yes", 5)
    with pytest.raises(SystemExit, match="cap-usd"):
        ds_run.guard_collect("dev_squad", "luna", True, False, None, 0)
    monkeypatch.setenv("DEMO_OFFLINE", "1")
    with pytest.raises(SystemExit, match="DEMO_OFFLINE"):
        ds_run.guard_collect("dev_squad", "luna", True, False, None, 5)


def test_cells_and_requests():
    cells = C.cells()
    assert cells[C.LUNA]["model_id"] == "global.openai.gpt-6-luna"
    assert cells[C.LUNA]["request_shape"][1] == {"reasoning": {"effort": "none"}}
    kw = ds_run.request_kwargs(C.LUNA, "hi", cells)
    assert kw["system"][0]["text"] == ds_run.gm.G["system_prompt"]


def test_estimate_is_offline_and_bounded():
    with ds_run._Offline():
        for name in C.DATASETS:
            e = ds_run.estimate(name, write=False)
            s = e["scenarios"]
            assert s["low"]["opus"]["usd"] <= s["expected"]["opus"]["usd"] <= s["high"]["opus"]["usd"] <= s["worst"]["opus"]["usd"]
            assert s["expected"]["luna"]["usd"] < s["expected"]["opus"]["usd"]
            assert e["phase_a"]["worst_usd"] < dcr.DERIVE_CAP_USD


def test_batch2_mmlupro_and_caps():
    dev, held = C.rows("dev_mmlupro"), C.rows("heldout_mmlupro")
    assert len(dev) == 40 and len(held) == 300
    assert not ({r["source_id"] for r in dev} & {r["source_id"] for r in held})
    assert all(r["expected"] in "ABCDEFGHIJ" for r in dev + held)
    assert sc.score_mc("x\nFinal answer: **J**", "J")["pass"] and not sc.score_mc("Final answer: B", "C")["pass"]
    c = C.cells("mmlupro")
    assert c[C.STRONG]["max_tokens"] == 4000 == c[C.STRONG]["request_shape"][0]["maxTokens"]
    assert C.cells()[C.STRONG]["max_tokens"] == 6000      # other datasets keep the plan D cap
    assert c[C.LUNA]["max_tokens"] == 1500


def test_bbh_scorer_forms():
    for a, e, ok in [("Final answer: **(B)**", "(B)", True), ("Final answer: invalid", "valid", False),
                     ("Final answer: ])>", "] ) >", True), ("Final answer: -1,234", "-1234", True),
                     ("Final answer: apple, banana", "apple banana", True), ("Final answer: (C)", "(B)", False)]:
        assert sc.score_bbh(a, e)["pass"] is ok
    assert all(sc.score_bbh(f"Final answer: {r['expected']}", r["expected"])["pass"]
               for r in C.rows("dev_bbh") + C.rows("heldout_bbh"))


def test_drop_scorer():
    pytest.importorskip("scipy")
    g = [{"number": "", "date": {"day": "", "month": "", "year": ""}, "spans": ["Chaz Schilens", "JaMarcus Russell"]}]
    assert sc.score_drop("Final answer: JaMarcus Russell | Chaz Schilens", g)["pass"]
    assert not sc.score_drop("Final answer: Chaz Schilens", g)["pass"]          # half the spans: F1 0.5
    n = [{"number": "12", "date": {"day": "", "month": "", "year": ""}, "spans": []}]
    assert sc.score_drop("Final answer: 12.", n)["pass"] and not sc.score_drop("Final answer: 13", n)["pass"]


def test_hotpot_scorer():
    assert sc.score_hotpot("x\nFinal answer: **the Ed Wood**", "Ed Wood")["pass"]
    assert not sc.score_hotpot("Final answer: no", "yes")["pass"]
    assert not sc.score_hotpot("Final answer: yes, both were American", "yes")["pass"]   # official yes/no rule


def test_intent_scorer():
    assert sc.score_intent("x\nFinal answer: **card arrival**", "card_arrival")["pass"]
    assert sc.score_intent("Final answer: oos.", "oos")["pass"]
    assert not sc.score_intent("Final answer: card_linking", "card_arrival")["pass"]
