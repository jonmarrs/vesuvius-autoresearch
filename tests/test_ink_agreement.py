"""Signed comparisons of saved prediction changes across checkpoints."""

from itertools import product

import numpy as np
import pytest

from repro.sota_data.ink_agreement import (
    change_agreement,
    held_out_background_thresholds,
    held_out_ink_thresholds,
    held_out_joint_thresholds,
    ink_call_patterns,
    ink_cutoff_limits,
    ink_detail_loss,
    ink_loss_bounds,
    ink_loss_components,
    ink_rank_changes,
    ink_rank_offsets,
    joint_cutoff_mask,
    joint_cutoff_tradeoff,
    leave_two_out_joint_thresholds,
    nearby_ink_pairs,
    regional_ink_auc,
    retuned_ink_feasible,
    shared_ink_contrast,
)


def test_same_sign_credits_only_the_common_amount():
    before = np.array([[[255, 0, 10, 0]], [[240, 0, 10, 0]]], np.uint8)
    after = np.array([[[0, 5, 11, 0]], [[40, 10, 9, 4]]], np.uint8)
    result = change_agreement(before, after)
    assert result.shared_mean == 205 / 4
    assert result.fraction == 410 / (261 + 215)
    assert result == change_agreement(after, before)
    assert result == change_agreement(
        before.transpose(0, 2, 1), after.transpose(0, 2, 1)
    )


def test_signed_reversals_and_static_maps():
    before = np.full((2, 2, 3), 100, dtype=np.uint8)
    after = before.copy()
    assert change_agreement(before, after).fraction is None
    after[0] += 10
    assert change_agreement(before, after).fraction == 0
    after[1] -= 10
    assert change_agreement(before, after).fraction == 0
    after[1] = after[0]
    assert change_agreement(before, after).fraction == 1
    assert change_agreement(before, after, center=True).fraction is None


def test_centering_keeps_fractional_changes_and_precedes_masking():
    before = np.zeros((2, 1, 3), np.uint8)
    after = np.array([[[0, 0, 1]], [[10, 10, 12]]], np.uint8)
    mask = np.array([[True, False, False]])
    result = change_agreement(before, after, known=mask, center=True)
    assert result.shared_mean == 1 / 3
    assert result.fraction == 2 / 3
    mask[:] = False
    empty = change_agreement(before, after, known=mask)
    assert empty.fraction is None and empty.shared_mean is None


def test_require_two_aligned_unmasked_byte_maps_and_one_boolean_mask():
    maps = np.zeros((2, 3, 4), np.uint8)
    for bad in [maps[:1], maps[0], maps[:, :0], maps.astype(float), np.ma.array(maps)]:
        with pytest.raises(ValueError):
            change_agreement(bad, bad)
    with pytest.raises(ValueError):
        change_agreement(maps, maps[:, :1])
    for mask in [maps[0], maps == 0, np.ma.array(maps[0] == 0)]:
        with pytest.raises(ValueError):
            change_agreement(maps, maps, known=mask)
    with pytest.raises(ValueError):
        change_agreement(maps, maps, center="false")


def test_moving_the_second_pair_preserves_magnitude_but_loses_overlap():
    before = np.array([[[0, 8]], [[100, 20]]], np.uint8)
    after = before.copy()
    after[:, 0, 0] += 5
    assert change_agreement(before, after).fraction == 1
    for pair in (before, after):
        pair[1] = np.roll(pair[1], 1, axis=1)
    result = change_agreement(before, after)
    assert result.first == result.second == 5
    assert result.fraction == 0


def test_perfect_agreement_can_reverse_ink_contrast():
    before = np.full((2, 1, 2), 100, np.uint8)
    after = np.array([[[90, 110]], [[90, 110]]], np.uint8)
    ink = np.array([[True, False]])
    known = np.ones_like(ink)
    assert change_agreement(before, after).fraction == 1
    assert shared_ink_contrast(before, before, ink=ink, known=known).difference == 0
    assert shared_ink_contrast(before, after, ink=ink, known=known).difference == -20
    assert shared_ink_contrast(after, before, ink=ink, known=known).difference == 20


def test_shared_contrast_keeps_zeros_and_ignores_unknowns():
    before = np.array([[[255, 1, 10, 0, 0]], [[200, 1, 10, 0, 0]]], np.uint8)
    after = np.array([[[0, 2, 12, 4, 255]], [[0, 0, 10, 3, 255]]], np.uint8)
    ink = np.array([[True, True, True, False, True]])
    known = np.array([[True, True, True, True, False]])
    result = shared_ink_contrast(before, after, ink=ink, known=known)
    assert (result.ink_sum, result.ink_count) == (-200, 3)
    assert (result.bare_sum, result.bare_count) == (3, 1)
    assert result.difference == -209 / 3
    for mask in (ink, ~ink, known & False):
        assert (
            shared_ink_contrast(before, after, ink=ink, known=mask).difference is None
        )


def test_contrast_requires_aligned_boolean_labels_and_support():
    pair = np.zeros((2, 1, 2), np.uint8)
    mask = np.array([[True, False]])
    for bad in (None, mask.T, mask.astype(int), np.ma.array(mask)):
        with pytest.raises(ValueError):
            shared_ink_contrast(pair, pair, ink=bad, known=mask)
        with pytest.raises(ValueError):
            shared_ink_contrast(pair, pair, ink=mask, known=bad)


def test_unchanged_auc_can_hide_complete_reversal():
    before = np.array([[0, 255, 128]], dtype=np.uint8)
    after = np.array([[255, 0, 128]], dtype=np.uint8)
    ink = np.array([[True, True, False]])
    result = ink_rank_changes(before, after, ink=ink, known=np.ones_like(ink))
    assert result == (2, 1, 1, 0, 0)
    assert result.net == 0 and result.gross == 1


def test_rank_changes_match_direct_comparisons_with_ties_and_unknowns():
    rng = np.random.default_rng(42)
    for levels in (1, 2, 3, 256):
        before, after = rng.integers(levels, size=(2, 9, 13), dtype=np.uint8)
        ink, known = rng.integers(2, size=(2, 9, 13), dtype=bool)

        scores = np.stack((before, after)).astype(int)
        orders = np.sign(scores[:, ink & known, None] - scores[:, None, ~ink & known])
        delta = orders[1] - orders[0]
        result = ink_rank_changes(before, after, ink=ink, known=known)
        assert result == (
            delta.size,
            *(np.count_nonzero(delta == n) for n in (2, -2, 1, -1)),
        )
        assert result.net == delta.mean() / 2
        assert result.gross == np.abs(delta).mean() / 2


def test_no_pairs_have_no_scores_and_large_counts_are_exact():
    ink = np.zeros((2, 65536), dtype=bool)
    ink[1] = True
    before = ink.astype(np.uint8)
    result = ink_rank_changes(before, 1 - before, ink=ink, known=~ink)
    assert result.pairs == 0 and result.net is None and result.gross is None
    assert ink_rank_changes(before, 1 - before, ink=ink, known=np.ones_like(ink)) == (
        2**32,
        0,
        2**32,
        0,
        0,
    )


