"""Check dense retry crops against explicit flat patch schedules."""

from itertools import combinations, product

import numpy as np
import pytest

from repro.sota_data.ink_roi import (
    check_roi_pair,
    dense_patch_count,
    dense_roi_crop,
    occupancy_patch_bounds,
    omitted_patch_signal,
    same_dense_roi_grid,
    unique_roi_pixels,
)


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
                        assert (
                            dense_patch_count(
                                (n, n), (lo, hi) * 2, patch_size=p, stride=s
                            )
                            == len(expected) ** 2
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
    with pytest.raises(ValueError):
        dense_patch_count((8, 8), roi, patch_size=p, stride=s)


def test_dense_count_includes_both_flush_edges_without_enumerating_the_grid():
    # One extra pixel in each axis forces an additional start on each.
    assert dense_patch_count((513, 257), patch_size=128, stride=64) == 8 * 4
    assert dense_patch_count((10**18 + 1, 1), patch_size=2, stride=2) == 5 * 10**17 + 1


def test_dense_count_distinguishes_parent_roi_from_isolated_crop():
    assert (
        dense_patch_count((1024, 1024), (256, 768, 256, 768), patch_size=128, stride=64)
        == 81
    )
    assert dense_patch_count((512, 512), patch_size=128, stride=64) == 49


def _pair():
    shared = {
        "input": "segment/volume.zarr",
        "input_resolution": "2",
        "parent_shape_yx": [128, 128],
        "roi_row_start_stop_col_start_stop": [0, 128, 0, 128],
        "parent_grid_retained": True,
        "patch_size": 128,
        "stride": 128,
        "blend_mode": "constant",
    }
    return (
        dict(shared, direction="forward", layer_indices=list(range(24, 41))),
        dict(shared, direction="reverse", layer_indices=list(range(40, 23, -1))),
    )


def test_folder_retry_requires_both_directions_to_read_the_requested_planes():
    f, r = _pair()
    old_f = dict(f, layer_indices=list(range(17)))
    old_r = dict(r, layer_indices=list(range(16, -1, -1)))
    check_roi_pair(f, r, expected_layers=range(24, 41))
    for before, after in ((old_f, r), (f, old_r), (old_f, old_r)):
        with pytest.raises(ValueError, match="layer_indices"):
            check_roi_pair(before, after, expected_layers=range(24, 41))


@pytest.mark.parametrize("field", list(_pair()[0]))
def test_folder_retry_refuses_missing_metadata(field):
    f, r = _pair()
    del f[field]
    del r[field]
    with pytest.raises(ValueError, match=field):
        check_roi_pair(f, r, expected_layers=range(24, 41))


@pytest.mark.parametrize(
    "field,value",
    [
        ("direction", "forward"),
        ("input_resolution", "0"),
        ("input", "other.zarr"),
        ("stride", 64),
        ("parent_grid_retained", 1),
        ("roi_row_start_stop_col_start_stop", [0, 100, 0, 128]),
        ("layer_indices", list(range(24, 41))),
        ("layer_indices", [40.0, *range(39, 23, -1)]),
    ],
)
def test_folder_retry_refuses_inconsistent_directions(field, value):
    f, r = _pair()
    r[field] = value
    with pytest.raises(ValueError, match=field):
        check_roi_pair(f, r, expected_layers=range(24, 41))


@pytest.mark.parametrize(
    "layers", [range(0), range(-1, 2), range(3, 0, -1), range(0, 4, 2)]
)
def test_folder_retry_requires_an_independent_source_window(layers):
    with pytest.raises(ValueError, match="expected_layers"):
        check_roi_pair(*_pair(), expected_layers=layers)


@pytest.mark.parametrize(
    "start, stop, expected",
    [(0, 512, True), (64, 448, True), (96, 480, False), (128, 384, False)],
)
def test_same_requested_area_can_have_a_different_parent_grid(start, stop, expected):
    assert (
        same_dense_roi_grid(
            (512, 512),
            (128, 384) * 2,
            extract=(start, stop) * 2,
            local_roi=(128 - start, 384 - start) * 2,
            patch_size=128,
            stride=64,
        )
        is expected
    )


def test_extract_grid_matches_explicit_starts_including_the_last_patch():
    def origins(lo, hi, start, stop):
        last = max(lo, hi - patch)
        return {
            (x, min(x + patch, hi))
            for x in [*range(lo, last, step), last]
            if x < stop and x + patch > start
        }

    for n, patch in product(range(1, 9), range(1, 6)):
        for step in range(1, patch + 1):
            for lo, hi in combinations(range(n + 1), 2):
                for start, stop in combinations(range(lo, hi + 1), 2):
                    expected = origins(0, n, start, stop) == origins(
                        lo, hi, start, stop
                    )
                    actual = same_dense_roi_grid(
                        (n, 10),
                        (start, stop, 2, 7),
                        extract=(lo, hi, 0, 10),
                        local_roi=(start - lo, stop - lo, 2, 7),
                        patch_size=patch,
                        stride=step,
                    )
                    assert actual is expected


def test_same_patches_do_not_excuse_a_shifted_roi():
    assert not same_dense_roi_grid(
        (512, 512),
        (130, 380, 130, 380),
        extract=(64, 448, 64, 448),
        local_roi=(66, 316, 67, 317),
        patch_size=128,
        stride=64,
    )


@pytest.mark.parametrize(
    "extract", [(-1, 7, 0, 8), (0, 9, 0, 8), (False, 8, 0, 8), (0, 8, 0, 8.0)]
)
def test_extract_must_be_in_parent_pixels(extract):
    with pytest.raises(ValueError):
        same_dense_roi_grid(
            (8, 8),
            (1, 6, 1, 6),
            extract=extract,
            local_roi=(1, 6, 1, 6),
            patch_size=4,
            stride=2,
        )


def test_scan_bounds_keep_known_hits_and_include_only_possible_extras():
    # Four disjoint patches. One has a hit, one is unknown, two are empty.
    scan = np.zeros((4, 4), dtype=bool)
    scan[0, 0] = scan[3, 3] = True
    known = np.ones_like(scan)
    known[0, 1] = known[3, 3] = False
    assert occupancy_patch_bounds(
        (8, 8), scan, known=known, patch_size=4, stride=4
    ) == (1, 2)
    assert occupancy_patch_bounds(
        (8, 8), scan, known=np.ones_like(scan), patch_size=4, stride=4
    ) == (2, 2)


def test_scan_bounds_match_all_completions_on_small_parent_grids():
    def origins(n, p, s):
        last = max(n - p, 0)
        return sorted(set(range(0, last + 1, s)) | {last})

    for shape in [(3, 2), (5, 7), (8, 11)]:
        h, w = shape
        for patch, step in [(3, 1), (4, 3), (5, 5)]:
            known = np.array([[True, False, True], [False, True, False]])
            scan = np.array([[False, False, True], [False, False, False]])
            for roi in [None, (h - 1, h, w - 1, w), (1, h, 0, 1)]:
                top, bottom, left, right = roi or (0, h, 0, w)
                sy, sx = max(1, round(h / 2)), max(1, round(w / 3))
                counts = []
                for fill in product([False, True], repeat=3):
                    mask = scan.copy()
                    mask[~known] = fill
                    expanded = mask.repeat(sy, 0).repeat(sx, 1)
                    counts.append(
                        sum(
                            int(
                                expanded[
                                    y : min(y + patch, h), x : min(x + patch, w)
                                ].any()
                            )
                            for y in origins(h, patch, step)
                            for x in origins(w, patch, step)
                            if y < bottom
                            and y + patch > top
                            and x < right
                            and x + patch > left
                        )
                    )
                assert occupancy_patch_bounds(
                    shape, scan, roi, known=known, patch_size=patch, stride=step
                ) == (min(counts), max(counts))


def test_oversized_patch_is_clipped_before_indexing_the_scan():
    scan = np.ones((2, 2), dtype=bool)
    assert occupancy_patch_bounds(
        (4, 4), scan, known=scan, patch_size=2**64, stride=2
    ) == (1, 1)


def test_scan_bounds_require_aligned_boolean_grids():
    scan = np.ones((2, 3), dtype=bool)
    for bad in [
        scan.T,
        scan[:0],
        scan.ravel(),
        scan.astype(int),
        np.ma.array(scan),
        None,
    ]:
        with pytest.raises(ValueError):
            occupancy_patch_bounds((8, 9), bad, known=scan, patch_size=3, stride=2)
        with pytest.raises(ValueError):
            occupancy_patch_bounds((8, 9), scan, known=bad, patch_size=3, stride=2)


def test_omitted_signal_counts_distinct_hits_and_retained_overlap():
    signal = np.array([[1, 0, 1, 0, 1], [0, 1, 0, 1, 0], [0, 0, 1, 1, 0]], dtype=bool)
    original = signal.copy()
    grid = set(product(range(2), range(4)))
    hits = set(zip(*np.nonzero(signal), strict=True))

    def points(origin):
        y, x = origin
        return {(y + r, x + c) for r, c in product(range(2), repeat=2)} & hits

    for count in range(len(grid) + 1):
        for sample in combinations(grid, count):
            omitted = set(sample)
            scheduled = grid - omitted
            lost = set().union(*map(points, omitted))
            retained = set().union(*map(points, scheduled))
            assert omitted_patch_signal(
                signal, omitted=omitted, scheduled=scheduled, patch_size=2
            ) == (
                sum(bool(points(p)) for p in omitted),
                len(lost),
                len(lost - retained),
            )
    np.testing.assert_array_equal(signal, original)


def test_omitted_signal_uses_only_the_checked_area_and_clips_small_inputs():
    signal = np.array([[False, False, True]])
    assert omitted_patch_signal(
        signal, omitted={(0, 0)}, scheduled=set(), patch_size=2
    ) == (0, 0, 0)
    assert omitted_patch_signal(
        signal, omitted={(0, 0)}, scheduled=set(), patch_size=4
    ) == (1, 1, 1)


@pytest.mark.parametrize(
    "signal",
    [
        np.zeros((2, 2)),
        np.zeros((1, 2, 2), bool),
        np.ma.array([[True]]),
        np.zeros((0, 1), bool),
    ],
)
def test_omitted_signal_requires_boolean_grid(signal):
    with pytest.raises(ValueError, match="signal grid"):
        omitted_patch_signal(signal, omitted=set(), scheduled=set(), patch_size=1)


@pytest.mark.parametrize(
    "origin", [(-1, 0), (1, 0), (0, 2), (True, 0), (0, 0.0), (0,), 0]
)
def test_omitted_signal_checks_scheduled_origins_too(origin):
    with pytest.raises(ValueError, match="origin"):
        omitted_patch_signal(
            np.zeros((2, 3), bool), omitted=set(), scheduled={origin}, patch_size=2
        )


@pytest.mark.parametrize("patch", [0, -1, True, 1.5])
def test_omitted_signal_checks_patch_size(patch):
    with pytest.raises(ValueError, match="patch size"):
        omitted_patch_signal(
            np.ones((1, 1), bool), omitted=set(), scheduled=set(), patch_size=patch
        )


def test_omitted_signal_requires_disjoint_origins():
    with pytest.raises(ValueError, match="disjoint"):
        omitted_patch_signal(
            np.ones((1, 1), bool), omitted={(0, 0)}, scheduled={(0, 0)}, patch_size=1
        )


def test_unique_roi_pixels_agree_with_parent_coordinates():
    starts = [(2, 2), (1, 0), (0, 4), (4, 3), (2, 2), (0, 1), (1, 8)]
    parent = np.arange(8 * 13, dtype=np.uint8).reshape(8, 13)
    tiles = np.stack([parent[y : y + 3, x : x + 4] for y, x in starts])
    keep = unique_roi_pixels(starts, tiles, 255 - tiles, tiles > 32)
    seen: set[int] = set()
    for index, value in np.ndenumerate(tiles):
        assert keep[index] == (value not in seen)
        seen.add(int(value))
    assert keep.sum() == len(seen)


@pytest.mark.parametrize("index", [0, 1, 2])
def test_unique_roi_pixels_reject_conflicts_in_any_stack(index):
    origins = [(3, 2), (1, 3)]
    image = np.zeros((2, 3, 2), np.uint8)
    stacks = [image.copy(), image.copy(), image.astype(bool)]
    stacks[index][1, 2, 0] = 1
    with pytest.raises(ValueError, match="inconsistent shared pixels"):
        unique_roi_pixels(origins, *stacks)


def test_unique_roi_pixels_separated_and_touching_tiles():
    origins = [(0, 0), (0, 3), (10**12, 10**12)]
    assert unique_roi_pixels(
        origins, np.arange(18, dtype=np.uint8).reshape(3, 2, 3)
    ).all()


@pytest.mark.parametrize("origin", [(0, -1), (True, 0), (0, 0.0), (0,), None])
def test_unique_roi_pixels_require_parent_offsets(origin):
    with pytest.raises(ValueError, match="origins"):
        unique_roi_pixels([origin], np.zeros((1, 2, 2), bool))


@pytest.mark.parametrize(
    "bad",
    [
        np.zeros((2, 2), bool),
        np.zeros((1, 2, 2)),
        np.zeros((1, 1, 2), bool),
        np.zeros((2, 2, 2), bool),
        np.ma.array(np.zeros((1, 2, 2), bool)),
        None,
    ],
)
def test_unique_roi_pixels_require_aligned_stacks(bad):
    with pytest.raises(ValueError, match="stacks"):
        unique_roi_pixels([(0, 0)], np.zeros((1, 2, 2), np.uint8), bad)


def test_unique_roi_pixels_require_data():
    with pytest.raises(ValueError, match="stack"):
        unique_roi_pixels([])
    with pytest.raises(ValueError, match="stacks"):
        unique_roi_pixels([], np.zeros((0, 2, 2), np.uint8))
