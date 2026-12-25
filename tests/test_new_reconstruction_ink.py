"""Finding 158's tools: reading the new CT volumes, drawing a surface from them, aligning them, and the score."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import numpy as np
import pytest
from scipy import ndimage

HERE = Path(__file__).resolve().parents[1] / "repro" / "new_reconstruction"


@pytest.fixture(scope="module")
def tools():
    """The modules import each other by bare name, as they do when run as scripts."""
    names = ("ct_store", "surface", "align", "compare", "render")
    before, path = {n: sys.modules.get(n) for n in names}, list(sys.path)
    sys.path.insert(0, str(HERE))
    loaded = {}
    try:
        for n in names:
            spec = importlib.util.spec_from_file_location(n, HERE / f"{n}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[n] = module
            spec.loader.exec_module(module)
            loaded[n] = module
        yield types.SimpleNamespace(**loaded)
    finally:
        sys.path[:] = path
        for n, m in before.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m


def texture(shape, seed=0, sigma=1.5):
    v = ndimage.gaussian_filter(np.random.default_rng(seed).normal(size=shape), sigma)
    return np.clip(128 + 40 * v / v.std(), 1, 255)


def raw_store(array, chunk):
    """What the server would give for a raw Zarr v2 level."""
    meta = {"zarr_format": 2, "shape": list(array.shape), "chunks": [chunk] * 3, "dtype": "|u1", "compressor": None,
            "filters": None, "order": "C", "fill_value": 0}  # fmt: skip
    files = {".zarray": json.dumps(meta).encode()}
    pad = np.pad(array, [(0, -n % chunk) for n in array.shape])
    for i, j, k in np.ndindex(*(n // chunk for n in pad.shape)):
        part = pad[i * chunk : (i + 1) * chunk, j * chunk : (j + 1) * chunk, k * chunk : (k + 1) * chunk]  # fmt: skip
        if part.any():
            files[f"{i}/{j}/{k}"] = part.tobytes()
    return files


def serve(monkeypatch, tools, files):
    asked = []

    def fetch(url, span=None, timeout=120):
        name = url.split("/0/", 1)[1]
        asked.append((name, span))
        body = files.get(name)
        if body is None or span is None:
            return body
        a, b = span.split("-")
        return body[-int(b) :] if a == "" else body[int(a) : int(b) + 1]

    monkeypatch.setattr(tools.ct_store, "fetch", fetch)
    return asked


@pytest.mark.parametrize("keep", [True, False])
def test_a_box_of_a_raw_volume(tools, monkeypatch, tmp_path, keep):
    array = np.random.default_rng(1).integers(0, 255, (20, 24, 17)).astype(np.uint8)
    array[8:16, 8:16, 8:16] = 0  # a chunk the store leaves out
    asked = serve(monkeypatch, tools, raw_store(array, 8))
    volume = tools.ct_store.Volume("http://x", 0, tmp_path, keep=keep)
    assert volume.shape == array.shape and not volume.sharded
    assert np.array_equal(volume.block((3, 2, 5), (14, 20, 9)), array[3:17, 2:22, 5:14])
    out = volume.block((-2, 18, 10), (6, 10, 12))
    want = np.zeros((6, 10, 12), np.uint8)
    want[2:, :6, :7] = array[0:4, 18:24, 10:17]
    assert np.array_equal(out, want)
    count = len(asked)
    volume.block((3, 2, 5), (14, 20, 9))
    assert len(asked) == count  # read again from disk or memory, not from the network
    assert (tmp_path / "1_1_1").exists() is keep
    one = volume.block((0, 0, 0), (16, 16, 16), only={(0, 1, 0)})
    assert np.array_equal(one[:8, 8:, :8], array[:8, 8:16, :8]) and one[8:].sum() == 0


def test_a_box_of_a_sharded_volume(tools, monkeypatch, tmp_path):
    array = np.random.default_rng(2).integers(1, 255, (16, 16, 16)).astype(np.uint8)
    body, index = b"", np.full((2, 2, 2, 2), np.iinfo(np.uint64).max, "<u8")
    for i, j, k in np.ndindex(2, 2, 2):
        if (i, j, k) == (1, 0, 1):
            continue
        part = array[i * 8 : i * 8 + 8, j * 8 : j * 8 + 8, k * 8 : k * 8 + 8].tobytes()
        index[i, j, k] = len(body), len(part)
        body += part
    array[8:, :8, 8:] = 0
    codec = {"name": "sharding_indexed", "configuration": {"chunk_shape": [8, 8, 8],
             "codecs": [{"name": "bytes"}, {"name": "vc-delta3d", "configuration": {"quant": 1}}]}}  # fmt: skip
    meta = {"shape": [16, 16, 16], "data_type": "uint8", "fill_value": 0, "codecs": [codec],
            "chunk_grid": {"configuration": {"chunk_shape": [16, 16, 16]}}}  # fmt: skip
    tail = index.tobytes()
    files = {"zarr.json": json.dumps(meta).encode(), "c/0/0/0": body + tail + (7).to_bytes(4, "little")}  # fmt: skip
    serve(monkeypatch, tools, files)
    monkeypatch.setitem(sys.modules, "google_crc32c", types.SimpleNamespace(value=lambda b: 7))  # fmt: skip
    monkeypatch.setitem(sys.modules, "vc_delta3d", types.SimpleNamespace(decompress=lambda b, n: b))  # fmt: skip
    volume = tools.ct_store.Volume("http://x", 0, tmp_path / "a")
    assert np.array_equal(volume.block((0, 0, 0), (16, 16, 16)), array)
    monkeypatch.setitem(sys.modules, "google_crc32c", types.SimpleNamespace(value=lambda b: 8))  # fmt: skip
    with pytest.raises(OSError, match="bad shard index"):
        tools.ct_store.Volume("http://x", 0, tmp_path / "b").block((0, 0, 0), (4, 4, 4))
    codec["configuration"]["codecs"][1]["configuration"]["quant"] = 2
    files["zarr.json"] = json.dumps(meta).encode()
    with pytest.raises(SystemExit, match="lossless"):
        tools.ct_store.Volume("http://x", 0, tmp_path / "c")


class InMemory:
    chunk = 32

    def __init__(self, array):
        self.array = array

    def block(self, start, size, only=None):
        out = np.zeros(size, np.uint8)
        a = [max(s, 0) for s in start]
        b = [min(s + n, m) for s, n, m in zip(start, size, self.array.shape, strict=True)]  # fmt: skip
        out[tuple(slice(p - s, q - s) for p, q, s in zip(a, b, start, strict=True))] = self.array[tuple(map(slice, a, b))]  # fmt: skip
        return out


def flat_surface(tools, folder, rows=14, cols=13, z0=30.0, y0=40.0, x0=30.0, step=20.0):
    """A plane y = y0 with rows along z and columns along x: the normal is along y."""
    import tifffile

    z, x = np.meshgrid(z0 + step * np.arange(rows), x0 + step * np.arange(cols), indexing="ij")  # fmt: skip
    folder.mkdir(parents=True, exist_ok=True)
    for name, v in (("z", z), ("y", np.full_like(z, y0)), ("x", x)):
        tifffile.imwrite(folder / f"{name}.tif", v.astype(np.float32))
    return tools.surface.Surface(folder)


def test_layers_of_a_plane(tools, tmp_path):
    z, y, x = np.meshgrid(*(np.arange(n) for n in (320, 90, 320)), indexing="ij")
    ramp = InMemory((y * 2 + (z % 3)).astype(np.uint8))
    s = flat_surface(tools, tmp_path / "a")
    assert s.canvas == (280, 260)
    got = s.layers(ramp, 64, 64, 32, 32)
    sign = np.sign(s.normals[5, 5, 1])
    assert abs(s.normals[5, 5, 1]) == 1
    assert got.shape == (31, 32, 32)
    for k in (0, 15, 30):
        low = 2 * (40 + sign * (k - 15))
        assert got[k].min() >= low and got[k].max() <= low + 2
    moved = s.layers(ramp, 64, 64, 32, 32, shift=3.0)
    assert np.array_equal(moved[:-3], got[3:])
    mapped = s.layers(ramp, 64, 64, 32, 32, mapping=lambda p: p + np.array([0, 5.0, 0]))
    assert np.array_equal(mapped, (got + 10).astype(np.uint8))


def test_the_border_and_missing_nodes_are_blank(tools, tmp_path):
    s = flat_surface(tools, tmp_path / "a")
    _, _, ok = s.points(0, 0, 280, 260)
    assert not ok[:10].any() and not ok[:, :10].any() and ok[30:240, 30:220].all()
    s.valid[6, 6] = False
    s.normals = tools.surface.node_normals(s.nodes, s.valid)
    _, _, ok = s.points(0, 0, 280, 260)
    assert not ok[101:139, 101:139].any() and ok[60:80, 60:80].all()


def test_the_normal_is_the_nearest_nodes(tools, tmp_path):
    s = flat_surface(tools, tmp_path / "a")
    s.normals[5, 5] = [0, 0, 1.0]
    _, normal, _ = s.points(80, 80, 40, 40)
    assert (normal[15, 15] == [0, 0, 1.0]).all() and abs(normal[5, 5, 1]) == 1


@pytest.mark.parametrize("d", [(0, 0, 0), (0.5, -0.3, 0.2), (1.7, -3.2, 4.4)])
def test_displacement_is_recovered(tools, d):
    big = texture((60, 170, 170))
    g = np.meshgrid(np.arange(31) + 14.0, np.arange(128) + 20.0, np.arange(128) + 20.0, indexing="ij")  # fmt: skip
    a = ndimage.map_coordinates(big, g, order=3)
    b = ndimage.map_coordinates(big, [q - v for q, v in zip(g, d, strict=True)], order=3)  # fmt: skip
    got, peak = tools.align.displacement(a, b)
    assert np.allclose(got, d, atol=0.15)
    assert peak > tools.align.PEAK
    _, other = tools.align.displacement(a, texture(a.shape, seed=9))
    assert other < tools.align.PEAK


def test_a_measured_shift_corrects_the_mapping(tools, tmp_path, monkeypatch):
    """The sign, end to end: the new volume is the old one moved by d, and the measured shift is d."""
    monkeypatch.setattr(tools.align, "TILE", 64)
    old, d = texture((320, 90, 320)), np.array([2.0, -1.0, 3.0])
    new = InMemory(ndimage.shift(old, d, order=1).astype(np.uint8))
    s = flat_surface(tools, tmp_path / "a")
    assert (1, 1) in tools.align.places(s, 50, np.random.default_rng(0))
    layers = s.layers(InMemory(old.astype(np.uint8)), 64, 64, 64, 64)
    row = tools.align.measure(s, (1, 1), layers, new, tools.align.mapping_of(np.zeros((20, 3))))  # fmt: skip
    assert np.allclose(row["zyx"], d, atol=0.25)
    corrected = tools.align.measure(s, (1, 1), layers, new, lambda p: p + d)
    assert np.allclose(corrected["zyx"], 0, atol=0.1)
    assert corrected["r_in_place"] > 0.98 > row["r_in_place"]


def test_the_fit_finds_a_smooth_mapping_and_forgives_wrong_places(tools):
    rng = np.random.default_rng(3)
    p = rng.uniform(1000, 7000, (300, 3))
    k = rng.normal(size=(20, 3)) * 0.8
    want = tools.align.terms(p) @ k
    bad = want.copy()
    bad[:12] += 5
    got = tools.align.fit(p, bad)
    assert np.abs(tools.align.terms(p[12:]) @ got - want[12:]).max() < 0.25
    assert tools.align.terms(p).shape == (300, 20)
    assert np.allclose(tools.align.mapping_of(np.zeros((20, 3)))(p), p)


def test_the_published_maps_are_told_apart(tools, tmp_path):
    head = "PHerc0009B-20250510172639-"
    fine = (
        head
        + "2.401um-0.3m-77keV-volume-20250820154339-20260417190342-new_canon_autoresearch_recipe-tile256-stride128.tif"
    )
    ink = (
        head
        + "8.64um-1.2m-116keV-volume-20250521125136-20260814010243-ink9um-hybrid3d2d-s43-20k-tile128-stride64.tif"
    )
    v3 = (
        head
        + "8.64um-1.2m-116keV-volume-20250521125136-20261019111505-reader-v3-tile384-stride192.tif"
    )
    v4 = (
        head
        + "8.64um-1.2m-116keV-volume-20250521125136-20261128161652-reader-v4-tile384-stride192.tif"
    )
    for name in (fine, ink, v3, v4):
        (tmp_path / name).touch()
    got = {k: p.name for k, p in tools.compare.published(tmp_path).items()}
    assert got == {"fine": fine, "ink9um": ink, "reader_v3": v3}


def test_r_from_sums_is_pearson(tools):
    rng = np.random.default_rng(4)
    a = rng.normal(size=1000)
    b = 0.4 * a + rng.normal(size=1000)
    cube = rng.integers(0, 7, 1000) * 5
    cubes = np.unique(cube)
    s = tools.compare.by_cube(tools.compare.sums(a, b), cube, cubes)
    assert s.shape == (7, 6)
    assert np.isclose(tools.compare.r_from(s.sum(0)), np.corrcoef(a, b)[0, 1])


def test_the_interval_draws_a_shared_cube_for_every_surface(tools):
    rng = np.random.default_rng(5)
    cube = np.repeat(np.arange(60), 50)
    a = rng.normal(size=3000)
    pair = []
    for k in (0.3, 0.8):
        b = k * a + rng.normal(size=3000)
        pair.append(tools.compare.by_cube(tools.compare.sums(a, b), cube, np.arange(60)))  # fmt: skip
    once = tools.compare.interval([tuple(pair)], draws=400)
    twice = tools.compare.interval([tuple(pair), tuple(pair)], draws=400)
    assert once["low"] > 0.2
    assert once == twice  # the same sheet given twice is no more evidence than once


@pytest.mark.parametrize(
    ("change", "low", "high", "want"),
    [
        (0.03, 0.01, 0.05, "NEW_READS_BETTER"),
        (0.02, 0.001, 0.04, "NEW_READS_BETTER"),
        (0.03, -0.001, 0.06, "NOT_SHOWN"),
        (-0.03, -0.05, -0.01, "NEW_READS_WORSE"),
        (0.01, 0.002, 0.018, "ABOUT_THE_SAME"),
        (-0.01, -0.019, 0.001, "ABOUT_THE_SAME"),
        (0.015, 0.002, 0.03, "NOT_SHOWN"),
    ],
)
def test_the_verdict_table(tools, change, low, high, want):
    assert tools.compare.verdict(change, {"low": low, "high": high}) == want


def test_a_drawn_group_reads_back(tools, tmp_path):
    numcodecs = pytest.importorskip("numcodecs")
    layers = np.zeros((31, 200, 140), np.uint8)
    layers[:, 10:190, 5:120] = 7
    tools.render.write_group(tmp_path / "a.zarr", (200, 140))
    assert tools.render.write_block(tmp_path / "a.zarr", 0, 0, layers) == 2
    raw = (tmp_path / "a.zarr/0/0/1/0").read_bytes()
    part = np.frombuffer(numcodecs.Blosc().decode(raw), np.uint8).reshape(31, 128, 128)
    assert np.array_equal(part[:, :72], layers[:, 128:, :128]) and part[:, 72:].sum() == 0  # fmt: skip
    assert json.loads((tmp_path / "a.zarr/0/.zarray").read_text())["shape"] == [
        31,
        200,
        140,
    ]


def test_the_chunks_touched_are_those_of_the_eight_voxels(tools):
    p = np.random.default_rng(6).uniform(-3, 70, (400, 3))
    p[:3] = [[31.5, 10, 10], [31.0, 31.9, 31.9], [64.0, 0.0, 0.0]]
    want = set()
    for q in np.floor(p).astype(int):
        for corner in np.ndindex(2, 2, 2):
            c = (q + corner) // 32
            if (c >= 0).all():
                want.add(tuple(int(v) for v in c))
    assert tools.surface.touched(p, 32) == want