@pytest.mark.parametrize("measure", [ink_rank_changes, ink_loss_components])
def test_labeled_maps_require_two_aligned_byte_maps_and_boolean_masks(measure):
    a = np.zeros((2, 3), np.uint8)
    mask = a == 0
    for bad in (a.T, a.ravel(), np.ma.array(a), a.astype(int), a[:0]):
        with pytest.raises(ValueError):
            measure(a, bad, ink=mask, known=mask)
    for bad in (mask.T, None, a, np.ma.array(mask)):
        with pytest.raises(ValueError):
            measure(a, a, ink=mask, known=bad)
        with pytest.raises(ValueError):
            measure(a, a, ink=bad, known=mask)


def test_loss_bounds_share_each_unknown_across_checkpoints():
    before = np.array([[[0]], [[255]]], dtype=np.uint8)
    unknown = np.zeros((1, 1), dtype=bool)
    assert ink_loss_bounds(before, before[::-1], ink=unknown, known=unknown) == (
        0,
        0,
        None,
    )


def test_loss_bounds_match_every_binary_completion():
    rng = np.random.default_rng(2711)
    before, after = rng.integers(256, size=(2, 2, 2, 3), dtype=np.uint8)
    ink = rng.integers(2, size=(2, 3), dtype=bool)
    for bits in product([False, True], repeat=6):
        known = np.array(bits).reshape(2, 3)
        actual = ink_loss_bounds(before, after, ink=ink, known=known)
        values = []
        for fill in product([False, True], repeat=int((~known).sum())):
            labels = ink.copy()
            labels[~known] = fill
            loss = (after / 255 - labels) ** 2 - (before / 255 - labels) ** 2
            values.append(loss.mean())
            if known.any():
                assert actual.known_change == pytest.approx(loss[:, known].mean())
            else:
                assert actual.known_change is None
        assert actual.lower == pytest.approx(min(values))
        assert actual.upper == pytest.approx(max(values))


def test_loss_bounds_include_unknowns_and_use_wide_sums():
    before = np.zeros((2, 256, 512), np.uint8)
    after = np.full_like(before, 255)
    known = np.zeros(before.shape[1:], bool)
    known[:192] = True
    assert ink_loss_bounds(before, after, ink=known, known=known) == (-1, -0.5, -1)
    assert ink_loss_bounds(after, before, ink=known, known=known) == (0.5, 1, 1)


def test_loss_bounds_check_both_stacks_and_masks():
    a = np.zeros((2, 1, 3), np.uint8)
    mask = a[0] == 0
    for bad in (a[0], a[:, :, :2], a.astype(float), np.ma.array(a)):
        with pytest.raises(ValueError):
            ink_loss_bounds(a, bad, ink=mask, known=mask)
    for bad in (mask.T, a[0], np.ma.array(mask)):
        with pytest.raises(ValueError):
            ink_loss_bounds(a, a, ink=bad, known=mask)
        with pytest.raises(ValueError):
            ink_loss_bounds(a, a, ink=mask, known=bad)


def test_better_mean_can_hide_worse_centered_error():
    before = np.array([[0, 128]], np.uint8)
    after = np.array([[80, 175]], np.uint8)
    ink = np.array([[False, True]])
    change = ink_loss_components(before, after, ink=ink, known=np.ones_like(ink))
    assert change is not None
    assert change.mean_offset == -(127**2) / 510**2
    assert change.spread + change.alignment > 0
    assert sum(change) == pytest.approx((2 * 80**2 - 127**2) / (2 * 255**2))


def test_loss_components_match_population_moments_on_known_cells():
    rng = np.random.default_rng(2933)
    before, after = rng.integers(256, size=(2, 27, 19), dtype=np.uint8)
    ink, known = rng.random((2, 27, 19)) > 0.3

    def moments(image):
        p = image[known] / 255
        y = ink[known].astype(float)
        return np.array([(p - y).mean() ** 2, p.var(), -2 * np.cov(p, y, ddof=0)[0, 1]])

    change = ink_loss_components(before, after, ink=ink, known=known)
    assert change is not None
    assert np.allclose(change, moments(after) - moments(before), atol=1e-14, rtol=0)
    assert ink_loss_components(before, after, ink=ink ^ ~known, known=known) == change
    assert ink_loss_components(after, before, ink=ink, known=known) == tuple(
        -x for x in change
    )
    same = ink_loss_components(before, before, ink=ink, known=known)
    assert same == (0, 0, 0)


def test_loss_components_allow_one_class_or_no_labels():
    before = np.zeros((512, 256), np.uint8)
    after = np.full_like(before, 255)
    mask = after > 0
    assert ink_loss_components(before, after, ink=mask, known=~mask) is None
    assert ink_loss_components(before, after, ink=mask, known=mask) == (-1, 0, 0)
    after[::2] = 0
    assert ink_loss_components(before, after, ink=~mask, known=mask) == (0.25, 0.25, 0)


def test_same_cell_mean_can_hide_opposite_ink_locations():
    coarse = np.zeros((1, 1), np.uint8)
    ink = np.zeros((4, 4), bool)
    ink[0, 0] = True
    known = np.ones_like(ink)
    native = ink.astype(np.uint8) * 255
    aligned = ink_detail_loss(coarse, native, ink=ink, known=known)
    wrong = ink_detail_loss(coarse, native[::-1, ::-1], ink=ink, known=known)
    assert aligned == (1, -1 / 256, -15 / 256, -1 / 8)
    assert wrong == (1, -1 / 256, 17 / 256, 1 / 8)
    known[-1, -1] = False
    assert ink_detail_loss(coarse, native, ink=ink, known=known) is None


def test_detail_matches_direct_pixel_scores_on_complete_footprints():
    rng = np.random.default_rng(42)
    coarse = rng.integers(256, size=(8, 11), dtype=np.uint8)
    native = rng.integers(256, size=(32, 44), dtype=np.uint8)
    ink, known = rng.random((2, 32, 44)) > np.array([0.5, 0.04])[:, None, None]
    scores = []
    for (y, x), value in np.ndenumerate(coarse):
        cell = np.s_[4 * y : 4 * y + 4, 4 * x : 4 * x + 4]
        if known[cell].all():
            p = native[cell] / 255
            label = ink[cell]
            scores.append(
                [
                    np.mean((prediction - label) ** 2)
                    for prediction in (value / 255, p.mean(), p, p[::-1, ::-1])
                ]
            )
    result = ink_detail_loss(coarse, native, ink=ink, known=known)
    assert result is not None and 0 < result.cells == len(scores) < coarse.size
    c, pooled, direct, rotated = np.mean(scores, axis=0)
    assert result[1:] == pytest.approx((pooled - c, direct - pooled, direct - rotated))


