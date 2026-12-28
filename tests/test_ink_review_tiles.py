"""Fixed-area checks on synthetic flat inference maps."""

from itertools import permutations, product

import numpy as np
import pytest

from repro.sota_data.ink_review_tiles import (
    extra_review_tiles,
    extra_tiles_for_recovery,
    next_review_tiles,
    paired_ink_bounds,
    review_labels,
    review_mean_tiles,
    review_tile_options,
    review_tiles,
    tile_displacement,
)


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


def test_unlabeled_area_can_reverse_a_known_ink_gain():
    before = np.array([[[True, False]]])
    known = np.array([[0, 0, 1, 1], [1, 1, 1, 1]], bool)
    ink = np.array([[0, 0, 1, 0], [0, 0, 0, 0]], bool)
    result = paired_ink_bounds(before, ~before, ink=ink, known=known)
    assert result.observed == 0.25
    assert (result.lower, result.upper) == (-0.25, 0.25)
    assert paired_ink_bounds(before, ~before, ink=ink | ~known, known=known) == result


def test_complete_labels_collapse_the_bounds_even_for_matrix_views():
    before = np.array([[[True, False], [False, True]]])
    ink = np.eye(2, dtype=bool).view(np.matrix)
    known = np.ones((2, 2), dtype=bool)
    assert paired_ink_bounds(before, ~before, ink=ink, known=known) == (-1, -1, -1)


def test_shared_unknowns_cancel_even_when_checkpoints_swap_choices():
    before = np.array([[[True, False]], [[False, True]]])
    empty = np.zeros((2, 4), bool)
    assert paired_ink_bounds(before, before[::-1], ink=empty, known=empty) == (0, 0, 0)


def test_bounds_match_all_completions_with_repeated_visits():
    from itertools import product

    before = np.array([[[1, 0], [1, 0]], [[1, 0], [0, 1]]], bool)
    after = np.array([[[0, 1], [1, 0]], [[0, 1], [1, 0]]], bool)
    ink = np.eye(4, dtype=bool)
    known = np.ones_like(ink)
    known[::2, :] = False
    result = paired_ink_bounds(before, after, ink=ink, known=known)

    def fraction(picks):
        mask = picks.repeat(2, 1).repeat(2, 2)
        return np.count_nonzero(mask & ink) / np.count_nonzero(mask)

    changes = []
    for labels in product((False, True), repeat=np.count_nonzero(~known)):
        ink[~known] = labels

        changes.append(fraction(after) - fraction(before))
    assert result.observed == changes[0]
    assert (result.lower, result.upper) == (min(changes), max(changes))


@pytest.mark.parametrize(
    "bad",
    ["empty", "different", "varying", "rank", "partial", "labels", "dtype", "masked"],
)
def test_require_aligned_boolean_grids_and_fixed_positive_budget(bad):
    before = np.array([[[1, 0]], [[1, 0]]], bool)
    after = ~before
    ink = np.ones((2, 4), bool)
    known = ink.copy()
    if bad == "empty":
        before[:] = after[:] = False
    elif bad == "different":
        after = after[:1]
    elif bad == "varying":
        before[0] = after[0] = True
    elif bad == "rank":
        before, after = before[0], after[0]
    elif bad == "partial":
        ink, known = ink[:, :3], known[:, :3]
    elif bad == "labels":
        known = known[:1]
    elif bad == "dtype":
        ink = ink.astype(np.uint8)
    else:
        before = np.ma.masked_array(before, mask=True)
    with pytest.raises(ValueError):
        paired_ink_bounds(before, after, ink=ink, known=known)


def test_rank_matrix_view_as_byte_map():
    image = np.array([[101, 100], [0, 0]], np.uint8)
    picks, tied = review_tiles(image.view(np.matrix), divisions=2, budget=1)
    assert picks[0, 0] and not tied
    assert tile_displacement(image.view(np.matrix), divisions=2, budget=1) == 1


@pytest.mark.parametrize(
    "top, expected",
    [
        ([101, 100], 1),  # no tie, yet a one-level change can reverse the order
        ([103, 100], 0),
        ([102, 100], 0),  # a tie keeps the first tile
        ([100, 102], 1),  # a tie displaces the second
        ([255, 255], 1),
        ([0, 0], 1),
    ],
)
def test_one_level_displacement(top, expected):
    image = np.array([top, [0, 0]], np.uint8)
    original = image.copy()
    assert tile_displacement(image, divisions=2, budget=1) == expected
    assert tile_displacement(image, divisions=2, budget=1, radius=0) == 0
    assert tile_displacement(image, divisions=2, budget=4) == 0
    assert tile_displacement(image.T, divisions=2, budget=1, radius=255) == 1
    np.testing.assert_array_equal(image, original)


