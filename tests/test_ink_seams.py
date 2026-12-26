"""Synthetic horizontal and vertical jumps on aligned flat predictions."""

import numpy as np
import pytest

from repro.sota_data.ink_seams import line_jumps


def test_falling_byte_step_and_center_controls():
    image = np.zeros((16, 3), np.uint8)
    image[:8] = 255
    result = line_jumps(image, patch_size=8, offset=2)
    assert result == (3, 765, 0)
    assert result.excess == 255
    assert line_jumps(image, patch_size=8, offset=2, centers=True) == (6, 0, 0)
    # The step now lies on the lower comparison line.
    image[8:10] = 255
    assert line_jumps(image, patch_size=8, offset=2).excess == -127.5


def test_matched_positions_require_all_three_pairs():
    image = np.arange(16, dtype=np.uint8)[:, None] * np.arange(5, dtype=np.uint8)
    ink = np.zeros_like(image, bool)
    known = np.ones_like(image, bool)
    known[5, 0] = False
    ink[7, 1] = True
    ink[10, 2] = True
    ink[5:7, 3] = True  # Both pixels have ink on only the first control line.
    assert line_jumps(image, patch_size=8, offset=2, ink=ink, known=known) == (2, 7, 14)
    known[:] = False
    assert (
        line_jumps(image, patch_size=8, offset=2, ink=ink, known=known).excess is None
    )


@pytest.mark.parametrize(
    "patch, offset",
    [(0, 1), (3, 1), (6, 1), (16, 1), (4, 0), (4, 2), (4, True), (4.0, 1)],
)
def test_require_aligned_grid_and_interior_controls(patch, offset):
    with pytest.raises(ValueError):
        line_jumps(np.zeros((8, 5), np.uint8), patch_size=patch, offset=offset)


def test_reject_invalid_maps_and_mismatched_labels():
    image = np.zeros((8, 3), np.uint8)
    mask = image == 0
    for bad in [image.astype(float), image[:, :0], image[:, 0], np.ma.array(image)]:
        with pytest.raises(ValueError):
            line_jumps(bad, patch_size=4, offset=1)
    for labels in [
        (None, mask),
        (image, mask),
        (mask.T, mask),
        (mask, np.ma.array(mask)),
    ]:
        with pytest.raises(ValueError):
            line_jumps(image, patch_size=4, offset=1, ink=labels[0], known=labels[1])


def test_compare_columns_without_wrapping_at_the_border():
    image = np.repeat(np.array([[255, 128, 0], [0, 2, 6]], np.uint8), 4, axis=1)
    assert line_jumps(image.T, patch_size=4, offset=1) == (4, 261, 0)
    assert line_jumps(image.T, patch_size=4, offset=1, centers=True) == (6, 0, 0)
    with pytest.raises(ValueError, match="centers"):
        line_jumps(image.T, patch_size=4, offset=1, centers="false")