def test_detail_uses_wide_sums_and_keeps_rotation_inside_each_cell():
    coarse = np.zeros((2, 50), np.uint8)
    native = np.full((8, 200), 255, np.uint8)
    ink = np.zeros_like(native, bool)
    ink[:4] = True
    native[:4:2] = 0
    result = ink_detail_loss(coarse, native, ink=ink, known=np.ones_like(ink))
    assert result == (100, 0.125, 0.125, 0.0)


def test_detail_requires_native_masks_and_matching_resolution():
    coarse = np.zeros((1, 2), np.uint8)
    native = np.zeros((4, 8), np.uint8)
    known = native == 0
    for bad in (native.T, native[:, :-1], np.ma.array(native), native.astype(float)):
        with pytest.raises(ValueError):
            ink_detail_loss(coarse, bad, ink=known, known=known)
    for bad in (coarse == 0, native, np.ma.array(known)):
        with pytest.raises(ValueError):
            ink_detail_loss(coarse, native, ink=bad, known=known)
        with pytest.raises(ValueError):
            ink_detail_loss(coarse, native, ink=known, known=bad)


def test_threshold_uses_only_other_regions_and_keeps_highest_tie():
    # On the first row, picking the 200 alone and picking all four
    # tie at F1 = 2/3. On the second row only threshold 255 is perfect.
    scores = np.array([[[200, 20, 40, 60]], [[255, 255, 254, 0]]], np.uint8)
    ink = np.array([[[True, True, False, False]]] * 2)
    known = np.ones_like(ink)
    assert held_out_ink_thresholds(scores, ink=ink, known=known) == (255, 200)
    scores[0] = 0
    assert held_out_ink_thresholds(scores, ink=ink, known=known) == (255, 0)
    known[0] = False
    assert held_out_ink_thresholds(scores, ink=ink, known=known) == (255, None)
    known[0] = ink[0]
    assert held_out_ink_thresholds(scores, ink=ink, known=known) == (255, None)


def test_thresholds_match_direct_pooled_f1_on_uneven_support():
    from fractions import Fraction

    rng = np.random.default_rng(123)
    scores = rng.integers(0, 256, (5, 7, 6), dtype=np.uint8)
    ink = rng.random(scores.shape) < 0.4
    known = rng.random(scores.shape) < 0.8
    known[1, 2:] = False
    cutoffs = held_out_ink_thresholds(scores, ink=ink, known=known)
    for i, cutoff in enumerate(cutoffs):
        train = known.copy()
        train[i] = False
        y = ink[train]
        best = []
        for t in range(256):
            pred = scores[train] >= t
            best.append(
                (Fraction(2 * int((pred & y).sum()), int(pred.sum() + y.sum())), t)
            )
        assert cutoff == max(best)[1]


def test_threshold_requires_aligned_unmasked_region_stacks():
    a = np.zeros((2, 3, 4), np.uint8)
    mask = a > 0
    for bad in (a[0], a[:1], a[:, :0], a.astype(float), np.ma.array(a)):
        with pytest.raises(ValueError):
            held_out_ink_thresholds(bad, ink=mask, known=mask)
    for bad_mask in (mask[0], np.ma.array(mask), a):
        with pytest.raises(ValueError):
            held_out_ink_thresholds(a, ink=bad_mask, known=mask)
        with pytest.raises(ValueError):
            held_out_ink_thresholds(a, ink=mask, known=bad_mask)


def test_background_cutoff_excludes_test_region_and_keeps_whole_ties():
    scores = np.array([[[255, 255, 1, 0]], [[70, 40, 40, 20]]], np.uint8)
    bare = np.ones_like(scores, dtype=bool)
    # Exactly one false positive allowed. The first training region
    # requires calling nothing ink, even at the brightest possible byte.
    assert held_out_background_thresholds(scores, bare=bare, max_fp_percent=25) == (
        41,
        256,
    )
    bare[0] = False
    assert held_out_background_thresholds(scores, bare=bare, max_fp_percent=25) == (
        41,
        None,
    )


@pytest.mark.parametrize("limit", [0, 5, 10, 20, 50, 100])
def test_background_thresholds_match_direct_sweep_on_uneven_support(limit):
    rng = np.random.default_rng(411)
    scores = rng.integers(0, 256, (4, 7, 6), dtype=np.uint8)
    bare = rng.random(scores.shape) < 0.6
    bare[0, 1:] = False
    cutoffs = held_out_background_thresholds(scores, bare=bare, max_fp_percent=limit)
    for i, cutoff in enumerate(cutoffs):
        train = bare.copy()
        train[i] = False
        values = scores[train].astype(int)
        assert cutoff == next(
            t for t in range(257) if 100 * (values >= t).sum() <= limit * len(values)
        )


def test_background_threshold_requires_valid_percent_and_bare_mask():
    scores = np.zeros((2, 3, 4), np.uint8)
    bare = scores == 0
    for limit in (-1, 101, True, 0.1):
        with pytest.raises(ValueError):
            held_out_background_thresholds(scores, bare=bare, max_fp_percent=limit)
    for bad in (bare[0], np.ma.array(bare), scores):
        with pytest.raises(ValueError):
            held_out_background_thresholds(scores, bare=bad, max_fp_percent=10)
    with pytest.raises(ValueError):
        held_out_background_thresholds(scores[:1], bare=bare[:1], max_fp_percent=10)


def test_ink_limits_distinguish_transfer_failure_from_infeasibility():
    x = np.array([[190, 180, 180, 180, 0]], np.uint8)
    ink = np.array([[True, True, False, False, False]])
    known = np.ones_like(ink)

    def limits():
        return ink_cutoff_limits(
            x, ink=ink, known=known, max_fp_percent=33, min_recall_percent=50
        )

    assert limits() == (181, 190)
    x[0, 0] = 180
    assert limits() == (181, 180)
    known[0, 2:4] = False
    assert limits() == (1, 180)
    known[0, 4] = False
    assert limits() is None
    known[:] = ~ink
    assert limits() is None


@pytest.mark.parametrize(
    "fp, recall", [(0, 100), (100, 0), (10, 20), (33, 67), (50, 50)]
)
def test_ink_limits_match_all_inclusive_thresholds(fp, recall):
    rng = np.random.default_rng(92)
    for x in (
        rng.integers(256, size=(9, 13), dtype=np.uint8),
        np.array([[0, 255]], np.uint8),
    ):
        ink = np.indices(x.shape)[1] % 2 == 0
        known = np.ones_like(ink)
        limits = ink_cutoff_limits(
            x, ink=ink, known=known, max_fp_percent=fp, min_recall_percent=recall
        )
        assert limits is not None
        pos, neg = x[ink].astype(int), x[~ink].astype(int)
        low = min(t for t in range(257) if 100 * (neg >= t).sum() <= fp * len(neg))
        high = max(t for t in range(257) if 100 * (pos >= t).sum() >= recall * len(pos))
        assert limits == (low, high)


