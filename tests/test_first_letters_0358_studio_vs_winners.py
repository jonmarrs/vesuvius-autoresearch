"""studio_vs_winners.py (finding 149): Studio's carried map against the winners' map, and the look-first rank, on
synthetic planes whose two maps are drawn from one field over scroll positions."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/pherc0358_winner"))

import studio_vs_winners as sv  # noqa: E402

X0, Y0 = 1900, 2900  # the field's origin in scroll voxels
ROWS, COLS = 60, 80  # the winners' grid: 4 voxels a node from (2000, 3000)
OUR_ROWS, OUR_COLS = 17, 21  # our winding: 20 voxels a node from (1960, 2960)


def _field(seed: int) -> np.ndarray:
    from scipy import ndimage

    rng = np.random.default_rng(seed)
    f = ndimage.gaussian_filter(rng.standard_normal((500, 600)), 3.0)
    return f / f.std()


def _grid(rows, cols, step, x0, y0, z):
    i, j = np.mgrid[0:rows, 0:cols].astype(np.float64)
    return np.stack([x0 + j * step, y0 + i * step, np.full(i.shape, z)], -1)


def _write_tifxyz(d: Path, xyz: np.ndarray) -> None:
    import tifffile

    d.mkdir(parents=True)
    for k, c in enumerate("xyz"):
        tifffile.imwrite(d / f"{c}.tif", xyz[..., k].astype(np.float32))
    (d / "meta.json").write_text("{}")


def _write_render(path: Path, shape: tuple[int, int], zero_block: bool = False) -> None:
    import zarr

    data = np.ones((sv.SLICES, *shape), np.uint8)
    if zero_block:
        data[5, 0:4, 0:4] = 0  # one layer empty over the first lattice cell
    g = zarr.open_group(str(path), mode="w")
    g.create_dataset("0", data=data, chunks=(sv.SLICES, 128, 128))


def _studio_map(
    field: np.ndarray, x0: float, y0: float, rows: int, cols: int
) -> np.ndarray:
    """A map on our render: pixel (py, px) sits at scroll (x0 + px, y0 + py), 1 voxel a pixel."""
    py, px = np.mgrid[0 : rows * 20, 0 : cols * 20]
    return (
        0.5 + 0.15 * field[(y0 + py - Y0).astype(int), (x0 + px - X0).astype(int)]
    ).astype(np.float32)


def _chart(field: np.ndarray, shift_x: int = 0) -> np.ndarray:
    """The winners' chart: pixel (cy, cx) sits at scroll (2000 + cx, 3000 + cy)."""
    h, w = (ROWS - 1) * 4 + 1, (COLS - 1) * 4 + 1
    cy, cx = np.mgrid[0:h, 0:w]
    v = 0.5 + 0.15 * field[3000 + cy - Y0, 2000 + cx - X0 + shift_x]
    return (255 * np.clip(v, 0, 1)).astype(np.uint8)


