"""Check dense retry crops against explicit flat patch schedules."""

import pytest

from repro.sota_data.ink_roi import dense_roi_crop


def test_keep_boundary_patch_even_when_the_count_and_first_start_match():
    roi = (310, 410, 128, 384)
    crop, local = dense_roi_crop((500, 512), roi, patch_size=128, stride=64)
    assert crop == (192, 500, 64, 448)
    assert local == (118, 218, 64, 320)


def test_all_small_intervals_preserve_the_exact_contributing_patches():
    def schedule(n, lo, hi, p, s, offset=0):
        starts = list(range(0, n - p + 1, s))
        last = max(0, n - p)
        if not starts or starts[-1] != last:
            starts.append(last)
        return [(offset + x, min(p, n)) for x in starts if x < hi and x + p > lo]

    for n in range(1, 14):
        for p in range(1, 8):
            for s in range(1, p + 1):
                for lo in range(n):
                    for hi in range(lo + 1, n + 1):
                        expected = schedule(n, lo, hi, p, s)
                        crop, local = dense_roi_crop(
                            (n, n), (lo, hi) * 2, patch_size=p, stride=s
                        )
                        a, b = crop[:2]
                        assert crop == (expected[0][0], sum(expected[-1])) * 2
                        assert local == (lo - a, hi - a) * 2
                        assert schedule(b - a, *local[:2], p, s, a) == expected


@pytest.mark.parametrize(
    "roi,p,s",
    [
        ((0, 0, 1, 2), 4, 2),
        ((0, 1, -1, 2), 4, 2),
        ((0, 1, 0, 9), 4, 2),
        ((0, 1, 0, 2), 4, 5),
        ((0, 1, 0, 2), 4, 0),
        ((0, 1, 0, 2), 4, True),
        ((0, 1.5, 0, 2), 4, 1),
    ],
)
def test_refuse_invalid_bounds_or_grid(roi, p, s):
    with pytest.raises(ValueError):
        dense_roi_crop((8, 8), roi, patch_size=p, stride=s)