def test_ink_limits_require_percentages_and_aligned_maps():
    x = np.array([[0, 255]], np.uint8)
    ink, known = x > 0, x >= 0
    for bad in (-1, 101, True, 0.2):
        for fp, recall in ((bad, 50), (10, bad)):
            with pytest.raises(ValueError):
                ink_cutoff_limits(
                    x,
                    ink=ink,
                    known=known,
                    max_fp_percent=fp,
                    min_recall_percent=recall,
                )
    for scores, y, m in (
        (x[0], ink, known),
        (x, ink[0], known),
        (x, ink, np.ma.array(known)),
    ):
        with pytest.raises(ValueError):
            ink_cutoff_limits(
                scores, ink=y, known=m, max_fp_percent=10, min_recall_percent=20
            )


def test_offsets_keep_one_label_set_without_wrapping_or_moving_holes():
    before = np.arange(40, dtype=np.uint8).reshape(5, 8)
    after = np.random.default_rng(37).integers(0, 5, before.shape, dtype=np.uint8)
    support = np.ones_like(before, dtype=bool)
    support[1, 1] = False
    known = np.ones_like(support)
    known[2, 5] = False
    ink = before % 3 == 0
    results = ink_rank_offsets(
        before, after, ink=ink, known=known, support=support, radius=1
    )
    # Test every center and neighbor independently. Unknown neighbors with
    # valid CT are allowed, but an unsupported neighbor excludes the center.
    centers = [
        (y, x)
        for y, x in zip(*np.nonzero(known), strict=True)
        if 0 < y < 4 and 0 < x < 7 and support[y - 1 : y + 2, x - 1 : x + 2].all()
    ]
    labels = np.array([[ink[y, x] for y, x in centers]])
    assert set(results) == set(product(range(-1, 2), repeat=2))
    for (dy, dx), result in results.items():
        a, b = [
            np.array([[image[y + dy, x + dx] for y, x in centers]])
            for image in (before, after)
        ]
        assert result == ink_rank_changes(a, b, ink=labels, known=np.ones_like(labels))


def test_offset_zero_and_no_supported_pairs():
    image = np.array([[1, 0]], dtype=np.uint8)
    ink = image > 0
    known = np.ones_like(ink)
    for support, net in [(known, -1), (ink, None), (~known, None)]:
        result = ink_rank_offsets(
            image, 1 - image, ink=ink, known=known, support=support, radius=0
        )
        assert result[0, 0].net == net


@pytest.mark.parametrize("radius", [-1, True, 1.5, 2])
def test_offset_radius_must_leave_a_complete_window(radius):
    a = np.zeros((3, 5), np.uint8)
    mask = a == 0
    with pytest.raises(ValueError):
        ink_rank_offsets(a, a, ink=mask, known=mask, support=mask, radius=radius)


def test_single_checkpoint_uses_training_ink_for_ties():
    # On region 0, 101 and 220 both recover both positives with no
    # bare errors. The higher cutoff excludes the held-out score 150.
    # On region 1 only the second checkpoint separates the classes.
    a = np.array([[[220, 220, 100]], [[150, 150, 180]]], np.uint8)
    b = np.array([[[90, 90, 100]], [[210, 210, 180]]], np.uint8)
    ink = np.array([[[True, True, False]]] * 2)
    known = np.ones_like(ink)
    assert held_out_background_thresholds(a, bare=~ink, max_fp_percent=0)[1] == 101
    assert held_out_joint_thresholds(
        a, b, ink=ink, known=known, max_fp_percent=0, single_only=True
    ) == ((0, 210), (220, 0))


def test_joint_limit_keeps_ink_when_the_bare_errors_are_disjoint():
    # Each checkpoint alone puts one bare cell above both ink cells.
    a = np.array([[[120, 130, 240, 10]]] * 2, np.uint8)
    b = a[:, :, [0, 1, 3, 2]]
    ink = np.array([[[True, True, False, False]]] * 2)
    for scores in (a, b):
        assert held_out_background_thresholds(scores, bare=~ink, max_fp_percent=10) == (
            241,
            241,
        )

    assert held_out_joint_thresholds(
        a, b, ink=ink, known=np.ones_like(ink), max_fp_percent=10
    ) == ((120, 120), (120, 120))


def test_regional_target_trades_pooled_hits_for_two_training_passes():
    scores = np.zeros((3, 1, 10), np.uint8)
    scores[:, 0, 0] = 210
    scores[0, 0, 1:5] = [100, 100, 100, 120]
    ink = np.zeros_like(scores, dtype=bool)
    ink[:, 0, 0] = True
    ink[0, 0, 1:4] = True
    known = np.ones_like(ink)
    assert held_out_joint_thresholds(
        scores, scores, ink=ink, known=known, max_fp_percent=10
    )[2] == (100, 100)
    assert held_out_joint_thresholds(
        scores,
        scores,
        ink=ink,
        known=known,
        max_fp_percent=10,
        min_regional_recall_percent=20,
    )[2] == (210, 210)


def test_regional_target_ignores_missing_class_only_in_omitted_region():
    a = np.array([[[210, 5]]] * 3, np.uint8)
    ink = a > 100
    known = np.ones_like(ink)
    known[1, 0, 0] = False
    assert held_out_joint_thresholds(
        a,
        a,
        ink=ink,
        known=known,
        max_fp_percent=0,
        min_regional_recall_percent=100,
    ) == (None, (210, 210), None)
    for bad in (True, -1, 101, 1.5):
        with pytest.raises(ValueError):
            held_out_joint_thresholds(
                a,
                a,
                ink=ink,
                known=known,
                max_fp_percent=0,
                min_regional_recall_percent=bad,
            )


@pytest.mark.parametrize("target", [None, 0, 20, 100])
@pytest.mark.parametrize("limit", [0, 10, 50, 100])
@pytest.mark.parametrize("single_only", [False, True])
@pytest.mark.parametrize("per_region_fp", [False, True])
def test_joint_thresholds_match_direct_held_out_masks(
    limit, single_only, target, per_region_fp
):
    rng = np.random.default_rng(2933)
    shape = (4, 3, 6)
    a, b = rng.choice(np.array([0, 3, 128, 255], np.uint8), size=(2, *shape))
    known = rng.random(shape) > 0.25
    ink = rng.random(shape) > 0.5
    pairs = held_out_joint_thresholds(
        a,
        b,
        ink=ink,
        known=known,
        max_fp_percent=limit,
        single_only=single_only,
        min_regional_recall_percent=target,
        per_region_fp=per_region_fp,
    )
    for i, pair in enumerate(pairs):
        train = known.copy()
        train[i] = False
        # Highest tied cutoffs occur at observed scores or reject-all.
        options = []
        for x, y in product([0, 3, 128, 255, 256], repeat=2):
            if single_only and x and y:
                continue
            called = train & (a.astype(int) >= x) & (b.astype(int) >= y)
            tp = int((called & ink).sum())
            fp = int((called & ~ink).sum())
            if per_region_fp and any(
                100 * (called[j] & ~ink[j]).sum() > limit * (train[j] & ~ink[j]).sum()
                for j in range(len(a))
                if j != i
            ):
                continue
            if fp * 100 <= limit * int((train & ~ink).sum()):
                passes = 0
                if target is not None:
                    for j in range(len(a)):
                        if j == i:
                            continue
                        hit = (called[j] & ink[j]).sum()
                        false = (called[j] & ~ink[j]).sum()
                        passes += int(
                            100 * hit >= target * (train[j] & ink[j]).sum()
                            and 100 * false <= limit * (train[j] & ~ink[j]).sum()
                        )
                options.append((passes, tp, -fp, x, y))
        assert pair == max(options)[-2:]


