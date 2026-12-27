"""The finer map goes where the papyrus it was read on is (villa issue #2243), and what is measured has the right sign."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "repro" / "new_reconstruction"))
place = pytest.importorskip("place_label")
cv2 = pytest.importorskip("cv2")

K = 3.9


def sheet(r, c):
    """A sheet in the coarse scan, by node, bent unevenly as papyrus is: a true cylinder would hide the displacement."""
    away = 300 + 25 * np.sin(r / 7 + c / 9) + 15 * np.sin(c / 4)
    return np.stack([200 + 20 * r, 500 + away * np.sin(c / 15), 900 + away * np.cos(c / 15)], -1)  # fmt: skip


def meshes(b, k=K, rows=40, cols=36):
    """The coarse mesh, and a finer one whose node j is at (j - b) / k of it, in another scan's coordinates."""
    r, c = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    fr, fc = np.meshgrid((np.arange(round(rows * k)) - b) / k, (np.arange(round(cols * k)) - b) / k, indexing="ij")  # fmt: skip
    turn = np.array([[0.0, k, 0], [-k, 0, 0], [0, 0, k]])
    return sheet(r, c).astype(float), sheet(fr, fc) @ turn + 9000


@pytest.mark.parametrize("b", [(K - 1) / 2, 0.0])
def test_the_regrid_is_solved_from_the_two_meshes(b):
    got = place.fit(*meshes(b))
    assert got["k"] == pytest.approx([K, K], abs=2e-3)
    assert got["b"] == pytest.approx([b, b], abs=0.03)
    assert got["displaced_pixels"] == pytest.approx([20 * b / K] * 2, abs=0.15)
    assert got["miss_voxels"]["median"] < 0.3
    ratio = got["miss_voxels"]["median_if_not_displaced"] / got["miss_voxels"]["median"]
    assert (ratio > 50) == (b > 0) and (ratio < 2) == (b == 0)


def test_without_a_displacement_it_is_the_plain_resize():
    fine = np.random.default_rng(0).integers(1, 255, (780, 390), dtype=np.uint8)
    ink, there = place.carried(fine, (200, 100), {"k": [K, K], "b": [0.0, 0.0]})
    want = cv2.resize(fine.astype(np.float32), (100, 200), interpolation=cv2.INTER_AREA)
    assert np.abs(ink - want).max() < 0.01
    assert there.min() > 0.9999


def test_ink_lands_on_its_papyrus_and_a_plain_resize_misses_by_seven_pixels():
    canvas, b = (400, 300), (K - 1) / 2
    ink = np.zeros(canvas, np.uint8)
    ink[100:140, 200:220] = 200
    # the finer rendering: its pixel P shows the papyrus of coarse position (P + 0.5 - 20 b) / k
    at = [np.floor((np.arange(round(n * K)) + 0.5 - 20 * b) / K).astype(int) for n in canvas]  # fmt: skip
    inside = [(a >= 0) & (a < n) for a, n in zip(at, canvas, strict=True)]
    fine = np.where(inside[0][:, None] & inside[1][None], ink[np.ix_(*(np.clip(a, 0, n - 1) for a, n in zip(at, canvas, strict=True)))] + 1, 0).astype(np.uint8)  # fmt: skip
    placed, there = place.carried(fine, canvas, {"k": [K, K], "b": [b, b]})
    plain = cv2.resize(fine.astype(np.float32), canvas[::-1], interpolation=cv2.INTER_AREA)  # fmt: skip

    def middle(m):
        m = np.maximum(m - 1, 0)  # every covered pixel is at least 1
        r, c = np.indices(canvas)
        return (r * m).sum() / m.sum() - 119.5, (c * m).sum() / m.sum() - 209.5

    assert np.abs(middle(placed)).max() < 0.2
    assert middle(plain) == pytest.approx((20 * b / K,) * 2, abs=0.3)
    # the canvas ends before the last papyrus does: those pixels are not covered, so they are no label
    assert there[:380, :280].min() > 0.99 and there[-3:].max() == 0


