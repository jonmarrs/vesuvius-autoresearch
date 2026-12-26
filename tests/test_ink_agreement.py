"""Signed comparisons of saved prediction changes across checkpoints."""

import numpy as np
import pytest

from repro.sota_data.ink_agreement import change_agreement, shared_ink_contrast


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