def test_regional_cap_requires_bare_cells_only_in_calibration_regions():
    scores = np.array([[[1, 1, 1]], [[100, 110, 0]], [[210, 0, 0]]], np.uint8)
    ink = np.array([[[True, False, False]]] * 3)
    known = np.ones_like(ink)
    known[0, 0, 1:] = False
    # One false positive among two bare cells is exactly at the limit.
    assert held_out_joint_thresholds(
        scores, scores, ink=ink, known=known, max_fp_percent=50, per_region_fp=True
    ) == ((100, 100), None, None)
    with pytest.raises(ValueError, match="per_region_fp"):
        held_out_joint_thresholds(
            scores, scores, ink=ink, known=known, max_fp_percent=50, per_region_fp=1
        )


def test_joint_cutoffs_missing_class_reject_all_and_validation():
    a = np.full((3, 1, 2), 255, np.uint8)
    ink = np.array([[[True, False]], [[False, False]], [[False, False]]])
    known = np.ones_like(ink)
    assert held_out_joint_thresholds(a, a, ink=ink, known=known, max_fp_percent=0) == (
        None,
        (256, 256),
        (256, 256),
    )
    assert held_out_joint_thresholds(
        a, a, ink=ink, known=known, max_fp_percent=0, single_only=True
    ) == (None, (256, 0), (256, 0))
    with pytest.raises(ValueError, match="single_only"):
        held_out_joint_thresholds(
            a, a, ink=ink, known=known, max_fp_percent=0, single_only=1
        )
    with pytest.raises(ValueError, match="shapes"):
        held_out_joint_thresholds(a, a[:2], ink=ink, known=known, max_fp_percent=0)
    with pytest.raises(ValueError, match="byte"):
        held_out_joint_thresholds(
            a, np.ma.array(a), ink=ink, known=known, max_fp_percent=0
        )
    with pytest.raises(ValueError, match="boolean"):
        held_out_joint_thresholds(a, a, ink=ink, known=known[0], max_fp_percent=0)
    with pytest.raises(ValueError, match="percentage"):
        held_out_joint_thresholds(a, a, ink=ink, known=known, max_fp_percent=True)


def test_joint_tie_prefers_the_first_checkpoint_even_if_the_other_is_unused():
    # Both (200, 0) and (0, 240) recover one ink cell and no bare cells.
    # Accepting both ink cells would require accepting the bare cell.
    a = np.array([[[200, 0, 100]]] * 2, np.uint8)
    b = np.array([[[0, 240, 100]]] * 2, np.uint8)
    ink = np.array([[[True, True, False]]] * 2)
    assert held_out_joint_thresholds(
        a, b, ink=ink, known=np.ones_like(ink), max_fp_percent=0
    ) == ((200, 0), (200, 0))
    assert held_out_joint_thresholds(
        b, a, ink=ink, known=np.ones_like(ink), max_fp_percent=0
    ) == ((240, 0), (240, 0))


def test_regional_auc_can_fall_in_every_region_while_pooled_auc_rises():
    ink = np.array([[[1, 1, 1, 0]], [[1, 0, 0, 0]]], bool)
    before = np.array([[[20, 20, 20, 10]], [[120, 110, 110, 110]]], np.uint8)
    after = np.array([[[200] * 4], [[100] * 4]], np.uint8)
    known = np.ones_like(ink)
    old = regional_ink_auc(before, ink=ink, known=known)
    new = regional_ink_auc(after, ink=ink, known=known)
    assert old.within.auc == 1 and new.within.auc == 0.5
    assert old.between == (10, 1, 0) and new.between == (10, 9, 0)
    assert old.pooled.auc == 7 / 16 and new.pooled.auc == 12 / 16


def test_regional_auc_matches_direct_pairs_with_ties_and_uneven_masks():
    rng = np.random.default_rng(2933)
    scores = rng.choice(np.array([0, 1, 255], np.uint8), size=(4, 3, 5))
    ink = rng.random(scores.shape) > 0.6
    known = rng.random(scores.shape) > 0.3
    result = regional_ink_auc(scores, ink=ink, known=known)
    pos = np.argwhere(known & ink)
    neg = np.argwhere(known & ~ink)
    for group, same in zip(result, (True, False, None), strict=True):
        pairs = [
            (scores[tuple(i)], scores[tuple(j)])
            for i, j in product(pos, neg)
            if same is None or (i[0] == j[0]) == same
        ]
        assert group == (
            len(pairs),
            sum(x > y for x, y in pairs),
            sum(x == y for x, y in pairs),
        )
    assert result == regional_ink_auc(scores[::-1], ink=ink[::-1], known=known[::-1])


def test_regional_auc_single_class_regions_and_absent_pairs():
    scores = np.array([[[255]], [[255]]], np.uint8)
    ink = np.array([[[True]], [[False]]])
    known = np.ones_like(ink)
    result = regional_ink_auc(scores, ink=ink, known=known)
    assert result.within.auc is None
    assert result.between.auc == result.pooled.auc == 0.5
    known[0] = False
    assert all(g.auc is None for g in regional_ink_auc(scores, ink=ink, known=known))
    with pytest.raises(ValueError, match="byte"):
        regional_ink_auc(scores[0], ink=ink, known=known)
    with pytest.raises(ValueError, match="boolean"):
        regional_ink_auc(scores, ink=ink, known=known[0])


def test_regional_auc_pair_counts_can_exceed_32_bits():
    # Two small regions already give more than four billion comparisons.
    scores = np.zeros((2, 256, 256), np.uint8)
    scores[0] = 255
    ink = scores > 0
    result = regional_ink_auc(scores, ink=ink, known=np.ones_like(ink))
    assert result.between == result.pooled == (2**32, 2**32, 0)
    assert result.pooled.auc == 1


def test_nearby_reversal_hidden_by_within_region_auc():
    ink = np.array([[True, True, False, False]])
    known = np.ones_like(ink)
    before = np.array([[0, 2, 1, 3]], np.uint8)
    after = np.array([[3, 1, 2, 0]], np.uint8)
    assert ink_rank_changes(before, after, ink=ink, known=known).net == 0.5
    for image, expected in [(before, 1), (after, 0)]:
        result = nearby_ink_pairs(image, ink=ink, known=known, radius=1)
        assert result == (1, expected, 0)


