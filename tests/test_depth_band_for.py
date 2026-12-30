"""A checkpoint's saved depth_band must name a nonempty slice range.

ExperimentConfig refuses a band without 0 <= start < end, but a saved
checkpoint config reaches depth_band_for without that check. A negative
start would wrap in slice arithmetic and silently name slices from the
end of the volume, an empty or reversed band names no slices, and a
falsy non-None value was silently read as "whole depth".
"""

import pytest

from vesuvius_autoresearch.core.inference_constants import depth_band_for

_OWN = {"uri": "vol.zarr"}


def test_a_valid_band_applies_to_its_own_volume():
    assert depth_band_for({**_OWN, "depth_band": [1, 27]}, "vol.zarr") == [1, 27]
    assert depth_band_for({**_OWN, "depth_band": (0, 26)}, "vol.zarr") == [0, 26]


def test_no_band_means_whole_depth():
    assert depth_band_for(dict(_OWN), "vol.zarr") is None
    assert depth_band_for({**_OWN, "depth_band": None}, "vol.zarr") is None


@pytest.mark.parametrize(
    "band",
    [[-5, 10], [-1, 33], [10, 5], [5, 5], [0, 0], [], 0, False, [True, 5], [1.5, 5]],
)
def test_an_invalid_saved_band_is_refused(band):
    with pytest.raises(ValueError, match="depth_band"):
        depth_band_for({**_OWN, "depth_band": band}, "vol.zarr")


def test_an_invalid_band_is_refused_even_for_another_volume():
    # Refusing before the volume match keeps a corrupt checkpoint from
    # passing quietly on volumes the band would not have applied to.
    with pytest.raises(ValueError, match="depth_band"):
        depth_band_for({**_OWN, "depth_band": [-5, 10]}, "other.zarr")


@pytest.mark.parametrize(
    "recorded",
    [
        {"uris": 123},
        {"uris": {"vol.zarr": 1}},
        {"uri": {"vol.zarr": 1}},
        {"val_uri": b"vol.zarr"},
        {"uris": [["vol.zarr"]]},
        {"uris": ["vol.zarr", 123]},
        {"uri": ["vol.zarr"]},
    ],
)
def test_corrupt_recorded_volumes_are_refused(recorded):
    # A dict's keys are not recorded volumes: iterating one applied the
    # band to a volume the checkpoint never named, and a non-iterable
    # crashed with TypeError instead of naming the corrupt field.
    with pytest.raises(ValueError, match="checkpoint (uri|uris|val_uri)"):
        depth_band_for({"depth_band": [1, 27], **recorded}, "vol.zarr")


def test_recorded_volume_spellings_still_apply():
    band = {"depth_band": [1, 27]}
    assert depth_band_for({**band, "uris": "vol.zarr"}, "vol.zarr") == [1, 27]
    assert depth_band_for({**band, "uris": ("vol.zarr",)}, "vol.zarr") == [1, 27]
    assert depth_band_for({**band, "uri": None, "uris": None}, "vol.zarr") is None
