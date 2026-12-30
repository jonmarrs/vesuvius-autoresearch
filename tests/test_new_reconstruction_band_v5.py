"""The band reads by Reader V5 (repro/new_reconstruction/moved.py, band_v5.py): no network, no model, no ink map."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def modules(monkeypatch):
    names = ("moved", "band_v5", "surface", "ct_store")
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in names:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import band_v5
    import moved
    import surface

    yield band_v5, moved, surface
    for n in names:
        sys.modules.pop(n, None)


def transform(tmp_path: Path, **change) -> Path:
    """A transform whose views all put a place off by the same (0.5, -0.25) in the plane and 2 in z, on an old volume
    that misses one slice."""
    part = {"turn": np.zeros((3, 4)).tolist(), "still": np.zeros((3, 7)).tolist(), "deep": np.zeros((3, 4)).tolist(),
            "late": np.zeros(4).tolist(), "moves": np.zeros((2, 2, 3)).tolist()}  # fmt: skip
    along = {k: np.array(v) for k, v in part.items()}
    along["turn"] = along["turn"] + 2.0
    across = {k: np.array(v) for k, v in part.items()}
    across["moves"][..., 1:] = (
        0.5,
        -0.25,
    )  # a rigid shift (sx, sy) shows as sx cos f + sy sin f across the beam
    listed = [{k: v.tolist() for k, v in p.items()} for p in (across, along)]
    point = {"smooth": np.zeros((7, 3)).tolist(), "drift": np.zeros((2, 3)).tolist(), "across": listed[0], "along": listed[1],
             "rest": {"corner": [0, 0, 0], "step": 5000, "nodes": [2, 2, 2], "shift": np.zeros((2, 2, 2, 3)).tolist()}}  # fmt: skip
    fine = {"version": 2, "missing_slices": [1000], "centre": [4000, 4000], "z": [0, 20000], "views": 36, "s": [-4000, 0, 4000],
            "height": 20000, "pitch": 1000, "sense": 1, "joint": [-4000, 4000], "floors": [0, 20000], "overlap": 500, "point": point | change}  # fmt: skip
    path = tmp_path / "transform.json"
    path.write_text(json.dumps({"fixed_volume": "old.zarr", "fit": {"fine": fine}}))
    return path


def test_a_shift_seen_by_every_view_is_the_shift_of_the_place(modules, tmp_path):
    _, moved, _ = modules
    to_new = moved.ToNew(transform(tmp_path))
    points = np.array([[3000.0, 4500.0, 500.0], [5200.0, 2500.0, 9000.0]])
    # above the missing slice everything also stands one slice higher
    np.testing.assert_allclose(
        to_new(points) - points, [[0.5, -0.25, 2.0], [0.5, -0.25, 3.0]], atol=1e-9
    )
    assert to_new(points[:0]).shape == (0, 3)


def test_a_transform_with_a_jump_table_is_refused(modules, tmp_path):
    _, moved, _ = modules
    with pytest.raises(SystemExit, match="not a transform"):
        moved.ToNew(transform(tmp_path, jump={"radius": []}))


def test_nodes_move_in_zyx_and_missing_ones_stay_missing(modules, tmp_path):
    _, moved, _ = modules
    nodes = np.full((2, 2, 3), -1.0)
    nodes[0, 1] = (500, 4500, 3000)  # z, y, x
    out = moved.move_nodes(nodes, moved.ToNew(transform(tmp_path)))
    np.testing.assert_allclose(out[0, 1], (502, 4499.75, 3000.5), atol=1e-9)
    assert (out[nodes[..., 0] < 0] == -1).all()


class Ramp:
    """A stand-in volume: the value is x, so a layer's value says how deep it lies."""

    chunk = 64

    def block(self, low, size, only=None):
        x = np.arange(low[2], low[2] + size[2]).clip(0, 255).astype(np.uint8)
        return np.broadcast_to(x, size).copy()


def sheet(surface, rows=60, cols=70):
    z, y = np.meshgrid(
        100.0 + 20 * np.arange(rows), 100.0 + 20 * np.arange(cols), indexing="ij"
    )
    return surface.Surface(np.stack([z, y, np.full(z.shape, 100.0)], -1))


def test_threads_change_nothing_and_the_middle_layer_is_the_surface(modules, tmp_path):
    band, _, surface = modules
    s = sheet(surface)
    share = [band.draw_winding(s, Ramp(), tmp_path / f"{n}.npy", n) for n in (1, 3)]
    one, three = (np.load(tmp_path / f"{n}.npy") for n in (1, 3))
    np.testing.assert_array_equal(one, three)
    assert share[0] == share[1] > 0.8
    assert one.shape == (21, 1200, 1400) and one[10, 600, 700] == 100
    assert abs(int(one[0, 600, 700]) - int(one[20, 600, 700])) == 20
    assert not list(tmp_path.glob("*.part.npy"))


