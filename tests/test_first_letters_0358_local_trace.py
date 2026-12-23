"""Finding 152: seeds, page layout and the zone-wide score, on synthetic surfaces."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tifffile")
pytest.importorskip("scipy")
pytest.importorskip("cv2")

STUDY = Path(__file__).resolve().parents[1] / "repro/first_letters/pherc0358_winner"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"f152_{name}", STUDY / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ts = _load("trace_seeds")
tp = _load("trace_pages")
tf = _load("trace_filter")
pl = _load("trace_pilot")
tw = _load("trace_vs_winners")
st = _load("trace_starts")
te = _load("trace_expand")
AXIS = np.array(
    [[0.0, 20000.0], [0.0, 0.0], [0.0, 0.0]]
)  # z, x, y: the axis is x = y = 0


def cylinder(rows=60, cols=90, radius=3000.0, step=20.0):
    """A sheet around the axis: rows along z, columns in the direction the angle grows."""
    r, c = np.mgrid[0:rows, 0:cols].astype(float)
    a = c * step / radius
    xyz = np.stack([radius * np.cos(a), radius * np.sin(a), 5000 + r * step], -1)
    return xyz, np.ones((rows, cols), bool)


# --- seeds


def test_a_window_takes_the_tiles_whose_centre_column_it_holds():
    tiles = ts.window_tiles((100, 400), 1300)
    cols = sorted({c for _, c in tiles})
    assert cols == [100, 140, 180]  # columns 65 to 194 of the winding
    assert sorted({r for r, _ in tiles}) == [20, 60]


def test_a_seed_is_the_nearest_node_with_the_prediction_on():
    xyz, valid = cylinder()
    on = {(24, 20), (20, 26)}
    where = {tuple(xyz[n]): n for n in np.ndindex(valid.shape)}
    value = lambda p: 255 if where[tuple(p)] in on else 0  # noqa: E731
    assert ts.seed_of((20, 20), xyz, valid, value) == (24, 20)
    valid[24, 20] = False
    assert ts.seed_of((20, 20), xyz, valid, value) == (20, 26)
    assert ts.seed_of((20, 40), xyz, valid, value) is None


def test_a_seed_below_the_tracers_own_threshold_is_not_taken():
    xyz, valid = cylinder()
    assert ts.seed_of((20, 20), xyz, valid, lambda p: ts.ON - 1) is None
    assert ts.seed_of((20, 20), xyz, valid, lambda p: ts.ON) == (20, 20)


def test_overlapping_windows_share_their_seeds(tmp_path):
    xyz, valid = cylinder(rows=60, cols=260)
    tp.write_tifxyz(tmp_path / "w001.tifxyz", xyz, valid, "w001")
    out = ts.seeds([("w001", 0), ("w001", 1300)], tmp_path, lambda p: 255)
    names = [s["name"] for s in out["seeds"]]
    assert (
        len(names) == len(set(names)) == out["tiles"] == 5
    )  # centres 20, 60, 100, 140, 180 on the one tile row
    shared = [s for s in out["seeds"] if s["windows_x0"] == [0, 1300]]
    assert [s["tile"][1] for s in shared] == [100]


def test_the_prediction_is_read_in_z_y_x_order(tmp_path):
    p = ts.Prediction(tmp_path)
    block = np.zeros((ts.CHUNK,) * 3, np.uint8)
    block[5, 7, 11] = 255
    p.chunks[(1, 2, 3)] = block
    xyz = np.array([3 * ts.CHUNK + 11, 2 * ts.CHUNK + 7, ts.CHUNK + 5])
    assert p.at(xyz) == 255 and p.at(xyz[::-1] * 0 + xyz + [0, 0, 1]) == 0
    p.chunks[(1, 2, 3)] = None
    assert p.at(xyz) == 0


# --- which patch starts a surface, and where a surface is seeded again


def test_an_overlap_named_by_either_side_counts_once():
    lists = {"a": {"b", "gone"}, "b": {"a", "c"}, "c": set(), "d": {"d"}}
    assert st.partners(lists) == {"a": 1, "b": 2, "c": 1, "d": 0}


def test_two_chunks_loading_at_once_do_not_share_a_temporary_file(
    tmp_path, monkeypatch
):
    """46.21.12 and 46.21.14 once shared 46.21.part, and one chunk was saved under the other's name."""
    import io
    import threading
    from concurrent.futures import ThreadPoolExecutor

    import numcodecs

    both = threading.Barrier(2, timeout=10)

    def serve(url, timeout):
        both.wait()  # neither download ends before the other has begun
        return io.BytesIO(numcodecs.Blosc().encode(np.full((ts.CHUNK,) * 3, int(url.rsplit("/", 1)[1]), np.uint8)))  # fmt: skip

    written = Path.write_bytes

    def write(self, data):
        n = written(self, data)
        both.wait()  # neither is renamed before both are written
        return n

    monkeypatch.setattr(ts.urllib.request, "urlopen", serve)
    monkeypatch.setattr(Path, "write_bytes", write)
    p = ts.Prediction(tmp_path)
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(p._load, [(46, 21, 12), (46, 21, 14)]))
    assert [int(c[0, 0, 0]) for c in got] == [12, 14]
    assert sorted(f.name for f in tmp_path.iterdir()) == ["46.21.12", "46.21.14"]