def test_nearby_pairs_match_explicit_distances_on_strided_maps():
    rng = np.random.default_rng(2933)
    for h, w in [(1, 1), (5, 1), (3, 8), (7, 4)]:
        scores = rng.integers(0, 4, size=(h, w), dtype=np.uint8)[:, ::-1]
        ink = rng.random((h, w)) < 0.5
        known = rng.random((h, w)) < 0.8
        for radius in (1, 2, 4, 20):
            pairs = [
                (scores[y, x], scores[v, u])
                for (y, x), (v, u) in product(
                    np.argwhere(known & ink), np.argwhere(known & ~ink)
                )
                if abs(y - v) + abs(x - u) <= radius
            ]
            actual = nearby_ink_pairs(scores, ink=ink, known=known, radius=radius)
            assert actual == (
                len(pairs),
                sum(a > b for a, b in pairs),
                sum(a == b for a, b in pairs),
            )
            assert actual == nearby_ink_pairs(
                scores.T, ink=ink.T, known=known.T, radius=radius
            )


def test_nearby_pairs_exclude_wrap_and_unknown_endpoints():
    scores = np.array([[255, 0, 255]], np.uint8)
    ink = np.array([[True, False, False]])
    known = np.array([[True, False, True]])
    assert nearby_ink_pairs(scores, ink=ink, known=known, radius=1).auc is None
    assert nearby_ink_pairs(scores, ink=ink, known=known, radius=2).auc == 0.5


def test_nearby_pairs_reject_invalid_inputs():
    scores = np.zeros((2, 3), np.uint8)
    ink = scores > 0
    for radius in (True, 1.5, 0, -1):
        with pytest.raises(ValueError, match="radius"):
            nearby_ink_pairs(scores, ink=ink, known=ink, radius=radius)
    with pytest.raises(ValueError, match="byte"):
        nearby_ink_pairs(np.ma.array(scores), ink=ink, known=ink, radius=1)
    with pytest.raises(ValueError, match="boolean"):
        nearby_ink_pairs(scores, ink=ink, known=ink.T, radius=1)


def test_nearby_pairs_distinguish_shared_edges_from_diagonals():
    scores = np.array([[1, 0], [2, 1]], dtype=np.uint8)
    ink = np.array([[True, False], [False, False]])
    known = np.ones_like(ink)
    assert nearby_ink_pairs(scores, ink=ink, known=known, radius=1) == (2, 1, 0)
    assert nearby_ink_pairs(scores, ink=ink, known=known, radius=2) == (3, 1, 1)


def test_nearby_whole_map_counts_beyond_32_bits():
    scores = np.zeros((256, 1024), dtype=np.uint8)
    scores[::2] = 255
    ink = scores > 0
    known = np.ones_like(ink)
    assert nearby_ink_pairs(scores, ink=ink, known=known, radius=1278) == (
        2**34,
        2**34,
        0,
    )
    assert nearby_ink_pairs(scores, ink=ink, known=ink, radius=1277).auc is None


# --- review of #1302: the ink mask is checked as well as the known mask ---


def test_nearby_pairs_reject_a_mismatched_ink_mask():
    scores = np.zeros((2, 3), np.uint8)
    known = scores == 0
    for ink in (known.T, known.astype(np.uint8)):
        with pytest.raises(ValueError, match="boolean"):
            nearby_ink_pairs(scores, ink=ink, known=known, radius=1)


def test_joint_cutoff_tradeoff_exposes_cost_hidden_by_the_shared_ceiling():
    ink = np.array([[[True, False]], [[True, False]]])
    for bare, safe in [(220, 0), (20, 101**2 - 21**2)]:
        scores = np.array([[[100, 0]], [[0, bare]]], np.uint8)
        counts = joint_cutoff_tradeoff(
            scores,
            scores,
            ink=ink,
            known=np.ones_like(ink),
            max_fp_percent=10,
            min_recall_percent=20,
        )
        # Only region one can pass, for 0 < max(u, v) <= 100.
        assert counts[:, 1].sum() == 101**2 - 1
        assert counts[0, 1] == safe
        assert not counts[:, 2].any()


def test_joint_cutoff_tradeoff_retry_requires_the_same_region_to_pass():
    scores = np.array([[[100, 0]], [[0, 100]]], np.uint8)
    ink = np.array([[[True, False]], [[True, False]]])

    def count(a, retry=None):
        return joint_cutoff_tradeoff(
            a,
            a,
            ink=ink,
            known=np.ones_like(ink),
            max_fp_percent=10,
            min_recall_percent=20,
            retry=retry,
        )

    other = scores[::-1]
    original = count(scores)
    np.testing.assert_array_equal(original, count(other))
    np.testing.assert_array_equal(original, count(scores, (scores, scores)))
    assert original[1, 1] == 10200
    both = count(scores, (other, other))
    assert both[2, 0] == 10201
    assert not both[:, 1:].any()
    for bad in (scores.astype(float), np.ma.array(scores), scores.transpose(0, 2, 1)):
        with pytest.raises(ValueError):
            count(scores, (bad, scores))
        with pytest.raises(ValueError):
            count(scores, (scores, bad))


def test_same_cells_distinguishes_replaced_ink_hits_and_bare_calls():
    a = np.array([[[100, 0, 100, 0]]] * 2, np.uint8)
    ink = np.array([[[True, True, False, False]]] * 2)
    options = {
        "ink": ink,
        "known": np.ones_like(ink),
        "max_fp_percent": 50,
        "min_recall_percent": 50,
    }

    def count(other, same):
        return joint_cutoff_tradeoff(
            a, a, retry=(other, other), same_cells=same, **options
        )

    # Each input calls one ink and one bare cell per region for 0 < max(u,v) <= 100.
    original = count(a, False)
    assert original[0, 2] == 10200
    np.testing.assert_array_equal(original, count(a, True))
    for indices, violations in [
        ([1, 0, 2, 3], 0),
        ([0, 1, 3, 2], 2),
        ([1, 0, 3, 2], 2),
    ]:
        other = a[..., indices]
        np.testing.assert_array_equal(original, count(other, False))
        paired = count(other, True)
        assert not paired[:, 1:].any()
        assert paired[2, 0] == (10201 if violations else 1)

    with pytest.raises(ValueError, match="retry"):
        joint_cutoff_tradeoff(a, a, same_cells=True, **options)
    with pytest.raises(ValueError, match="boolean"):
        count(a, 1)


