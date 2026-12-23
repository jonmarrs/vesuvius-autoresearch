"""Finding 153: the correction tool's sections, budget, log and freeze, on a synthetic sheet and a stand-in tracer."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tifffile")
pytest.importorskip("scipy")
pytest.importorskip("cv2")
pytest.importorskip("PIL")

STUDY = Path(__file__).resolve().parents[1] / "repro/first_letters/pherc0358_winner"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"f153_{name}", STUDY / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ct = _load("corrected_trace")
tp = _load("trace_pages")


def cylinder(rows=24, cols=24, radius=3000.0, step=20.0):
    r, c = np.mgrid[0:rows, 0:cols].astype(float)
    a = c * step / radius
    xyz = np.stack([radius * np.cos(a), radius * np.sin(a), 5000 + r * step], -1)
    return xyz, np.ones((rows, cols), bool)


class StandIn:
    """Writes a sheet where the tracer would, two nodes larger on each side a resume, and keeps every call."""

    def __init__(self, monkeypatch, text="fine", code=0):
        self.calls: list[list[str]] = []
        self.text, self.code = text, code
        monkeypatch.setattr(ct.subprocess, "run", self)

    def __call__(self, call, **_):
        self.calls.append(call)
        out = Path(call[call.index("-t") + 1])
        rings = json.loads(Path(call[call.index("-p") + 1]).read_text())["generations"]
        if self.code == 0:
            tp.write_tifxyz(out, *cylinder(2 * rings, 2 * rings), out.name)
        return subprocess.CompletedProcess(call, self.code, self.text, "")


@pytest.fixture
def traced(tmp_path, monkeypatch):
    run = StandIn(monkeypatch)
    t = ct.Trace(tmp_path / "T")
    ct.start(t, [1, 2, 3], tmp_path / "grids")
    return t, run, tmp_path / "grids"


PLACE = {"points": [[[8, 8, 0], [8, 10, -9]]]}


# --- what a section shows


@pytest.mark.parametrize("line", ["row", "col"])
def test_the_centre_line_is_the_trace_and_down_is_along_its_normal(line):
    xyz, valid = cylinder()
    n, _ = ct.analysis.grid_normals(xyz, valid)
    points, good = ct.section(xyz, valid, line, 7)
    node = 5 * ct.PER_NODE
    at = (7, 5) if line == "row" else (5, 7)
    assert good[node]
    assert np.allclose(points[ct.HALF, node], xyz[at], atol=0.05)
    assert np.allclose(points[ct.HALF + 6, node], xyz[at] + 6 * n[at], atol=0.05)
    assert np.allclose(points[ct.HALF - 6, node], xyz[at] - 6 * n[at], atol=0.05)
    assert not good[: ct.PER_NODE - 1].any()  # the rim has no normal


def test_an_offset_read_in_a_section_is_the_offset_a_correction_takes(traced):
    """A sheet 9 voxels against the normal shows 9 rows above the centre line, and -9 puts a point on it."""
    t, run, grids = traced
    xyz, valid = t.load()
    n, _ = ct.analysis.grid_normals(xyz, valid)
    sheet = xyz - 9 * n
    points, good = ct.section(xyz, valid, "row", 8)
    near = np.linalg.norm(points[:, 10 * ct.PER_NODE] - sheet[8, 10], axis=1)
    assert int(near.argmin()) - ct.HALF == -9 and near.min() < 0.1
    ct.correct(t, PLACE, grids)
    sent = json.loads((t.folder / "s001.corrections.json").read_text())["collections"]["1"]["points"]  # fmt: skip
    assert np.allclose(sent["1"]["p"], xyz[8, 8], atol=1e-3)
    assert np.allclose(sent["2"]["p"], sheet[8, 10], atol=1e-3)


def test_a_span_shows_those_nodes_only():
    xyz, valid = cylinder()
    points, _ = ct.section(xyz, valid, "row", 7, (5, 12))
    assert points.shape[1] == 6 * ct.PER_NODE
    assert np.allclose(points[ct.HALF, 0], xyz[7, 5], atol=0.05)


def test_a_section_is_blank_across_a_hole():
    xyz, valid = cylinder()
    valid[7, 12] = False
    _, good = ct.section(xyz, valid, "row", 7)
    # nodes 11 and 13 have no normal beside the hole, and nothing is drawn up to them
    assert not good[10 * ct.PER_NODE : 14 * ct.PER_NODE].any()
    assert good[5 * ct.PER_NODE] and good[16 * ct.PER_NODE]


def test_a_volume_is_read_in_z_y_x_order_over_its_chunks():
    blocks = {(0, 1, 2): np.zeros((4, 4, 4), np.uint8), (1, 1, 2): None}
    blocks[(0, 1, 2)][3, 1, 2] = 77
    points = np.array([[[2 * 4 + 2.2, 4 + 0.8, 3.0], [2 * 4 + 2, 4 + 1, 4.0]]])
    assert ct.sample(blocks.get, 4, points).tolist() == [[77.0, 0.0]]


def test_a_look_is_logged_with_its_image(traced, monkeypatch):
    t, _, _ = traced

    class Grey:
        size = 128
        chunk = staticmethod(lambda key: np.full((128,) * 3, 90, np.uint8))

    class Off:
        chunk = staticmethod(lambda key: None)

    out = ct.look(t, [5, 9], [7], (2, 14), Grey(), Off())
    e = t.log[-1]
    assert (e["step"], e["of"], e["rows"], e["cols"], e["image"]) == ("look", "s000", [5, 9], [7], out.name)  # fmt: skip
    assert e["sha256"] == ct.hashlib.sha256(out.read_bytes()).hexdigest()


# --- the budget and the log


def test_each_growth_adds_ten_rings_and_resumes_the_last_surface(traced):
    t, run, grids = traced
    ct.grow(t, grids)
    ct.correct(t, PLACE, grids)
    ct.grow(t, grids)
    assert [e["rings"] for e in t.surfaces] == [10, 20, 20, 30]
    resumed = [c[c.index("--resume") + 1].rsplit("/", 1)[1] if "--resume" in c else None for c in run.calls]  # fmt: skip
    assert resumed == [None, "s000", "s001", "s002"]
    assert ["--correct" in c for c in run.calls] == [False, False, True, False]
    assert run.calls[0][run.calls[0].index("--seed") + 1 :][:3] == ["1", "2", "3"]


def test_the_rounds_end_at_eight(traced):
    t, _, grids = traced
    for _ in range(ct.ROUNDS - 1):
        ct.grow(t, grids)
    assert t.rounds == ct.ROUNDS == 8
    with pytest.raises(SystemExit, match="budget"):
        ct.grow(t, grids)


def test_two_passes_of_corrections_a_round(traced):
    t, _, grids = traced
    ct.correct(t, PLACE, grids)
    ct.correct(t, PLACE, grids)
    with pytest.raises(SystemExit, match="passes"):
        ct.correct(t, PLACE, grids)
    ct.grow(t, grids)
    ct.correct(t, PLACE, grids)
    assert t.passes == 1


@pytest.mark.parametrize("points", [[], [[[8, 8, 0]]], [[[8, 8, 0]] * 7], [[[8, 8, 0], [8, 9, 0]]] * 13, [[[0, 0, 0], [8, 8, 0]]]])  # fmt: skip
def test_a_pass_outside_the_rules_is_refused(traced, points):
    t, run, grids = traced
    with pytest.raises(SystemExit):
        ct.correct(t, {"points": points}, grids)
    assert len(run.calls) == 1 and len(t.log) == 1


def test_a_correction_logs_how_far_the_points_were_and_are(traced):
    t, _, grids = traced
    ct.correct(t, PLACE, grids)
    e = t.log[-1]
    assert e["off_before"] == [[0.0, 9.0]] and e["off_after"] == [
        [0.0, 9.0]
    ]  # the stand-in does not move
    assert e["points"] == PLACE["points"] and e["of"] == "s000"


def test_a_cut_out_region_is_gone_from_what_is_resumed_and_not_from_the_surface(traced):
    t, run, grids = traced
    ct.correct(t, {**PLACE, "drop": [[0, 3, 0, 19]]}, grids)
    assert run.calls[-1][run.calls[-1].index("--resume") + 1].endswith("s001.source")
    _, cut = ct.analysis.load_tifxyz(t.folder / "s001.source")
    _, whole = ct.analysis.load_tifxyz(t.folder / "s000")
    assert not cut[:4].any() and cut[4:].all() and whole.all()


def test_a_failed_grid_fetch_is_no_surface(tmp_path, monkeypatch):
    StandIn(monkeypatch, text="warning: normal-grid fetch failed")
    t = ct.Trace(tmp_path / "T")
    with pytest.raises(SystemExit, match="failed"):
        ct.start(t, [1, 2, 3], tmp_path / "grids")
    assert not t.log


def test_a_trace_is_started_once(traced):
    t, _, grids = traced
    with pytest.raises(SystemExit):
        ct.start(t, [1, 2, 3], grids)


# --- the freeze and the twin


def test_nothing_changes_after_the_freeze(traced):
    t, _, grids = traced
    ct.freeze(t, [[0, 2, 0, 19], [10, 10, 5, 6]])
    e = t.log[-1]
    assert (e["nodes"], e["kept"]) == (400, 400 - 60 - 2)
    _, valid = ct.analysis.load_tifxyz(t.folder / "frozen")
    assert not valid[:3].any() and not valid[10, 5:7].any() and valid[10, 7]
    assert e["sha256"]["x"] == ct.hashlib.sha256((t.folder / "frozen/x.tif").read_bytes()).hexdigest()  # fmt: skip
    again = ct.Trace(t.folder)
    for step in (lambda: ct.grow(again, grids), lambda: ct.correct(again, PLACE, grids), lambda: ct.freeze(again, []),
                 lambda: ct.look(again, [5], [], None, None, None)):  # fmt: skip
        with pytest.raises(SystemExit, match="frozen"):
            step()


def test_an_empty_rectangle_is_an_error():
    with pytest.raises(ValueError):
        ct.inside((5, 5), [[3, 2, 0, 4]])
    assert ct.inside((5, 5), []).sum() == 0


def test_the_twin_has_the_same_start_and_growths_and_no_correction(traced, tmp_path):
    t, run, grids = traced
    other = ct.Trace(tmp_path / "twin")
    with pytest.raises(SystemExit, match="not frozen"):
        ct.twin(t, other, grids)
    ct.grow(t, grids)
    ct.correct(t, PLACE, grids)
    ct.grow(t, grids)
    ct.freeze(t, [])
    ct.twin(t, other, grids)
    assert [e["step"] for e in other.log] == ["start", "grow", "grow"]
    assert other.log[0]["seed"] == t.log[0]["seed"] and other.last["rings"] == t.last["rings"]  # fmt: skip


def test_the_start_is_the_middle_of_the_winding_where_the_prediction_is_on(tmp_path):
    xyz, valid = cylinder(rows=40, cols=60)
    tp.write_tifxyz(tmp_path / "w053.tifxyz", xyz, valid, "w053")
    assert ct.start_point(tmp_path, "w053:30", lambda p: 255) == [int(v) for v in np.rint(xyz[20, 30])]  # fmt: skip
    off = lambda p: 0 if np.allclose(p, xyz[20, 30], atol=0.01) else 255  # noqa: E731
    assert ct.start_point(tmp_path, "w053:30", off) == [int(v) for v in np.rint(xyz[19, 30])]  # fmt: skip
    with pytest.raises(SystemExit):
        ct.start_point(tmp_path, "w053:30", lambda p: 0)


# --- the two reading aids (deviations from the registration)


def test_the_numbers_are_the_middles_of_the_outlines():
    sn = _load("section_numbers")
    on = np.zeros(2 * ct.HALF + 1, bool)
    on[[ct.HALF - 10, ct.HALF - 9, ct.HALF - 8]] = True
    on[ct.HALF + 5 : ct.HALF + 8] = True
    assert sn.runs(on) == [-9, 6]
    assert sn.runs(np.zeros(9, bool), 4) == []


def test_the_map_gives_the_nearest_sheet_and_the_bends():
    om = _load("offset_map")
    on = np.zeros((1, 4, 25), bool)
    on[0, 0, 12] = on[0, 1, 15] = on[0, 2, 2] = True
    d = om.nearest(on)
    assert d.tolist() == [[0, 3, 10, 99]]
    ok = np.ones((1, 4), bool)
    assert om.letters(d, np.zeros((1, 4)), ok) == [".oxX"]
    assert om.letters(d, np.array([[0, 40, 0, 0]]), ok) == [".#xX"]
    ok[0, 3] = False
    assert om.letters(d, np.zeros((1, 4)), ok) == [".ox "]
    n = np.zeros((2, 3, 3))
    n[..., 2] = 1
    n[:, 2] = [1, 0, 0]
    assert om.bends(n, np.ones((2, 3), bool))[0].round().tolist() == [0, 90, 90]


# --- the grades given afterwards


def test_a_correction_is_graded_by_where_the_winners_surface_is(tmp_path):
    pc = _load("posthoc_corrected_trace")
    xyz, valid = cylinder()
    n, ok = ct.analysis.grid_normals(xyz, valid)
    theirs = np.where(ok[..., None], xyz + 8 * n, xyz), ok
    tp.write_tifxyz(tmp_path / "s000", xyz, valid, "s000")
    towards, away = [[[10, 10, 8], [10, 11, 8]]], [[[10, 10, -9], [10, 11, -9]]]
    near, beyond = [[[10, 10, 1], [10, 11, 1]]], [[[1, 1, 5]]]
    log = [{"step": "start"}, {"step": "correct", "of": "s000", "surface": "s001", "points": towards + away + near}]  # fmt: skip
    g = pc.grades(tmp_path, log, theirs)["s001"]
    assert [p["grade"] for p in g["each"]] == ["closer", "further", "same"]
    assert (g["closer"], g["same"], g["further"], g["graded"]) == (1, 1, 1, 3)
    assert g["each"][0]["before"] == 8.0 and g["each"][0]["after"] == 0.0
    far = theirs[0] + [0, 0, 3000.0], ok  # nothing alongside: not graded
    log[1]["points"] = beyond
    assert pc.grades(tmp_path, log, far)["s001"]["graded"] == 0


def test_what_lies_beside_the_kept_part_and_what_beside_nothing():
    pc = _load("posthoc_corrected_trace")
    xyz, valid = cylinder(30, 30)
    n, _ = ct.analysis.grid_normals(xyz, valid)
    kept = valid.copy()
    kept[:, 15:] = False
    here = xyz[5:25, 5:12].reshape(-1, 3)
    out = xyz[5:25, 18:25].reshape(-1, 3) + 20 * n[5:25, 18:25].reshape(-1, 3)
    gone = here + [0, 0, 4000.0]
    z = pc.place(np.concatenate([here, out, gone, gone]), (xyz, valid), kept)
    assert (z["beside_the_kept_part"]["share"], z["beside_a_part_left_out"]["share"], z["not_beside_the_trace"]["share"]) == (0.25, 0.25, 0.5)  # fmt: skip
    assert z["beside_the_kept_part"]["within_4"] == 1.0 and z["beside_a_part_left_out"]["median_offset"] == 20.0  # fmt: skip