def test_the_sign_of_what_is_left_over():
    still = place.flat(cv2.GaussianBlur(np.random.default_rng(1).normal(size=(200, 220)).astype(np.float32), (0, 0), 3))  # fmt: skip
    lies_too_low = np.roll(still, (5, -3), (0, 1))
    go, likeness = place.slip(still, lies_too_low)
    assert go == pytest.approx([-5, 3], abs=0.1) and likeness > 0.99


def test_windows_are_apart_and_on_usable_papyrus():
    use = np.zeros((600, 400), bool)
    use[:300] = True
    got = place.spread(use, 4)
    assert len(got) > 2 and all(r + 0.8 * 512 <= 1200 + 1 for r, _ in got)
    assert min(max(abs(a[0] - b[0]), abs(a[1] - b[1])) for i, a in enumerate(got) for b in got[:i]) >= 256  # fmt: skip
    assert place.spread(use[:100], 4) == []


def test_the_scan_is_read_from_the_map_s_name():
    name = "PHerc0139-20260317000000-2.399um-0.22m-78keV-volume-20260102150214-20260417190342-new_canon_autoresearch_recipe-tile256-stride128.tif"
    assert place.scan_of(name) == ("20260102150214", "2.399")
    assert place.rendering(name) == "2.399um-0.22m-78keV-volume-20260102150214.zarr"


@pytest.fixture
def compare(monkeypatch):
    """Finding 158's compare.py: another study's module of that name may be loaded already, and is put back."""
    path = Path(place.__file__).with_name("compare.py")
    spec = importlib.util.spec_from_file_location("compare", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "compare", module)
    spec.loader.exec_module(module)
    return module


def test_the_corrected_folder_differs_only_in_its_labels(
    tmp_path, monkeypatch, compare
):
    data, ink = (
        tmp_path / "data",
        np.arange(80 * 60, dtype=np.uint32).reshape(80, 60) % 251,
    )
    for name in (*place.KEPT, "labels_placed"):
        (data / name).mkdir(parents=True)
    use = np.ones((20, 15), bool)
    use[0] = False
    np.savez(data / "labels_placed" / "s.npz", ink=ink.astype(np.uint8), use=use)
    fine = Path("PHerc-s-2.401um-0.22m-78keV-volume-20260102150214-20260417190342-x-tile256.tif")  # fmt: skip
    monkeypatch.setattr(place, "every", lambda _: [{"scroll": "PHerc0009B", "segment": "s", "name": "s", "map_name": fine.name}])  # fmt: skip
    monkeypatch.setattr(compare, "published", lambda _: {"fine": fine, "ink9um": fine})
    assert place.root(data, tmp_path / "root") == {"root": "root", "labels": 1, "cells": 1}  # fmt: skip
    value, there = compare.fine_cells(fine, (80, 60), tmp_path / "root" / "cells" / "s.npz")  # fmt: skip
    assert (there == use).all() and value[3, 2] == pytest.approx(ink[12:16, 8:12].mean())  # fmt: skip
    assert (tmp_path / "root" / "layers").resolve() == data / "layers"
    assert (tmp_path / "root" / "labels").resolve() == data / "labels_placed"


def test_cells_are_on_the_surface_as_every_pixel_says():
    from types import SimpleNamespace

    from surface import Surface

    rng = np.random.default_rng(3)
    nodes = np.stack([*np.meshgrid(np.arange(14) * 20.0, np.arange(11) * 20.0, indexing="ij"), rng.random((14, 11)) * 5], -1) + 50  # fmt: skip
    nodes[rng.random((14, 11)) < 0.12] = 0
    s = Surface(nodes)
    h, w = s.canvas[0] // 4, s.canvas[1] // 4
    at, _, ok = s.points(0, 0, h * 4, w * 4)
    z, on = place.on_surface(s)
    whole = ok.reshape(h, 4, w, 4).all((1, 3))
    assert (on == whole).all() and 0.2 < on.mean() < 0.95
    assert (z == at[2::4, 2::4, 0].astype(np.float32)).all()
    with pytest.raises(SystemExit):
        place.on_surface(SimpleNamespace(step=10))
