"""cli.py: config listing, replay, router flags and the live-mode refusals."""
import json

import pytest

from routing_demo import cli


def _args(*extra):
    return cli.parser().parse_args(["run", "--no-color", *extra])


def test_list_configs_runs(capsys):
    cli.main(["list"])
    out = capsys.readouterr().out
    assert "no-nova" in out and "old-nova" in out and "router v3" in out


def test_replay_matches_no_nova_numbers_on_full_dev():
    res = cli.run(_args("--config", "no-nova", "--limit", "360"))
    ref = json.loads(cli.NO_NOVA.read_text())["configs"]["a_per_type_luna_oos"]["rules"]
    for rule in cli.RULES:
        assert abs(res["summary"]["rules"][rule]["q"] - ref[rule]["quality"]) < 1e-9
    assert abs(res["summary"]["cost_360"] - ref["sol"]["cost"]) < 1e-9
    assert res["spent"] == 0.0


def test_no_nova_never_routes_to_nova_and_misroutes_go_to_luna():
    res = cli.run(_args("--config", "no-nova", "--limit", "360"))
    assert all("nova" not in x["cell"] for x in res["items"])
    mis = [x for x in res["items"] if x["slice"] == "faq" and x["pred"] == "out_of_scope"]
    assert len(mis) == 42 and {x["cell"] for x in mis} == {"gpt-6-luna:none"}


def test_replay_is_deterministic_and_stratified():
    a = cli.run(_args("--config", "no-nova", "--limit", "8", "--seed", "7"))
    b = cli.run(_args("--config", "no-nova", "--limit", "8", "--seed", "7"))
    assert [x["id"] for x in a["items"]] == [x["id"] for x in b["items"]]
    assert sorted(x["slice"] for x in a["items"]) == sorted(list(cli.TYPES) * 2)


@pytest.mark.parametrize("extra", [[], ["--confirm-paid"], ["--max-spend", "1"], ["--max-spend", "0", "--confirm-paid"]])
def test_live_refuses_without_both_flags(extra, monkeypatch):
    monkeypatch.setattr(cli, "live_answer", lambda *a, **k: pytest.fail("paid call attempted"))
    with pytest.raises(SystemExit):
        cli.run(_args("--config", "no-nova", "--live", *extra))


def test_heldout_guard():
    with pytest.raises(SystemExit):
        cli._dev_only(cli.ROOT / "data" / "benchmark.heldout_v1.json")


def test_export_writes_svg_html_cast(tmp_path):
    stem = tmp_path / "demo"
    cli.run(_args("--config", "no-nova", "--limit", "4", "--export", str(stem)))
    assert stem.with_suffix(".svg").read_text().startswith("<svg")
    assert "<html" in stem.with_suffix(".html").read_text().lower()
    lines = stem.with_suffix(".cast").read_text().splitlines()
    assert json.loads(lines[0])["version"] == 2 and len(lines) > 5


def _frontier_point(path, config="routed:sonnet-5.5:medium@0.98"):
    d = json.loads(path.read_text())
    return d, next(p for p in d["points"] if p["config"] == config)


def test_headline_config_matches_frontier_recommended_pick():
    for path in (cli.FRONTIER_OPUS, cli.FRONTIER_OPUS_NO_NOVA):
        d, p = _frontier_point(path)
        assert d["recommended"]["config"] == cli.HEADLINE_POINT == p["config"]
        mp = cli.CONFIGS["headline"][2]
        for t in cli.TYPES:
            arm, pol = p["pick"][t]
            assert arm.startswith("sonnet-5.5:medium+")
            spec = mp[t]
            if pol == "always_small":
                assert spec == ("sonnet-5.5", "medium")
            else:
                assert pol == "static:0.9" and t == "extraction"
                assert isinstance(spec, cli.Static) and spec.t == 0.90
                assert spec.cheap == ("sonnet-5.5", "medium") and spec.strong == cli.OPUS_CELL


def test_static_rule_threshold_is_inclusive():
    st = cli.Static(("sonnet-5.5", "medium"), cli.OPUS_CELL, 0.90)
    assert cli.route(st, 0.90) == ("sonnet-5.5", "medium")
    assert cli.route(st, 0.8999) == cli.OPUS_CELL
    assert cli.route(("gpt-6-luna", "none"), 0.1) == ("gpt-6-luna", "none")


def test_headline_replay_reproduces_frontier_quality_and_cost_on_full_dev():
    res = cli.run(_args("--config", "headline", "--limit", "360", "--rule", "opus"))
    d, p = _frontier_point(cli.FRONTIER_OPUS)
    sm = res["summary"]
    assert abs(sm["rules"]["opus"]["q"] - p["quality"]) < 1e-9
    assert abs(sm["rules"]["opus"]["ref_q"] - d["reference_metrics"]["quality"]) < 1e-9
    assert abs(sm["cost_360"] - p["cost"]) < 1e-9
    assert abs(sm["ref_cost_360"] - d["reference_metrics"]["cost"]) < 1e-9
    _, ps = _frontier_point(cli.GEN / "frontier.dev.json")   # Sol-judge frontier, same pick
    assert abs(sm["rules"]["sol"]["q"] - ps["quality"]) < 1e-9
    assert res["spent"] == 0.0
    for x in res["items"]:
        if x["pred"] == "extraction":
            assert x["cell"] == ("sonnet-5.5:medium" if x["conf"] >= 0.90 else "opus-5.5:medium")
        else:
            assert x["cell"] == "sonnet-5.5:medium"


def test_headline_panel_quotes_frontier_file(capsys):
    cli.run(_args("--config", "headline", "--limit", "4"))
    out = capsys.readouterr().out
    assert "frontier.dev.opus_only.json" in out
    for s in ("+0.8 pp [-0.8, +2.5]", "-50%", "2.97 (-29.5%)", "6.17 (-33.6%)", "4.21", "9.29"):
        assert s in out, s


def test_config_and_router_are_exclusive():
    with pytest.raises(SystemExit):
        cli.main(["run", "--config", "no-nova", "--router", "v2"])


def test_router_v2_flag(capsys):
    cli.main(["run", "--router", "v2", "--no-color"])
    out = capsys.readouterr().out
    assert out.startswith("router=v2") and "cost_usd=0" in out and "no Bedrock call" in out


def test_default_run_is_router_v3():
    args = _args()
    assert args.config is None and args.router is None and args.point is None and args.source is None


def test_default_run_prints_v3_and_refuses_live(capsys, monkeypatch):
    monkeypatch.setattr(cli, "live_answer", lambda *a, **k: pytest.fail("paid call attempted"))
    cli.main(["run", "--no-color"])
    out = capsys.readouterr().out
    assert "router=v3" in out and "source=gold" in out and "cost_usd=0" in out
    assert "point=L50" in out and "point=L80" in out
    assert "no Bedrock call" in out
    with pytest.raises(SystemExit):
        cli.main(["run", "--live", "--confirm-paid", "--max-spend", "1"])
