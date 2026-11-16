"""Plan D: the dev_v2 runner's --subset estimate picks exactly the items estimate_datasets_v2 --per-type N priced."""
import pytest

import evalsets


@pytest.mark.parametrize("n", [30, 40])
def test_runner_subset_matches_estimate(n):
    pytest.importorskip("datasets_v2_run")
    import datasets_v2_run as R
    E = pytest.importorskip("estimate_datasets_v2")
    rows = evalsets.load("dev_v2")
    assert [r["id"] for r in R.sample_estimate(rows, n)] == [r["id"] for r in E.subsample(rows, n)]
