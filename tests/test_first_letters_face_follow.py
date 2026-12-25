"""Following the CT's air-to-papyrus edge near a fitted winding: each step on cases whose answer is known."""

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/face_follow"))

import face_follow as ff  # noqa: E402

N = len(ff.DEPTHS)
MID = N // 2  # the winding itself


def slab(
    inner: float, outer: float, air: float = 50.0, sheet: float = 140.0
) -> np.ndarray:
    """One profile: papyrus from `inner` to `outer` voxels along the outward normal, air elsewhere."""
    return np.where((inner <= ff.DEPTHS) & (outer > ff.DEPTHS), sheet, air).astype(
        np.float32
    )


def total(cost: np.ndarray, k: np.ndarray, smooth: float) -> float:
    data = np.take_along_axis(cost + 1e-3, k[..., None], -1).sum()
    return float(
        data
        + smooth * (np.abs(np.diff(k, axis=0)).sum() + np.abs(np.diff(k, axis=1)).sum())
    )


def allowed(k: np.ndarray, step: int) -> bool:
    return max(np.abs(np.diff(k, axis=a)).max(initial=0) for a in (0, 1)) <= step


def cut_by_scipy(cost: np.ndarray, step: int, smooth: float) -> np.ndarray:
    """The same graph solved by scipy's integer maximum flow, for the tests: PyMaxflow is not in the repo's environment."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import breadth_first_order, maximum_flow

    p = ff.graph(cost, step, smooth)
    n = int(np.prod(p["shape"]))
    scale, big = 1000.0, 10**8
    frm, to, cap = (
        [np.full(p["source"].size, n), p["sink"]],
        [p["source"], np.full(p["sink"].size, n + 1)],
        [],
    )
    cap = [np.full(p["source"].size, big), np.full(p["sink"].size, big)]
    for a, b, c, back in p["arcs"]:
        for u, v, w in ((a, b, c), (b, a, back)):
            keep = w > 0
            frm.append(u[keep])
            to.append(v[keep])
            cap.append(
                np.where(w[keep] >= p["inf"], big, np.round(w[keep] * scale)).astype(
                    np.int64
                )
            )
    m = coo_matrix((np.concatenate(cap), (np.concatenate(frm), np.concatenate(to))), shape=(n + 2, n + 2)).tocsr().astype(np.int32)  # fmt: skip
    flow = maximum_flow(m, n, n + 1).flow
    left = m - flow
    left.data = np.maximum(left.data, 0)
    left.eliminate_zeros()
    reaches_sink = breadth_first_order(left.T.tocsr(), n + 1, return_predecessors=False)
    source_side = np.ones(n + 2, bool)
    source_side[reaches_sink] = False
    return source_side[:n].reshape(p["shape"]).sum(-1) - 1


@pytest.mark.parametrize("seed", range(6))
def test_the_cut_is_the_best_of_every_surface_allowed(seed):
    rng = np.random.default_rng(seed)
    cost, step, smooth = np.round(rng.uniform(0, 4, (2, 3, 4)), 2), 1 + seed % 2, 0.3
    every = (np.array(k).reshape(2, 3) for k in itertools.product(range(4), repeat=6))
    best = min(total(cost, k, smooth) for k in every if allowed(k, step))
    k = cut_by_scipy(cost, step, smooth)
    assert allowed(k, step) and total(cost, k, smooth) == pytest.approx(best, abs=1e-6)


def test_pymaxflow_gives_the_same_surface():
    pytest.importorskip("maxflow")
    cost = np.round(np.random.default_rng(3).uniform(0, 4, (5, 6, 9)), 2)
    assert np.array_equal(ff.surface(cost, 2, 0.3), cut_by_scipy(cost, 2, 0.3))


def test_a_cheap_far_sheet_does_not_tear_the_surface():
    """One node's own best height is 6 away: without the limits it jumps there, with them it stays with its neighbours."""
    cost = np.full((3, 3, 9), 2.0)
    cost[..., 1] = 0.0
    cost[1, 1] = 2.0
    cost[1, 1, 7] = 0.0
    k = cut_by_scipy(cost, ff.STEP_MAX, 1.0)
    assert (k == 1).all() and cost.argmin(-1)[1, 1] == 7


@pytest.mark.parametrize("inner", [True, False])
def test_the_edge_is_the_face_asked_for(inner):
    found = (
        ff.edges(slab(-3, 9), 92, 100)
        if inner
        else ff.edges(slab(-3, 9)[::-1], 92, 100)[::-1]
    )
    assert ff.DEPTHS[found].tolist() == ([-3] if inner else [8])