def test_displacement_matches_all_pixel_changes_on_small_maps():
    from itertools import product

    # Two pixels per tile, including saturated pixels and competing ties.
    image = np.array([[255, 0, 127, 128], [250, 6, 130, 122]], np.uint8)
    changes = np.array(list(product((-1, 0, 1), repeat=image.size)), dtype=np.int16)
    maps = (image.ravel() + changes).clip(0, 255)
    sums = maps.reshape(-1, 4, 2).sum(axis=2)
    order = np.argsort(-sums, axis=1, kind="stable")
    for budget in range(1, 5):
        picks, _ = review_tiles(image, divisions=2, budget=budget)
        moved = (~picks.ravel()[order[:, :budget]]).sum(axis=1)
        assert tile_displacement(image, divisions=2, budget=budget) == moved.max()
        expected = {frozenset(indices) for indices in order[:, :budget]}
        assert review_tile_options(image, divisions=2, budget=budget) == expected


@pytest.mark.parametrize("radius", [True, -1, 0.5, 256])
def test_displacement_requires_a_byte_radius(radius):
    with pytest.raises(ValueError, match="radius"):
        tile_displacement(
            np.zeros((2, 2), np.uint8), divisions=2, budget=1, radius=radius
        )


def test_close_contests_on_disjoint_rows_force_a_replacement():
    top = np.array([[101, 100], [0, 0]], dtype=np.uint8)
    bottom = top[::-1]
    for image in (top, bottom):
        assert tile_displacement(image, divisions=2, budget=1) == 1
    left = review_tile_options(top, divisions=2, budget=1)
    right = review_tile_options(bottom, divisions=2, budget=1)
    assert left == {frozenset([0]), frozenset([1])}
    assert right == {frozenset([2]), frozenset([3])}
    assert {len(x - y) for x in left for y in right} == {1}
    assert {len(x - y) for x in left for y in left} == {0, 1}
    assert review_tile_options(top, divisions=2, budget=1, radius=0) == {frozenset([0])}


def test_option_enumeration_limits_and_saturation():
    from itertools import combinations

    image = np.arange(16, dtype=np.uint8).reshape(4, 4)
    assert review_tile_options(image, divisions=4, budget=4, radius=255) == {
        frozenset(ids) for ids in combinations(range(16), 4)
    }
    with pytest.raises(ValueError, match="divisions"):
        review_tile_options(np.zeros((5, 5), np.uint8), divisions=5, budget=1)
    with pytest.raises(ValueError, match="radius"):
        review_tile_options(image, divisions=4, budget=4, radius=True)


def test_rounding_checkpoint_mean_can_redirect_the_only_visit():
    maps = np.array([[[100, 100], [0, 0]], [[100, 101], [0, 0]]], np.uint8)
    rounded = np.rint(maps.mean(0)).astype(np.uint8)
    first, tied = review_tiles(rounded, divisions=2, budget=1)
    assert tied and first[0, 0]
    exact, tied = review_mean_tiles(maps, divisions=2, budget=1)
    assert not tied and exact[0, 1] and exact.sum() == 1


def test_pooled_ranking_matches_direct_sums_on_rectangular_tiles():
    maps = np.random.default_rng(23).integers(0, 256, (5, 24, 39), dtype=np.uint8)
    maps[:, :8, :13] = maps[:, :8, 13:26]
    scores = [
        sum(map(int, maps[:, y : y + 8, x : x + 13].flat))
        for y in range(0, 24, 8)
        for x in range(0, 39, 13)
    ]
    order = sorted(range(9), key=lambda i: -scores[i])
    for k in range(1, 10):
        for stack in (maps, maps[::-1]):
            mask, tied = review_mean_tiles(stack, divisions=3, budget=k)
            assert mask.shape == (3, 3) and mask.dtype == np.bool_
            assert set(np.flatnonzero(mask)) == set(order[:k])
            assert tied == (k < 9 and scores[order[k - 1]] == scores[order[k]])


@pytest.mark.parametrize("count", [1, 3])
def test_repeated_maps_preserve_selection_and_cutoff_tie(count):
    image = np.array([[0, 255], [255, 1]], np.uint8)
    mask, tied = review_mean_tiles(np.stack([image] * count), divisions=2, budget=1)
    expected, tie = review_tiles(image, divisions=2, budget=1)
    np.testing.assert_array_equal(mask, expected)
    assert tied and tie


@pytest.mark.parametrize(
    "images",
    [
        np.zeros((0, 2, 2), np.uint8),
        np.zeros((2, 2), np.uint8),
        np.zeros((2, 2, 3), np.uint8),
        np.zeros((2, 2, 2)),
        np.ma.masked_all((2, 2, 2), dtype=np.uint8),
    ],
)
def test_pooled_ranking_requires_a_complete_byte_stack(images):
    with pytest.raises(ValueError):
        review_mean_tiles(images, divisions=2, budget=1)


