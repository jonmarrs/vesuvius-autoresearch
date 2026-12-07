import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath("."))  # repo root, so `repro.*` is importable
from repro.sota_data.qualitative import region_to_layers, write_fragment


def test_region_to_layers_centered_window():
    vol = np.arange(40 * 8 * 8).reshape(40, 8, 8).astype(np.uint8)
    out = region_to_layers(vol, n_layers=26)
    assert out.shape == (26, 8, 8)
    # centered: lo = 20 - 13 = 7
    assert np.array_equal(out[0], vol[7])


def test_region_to_layers_too_few_raises():
    with pytest.raises(ValueError, match="depth"):
        region_to_layers(np.zeros((10, 8, 8), np.uint8), n_layers=26)


@pytest.mark.parametrize(
    "seg_id",
    [
        "segX",
        pytest.param("a" * 246, id="ascii"),
        pytest.param("é" * 123, id="multibyte"),
    ],
)
def test_write_fragment_layout(tmp_path, seg_id):
    layers = (np.random.rand(26, 64, 64) * 255).astype(np.uint8)
    destination = tmp_path / seg_id
    assert Path(write_fragment(layers, str(tmp_path), seg_id)) == destination
    names = sorted(path.name for path in (destination / "layers").iterdir())
    assert names == [f"{i:02d}.tif" for i in range(17, 43)]
    assert {path.name for path in destination.iterdir()} == {
        "layers",
        "fragment.json",
        f"{seg_id}_mask.png",
    }
    assert list(tmp_path.iterdir()) == [destination]


def test_write_fragment_scales_uint16(tmp_path):
    import tifffile

    layers = (np.random.rand(26, 32, 32) * 60000).astype(np.uint16)
    out = write_fragment(layers, str(tmp_path), "segU16")
    img = tifffile.imread(os.path.join(out, "layers", "17.tif"))
    assert img.dtype == np.uint8
    assert img.max() > 50  # range-scaled, not clipped to near-black
