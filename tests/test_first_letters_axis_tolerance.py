"""Finding 141: the axis-tolerance study's shift, sheet count, verdicts and fit arm."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "repro" / "first_letters" / "pherc0211_control"
BAND = ROOT / "repro" / "first_letters" / "eligible_band"
sys.path.insert(0, str(CONTROL))

import axis_tolerance as at  # noqa: E402

HAND = {
    "control_points": [
        {"x": 100.0, "y": 200.0, "z": 7000, "score": 100},
        {"x": 110.0, "y": 190.0, "z": 9000, "score": 100},
    ],
    "metadata": {"source_annotation": "hand"},
}


def test_the_shift_moves_every_control_point_and_nothing_else():
    out = at.shift(HAND, 104, 509)
    assert [(p["y"], p["x"], p["z"]) for p in out["control_points"]] == [
        (304.0, 609.0, 7000),
        (294.0, 619.0, 9000),
    ]
    assert [p["score"] for p in out["control_points"]] == [100, 100]
    assert out["metadata"]["source_annotation"] == "hand"
    assert out["metadata"]["finding_141_shift_yx"] == [104, 509]
    assert HAND["control_points"][0]["x"] == 100.0  # the published axis is not touched


def _rings(n=8, spacing=6, size=129, gaps=False):
    """A mask of n concentric one-pixel rings around the centre, `spacing` pixels apart."""
    yy, xx = np.mgrid[:size, :size]
    r = np.hypot(yy - size // 2, xx - size // 2)
    mask = np.zeros((size, size), bool)
    for k in range(1, n + 1):
        mask |= np.abs(r - k * spacing) < 0.5
    if gaps:  # a one-pixel break inside every ring sample along the ray's first pixels does not add a run
        mask[size // 2, size // 2 + 1] = True
    return mask


def test_crossings_count_each_ring_once_from_the_centre_outwards():
    mask = _rings()
    c = np.array([64.0, 64.0])
    assert at.crossings(mask, c, c + [0, 50]) == 8
    assert at.crossings(mask, c, c + [0, 20]) == 3
    assert at.crossings(mask, c, c) == 0


def test_crossings_merge_runs_closer_than_the_gap():
    mask = np.zeros((5, 40), bool)
    mask[2, [5, 7, 20, 30, 31]] = (
        True  # 5 and 7 are one gap of one apart; 30-31 are one run
    )
    a, b = np.array([2.0, 0.0]), np.array([2.0, 39.0])
    assert at.crossings(mask, a, b, gap=2) == 3
    assert at.crossings(mask, a, b, gap=1) == 4


def test_between_counts_the_sheets_from_the_published_axis_to_the_shifted_one(tmp_path):
    zarr = pytest.importorskip("zarr")
    planes = np.stack([_rings()] * 4).astype(np.uint8) * 255
    store = zarr.open_group(str(tmp_path / "slab.zarr"), mode="w")
    store.create_dataset("2", data=planes, chunks=(4, 129, 129))
    hand = {
        "control_points": [
            {"x": 64 * 4, "y": 64 * 4, "z": 0},
            {"x": 64 * 4, "y": 64 * 4, "z": 100},
        ]
    }
    out = at.between(tmp_path / "slab.zarr", hand, at.shift(hand, 0, 20 * 4), [0, 8])
    assert out["by_z"] == {
        "0": {"distance_voxels": 80.0, "sheets": 3},
        "8": {"distance_voxels": 80.0, "sheets": 3},
    }
    assert out["sheets_median"] == 3.0


@pytest.mark.parametrize(
    ("f137", "f141"),
    [
        ("WRONG_HAND_READS_ALIKE", "AXIS_READS_ALIKE"),
        ("WRONG_HAND_READS_PARTLY", "AXIS_READS_PARTLY"),
        ("WRONG_HAND_DOES_NOT_READ", "AXIS_DOES_NOT_READ"),
        ("DOES_NOT_RUN", "DOES_NOT_RUN"),
    ],
)
def test_each_arm_reads_finding_137s_table_under_its_own_names(f137, f141):
    assert at.arm_verdict(f137) == f141


def test_an_unknown_arm_verdict_is_refused():
    with pytest.raises(ValueError):
        at.arm_verdict("SOMETHING_ELSE")
    with pytest.raises(ValueError):
        at.summary("AXIS_READS_ALIKE", "WRONG_HAND_READS_ALIKE")


@pytest.mark.parametrize(
    ("long", "cross", "verdict"),
    [
        ("AXIS_READS_ALIKE", "AXIS_READS_ALIKE", "TOLERATES_15_SHEETS"),
        ("AXIS_READS_ALIKE", "AXIS_READS_PARTLY", "TOLERATES_15_SHEETS_PARTLY"),
        ("AXIS_READS_PARTLY", "AXIS_READS_PARTLY", "TOLERATES_15_SHEETS_PARTLY"),
        ("AXIS_READS_ALIKE", "AXIS_DOES_NOT_READ", "DOES_NOT_TOLERATE_15_SHEETS"),
        ("AXIS_DOES_NOT_READ", "AXIS_READS_PARTLY", "DOES_NOT_TOLERATE_15_SHEETS"),
        # a failed arm gives no verdict, even beside a read
        ("AXIS_READS_ALIKE", "DOES_NOT_RUN", "DOES_NOT_RUN"),
        ("DOES_NOT_RUN", "AXIS_DOES_NOT_READ", "DOES_NOT_RUN"),
    ],
)
def test_the_registered_table_over_both_arms(long, cross, verdict):
    assert at.summary(long, cross) == verdict


def test_the_compare_wrapper_relabels_finding_137s_record(tmp_path, monkeypatch):
    def fake_main(argv):
        Path(argv[1]).write_text(
            json.dumps(
                {"finding": 137, "verdict": "WRONG_HAND_READS_PARTLY", "registered": {}}
            )
        )
        return 0

    monkeypatch.setattr(at.f137, "main", fake_main)
    out = tmp_path / "compare.json"
    assert at.main(["compare", str(out), "--arm", "right"]) == 0
    record = json.loads(out.read_text())
    assert (record["finding"], record["verdict"], record["f137_verdict"]) == (
        141,
        "AXIS_READS_PARTLY",
        "WRONG_HAND_READS_PARTLY",
    )
    assert not (tmp_path / "compare.f137.json").exists()
    assert at.main(["compare", str(out)]) == 2  # measured once


def test_the_compare_wrapper_fails_on_a_run_that_did_not_finish(tmp_path, monkeypatch):
    def fake_main(argv):
        Path(argv[1]).write_text(
            json.dumps(
                {
                    "verdict": "DOES_NOT_RUN",
                    "why": "a render samples against the winner",
                }
            )
        )
        return 1

    monkeypatch.setattr(at.f137, "main", fake_main)
    out = tmp_path / "compare.json"
    assert at.main(["compare", str(out)]) == 1
    assert json.loads(out.read_text())["verdict"] == "DOES_NOT_RUN"


def test_an_unscored_winding_is_left_out_of_the_distance_bins():
    quality = {
        "windings": {
            "w010": {"excess": 0.2},
            "w011": None,
            "w012": {"excess": 0.4},
            "w013": "unscored",
            "w014": {"excess": None},
            "w015": 3,
            "w016": {"excess": 0.0},
        }
    }
    distances = {
        "w010": 1200.0,
        "w011": 1200.0,
        "w012": 400.0,
        "w013": 1200.0,
        "w014": 1200.0,
        "w015": 1200.0,
        "w016": 1600.0,
    }
    out = at.by_distance(quality, distances)
    assert out["bins"]["1000-1500"] == {"windings": 1, "excess_median": 0.2}
    assert out["bins"]["0-500"] == {"windings": 1, "excess_median": 0.4}
    assert out["bins"]["1500-"] == {"windings": 1, "excess_median": 0.0}
    assert out["outer_windings"] == 1 and out["outer_excess_median"] == 0.2
    empty = at.by_distance(
        {"windings": {"w010": None, "w011": "unscored"}},
        {"w010": 1200.0, "w011": 1200.0},
    )
    assert empty["outer_windings"] == 0 and empty["outer_excess_median"] is None
    assert (
        at.outer_verdict({"outer_excess_median": 0.2, "outer_windings": 26}, empty)
        == "OUTER_NOT_MEASURED"
    )


def test_the_summary_command_reads_both_arms(tmp_path):
    (tmp_path / "long.json").write_text(
        json.dumps({"verdict": "AXIS_READS_ALIKE", "registered": {"wrong": {"r": 0.8}}})
    )
    (tmp_path / "cross.json").write_text(json.dumps({"verdict": "DOES_NOT_RUN"}))
    out = tmp_path / "summary.json"
    assert (
        at.main(
            [
                "summary",
                str(out),
                str(tmp_path / "long.json"),
                str(tmp_path / "cross.json"),
            ]
        )
        == 0
    )
    record = json.loads(out.read_text())
    assert record["verdict"] == "DOES_NOT_RUN"
    assert record["arms"]["long"]["verdict"] == "AXIS_READS_ALIKE"


def _arm(*argv, axis=None):
    """The fit launcher's handling of its arguments, run alone, with FL_AXIS set or not."""
    text = (BAND / "run_fit.sh").read_text()
    first = text.index("ARM=${1:?")
    block = text[first : text.index("OUT=$R/work/fit_$ARM", first)]
    script = "set -u\n" + block + 'echo "$KIND|$OUTER|$FLIP|$STEPS|$AXIS"\n'
    env = {"PATH": "/usr/bin:/bin"}
    if axis is not None:
        env["FL_AXIS"] = str(axis)
    return subprocess.run(
        ["bash", "-c", script, "run_fit.sh", *argv],
        capture_output=True,
        text=True,
        env=env,
    )