def test_pooled_move_from_eight_to_seven_ink_pixels():
    ink = np.zeros((4, 8), bool)
    ink[:2] = True
    ink[0, 7] = False
    full = np.ones_like(ink)
    cells, native = review_labels(
        ink, supervised=full, validation=full, ct_support=np.ones((1, 2), bool)
    )
    before = np.array([[[True, False]]])
    assert paired_ink_bounds(before, ~before, ink=cells.ink, known=cells.known) == (
        -1,
        -1,
        0,
    )
    assert (
        paired_ink_bounds(before, ~before, ink=native.ink, known=native.known)
        == (-1 / 16,) * 3
    )


def test_label_coverage_excludes_partial_blocks_but_keeps_valid_pixels():
    ink = np.ones((8, 12), bool)
    ink[:4, :4] = False
    ink[4:, :4] = False
    ink[4, 0] = True
    supervised = np.ones_like(ink)
    supervised[0, 4] = False
    validation = np.ones_like(ink)
    validation[5, 6] = False
    ct = np.array([[1, 1, 0], [1, 1, 1]], bool)
    cells, native = review_labels(
        ink, supervised=supervised, validation=validation, ct_support=ct
    )
    np.testing.assert_array_equal(cells.known, [[1, 0, 0], [0, 0, 1]])
    np.testing.assert_array_equal(cells.ink, [[0, 0, 0], [0, 0, 1]])
    expected = supervised & validation
    expected[:4, 8:] = False
    np.testing.assert_array_equal(native.known, expected)
    np.testing.assert_array_equal(native.ink, ink & expected)


@pytest.mark.parametrize(
    "invalid",
    [
        np.ones((4, 1), bool),
        np.ones((4, 4), np.uint8),
        np.ones((1, 4, 4), bool),
        np.ma.masked_all((4, 4), bool),
        np.ones((0, 4), bool),
    ],
)
def test_refuse_invalid_or_broadcast_label_masks(invalid):
    mask = np.ones((4, 4), bool)
    with pytest.raises(ValueError):
        review_labels(
            mask, supervised=invalid, validation=mask, ct_support=np.ones((1, 1), bool)
        )


def test_same_shortfall_can_require_different_extra_area():
    before = np.array([[True, False, False, False]])
    known = np.ones_like(before)
    for ids, cost in [([1, 0, 2, 3], 1), ([1, 2, 3, 0], 3), ([0, 1, 2, 3], 0)]:
        order = np.array(ids)
        after = np.isin(np.arange(4), order[:1]).reshape(1, 1, 4)
        delta = paired_ink_bounds(before[None], after, ink=before, known=known)
        assert delta.observed == (-1 if cost else 0)
        assert extra_review_tiles(before, order, ink=before, known=known) == (cost,) * 3
        assert extra_review_tiles(before, order, ink=~known, known=known) == (0,) * 3
        assert extra_review_tiles(before, order, ink=~before, known=known) == (0,) * 3
        assert extra_review_tiles(known, order, ink=before, known=known) == (0,) * 3


def test_extra_area_bounds_match_every_shared_label_fill():
    before = np.array([[1, 0, 0], [0, 1, 0]], bool)
    ink = np.arange(24).reshape(4, 6) % 3 == 0
    known = np.ones_like(ink)
    known.flat[[0, 2, 7, 9, 14, 21, 22]] = False
    for ids in (
        [2, 5, 1, 3, 4, 0],
        [2, 3, 4, 5, 1, 0],
        [4, 1, 0, 2, 3, 5],
        [0, 4, 1, 2, 3, 5],
    ):
        order = np.array(ids)
        costs = []
        for fill in product((False, True), repeat=7):
            labels = ink.copy()
            labels[~known] = fill
            target = labels[before.repeat(2, 0).repeat(2, 1)].sum()
            for k in range(2, 7):
                picks = np.isin(np.arange(6).reshape(2, 3), order[:k])
                if labels[picks.repeat(2, 0).repeat(2, 1)].sum() >= target:
                    costs.append(k - 2)
                    break
        assert extra_review_tiles(before, order, ink=ink, known=known) == (
            costs[0],
            min(costs),
            max(costs),
        )


@pytest.mark.parametrize(
    "order",
    [
        np.array([0]),
        np.array([0, 0]),
        np.array([-1, 1]),
        np.array([0, 2]),
        np.array([[0, 1]]),
        np.array([0.0, 1.0]),
        np.ma.array([0, 1]),
    ],
)
def test_extra_area_requires_complete_ranking(order):
    mask = np.ones((1, 2), bool)
    with pytest.raises(ValueError, match="permutation"):
        extra_review_tiles(mask, order, ink=mask, known=mask)


