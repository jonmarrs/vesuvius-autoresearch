"""A label-informed bound on rejecting whole detections."""

from itertools import product

import pytest

from repro.sota_data.ink_agreement import ink_removal_frontier


def test_area_histograms_cannot_bound_arbitrary_review():
    # Two equal-size detections with two hits and two false calls in total.
    assert ink_removal_frontier([(2, 0), (0, 2)]) == [(0, 2)]
    assert ink_removal_frontier([(1, 1), (1, 1)]) == [(0, 0), (1, 1), (2, 2)]


def test_best_ratio_first_can_lose_to_two_other_detections():
    # With a budget of four hits the first detection removes only five
    # false positives. Rejecting both smaller detections removes six.
    assert ink_removal_frontier([(3, 5), (2, 3), (2, 3)]) == [
        (0, 0),
        (2, 3),
        (3, 5),
        (4, 6),
        (5, 8),
        (7, 11),
    ]


def test_empty_unscored_and_pure_ink_detections():
    assert ink_removal_frontier([]) == [(0, 0)]
    assert ink_removal_frontier([(0, 0), (4, 0), (0, 3)]) == [(0, 3)]


def test_against_all_subsets_with_ties_and_duplicate_counts():
    for counts in product(list(product(range(3), repeat=2)), repeat=3):
        options = {
            (
                sum(h * k for (h, _), k in zip(counts, take, strict=True)),
                sum(f * k for (_, f), k in zip(counts, take, strict=True)),
            )
            for take in product((0, 1), repeat=len(counts))
        }
        expected = sorted(
            (h, f)
            for h, f in options
            if not any(a <= h and b >= f and (a, b) != (h, f) for a, b in options)
        )
        assert ink_removal_frontier(iter(counts)) == expected


@pytest.mark.parametrize("bad", [-1, 0.5, True, "3"])
def test_reject_invalid_counts(bad):
    for item in [(0, bad), (bad, 0)]:
        with pytest.raises(ValueError):
            ink_removal_frontier([item])