def test_an_axis_arm_is_the_full_fit_with_only_the_axis_file_named(tmp_path):
    axis = tmp_path / "axis.json"
    axis.write_text(json.dumps(HAND))
    result = _arm("full-axislong", axis=axis)
    assert (result.returncode, result.stdout.strip()) == (0, f"full|||30000|{axis}"), (
        result.stderr
    )
    assert _arm("full").stdout.strip() == "full|||30000|"


@pytest.mark.parametrize(
    ("argv", "axis", "message"),
    [
        (("full-axislong",), None, "needs FL_AXIS"),
        (("full-axis",), "x", "unknown arm"),
        (("full-axisLong",), "x", "unknown arm"),
        (("full-axislong", "300"), "x", "takes no step count"),
        (("full-axislong",), "missing", "no umbilicus file"),
    ],
)
def test_the_fit_launcher_refuses_an_axis_arm_without_its_file(
    tmp_path, argv, axis, message
):
    path = None
    if axis == "x":
        path = tmp_path / "axis.json"
        path.write_text("{}")
    elif axis == "missing":
        path = tmp_path / "nowhere.json"
    result = _arm(*argv, axis=path)
    assert result.returncode != 0 and result.stdout == ""
    assert message in result.stderr


def test_the_axis_arm_copies_the_dataset_with_only_the_axis_replaced():
    text = (BAND / "run_fit.sh").read_text()
    block = text[text.index('if [ -n "${AXIS:-}" ]; then') :]
    block = block[: block.index("\nfi\n")]
    assert 'cp "$R/dataset/spiral-scroll.json" "$DATASET/spiral-scroll.json"' in block
    assert 'cp "$AXIS" "$DATASET/umbilicus.json"' in block
    assert 'ln -s "$R/dataset/tracks" "$DATASET/tracks"' in block


