"""Finding 162's scorer: Studio's planes, the window it reads, and the comparison, on made-up pages."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
OURS = ("studio_1447", "compare_labelled", "compare_tuned")


@pytest.fixture(scope="module")
def studio():
    before = {n: sys.modules.pop(n, None) for n in OURS}
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import studio_1447

        yield studio_1447
    finally:
        sys.path.pop(0)
        for n, m in before.items():
            sys.modules.pop(n, None)
            if m is not None:
                sys.modules[n] = m


def test_the_planes_are_those_of_finding_124_in_either_order(studio):
    down = studio.planes_of(33, "down")
    assert down == list(range(41, 25, -1))  # studio_e2e.LAYERS
    assert [33 - k for k in down] == [k - 33 for k in studio.planes_of(33, "up")]
    assert min(studio.planes_of(15, "up") + studio.planes_of(15, "down")) >= 0
    assert max(studio.planes_of(15, "up") + studio.planes_of(15, "down")) <= 30


def test_the_window_keeps_every_label_on_studio_s_grid(studio):
    mask = np.zeros((1500, 2100), bool)
    mask[700:820, 1000:1301] = True
    mask[1450, 1200] = True
    rows, cols = studio.window(mask)
    assert mask[rows, cols].sum() == mask.sum()
    assert rows.start % 64 == cols.start % 64 == 0
    assert 700 - rows.start >= 192 and 1000 - cols.start >= 192 and cols.stop - 1300 > 192  # fmt: skip
    assert rows.stop == 1500


@pytest.fixture
def pages(studio, monkeypatch, tmp_path):
    """Two pages where V5 is the sharper reader, Studio reads "down" only, and the new volume helps neither."""
    rng = np.random.default_rng(0)
    data, maps = tmp_path / "data", tmp_path / "maps"
    maps.mkdir()
    (data / "p1447/maps/v5").mkdir(parents=True)
    labels = {}
    for w in studio.WINDINGS:
        ink = np.kron(rng.random((40, 60)) < 0.3, np.ones((32, 32), bool))
        mask = np.zeros(ink.shape, bool)
        mask[200:1200, 200:1800] = True
        labels[w] = (ink, mask)
        for arm in studio.ARMS:
            (data / "p1447/layers" / arm).mkdir(parents=True, exist_ok=True)
            np.save(data / "p1447/layers" / arm / f"{w}.npy", np.full((31, *ink.shape), 90, np.uint8))  # fmt: skip
            np.save(data / f"p1447/maps/v5/{arm}_{w}.npy", (ink + rng.normal(0, 0.6, ink.shape)).astype(np.float32))  # fmt: skip
            part = studio.window(mask)
            for order, signal in (("up", 0.0), ("down", 1.0)):
                np.save(maps / f"{arm}_{w}_{order}.npy", (signal * ink + rng.normal(0, 1.2, ink.shape)).astype(np.float32)[part])  # fmt: skip
    monkeypatch.setattr(studio, "labels_of", lambda _, w: labels[w])
    monkeypatch.setattr(sys.modules["compare_tuned"], "DRAWS", 300)
    return data, maps


def test_the_better_reader_wins_and_the_order_that_reads_is_used(studio, pages):
    got = studio.score(*pages)
    assert got["layer_order"]["used"] == "down"
    assert abs(got["layer_order"]["auc"]["up"]["new"]["w058"] - 0.5) < 0.02
    main = got["as_registered"]
    assert main["v5_less_studio_on_new"]["verdict"] == "FIRST_READS_BETTER"
    assert main["v5_less_studio_on_old"]["verdict"] == "FIRST_READS_BETTER"
    assert main["studio_new_less_old"]["verdict"] == "ABOUT_THE_SAME"
    assert got["mean_of_both_less_v5_on_new"]["change"] > 0
    assert set(got["both_maps_blurred"]) == {"sigma_4", "sigma_8"}


def test_a_map_of_another_window_is_refused(studio, pages):
    data, maps = pages
    np.save(maps / "new_w060_up.npy", np.zeros((8, 8), np.float32))
    with pytest.raises(SystemExit, match="not a map of this window"):
        studio.score(data, maps)