def test_the_sheet_is_what_the_page_programs_look_for(modules, tmp_path):
    band, _, _ = modules
    there = np.zeros((40, 50), bool)
    there[5:20, 10:30] = True
    band.write_sheet(tmp_path / "w011_2.zarr", there)
    import zarr

    sys.path.insert(0, str(ROOT / "repro" / "first_letters" / "eligible_band"))
    try:
        from render_frame import frame_index
    finally:
        sys.path.pop(0)
    level = zarr.open(str(tmp_path / "w011_2.zarr"), mode="r")["0"]
    for index in (frame_index(level.shape[0], 33), level.shape[0] // 2):
        np.testing.assert_array_equal(np.asarray(level[index]) > 0, there)


def test_windings_are_in_order_and_done_means_both_orders(modules, tmp_path):
    band, _, _ = modules
    for n in ("w101", "w011", "w020"):
        (tmp_path / "work" / "final_fulldense" / f"{n}.tifxyz").mkdir(parents=True)
    assert band.windings(tmp_path) == ["w011", "w020", "w101"]
    for order in band.ORDERS:
        assert not band.read_already(tmp_path, "w011")
        (tmp_path / order / "maps").mkdir(parents=True)
        (tmp_path / order / "maps" / "w011.npy").touch()
    assert band.read_already(tmp_path, "w011")


def test_the_transform_named_is_the_volume_read(modules):
    band, _, _ = modules
    path = band.transform_of(Path("h"), "PHerc0125")
    assert path == Path("h/transforms/PHerc0125/20261223220532-to-20250821151825/transform.json")  # fmt: skip
    for old, new in band.VOLUMES.values():
        assert "vctomo" in new and "vctomo" not in old


@pytest.fixture
def rec(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    monkeypatch.delitem(sys.modules, "band_v5_record", raising=False)
    import band_v5_record

    yield band_v5_record
    sys.modules.pop("band_v5_record", None)


def test_the_placement_line(rec):
    good = {"measured": 40, "matched": 36, "miss_median": 0.5, "miss_p90": 1.5}
    assert rec.placed(good)
    for change in ({"matched": 35}, {"miss_median": 0.51}, {"miss_p90": 1.6}, {"measured": 19, "matched": 19}):  # fmt: skip
        assert not rec.placed(good | change)
    assert not rec.placed({"measured": 40, "matched": 0})


def test_the_record_counts_windows_above_the_control(rec, tmp_path):
    out, studio = tmp_path / "out", tmp_path / "studio"
    rng, there = np.random.default_rng(0), np.ones((160, 240), bool)
    base = rng.random((20, 30)).repeat(8, 0).repeat(8, 1)
    import zarr

    level = zarr.open_group(str(out / "sheet" / "w011_2.zarr"), mode="w").create_dataset("0", shape=(2, *there.shape), chunks=(2, 64, 64), dtype="u1")  # fmt: skip
    level[:] = 1
    glyphs = {"reading": [3.0, 2.0, 0.5], "reversed": [1.0, 0.0, None]}
    for order, values in glyphs.items():
        (out / order / "maps").mkdir(parents=True)
        np.save(out / order / "maps" / "w011.npy", (base if order == "reading" else 1 - base).astype(np.float16))  # fmt: skip
        listed = [{"x0": 100 * i, "glyph": g} for i, g in enumerate(values)]
        (out / order / "glyph.json").write_text(
            json.dumps({"windings": {"w011": listed}})
        )
    (studio / "maps").mkdir(parents=True)
    np.save(studio / "maps" / "w011.npy", base.astype(np.float32))
    (studio / "glyph.json").write_text((out / "reading" / "glyph.json").read_text())
    (out / "place.json").write_text(json.dumps({"measured": 40, "rows": [1]}))
    (out / "log.jsonl").write_text(json.dumps({"winding": "w011", "its_own_finder": {"reading": 0.8, "reversed": 0.1}}) + "\n")  # fmt: skip
    r = rec.record(out, studio)
    assert r["windows_above_every_reversed_one"] == 2
    assert r["windows"] == {"reading": 3, "reversed": 2}
    assert r["map_r_with_studio_old_volume"]["median"] == 1.0
    assert r["map_r_reading_with_reversed"]["median"] == -1.0
    assert r["glyph_rank_r_with_studio"] == 1.0
    assert r["first_ten_shared_with_studio"] == 3
    assert r["its_own_finder_prefers_the_reading_order"] == 1
    assert "rows" not in r["place"]


# --- review of #1346: a reading window level with the top reversed one ---
def test_a_window_level_with_the_top_reversed_one_is_not_above_it(rec, tmp_path):
    out, studio = tmp_path / "out", tmp_path / "studio"
    for order, values in {"reading": [3.0, 1.0, 0.5], "reversed": [1.0, 0.0]}.items():
        (out / order).mkdir(parents=True)
        listed = [{"x0": 100 * i, "glyph": g} for i, g in enumerate(values)]
        (out / order / "glyph.json").write_text(
            json.dumps({"windings": {"w011": listed}})
        )
    studio.mkdir()
    (studio / "glyph.json").write_text((out / "reading" / "glyph.json").read_text())
    (out / "place.json").write_text(json.dumps({"measured": 40}))
    (out / "log.jsonl").write_text("")
    assert rec.record(out, studio)["windows_above_every_reversed_one"] == 1
