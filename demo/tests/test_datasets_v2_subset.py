"""Plan D: the dev_v2 runner's --subset estimate picks exactly the items estimate_datasets_v2 --per-type N priced."""
import pytest

from routing_demo.core import evalsets


@pytest.mark.parametrize("n", [30, 40])
def test_runner_subset_matches_estimate(n):
    pytest.importorskip("datasets_v2_run")
    # estimate_datasets_v2 reads the gitignored GSM8K parquet at import time.
    # A clean checkout does not have data/.cache; the builder downloads it.
    cache = evalsets.DATA_DIR / ".cache" / "openai__gsm8k"
    if not any(cache.glob("*/main/train-*.parquet")):
        pytest.skip("gitignored GSM8K source cache is not present")
    from routing_demo.harness import datasets_v2_run as R
    E = pytest.importorskip("estimate_datasets_v2")
    rows = evalsets.load("dev_v2")
    assert [r["id"] for r in R.sample_estimate(rows, n)] == [r["id"] for r in E.subsample(rows, n)]
