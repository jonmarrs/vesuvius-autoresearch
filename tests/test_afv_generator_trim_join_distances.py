"""Finding 140's addendum 7: which joins are the trim's, the catalogue distances kept for them, and the verdict."""

import importlib.util
import json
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


RECORD = ROOT / "reports/afv_generator_trim_join_distances.json"
REPORT = ROOT / "reports/afv_generator_seam_repair.md"
SETS = (
    ("Scroll 3", "scroll3"),
    ("Scrolls 1 and 5", "confirm"),
    ("finding 107's zone", "zone"),
)


def record() -> dict:
    return json.loads(RECORD.read_text())


def addendum7() -> str:
    return " ".join(REPORT.read_text().split("## Addendum 7", 1)[1].split())


def pct1(x: float) -> str:
    return f"{100 * x:.1f}%"


def a7_row(label: str, s: dict) -> str:
    t, new, m = s["trim_overlap"], s["trim_overlap_not_in_main"], s["main_overlap"]
    return (f"| {label} | {t['n']} | {t['at_or_under_line']} ({pct1(t['share_at_or_under_line'])}) | {t['q50']:.2f} | "
            f"{t['q90']:.2f} / {t['q95']:.2f} | {t['max']:.2f} | {new['n']}: {pct1(new['share_at_or_under_line'])}, "
            f"largest {new['max']:.2f} | {m['n']}: {pct1(m['share_at_or_under_line'])}, median {m['q50']:.2f}, "
            f"largest {m['max']:.2f} |")  # fmt: skip


def a7_predictions(d: dict) -> list[tuple[str, str, bool]]:
    s3 = d["scroll3"]
    return [
        ("1", f"`{d['verdict']}`", d["verdict"] == "TRIM_JOINS_TIGHT"),
        (
            "2",
            pct1(s3["main_overlap"]["share_at_or_under_line"]),
            s3["main_overlap"]["share_at_or_under_line"] >= 0.9,
        ),
        (
            "3",
            f"{s3['trim_overlap']['q50']:.2f} voxels",
            s3["trim_overlap"]["q50"] < 0.5,
        ),
    ]


def test_addendum_7_record_is_the_registered_rule_applied_to_its_runs():
    d = record()
    assert (d["finding"], d["addendum"], d["line"], d["tight_share"]) == (
        140,
        7,
        1.0,
        0.9,
    )
    assert d["problems"] == [] and d["missing"] == []
    runs = [r for s in d["cubes"].values() for r in s.values()] + [d["zone_run"]]
    assert len(runs) == 19 and all(r["reproduced"] for r in runs)
    for s in ("scroll3", "confirm"):
        assert d[s] == jd.summary(d["cubes"][s])
    assert d["zone"] == jd.summary({"zone": d["zone_run"]})
    assert d["verdict"] == jd.verdict(d["scroll3"])
    assert d["sha256"]["joins_stitch"] == jd.sr.JOINS_STITCH_SHA256


@pytest.mark.parametrize(
    "change",
    [
        "legacy",
        "valid",
        "wrong_cube",
        "wrong_zone",
        "short_cube",
        "missing_cube_hash",
        "bad_zone_hash",
        "missing_zone_hashes",
        "changed_context",
        "failed_control",
    ],
)
def test_record_rechecks_saved_inputs(tmp_path, change):
    """Replay the published measurements with one saved input changed at a time."""
    from types import SimpleNamespace

    published = record()
    cube = next(iter(published["cubes"]["scroll3"].values()))
    zone = published["zone_run"]
    if change != "legacy":
        cube["block"] = cube["size"] // 2
        cube["cube_fields_sha256"] = {
            f"prob_real_{i}.npy": str(i) * 64 for i in range(8)
        }
        scan = ROOT / "reports/afv_generator_default_zone.json"
        zone["context_sha256"] = json.loads(scan.read_text())["result"][
            "context_sha256"
        ]
        zone["zone_fields"] = {
            "manifest_sha256": None,
            "sha256": {f"prob_block_{i}.npy": str(i) * 64 for i in range(8)},
        }
    if change == "wrong_cube":
        cube["cube"] = "other"
    elif change == "wrong_zone":
        zone["cube"] = "other"
    elif change == "short_cube":
        cube["size"] -= 1
    elif change == "missing_cube_hash":
        del cube["cube_fields_sha256"]["prob_real_3.npy"]
    elif change == "bad_zone_hash":
        zone["zone_fields"]["sha256"]["prob_block_1.npy"] = "invalid"
    elif change == "missing_zone_hashes":
        del zone["zone_fields"]
    elif change == "changed_context":
        zone["context_sha256"] = "a" * 64
    elif change == "failed_control":
        cube["reproduced"] = False

    for group, cubes in published["cubes"].items():
        for name, row in cubes.items():
            folder = tmp_path / group / name
            folder.mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(row))
    (tmp_path / "zone").mkdir()
    (tmp_path / "zone/result.json").write_text(json.dumps(zone))
    args = SimpleNamespace(out=tmp_path, record=tmp_path / "record.json")
    jd.record(args)
    saved = json.loads(args.record.read_text())
    if change in ("legacy", "valid"):
        assert saved == published
    else:
        assert saved["verdict"] == "DOES_NOT_RUN"
        assert saved["problems"]