def _setup(
    tmp: Path, our_z: float = 9001.0, shift_x: int = 0, reversed_same: bool = False
):
    field, other = _field(1), _field(2)
    _write_tifxyz(tmp / "X5c.tifxyz", _grid(ROWS, COLS, 4.0, 2000, 3000, 9000.0))
    zone = {"zone": {"vertices_yx": [[-0.5, -0.5], [-0.5, 400], [300, 400], [300, -0.5]],
                     "nominal_cm2": ROWS * COLS * 16 * sv.wc.VOXEL_CM**2, "on_mesh_fraction": 1.0}}  # fmt: skip
    (tmp / "zone.json").write_text(json.dumps(zone))
    finals, renders, maps = tmp / "finals", tmp / "renders", tmp / "maps"
    for d in (renders, maps):
        d.mkdir()
    _write_tifxyz(
        finals / "w001.tifxyz", _grid(OUR_ROWS, OUR_COLS, 20.0, 1960, 2960, our_z)
    )
    _write_render(renders / f"w001_{sv.SLICES}.zarr", (OUR_ROWS * 20, OUR_COLS * 20))
    np.save(maps / "w001.npy", _studio_map(field, 1960, 2960, OUR_ROWS, OUR_COLS))
    # a decoy far away: read, scored by the glyph CNN, never near the place
    _write_tifxyz(
        finals / "w002.tifxyz", _grid(OUR_ROWS, OUR_COLS, 20.0, 1960, 2960, 9400.0)
    )
    _write_render(renders / f"w002_{sv.SLICES}.zarr", (OUR_ROWS * 20, OUR_COLS * 20))
    np.save(maps / "w002.npy", _studio_map(other, 1960, 2960, OUR_ROWS, OUR_COLS))
    theirs = _chart(field, shift_x)
    np.savez(tmp / "maps.npz", valid=np.ones(theirs.shape, bool), cons_rv3tta=theirs,
             cons_rv3tta_FORWARD=theirs if reversed_same else _chart(other))  # fmt: skip
    (tmp / "signs.json").write_text(json.dumps([{"n": 1, "row": 2, "box": [0, 110, 0, 316]},
                                                {"n": 2, "row": 3, "box": [120, 236, 0, 316]}]))  # fmt: skip
    (tmp / "orient.json").write_text(json.dumps({"windings": {"w001": {"render": "keep"},
                                                              "w002": {"render": "keep"}}}))  # fmt: skip
    glyph = {"windings": {"w001": [{"x0": 0, "glyph": 12.0, "rows": 1.0}],
                          "w002": [{"x0": 0, "glyph": 14.0, "rows": 2.0}]}}  # fmt: skip
    (tmp / "glyph.json").write_text(json.dumps(glyph))
    order = [
        {"rank": 1, "winding": "w002", "x0": 0},
        {"rank": 2, "winding": "w001", "x0": 0},
    ]
    (tmp / "look_first.json").write_text(json.dumps({"order": order}))
    return tmp


def _args(tmp: Path) -> list[str]:
    return ["--winner", str(tmp / "X5c.tifxyz"), "--zone", str(tmp / "zone.json"), "--read", str(tmp / "finals"),
            "--renders", str(tmp / "renders"), "--maps", str(tmp / "maps")]  # fmt: skip


def _run(tmp: Path, monkeypatch) -> dict:
    monkeypatch.setattr(sv.wc, "X5C_VALID_NODES", ROWS * COLS)
    rc = sv.main(["run", str(tmp / "out.json"), *_args(tmp), "--theirs", str(tmp / "maps.npz"),
                  "--signs", str(tmp / "signs.json"), "--orient", str(tmp / "orient.json"),
                  "--glyph", str(tmp / "glyph.json"), "--look-first", str(tmp / "look_first.json"),
                  "--image", str(tmp / "image.png")])  # fmt: skip
    assert rc == 0
    return json.loads((tmp / "out.json").read_text())


def test_maps_of_one_field_agree_and_the_place_ranks_second(tmp_path, monkeypatch):
    out = _run(_setup(tmp_path), monkeypatch)
    q1, q2 = out["question_1"], out["question_2"]
    assert out["place"]["near_the_zone"] == ["w001"]
    assert q1["chart"]["passed"] and q1["cells"] > 0.8 * (ROWS - 2) * (COLS - 2)
    # here every carried value comes from a cell 2 voxels off along both axes (the two lattices sit half a cell
    # apart), so a field of sigma 3 voxels agrees with itself at about exp(-8 / 36) = 0.80, not 1
    assert q1["registered"]["r"] > 0.75
    assert abs(q1["registered"]["control_reversed_depth"]) < 0.1
    assert q1["registered"]["control_slid"]["largest_absolute"] < 0.2
    assert q1["verdict"] == "STUDIO_AGREES"
    assert (
        q2["registered"]["best_place_rank"] == 2
        and q2["verdict"] == "TRIAGE_FINDS_THE_TEXT"
    )
    assert q2["described"]["look_first_order_is_the_glyph_order"] is True
    assert set(q1["described"]["by_sign_row"]) == {"row2", "row3"}
    assert q1["described"]["by_winding"]["w001"]["r"] == q1["registered"]["r"]
    face = q1["described"]["winners_face_in_our_render"]
    assert face["along_render_normal_q5_25_50_75_95"][2] == pytest.approx(
        -1.0, abs=1e-3
    )
    assert (tmp_path / "image.png").exists() and (tmp_path / "out_place.json").exists()


