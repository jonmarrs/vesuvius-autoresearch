"""Finding 137's rules: the registered verdict table, the orientation check, the flip record and the winding choice."""

import importlib.util
import json
import os
import signal
import subprocess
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


# --- run_wrong_hand.sh: each block taken from the script's text and run under bash -u with stand-in commands -----

SCRIPT = ROOT / "repro/first_letters/pherc0211_control/run_wrong_hand.sh"


def _block(start, end=None):
    """The script's text from the line holding START to the end of the line holding END, or to its end."""
    text = SCRIPT.read_text()
    a = text.rindex("\n", 0, text.index(start)) + 1
    return (
        text[a:] if end is None else text[a : text.index("\n", text.index(end, a)) + 1]
    )


def _function(name):
    text = SCRIPT.read_text()
    a = text.index(f"\n{name}() {{") + 1
    return text[a : text.index("\n}\n", a) + 3]


def _bash(script, path=None):
    env = {"PATH": f"{path}:/usr/bin:/bin" if path else "/usr/bin:/bin"}
    return subprocess.run(
        ["bash", "-uc", script], capture_output=True, text=True, env=env
    )


def _stub(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(0o755)
    return path


VARS = (
    "R={t}/r C={t}/c OUT={t}/c/work/wrong_hand ENV={t}/env PYW={t}/pyw HERE=/repo/ctl BAND={t}/band "
    "CODE={t}/code WEIGHTS=/w.safetensors W_SHA=wsha CODE_SHA=csha FIT=full-otherhand ARM=e2e_otherhand SEG=/seg "
    "MAPS=/maps RENDER=/render WINNER=/winner WINDINGS=(w040 w041) RIGHT=(w033 w034 w035 w036)\n"
)


def _inputs(t):
    for w in ("w033", "w034", "w035", "w036"):
        (t / "r/work/final_e2e" / f"{w}.tifxyz").mkdir(parents=True)
        (t / "r/work/render_e2e" / f"{w}_66.zarr" / "0").mkdir(parents=True)
        (t / "c/work/studio_e2e/maps").mkdir(parents=True, exist_ok=True)
        for name in (f"{w}.npy", f"{w}_reversed.npy"):
            (t / "c/work/studio_e2e/maps" / name).write_text("")
    (t / "c/work/studio_e2e/maps/v9.npy").write_text("")
    _stub(t / "env/bin/python", "")


@pytest.mark.parametrize(
    ("missing", "message"),
    [
        (None, None),
        ("c/work/wrong_hand", "exists: finding 137 runs once"),
        ("r/work/fit_full-otherhand", "fit_full-otherhand exists"),
        ("env/bin/python", "finding 123's environment is missing"),
        ("r/work/final_e2e/w034.tifxyz", "finding 121's or 124's w034 is missing"),
        ("r/work/render_e2e/w035_66.zarr/0", "finding 121's or 124's w035 is missing"),
        ("c/work/studio_e2e/maps/w036.npy", "finding 121's or 124's w036 is missing"),
        (
            "c/work/studio_e2e/maps/w033_reversed.npy",
            "finding 121's or 124's w033 is missing",
        ),
        (
            "c/work/studio_e2e/maps/v9.npy",
            "finding 124's map of the winner's surface is missing",
        ),
    ],
)
def test_finding_121s_windings_and_124s_maps_are_required_before_anything_runs(
    tmp_path, missing, message
):
    import shutil

    _inputs(tmp_path)
    if missing in ("c/work/wrong_hand", "r/work/fit_full-otherhand"):
        (tmp_path / missing).mkdir(parents=True)
    elif missing:
        target = tmp_path / missing
        shutil.rmtree(target) if target.is_dir() else target.unlink()
    run = _bash(
        VARS.format(t=tmp_path)
        + _block('[ -e "$OUT" ] &&', '"$OUT/right_windings.txt"')
        + "echo checked\n"
    )
    if message is None:
        assert (run.returncode, run.stdout) == (0, "checked\n")
        out = tmp_path / "c/work/wrong_hand"
        assert (out / "right_windings.txt").read_text() == "w033\nw034\nw035\nw036\n"
        assert all((out / d).is_dir() for d in ("planes", "maps", "logs", "gate"))
    else:
        assert (run.returncode, run.stdout) == (2, "")
        assert message in run.stderr


def test_a_failed_step_writes_its_gate_and_stops_the_run(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "gate").mkdir()
    run = _bash(
        f"OUT={tmp_path}\n"
        + _function("step")
        + "step one true\nstep two false\necho after\n"
    )
    assert run.returncode == 1 and "after" not in run.stdout
    gates = {
        n: json.loads((tmp_path / "gate" / f"{n}.json").read_text())["exit"]
        for n in ("one", "two")
    }
    assert gates == {"one": 0, "two": 1}


def test_the_check_is_both_sums_against_the_weights_and_the_winners_inference(tmp_path):
    _stub(
        tmp_path / "bin/sha256sum",
        f'[ "$1" = "-c" ] || exit 9\ncat > {tmp_path}/sums\n',
    )
    run = _bash(
        VARS.format(t=tmp_path) + _function("check") + "check", path=tmp_path / "bin"
    )
    assert run.returncode == 0
    assert (
        tmp_path / "sums"
    ).read_text() == f"wsha  /w.safetensors\ncsha  {tmp_path}/code/inference.py\n"


@pytest.mark.parametrize("found", [True, False])
def test_choose_reads_the_fits_one_mesh_folder(tmp_path, found):
    _stub(tmp_path / "pyw", f'echo "$*" > {tmp_path}/pyw.log\n')
    meshes = (
        "fit_meshes() { echo /fit/meshes; }\n"
        if found
        else "fit_meshes() { return 1; }\n"
    )
    run = _bash(VARS.format(t=tmp_path) + meshes + _function("choose") + "choose")
    if found:
        assert run.returncode == 0
        assert (tmp_path / "pyw.log").read_text().split() == [
            "-I", "/repo/ctl/wrong_hand.py", "choose", "/fit/meshes", "/seg",
            f"{tmp_path}/c/work/wrong_hand/choose.json", f"{tmp_path}/r/work/windings_e2e_otherhand.txt",
        ]  # fmt: skip
    else:
        assert run.returncode == 1 and not (tmp_path / "pyw.log").exists()


@pytest.mark.parametrize("fail", [None, "w040"])
def test_each_winding_is_flattened_and_a_failure_stops_them(tmp_path, fail):
    _stub(
        tmp_path / "band/run_flatten.sh",
        f'echo "$*" >> {tmp_path}/flat.log\n[ "$2" = "{fail}" ] && exit 1\nexit 0\n',
    )
    run = _bash(VARS.format(t=tmp_path) + _function("flatten") + "flatten")
    calls = (tmp_path / "flat.log").read_text().splitlines()
    if fail:
        assert run.returncode == 1 and calls == ["e2e_otherhand w040"]
    else:
        assert run.returncode == 0 and calls == [
            "e2e_otherhand w040",
            "e2e_otherhand w041",
        ]


def test_orient_is_given_each_flattened_winding(tmp_path):
    _stub(tmp_path / "pyw", f'echo "$*" > {tmp_path}/pyw.log\n')
    run = _bash(VARS.format(t=tmp_path) + _function("orient") + "orient")
    assert run.returncode == 0
    final = f"{tmp_path}/r/work/final_e2e_otherhand"
    assert (tmp_path / "pyw.log").read_text().split() == [
        "-I", "/repo/ctl/end_to_end.py", "orient", f"{tmp_path}/c/work/wrong_hand/orient.json", "/seg",
        f"{final}/w040.tifxyz", f"{final}/w041.tifxyz",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("w041", "code", "calls"),
    [
        ("keep", 0, ["e2e_otherhand w040 flip", "e2e_otherhand w041"]),
        (None, 2, ["e2e_otherhand w040 flip"]),
    ],
)
def test_each_render_is_flipped_or_kept_as_orient_decided(tmp_path, w041, code, calls):
    (tmp_path / "c/work/wrong_hand").mkdir(parents=True)
    (tmp_path / "c/work/wrong_hand/orient.json").write_text(
        json.dumps({"w040.tifxyz": {"render": "flip"}, "w041.tifxyz": {"render": w041}})
    )
    _stub(tmp_path / "band/run_render.sh", f'echo "$*" >> {tmp_path}/render.log\n')
    run = _bash(VARS.format(t=tmp_path).replace(f"PYW={tmp_path}/pyw", f"PYW={sys.executable}")
                + _function("render") + "render")  # fmt: skip
    assert run.returncode == code
    assert (tmp_path / "render.log").read_text().splitlines() == calls
    assert ("no orientation for w041" in run.stderr) is (w041 is None)


@pytest.mark.parametrize("fail", [None, "w040_66.zarr"])
def test_the_planes_are_each_windings_layers_in_both_orders(tmp_path, fail):
    _stub(tmp_path / "pyw", f'echo "$*" >> {tmp_path}/pyw.log\n[ "$4" = "{tmp_path}/r/work/render_e2e_otherhand/{fail}" ] '
                            "&& exit 1\nexit 0\n")  # fmt: skip
    run = _bash(VARS.format(t=tmp_path) + _function("planes") + "planes")
    calls = [
        line.split()[3:] for line in (tmp_path / "pyw.log").read_text().splitlines()
    ]
    render, planes = (
        f"{tmp_path}/r/work/render_e2e_otherhand",
        f"{tmp_path}/c/work/wrong_hand/planes",
    )
    first = [f"{render}/w040_66.zarr", f"{planes}/w040.npy"]
    if fail:
        assert run.returncode == 1 and calls == [first]
    else:
        assert run.returncode == 0
        assert calls == [
            first,
            [f"{render}/w040_66.zarr", f"{planes}/w040_reversed.npy", "--reverse"],
            [f"{render}/w041_66.zarr", f"{planes}/w041.npy"],
            [f"{render}/w041_66.zarr", f"{planes}/w041_reversed.npy", "--reverse"],
        ]


def _gone(pid, wait=2.0):
    """The process has exited, or is a zombie waiting to be reaped, within WAIT seconds."""
    import time

    end = time.monotonic() + wait
    while True:
        try:
            state = Path(f"/proc/{pid}/status").read_text()
        except FileNotFoundError:
            return True
        if "\nState:\tZ" in state:
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)


