"""Synthetic controls for the depth profile, independent of the stored report."""

import numpy as np
import pytest
from PIL import Image
from scipy.ndimage import uniform_filter
from sklearn.metrics import roc_auc_score

from scripts import ink_depth_profile as profile


def test_disjoint_windows_have_zero_overlap():
    result = profile.window_coverage(40, 16, [0], [0, 1])
    for role in ("training", "validation"):
        assert result[role + "_in_detector_band"]["min_slices_inside"] == 0


def test_short_volume_has_no_full_protocol_window():
    with pytest.raises(ValueError, match="depth"):
        profile.window_coverage(23, 16, [0], [1, 20])


def write_labels(root, label, mask):
    Image.fromarray(label.astype("uint8") * 255).save(root / "inklabels.png")
    Image.fromarray(mask.astype("uint8") * 255).save(root / "mask.png")


@pytest.mark.parametrize("kind", ["empty", "ink", "background"])
def test_contrast_requires_both_classes_inside_mask(tmp_path, kind):
    label = np.zeros((6, 6), bool)
    label[::2] = True
    mask = {"empty": np.zeros_like(label), "ink": label, "background": ~label}[kind]
    write_labels(tmp_path, label, mask)
    with pytest.raises(ValueError, match="ink and background"):
        profile.contrast_by_slice(
            np.zeros((2, 6, 6), np.uint8), tmp_path, np.random.default_rng(0)
        )


def test_filter_once_per_strip_preserves_sample_order_and_halo(tmp_path, monkeypatch):
    monkeypatch.setattr(profile, "STRIP", 5)
    monkeypatch.setattr(profile, "SAMPLES", 27)
    volume = np.random.default_rng(10).integers(0, 256, (3, 13, 9), dtype=np.uint8)
    label = np.indices(volume.shape[1:]).sum(0) % 2 == 0
    mask = np.ones_like(label)
    mask[:, 0] = False
    write_labels(tmp_path, label, mask)

    reads = []

    class Source:
        shape = volume.shape

        def __getitem__(self, key):
            reads.append(key[1])
            return volume[key]

    result = profile.contrast_by_slice(Source(), tmp_path, np.random.default_rng(0))
    assert reads == [slice(0, 7), slice(3, 12), slice(8, 13)]
    rng = np.random.default_rng(0)
    idx = np.concatenate(
        [
            rng.choice(np.flatnonzero(group & mask), 27, replace=False)
            for group in (label, ~label)
        ]
    )
    for row, plane in zip(result["per_slice"], volume, strict=True):
        samples = uniform_filter(plane.astype("f4"), size=5, mode="nearest").ravel()[
            idx
        ]
        assert row["auc"] == round(float(roc_auc_score(label.ravel()[idx], samples)), 4)
        assert row["mean_ink"] == round(float(samples[:27].mean()), 2)
        assert row["mean_background"] == round(float(samples[27:].mean()), 2)


@pytest.mark.parametrize("dtype", ["<u2", ">u2"])
def test_mapping_uses_the_same_byte_scale_on_both_sides(tmp_path, dtype):
    folder = tmp_path / "surface_volume"
    folder.mkdir()
    layer = np.full((6, 6), 60000, np.uint16)
    Image.fromarray(layer).save(folder / "16.tif")
    volume = np.stack([np.full_like(layer, 234), layer]).astype(dtype)
    (row,) = profile.layer_mapping(volume, tmp_path, "fixture")
    assert row["best_zarr_slice"] == 1 and row["mean_abs_diff"] == 0


def test_tied_layer_cannot_establish_a_slice_offset(tmp_path):
    folder = tmp_path / "surface_volume"
    folder.mkdir()
    volume = np.ones((2, 6, 6), dtype=np.uint8)
    Image.fromarray(volume[0]).save(folder / "16.tif")
    with pytest.raises(ValueError, match="ambiguous"):
        profile.layer_mapping(volume, tmp_path, "fixture")


@pytest.mark.parametrize("nested", [False, True])
def test_undefined_missing_chunks_cannot_supply_contrast(tmp_path, nested):
    import zarr

    path = tmp_path / "ct.zarr"
    array = zarr.open_array(
        str(path / "0" if nested else path),
        mode="w",
        dtype="u2",
        shape=(2, 4, 4),
        chunks=(1, 4, 4),
        fill_value=None,
    )
    array[0] = 7
    volume = profile.level0(str(path))
    assert (volume[0] == 7).all()
    with pytest.raises(ValueError, match="missing chunk"):
        volume[1]


def test_reject_broadcastable_mismatched_layer(tmp_path):
    folder = tmp_path / "surface_volume"
    folder.mkdir()
    Image.fromarray(np.ones((4, 6), np.uint8)).save(folder / "16.tif")
    with pytest.raises(ValueError, match="dimensions"):
        profile.layer_mapping(np.ones((2, 6, 6), np.uint8), tmp_path, "fixture")