@pytest.mark.parametrize(
    ("with_retry", "same_cells"), [(False, False), (True, False), (True, True)]
)
@pytest.mark.parametrize("single", [False, True])
@pytest.mark.parametrize(("fp", "recall"), [(0, 0), (25, 50), (33, 67), (100, 100)])
def test_joint_cutoff_tradeoff_matches_direct_calls(
    single, fp, recall, with_retry, same_cells
):
    a = np.array(
        [[[0, 11, 255, 11, 0, 11, 255, 11]], [[255, 200, 11, 0, 0, 255, 11, 11]]],
        np.uint8,
    )
    b = a[..., ::-1]
    ink = np.zeros_like(a, bool)
    ink[..., :4] = True
    known = np.ones_like(ink)
    known[0, 0, 0] = known[1, 0, -1] = False
    actual = joint_cutoff_tradeoff(
        a,
        b,
        ink=ink,
        known=known,
        max_fp_percent=fp,
        min_recall_percent=recall,
        single_only=single,
        retry=(b, a) if with_retry else None,
        same_cells=same_cells,
    )
    cut = np.arange(257)

    def calls_for(x, y):
        calls = (x >= cut[:, None, None, None, None]) & (y >= cut[:, None, None, None])
        if single:
            calls = calls[(cut[:, None] == 0) | (cut == 0)]
        return calls

    def classify(hits, bare):
        tp = (hits & known & ink).sum(axis=(-2, -1))
        errors = (bare & known & ~ink).sum(axis=(-2, -1))
        over = 100 * errors > fp * np.array([4, 3])
        return over, ~over & (100 * tp >= recall * np.array([3, 4]))

    original = calls_for(a, b)
    other = calls_for(b, a)
    over, passed = classify(original, original)
    if same_cells:
        over, passed = classify(original & other, original | other)
    elif with_retry:
        other_over, other_passed = classify(other, other)
        over |= other_over
        passed &= other_passed
    expected = np.zeros((3, 3), int)
    for v, s in product(range(3), repeat=2):
        expected[v, s] = np.sum((over.sum(-1) == v) & (passed.sum(-1) == s))
    np.testing.assert_array_equal(actual, expected)


def test_joint_cutoff_tradeoff_requires_aligned_regions_and_known_classes():
    a = np.array([[[0, 1]], [[1, 0]]], np.uint8)
    ink = a > 0
    known = np.ones_like(ink)

    def run(b=a, mask=known, single=False):
        return joint_cutoff_tradeoff(
            a,
            b,
            ink=ink,
            known=mask,
            max_fp_percent=10,
            min_recall_percent=20,
            single_only=single,
        )

    for label in (True, False):
        mask = known.copy()
        mask[1] = ink[1] == label
        assert run(mask=mask) is None
    with pytest.raises(ValueError, match="shapes"):
        run(a.transpose(0, 2, 1))
    with pytest.raises(ValueError, match="boolean"):
        run(mask=known.astype(int))
    with pytest.raises(ValueError, match="boolean"):
        run(single=1)


def test_joint_cutoff_mask_regions_can_require_incompatible_pairs():
    ink = np.array([[True, False, False]])
    grids = []
    for low in (10, 120):
        # Each map alone ranks a different bare cell above ink.
        first = np.array([[low + 50, low, 240]], np.uint8)
        second = first[:, [0, 2, 1]]
        grid = joint_cutoff_mask(
            first,
            second,
            ink=ink,
            known=np.ones_like(ink),
            max_fp_percent=10,
            min_recall_percent=20,
        )
        expected = np.zeros((257, 257), bool)
        expected[low + 1 : low + 51, low + 1 : low + 51] = True
        np.testing.assert_array_equal(grid, expected)
        grids.append(grid)
    assert not (grids[0] & grids[1]).any()


@pytest.mark.parametrize(("fp", "recall"), [(0, 0), (25, 50), (33, 67), (100, 100)])
def test_joint_cutoff_mask_matches_direct_calls(fp, recall):
    a = np.array([[0, 11, 255, 0], [11, 11, 200, 255]], np.uint8)
    b = np.array([[255, 11, 0, 1], [11, 0, 255, 255]], np.uint8)
    ink = np.array([[True] * 4, [False] * 4])
    known = np.ones_like(ink)
    known[0, 3] = False
    grid = joint_cutoff_mask(
        a,
        b,
        ink=ink,
        known=known,
        max_fp_percent=fp,
        min_recall_percent=recall,
    )
    cut = np.arange(257)[:, None, None]
    u, v = a >= cut, b >= cut
    calls = u[:, None] & v[None, :]
    tp = (calls & known & ink).sum(axis=(2, 3))
    errors = (calls & known & ~ink).sum(axis=(2, 3))
    np.testing.assert_array_equal(
        grid, (100 * tp >= 3 * recall) & (100 * errors <= 4 * fp)
    )


def test_joint_cutoff_mask_requires_both_classes_and_aligned_scores():
    scores = np.array([[1, 2]], np.uint8)
    ink = np.array([[True, False]])

    def check(second, known, limit=10):
        return joint_cutoff_mask(
            scores,
            second,
            ink=ink,
            known=known,
            max_fp_percent=limit,
            min_recall_percent=20,
        )

    for mask in (ink, ~ink):
        assert check(scores, mask) is None
    with pytest.raises(ValueError):
        check(scores.T, ink)
    with pytest.raises(ValueError):
        check(scores, ink, True)


# --- review of #1312: the recall target is checked like the error budget ---


@pytest.mark.parametrize("recall", [-1, 101, True, 50.0])
def test_joint_cutoff_mask_rejects_an_invalid_recall_target(recall):
    scores = np.array([[1, 2]], np.uint8)
    ink = np.array([[True, False]])
    with pytest.raises(ValueError, match="integer percentage"):
        joint_cutoff_mask(
            scores,
            scores,
            ink=ink,
            known=np.ones_like(ink),
            max_fp_percent=10,
            min_recall_percent=recall,
        )


def test_call_patterns_reveal_offsetting_changes():
    before = np.array([[[90, 90, 210]], [[150, 150, 150]]], np.uint8)
    after = np.array([[[120, 210, 90]], [[150, 150, 150]]], np.uint8)
    counts = ink_call_patterns(
        before,
        after,
        before_cutoffs=(100, 150),
        after_cutoffs=(200, 150),
        mask=np.ones((1, 3), bool),
    )
    # Both final and original masks call one cell, but different ones.
    assert counts[0, 1, 0, 0] == 1  # New call undone by recalibration.
    assert counts[0, 1, 0, 1] == 1
    assert counts[1, 0, 1, 0] == 1
    assert counts.sum() == 3


@pytest.mark.parametrize(
    "old,new", [((0, 256), (255, 0)), ((2, 1), (1, 2)), ((0, 0), (256, 256))]
)
def test_call_patterns_match_individual_scores(old, new):
    values = np.array(list(product([0, 1, 2, 255], repeat=4)), np.uint8)
    a, b = values[:, :2].T.reshape(2, 16, 16), values[:, 2:].T.reshape(2, 16, 16)
    mask = np.arange(256).reshape(16, 16) % 3 != 0
    expected = np.zeros((2,) * 4, dtype=int)
    for x, y, keep in zip(values[:, :2], values[:, 2:], mask.flat, strict=True):
        if keep:
            calls = tuple(
                int(int(m[0]) >= u and int(m[1]) >= v)
                for u, v in (old, new)
                for m in (x, y)
            )
            expected[calls] += 1
    got = ink_call_patterns(a, b, before_cutoffs=old, after_cutoffs=new, mask=mask)
    np.testing.assert_array_equal(got, expected)
    assert not ink_call_patterns(
        a, b, before_cutoffs=old, after_cutoffs=new, mask=mask & False
    ).any()


