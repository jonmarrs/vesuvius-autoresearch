"""A patch catalog is validated against the volume's real YX extent.

``int()`` on a corrupt shape silently truncates a float extent
(100.9 -> 100) or coerces a string one ("100" -> 100), so origins were
checked against a shape the volume does not have. The shape must be
refused like a corrupt patch_size, before the catalog is even read.
"""

import numpy as np
import pytest

from vesuvius_autoresearch.core.patch_catalog import read_patch_catalog

CATALOG = '{"patches": [{"y": 36, "x": 0}]}'


def _catalog(tmp_path):
    path = tmp_path / "patches.json"
    path.write_text(CATALOG)
    return path


@pytest.mark.parametrize(
    "shape",
    [
        (100.9, 64),  # float extent, truncated by int() before the fix
        ("100", 64),  # string extent, coerced by int() before the fix
        (True, 64),
        (100,),  # no YX pair
        (),
        (0, 64),
        (100, -64),
        (4, 100.9, 64),  # corrupt leading dimension of a ZYX shape
        "100x64",
        None,
    ],
)
def test_a_corrupt_shape_is_refused(tmp_path, shape):
    with pytest.raises(ValueError, match="shape must contain"):
        read_patch_catalog(_catalog(tmp_path), shape, 64)


def test_a_corrupt_shape_is_refused_before_reading_the_catalog(tmp_path):
    with pytest.raises(ValueError, match="shape must contain"):
        read_patch_catalog(tmp_path / "missing.json", (100.9, 64), 64)


@pytest.mark.parametrize("shape", [(100, 64), (4, 100, 64), [100, 64]])
def test_integer_shapes_still_validate_origins(tmp_path, shape):
    coords, _ = read_patch_catalog(_catalog(tmp_path), shape, 64)
    assert coords == [(36, 0)]


def test_numpy_integer_shape_dimensions_are_accepted(tmp_path):
    coords, _ = read_patch_catalog(
        _catalog(tmp_path), (np.int64(100), np.int32(64)), np.int64(64)
    )
    assert coords == [(36, 0)]


def test_an_origin_past_the_real_extent_is_still_refused(tmp_path):
    with pytest.raises(ValueError, match=r"cannot fit a 64px patch"):
        read_patch_catalog(_catalog(tmp_path), (99, 64), 64)


# --- review of #1369: a corrupt leading dimension, and a NumPy shape named in ints ---
@pytest.mark.parametrize("shape", [(4.5, 100, 64), ("4", 100, 64), (0, 100, 64)])
def test_a_corrupt_leading_dimension_is_refused(tmp_path, shape):
    with pytest.raises(ValueError, match="shape must contain"):
        read_patch_catalog(_catalog(tmp_path), shape, 64)


def test_a_numpy_shape_is_named_in_plain_integers(tmp_path):
    with pytest.raises(ValueError, match=r"within YX shape \(99, 64\)$"):
        read_patch_catalog(_catalog(tmp_path), (np.int64(99), np.int32(64)), 64)
