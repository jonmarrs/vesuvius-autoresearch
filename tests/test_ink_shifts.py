"""Circular displacement controls for thresholded ink maps."""

import numpy as np
import pytest

from repro.sota_data.ink_agreement import ink_shift_counts


@pytest.mark.parametrize("shape", [(1, 1), (1, 7), (6, 1), (5, 8), (6, 9)])
def test_every_displacement_matches_rolling_only_the_decisions(shape):
    rng = np.random.default_rng(2933)
    calls, ink, known = rng.random((3, *shape)) < 0.5
    hits, errors = ink_shift_counts(calls, ink=ink, known=known)
    assert hits.shape == errors.shape == shape
    assert hits.dtype == errors.dtype == np.int64
    for offset in np.ndindex(shape):
        scored = np.roll(calls, offset, axis=(0, 1)) & known
        assert hits[offset] == (scored & ink).sum()
        assert errors[offset] == (scored & ~ink).sum()


def test_call_over_unknown_label_can_move_onto_either_class():
    calls = np.array([[True, False, False]])
    ink = np.array([[True, True, False]])
    known = np.array([[False, True, True]])
    hits, errors = ink_shift_counts(calls, ink=ink, known=known)
    np.testing.assert_array_equal(hits, [[0, 1, 0]])
    np.testing.assert_array_equal(errors, [[0, 0, 1]])


@pytest.mark.parametrize("value", [False, True])
def test_constant_maps_and_absent_class(value):
    calls = np.full((9, 11), value)
    ink = np.zeros_like(calls)
    hits, errors = ink_shift_counts(calls, ink=ink, known=~ink)
    assert not hits.any()
    assert (errors == int(value) * calls.size).all()


def test_shift_counts_require_aligned_nonempty_boolean_maps():
    mask = np.ones((3, 4), bool)
    for bad in (mask[0], mask[:0], mask.T, mask.astype(np.uint8), np.ma.array(mask)):
        for key in ("calls", "ink", "known"):
            args = {"calls": mask, "ink": mask, "known": mask}
            args[key] = bad
            with pytest.raises(ValueError):
                ink_shift_counts(**args)


def test_shift_counts_reject_ambiguous_rounding(monkeypatch):
    mask = np.ones((2, 3), bool)
    monkeypatch.setattr(np.fft, "irfft2", lambda *a, **kw: np.full(mask.shape, 0.5))
    with pytest.raises(FloatingPointError, match="ambiguous"):
        ink_shift_counts(mask, ink=mask, known=mask)