def test_an_edge_needs_air_before_it():
    p = slab(0, 9)
    p[MID - 2] = 95.0  # not air (92 or more), though below papyrus
    assert not ff.edges(p, 92, 100).any()
    p[MID - 2] = 91.0
    assert ff.edges(p, 92, 100).sum() == 1


def test_distances_are_to_the_nearest_mark_both_ways_and_capped():
    marks = np.zeros(30, bool)
    marks[[5, 9]] = True
    assert ff.distance_to(marks).tolist() == [
        min(abs(i - 5), abs(i - 9), ff.FAR) for i in range(30)
    ]


@pytest.mark.parametrize("start", [0, 8, -8])
def test_the_cheapest_height_is_the_edge_wherever_the_start_is(start):
    cost, dist = ff.costs(slab(-3, 9)[None, None], 92, 100, True, start)
    assert ff.HEIGHTS[cost[0, 0].argmin()] + start == -3
    assert dist[0, 0].min() == 0


def test_an_edge_out_of_reach_leaves_the_winding_where_it_is():
    cost, _ = ff.costs(slab(20, 25)[None, None], 92, 100)
    assert ff.HEIGHTS[cost[0, 0].argmin()] == 0


def profiles_of(edge: np.ndarray, ok: np.ndarray) -> dict:
    """A flat winding in the plane x = 100 with papyrus starting `edge` voxels outward at each node."""
    r, c = np.indices(edge.shape)
    xyz = np.stack([np.full(edge.shape, 100.0), 8.0 * c, 8.0 * r], -1).astype(
        np.float32
    )
    normal = np.zeros_like(xyz)
    normal[..., 0] = 1.0
    prof = np.stack([[slab(e, e + 6) for e in row] for row in edge])
    return {
        "xyz": xyz,
        "normal": normal,
        "ok": ok,
        "prof": np.where(ok[..., None], prof, np.nan).astype(np.float16),
    }


def test_the_surface_lands_on_a_sloping_edge_and_crosses_a_gap(monkeypatch):
    monkeypatch.setattr(
        ff, "surface", lambda c: cut_by_scipy(c, ff.STEP_MAX, ff.SMOOTH)
    )
    edge = np.tile(np.array([-2, -1, 0, 1, 2, 3]), (4, 1))
    ok = np.ones(edge.shape, bool)
    ok[1, 2] = False
    s = ff.follow(profiles_of(edge, ok), 92, 100)
    assert np.array_equal(s["height"][ok], edge[ok])
    assert np.allclose(s["xyz"][ok][:, 0], 100 + edge[ok]) and np.allclose(s["xyz"][ok][:, 1], (8.0 * np.indices(edge.shape)[1])[ok])  # fmt: skip
    r = s["report"]
    assert (
        r["nodes"] == ok.sum()
        and r["on_an_edge"] == 1.0
        and r["largest_step"] <= ff.STEP_MAX
    )