@pytest.mark.parametrize("fail", [None, "w040_reversed"])
def test_infer_runs_the_winners_command_on_each_plane_and_records_the_gpu_peak(
    tmp_path, fail
):
    out = tmp_path / "c/work/wrong_hand"
    (out / "planes").mkdir(parents=True)
    for name in ("w040", "w040_reversed", "w041", "w041_reversed"):
        (out / "planes" / f"{name}.npy").write_text("")
    # The sampler keeps nothing of the test's open, so the run returns when the script does.
    _stub(tmp_path / "bin/nvidia-smi", f'exec 2>/dev/null\necho $$ > {tmp_path}/smi.pid\necho "t, 1200 MiB, 5 %"\n'
                                       'echo "t, 3400 MiB, 9 %"\nexec sleep 30\n')  # fmt: skip
    (tmp_path / "code").mkdir()
    _stub(tmp_path / "env/bin/python", f'echo "$PWD|${{PYTHONPATH-unset}}|$PYTHONNOUSERSITE|$HF_HUB_OFFLINE|$*" '
                                       f'>> {tmp_path}/infer.log\ncase "$*" in *"/{fail}.npy "*) exit 1 ;; esac\n')  # fmt: skip
    run = subprocess.run(
        ["bash", "-uc", VARS.format(t=tmp_path) + _function("infer") + "infer"],
        capture_output=True, text=True, timeout=20,
        env={"PATH": f"{tmp_path}/bin:/usr/bin:/bin", "PYTHONPATH": "/leak"},
    )  # fmt: skip
    pid = int((tmp_path / "smi.pid").read_text())
    try:
        assert _gone(pid), "the GPU sampler is still running"
    finally:
        if not _gone(pid, wait=0.0):
            os.kill(pid, signal.SIGKILL)
    calls = (tmp_path / "infer.log").read_text().splitlines()
    first = calls[0].split("|")
    assert first[:4] == [f"{tmp_path}/code", "unset", "1", "1"]
    assert first[4].split() == [
        "inference.py", "--input", f"{out}/planes/w040.npy", "--output", f"{out}/maps/w040.npy",
        "--checkpoint", "/w.safetensors", "--stride", "64", "--blend", "hann", "--batch-size", "32",
    ]  # fmt: skip
    assert json.loads((out / "gpu_peak.json").read_text()) == {
        "gpu_peak_mib_all_processes": 3400
    }
    if fail:
        assert run.returncode == 1 and len(calls) == 2  # nothing after the failure
        assert (
            not (out / "planes/w040.npy").exists()
            and (out / "planes/w040_reversed.npy").exists()
        )
    else:
        assert run.returncode == 0 and len(calls) == 4
        assert (
            list((out / "planes").iterdir()) == []
        )  # each plane removed once its map is made