def test_a_map_slid_by_64_voxels_does_not_agree(tmp_path, monkeypatch):
    out = _run(_setup(tmp_path, shift_x=64), monkeypatch)
    assert abs(out["question_1"]["registered"]["r"]) < 0.15
    assert out["question_1"]["verdict"] == "STUDIO_DISAGREES"


def test_a_reversed_control_that_reads_the_same_fails_the_verdict(
    tmp_path, monkeypatch
):
    out = _run(_setup(tmp_path, reversed_same=True), monkeypatch)
    q1 = out["question_1"]
    assert q1["registered"]["r"] > 0.75
    assert q1["registered"]["control_reversed_depth"] == q1["registered"]["r"]
    assert q1["verdict"] == "STUDIO_DISAGREES"


def test_a_winding_beyond_accept_carries_nothing(tmp_path, monkeypatch):
    out = _run(_setup(tmp_path, our_z=9006.0), monkeypatch)
    assert out["place"]["carried_cells"] == 0 and out["place"]["near_the_zone"] == []
    assert out["question_1"]["verdict"] == "DOES_NOT_RUN"
    assert out["question_2"]["verdict"] == "BAND_READ_MISSES_THE_PLACE"


def test_reach_reads_no_ink_and_counts_the_place(tmp_path, monkeypatch):
    tmp = _setup(tmp_path)
    monkeypatch.setattr(sv.wc, "X5C_VALID_NODES", ROWS * COLS)
    (
        tmp / "maps" / "w001.npy"
    ).unlink()  # no Studio map: the winding is not read, so nothing is carried
    sv.main(
        ["reach", str(tmp / "r.json"), *_args(tmp), "--theirs", str(tmp / "maps.npz")]
    )
    r = json.loads((tmp / "r.json").read_text())
    assert r["missing"] == {"w001": ["studio_map"]} and r["carried_cells"] == 0
    np.save(
        tmp / "maps" / "w001.npy", np.zeros((1, 1), np.float32)
    )  # reach never opens it
    sv.main(
        ["reach", str(tmp / "r.json"), *_args(tmp), "--theirs", str(tmp / "maps.npz")]
    )
    r = json.loads((tmp / "r.json").read_text())
    assert (
        r["carried_by_winding"] == {"w001": r["carried_cells"]}
        and r["carried_cells"] > 4000
    )
    assert r["windows_holding_the_place"] == [{"winding": "w001", "x0": 0}]
    assert r["chart"]["passed"] and r["reproduction"]["passed"]


def test_chart_cells_are_centred_on_the_node_and_need_all_sixteen_pixels():
    chart = np.arange(17 * 21, dtype=np.float64).reshape(17, 21)  # a 5 x 6 grid's chart
    valid = np.ones(chart.shape, bool)
    means, ok = sv.chart_cells(chart, valid, (5, 6))
    assert (
        not ok[0].any()
        and not ok[:, 0].any()
        and not ok[-1].any()
        and not ok[:, -1].any()
    )
    assert ok[1:-1, 1:-1].all()
    assert means[2, 3] == pytest.approx(chart[6:10, 10:14].mean())
    valid[8, 12] = False
    _, ok2 = sv.chart_cells(chart, valid, (5, 6))
    assert not ok2[2, 3] and ok2[1, 1]


def test_node_pixels_and_the_chart_shape_are_checked():
    valid_nodes = np.ones((5, 6), bool)
    good = np.ones((17, 21), bool)
    assert sv.check_chart(good, valid_nodes, valid_nodes)["passed"]
    assert not sv.check_chart(np.ones((20, 24), bool), valid_nodes, valid_nodes)[
        "passed"
    ]
    holes = good.copy()
    holes[::4, ::4] = False  # every node pixel off the surface
    assert sv.node_pixel_agreement(holes, valid_nodes) == 0.0
    assert not sv.check_chart(holes, valid_nodes, valid_nodes)["passed"]