def test_extra_area_requires_aligned_masks_and_positive_budget():
    mask = np.ones((1, 2), bool)
    for before in (~mask, mask[None], mask.astype(int), np.ones((1, 3), bool)):
        with pytest.raises(ValueError):
            extra_review_tiles(before, np.arange(before.size), ink=mask, known=mask)


def test_matching_ink_count_can_miss_every_baseline_location():
    before = np.array([[True, False]])
    ink = np.ones_like(before)
    order = np.array([1, 0])
    assert extra_review_tiles(before, order, ink=ink, known=ink) == (0, 0, 0)
    assert extra_tiles_for_recovery(before, order, ink=ink, known=ink, percent=90) == (
        1,
        1,
        1,
    )
    assert extra_tiles_for_recovery(before, order, ink=~ink, known=ink, percent=90) == (
        0,
        0,
        0,
    )


def test_no_known_target_can_still_require_extra_area():
    before = np.array([[False, False, True]])
    order = np.arange(3)
    for ink in (before, ~before):
        assert extra_tiles_for_recovery(
            before, order, ink=ink, known=~before, percent=90
        ) == (0, 0, 2)


def test_exact_ninety_percent_and_unknown_tail():
    before = np.array([[True, False, True]])
    ink = np.ones((1, 27), bool)
    ink[0, 19:] = False
    order = np.array([0, 1, 2], dtype=np.uint64)
    known = np.ones_like(ink)
    assert extra_tiles_for_recovery(
        before, order, ink=ink, known=known, percent=90
    ) == (0, 0, 0)
    assert extra_tiles_for_recovery(
        before, order, ink=ink, known=known, percent=100
    ) == (1, 1, 1)
    known[0, 19] = False
    assert extra_tiles_for_recovery(
        before, order, ink=ink, known=known, percent=90
    ) == (0, 0, 1)
    known[0, 0] = False
    assert extra_tiles_for_recovery(
        before, order, ink=ink, known=known, percent=90
    ) == (1, 0, 1)


@pytest.mark.parametrize("percent", [1, 50, 67, 90, 100])
def test_location_recovery_matches_exhaustive_pixel_fills(percent):
    before = np.array([[1, 0, 0], [0, 1, 0]], bool)
    baseline = before.repeat(2, 0).repeat(3, 1)
    ink = np.arange(36).reshape(4, 9) % 4 == 0
    known = np.ones_like(ink)
    known.flat[[0, 1, 3, 9, 21, 22, 31]] = False
    for ids in ([0, 4, 5, 3, 1, 2], [4, 1, 2, 0, 5, 3], [2, 3, 1, 5, 4, 0]):
        costs = []
        for fill in product((False, True), repeat=7):
            labels = ink.copy()
            labels[~known] = fill
            target = baseline & labels
            for k in range(2, 7):
                picks = np.isin(np.arange(6).reshape(2, 3), ids[:k])
                seen = target & picks.repeat(2, 0).repeat(3, 1)
                if seen.sum() * 100 >= target.sum() * percent:
                    costs.append(k - 2)
                    break
        assert extra_tiles_for_recovery(
            before, np.array(ids), ink=ink, known=known, percent=percent
        ) == (costs[0], min(costs), max(costs))


@pytest.mark.parametrize("percent", [0, 101, 90.0, True, np.bool_(True)])
def test_location_recovery_requires_valid_percentage(percent):
    mask = np.ones((1, 2), bool)
    with pytest.raises(ValueError, match="percent"):
        extra_tiles_for_recovery(
            mask, np.arange(2), ink=mask, known=mask, percent=percent
        )


def test_next_review_tiles_skip_seen_ids_in_frozen_order():
    for reviewed in product((False, True), repeat=4):
        if not any(reviewed):
            continue
        mask = np.array(reviewed).reshape(2, 2)
        for ids in permutations(range(4)):
            unseen = [i for i in ids if not reviewed[i]]
            for k in range(1, len(unseen) + 1):
                picks = next_review_tiles(
                    mask, np.array(ids, np.uint64), budget=np.int64(k)
                )
                assert picks.shape == mask.shape and picks.dtype == bool
                assert np.flatnonzero(picks).tolist() == sorted(unseen[:k])
                assert mask.ravel().tolist() == list(reviewed)


@pytest.mark.parametrize("budget", [0, -1, 2, True, np.bool_(True), 1.0])
def test_next_review_tiles_require_a_feasible_additional_budget(budget):
    with pytest.raises(ValueError, match="budget"):
        next_review_tiles(np.array([[True, False]]), np.arange(2), budget=budget)


def test_next_review_tiles_require_prior_selection_and_complete_ranking():
    with pytest.raises(ValueError, match="selection"):
        next_review_tiles(np.zeros((1, 2), bool), np.arange(2), budget=1)
    with pytest.raises(ValueError, match="permutation"):
        next_review_tiles(np.array([[True, False]]), np.array([1, 1]), budget=1)
