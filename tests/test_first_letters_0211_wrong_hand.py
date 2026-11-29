"""Finding 137's rules: the registered verdict table, the orientation check, the flip record and the winding choice."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "wrong_hand", ROOT / "repro/first_letters/pherc0211_control/wrong_hand.py"
)
wh = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = wh
spec.loader.exec_module(wh)

RIGHT = {
    "r": 0.8247,
    "control_wrong_side": -0.0471,
    "control_slid": {"largest_absolute": 0.1141},
    "cell_share": 0.8309,
}


def arm(r, share, wrong_side=-0.05, slid=0.11):
    return {
        "r": r,
        "control_wrong_side": wrong_side,
        "control_slid": {"largest_absolute": slid},
        "cell_share": share,
    }


@pytest.mark.parametrize(
    "wrong, expected",
    [
        (
            arm(0.8205, 0.8312),
            "WRONG_HAND_READS_ALIKE",
        ),  # finding 131's rerun as a stand-in
        (
            arm(0.7747, 0.665),
            "WRONG_HAND_READS_ALIKE",
        ),  # both edges: r - 0.05, 0.8 of the share
        (arm(0.7746, 0.80), "WRONG_HAND_READS_PARTLY"),  # just below the margin
        (
            arm(0.82, 0.66),
            "WRONG_HAND_READS_PARTLY",
        ),  # reads alike where it reaches, reaches less
        (arm(0.40, 0.30), "WRONG_HAND_READS_PARTLY"),
        (arm(0.39, 0.80), "WRONG_HAND_DOES_NOT_READ"),
        (
            arm(0.80, 0.24),
            "WRONG_HAND_DOES_NOT_READ",
        ),  # reaches under a quarter of the winner's cells
        (
            arm(0.80, 0.80, slid=0.41),
            "WRONG_HAND_DOES_NOT_READ",
        ),  # a control within half of r
        (arm(0.80, 0.80, wrong_side=-0.41), "WRONG_HAND_DOES_NOT_READ"),
        (arm(None, 0.80), "WRONG_HAND_DOES_NOT_READ"),
    ],
)
def test_the_registered_table(wrong, expected):
    assert wh.verdict(RIGHT, wrong, True) == expected


def test_no_verdict_without_finding_124_again_or_without_numbers():
    assert wh.verdict(RIGHT, arm(0.82, 0.83), False) == "DOES_NOT_RUN"
    assert wh.verdict(None, arm(0.82, 0.83), True) == "DOES_NOT_RUN"
    assert wh.verdict(RIGHT, None, True) == "DOES_NOT_RUN"
    assert wh.verdict(RIGHT, arm(0.82, None), True) == "DOES_NOT_RUN"


def test_constants_are_the_registered_ones():
    assert (wh.MARGIN, wh.SHARE_ALIKE, wh.SHARE_PARTLY, wh.PARTLY, wh.RATIO, wh.F124_R) == (
        0.05, 0.8, 0.25, 0.40, 2.0, 0.8247,
    )  # fmt: skip
    assert (wh.Z_BEGIN, wh.Z_END, wh.N_READ) == (7650, 9150, 4)


@pytest.mark.parametrize(
    "cosines, flipped, ok",
    [
        ([-0.99, -0.98], [True, True], True),
        (
            [-0.99, 0.97],
            [True, False],
            True,
        ),  # a kept render whose normals already agree
        (
            [0.99],
            [True],
            False,
        ),  # flipped although the normals agree: samples against the winner
        ([-0.99], [False], False),
        ([None], [True], False),
    ],
)
def test_every_render_must_sample_along_the_winners_normals(cosines, flipped, ok):
    assert wh.sampled_along_the_winner(cosines, flipped) is ok


def test_the_flip_record(tmp_path):
    assert wh.flips("-", ["w033", "w034"]) == {"w033": True, "w034": True}
    record = {
        "w040.tifxyz": {"render": "flip"},
        "w041.tifxyz": {"render": "keep"},
        "w042.tifxyz": {"render": None},
    }
    (tmp_path / "o.json").write_text(json.dumps(record))
    assert wh.flips(str(tmp_path / "o.json"), ["w040", "w041"]) == {
        "w040": True,
        "w041": False,
    }
    with pytest.raises(SystemExit, match="no render decision for w042"):
        wh.flips(str(tmp_path / "o.json"), ["w042"])


def _mesh(path: Path, xyz: np.ndarray) -> None:
    path.mkdir(parents=True)
    for i, a in enumerate("xyz"):
        tifffile.imwrite(path / f"{a}.tif", xyz[..., i].astype(np.float32))
    (path / "meta.json").write_text(json.dumps({"scale": [0.05, 0.05]}))


def _sheet(rows: int, cols: int, y: float, col0: int = 0) -> np.ndarray:
    """A flat sheet at height y, nodes 20 voxels apart, inside the band (z from 8000)."""
    i, j = np.mgrid[0:rows, 0:cols].astype(np.float64)
    return np.stack([(j + col0) * 20.0, np.full_like(i, y), 8000 + i * 20.0], axis=-1)


def test_choose_takes_the_windings_that_reach_the_winner_most(tmp_path):
    _mesh(tmp_path / "winner", _sheet(6, 12, 100.0))
    fit = tmp_path / "fitted"
    _mesh(fit / "w010", _sheet(6, 12, 101.0))  # on the winner, all of it
    _mesh(fit / "w011", _sheet(6, 6, 103.0))  # 3 voxels off, half of it
    _mesh(fit / "w012", _sheet(6, 12, 110.0))  # 10 voxels off: beyond 4
    _mesh(
        fit / "w010_spliced", _sheet(6, 12, 100.0)
    )  # villa's copy, not a winding of the fit
    out = wh.choose(fit, tmp_path / "winner", n=4)
    assert out["windings"] == 3
    assert out["chosen"] == ["w010", "w011"]  # w012 reaches nothing and is not read
    counts = out["points_within_accept"]
    assert counts["w010"] > counts["w011"] > 0 and counts["w012"] == 0
    assert out["described"]["winner_points_within_accept_of_any_winding"] == 1.0
    assert (
        out["described"]["winner_points_within_2_of_any_winding"] == 1.0
    )  # w010 is 1 voxel off everywhere


def test_an_arm_that_reaches_almost_nothing_gets_a_share_and_no_r():  # amendment 1
    cells = np.zeros((40, 40), bool)
    cells[:10, :10] = (
        True  # 100 cells, under the 1,000 that finding 121 asks of a winding
    )
    numbers = wh.arm_numbers(np.zeros((40, 40)), {}, cells, mask_cells=1000)
    assert numbers == {
        "cells": 100,
        "r": None,
        "control_wrong_side": None,
        "control_slid": None,
        "cell_share": 0.1,
    }
    assert wh.verdict(RIGHT, numbers, True) == "WRONG_HAND_DOES_NOT_READ"


def test_a_fit_that_never_reaches_the_winner_is_recorded_as_not_reading(
    tmp_path,
):  # amendment 1
    _mesh(tmp_path / "winner", _sheet(6, 12, 100.0))
    fit = tmp_path / "fitted"
    _mesh(fit / "w010", _sheet(6, 12, 150.0))
    listing, out = tmp_path / "list.txt", tmp_path / "choose.json"
    assert (
        wh.main(["choose", str(fit), str(tmp_path / "winner"), str(out), str(listing)])
        == 0
    )
    assert listing.read_text() == "" and json.loads(out.read_text())["chosen"] == []
    record = tmp_path / "compare.json"
    assert wh.main(["unreached", str(record), str(out)]) == 0
    result = json.loads(record.read_text())
    assert result["verdict"] == "WRONG_HAND_DOES_NOT_READ"
    assert result["registered"]["wrong"]["cell_share"] == 0.0


# --- the table's edges ------------------------------------------------------------------------------------------


def test_a_quarter_of_the_winners_cells_is_enough_to_read_partly():
    assert wh.verdict(RIGHT, arm(0.80, 0.25), True) == "WRONG_HAND_READS_PARTLY"


def test_a_control_exactly_half_of_r_still_clears():
    assert (
        wh.verdict(RIGHT, arm(0.80, 0.80, slid=0.40), True) == "WRONG_HAND_READS_ALIKE"
    )
    assert (
        wh.verdict(RIGHT, arm(0.80, 0.80, wrong_side=-0.40), True)
        == "WRONG_HAND_READS_ALIKE"
    )


def test_alike_holds_at_both_of_its_edges_exactly():
    right = {**RIGHT, "r": 0.5, "cell_share": 0.5}
    at_margin = right["r"] - wh.MARGIN  # the same subtraction the rule makes
    assert (
        wh.verdict(right, arm(at_margin, 0.5, wrong_side=0.0, slid=0.0), True)
        == "WRONG_HAND_READS_ALIKE"
    )
    at_share = wh.SHARE_ALIKE * right["cell_share"]  # 0.4
    assert (
        wh.verdict(right, arm(0.5, at_share, wrong_side=0.0, slid=0.0), True)
        == "WRONG_HAND_READS_ALIKE"
    )


@pytest.mark.parametrize(
    "wrong",
    [
        {**arm(0.80, 0.80), "control_wrong_side": None},
        {**arm(0.80, 0.80), "control_slid": None},
        {**arm(0.80, 0.80), "control_slid": {"largest_absolute": None}},
    ],
)
def test_a_missing_control_does_not_read(wrong):
    assert wh.verdict(RIGHT, wrong, True) == "WRONG_HAND_DOES_NOT_READ"


# --- the winding choice -----------------------------------------------------------------------------------------


def test_only_the_winners_points_inside_the_band_are_queried(tmp_path):
    # From z 7550 to 9250: lattice points fall on both sides of the band.
    sheet = _sheet(86, 3, 100.0)
    sheet[..., 2] = 7550 + np.mgrid[0:86, 0:3][0] * 20.0
    _mesh(tmp_path / "winner", sheet)
    (tmp_path / "fitted").mkdir()
    points, ok = wh.analysis.lattice_points(
        *wh.analysis.load_tifxyz(tmp_path / "winner")
    )
    z = points[ok][:, 2]
    inside = int(((z >= wh.Z_BEGIN) & (z < wh.Z_END)).sum())
    assert 0 < inside < len(z) and (z < wh.Z_BEGIN).any() and (z >= wh.Z_END).any()
    assert (
        wh.choose(tmp_path / "fitted", tmp_path / "winner")["winner_points_in_band"]
        == inside
    )


def test_choose_skips_a_winding_without_its_meshes_and_breaks_ties_by_name(tmp_path):
    _mesh(tmp_path / "winner", _sheet(6, 12, 100.0))
    fit = tmp_path / "fitted"
    _mesh(fit / "w021", _sheet(6, 12, 101.0))
    _mesh(fit / "w020", _sheet(6, 12, 99.0))  # the same reach, one voxel the other side
    (fit / "w019").mkdir()  # a winding whose meshes were never written
    (fit / "w019" / "meta.json").write_text("{}")
    out = wh.choose(fit, tmp_path / "winner", n=4)
    assert out["windings"] == 2 and out["chosen"] == ["w020", "w021"]
    assert wh.choose(fit, tmp_path / "winner", n=1)["chosen"] == ["w020"]
    assert (
        out["rule"]
        == "the 4 raw windings with the most winner lattice points within 4.0 voxels"
    )


def test_choose_reads_n_and_lists_at_least_eight(tmp_path):
    _mesh(tmp_path / "winner", _sheet(6, 12, 100.0))
    fit = tmp_path / "fitted"
    for k in range(3):
        _mesh(fit / f"w03{k}", _sheet(6, 12, 100.5 + k))
    out = wh.choose(fit, tmp_path / "winner", n=1)
    assert out["chosen"] == ["w030"]
    assert list(out["points_within_accept"]) == ["w030", "w031", "w032"]


# --- an arm's numbers ------------------------------------------------------------------------------------------


def test_an_arm_with_exactly_the_minimum_of_cells_is_scored(monkeypatch):
    seen = []

    def scored(studio, arm_, cells):
        seen.append(int(cells.sum()))
        return {
            "cells": int(cells.sum()),
            "r": 0.5,
            "control_wrong_side": 0.1,
            "control_slid": {},
        }

    monkeypatch.setattr(wh.f131, "scored", scored)
    cells = np.zeros((50, 50), bool)
    cells.flat[: wh.MIN_CELLS] = True
    numbers = wh.arm_numbers(np.zeros((50, 50)), {}, cells, mask_cells=3 * wh.MIN_CELLS)
    assert seen == [wh.MIN_CELLS]
    assert numbers == {"cells": wh.MIN_CELLS, "r": 0.5, "control_wrong_side": 0.1, "control_slid": {},
                       "cell_share": 0.3333}  # fmt: skip


# --- the command ------------------------------------------------------------------------------------------------


def _fit_that_reaches(tmp_path):
    _mesh(tmp_path / "winner", _sheet(6, 12, 100.0))
    fit = tmp_path / "fitted"
    _mesh(fit / "w010", _sheet(6, 12, 101.0))
    _mesh(fit / "w011", _sheet(6, 6, 103.0))
    return fit


def test_choose_writes_one_winding_a_line_and_prints_no_counts(tmp_path, capsys):
    fit = _fit_that_reaches(tmp_path)
    listing, out = tmp_path / "list.txt", tmp_path / "choose.json"
    assert (
        wh.main(["choose", str(fit), str(tmp_path / "winner"), str(out), str(listing)])
        == 0
    )
    assert listing.read_text() == "w010\nw011\n"
    text = out.read_text()
    assert text.endswith("}\n") and "points_within_accept" in json.loads(text)
    printed = json.loads(capsys.readouterr().out)
    assert "points_within_accept" not in printed and printed["chosen"] == [
        "w010",
        "w011",
    ]


def test_the_command_measures_once(tmp_path):
    fit = _fit_that_reaches(tmp_path)
    listing, out = tmp_path / "list.txt", tmp_path / "choose.json"
    out.write_text("earlier\n")
    assert (
        wh.main(["choose", str(fit), str(tmp_path / "winner"), str(out), str(listing)])
        == 2
    )
    assert out.read_text() == "earlier\n" and not listing.exists()
    out.unlink()
    listing.write_text("w099\n")
    assert (
        wh.main(["choose", str(fit), str(tmp_path / "winner"), str(out), str(listing)])
        == 2
    )
    assert listing.read_text() == "w099\n" and not out.exists()


def _compare_args(out, names):
    flags = [
        "--winner-mesh",
        "--winner-maps",
        "--winner-render",
        "--studio",
        "--studio-mask",
        "--ours-render-map",
    ]
    args = ["compare", str(out)]
    for flag in flags:
        args += [flag, "unused"]
    for name in names:
        args += ["--arm", name, "finals", "renders", "maps", "-", "list.txt"]
    return args


def test_compare_needs_a_right_and_a_wrong_arm(tmp_path):
    with pytest.raises(SystemExit, match="the arms are right and wrong"):
        wh.main(_compare_args(tmp_path / "compare.json", ["right", "left"]))
    assert not (tmp_path / "compare.json").exists()


def test_a_comparison_that_does_not_run_exits_non_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(
        wh, "compare_cmd", lambda args: {"finding": 137, "verdict": "DOES_NOT_RUN"}
    )
    assert wh.main(_compare_args(tmp_path / "compare.json", ["wrong", "right"])) == 1
    assert (
        json.loads((tmp_path / "compare.json").read_text())["verdict"] == "DOES_NOT_RUN"
    )