def test_addendum_7_decision_and_table_are_the_record():
    d, t = record(), addendum7()
    s3 = d["scroll3"]["trim_overlap"]
    assert (f"**Decision `{d['verdict']}`.** On Scroll 3, {s3['at_or_under_line']} of the trim's {s3['n']} overlap "
            f"joins ({pct1(s3['share_at_or_under_line'])}) are at or under 1.0 voxel (the line: 90%), at a median of "
            f"{s3['q50']:.2f} voxels; the largest is {s3['max']:.2f}") in t  # fmt: skip
    for label, key in SETS:
        assert a7_row(label, d[key]) in t, label
    assert ("The gates passed on all nineteen runs: main and the joins-only trim wrote addendum 6's fibers, and the "
            "trim's check failed addendum 6's fibers round by round") in t  # fmt: skip


def test_addendum_7_predictions_table_is_the_registration_applied_to_the_record():
    d, t = record(), addendum7()
    for claim in ("1. `TRIM_JOINS_TIGHT`. Moderate", "2. main's own overlap joins on Scroll 3 are as tight: at least 90% "
                  "at or under 1.0 voxel. Moderate.", "3. The median distance of the trim's overlap joins on Scroll 3 is "
                  "under 0.5 voxels. Low."):  # fmt: skip
        assert claim in REG, claim
    for name, measured, held in a7_predictions(d):
        assert (
            f"| {name} " in t and f"| {measured} | {'yes' if held else 'no'} |" in t
        ), name


def test_addendum_7_what_it_shows_is_the_record():
    d, t = record(), addendum7()
    cubes = {c: r for s in ("scroll3", "confirm") for c, r in d["cubes"][s].items()}
    overlaps = [
        j for r in cubes.values() for j in r["trim_joins"] if j["kind"] == "overlap"
    ]
    top = max(j["median"] for j in overlaps)
    assert top < 1.4
    assert (
        f"None of the trim's {len(overlaps)} overlap joins on the eighteen cubes reaches 1.4 voxels: the largest is {top:.2f}"
        in t
    )
    zone = [
        j
        for j in d["zone_run"]["trim_joins"]
        if j["kind"] == "overlap" and j["median"] >= 1.4
    ]
    assert len(zone) == 1 and zone[0]["in_main"]
    assert (
        f"On the zone one does, at {zone[0]['median']:.2f}, and main makes that join too"
        in t
    )
    m = d["scroll3"]["main_overlap"]
    main_far = sum(
        x >= 1.4 for r in d["cubes"]["scroll3"].values() for x in r["main_overlaps"]
    )
    assert (
        f"main makes {main_far} of its {m['n']} overlap joins on Scroll 3 at 1.4 voxels or more"
        in t
    )
    g = d["scroll3"]["trim_gap"]
    in_main = sum(
        j["in_main"]
        for r in d["cubes"]["scroll3"].values()
        for j in r["trim_joins"]
        if j["kind"] == "gap"
    )
    assert (f"{g['n']} gap joins on Scroll 3 have a trimmed source, {in_main} of them joins main makes too; their "
            f"lateral offsets have a median of {g['lateral']['q50']:.2f} voxels and reach {g['lateral']['max']:.2f}") in t  # fmt: skip
    s3 = d["scroll3"]["trim_overlap"]
    new = d["scroll3"]["trim_overlap_not_in_main"]
    over = s3["n"] - s3["at_or_under_line"]
    assert (f"A guard at 1.0 voxel would refuse {over} of the trim's {s3['n']} overlap joins on Scroll 3, "
            f"{new['n'] - new['at_or_under_line']} of them joins main does not make") in t  # fmt: skip
    per = d["scroll3"]["by_cube"]
    assert sum(v["over_line"] for v in per.values()) == over
    assert f"at most {max(v['over_line'] for v in per.values())} on any cube" in t


def test_the_strategy_paragraph_states_addendum_7():
    d = record()
    t = (
        " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
        .split("[Finding 140]", 1)[1]
        .split("- [Finding", 1)[0]
    )
    s3 = d["scroll3"]["trim_overlap"]
    top = max(j["median"] for s in ("scroll3", "confirm") for r in d["cubes"][s].values() for j in r["trim_joins"]
              if j["kind"] == "overlap")  # fmt: skip
    assert top < 1.4
    assert (f"`{d['verdict']}`, {s3['at_or_under_line']} of {s3['n']} on Scroll 3 at or under 1.0 voxel (median "
            f"{s3['q50']:.2f}), and none of the eighteen cubes' at 1.4 voxels or more") in t  # fmt: skip
