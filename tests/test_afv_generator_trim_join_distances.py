"""Finding 140's addendum 7: which joins are the trim's, the catalogue distances kept for them, and the verdict."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "afv_generator_trim_join_distances",
    ROOT / "scripts/afv_generator_trim_join_distances.py",
)
assert _spec and _spec.loader
jd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(jd)
REG = " ".join(
    (ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md")
    .read_text()
    .split()
)


def overlap(ends, median, p90=None, length=30.0):
    return {"kind": "overlap", "ends": ends,
            "info": {"overlapLength": length, "metrics": {"medianDistance": median, "p90Distance": p90 or median}}}  # fmt: skip


def gap(ends, distance, lateral):
    return {
        "kind": "gap",
        "ends": ends,
        "info": {"distance": distance, "lateralVoxels": lateral, "score": 1.0},
    }


MAIN_LENGTHS: dict[str, float] = {
    "block-0:0": 100.0,
    "block-0:1": 80.0,
    "block-1:0": 90.0,
    "block-1:1": 70.0,
}
MAIN = {
    "lengths": MAIN_LENGTHS,
    "links": [overlap([["block-0", 1, 1], ["block-1", 1, 0]], 0.4)],
}


def test_a_join_with_a_trimmed_source_is_the_trims_and_one_without_is_mains():
    trimmed = {
        "lengths": {"block-0:0": 84.0, "block-0:1": 80.0, "block-1:0": 74.5, "block-1:1": 70.0},
        "links": [overlap([["block-0", 0, 1], ["block-1", 0, 0]], 1.4, 1.6),
                  overlap([["block-0", 1, 1], ["block-1", 1, 0]], 0.4)],
    }  # fmt: skip
    assert jd.trim_joins(MAIN, trimmed) == [
        {
            "kind": "overlap",
            "in_main": False,
            "trimmed_sources": 2,
            "median": 1.4,
            "p90": 1.6,
            "overlap": 30.0,
        }
    ]


def test_a_join_main_also_makes_counts_when_a_source_was_trimmed():
    trimmed = {
        "lengths": {**MAIN_LENGTHS, "block-1:1": 60.0},
        "links": [overlap([["block-0", 1, 1], ["block-1", 1, 0]], 0.7)],
    }
    (joined,) = jd.trim_joins(MAIN, trimmed)
    assert (
        joined["in_main"] and joined["trimmed_sources"] == 1 and joined["median"] == 0.7
    )


def test_a_gap_join_keeps_its_length_and_lateral_offset():
    trimmed = {
        "lengths": {**MAIN_LENGTHS, "block-0:0": 90.0},
        "links": [gap([["block-0", 0, 0], ["block-0", 1, 1]], 6.0, 0.8)],
    }
    assert jd.trim_joins(MAIN, trimmed) == [
        {
            "kind": "gap",
            "in_main": False,
            "trimmed_sources": 1,
            "distance": 6.0,
            "lateralVoxels": 0.8,
        }
    ]


def test_mains_overlaps_are_its_own_median_distances():
    assert jd.main_overlaps(MAIN) == [0.4]


def test_the_spread_counts_the_line_inclusively():
    s = jd.spread([0.2, 0.5, 1.0, 1.4])
    assert (s["n"], s["at_or_under_line"], s["share_at_or_under_line"], s["max"], s["over_line"]) == (
        4, 3, 0.75, 1.4, [1.4])  # fmt: skip
    assert jd.spread([]) == {"n": 0}


@pytest.mark.parametrize(
    ("values", "want"),
    [
        ([0.3] * 9 + [1.2], "TRIM_JOINS_TIGHT"),
        ([0.3] * 8 + [1.2] * 2, "TRIM_JOINS_SPREAD"),
        ([], "NO_TRIM_JOINS"),
    ],
)
def test_the_verdict_is_the_registered_line(values, want):
    joins = [
        {"kind": "overlap", "in_main": False, "trimmed_sources": 1, "median": v}
        for v in values
    ]
    s3 = jd.summary({"c": {"trim_joins": joins, "main_overlaps": []}})
    assert jd.verdict(s3) == want


def test_the_registration_names_the_line_and_the_share():
    assert (jd.LINE, jd.TIGHT_SHARE) == (1.0, 0.9)
    assert (
        "`TRIM_JOINS_TIGHT` | at least 90% of the trim's overlap joins on Scroll 3 at or under 1.0 voxel"
        in REG
    )


def test_a_run_reproduces_only_with_addendum_6s_fibers_and_rounds():
    result = {"rows": {"main": {"written": 5, "length": 10.0}, "joins": {"written": 4, "length": 9.5}},
              "check": {"failed_by_round": [3, 0]}}  # fmt: skip
    rows = {
        "main": {"written": 5, "length": 10.0, "x": 1},
        "joins": {"written": 4, "length": 9.5},
    }
    assert jd.problems_of(result, rows, {"failed_by_round": [3, 0]}) == []
    assert jd.problems_of(result, {**rows, "joins": {"written": 4, "length": 9.6}}, {"failed_by_round": [3, 0]}) == [
        "joins does not write addendum 6's fibers"]  # fmt: skip
    assert jd.problems_of(result, rows, {"failed_by_round": [3, 1, 0]}) == [
        "the joins-only trim's check does not fail addendum 6's fibers"]  # fmt: skip
    zone_rows = {a: {"zone": r} for a, r in rows.items()}
    assert (
        jd.problems_of(
            result, zone_rows, {"failed_by_round": [3, 0]}, row=lambda r: r["zone"]
        )
        == []
    )