def test_coverage_drops_a_cell_with_an_empty_layer(tmp_path):
    _write_render(tmp_path / "r.zarr", (40, 60), zero_block=True)
    ok = sv.coverage(tmp_path / "r.zarr", (10, 15))
    assert not ok[0, 0] and ok.sum() == 10 * 15 - 1
    with pytest.raises(SystemExit):
        sv.coverage(tmp_path / "r.zarr", (20, 15))


def test_the_registered_table():
    def n(r, slid, rev):
        return {
            "r": r,
            "control_slid": {"largest_absolute": slid},
            "control_reversed_depth": rev,
        }

    assert sv.verdict(n(0.31, 0.1, -0.1)) == "STUDIO_AGREES"
    assert sv.verdict(n(0.30, 0.15, 0.0)) == "STUDIO_AGREES"
    assert sv.verdict(n(0.31, 0.16, 0.0)) == "STUDIO_DISAGREES"  # fails twice the slide
    assert (
        sv.verdict(n(0.31, 0.0, -0.16)) == "STUDIO_DISAGREES"
    )  # fails twice the reversed map
    assert sv.verdict(n(0.2, 0.1, 0.05)) == "STUDIO_PARTLY"
    assert sv.verdict(n(0.14, 0.0, 0.0)) == "STUDIO_DISAGREES"
    assert sv.verdict(n(None, 0.0, 0.0)) == "DOES_NOT_RUN"
    assert sv.verdict(None) == "DOES_NOT_RUN"


def test_a_flipped_render_reverses_the_face_offset(tmp_path, monkeypatch):
    tmp = _setup(tmp_path)
    (tmp / "orient.json").write_text(
        json.dumps({"windings": {"w001": {"render": "flip"}}})
    )
    out = _run(tmp, monkeypatch)
    face = out["question_1"]["described"]["winners_face_in_our_render"]
    assert face["along_render_normal_q5_25_50_75_95"][2] == pytest.approx(1.0, abs=1e-3)
    assert face["share_inside_studio_planes_0_to_15"] == 1.0


def test_coverage_is_the_same_read_in_bands(tmp_path, monkeypatch):
    import zarr

    rng = np.random.default_rng(3)
    data = (rng.random((sv.SLICES, 40, 60)) > 0.02).astype(np.uint8)
    data[:, 12:16, 20:24] = 0  # one cell empty in every layer
    data[7, 28:32, 0:4] = 0  # one cell empty in one layer
    g = zarr.open_group(str(tmp_path / "r.zarr"), mode="w")
    g.create_dataset("0", data=data, chunks=(sv.SLICES, 8, 8))
    whole = sv.coverage(tmp_path / "r.zarr", (10, 15))
    monkeypatch.setattr(sv, "BAND_CELLS", 3)  # four bands, the last one short
    banded = sv.coverage(tmp_path / "r.zarr", (10, 15))
    expected = (data > 0).reshape(sv.SLICES, 10, 4, 15, 4).any(axis=(2, 4)).all(axis=0)
    assert (whole == expected).all() and (banded == expected).all()
    assert not expected[3, 5] and not expected[7, 0]


def test_a_winding_inside_the_box_but_beyond_accept_is_not_loaded(tmp_path):
    tmp = _setup(tmp_path)
    triangle = [
        [-0.5, -0.5],
        [-0.5, 316.0],
        [236.0, -0.5],
    ]  # the upper-left half of the chart
    zone = json.loads((tmp / "zone.json").read_text())
    zone["zone"]["vertices_yx"] = triangle
    (tmp / "zone.json").write_text(json.dumps(zone))
    # 5 x 5 nodes from (2200, 3100): inside the zone's box, its nearest cell about 13 voxels past the hypotenuse
    _write_tifxyz(tmp / "finals" / "w003.tifxyz", _grid(5, 5, 20.0, 2200, 3100, 9001.0))
    _write_render(tmp / "renders" / f"w003_{sv.SLICES}.zarr", (100, 100))
    np.save(tmp / "maps" / "w003.npy", np.zeros((100, 100), np.float32))
    p = sv.place(
        tmp / "X5c.tifxyz",
        tmp / "zone.json",
        tmp / "finals",
        tmp / "renders",
        tmp / "maps",
    )
    assert p["read"] == ["w001", "w002", "w003"] and p["near"] == ["w001"]
    assert p["carried"].sum() > 1000
