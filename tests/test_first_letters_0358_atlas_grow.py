"""The runner for villa's winding surface model: it reads the CT it says it reads, and saves the surface it was given."""

import importlib.util
import io
import json
import sys
import urllib.error
from pathlib import Path

import numpy as np
import pytest
import tifffile

STUDY = Path(__file__).resolve().parents[1] / "repro/first_letters/pherc0358_winner"


@pytest.fixture(scope="module")
def ag():
    spec = importlib.util.spec_from_file_location("atlas_grow", STUDY / "atlas_grow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["atlas_grow"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def bucket(ag, monkeypatch):
    """A 2 x 2 x 3 chunk volume whose voxel value depends on its place; one chunk is missing, as masked ones are."""
    z, y, x = np.indices((256, 256, 384))
    volume = ((z * 7 + y * 3 + x) % 251 + 1).astype(np.uint8)
    volume[128:, :128, 256:] = 0
    asked = []

    def get(url, timeout):
        asked.append(url)
        i, j, k = (int(v) for v in url.split("/")[-3:])
        if (i, j, k) == (1, 0, 2):
            raise urllib.error.HTTPError(url, 404, "no such key", None, None)
        box = tuple(slice(n * 128, (n + 1) * 128) for n in (i, j, k))
        return io.BytesIO(volume[box].tobytes())

    monkeypatch.setattr(ag.urllib.request, "urlopen", get)
    monkeypatch.setattr(ag.time, "sleep", lambda s: None)
    return volume, asked


def test_a_box_across_chunks_is_the_volume_s(ag, bucket, tmp_path):
    volume, asked = bucket
    ct = ag.Chunks(tmp_path / "ct", shape=volume.shape, url="mem")
    for box in ((100, 150, 60, 200, 120, 300), (0, 256, 0, 256, 0, 384), (128, 256, 0, 128, 256, 384), (5, 6, 7, 8, 9, 10)):  # fmt: skip
        s = tuple(slice(a, b) for a, b in zip(box[::2], box[1::2], strict=True))
        np.testing.assert_array_equal(ct[s], volume[s])
    assert len(asked) == len(set(asked)) == 12


def test_a_chunk_is_fetched_once_and_a_missing_one_is_remembered(ag, bucket, tmp_path):
    volume, asked = bucket
    whole = tuple(slice(0, n) for n in volume.shape)
    ag.Chunks(tmp_path / "ct", shape=volume.shape, url="mem")[whole]
    again = ag.Chunks(tmp_path / "ct", shape=volume.shape, url="mem", keep=2)
    np.testing.assert_array_equal(again[whole], volume)
    assert len(asked) == 12 and again.fetched == 0 and len(again.held) == 2
    assert (tmp_path / "ct/1.0.2").stat().st_size == 0
    assert not list((tmp_path / "ct").glob("*.part"))


def test_a_short_chunk_is_an_error_and_not_a_hole(ag, tmp_path, monkeypatch):
    monkeypatch.setattr(ag.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(b"x" * 100))  # fmt: skip
    monkeypatch.setattr(ag.time, "sleep", lambda s: None)
    ct = ag.Chunks(tmp_path / "ct", shape=(256,) * 3, url="mem")
    with pytest.raises(OSError, match="100 bytes"):
        ct[0:10, 0:10, 0:10]
    assert not list((tmp_path / "ct").iterdir())


def test_a_server_error_is_not_taken_for_a_missing_chunk(ag, tmp_path, monkeypatch):
    def fail(url, timeout):
        raise urllib.error.HTTPError(url, 503, "slow down", None, None)

    monkeypatch.setattr(ag.urllib.request, "urlopen", fail)
    monkeypatch.setattr(ag.time, "sleep", lambda s: None)
    with pytest.raises(urllib.error.HTTPError):
        ag.Chunks(tmp_path / "ct", shape=(256,) * 3, url="mem")[0:10, 0:10, 0:10]


def test_the_saved_surface_is_x_y_z_and_cropped(ag, tmp_path):
    pts = np.stack([*np.meshgrid(np.arange(20.0), np.arange(30.0), indexing="ij"), np.full((20, 30), 7.0)], -1) + 100  # fmt: skip
    valid = np.zeros((20, 30), bool)
    valid[4:9, 10:22] = True
    valid[5, 12] = False
    xyz = ag.cropped(pts, valid)
    assert xyz.shape == (5, 12, 3) and (xyz[1, 2] == -1).all()
    assert xyz[0, 0].tolist() == [107.0, 110.0, 104.0]
    ag.write_tifxyz(tmp_path / "s", xyz, 5.0, "s")
    assert tifffile.imread(tmp_path / "s/z.tif")[0, 0] == 104.0
    meta = json.loads((tmp_path / "s/meta.json").read_text())
    assert meta["scale"] == [0.2, 0.2] and meta["bbox"][0] == [107.0, 110.0, 104.0]


def test_the_pause_script_always_lets_the_loop_go_on():
    text = (STUDY / "with_loop_paused.sh").read_text()
    paused, trap, stop, run = (text.index(s) for s in ("already paused by someone else", "trap resume EXIT", 'bash "$REPO/stop.sh"', 'timeout "$LIMIT"'))  # fmt: skip
    assert paused < trap < stop < run and 'rm -f "$REPO/.loop_paused"' in text


def test_thinning_keeps_nodes_and_makes_none(ag):
    xyz = np.stack([*np.meshgrid(np.arange(17.0), np.arange(23.0), indexing="ij"), np.full((17, 23), 9.0)], -1)  # fmt: skip
    xyz[::4, ::4] = -1  # the first phase has nothing; another must be taken
    t = ag.thinned(xyz)
    ok = t[..., 2] > 0
    assert ok.all() and np.allclose(np.diff(t[..., 0], axis=0), 4) and np.allclose(np.diff(t[..., 1], axis=1), 4)  # fmt: skip


def test_a_seed_on_a_grown_surface_is_skipped_and_one_on_the_next_sheet_is_not(
    ag, tmp_path
):
    xy = np.meshgrid(np.arange(0.0, 200, 5) + 50, np.arange(0.0, 200, 5) + 50, indexing="ij")  # fmt: skip
    ag.write_tifxyz(tmp_path / "a", np.stack([*xy, np.full((40, 40), 300.0)], -1), 5.0, "a")  # fmt: skip
    assert ag.covered([100, 100, 301], tmp_path, 4) is None  # not finished: no note yet
    (tmp_path / "a.json").write_text("{}")
    (tmp_path / "nothing_grew.json").write_text("{}")
    assert ag.covered([101, 102, 302], tmp_path, 4) == "a"
    assert ag.covered([100, 100, 309], tmp_path, 4) is None
    assert ag.covered([400, 100, 300], tmp_path, 4) is None


def test_the_starts_follow_the_look_first_order_then_the_window_s_middle():
    spec = importlib.util.spec_from_file_location("atlas_seeds", STUDY / "atlas_seeds.py")  # fmt: skip
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    windows = [{"winding": "w1", "x0": 0, "rank": 29}, {"winding": "w1", "x0": 1300, "rank": 19}, {"winding": "w2", "x0": 0, "rank": 32}]  # fmt: skip

    def seed(name, w, r, c, x0):
        return {"name": name, "winding": w, "tile": [r, c], "windows_x0": x0}

    seeds = [seed("next_window", "w2", 80, 65, [0]), seed("only_29", "w1", 80, 60, [0]), seed("corner", "w1", 20, 180, [1300]),
             seed("shared", "w1", 80, 100, [0, 1300]), seed("middle", "w1", 80, 130, [1300]), seed("low", "w1", 140, 140, [1300])]  # fmt: skip
    names = [s["name"] for s in module.order(seeds, windows)]
    assert names == ["middle", "shared", "low", "corner", "only_29", "next_window"]