def test_the_split_between_air_and_papyrus_is_found_and_follows_the_scan(tmp_path):
    rng = np.random.default_rng(0)
    for name, shift in (("a", 0), ("b", 25)):
        v = (
            np.concatenate([rng.normal(55, 10, 40000), rng.normal(130, 12, 60000)])
            + shift
        )
        prof = (
            np.clip(v, 0, 255)[: (len(v) // N) * N].reshape(-1, 1, N).astype(np.float16)
        )
        np.savez(tmp_path / f"{name}.npz", prof=prof, ok=np.ones(prof.shape[:2], bool))
    cuts = {
        n: ff.cuts_cmd(type("A", (), {"profiles": [tmp_path / f"{n}.npz"]}))
        for n in "ab"
    }
    assert (
        80 <= cuts["a"]["air"] <= 105
        and cuts["a"]["papyrus"] - cuts["a"]["air"] == ff.PAPYRUS - ff.AIR == 8
    )
    assert abs(cuts["b"]["air"] - cuts["a"]["air"] - 25) <= 1


class Folder:
    """A CT whose brightness is a plane in x, y and z, so every sample's value is known."""

    def block(self, points):
        lo = np.floor(points.reshape(-1, 3).min(0)).astype(int)[::-1] - 1
        hi = np.ceil(points.reshape(-1, 3).max(0)).astype(int)[::-1] + 2
        z, y, x = np.meshgrid(
            *(np.arange(a, b) for a, b in zip(lo, hi, strict=True)), indexing="ij"
        )
        return (x + 2 * y - z).astype(np.float32), lo


def test_a_profile_samples_the_ct_along_the_normal():
    g = np.array([[60.0, 40.0, 30.0], [70.5, 41.0, 31.0]])
    n = np.array([[0.6, 0.8, 0.0], [0.0, 0.6, 0.8]])
    p = g[:, None] + ff.DEPTHS[None, :, None] * n[:, None]
    want = (
        p[..., 0] + 2 * p[..., 1] - p[..., 2]
    )  # the in-plane mean of a plane is its centre
    assert np.allclose(ff.profiles(g, n, Folder()), want, atol=1e-3)


def test_only_the_chunks_a_line_touches_are_read(tmp_path):
    ct = ff.CT("http://nowhere.invalid", (512, 512, 512), tmp_path)
    keys = ct.keys(np.array([[10.0, 10.0, 127.5], [300.0, 10.0, 127.5]]))
    assert keys == [(0, 0, 0), (0, 0, 2), (1, 0, 0), (1, 0, 2)]
    for k in keys:
        (tmp_path / ".".join(map(str, k))).write_bytes(bytes([sum(k) + 1]) * 128**3)
    vol, lo = ct.block(np.array([[10.0, 10.0, 127.5], [300.0, 10.0, 127.5]]))
    assert (
        ct.chunks.fetched == 0
        and lo.tolist() == [0, 0, 0]
        and vol.shape == (256, 128, 384)
    )
    assert (
        vol[0, 0, 0] == 1 and vol[200, 5, 300] == 4 and vol[0, 0, 200] == 0
    )  # the untouched chunk stays zero


def cylinder(radius: float = 200.0, clockwise: bool = False):
    a = np.arange(0, 1.2, 0.1) * (-1 if clockwise else 1)
    z = np.arange(0, 200, 20.0)
    xyz = np.stack([np.stack([300 + radius * np.cos(t), 300 + radius * np.sin(t), np.full_like(t, h)], -1) for h, t in ((h, a) for h in z)])  # fmt: skip
    return xyz + [0, 0, 1000.0], np.array([[900.0, 300, 300], [1300.0, 300, 300]])


@pytest.mark.parametrize("clockwise", [False, True])
def test_normals_point_away_from_the_axis_whichever_way_the_winding_runs(clockwise):
    xyz, axis = cylinder(clockwise=clockwise)
    valid = np.ones(xyz.shape[:2], bool)
    g, n, ok = ff.refine(xyz, valid, axis)
    out = (g[..., :2] - 300) / np.linalg.norm(g[..., :2] - 300, axis=-1, keepdims=True)
    assert ok.sum() > 0.8 * ok.size and ((n[..., :2] * out).sum(-1)[ok] > 0.99).all()
    steps = np.linalg.norm(np.diff(g, axis=1), axis=-1)
    assert 3.5 < np.median(steps) < 4.5


def test_the_export_is_smoothed_and_drops_nodes_beside_a_hole(tmp_path):
    r, c = np.indices((9, 11))
    xyz = np.stack([50.0 + c, 60.0 + r, 70.0 + r + c], -1).astype(float)
    ok = np.ones(r.shape, bool)
    ok[4, 5] = False
    np.savez(tmp_path / "s.npz", xyz=xyz, ok=ok, height=np.zeros(r.shape))
    assert ff.main(["export", str(tmp_path / "w035"), str(tmp_path / "s.npz")]) == 0
    sys.path.insert(0, str(ROOT / "repro/first_letters/pherc343/mesh_step"))
    import mesh_step_analysis as analysis

    x, valid = analysis.load_tifxyz(tmp_path / "w035")
    assert not valid[3:6, 4:7].any() and valid[1:3, 1:10].all()
    assert np.allclose(
        x[2, 3], xyz[2, 3], atol=1e-4
    )  # the mean of a plane is its centre
    meta = json.loads((tmp_path / "w035/meta.json").read_text())
    assert meta["scale"] == [0.125, 0.125] and meta["uuid"] == "w035"
    assert (
        ff.main(["export", str(tmp_path / "w035"), str(tmp_path / "s.npz")]) == 2
    )  # a step is run once


@pytest.mark.parametrize("away", [3.0, -2.0])
def test_the_offset_is_outward_positive_and_ignores_another_sheet(away):
    r, c = np.indices((12, 12))
    xyz = np.stack([np.full(r.shape, 100.0), 8.0 * c, 8.0 * r], -1).reshape(-1, 3)
    normal = np.tile([1.0, 0, 0], (len(xyz), 1))
    rr, cc = np.indices((24, 24))
    sheet = np.stack(
        [np.where(cc < 12, 100.0 + away, 111.0), 4.0 * cc, 4.0 * rr], -1
    ).reshape(-1, 3)
    d = ff.outward_to(xyz, normal, sheet)
    assert np.allclose(d[np.isfinite(d)], away)
    assert (
        np.isfinite(d.reshape(12, 12)[:, :6]).all()
        and not np.isfinite(d.reshape(12, 12)[:, 7:]).any()
    )
