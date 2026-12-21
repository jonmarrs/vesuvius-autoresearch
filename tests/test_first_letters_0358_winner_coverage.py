"""winner_coverage.py (finding 148): our read windings against the winners' letter zone, on synthetic planes."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/pherc0358_winner"))

import winner_coverage as wc  # noqa: E402


def _plane(rows: int, cols: int, step: float, z: float, tilt_deg: float = 0.0):
    """A grid of nodes `step` voxels apart, at height z, tilted about the x axis; all nodes valid."""
    i, j = np.mgrid[0:rows, 0:cols].astype(np.float64)
    x = 2000.0 + j * step
    y = 3000.0 + i * step * np.cos(np.radians(tilt_deg))
    zz = z + i * step * np.sin(np.radians(tilt_deg))
    xyz = np.stack([x, y, zz], -1)
    return xyz, np.ones((rows, cols), bool)


def _write(d: Path, xyz: np.ndarray, valid: np.ndarray) -> Path:
    import tifffile

    d.mkdir(parents=True)
    out = xyz.astype(np.float32).copy()
    out[~valid] = -1.0
    for k, c in enumerate("xyz"):
        tifffile.imwrite(d / f"{c}.tif", out[..., k])
    (d / "meta.json").write_text("{}")
    return d


def test_a_parallel_sheet_inside_the_slab_is_seen_and_a_steep_one_is_not():
    ref, rv = _plane(60, 60, 4.0, 9000.0)
    near, nv = _plane(14, 14, 20.0, 9005.0)  # 5 voxels off, parallel
    d, cos = wc.per_node(ref, rv, near, nv)
    assert (
        np.allclose(d[np.isfinite(d)], 5.0, atol=1e-6) and np.isfinite(d).mean() > 0.9
    )
    s = wc.shares(d, cos)
    assert (
        s["seen"] == s["within_slab_any_angle"] == s["covered"] and s["on_sheet"] == 0.0
    )
    steep, sv = _plane(14, 14, 20.0, 8990.0, tilt_deg=60.0)
    d2, cos2 = wc.per_node(ref, rv, steep, sv)
    s2 = wc.shares(d2, cos2)
    assert s2["within_slab_any_angle"] > s2["seen"]  # crosses the slab, not parallel
    # only border nodes, which have no normal of their own, are held to the distance alone
    has_normal = wc.analysis.grid_normals(ref, rv)[1][rv]
    seen = (d2 <= wc.SLAB) & (cos2 >= np.cos(np.radians(wc.PARALLEL_DEG)))
    assert seen.any() and not (seen & has_normal).any()


def test_far_sideways_is_uncovered_and_never_seen():
    ref, rv = _plane(20, 20, 4.0, 9000.0)
    far, fv = _plane(5, 5, 20.0, 9001.0)
    far[..., 0] += 500.0  # 500 voxels away along x
    d, cos = wc.per_node(ref, rv, far, fv)
    assert np.isinf(d).all() and wc.shares(d, cos)["seen"] == 0.0


def test_zone_and_box_masks_use_chart_pixels_four_per_node():
    valid = np.ones((50, 50), bool)
    zone = wc.zone_mask(valid, [[-0.5, -0.5], [-0.5, 99.0], [99.0, 99.0], [99.0, -0.5]])
    assert zone[:25, :25].all() and not zone[26:, :].any() and not zone[:, 26:].any()
    boxes = wc.box_mask(
        valid, [[40, 80, 0, 8]]
    )  # y 40..80 px = rows 10..20, x 0..8 px = cols 0..2
    assert boxes.sum() == 11 * 3 and boxes[10:21, 0:3].all()


def test_the_best_single_winding_decides_and_the_union_is_described():
    ref, rv = _plane(40, 40, 4.0, 9000.0)
    a, av = _plane(10, 10, 20.0, 9003.0)  # left part of the reference, 3 voxels off
    b, bv = _plane(10, 10, 20.0, 9006.0)
    b[..., 0] += 120.0  # right part, 6 voxels off
    res = wc.against(ref, rv, {"w001": (a, av), "w002": (b, bv)})
    seen_a = res["per_winding"]["w001"]["seen"]
    seen_b = res["per_winding"]["w002"]["seen"]
    assert res["best"] == ("w001" if seen_a >= seen_b else "w002")
    assert res["best_seen"] == max(seen_a, seen_b)
    assert res["union_seen"] >= res["best_seen"] and res["union_on_sheet"] == 0.0
    assert res["nearest_overall"]["median_covered"] in (3.0, 6.0)


def test_verdict_lines():
    assert wc.verdict(0.50) == "READ_REACHED_THE_LETTERS"
    assert wc.verdict(0.4999) == wc.verdict(0.25) == "READ_REACHED_PART"
    assert wc.verdict(0.2499) == "READ_MISSED_THE_LETTERS"


def test_shifted_copies_move_along_the_normal():
    ref, rv = _plane(10, 10, 4.0, 9000.0)
    moved = wc.shifted(ref, rv, 16.0)
    ok = (moved > -0.5).all(-1)
    assert np.allclose(np.abs(moved[ok][:, 2] - 9000.0), 16.0)
    assert not ok[0, 0]  # a corner has no central-difference normal: dropped


def _inputs(tmp: Path, ref_z: float, read_z: float, top_band_cut: bool = False):
    ref, rv = _plane(50, 50, 4.0, ref_z)
    if top_band_cut:
        ref[25:, :, 2] = (
            wc.Z_END + 200.0
        )  # half the zone above the band: no winding there
    winner = _write(tmp / "X5c.tifxyz", ref, rv)
    poly = [[-0.5, -0.5], [-0.5, 199.0], [199.0, 199.0], [199.0, -0.5]]
    zone_nodes = 50 * 50
    cm2 = zone_nodes * 16 * wc.VOXEL_CM**2
    zone = tmp / "zone.json"
    zone.write_text(
        json.dumps(
            {"zone": {"vertices_yx": poly, "nominal_cm2": cm2, "on_mesh_fraction": 1.0}}
        )
    )
    signs = tmp / "signdef.json"
    signs.write_text(json.dumps([{"n": 1, "row": 2, "box": [0, 40, 0, 40]}]))
    rd = tmp / "read"
    w, v = _plane(12, 12, 20.0, read_z)
    _write(rd / "w050.tifxyz", w, v)
    fd = tmp / "fit"
    _write(fd / "w050", w, v)
    _write(fd / "w050_spliced", w, v)
    return winner, zone, signs, rd, fd


def _run(tmp, monkeypatch, **kw):
    winner, zone, signs, rd, fd = _inputs(tmp, **kw)
    monkeypatch.setattr(wc, "X5C_VALID_NODES", 2500)
    out = tmp / "out.json"
    code = wc.main(
        ["run", str(out), "--winner", str(winner), "--zone", str(zone), "--signs", str(signs),
         "--read", str(rd), "--fit", str(fd)]
    )  # fmt: skip
    return code, json.loads(out.read_text())


def test_run_end_to_end_reaches_a_sheet_four_voxels_off(tmp_path, monkeypatch):
    code, res = _run(tmp_path, monkeypatch, ref_z=9000.0, read_z=9004.0)
    assert code == 0 and res["reproduction"]["passed"]
    assert (
        res["verdict"] == "READ_REACHED_THE_LETTERS" and res["read"]["best"] == "w050"
    )
    assert res["fit"]["windings"] == 1  # the _spliced twin is skipped
    assert (
        res["zone"]["share_inside_band_z"] == 1.0
        and res["zone"]["sign_box_nodes"] == 11 * 11
    )
    for by, s in res["shifted_read"].items():
        assert s["best_seen"] < res["read"]["best_seen"], by


def test_run_counts_zone_nodes_above_the_band_as_not_seen(tmp_path, monkeypatch):
    code, res = _run(
        tmp_path, monkeypatch, ref_z=9000.0, read_z=9004.0, top_band_cut=True
    )
    assert code == 0 and res["zone"]["share_inside_band_z"] == 0.5
    assert res["read"]["best_seen"] <= 0.5
    assert res["verdict"] in ("READ_REACHED_PART", "READ_REACHED_THE_LETTERS")


def test_run_misses_a_sheet_twelve_voxels_off(tmp_path, monkeypatch):
    code, res = _run(tmp_path, monkeypatch, ref_z=9000.0, read_z=9012.0)
    assert code == 0 and res["verdict"] == "READ_MISSED_THE_LETTERS"
    assert res["read"]["best_seen"] == 0.0


def test_a_failed_reproduction_check_gives_no_verdict(tmp_path, monkeypatch):
    winner, zone, signs, rd, fd = _inputs(tmp_path, ref_z=9000.0, read_z=9004.0)
    monkeypatch.setattr(wc, "X5C_VALID_NODES", 2499)
    out = tmp_path / "out.json"
    code = wc.main(
        ["run", str(out), "--winner", str(winner), "--zone", str(zone), "--signs", str(signs),
         "--read", str(rd), "--fit", str(fd)]
    )  # fmt: skip
    res = json.loads(out.read_text())
    assert (
        code == 2
        and res["verdict"] == "NO_VERDICT_REPRODUCTION_FAILED"
        and "read" not in res
    )


@pytest.mark.parametrize("area_scale", [0.97, 1.03])
def test_the_zone_area_must_match_the_winners_own_number(
    tmp_path, monkeypatch, area_scale
):
    winner, zone, signs, rd, fd = _inputs(tmp_path, ref_z=9000.0, read_z=9004.0)
    z = json.loads(zone.read_text())
    z["zone"]["nominal_cm2"] *= area_scale
    zone.write_text(json.dumps(z))
    monkeypatch.setattr(wc, "X5C_VALID_NODES", 2500)
    out = tmp_path / "out.json"
    code = wc.main(
        ["run", str(out), "--winner", str(winner), "--zone", str(zone), "--signs", str(signs),
         "--read", str(rd), "--fit", str(fd)]
    )  # fmt: skip
    assert code == 2


def test_the_constants_are_the_registered_ones():
    assert (wc.Z_BEGIN, wc.Z_END) == (8872, 10372)  # finding 126's band
    assert (wc.SLAB, wc.WITHIN, wc.PARALLEL_DEG) == (8.0, 2.0, 30.0)
    assert (wc.REACHED, wc.PART) == (0.50, 0.25)
    assert wc.SHIFTS == (-24.0, -16.0, 16.0, 24.0)
    assert wc.X5C_VALID_NODES == 562147 and wc.AREA_TOLERANCE == 0.02
    assert wc.analysis.LATERAL_MAX == 30.0 and wc.PX_PER_NODE == 4


def test_posthoc_rows_splits_the_seen_share_by_letter_row_with_signed_offsets(tmp_path):
    import posthoc_rows

    root = tmp_path / "fl"
    inputs = root / "pherc0358_winner_f148" / "inputs"
    ref, rv = _plane(50, 50, 4.0, 9000.0)
    _write(inputs / "PHerc0358_siteB_X5c.tifxyz", ref, rv)
    poly = [[-0.5, -0.5], [-0.5, 199.0], [199.0, 199.0], [199.0, -0.5]]
    (inputs / "PHerc0358_siteB_X5_signs_zone.json").write_text(
        json.dumps({"zone": {"vertices_yx": poly}})
    )
    # row 2 on the left half, row 3 on the right half
    signs = [{"n": 1, "row": 2, "box": [0, 196, 0, 96]}, {"n": 2, "row": 3, "box": [0, 196, 100, 196]}]  # fmt: skip
    (inputs / "PHerc0358_siteB_X5_signdef.json").write_text(json.dumps(signs))
    read = root / "pherc0358_band" / "work" / "final_fulldense"
    w, v = _plane(
        12, 6, 20.0, 8997.0
    )  # covers x 2000..2100 only: the left half, 3 voxels below
    _write(read / "w053.tifxyz", w, v)
    out = tmp_path / "rows.json"
    assert posthoc_rows.main([str(root), str(out), "w053"]) == 0
    r = json.loads(out.read_text())["w053"]
    assert r["by_sign_row"]["row2"]["seen_share"] > 0.9
    # row 3 is reached only within 30 voxels sideways of the winding's last column with a normal: 3 of 25 columns
    assert r["by_sign_row"]["row3"]["seen_share"] < 0.2
    assert abs(abs(r["signed_along_of_seen_q5_25_50_75_95"][2]) - 3.0) < 1e-6
