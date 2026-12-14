"""axis_split.py: finding 142's area-weighted distance from an estimated axis, and the near/far split of excess."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "repro/first_letters/eligible_band")
)
import axis_split as A  # noqa: E402


def _flat(rows, cols, step=1.0, z=0.0):
    yy, xx = np.mgrid[0:rows, 0:cols].astype(np.float64) * step
    return np.stack([xx, yy, np.full_like(xx, z)], -1)


def test_each_node_gets_a_quarter_of_each_cell_it_bounds():
    xyz = _flat(3, 3, step=2.0)  # four 2x2 cells, area 4 each
    w = A.node_weights(xyz, np.ones((3, 3), bool))
    assert w.sum() == pytest.approx(16.0)
    assert w[1, 1] == pytest.approx(4.0)  # interior: four quarters
    assert w[0, 1] == pytest.approx(2.0) and w[0, 0] == pytest.approx(1.0)


def test_a_cell_with_a_missing_corner_counts_for_nothing():
    xyz = _flat(2, 3)
    valid = np.ones((2, 3), bool)
    valid[0, 2] = False
    w = A.node_weights(xyz, valid)
    assert w.sum() == pytest.approx(1.0)  # only the left cell
    assert w[1, 2] == 0.0 and w[0, 2] == 0.0
    xyz[0, 2] = np.nan  # a missing node's coordinates are never used
    assert np.isfinite(A.node_weights(xyz, valid)).all()


def test_the_cell_is_split_along_the_registered_diagonal():
    xyz = _flat(2, 2)
    xyz[1, 1, 2] = 1.0  # lift one corner: the two diagonals now give different areas
    w = A.node_weights(xyz, np.ones((2, 2), bool))
    p00, p01, p10, p11 = xyz[0, 0], xyz[0, 1], xyz[1, 0], xyz[1, 1]
    want = 0.5 * np.linalg.norm(np.cross(p10 - p00, p01 - p00)) + 0.5 * np.linalg.norm(
        np.cross(p11 - p10, p11 - p01)
    )
    other = 0.5 * np.linalg.norm(np.cross(p10 - p00, p11 - p00)) + 0.5 * np.linalg.norm(
        np.cross(p11 - p00, p01 - p00)
    )
    assert (
        w.sum() == pytest.approx(want) and abs(want - other) > 0.04
    )  # 1.366 against 1.414


def test_weighted_median():
    assert (
        A.weighted_median(np.array([1.0, 2.0, 3.0]), np.array([1.0, 1.0, 1.0])) == 2.0
    )
    assert (
        A.weighted_median(np.array([1.0, 2.0, 3.0]), np.array([1.0, 1.0, 10.0])) == 3.0
    )
    assert (
        A.weighted_median(np.array([5.0, 1.0]), np.array([1.0, 1.0])) == 1.0
    )  # half reached at the first
    assert A.weighted_median(np.array([1.0]), np.array([0.0])) is None


def test_node_spacing_does_not_move_the_area_weighted_distance():
    """The fit crowds nodes toward the axis; weighting by area undoes that, a plain node median does not."""
    axis = np.array(
        [[0.0, 10.0], [0.0, 0.0], [0.0, 0.0]]
    )  # rows z, x, y: the axis on z through the origin
    xs = np.concatenate(
        [np.linspace(100, 200, 41), np.linspace(205, 1000, 10)]
    )  # dense near, sparse far
    rows = np.arange(3, dtype=np.float64)[:, None] * np.ones(xs.size)
    xyz = np.stack(
        [np.broadcast_to(xs, rows.shape), rows, rows], -1
    )  # x; y and z one voxel per row
    r = A.winding_distance(xyz, np.ones(rows.shape, bool), axis)
    assert r["node_median_r"] < 200 < r["area_weighted_median_r"]
    # half of the strip's area (width 900) lies beyond x = 550: the weighted median is the node at or past it
    assert 470 <= r["area_weighted_median_r"] <= 560


def test_split_by_threshold_and_the_comparison():
    rows = {
        "w010": {"area_weighted_median_r": 300.0, "excess": 0.05, "near": True},
        "w011": {"area_weighted_median_r": 900.0, "excess": 0.07, "near": True},
        "w012": {"area_weighted_median_r": 1200.0, "excess": 0.10, "near": False},
        "w013": {"area_weighted_median_r": 1500.0, "excess": -0.02, "near": False},
        "w014": {"area_weighted_median_r": 1800.0, "excess": 0.12, "near": False},
    }
    s = A.split(rows, 1000.0, 500.0)
    assert s["near"] == {
        "windings": 2,
        "excess_median": 0.06,
        "positive_share": 1.0,
        "first": "w010",
        "last": "w011",
    }
    assert (
        s["far"]["windings"] == 3
        and s["far"]["excess_median"] == 0.1
        and s["far"]["positive_share"] == 0.6667
    )
    assert s["near_excess_median_below_far"] is True
    assert s["within_500"]["windings"] == 1 and s["within_500"]["first"] == "w010"
    rows["w010"]["excess"] = 0.5
    rows["w011"]["excess"] = 0.5
    assert A.split(rows, 1000.0, 500.0)["near_excess_median_below_far"] is False


MISSING = object()


def _run_main(tmp_path, monkeypatch, windings):
    run = tmp_path / "run"
    (run / "work").mkdir(parents=True)
    (run / "dataset").mkdir()
    quality = {"meshes": str(tmp_path / "meshes"), "windings": windings}
    if windings is MISSING:
        del quality["windings"]
    (run / "work/quality_full.json").write_text(json.dumps(quality))
    (run / "work/studio_windings_full.txt").write_text("w010\n")
    umbilicus = np.array([[0.0, 100.0], [0.0, 0.0], [0.0, 0.0]])
    monkeypatch.setattr(A.band_index, "axis", lambda path: umbilicus)
    loaded = []

    def load(path):
        loaded.append(Path(path).name)
        return _flat(3, 3, step=100.0, z=50.0), np.ones((3, 3), bool)

    monkeypatch.setattr(A.band_index.analysis, "load_tifxyz", load)
    out = tmp_path / "split.json"
    monkeypatch.setattr(sys, "argv", ["axis_split", str(run), str(out)])
    return out, loaded


def test_main_skips_a_winding_the_quality_step_left_unscored(
    tmp_path, monkeypatch, capsys
):
    windings = {"w010": {"excess": 0.05}, "w011": None, "w012": {"excess": -0.01}}
    out, loaded = _run_main(tmp_path, monkeypatch, windings)
    assert sum(q is None for q in windings.values()) == 1
    A.main()
    record = json.loads(out.read_text())
    assert sorted(record["windings"]) == ["w010", "w012"]
    assert loaded == ["w010", "w012"]
    assert record["windings"]["w010"]["read"] is True
    assert record["windings"]["w012"]["read"] is False
    printed = json.loads(capsys.readouterr().out)
    assert printed["near"]["windings"] == 2
    assert printed["skipped_unscored"] == 1
    assert record["skipped_unscored"] == 1


@pytest.mark.parametrize("windings", [None, {}, {"w010": None}, MISSING])
def test_main_stops_with_a_message_when_no_winding_was_scored(
    tmp_path, monkeypatch, windings
):
    out, _ = _run_main(tmp_path, monkeypatch, windings)
    with pytest.raises(SystemExit) as e:
        A.main()
    assert "nothing to split" in str(e.value)
    assert not out.exists()


@pytest.mark.parametrize("windings", [None, {}, {"w010": None}, MISSING])
def test_main_reports_no_scores_before_reading_missing_companions(
    tmp_path, monkeypatch, windings
):
    run = tmp_path / "run"
    (run / "work").mkdir(parents=True)
    quality = {} if windings is MISSING else {"windings": windings}
    (run / "work/quality_full.json").write_text(json.dumps(quality))
    out = tmp_path / "split.json"
    monkeypatch.setattr(sys, "argv", ["axis_split", str(run), str(out)])

    with pytest.raises(SystemExit, match="nothing to split"):
        A.main()

    assert not out.exists()


def test_main_records_the_skipped_unscored_count_in_the_written_record(
    tmp_path, monkeypatch, capsys
):
    windings = {
        "w010": {"excess": 0.05},
        "w011": None,
        "w012": {"excess": -0.01},
        "w013": None,
    }
    out, _ = _run_main(tmp_path, monkeypatch, windings)
    A.main()
    record = json.loads(out.read_text())
    assert record["skipped_unscored"] == 2
    assert json.loads(capsys.readouterr().out)["skipped_unscored"] == 2


def test_main_records_zero_skipped_when_every_winding_was_scored(tmp_path, monkeypatch):
    out, _ = _run_main(tmp_path, monkeypatch, {"w010": {"excess": 0.05}})
    A.main()
    assert json.loads(out.read_text())["skipped_unscored"] == 0


NON_DICT = ["unscored", 3, [0.1], True]


@pytest.mark.parametrize("entry", NON_DICT)
def test_main_skips_a_non_dict_winding_entry_as_studio_band_does(
    tmp_path, monkeypatch, capsys, entry
):
    windings = {"w010": {"excess": 0.05}, "w011": entry, "w012": {"excess": -0.01}}
    out, loaded = _run_main(tmp_path, monkeypatch, windings)
    A.main()
    record = json.loads(out.read_text())
    assert sorted(record["windings"]) == ["w010", "w012"]
    assert loaded == ["w010", "w012"]
    assert record["skipped_unscored"] == 1
    assert json.loads(capsys.readouterr().out)["skipped_unscored"] == 1


@pytest.mark.parametrize("entry", NON_DICT)
def test_main_stops_with_a_message_when_every_entry_is_a_non_dict(
    tmp_path, monkeypatch, entry
):
    out, _ = _run_main(tmp_path, monkeypatch, {"w010": entry})
    with pytest.raises(SystemExit, match="nothing to split"):
        A.main()
    assert not out.exists()
