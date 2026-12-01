"""Router v3 offline replay matches the committed results."""
import json

import pytest

from routing_demo.routers import router_replay


def test_v3_replay_matches_committed_results():
    res = router_replay.replay("v3", "gold", ("L50", "L80"))
    assert res["router"] == "v3" and res["lambdas"]["L50"] == 1.0
    assert len(res["rows"]) == 18
    text = router_replay.format_report(res)
    assert "cost_usd=0" in text and "no Bedrock call" in text
    by = {(row["dataset"], row["point"]): row for row in res["rows"]}
    squad = by[("squad", "L50")]
    stored = json.loads((router_replay.DATA / "squad" / "heldout_squad.result.v3.json").read_text())
    got = stored["points"]["gold.L50"]
    assert squad["n"] == 300
    assert squad["accuracy"] == got["pass_rate"]
    assert squad["luna"] == 0 and squad["sonnet"] == 5 and squad["opus"] == 295
    assert "RESULT dataset=SQuAD 2.0 router=v3 point=L50" in text


def test_v2_replay_matches_committed_results():
    res = router_replay.replay("v2")
    assert len(res["rows"]) == 9 and all(row["sonnet"] == 0 for row in res["rows"])
    arc = next(row for row in res["rows"] if row["dataset"] == "arc")
    stored = json.loads((router_replay.DATA / "arc" / "heldout_arc.result.v2.json").read_text())
    assert arc["n"] == 300
    assert arc["accuracy"] == stored["arms"]["routed_v2"]["pass_rate"]
    assert arc["luna"] == 300 and arc["opus"] == 0
    text = router_replay.format_report(res)
    assert "router=v2" in text and "point=-" in text


def test_unknown_router_and_point_refuse():
    with pytest.raises(SystemExit):
        router_replay.replay("v1")
    with pytest.raises(SystemExit):
        router_replay.parse_points("L99")