def _main(tmp_path, windings):
    (tmp_path / "r/work").mkdir(parents=True)
    (tmp_path / "r/work/windings_e2e_otherhand.txt").write_text(windings)
    (tmp_path / "c/work/wrong_hand/logs").mkdir(parents=True)
    (tmp_path / "c/work/wrong_hand/logs/compare.log").write_text("COMPARED\n")
    step = (
        f'step() {{ local name=$1; shift; echo "$name $*" >> {tmp_path}/steps.log; }}\n'
    )
    run = _bash(
        VARS.format(t=tmp_path) + step + _block("step check check") + "echo after\n"
    )
    steps = [
        line.split(" ", 1) for line in (tmp_path / "steps.log").read_text().splitlines()
    ]
    return run, steps


def test_a_fit_that_reaches_nothing_records_unreached_and_stops(
    tmp_path,
):  # amendment 1
    run, steps = _main(tmp_path, "")
    out = f"{tmp_path}/c/work/wrong_hand"
    assert run.returncode == 0 and run.stdout == "COMPARED\n"
    assert [s[0] for s in steps] == ["check", "fit", "choose", "compare"]
    assert steps[1][1] == f"bash {tmp_path}/band/run_fit.sh full-otherhand"
    assert steps[3][1].split() == [
        f"{tmp_path}/pyw",
        "-I",
        "/repo/ctl/wrong_hand.py",
        "unreached",
        f"{out}/compare.json",
        f"{out}/choose.json",
    ]


