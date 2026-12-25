"""Finding 157's scorer: the score, the registered table and the comparison, on made-up arms."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/face_follow"))

import compare_0211 as c57  # noqa: E402


@pytest.mark.parametrize(
    "z,ours,low,high,controls,expected",
    [
        (0.82, 0.7669, 0.01, 0.10, [0.1, -0.05], "FOLLOWING_HELPS"),
        (0.8169, 0.7669, 0.01, 0.10, [0.1, -0.05], "FOLLOWING_HELPS"),  # exactly the smallest change counts
        (0.8168, 0.7669, 0.01, 0.10, [0.1, -0.05], "FOLLOWING_NOT_SHOWN"),
        (0.85, 0.7669, -0.001, 0.15, [0.1, -0.05], "FOLLOWING_NOT_SHOWN"),
        (0.85, 0.7669, 0.02, 0.15, [0.43, -0.05], "FOLLOWING_NOT_SHOWN"),  # a control is over half of it
        (0.85, 0.7669, 0.02, 0.15, [0.1, -0.43], "FOLLOWING_NOT_SHOWN"),
        (0.7169, 0.7669, -0.1, -0.01, [0.1, -0.05], "FOLLOWING_HURTS"),
        (0.70, 0.7669, -0.1, 0.01, [0.1, -0.05], "FOLLOWING_NOT_SHOWN"),
        (0.30, 0.7669, -0.6, -0.3, [0.2, -0.05], "FOLLOWING_HURTS"),  # a loss needs no clear controls
        (None, 0.7669, 0.0, 0.0, [0.1, 0.1], "DOES_NOT_RUN"),
        (0.85, 0.7669, 0.02, 0.15, [0.1, None], "DOES_NOT_RUN"),
    ],
)  # fmt: skip
def test_the_registered_table(z, ours, low, high, controls, expected):
    assert c57.verdict(z, ours, {"low": low, "high": high}, controls) == expected


def scene(seed: int = 0) -> dict:
    """A winner's map of strokes on 320 x 448 cells: 35 of the bootstrap's blocks."""
    rng = np.random.default_rng(seed)
    from scipy.ndimage import gaussian_filter

    ink = (gaussian_filter(rng.normal(size=(320, 448)), 2.5) > 0.06).astype(float)
    cells = np.ones(ink.shape, bool)
    cells[:4] = False
    return {
        "studio": ink,
        "cells": cells,
        "theirs_hp": c57.analysis.highpass(np.where(cells, ink, 0.0), cells),
    }


def arm(c: dict, reached: np.ndarray, noise: float, seed: int = 1) -> dict:
    rng = np.random.default_rng(seed)
    carried = np.where(
        reached, c["studio"] + noise * rng.normal(size=reached.shape), np.nan
    )
    other = np.where(reached, rng.normal(size=reached.shape), np.nan)
    half = np.indices(reached.shape)[1] < 224
    which = np.where(reached, np.where(half, 0, 1), -1)
    dist = np.where(reached, np.where(half, 1.0, 3.0), np.inf)
    a = {
        "carried": carried,
        "other": other,
        "which": which,
        "dist": dist,
        "windings": ["w033", "w034"],
        "along": True,
    }
    a["reached"] = c["cells"] & c57.f131.arm_cells(a)
    return a


def test_a_place_the_surfaces_do_not_reach_lowers_the_score_though_not_r_where_they_do():
    c = scene()
    whole, half = np.ones(c["cells"].shape, bool), np.indices(c["cells"].shape)[1] < 224
    a, b = c57.summary(c, arm(c, whole, 0.05)), c57.summary(c, arm(c, half, 0.05))
    assert (
        a["reached"] == 1.0
        and b["reached"] == 0.5
        and b["within_2"] == 0.5
        and a["within_2"] == 0.5
    )
    assert a["Z"] > 0.95 and b["r_where_it_reaches"] > 0.95 and 0.6 < b["Z"] < 0.8
    assert (
        a["by_winding"]["w033"]["cells"]
        == a["by_winding"]["w034"]["cells"]
        == 316 * 224
    )
    assert b["by_winding"]["w034"] == {"cells": 0, "r": None}


ARGS = ["--winner-mesh", "m", "--winner-maps", "m", "--winner-render", "r", "--studio", "s", "--studio-mask", "k",
        "--ours-render-map", "o", "--ours", "ours", "b", "c", "-", "e"]  # fmt: skip


def compared(
    tmp_path, monkeypatch, ours: dict, new: dict, reproduced: bool = True
) -> dict:
    c = scene()
    c["mask_cells"], c["top"] = int(c["cells"].sum()), c["studio"]
    monkeypatch.setattr(c57, "reference", lambda args: c)
    monkeypatch.setattr(
        c57, "load_arm", lambda _c, spec: ours if spec[0] == "ours" else new
    )
    monkeypatch.setattr(c57, "finding_124_again", lambda _c, _a: reproduced)
    if not (tmp_path / "before.json").exists():
        assert c57.main(["before", str(tmp_path / "before.json"), *ARGS]) == 0
    code = c57.main(["run", str(tmp_path / "run.json"), *ARGS, "--new", "new", "b", "c", "d", "e", "--before", str(tmp_path / "before.json")])  # fmt: skip
    got = json.loads((tmp_path / "run.json").read_text())
    assert code == (1 if got["verdict"] == "DOES_NOT_RUN" else 0)
    return got


def test_surfaces_that_reach_more_and_read_as_well_help(tmp_path, monkeypatch):
    c = scene()
    most, all_of_it = (
        np.indices(c["cells"].shape)[1] < 350,
        np.ones(c["cells"].shape, bool),
    )
    got = compared(
        tmp_path, monkeypatch, arm(c, most, 0.2), arm(c, all_of_it, 0.2, seed=2)
    )
    r = got["registered"]
    assert (
        got["verdict"] == "FOLLOWING_HELPS"
        and r["gain"] > 0.05
        and r["gain_bootstrap_95"]["low"] > 0
    )
    assert r["winners_surface_Z"] == 1.0 and abs(r["controls"]["reversed_planes"]) < 0.1
    d = got["described"]
    assert d["only_ours"] == {"share": 0.0, "r": None} and d["only_new"]["share"] == pytest.approx(98 / 448, abs=1e-3)  # fmt: skip
    assert got["before"]["ours"]["Z"] == r["ours_Z"]


def test_the_same_surfaces_again_are_no_help(tmp_path, monkeypatch):
    c = scene()
    a = arm(c, np.ones(c["cells"].shape, bool), 0.2)
    got = compared(tmp_path, monkeypatch, a, a)
    assert got["registered"]["gain"] == 0.0 and got["verdict"] == "FOLLOWING_NOT_SHOWN"


@pytest.mark.parametrize("fault", ["f124", "along", "windings", "before"])
def test_a_failed_check_gives_no_verdict(tmp_path, monkeypatch, fault):
    c = scene()
    whole = np.ones(c["cells"].shape, bool)
    ours, new = arm(c, whole, 0.4), arm(c, whole, 0.1, seed=2)
    if fault == "along":
        new["along"] = False
    if fault == "windings":
        new["windings"] = ["w033", "w099"]
    if (
        fault == "before"
    ):  # our arm no longer scores as it did when the lines were fixed
        monkeypatch.setattr(
            c57, "reference", lambda args: {**c, "mask_cells": 1, "top": c["studio"]}
        )
        monkeypatch.setattr(c57, "load_arm", lambda _c, spec: arm(c, whole, 0.6))
        monkeypatch.setattr(c57, "finding_124_again", lambda _c, _a: True)
        assert c57.main(["before", str(tmp_path / "before.json"), *ARGS]) == 0
    got = compared(tmp_path, monkeypatch, ours, new, reproduced=fault != "f124")
    assert got["verdict"] == "DOES_NOT_RUN" and "registered" not in got


def test_the_geometry_counts_the_winner_s_nodes_inside_the_band(tmp_path):
    import geometry_0211 as g57
    import tifffile

    r, c = np.indices((30, 30))
    sheet = np.stack([np.full(r.shape, 100.0), 20.0 * c + 10, 7000 + 20.0 * r], -1)
    for name, xyz in (("winner", sheet), ("near", sheet + [3.0, 0, 0]), ("far", sheet + [11.0, 0, 0])):  # fmt: skip
        (tmp_path / name).mkdir()
        for i, axis in enumerate("xyz"):
            tifffile.imwrite(tmp_path / name / f"{axis}.tif", xyz[..., i].astype(np.float32))  # fmt: skip
    argv = [str(tmp_path / "g.json"), "--winner-mesh", str(tmp_path / "winner"), "--z", "7100", "7300"]  # fmt: skip
    assert g57.main([*argv, "--surface", "near", str(tmp_path / "near"), "--surface", "far", str(tmp_path / "far")]) == 0  # fmt: skip
    got = json.loads((tmp_path / "g.json").read_text())
    assert got["nodes"] == 10 * 28  # rows 5 to 14; the outermost columns have no normal
    assert got["surfaces"]["near"] == {"within_2": 0.0, "patch_2": 0.0, "within_4": 1.0, "patch_4": 1.0}  # fmt: skip
    assert got["surfaces"]["far"]["within_4"] == 0.0


def test_a_constant_offset_is_told_from_leaving_the_sheet():
    import posthoc_offsets as ph

    rng = np.random.default_rng(0)
    ours = rng.uniform(-1, 1, 1000)
    shifted, strayed = ours - 3.0, np.where(np.arange(1000) < 300, 10.0, ours)
    s, t = ph.side_by_side(ours, shifted), ph.side_by_side(ours, strayed)
    assert s["ours"]["within"]["2"] == 1.0 and s["new"]["within"]["2"] < 0.05
    assert abs(s["new"]["offset"] + 3) < 0.1 and s["new"]["within_after_its_offset"]["2"] == 1.0  # fmt: skip
    assert s["left_the_sheet"] == s["joined_the_sheet"] == 0.0
    assert t["left_the_sheet"] == 0.3 and t["new"]["within_after_its_offset"]["2"] == 0.7  # fmt: skip
