"""Unified mixed benchmark: schema, counts, and no dev/held-out leak. No network, no model calls."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"

import build_mixed_unified as bmu
OUT = DATA / "mixed_unified"
SCHEMA = list(bmu.SCHEMA)
DROPPED_IDS = {
    "dbcb-hard-0018",
    "hobcb-hard-0010",
    "hobcb-hard-0052",
    "hobcb-hard-0094",
}


def _ids(path: Path) -> list[str]:
    return [json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_disk_matches_builder(tmp_path):
    written = bmu.write_outputs(tmp_path)
    for name, text in written.items():
        assert (OUT / name).read_text(encoding="utf-8") == text
    assert bmu.read_jsonl(OUT / "mixed_unified.jsonl") == bmu.read_jsonl(tmp_path / "mixed_unified.jsonl")


def test_schema_and_self_contained():
    kept, dropped = bmu.build_records()
    assert kept and dropped
    for row in kept:
        assert list(row) == SCHEMA
        assert row["split"] in ("dev", "heldout")
        assert row["source_dataset"]
        assert row["task_type"]
        assert str(row["prompt"]).strip()
        assert isinstance(row["scoring_method"], str) and row["scoring_method"]
        assert row["reference"] is not None
        assert "drop_reason" not in row["metadata"]
        assert row["metadata"]["license"]
        assert row["metadata"]["source_id"]
        assert row["metadata"]["source_file"]
    for row in dropped:
        assert list(row)[:8] == SCHEMA
        assert row["metadata"]["drop_reason"]
        assert row["prompt"].strip()
        assert row["reference"] is not None


def test_counts_match_source_files():
    kept, dropped = bmu.build_records()
    expected: dict[tuple[str, str], int] = {}
    for spec in bmu.SOURCES:
        for split, filename in (("dev", spec["dev"]), ("heldout", spec["heldout"])):
            n = sum(1 for line in (DATA / filename).read_text(encoding="utf-8").splitlines() if line.strip())
            expected[(spec["source_dataset"], split)] = n
    for row in dropped:
        expected[(row["source_dataset"], row["split"])] -= 1
    got: dict[tuple[str, str], int] = {}
    for row in kept:
        key = (row["source_dataset"], row["split"])
        got[key] = got.get(key, 0) + 1
    assert got == expected
    assert sum(expected[("mixed_v1", split)] for split in ("dev", "heldout")) == 360 + 1350
    assert expected[("bigcodebench", "dev")] == 39
    assert expected[("bigcodebench", "heldout")] == 297
    assert sum(v for (name, _), v in expected.items() if name != "mixed_v1" and name != "bigcodebench") == 40 * 9 + 300 * 9
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["dev"] == sum(row["split"] == "dev" for row in kept)
    assert manifest["counts"]["heldout"] == sum(row["split"] == "heldout" for row in kept)
    assert manifest["counts"]["dropped"] == len(dropped) == 4
    for rel, digest in manifest["inputs_sha256"].items():
        assert bmu.sha256_file(DATA / rel) == digest


def test_no_dev_heldout_overlap_and_split_preserved():
    kept, _dropped = bmu.build_records()
    dev = [row for row in kept if row["split"] == "dev"]
    held = [row for row in kept if row["split"] == "heldout"]
    assert {row["id"] for row in dev}.isdisjoint({row["id"] for row in held})
    assert {row["prompt"] for row in dev}.isdisjoint({row["prompt"] for row in held})
    assert {bmu.leak_key(row) for row in dev}.isdisjoint({bmu.leak_key(row) for row in held})
    for spec in bmu.SOURCES:
        dev_ids = set(_ids(DATA / spec["dev"]))
        held_ids = set(_ids(DATA / spec["heldout"]))
        assert dev_ids.isdisjoint(held_ids)
        for row in kept:
            if row["source_dataset"] != spec["source_dataset"]:
                continue
            if row["id"] in dev_ids:
                assert row["split"] == "dev"
                assert row["metadata"]["source_file"] == spec["dev"]
            elif row["id"] in held_ids:
                assert row["split"] == "heldout"
                assert row["metadata"]["source_file"] == spec["heldout"]
            else:
                raise AssertionError(row["id"])


def test_dropped_network_items_are_listed_and_absent():
    kept, dropped = bmu.build_records()
    assert {row["id"] for row in dropped} == DROPPED_IDS
    assert DROPPED_IDS.isdisjoint({row["id"] for row in kept})
    on_disk = {row["id"] for row in bmu.read_jsonl(OUT / "dropped.jsonl")}
    assert on_disk == DROPPED_IDS
    assert "Google Drive" in next(row["metadata"]["drop_reason"] for row in dropped if row["id"] == "dbcb-hard-0018")
    readme = (OUT / "README.md").read_text(encoding="utf-8")
    for item_id in DROPPED_IDS:
        assert item_id in readme


def test_question_types_and_requested_sources():
    kept, _dropped = bmu.build_records()
    assert {spec["source_dataset"] for spec in bmu.SOURCES} == {row["source_dataset"] for row in kept}
    types = {row["task_type"] for row in kept}
    assert {"faq", "extraction", "reasoning", "out_of_scope", "arc", "squad", "ifeval",
            "bigcodebench", "mmlu_pro", "bbh", "drop", "clinc", "banking77", "hotpotqa"} <= types
    subsets = lambda name: {row["metadata"]["subset"] for row in kept if row["source_dataset"] == name}
    assert {"ARC-Easy", "ARC-Challenge"} <= subsets("arc")
    assert {"answerable", "unanswerable"} <= subsets("squad")
    assert {"bridge", "comparison"} <= subsets("hotpotqa")
    assert {"in_scope", "oos"} <= subsets("clinc150")
    assert len(subsets("bbh")) == 27
    methods = {row["scoring_method"] for row in kept}
    assert "ifeval_prompt_strict" in methods
    assert "bcb_unit_tests_pass@1" in methods
    assert "faq_banking" in methods and "extraction_cuad" in methods


def test_other_committed_draws_are_not_merged():
    kept, _dropped = bmu.build_records()
    ids = {row["id"] for row in kept}
    dev_arc = set(_ids(DATA / "dev_arc.jsonl"))
    extra = next(item for item in _ids(DATA / "dev150_arc.jsonl") if item not in dev_arc)
    assert extra not in ids
    assert _ids(DATA / "heldout_v2.jsonl")[0] not in ids
    assert _ids(DATA / "dev_v2.jsonl")[0] not in ids
    readme = (OUT / "README.md").read_text(encoding="utf-8")
    assert "ids-only" in readme
    assert "CC BY-SA 4.0" in readme
    assert "heldout_v2" in readme
    shared = bmu.shared_heldout(kept)
    assert shared == {"banking77": 43, "clinc150": 13}
