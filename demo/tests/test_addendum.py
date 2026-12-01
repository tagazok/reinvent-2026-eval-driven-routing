"""Addendum matrix cells stay separate from the 26 frozen cells."""
from routing_demo.harness import generic_matrix as gm


def test_addendum_cells_stay_out_of_the_26():
    assert len(gm.cells()) == 26
    names = [gm.cell_name(m, lv) for m, lv in gm.addendum_cells()]
    assert "haiku-5.5:off" in names
    assert not set(names) & {gm.cell_name(m, lv) for m, lv in gm.cells()}
    assert gm.select("all") == gm.cells()
    assert [gm.cell_name(*c) for c in gm.select("haiku-5.5:low")] == ["haiku-5.5:low"]


def test_haiku55_shapes():
    m = gm.mods()["haiku-5.5"]
    off = gm.shapes(m, "off")
    assert all(x[1] == {"thinking": {"type": "disabled"}} for x in off)
    assert gm.shapes(m, "low")[0][1] == {"output_config": {"effort": "low"}}
    assert gm.is_addendum(m) and not gm.is_addendum(gm.mods()["haiku-4.5"])