@pytest.mark.parametrize("bad", [None, (0,), (-1, 0), (0, 257), (False, 0), (0, 1.5)])
def test_call_patterns_reject_bad_cutoffs(bad):
    a = np.zeros((2, 2, 3), np.uint8)
    for left, right in ((bad, (0, 1)), ((0, 1), bad)):
        with pytest.raises(ValueError):
            ink_call_patterns(
                a, a, before_cutoffs=left, after_cutoffs=right, mask=a[0] == 0
            )


def test_call_patterns_require_aligned_maps_and_mask():
    a = np.zeros((2, 2, 3), np.uint8)
    mask = a[0] == 0
    for other, keep in [
        (a[:, :, :1], mask),
        (a.astype(float), mask),
        (a, mask.T),
        (a, a[0]),
    ]:
        with pytest.raises(ValueError):
            ink_call_patterns(
                a, other, before_cutoffs=(0, 1), after_cutoffs=(1, 0), mask=keep
            )


# --- review of #1331: refusals name the cutoff pair or the mask ---
@pytest.mark.parametrize("bad", [(), (0,), (0, 1, 2)])
def test_call_patterns_name_a_cutoff_pair_of_the_wrong_length(bad):
    a = np.zeros((2, 2, 3), np.uint8)
    with pytest.raises(ValueError, match="expected two integer cutoffs from 0 to 256"):
        ink_call_patterns(
            a, a, before_cutoffs=bad, after_cutoffs=(0, 1), mask=a[0] == 0
        )


def test_call_patterns_refuse_a_masked_or_listed_mask():
    a = np.zeros((2, 2, 3), np.uint8)
    keep = a[0] == 0
    hidden = np.zeros_like(keep)
    hidden[0, 0] = True
    for mask in (np.ma.masked_array(keep, mask=hidden), keep.tolist()):
        with pytest.raises(ValueError, match="expected one aligned unmasked boolean"):
            ink_call_patterns(
                a, a, before_cutoffs=(0, 1), after_cutoffs=(1, 0), mask=mask
            )


def test_deleting_calibration_region_can_change_remaining_test_call():
    a = np.array([[[150, 90]], [[100, 40]], [[200, 50]]], np.uint8)
    ink = np.array([[[True, False]]] * 3)
    opts = {"ink": ink, "known": np.ones_like(ink), "max_fp_percent": 0}
    assert held_out_joint_thresholds(a, a, **opts)[0] == (100, 100)
    assert leave_two_out_joint_thresholds(a, a, **opts) == {
        (0, 1): (200, 200),
        (0, 2): (100, 100),
        (1, 2): (150, 150),
    }


@pytest.mark.parametrize("cap", [0, 10, 100])
def test_each_pair_matches_deleting_a_region_before_cross_validation(cap):
    rng = np.random.default_rng(2933)
    a, b = rng.integers(0, 8, size=(2, 5, 3, 4), dtype=np.uint8)
    ink = rng.random(a.shape) < 0.5
    known = rng.random(a.shape) < 0.8
    pairs = leave_two_out_joint_thresholds(
        a, b, ink=ink, known=known, max_fp_percent=cap
    )
    assert len(pairs) == 10
    for deleted in range(5):
        keep = np.arange(5) != deleted
        fits = held_out_joint_thresholds(
            a[keep], b[keep], ink=ink[keep], known=known[keep], max_fp_percent=cap
        )
        for test, cut in zip(np.flatnonzero(keep), fits, strict=True):
            assert pairs[min(test, deleted), max(test, deleted)] == cut


def test_pair_calibration_needs_both_classes_and_a_training_region():
    scores = np.full((3, 1, 2), 255, np.uint8)
    ink = np.array([[[True, False]], [[True, True]], [[False, False]]])
    known = np.ones_like(ink)
    assert leave_two_out_joint_thresholds(
        scores, scores, ink=ink, known=known, max_fp_percent=0
    ) == {(0, 1): None, (0, 2): None, (1, 2): (256, 256)}
    with pytest.raises(ValueError, match="three"):
        leave_two_out_joint_thresholds(
            scores[:2], scores[:2], ink=ink[:2], known=known[:2], max_fp_percent=10
        )


def test_retuning_recovers_ink_across_a_score_scale_change():
    old = np.array([[200, 150]], dtype=np.uint8)
    new = np.array([[100, 50]], dtype=np.uint8)
    ink = np.array([[True, False]])
    known = np.ones_like(ink)
    options = {
        "ink": ink,
        "known": known,
        "max_fp_percent": 0,
        "min_recall_percent": 100,
    }
    assert not (
        joint_cutoff_mask(old, old, **options) & joint_cutoff_mask(new, new, **options)
    ).any()
    assert retuned_ink_feasible(old, old, retry=(new, new), **options)
    assert retuned_ink_feasible(old, old, retry=(new, new), single_only=True, **options)
    assert (
        retuned_ink_feasible(old, old, retry=(new, new), **{**options, "known": ink})
        is None
    )
    with pytest.raises(ValueError, match="single_only"):
        retuned_ink_feasible(old, old, retry=(new, new), single_only=1, **options)
    with pytest.raises(ValueError, match="retry"):
        retuned_ink_feasible(old, old, retry=(new,), **options)
    with pytest.raises(ValueError, match="mask|shape"):
        retuned_ink_feasible(old, old, retry=(new.T, new.T), **options)


@pytest.mark.parametrize("single", [False, True])
def test_retuning_matches_direct_independent_calls(single):
    rng = np.random.default_rng(2933)
    ink = np.array([[True] * 4 + [False] * 5])
    known = np.array([[True] * 8 + [False]])
    # All distinct decisions, including accepting all and rejecting all.
    levels = [0, 1, 101, 256]
    grid = [(u, v) for u, v in product(levels, repeat=2) if not single or u * v == 0]

    def calls(x, y):
        return np.array([(x.astype(int) >= u) & (y.astype(int) >= v) for u, v in grid])

    for cap, recall in [(0, 0), (100, 100), (0, 25), (25, 50), (49, 51), (50, 50)]:
        for _ in range(5):
            a, b, c, d = rng.choice([0, 100, 255], size=(4, 1, 9)).astype(np.uint8)
            x, y = calls(a, b)[:, None], calls(c, d)[None]
            hits = ((x & y) & ink & known).sum((-2, -1))
            errors = ((x | y) & ~ink & known).sum((-2, -1))
            expected = bool(
                ((100 * hits >= 4 * recall) & (100 * errors <= 4 * cap)).any()
            )
            assert (
                retuned_ink_feasible(
                    a,
                    b,
                    retry=(c, d),
                    ink=ink,
                    known=known,
                    max_fp_percent=cap,
                    min_recall_percent=recall,
                    single_only=single,
                )
                is expected
            )