def test_the_next_start_is_the_unused_patch_with_most_partners():
    counts = {"a": 9, "b": 9, "c": 12, "d": 4}
    assert st.next_start(counts, set(), set(), 0) == "c"
    assert st.next_start(counts, {"c"}, set(), 1) == "a"  # ties by name
    assert st.next_start(counts, {"c"}, {"a"}, 1) == "b"
    assert (
        st.next_start(counts, {"a", "b", "c"}, set(), 1) is None
    )  # d has too few partners
    assert st.next_start({}, set(), set(), 0) is None


def test_the_starts_stop_at_six_surfaces_or_twelve_tries():
    counts = {f"p{i:02d}": 9 for i in range(30)}
    names = sorted(counts)
    assert st.next_start(counts, set(), set(names[:5]), 5) == "p05"
    assert st.next_start(counts, set(), set(names[:6]), 6) is None
    assert st.next_start(counts, set(), set(names[:11]), 0) == "p11"
    assert st.next_start(counts, set(), set(names[:12]), 0) is None


def test_a_patch_is_used_up_by_the_sheet_it_lies_on_and_not_by_the_next(
    tmp_path, capsys
):
    traces, rnd = tmp_path / "traces", tmp_path / "round_0"
    for name, radius in (("p1", 3000.0), ("p2", 3000.5), ("p3", 3015.0)):
        xyz, valid = cylinder(rows=40, cols=40, radius=radius)
        tp.write_tifxyz(traces / name, xyz, valid, name)
        (traces / name / "overlapping.json").write_text('{"overlapping": []}')
    xyz, valid = cylinder(rows=50, cols=50)
    tp.write_tifxyz(rnd / "surfaces" / "p1", xyz, valid, "p1")
    (rnd / "consensus" / "p1").mkdir(parents=True)
    old, st.MIN_PARTNERS = st.MIN_PARTNERS, 0
    try:
        st.main([str(traces), str(rnd)])
    finally:
        st.MIN_PARTNERS = old
    assert capsys.readouterr().out.split() == ["p3"]


def test_a_patch_over_a_surfaces_edge_does_not_start_that_surface_again(
    tmp_path, capsys
):
    traces, rnd = tmp_path / "patches", tmp_path / "round_0"
    for name, z0 in (("an_edge", 600.0), ("beyond", 1400.0)):
        xyz, valid = cylinder(rows=40, cols=40)
        xyz[..., 2] += z0
        tp.write_tifxyz(traces / name, xyz, valid, name)
        (traces / name / "overlapping.json").write_text('{"overlapping": []}')
    tp.write_tifxyz(rnd / "surfaces" / "p1", *cylinder(rows=40, cols=40), "p1")
    (rnd / "consensus" / "p1").mkdir(parents=True)
    monkey, st.MIN_PARTNERS = st.MIN_PARTNERS, 0
    try:
        st.main([str(traces), str(rnd)])
    finally:
        st.MIN_PARTNERS = monkey
    assert capsys.readouterr().out.split() == [
        "beyond"
    ]  # a quarter of "an_edge" lies on p1