def test_the_axis_arm_fits_a_copy_of_the_dataset_that_differs_only_in_the_axis(
    tmp_path,
):
    import os

    band = tmp_path / "band"
    dataset = band / "dataset"
    (dataset / "tracks").mkdir(parents=True)
    spec = {"spiral_outward_sense": "ACW", "volume": "v"}
    (dataset / "spiral-scroll.json").write_text(json.dumps(spec))
    (dataset / "umbilicus.json").write_text(json.dumps(HAND))
    axis = tmp_path / "axis.json"
    axis.write_text(json.dumps(at.shift(HAND, 104, 509)))
    out = band / "work" / "fit_full-axislong"
    out.mkdir(parents=True)
    text = (BAND / "run_fit.sh").read_text()
    first = text.index("DATASET=$R/dataset\n")
    block = text[first : text.index("export FIT_SPIRAL_OUT_DIR=$OUT", first)]
    env = dict(
        os.environ,
        R=str(band),
        OUT=str(out),
        PY=sys.executable,
        SENSE="ACW",
        FLIP="",
        AXIS=str(axis),
    )
    result = subprocess.run(["bash", "-c", "set -u\n" + block + 'echo "$DATASET|$SENSE"\n'],
                            capture_output=True, text=True, env=env)  # fmt: skip
    copy = out / "dataset"
    assert (result.returncode, result.stdout.strip().splitlines()[-1]) == (
        0,
        f"{copy}|ACW",
    ), result.stderr
    assert json.loads((copy / "spiral-scroll.json").read_text()) == spec
    assert json.loads((copy / "umbilicus.json").read_text()) == at.shift(HAND, 104, 509)
    assert (copy / "tracks").resolve() == (dataset / "tracks").resolve()
    assert (
        json.loads((dataset / "umbilicus.json").read_text()) == HAND
    )  # the published axis is left as it was
    assert "FIT_AXIS " in result.stdout


def test_the_chain_runs_each_arm_with_its_registered_shift():
    text = (CONTROL / "run_axis_tolerance.sh").read_text()
    assert "\narm long 104 509\n" in text
    assert "\narm cross 333 -68\n" in text
    assert 'FL_AXIS="$OUT/axis.json" bash "$BAND/run_fit.sh" "$FIT"' in text
    assert "BETWEEN_Z=(7700 8000 8400 8800 9100)" in text
