"""Synthetic horizontal and vertical jumps on aligned flat predictions."""

import numpy as np
import pytest

from repro.sota_data.ink_seams import line_jumps, transition_ranks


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


def test_transition_ranks_use_exact_sums_and_both_label_orders():
    image = np.zeros((64, 20), np.uint8)
    ink = np.zeros((16, 5), bool)
    known = np.ones_like(ink)
    ink[6, :2] = True
    ink[9, 2:4] = True
    known[6, 3] = False
    image[27, 3] = 1  # One extra byte in the ink cell wins despite rounding.
    image[24:28, 8:12] = 255  # Bare above ink.
    image[28:36] = 255  # Intervening cells do not enter either sum.
    result = transition_ranks(image, ink=ink, known=known, patch_cells=8, depth=2)
    assert result == (1, 1, 1)
    assert result.score == 0.5
    assert (
        transition_ranks(image, ink=ink, known=known, patch_cells=8, depth=1).score
        is None
    )


def test_transposed_center_pairs_skip_borders():
    image = np.zeros((4, 32), np.uint8)
    ink = np.array([[True, False, True, True, False, True, False, False]])
    image[:, 8:12] = 255
    args = {"ink": ink.T, "known": np.ones_like(ink.T), "patch_cells": 4, "depth": 1}
    assert transition_ranks(image.T, **args) == (0, 1, 0)
    ranks = transition_ranks(image.T, centers=True, **args)
    assert ranks == (1, 1, 0)
    assert ranks.score == 0.75


def test_transition_grid_requires_complete_cells_and_known_labels():
    image = np.zeros((32, 4), np.uint8)
    mask = np.zeros((8, 1), bool)
    for bad in [image[:-1], image[:, :-1], image.astype(float), np.ma.array(image)]:
        with pytest.raises(ValueError):
            transition_ranks(bad, ink=mask, known=mask, patch_cells=4, depth=1)
    for bad in [mask.T, mask.astype(int), np.ma.array(mask)]:
        with pytest.raises(ValueError):
            transition_ranks(image, ink=mask, known=bad, patch_cells=4, depth=1)
    with pytest.raises(ValueError):
        transition_ranks(image, ink=mask, known=mask, patch_cells=4, depth=0)