def test_surfaces_that_stalled_do_not_take_a_place(tmp_path, capsys):
    traces, rnd = tmp_path / "patches", tmp_path / "round_0"
    tp.write_tifxyz(traces / "p", *cylinder(rows=40, cols=40, radius=4000.0), "p")
    (traces / "p" / "overlapping.json").write_text('{"overlapping": []}')
    for i in range(st.MAX_SURFACES):
        tp.write_tifxyz(rnd / "surfaces" / f"s{i}", *cylinder(rows=12, cols=12), "s")
        (rnd / "consensus" / f"s{i}").mkdir(parents=True)
    old, st.MIN_PARTNERS = st.MIN_PARTNERS, 0
    try:
        st.main([str(traces), str(rnd)])
    finally:
        st.MIN_PARTNERS = old
    assert capsys.readouterr().out.split() == ["p"]


# --- which patches may be joined


def jumping(at: int, by: float = 12.0, rows: int = 40, cols: int = 40):
    """A patch that follows the cylinder up to a column and lies BY voxels further out from there on."""
    xyz, valid = cylinder(rows=rows, cols=cols)
    out = xyz.copy()
    out[:, at:, :2] *= 1 + by / 3000.0
    return out, valid


def prepared(**patches):
    return {n: tf.prepare(*p) for n, p in patches.items()}


def test_two_patches_on_one_sheet_agree_and_on_two_sheets_do_not_conflict():
    rel = tf.relations(prepared(a=cylinder(40, 40), b=cylinder(40, 40, radius=3001.0), c=cylinder(40, 40, radius=3012.0)))  # fmt: skip
    assert rel["agree"] == {"a": {"b"}, "b": {"a"}, "c": set()}
    assert rel["apart"] == {"a": {"c"}, "b": {"c"}, "c": {"a", "b"}}
    assert not any(rel["conflict"].values())


def test_a_patch_that_changes_sheet_conflicts_with_both_sheets():
    rel = tf.relations(prepared(a=cylinder(40, 40), c=cylinder(40, 40, radius=3012.0), j=jumping(20)))  # fmt: skip
    assert rel["conflict"] == {"a": {"j"}, "c": {"j"}, "j": {"a", "c"}}


def test_a_touch_of_less_than_a_tenth_is_no_conflict():
    rel = tf.relations(prepared(a=cylinder(40, 40), j=jumping(38)))
    assert not rel["conflict"]["a"] and rel["agree"]["a"] == {"j"}


def test_patches_that_barely_overlap_say_nothing_about_each_other():
    far = cylinder(40, 40)
    far[0][..., 2] += 39 * 20 - 40  # two or three rows alongside
    assert not any(any(v.values()) for v in tf.relations(prepared(a=cylinder(40, 40), b=far)).values())  # fmt: skip
    assert tf.relation(np.zeros(tf.MIN_ALONGSIDE - 1)) is None
    assert tf.relation(np.zeros(tf.MIN_ALONGSIDE)) == "agree"


def test_a_patch_is_not_alongside_where_the_other_has_a_hole():
    a, (xyz, valid) = cylinder(40, 40), cylinder(40, 40, radius=3012.0)
    valid[8:32, 8:32] = False
    # of 38 x 38 nodes with a normal, the hole takes its own 24 x 24 and the 24 along each side
    n = len(tf.offsets(tf.prepare(*a), tf.prepare(xyz, valid)))
    assert n == 38 * 38 - 24 * 24 - 4 * 24


def test_the_patch_that_jumps_is_left_out_and_not_the_ones_it_contradicts():
    good = {f"g{i}": cylinder(40, 40, radius=3000.0 + 0.2 * i) for i in range(3)}
    rel = tf.relations(prepared(j=jumping(20), **good))
    assert tf.leave_out(rel["conflict"], rel["agree"]) == ["j"]


