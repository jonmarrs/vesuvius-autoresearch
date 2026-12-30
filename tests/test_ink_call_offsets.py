"""Compare the same labeled cells when sampling nearby binary ink calls."""

from itertools import product

import numpy as np
import pytest

from repro.sota_data.ink_agreement import ink_call_offsets


def test_equal_hit_counts_hide_a_swap():
    calls = np.zeros((3, 4), bool)
    calls[1, 1:4] = [True, False, True]
    ink = np.ones_like(calls)
    shifts = ink_call_offsets(calls, ink=ink, known=ink, support=ink, radius=1)
    np.testing.assert_array_equal(shifts[0, 0][1], [[1, 0], [0, 1]])
    np.testing.assert_array_equal(shifts[0, 1][1], [[0, 1], [1, 0]])
    assert not shifts[0, 1][0].any()


@pytest.mark.parametrize("radius", [0, 1, 2])
def test_all_offsets_match_direct_sampling_without_wrap(radius):
    rng = np.random.default_rng(2933)
    calls, ink, known = rng.random((3, 9, 12)) < 0.6
    support = np.ones_like(calls)
    support[2, 4] = False
    result = ink_call_offsets(
        calls, ink=ink, known=known, support=support, radius=radius
    )
    offsets = list(product(range(-radius, radius + 1), repeat=2))
    assert set(result) == set(offsets)
    expected = {o: np.zeros((2, 2, 2), dtype=np.int64) for o in offsets}
    for y, x in zip(*np.nonzero(known), strict=True):
        if not all(
            0 <= y + i < 9 and 0 <= x + j < 12 and support[y + i, x + j]
            for i, j in offsets
        ):
            continue
        for dy, dx in offsets:
            expected[dy, dx][
                int(ink[y, x]), int(calls[y, x]), int(calls[y + dy, x + dx])
            ] += 1
    for o in offsets:
        np.testing.assert_array_equal(result[o], expected[o])


def test_neighbor_needs_support_but_no_class_label():
    known = np.zeros((3, 3), bool)
    known[1, 1] = True
    calls = ~known
    support = np.ones_like(calls)
    assert (
        ink_call_offsets(calls, ink=calls, known=known, support=support, radius=1)[
            1, -1
        ][0, 0, 1]
        == 1
    )
    support[0, 2] = False
    result = ink_call_offsets(calls, ink=calls, known=known, support=support, radius=1)
    assert len(result) == 9 and not any(v.any() for v in result.values())


def test_only_aligned_binary_maps_and_complete_windows():
    mask = np.ones((3, 4), bool)
    for bad in (mask[0], mask[:0], mask.T, mask.astype(np.uint8), np.ma.array(mask)):
        for k in ("calls", "ink", "known", "support"):
            args = {"calls": mask, "ink": mask, "known": mask, "support": mask}
            args[k] = bad
            with pytest.raises(ValueError):
                ink_call_offsets(**args, radius=0)
    for r in (True, 1.5, -1, 2):
        with pytest.raises(ValueError):
            ink_call_offsets(mask, ink=mask, known=mask, support=mask, radius=r)


# --- review of #1363: a list of calls with aligned labels ---
def test_call_offsets_refuse_a_list_of_calls_with_aligned_labels():
    labels = np.ones((1, 3), bool)
    with pytest.raises(ValueError, match="nonempty 2D region"):
        ink_call_offsets(
            [[True, False, True]], ink=labels, known=labels, support=labels, radius=0
        )