def test_a_fit_that_reaches_the_winner_is_read_and_compared_with_finding_124s(tmp_path):
    run, steps = _main(tmp_path, "w035\nw033\n")
    out, r = f"{tmp_path}/c/work/wrong_hand", f"{tmp_path}/r/work"
    assert run.returncode == 0 and run.stdout == "COMPARED\nafter\n"
    assert [s[0] for s in steps] == [
        "check", "fit", "choose", "snap", "flatten", "orient", "render", "planes", "infer", "compare"
    ]  # fmt: skip
    assert steps[3][1] == f"bash {tmp_path}/band/run_snap.sh e2e_otherhand"
    assert (tmp_path / "r/work/fit_e2e_otherhand").is_symlink()
    assert (tmp_path / "r/work/fit_e2e_otherhand").readlink() == Path(
        "fit_full-otherhand"
    )
    compare = steps[9][1].split()
    right = compare.index("--arm") + 1
    assert compare[right : right + 6] == [
        "right", f"{r}/final_e2e", f"{r}/render_e2e", f"{tmp_path}/c/work/studio_e2e/maps", "-",
        f"{out}/right_windings.txt",
    ]  # fmt: skip
    wrong = compare.index("--arm", right) + 1
    assert compare[wrong : wrong + 6] == [
        "wrong", f"{r}/final_e2e_otherhand", f"{r}/render_e2e_otherhand", f"{out}/maps", f"{out}/orient.json",
        f"{r}/windings_e2e_otherhand.txt",
    ]  # fmt: skip
    flags = dict(zip(compare[5:17:2], compare[6:17:2], strict=True))
    assert flags == {
        "--winner-mesh": "/seg", "--winner-maps": "/maps", "--winner-render": "/render",
        "--studio": "/winner/download/v9_studiosoft_probability_f32.tif",
        "--studio-mask": "/winner/v9/studiosoft-mask.png",
        "--ours-render-map": f"{tmp_path}/c/work/studio_e2e/maps/v9.npy",
    }  # fmt: skip
