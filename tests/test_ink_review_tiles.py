"""Fixed-area checks on synthetic flat inference maps."""

import numpy as np
import pytest

from repro.sota_data.ink_review_tiles import review_tiles


def test_equal_pixel_changes_can_redirect_none_or_all_of_the_budget():
    base = np.full((128, 128), 100, dtype=np.uint8)
    base[:32] = 110
    brighter = base + 5
    moved = np.roll(base, 32, axis=0)
    before, tied = review_tiles(base, divisions=4, budget=4)
    assert not tied  # the top four tie with each other, not with fifth place
    for image, replacements in ((brighter, 0), (moved, 4)):
        assert np.abs(image.astype(int) - base).mean() == 5
        selected, tied = review_tiles(image, divisions=4, budget=4)
        assert not tied and selected.sum() == 4
        assert np.count_nonzero(selected & ~before) == replacements


def test_native_and_coarse_use_the_same_locations_without_rounding_or_wrap():
    # Adjacent sums of 65,535 and 65,536 must not wrap or round to a tie.
    image = np.zeros((128, 128), dtype=np.uint8)
    image[:32, :64] = 64
    image[0, 0] -= 1
    for scale in (1, 4):
        enlarged = image.repeat(scale, 0).repeat(scale, 1)
        chosen, tied = review_tiles(enlarged, divisions=4, budget=1)
        assert not tied and chosen.sum() == 1 and chosen[0, 1]


def test_cutoff_ties_are_reported_and_resolved_in_row_major_order():
    image = np.zeros((8, 4), dtype=np.uint8).T
    image[-1, -1] = 255
    chosen, tied = review_tiles(image, divisions=2, budget=2)
    assert tied
    np.testing.assert_array_equal(chosen, [[True, False], [False, True]])
    all_tiles, tied = review_tiles(image, divisions=2, budget=4)
    assert all_tiles.all() and not tied


@pytest.mark.parametrize("shape", [(0, 4), (4, 5), (5, 4), (4,), (4, 4, 1)])
def test_refuse_empty_partial_or_non_image_grids(shape):
    with pytest.raises(ValueError):
        review_tiles(np.zeros(shape, np.uint8), divisions=2, budget=1)


@pytest.mark.parametrize(
    "divisions,budget",
    [(0, 1), (2, 0), (2, 5), (True, 1), (2, False), (2.0, 1), (2, 1.5)],
)
def test_invalid_grid_or_budget(divisions, budget):
    with pytest.raises(ValueError):
        review_tiles(np.zeros((4, 4), np.uint8), divisions=divisions, budget=budget)


@pytest.mark.parametrize(
    "image", [np.zeros((4, 4)), np.ma.masked_all((4, 4), dtype=np.uint8)]
)
def test_refuse_implicit_pixel_conversion_or_hidden_data(image):
    with pytest.raises(ValueError):
        review_tiles(image, divisions=2, budget=1)