def test_patches_leave_until_no_conflict_is_left_and_agreement_protects():
    conflict = {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}, "d": set()}
    none = {n: set() for n in conflict}
    assert tf.leave_out(conflict, none) == ["b"]
    pair = {"a": {"b"}, "b": {"a"}, "x": set(), "y": set()}
    assert tf.leave_out(pair, {"a": set(), "b": {"x", "y"}, "x": {"b"}, "y": {"b"}}) == ["a"]  # fmt: skip
    assert tf.leave_out(pair, {n: set() for n in pair}) == ["b"]  # tie: the later name


def test_the_filter_copies_what_stays_without_its_old_overlap_list(tmp_path):
    traces, out = tmp_path / "traces", tmp_path / "round_0" / "patches"
    for name, p in {"j": jumping(20), "g1": cylinder(40, 40), "g2": cylinder(40, 40)}.items():  # fmt: skip
        tp.write_tifxyz(traces / name, *p, name)
        (traces / name / "overlapping.json").write_text('{"overlapping": ["j"]}')
    assert tf.main([str(traces), str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["g1", "g2"]
    assert not (out / "g1" / "overlapping.json").exists()
    assert (traces / "g1" / "overlapping.json").exists()
    doc = json.loads(out.with_suffix(".json").read_text())
    assert (doc["patches"], doc["kept"], doc["left_out"]) == (3, 2, ["j"])
    with pytest.raises(SystemExit):
        tf.main([str(traces), str(out)])


def test_a_surface_is_seeded_again_only_where_no_patch_started():
    xyz, valid = cylinder(rows=40, cols=40)
    none = np.zeros((0, 3))
    nodes = te.expand(xyz, valid, none, lambda p: 255)
    p = np.array([xyz[n] for n in nodes])
    gaps = np.linalg.norm(p[:, None] - p[None], axis=-1)[~np.eye(len(p), dtype=bool)]
    assert gaps.min() >= te.GAP
    # every node is within reach of a seed: the grid's own spacing past the gap
    assert (
        np.linalg.norm(xyz.reshape(-1, 1, 3) - p[None], axis=-1).min(1).max()
        <= te.GAP + 100
    )
    assert te.expand(xyz, valid, p, lambda q: 255) == []
    half = p[p[:, 2] < 5400]
    new = np.array([xyz[n] for n in te.expand(xyz, valid, half, lambda q: 255)])
    assert len(new) and new[:, 2].min() > 5400 - 100


def test_a_patch_seeded_on_the_next_sheet_does_not_count():
    xyz, valid = cylinder(rows=40, cols=40)
    out = xyz.copy()
    out[..., :2] *= 1 + 12.0 / 3000.0
    on, off = xyz[20, 20][None], out[20, 20][None]
    assert (
        len(te.near_seeds(on, xyz, valid)) == 1
        and len(te.near_seeds(off, xyz, valid)) == 0
    )


def test_no_seed_where_the_prediction_is_off():
    xyz, valid = cylinder(rows=40, cols=40)
    assert te.expand(xyz, valid, np.zeros((0, 3)), lambda p: 0) == []


def test_two_copies_of_a_surface_are_seeded_once(tmp_path, monkeypatch):
    for name in ("a", "b"):
        tp.write_tifxyz(tmp_path / "s" / name, *cylinder(rows=40, cols=40), name)
    (tmp_path / "seeds.json").write_text('{"seeds": []}')
    monkeypatch.setattr(te.ts.Prediction, "at", lambda self, xyz: 255)
    te.main([str(tmp_path / "out.json"), "--round", "1", "--surfaces", str(tmp_path / "s"), "--seeds",
             str(tmp_path / "seeds.json"), "--cache", str(tmp_path / "c")])  # fmt: skip
    by = json.loads((tmp_path / "out.json").read_text())["by_surface"]
    assert by["a"] > 4 and by["b"] == 0


def test_a_stalled_surface_is_not_expanded(tmp_path, monkeypatch):
    small, big = cylinder(rows=20, cols=20), cylinder(rows=40, cols=40, radius=4000.0)
    tp.write_tifxyz(tmp_path / "s" / "a_small", *small, "a_small")
    tp.write_tifxyz(tmp_path / "s" / "b_big", *big, "b_big")
    (tmp_path / "seeds.json").write_text('{"seeds": []}')
    monkeypatch.setattr(te.ts.Prediction, "at", lambda self, xyz: 255)
    te.main([str(tmp_path / "out.json"), "--round", "1", "--surfaces", str(tmp_path / "s"), "--seeds",
             str(tmp_path / "seeds.json"), "--cache", str(tmp_path / "c")])  # fmt: skip
    doc = json.loads((tmp_path / "out.json").read_text())
    assert (
        doc["by_surface"]["a_small"] == 0
        and doc["by_surface"]["b_big"] == len(doc["seeds"]) > 4
    )
    assert len({s["name"] for s in doc["seeds"]}) == len(doc["seeds"])


# --- pages


@pytest.mark.parametrize("quarter", [0, 1, 2, 3])
@pytest.mark.parametrize("mirror", [False, True])
def test_any_turn_of_a_sheet_gives_the_same_upright_page(quarter, mirror):
    xyz, valid = cylinder()
    turned, tv = np.rot90(xyz, quarter), np.rot90(valid, quarter)
    if mirror:
        turned, tv = turned[:, ::-1], tv[:, ::-1]
    f = tp.frame(turned, tv, AXIS)
    page, ok = tp.page(turned, tv, f["along"], f["across"])
    assert ok.shape == valid.shape and ok.all()
    np.testing.assert_allclose(page, xyz, atol=1e-6)
    assert f["z_agreement"] == pytest.approx(1, abs=1e-3) and f["angle_agreement"] == 1
    assert tp.outward(page, ok, AXIS) == 1.0


def test_a_sheet_turned_by_an_odd_angle_stays_on_the_sheet():
    r, c = np.mgrid[0:80, 0:80].astype(float)
    t = np.radians(33)
    u, v = (
        (r - 40) * np.cos(t) - (c - 40) * np.sin(t),
        (r - 40) * np.sin(t) + (c - 40) * np.cos(t),
    )
    a = v * 20 / 3000
    xyz = np.stack([3000 * np.cos(a), 3000 * np.sin(a), 9000 + 20 * u], -1)
    f = tp.frame(xyz, np.ones((80, 80), bool), AXIS)
    page, ok = tp.page(xyz, np.ones((80, 80), bool), f["along"], f["across"])
    down = page[1:][ok[1:] & ok[:-1]] - page[:-1][ok[1:] & ok[:-1]]
    np.testing.assert_allclose(down, np.broadcast_to([0, 0, 20], down.shape), atol=0.05)
    np.testing.assert_allclose(
        np.hypot(page[ok][:, 0], page[ok][:, 1]), 3000, atol=0.05
    )


def test_a_page_has_no_node_where_the_trace_has_a_hole():
    xyz, valid = cylinder()
    valid[30, 40] = False
    page, ok = tp.page(xyz, valid, np.array([1.0, 0.0]), np.array([0.0, 1.0]))
    assert not ok[30, 40] and int((~ok).sum()) == 1 and (page[30, 40] == -1).all()


def test_a_tiny_trace_is_no_page(tmp_path):
    xyz, valid = cylinder(rows=9, cols=11)
    tp.write_tifxyz(tmp_path / "t", xyz, valid, "t")
    assert tp.lay_out(tmp_path / "t", tmp_path / "p", AXIS)["page"] is None
    assert not (tmp_path / "p").exists()


# --- the score


def _strokes(shape=(200, 260), seed=0):
    from scipy.ndimage import gaussian_filter

    return gaussian_filter(np.random.default_rng(seed).normal(size=shape), 2.0)


def test_a_cell_a_surface_does_not_reach_counts_as_blank():
    m = _strokes()
    zone = np.ones(m.shape, bool)
    theirs = tw.analysis.highpass(m, zone)
    assert tw.zone_r(theirs, tw.zone_hp(m, zone), zone) == pytest.approx(1, abs=1e-3)
    half = zone.copy()
    half[:, 130:] = False
    assert tw.zone_r(theirs, tw.zone_hp(m, half), zone) == pytest.approx(
        np.sqrt(0.5), abs=0.04
    )
    assert tw.zone_r(theirs, tw.zone_hp(m, np.zeros_like(zone)), zone) is None


def test_the_score_ignores_a_maps_scale_and_offset():
    m = _strokes()
    zone = np.ones(m.shape, bool)
    zone[:20] = False
    np.testing.assert_allclose(
        tw.zone_hp(m, zone), tw.zone_hp(7 * m + 3, zone), atol=1e-9
    )


def test_values_off_the_reached_cells_do_not_leak_in():
    m = _strokes()
    cells = np.ones(m.shape, bool)
    cells[50:90, 60:140] = False
    a = tw.zone_hp(m, cells)
    n = m.copy()
    n[~cells] = np.nan
    np.testing.assert_allclose(a, tw.zone_hp(n, cells))
    assert (a[~cells] == 0).all()


V = {"ours": 0.4639, "halfway": 0.707, "controls": [0.05, 0.02, 0.01]}


@pytest.mark.parametrize(
    "z, low, expected",
    [
        (0.80, 0.10, "TRACE_CLOSES_HALF_THE_GAP"),
        (0.707, 0.01, "TRACE_CLOSES_HALF_THE_GAP"),
        (0.7069, 0.01, "TRACE_HELPS"),
        (0.80, 0.0, "BETWEEN"),
        (0.5639, 0.01, "TRACE_HELPS"),
        (0.5638, 0.01, "BETWEEN"),
        (0.5139, 0.01, "TRACE_DOES_NOT_HELP"),
        (0.20, -0.4, "TRACE_DOES_NOT_HELP"),
        (0.09, -0.4, "TRACE_NOT_CLEAR"),
        (None, 0.0, "DOES_NOT_RUN"),
    ],
)
def test_the_verdict_table(z, low, expected):
    assert tw.verdict(z, V["ours"], V["halfway"], low, V["controls"]) == expected


def test_a_missing_control_gives_no_verdict():
    assert tw.verdict(0.9, 0.46, 0.7, 0.1, [0.01, None, 0.01]) == "DOES_NOT_RUN"


def test_a_page_on_the_next_sheet_lies_beside_the_zone_but_not_on_it():
    xyz, valid = cylinder(rows=80, cols=80, step=4.0)
    c = {"ref": xyz, "cells": valid}
    near, nv = cylinder(rows=17, cols=17, radius=3002.0)
    far, fv = cylinder(rows=17, cols=17, radius=3015.0)
    a, b = tw.keeps_to_one_sheet(c, near, nv), tw.keeps_to_one_sheet(c, far, fv)
    assert a["on_over_beside"] > 0.97 and a["beside"] > 0.8
    assert b["on_over_beside"] == 0 and b["beside"] > 0.8


# --- the pilot's measures


FLAT_AXIS = np.array([[0.0, 0.0, 0.0], [20000.0, 0.0, 0.0]])  # z, y, x


def spiral(turns: float, rows=12, radius=300.0, pitch=12.0, step=20.0, start=0.0):
    """A sheet that winds outward PITCH voxels a turn."""
    a = [start]
    while a[-1] < start + 2 * np.pi * turns:
        a.append(a[-1] + step / (radius + pitch * a[-1] / (2 * np.pi)))
    angle = np.array(a)
    rad = radius + pitch * angle / (2 * np.pi)
    z = 5000 + step * np.arange(rows)
    xyz = np.stack([np.tile(rad * np.cos(angle), (rows, 1)), np.tile(rad * np.sin(angle), (rows, 1)),
                    np.repeat(z[:, None], len(a), 1)], -1)  # fmt: skip
    return xyz, np.ones(xyz.shape[:2], bool)


def test_the_angle_is_followed_past_a_full_turn_and_round_a_hole():
    xyz, valid = spiral(1.5)
    valid[4:8, 30:40] = False
    angle = pl.followed_angle(xyz, valid, FLAT_AXIS)
    assert np.isnan(angle[5, 35]) and np.isfinite(angle[valid]).all()
    assert np.ptp(angle[valid]) == pytest.approx(540, abs=6)
    assert pl.Surface(xyz, valid, FLAT_AXIS).turns == pytest.approx(1.5, abs=0.05)


def test_the_next_turn_of_a_spiral_is_not_another_sheet():
    long, short = (
        pl.Surface(*spiral(1.9), FLAT_AXIS),
        pl.Surface(*spiral(0.9), FLAT_AXIS),
    )
    got = pl.compare(long, short)
    assert got["kind"] == "one sheet" and got["beyond_10"] == 0.0
    assert got["alongside"] == pytest.approx(0.9 / 1.9, abs=0.06)


def test_two_surfaces_that_touch_and_part_are_both():
    a, (xyz, valid) = spiral(0.9), spiral(0.9)
    xyz[:, 50:, :2] *= 1 + 16.0 / 310.0
    got = pl.compare(pl.Surface(*a, FLAT_AXIS), pl.Surface(xyz, valid, FLAT_AXIS))
    assert got["kind"] == "both" and 0.3 < got["beyond_10"] < 0.6
    assert got["within_2"] + got["beyond_10"] == pytest.approx(1, abs=0.06)


def test_the_offset_is_to_the_nearest_node_also_where_the_sheet_bends():
    # 20 voxels round a bend of radius 60 lie 3 voxels off the normal's plane
    a = pl.Surface(*spiral(0.8, radius=60.0, step=10.0), FLAT_AXIS)
    assert pl.compare(a, a)["within_2"] == 1.0


def test_the_tools_last_area_estimate_is_the_one_read(tmp_path):
    (tmp_path / "log").write_text("area est: 1.2e+06 vx^2\nx\narea est: 2.2656e+06 vx^2 (2 cm^2)\n")  # fmt: skip
    assert pl.tool_area(tmp_path / "log") == 2.27
    (tmp_path / "none").write_text("killed")
    assert pl.tool_area(tmp_path / "none") is None


def test_surfaces_with_nothing_alongside_are_not_compared():
    far = spiral(0.9)
    far[0][..., 2] += 5000
    assert pl.compare(pl.Surface(*spiral(0.9), FLAT_AXIS), pl.Surface(*far, FLAT_AXIS)) is None  # fmt: skip


def test_the_gap_is_to_the_nearer_neighbour_of_the_middle_sheet():
    line = np.zeros(81, bool)
    line[39:43] = line[50:54] = line[30:33] = True
    assert pl.gaps(line) == (4, 6)
    line[39:43] = False
    assert pl.gaps(line) is None
    line[:] = False
    line[38:42] = True
    assert pl.gaps(line) == (4, None)


def test_cutting_a_patch_back_ends_the_conflict_its_edge_makes(tmp_path):
    import tifffile

    for name, p in (("a", cylinder(40, 40)), ("j", jumping(30))):
        tp.write_tifxyz(tmp_path / name, *p, name)
        r, c = np.mgrid[0:40, 0:40]
        ring = np.maximum(np.abs(r - 19.5), np.abs(c - 19.5)).astype(np.uint16)
        tifffile.imwrite(tmp_path / name / "generations.tif", ring)
    out = pl.cut_back(tmp_path)
    assert out["patches"] == 2
    assert out["rings"]["19"]["pairs"] == {"agree": 0, "conflict": 1, "apart": 0}
    assert out["rings"]["8"]["pairs"] == {"agree": 1, "conflict": 0, "apart": 0}
    assert (out["rings"]["19"]["kept"], out["rings"]["8"]["kept"]) == (1, 2)
