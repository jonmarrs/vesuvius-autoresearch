"""Header and pixel checks for a surface-volume pyramid that dropped depth.

The shapes in the published-metadata cases are the ones reported for the public
ink volumes (level 2 keeping 17 of 65 slices at z-scale 1, against a level that
declares z-scale 4). These tests do not fetch those volumes.
"""

import json
from pathlib import Path

import numcodecs
import numpy as np
import pytest
import zarr

from repro.sota_data.pyramid_depth import (
    assess,
    assess_levels,
    content_agreement,
    main,
    nonzero_ct_mask,
    pooling_factor,
    successive_half_depth,
)

AXES = [
    {"name": "z", "type": "space", "unit": "micrometer"},
    {"name": "y", "type": "space", "unit": "micrometer"},
    {"name": "x", "type": "space", "unit": "micrometer"},
]


def _levels(*rows):
    return [
        {"path": path, "shape": shape, "scale": scale} for path, shape, scale in rows
    ]


def test_successive_halving_of_a_65_slice_render():
    depth = 65
    assert [successive_half_depth(depth, step) for step in range(6)] == [
        65,
        33,
        17,
        9,
        5,
        3,
    ]


def test_unchanged_z_scale_with_the_short_depths_is_truncated():
    rows = [("0", [65, 64, 64], [1, 1, 1])]
    for step, depth in enumerate((33, 17, 9, 5, 3), start=1):
        side = 64 // 2**step
        rows.append((str(step), [depth, side, side], [1, 2**step, 2**step]))
    records = {record["path"]: record for record in assess_levels(_levels(*rows))}
    assert records["0"]["status"] == "full_depth"
    for path in ("1", "2", "3", "4", "5"):
        assert records[path]["status"] == "truncated"
        assert records[path]["depth_matches_successive_xy_halving"] is True
    assert "successive ceil-half" in records["2"]["reason"]


def test_shapes_reported_for_a_17_of_65_level_are_truncated():
    records = assess_levels(
        _levels(
            ("0", [65, 15872, 18944], [1, 1, 1]),
            ("2", [17, 3968, 4736], [1, 4, 4]),
        )
    )
    level2 = records[1]
    assert level2["status"] == "truncated"
    assert level2["z_scale_ratio"] == 1
    assert level2["shape_zyx"] == [17, 3968, 4736]
    assert level2["depth_matches_successive_xy_halving"] is True


def test_same_short_depth_with_z_scale_4_is_pooled():
    records = assess_levels(
        _levels(
            ("0", [65, 22640, 20000], [1, 1, 1]),
            ("2", [17, 5660, 5000], [4, 4, 4]),
        )
    )
    level2 = records[1]
    assert level2["status"] == "depth_pooled"
    assert level2["expected_depth_at_z_scale"] == pytest.approx(16.25)


def test_level_5_within_one_voxel_of_depth_over_32_is_pooled():
    records = assess_levels(
        _levels(
            ("0", [65, 32, 32], [1, 1, 1]),
            ("5", [3, 1, 1], [32, 32, 32]),
        )
    )
    assert records[1]["status"] == "depth_pooled"


def test_level_5_two_voxels_off_its_z_scale_is_inconsistent():
    records = assess_levels(
        _levels(
            ("0", [65, 32, 32], [1, 1, 1]),
            ("5", [5, 1, 1], [32, 32, 32]),
        )
    )
    assert records[1]["status"] == "inconsistent"


def test_full_depth_at_every_level_is_not_truncation():
    records = assess_levels(
        _levels(
            ("0", [65, 64, 64], [4.681, 4.681, 4.681]),
            ("1", [65, 32, 32], [4.681, 9.362, 9.362]),
            ("2", [65, 16, 16], [4.681, 18.724, 18.724]),
        )
    )
    assert [record["status"] for record in records] == [
        "full_depth",
        "full_depth",
        "full_depth",
    ]


def test_one_missing_slice_at_z_scale_1_is_still_truncated():
    records = assess_levels(
        _levels(
            ("0", [65, 8, 8], [1, 1, 1]),
            ("1", [64, 4, 4], [1, 2, 2]),
        )
    )
    assert records[1]["status"] == "truncated"
    assert records[1]["depth_matches_successive_xy_halving"] is False


def test_a_deeper_level_than_its_reference_is_inconsistent():
    records = assess_levels(
        _levels(
            ("0", [65, 8, 8], [1, 1, 1]),
            ("1", [66, 4, 4], [1, 2, 2]),
        )
    )
    assert records[1]["status"] == "inconsistent"


@pytest.mark.parametrize(
    "levels, message",
    [
        ([], "no level 0"),
        (
            [
                {"path": "0", "shape": [4, 4, 4], "scale": [1, 1, 1]},
                {"path": "0", "shape": [4, 4, 4], "scale": [1, 1, 1]},
            ],
            "duplicate",
        ),
        ([{"path": "0", "shape": [4, 4, True], "scale": [1, 1, 1]}], "positive"),
        ([{"path": "0", "shape": [4, 4, 4], "scale": [1, 1, 0]}], "positive"),
    ],
)
def test_level_tables_reject_unusable_inputs(levels, message):
    with pytest.raises(ValueError, match=message):
        assess_levels(levels)


def _pattern(depth, height, width):
    y = np.arange(height, dtype=np.float64)[:, None]
    x = np.arange(width, dtype=np.float64)[None, :]
    volume = np.empty((depth, height, width), np.float64)
    for index in range(depth):
        volume[index] = np.sin((index + 1) * y / 3.0) + np.cos((index + 2) * x / 2.0)
        volume[index, :, index % width] += 10 + index
    return volume


def _xy_pool(volume, factor):
    depth, height, width = volume.shape
    return volume.reshape(
        depth, height // factor, factor, width // factor, factor
    ).mean(axis=(2, 4))


def test_slice_copies_and_depth_pools_are_separated():
    level0 = _pattern(16, 32, 32)
    copied = _xy_pool(level0[:4], 4)
    pooled = np.stack(
        [
            _xy_pool(level0[index * 4 : (index + 1) * 4], 4).mean(axis=0)
            for index in range(4)
        ]
    )
    copied_report = content_agreement(level0, copied, 4)
    pooled_report = content_agreement(level0, pooled, 4)
    assert copied_report["verdict"] == "slice_indexed"
    assert copied_report["median_r_slice_indexed"] > 0.99
    assert copied_report["median_r_depth_pooled"] < 0.4
    assert pooled_report["verdict"] == "depth_pooled"
    assert pooled_report["median_r_depth_pooled"] > 0.99
    assert pooled_report["median_r_slice_indexed"] < 0.4


def test_rounding_the_pool_to_integers_still_reads_as_slice_copies():
    level0 = _pattern(8, 16, 16)
    copied = np.rint(_xy_pool(level0[:4], 2))
    report = content_agreement(level0, copied, 2)
    assert report["verdict"] == "slice_indexed"
    assert report["median_r_slice_indexed"] >= 0.7


def test_a_depth_invariant_window_does_not_pick_a_verdict():
    plane = _pattern(1, 16, 16)
    level0 = np.repeat(plane, 8, axis=0)
    coarse = _xy_pool(level0, 2)[:4]
    report = content_agreement(level0, coarse, 2)
    assert report["verdict"] == "ambiguous"
    assert report["median_r_slice_indexed"] > 0.99
    assert report["median_r_depth_pooled"] > 0.99


def test_content_agreement_rejects_a_spatial_mismatch():
    with pytest.raises(ValueError, match="pooling factor"):
        content_agreement(np.zeros((4, 6, 6)), np.zeros((2, 2, 2)), 2)


def _write_headers(root: Path, rows, axes=None):
    root.mkdir()
    datasets = []
    for path, shape, scale in rows:
        level = root / path
        level.mkdir()
        (level / ".zarray").write_text(
            json.dumps(
                {
                    "chunks": [min(4, value) for value in shape],
                    "compressor": None,
                    "dtype": "<f4",
                    "fill_value": 0.0,
                    "filters": None,
                    "order": "C",
                    "shape": list(shape),
                    "zarr_format": 2,
                    "dimension_separator": ".",
                }
            ),
            encoding="utf-8",
        )
        datasets.append(
            {
                "path": path,
                "coordinateTransformations": [{"type": "scale", "scale": list(scale)}],
            }
        )
    (root / ".zattrs").write_text(
        json.dumps(
            {
                "multiscales": [
                    {"axes": axes if axes is not None else AXES, "datasets": datasets}
                ]
            }
        ),
        encoding="utf-8",
    )


def _write_arrays(root: Path, arrays):
    group = zarr.open_group(str(root), mode="w")
    datasets = []
    for path, array, scale in arrays:
        group.create_dataset(path, data=array, chunks=(4, 8, 8))
        datasets.append(
            {
                "path": path,
                "coordinateTransformations": [
                    {"type": "scale", "scale": [float(v) for v in scale]}
                ],
            }
        )
    group.attrs["multiscales"] = [{"axes": AXES, "datasets": datasets}]


def test_cli_flags_truncated_headers_and_accepts_pooled_ones(tmp_path, capsys):
    truncated = tmp_path / "truncated.zarr"
    _write_headers(
        truncated,
        [("0", [65, 8, 8], [1, 1, 1]), ("2", [17, 2, 2], [1, 4, 4])],
    )
    assert main([str(truncated), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is False
    assert report["levels"][1]["status"] == "truncated"
    assert report["usable_levels"] == ["0"]

    pooled = tmp_path / "pooled.zarr"
    _write_headers(
        pooled,
        [("0", [65, 8, 8], [1, 1, 1]), ("2", [17, 2, 2], [4, 4, 4])],
    )
    assert main([str(pooled)]) == 0
    text = capsys.readouterr().out
    assert "level 2: shape [17,2,2] z-scale 4 depth_pooled" in text
    assert " truncated" not in text


def test_cli_compares_slice_copies_and_a_real_depth_pool(tmp_path, capsys):
    level0 = _pattern(16, 32, 32)
    copied = _xy_pool(level0[:4], 4).astype(np.float32)
    pooled = np.stack(
        [
            _xy_pool(level0[index * 4 : (index + 1) * 4], 4).mean(axis=0)
            for index in range(4)
        ]
    ).astype(np.float32)
    short = tmp_path / "short.zarr"
    _write_arrays(
        short,
        [
            ("0", level0.astype(np.float32), [1, 1, 1]),
            ("2", copied, [1, 4, 4]),
        ],
    )
    assert (
        main(
            [
                str(short),
                "--json",
                "--compare",
                "2",
                "--origin",
                "0",
                "0",
                "--size",
                "32",
                "32",
            ]
        )
        == 1
    )
    report = json.loads(capsys.readouterr().out)
    assert report["content"]["verdict"] == "slice_indexed"
    assert report["content"]["agrees_with_metadata"] is False

    full = tmp_path / "pooled.zarr"
    _write_arrays(
        full,
        [
            ("0", level0.astype(np.float32), [1, 1, 1]),
            ("2", pooled, [4, 4, 4]),
        ],
    )
    assert (
        main(
            [
                str(full),
                "--json",
                "--compare",
                "2",
                "--origin",
                "0",
                "0",
                "--size",
                "32",
                "32",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is True
    assert report["content"]["verdict"] == "depth_pooled"
    assert report["content"]["agrees_with_metadata"] is True


def test_cli_accepts_a_full_depth_xy_downsample(tmp_path, capsys):
    level0 = _pattern(8, 16, 16).astype(np.float32)
    coarse = _xy_pool(level0, 2).astype(np.float32)
    root = tmp_path / "full.zarr"
    _write_arrays(
        root,
        [("0", level0, [1, 1, 1]), ("1", coarse, [1, 2, 2])],
    )
    assert (
        main([str(root), "--compare", "1", "--origin", "0", "0", "--size", "16", "16"])
        == 0
    )
    assert "full_depth" in capsys.readouterr().out


def test_an_ambiguous_window_fails_the_pixel_check_only(tmp_path, capsys):
    plane = _pattern(1, 16, 16)
    level0 = np.repeat(plane, 8, axis=0).astype(np.float32)
    coarse = _xy_pool(level0, 2)[:4].astype(np.float32)
    root = tmp_path / "flat.zarr"
    _write_arrays(
        root,
        [("0", level0, [1, 1, 1]), ("1", coarse, [2, 2, 2])],
    )
    assert main([str(root)]) == 0
    capsys.readouterr()
    assert (
        main([str(root), "--compare", "1", "--origin", "0", "0", "--size", "16", "16"])
        == 1
    )
    text = capsys.readouterr().out
    assert "ambiguous" in text


def test_cli_rejects_a_partial_compare_request(tmp_path, capsys):
    root = tmp_path / "headers.zarr"
    _write_headers(root, [("0", [4, 4, 4], [1, 1, 1])])
    assert main([str(root), "--compare", "1"]) == 2
    assert "used together" in capsys.readouterr().err


def test_cli_rejects_a_window_over_the_voxel_cap(tmp_path, capsys):
    level0 = _pattern(4, 8, 8).astype(np.float32)
    coarse = _xy_pool(level0, 2).astype(np.float32)
    root = tmp_path / "small.zarr"
    _write_arrays(root, [("0", level0, [1, 1, 1]), ("1", coarse, [1, 2, 2])])
    assert (
        main(
            [
                str(root),
                "--compare",
                "1",
                "--origin",
                "0",
                "0",
                "--size",
                "8",
                "8",
                "--max-voxels",
                "10",
            ]
        )
        == 2
    )
    assert "cap" in capsys.readouterr().err


def test_cli_rejects_a_missing_chunk(tmp_path, capsys):
    level0 = _pattern(8, 16, 16).astype(np.float32)
    coarse = _xy_pool(level0[:4], 2).astype(np.float32)
    root = tmp_path / "gapped.zarr"
    _write_arrays(
        root,
        [("0", level0, [1, 1, 1]), ("1", coarse, [1, 2, 2])],
    )
    chunk = next((root / "0").glob("*.*"))
    chunk.unlink()
    assert (
        main([str(root), "--compare", "1", "--origin", "0", "0", "--size", "16", "16"])
        == 2
    )
    assert "missing" in capsys.readouterr().err


def test_cli_rejects_axes_that_are_not_zyx(tmp_path, capsys):
    root = tmp_path / "xy.zarr"
    swapped = [
        {"name": "x", "type": "space"},
        {"name": "y", "type": "space"},
        {"name": "z", "type": "space"},
    ]
    _write_headers(root, [("0", [4, 4, 4], [1, 1, 1])], axes=swapped)
    assert main([str(root)]) == 2
    assert "z, y, x" in capsys.readouterr().err


def test_cli_rejects_a_dataset_path_that_escapes_the_group(tmp_path, capsys):
    root = tmp_path / "group.zarr"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / ".zarray").write_text(
        json.dumps({"shape": [2, 2, 2], "zarr_format": 2}), encoding="utf-8"
    )
    (root / "0").symlink_to(outside, target_is_directory=True)
    (root / ".zattrs").write_text(
        json.dumps(
            {
                "multiscales": [
                    {
                        "axes": AXES,
                        "datasets": [
                            {
                                "path": "0",
                                "coordinateTransformations": [
                                    {"type": "scale", "scale": [1, 1, 1]}
                                ],
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert main([str(root)]) == 2
    assert "escapes" in capsys.readouterr().err


def test_cli_reports_a_missing_pyramid(tmp_path, capsys):
    assert main([str(tmp_path / "missing.zarr")]) == 2
    assert "error:" in capsys.readouterr().err


def test_help_exits_cleanly():
    with pytest.raises(SystemExit) as caught:
        main(["--help"])
    assert caught.value.code == 0


@pytest.mark.parametrize(
    "depth, steps", [(0, 1), (65, -1), (True, 1), (65, True), (6.5, 1)]
)
def test_successive_halving_rejects_unusable_counts(depth, steps):
    with pytest.raises(ValueError):
        successive_half_depth(depth, steps)


@pytest.mark.parametrize(
    "xy_ratio, message",
    [((4.0, 2.0), "disagree"), ((2.5, 2.5), "not an integer"), ((0.4, 0.4), "not")],
)
def test_pooling_factor_refuses_unequal_or_fractional_ratios(xy_ratio, message):
    with pytest.raises(ValueError, match=message):
        pooling_factor(xy_ratio)


def test_level_0_is_the_reference_wherever_it_is_listed():
    records = assess_levels(
        _levels(
            ("2", [17, 2, 2], [1, 4, 4]),
            ("0", [65, 8, 8], [1, 1, 1]),
        )
    )
    assert [record["path"] for record in records] == ["0", "2"]
    assert [record["status"] for record in records] == ["full_depth", "truncated"]


def test_a_truncated_reason_names_halving_only_when_the_depth_matches_it():
    records = assess_levels(
        _levels(
            ("0", [65, 8, 8], [1, 1, 1]),
            ("1", [64, 4, 4], [1, 2, 2]),
        )
    )
    assert records[1]["status"] == "truncated"
    assert "successive" not in records[1]["reason"]


@pytest.mark.parametrize(
    "reference_depth, z_scale, depth, status",
    [
        (32, 4, 9, "depth_pooled"),  # exactly one voxel off 8
        (200, 4, 53, "depth_pooled"),  # three voxels off 50, inside 8%
        (200, 4, 58, "inconsistent"),  # 16% off 50
        (65, 1.1, 59, "depth_pooled"),  # a z step of 1.1 is not unchanged
    ],
)
def test_depth_pool_tolerance_is_one_voxel_or_eight_percent(
    reference_depth, z_scale, depth, status
):
    records = assess_levels(
        _levels(
            ("0", [reference_depth, 8, 8], [1, 1, 1]),
            ("1", [depth, 2, 2], [z_scale, 4, 4]),
        )
    )
    assert records[1]["status"] == status


def test_a_z_scale_rounded_through_float32_is_still_unchanged():
    rounded = float(np.float32(4.681))
    assert rounded != 4.681
    records = assess_levels(
        _levels(
            ("0", [65, 16, 16], [4.681, 4.681, 4.681]),
            ("2", [17, 4, 4], [rounded, 18.724, 18.724]),
        )
    )
    assert records[1]["status"] == "truncated"


@pytest.mark.parametrize(
    "level0, coarse, message",
    [
        (np.zeros((6, 6)), np.zeros((3, 3)), "depth, height, width"),
        (np.zeros((4, 8, 6)), np.zeros((2, 4, 2)), "pooling factor"),
    ],
)
def test_content_agreement_rejects_flat_or_narrow_windows(level0, coarse, message):
    with pytest.raises(ValueError, match=message):
        content_agreement(level0, coarse, 2)


def test_a_middling_slice_correlation_is_not_a_verdict():
    level0 = _pattern(16, 32, 32)
    copied = _xy_pool(level0[:4], 4)
    noise = np.random.default_rng(0).normal(0, 2 * copied.std(), copied.shape)
    report = content_agreement(level0, copied + noise, 4)
    assert 0.4 < report["median_r_slice_indexed"] < 0.7
    assert report["median_r_depth_pooled"] < 0.4
    assert report["verdict"] == "ambiguous"


def test_two_high_correlations_are_not_a_verdict():
    plane = _pattern(1, 16, 16)
    noise = np.random.default_rng(1).normal(0, 0.5 * plane.std(), (8, 16, 16))
    level0 = np.repeat(plane, 8, axis=0) + noise
    report = content_agreement(level0, _xy_pool(level0, 2)[:4], 2)
    assert 0.7 < report["median_r_depth_pooled"] < 0.99
    assert report["verdict"] == "ambiguous"


def _edit_json(path: Path, edit):
    data = json.loads(path.read_text(encoding="utf-8"))
    edit(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def _two_scales(attrs):
    dataset = attrs["multiscales"][0]["datasets"][1]
    dataset["coordinateTransformations"].append({"type": "scale", "scale": [4, 4, 4]})


def _two_multiscales(attrs):
    attrs["multiscales"].append(attrs["multiscales"][0])


def _level_2_z_scale(value):
    def edit(attrs):
        attrs["multiscales"][0]["datasets"][1]["coordinateTransformations"][0]["scale"][
            0
        ] = value

    return edit


SHAPE_ERROR = "2 shape must be three positive integers"


@pytest.mark.parametrize(
    "target, edit, message",
    [
        (".zattrs", _two_scales, "exactly one scale"),
        (".zattrs", _two_multiscales, "exactly one OME-Zarr multiscales"),
        (".zattrs", _level_2_z_scale(float("nan")), "finite"),
        (".zattrs", _level_2_z_scale(True), "finite"),
        ("2/.zarray", lambda meta: meta.update(zarr_format=3), "not a Zarr v2"),
        ("2/.zarray", lambda meta: meta.update(shape=[1, 17, 2, 2]), SHAPE_ERROR),
        ("2/.zarray", lambda meta: meta.update(shape=[0, 2, 2]), SHAPE_ERROR),
    ],
)
def test_cli_refuses_malformed_headers(tmp_path, capsys, target, edit, message):
    root = tmp_path / "malformed.zarr"
    _write_headers(
        root,
        [("0", [65, 8, 8], [1, 1, 1]), ("2", [17, 2, 2], [4, 4, 4])],
    )
    assert main([str(root)]) == 0
    capsys.readouterr()
    _edit_json(root / target, edit)
    assert main([str(root)]) == 2
    assert message in capsys.readouterr().err


def test_cli_fails_an_inconsistent_level(tmp_path, capsys):
    root = tmp_path / "deeper.zarr"
    _write_headers(root, [("0", [65, 8, 8], [1, 1, 1]), ("1", [66, 4, 4], [1, 2, 2])])
    assert main([str(root), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["levels"][1]["status"] == "inconsistent"
    assert report["usable_levels"] == ["0"]


def test_cli_text_report_explains_a_truncated_level(tmp_path, capsys):
    root = tmp_path / "truncated.zarr"
    _write_headers(root, [("0", [65, 8, 8], [1, 1, 1]), ("2", [17, 2, 2], [1, 4, 4])])
    assert main([str(root)]) == 1
    text = capsys.readouterr().out
    assert "level 2: shape [17,2,2] z-scale 1 truncated" in text
    assert "successive ceil-half XY-only downsampling" in text


def _full_depth_pyramid(root: Path, level0):
    _write_arrays(
        root,
        [
            ("0", level0.astype(np.float32), [1, 1, 1]),
            ("1", _xy_pool(level0, 2).astype(np.float32), [1, 2, 2]),
        ],
    )


def test_cli_compares_a_window_away_from_the_origin(tmp_path, capsys):
    root = tmp_path / "full.zarr"
    _full_depth_pyramid(root, _pattern(8, 32, 32))
    window = ["--compare", "1", "--origin", "8", "16", "--size", "16", "16"]
    assert main([str(root), "--json", *window]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["content"]["verdict"] == "slice_indexed"
    assert report["content"]["median_r_slice_indexed"] > 0.99


def _compare_first_window(root):
    return main(
        [str(root), "--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    )


def _translate(root, index, offset):
    def edit(attrs):
        dataset = attrs["multiscales"][0]["datasets"][index]
        dataset["coordinateTransformations"].append(
            {"type": "translation", "translation": offset}
        )

    _edit_json(root / ".zattrs", edit)


@pytest.mark.parametrize(
    "index,offset", [(0, [1, 0, 0]), (1, [0, 8, 0]), (1, [0, 0, -4])]
)
def test_compare_refuses_different_origins(tmp_path, capsys, index, offset):
    root = tmp_path / "shifted.zarr"
    _full_depth_pyramid(root, _pattern(8, 32, 32))
    _translate(root, index, offset)
    assert main([str(root)]) == 0  # Depth and shape alone still agree.
    capsys.readouterr()
    assert _compare_first_window(root) == 2
    assert "translation" in capsys.readouterr().err


@pytest.mark.parametrize(
    "offset", [[1, 2], [0, None, 0], [True, 0, 0], [0, 0, float("nan")]]
)
def test_compare_requires_a_finite_translation(tmp_path, capsys, offset):
    root = tmp_path / "invalid.zarr"
    _full_depth_pyramid(root, _pattern(8, 16, 16))
    _translate(root, 1, offset)
    assert _compare_first_window(root) == 2
    assert "translation" in capsys.readouterr().err


@pytest.mark.parametrize("change", ["reverse", "repeat", "unknown"])
def test_compare_requires_supported_transform_order(tmp_path, capsys, change):
    root = tmp_path / "transforms.zarr"
    _full_depth_pyramid(root, _pattern(8, 16, 16))
    _translate(root, 1, [0, 0, 0])

    def edit(attrs):
        transforms = attrs["multiscales"][0]["datasets"][1]["coordinateTransformations"]
        if change == "reverse":
            transforms.reverse()
        elif change == "repeat":
            transforms.append(transforms[-1])
        else:
            transforms[-1]["type"] = "unknown"

    _edit_json(root / ".zattrs", edit)
    assert _compare_first_window(root) == 2
    assert "translation" in capsys.readouterr().err


@pytest.mark.parametrize("shared", [False, True])
def test_compare_accepts_common_origin(tmp_path, shared):
    root = tmp_path / "aligned.zarr"
    _full_depth_pyramid(root, _pattern(8, 32, 32))
    if shared:
        for i in (0, 1):
            _translate(root, i, [-1.5, 8, 0])
    else:
        _translate(root, 1, [0, 0, 0])
    assert (
        main([str(root), "--compare", "1", "--origin", "8", "16", "--size", "16", "16"])
        == 0
    )


def test_cli_compares_levels_whose_scales_are_physical_units(tmp_path, capsys):
    level0 = _pattern(8, 16, 16).astype(np.float32)
    root = tmp_path / "micrometres.zarr"
    _write_arrays(
        root,
        [
            ("0", level0, [7.91, 7.91, 7.91]),
            ("1", _xy_pool(level0, 2).astype(np.float32), [7.91, 15.82, 15.82]),
        ],
    )
    window = ["--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    assert main([str(root), "--json", *window]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["levels"][1]["xy_scale_ratio"] == [2.0, 2.0]
    assert report["content"]["factor"] == 2


def test_a_coarse_window_deeper_than_level_0_is_scored_on_shared_slices():
    level0 = _pattern(4, 8, 8)
    deeper = _xy_pool(_pattern(6, 8, 8), 2)
    report = content_agreement(level0, deeper, 2)
    assert report["slices_scored_slice_indexed"] == 4
    assert report["median_r_slice_indexed"] > 0.99


def test_cli_fails_a_full_depth_level_whose_pixels_are_ambiguous(tmp_path, capsys):
    root = tmp_path / "flat.zarr"
    _full_depth_pyramid(root, np.repeat(_pattern(1, 16, 16), 8, axis=0))
    assert main([str(root)]) == 0
    capsys.readouterr()
    window = ["--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    assert main([str(root), "--json", *window]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["levels"][1]["status"] == "full_depth"
    assert report["content"]["verdict"] == "ambiguous"
    assert report["content"]["agrees_with_metadata"] is False


@pytest.mark.parametrize(
    "arguments, message",
    [
        (["--compare", "0", "--origin", "0", "0", "--size", "8", "8"], "itself"),
        (["--compare", "7", "--origin", "0", "0", "--size", "8", "8"], "no level"),
        (["--compare", "1", "--origin", "1", "0", "--size", "8", "8"], "aligned"),
        (["--origin", "0", "0", "--size", "8", "8"], "used together"),
        (["--max-voxels", "0"], "positive"),
        (
            # 8 x 8 x 8 level-0 voxels plus 8 x 4 x 4 coarse ones is 640.
            ["--compare", "1", "--origin", "0", "0", "--size", "8", "8"]
            + ["--max-voxels", "600"],
            "cap",
        ),
    ],
)
def test_cli_refuses_a_compare_it_cannot_honour(tmp_path, capsys, arguments, message):
    root = tmp_path / "full.zarr"
    _full_depth_pyramid(root, _pattern(8, 16, 16))
    assert main([str(root), *arguments]) == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    "compressor, kept",
    [
        # An empty Blosc file fails in the codec. A file short by a few bytes
        # does not; that case is test_cli_refuses_a_blosc_chunk_cut_short.
        (numcodecs.Blosc(), 0),
        (numcodecs.Zstd(), 0.5),
        (numcodecs.Zlib(), 0.5),
        # GZip decodes an empty file to no bytes, which is refused as a short read.
        (numcodecs.GZip(), 0.5),
        (numcodecs.LZMA(), 0.5),
    ],
    ids=["blosc", "zstd", "zlib", "gzip", "lzma"],
)
def test_cli_refuses_a_chunk_that_does_not_decode(tmp_path, capsys, compressor, kept):
    level0 = _pattern(8, 16, 16).astype(np.float32)
    root = tmp_path / "damaged.zarr"
    group = zarr.open_group(str(root), mode="w")
    datasets = []
    for path, array, scale in (
        ("0", level0, [1.0, 1.0, 1.0]),
        ("1", _xy_pool(level0, 2).astype(np.float32), [1.0, 2.0, 2.0]),
    ):
        group.create_dataset(path, data=array, chunks=(4, 8, 8), compressor=compressor)
        datasets.append(
            {
                "path": path,
                "coordinateTransformations": [{"type": "scale", "scale": scale}],
            }
        )
    group.attrs["multiscales"] = [{"axes": AXES, "datasets": datasets}]
    window = ["--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    assert main([str(root), *window]) == 0
    capsys.readouterr()
    # An interrupted download leaves the chunk file in place, empty or cut short.
    chunk = root / "0" / "0.0.0"
    chunk.write_bytes(chunk.read_bytes()[: int(chunk.stat().st_size * kept)])
    assert main([str(root), *window]) == 2
    error = capsys.readouterr().err
    assert error.startswith("error: 0 has a chunk in this window that does not decode")


@pytest.mark.parametrize(
    "compressor",
    [
        numcodecs.Blosc(),
        numcodecs.Blosc(clevel=0, shuffle=numcodecs.Blosc.NOSHUFFLE),
    ],
    ids=["blosc", "blosc-uncompressed"],
)
def test_cli_refuses_a_blosc_chunk_cut_short(tmp_path, capsys, compressor):
    """A Blosc frame short by a few bytes still decodes to a full wrong chunk."""
    level0 = _pattern(8, 16, 16).astype(np.float32)
    root = tmp_path / "short.zarr"
    group = zarr.open_group(str(root), mode="w")
    datasets = []
    for path, array, scale in (
        ("0", level0, [1.0, 1.0, 1.0]),
        ("1", _xy_pool(level0, 2).astype(np.float32), [1.0, 2.0, 2.0]),
    ):
        group.create_dataset(path, data=array, chunks=(4, 8, 8), compressor=compressor)
        datasets.append(
            {
                "path": path,
                "coordinateTransformations": [{"type": "scale", "scale": scale}],
            }
        )
    group.attrs["multiscales"] = [{"axes": AXES, "datasets": datasets}]
    window = ["--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    assert main([str(root), *window]) == 0
    capsys.readouterr()
    chunk = root / "0" / "0.0.0"
    chunk.write_bytes(chunk.read_bytes()[:-1])
    assert main([str(root), *window]) == 2
    error = capsys.readouterr().err
    assert error.startswith("error: 0 has a chunk in this window that does not decode")
    assert "0.0.0" in error


def _depth_then_xy_pool(volume, depth_factor, factor):
    depth = volume.shape[0] // depth_factor
    return np.stack(
        [
            _xy_pool(
                volume[index * depth_factor : (index + 1) * depth_factor], factor
            ).mean(axis=0)
            for index in range(depth)
        ]
    )


def test_content_agreement_pools_depth_by_its_own_factor():
    """A level pooled 2 in depth and 4 in XY reads as a depth pool only at width 2."""
    level0 = _pattern(16, 32, 32)
    coarse = _depth_then_xy_pool(level0, 2, 4)
    isotropic = content_agreement(level0, coarse, 4)
    assert isotropic["depth_factor"] == 4
    assert isotropic["verdict"] != "depth_pooled"
    report = content_agreement(level0, coarse, 4, depth_factor=2)
    assert report["depth_factor"] == 2
    assert report["verdict"] == "depth_pooled"
    assert report["median_r_depth_pooled"] > 0.99


@pytest.mark.parametrize("depth_factor", [0, True, 1.5])
def test_content_agreement_refuses_an_unusable_depth_factor(depth_factor):
    level0 = _pattern(4, 8, 8)
    with pytest.raises(ValueError, match="depth factor must be a positive integer"):
        content_agreement(level0, _xy_pool(level0, 2), 2, depth_factor=depth_factor)


def test_cli_accepts_a_depth_pool_coarser_in_xy_than_in_z(tmp_path, capsys):
    """Level 2 at scale [2, 4, 4] is pooled 2 in depth, so --compare pools level 0 by 2."""
    level0 = _pattern(16, 32, 32)
    root = tmp_path / "anisotropic.zarr"
    _write_arrays(
        root,
        [
            ("0", level0.astype(np.float32), [1, 1, 1]),
            ("2", _depth_then_xy_pool(level0, 2, 4).astype(np.float32), [2, 4, 4]),
        ],
    )
    window = ["--compare", "2", "--origin", "0", "0", "--size", "32", "32"]
    assert main([str(root), "--json", *window]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["levels"][1]["status"] == "depth_pooled"
    assert (report["content"]["factor"], report["content"]["depth_factor"]) == (4, 2)
    assert report["content"]["verdict"] == "depth_pooled"
    assert report["content"]["agrees_with_metadata"] is True


def test_cli_tests_a_z_unchanged_level_against_an_isotropic_pool(tmp_path, capsys):
    """A level that says z is unchanged but was pooled 4 in depth is caught by its pixels."""
    level0 = _pattern(16, 32, 32)
    root = tmp_path / "mislabelled.zarr"
    _write_arrays(
        root,
        [
            ("0", level0.astype(np.float32), [1, 1, 1]),
            ("2", _depth_then_xy_pool(level0, 4, 4).astype(np.float32), [1, 4, 4]),
        ],
    )
    window = ["--compare", "2", "--origin", "0", "0", "--size", "32", "32"]
    assert main([str(root), "--json", *window]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["levels"][1]["status"] == "truncated"
    assert report["content"]["depth_factor"] == 4
    assert report["content"]["verdict"] == "depth_pooled"


def test_cli_refuses_to_pool_depth_by_a_fractional_z_ratio(tmp_path, capsys):
    level0 = _pattern(20, 16, 16)
    root = tmp_path / "fractional.zarr"
    _write_arrays(
        root,
        [
            ("0", level0.astype(np.float32), [1, 1, 1]),
            ("1", _xy_pool(level0[:8], 2).astype(np.float32), [2.5, 2, 2]),
        ],
    )
    window = ["--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    assert main([str(root), *window]) == 2
    assert "z scale ratio 2.5 is not an integer depth pool" in capsys.readouterr().err


def test_a_scale_written_in_xyz_order_is_inconsistent(tmp_path, capsys):
    """The 17-of-65 level with its scale written x, y, z reads as z 4, y 4, x 1."""
    records = assess_levels(
        _levels(
            ("0", [65, 15872, 18944], [1, 1, 1]),
            ("2", [17, 3968, 4736], [4, 4, 1]),
        )
    )
    assert records[1]["status"] == "inconsistent"
    assert records[1]["xy_matches_declared_scale"] is False
    assert records[1]["reason"] == "x extent does not match the declared x scale"
    root = tmp_path / "xyz.zarr"
    _write_headers(root, [("0", [65, 8, 8], [1, 1, 1]), ("2", [17, 2, 2], [4, 4, 1])])
    assert main([str(root), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["usable_levels"] == ["0"]


@pytest.mark.parametrize(
    "shape, axes",
    [([65, 8, 4], "y"), ([65, 4, 8], "x"), ([65, 8, 8], "y and x")],
)
def test_each_xy_extent_is_held_to_its_declared_scale(shape, axes):
    records = assess_levels(
        _levels(("0", [65, 8, 8], [1, 1, 1]), ("1", shape, [1, 2, 2]))
    )
    assert records[1]["status"] == "inconsistent"
    assert (
        records[1]["reason"]
        == f"{axes} extent does not match the declared {axes} scale"
    )


def test_ceil_halved_xy_extents_match_their_scale():
    records = assess_levels(
        _levels(
            ("0", [65, 15, 17], [1, 1, 1]),
            ("1", [65, 8, 9], [1, 2, 2]),
            ("2", [17, 4, 5], [4, 4, 4]),
        )
    )
    assert [record["status"] for record in records] == [
        "full_depth",
        "full_depth",
        "depth_pooled",
    ]
    assert all(record["xy_matches_declared_scale"] for record in records)


def test_a_level_finer_in_z_than_level_0_is_inconsistent():
    """depth_pooled needs a z scale above 1, as assess_levels documents."""
    records = assess_levels(
        _levels(("0", [65, 8, 8], [1, 1, 1]), ("1", [130, 4, 4], [0.5, 2, 2]))
    )
    assert records[1]["status"] == "inconsistent"


def _blosc_pyramid(tmp_path):
    level0 = _pattern(8, 16, 16).astype(np.float32)
    root = tmp_path / "frames.zarr"
    group = zarr.open_group(str(root), mode="w")
    datasets = []
    for path, array, scale in (
        ("0", level0, [1.0, 1.0, 1.0]),
        ("1", _xy_pool(level0, 2).astype(np.float32), [1.0, 2.0, 2.0]),
    ):
        group.create_dataset(
            path, data=array, chunks=(4, 8, 8), compressor=numcodecs.Blosc()
        )
        datasets.append(
            {
                "path": path,
                "coordinateTransformations": [{"type": "scale", "scale": scale}],
            }
        )
    group.attrs["multiscales"] = [{"axes": AXES, "datasets": datasets}]
    return root, ["--compare", "1", "--origin", "0", "0", "--size", "16", "16"]


@pytest.mark.parametrize(
    ("chunk", "edit"),
    [
        ("0.0.0", lambda data: b"\x00" + data[1:]),
        ("0.0.0", lambda data: data[:4] + bytes(4) + data[8:]),
        ("0.0.0", lambda data: data + b"\x00"),
        ("1.1.1", lambda data: data[:-1]),
    ],
    ids=["unknown_version", "declares_no_bytes", "byte_past_frame", "later_chunk"],
)
def test_every_blosc_frame_in_the_window_must_match_its_header(
    tmp_path, capsys, chunk, edit
):
    root, window = _blosc_pyramid(tmp_path)
    assert main([str(root), *window]) == 0
    capsys.readouterr()
    path = root / "0" / chunk
    path.write_bytes(edit(path.read_bytes()))
    assert main([str(root), *window]) == 2
    error = capsys.readouterr().err
    # Refused by the frame check, before the codec is asked to decode it.
    assert f"{chunk} does not match the Blosc frame size its header declares" in error


@pytest.mark.parametrize("start, stop, fill", [(17, 65, 0), (24, 41, 7)])
def test_full_depth_compare_detects_flat_replacement(
    tmp_path, capsys, start, stop, fill
):
    root = tmp_path / "padded.zarr"
    fine = _pattern(65, 32, 32).astype(np.float32)
    coarse = _xy_pool(fine, 4)
    coarse[start:stop] = fill
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("2", coarse, [1, 4, 4])])
    assert main([str(root)]) == 0
    capsys.readouterr()
    args = [str(root), "--compare", "2", "--origin", "0", "0", "--size", "32", "32"]
    assert main(args) == 1
    assert f"{stop - start} flat" in capsys.readouterr().out
    assert main([*args, "--json"]) == 1
    pixels = json.loads(capsys.readouterr().out)["content"]
    assert pixels["median_r_slice_indexed"] > 0.99
    assert pixels["flat_slice_mismatches"] == stop - start
    assert pixels["verdict"] == "ambiguous"
    assert pixels["agrees_with_metadata"] is False


def test_flat_background_and_integer_rounding_are_not_padding(tmp_path):
    root = tmp_path / "matched.zarr"
    fine = np.random.default_rng(42).integers(0, 200, (16, 32, 32), dtype=np.uint8)
    fine[7:9] = 0
    fine[8, 0, 0] = 1
    coarse = np.rint(_xy_pool(fine, 4)).astype(np.uint8)
    assert not coarse[7:9].any()
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("2", coarse, [1, 4, 4])])
    report = assess(root, compare=("2", 0, 0, 32, 32))
    assert report["ok"]
    assert report["content"]["flat_slice_mismatches"] == 0


@pytest.mark.parametrize("pooled_input", [False, True])
def test_sparse_layout_errors_do_not_override_ambiguous_correlations(
    tmp_path, capsys, pooled_input
):
    # Shared dark background keeps both correlations high. The final bin is partial.
    root = tmp_path / "edge.zarr"
    fine = np.zeros((5, 16, 16), np.uint8)
    fine[:4, :2, :2] = np.array([20, 40, 60, 80])[:, None, None]
    coarse = np.zeros((3, 8, 8), np.uint8)
    coarse[:, 0, 0] = [30, 70, 250] if pooled_input else [20, 40, 250]
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", coarse, [2, 2, 2])])
    args = [str(root), "--compare", "1", "--origin", "0", "0", "--size", "16", "16"]
    assert main([*args, "--json"]) == 1
    content = json.loads(capsys.readouterr().out)["content"]
    assert content["verdict"] == "ambiguous"
    assert content["median_r_slice_indexed"] > 0.99
    assert content["median_r_depth_pooled"] > 0.99
    assert content["paired_voxels"] == 2
    assert content["mae_slice_indexed"] == (20 if pooled_input else 0)
    assert content["mae_depth_pooled"] == (0 if pooled_input else 20)
    assert main(args) == 1
    assert "paired voxels=2" in capsys.readouterr().out


def test_paired_errors_count_signal_in_either_prediction_or_observation():
    fine = np.zeros((4, 8, 8), np.uint8)
    fine[1, :2, :2] = 8
    fine[3, 2:4, 2:4] = 12
    coarse = np.zeros((2, 4, 4), np.uint8)
    coarse[0, 3, 3] = 2
    content = content_agreement(fine, coarse, 2)
    # Bin 0 has a pool-only location and an observation-only location.
    # Bin 1 has one slice-only location and a second pool-only location.
    assert content["paired_voxels"] == 4
    assert content["mae_slice_indexed"] == 2.5
    assert content["mae_depth_pooled"] == 3


def test_no_paired_error_without_support():
    content = content_agreement(np.zeros((4, 8, 8)), np.zeros((2, 4, 4)), 2)
    assert content["paired_voxels"] == 0
    assert content["mae_slice_indexed"] is None
    assert content["mae_depth_pooled"] is None


def test_nonfinite_pair_withholds_both_errors():
    fine = np.ones((4, 8, 8))
    fine[3, 0, 0] = np.nan
    content = content_agreement(fine, np.ones((2, 4, 4)), 2)
    assert content["mae_slice_indexed"] is None
    assert content["mae_depth_pooled"] is None
    json.dumps(content, allow_nan=False)


def test_cli_reports_a_local_hole_despite_high_slice_correlation(tmp_path, capsys):
    root = tmp_path / "hole.zarr"
    fine = np.random.default_rng(42).integers(0, 200, (65, 64, 64), dtype=np.uint8)
    coarse = np.rint(_xy_pool(fine, 4)).astype(np.uint8)
    coarse[:, 5:7, 6:8] = 0
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("2", coarse, [1, 4, 4])])
    args = [str(root), "--compare", "2", "--origin", "0", "0", "--size", "64", "64"]
    assert main(args) == 1
    assert "4 empty" in capsys.readouterr().out
    assert main([*args, "--json"]) == 1
    content = json.loads(capsys.readouterr().out)["content"]
    assert content["median_r_slice_indexed"] > 0.7
    assert content["flat_slice_mismatches"] == 0
    assert content["empty_column_mismatches"] == 4
    assert content["verdict"] == "ambiguous"


def test_empty_column_check_respects_rounding_and_uses_every_slice():
    fine = (
        np.random.default_rng(0)
        .integers(20, 200, (17, 16, 16), dtype=np.uint8)
        .repeat(4, 1)
        .repeat(4, 2)
    )
    fine[:, :4, :8] = 0
    fine[-1, 0, 0] = 15
    fine[-1, 0, 4] = 16
    coarse = _xy_pool(fine, 4).astype(np.uint8)
    assert content_agreement(fine, coarse, 4)["verdict"] == "slice_indexed"
    coarse[-1, 0, 1] = 0
    assert content_agreement(fine, coarse, 4)["empty_column_mismatches"] == 1
    assert content_agreement(fine, coarse[:5], 4)["empty_column_mismatches"] is None


def test_zero_float_columns_are_counted_once_and_only_for_lost_signal():
    fine = np.ones((8, 4, 4), dtype=np.float32)
    fine[:, :2, :2] = 0
    fine[:, :2, 2:] = 1e-10
    fine[:, 2:, :2] = 0.25
    coarse = np.zeros((8, 2, 2), dtype=np.float32)
    coarse[-1, 1, 1] = 1
    report = content_agreement(fine, coarse, 2)
    assert report["empty_column_mismatches"] == 1


def test_model_window_distinguishes_a_prefix_from_the_native_center(tmp_path, capsys):
    root = tmp_path / "prefix.zarr"
    fine = np.broadcast_to(
        np.arange(65, dtype=np.uint8)[:, None, None], (65, 80, 80)
    ).copy()
    coarse = fine[:33, ::2, ::2]
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", coarse, [1, 2, 2])])
    args = [
        str(root),
        "--compare",
        "1",
        "--origin",
        "0",
        "0",
        "--size",
        "8",
        "8",
        "--model-depth",
        "17",
    ]
    assert main([*args, "--json"]) == 1
    content = json.loads(capsys.readouterr().out)["content"]
    assert content["model_window"] == {
        "coarse_start": 8,
        "reference_start": 24,
        "depth": 17,
        "mae_same_index": 0.0,
        "mae_reference_center": 16.0,
    }
    assert main(args) == 1
    assert "coarse [8,25) level 0 [24,41)" in capsys.readouterr().out


@pytest.mark.parametrize("depth", [0, -1, 5, True, 1.5])
def test_model_window_needs_a_complete_crop(tmp_path, depth):
    root = tmp_path / "short.zarr"
    _write_headers(root, [("0", [8, 16, 16], [1, 1, 1]), ("1", [4, 8, 8], [1, 2, 2])])
    with pytest.raises(ValueError, match="fitting both"):
        assess(root, compare=("1", 0, 0, 16, 16), model_depth=depth)


def test_model_window_requires_compare_and_unchanged_z(tmp_path):
    root = tmp_path / "pooled.zarr"
    _write_headers(root, [("0", [8, 16, 16], [1, 1, 1]), ("1", [4, 8, 8], [2, 2, 2])])
    with pytest.raises(ValueError, match="requires --compare"):
        assess(root, model_depth=3)
    with pytest.raises(ValueError, match="unchanged Z"):
        assess(root, compare=("1", 0, 0, 16, 16), model_depth=3)


def test_model_window_uses_upper_center_and_includes_background(tmp_path):
    root = tmp_path / "even.zarr"
    fine = np.zeros((8, 16, 16), np.uint8)
    fine[3, :2, :2] = 8
    coarse = np.zeros((8, 8, 8), np.uint8)
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", coarse, [1, 2, 2])])
    compare = ("1", 0, 0, 8, 8)
    default = assess(root, compare)
    report = assess(root, compare, model_depth=3)
    w = report["content"].pop("model_window")
    assert report["content"].pop("nonzero_ct_columns") == 0
    assert report["content"].pop("total_columns") == 16
    assert report == default
    assert w["coarse_start"] == w["reference_start"] == 3
    assert w["mae_same_index"] == w["mae_reference_center"] == 8 / 48


def test_model_window_refuses_nonfinite_reference_center(tmp_path):
    root = tmp_path / "nonfinite.zarr"
    fine = np.ones((9, 10, 10), np.float32)
    coarse = fine[:3, ::2, ::2].copy()
    fine[4, 0, 0] = np.nan
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", coarse, [1, 2, 2])])
    with pytest.raises(ValueError, match="nonfinite model window"):
        assess(root, compare=("1", 0, 0, 8, 8), model_depth=3)


def test_padded_window_scores_only_observed_planes(tmp_path, capsys):
    root = tmp_path / "short.zarr"
    fine = np.broadcast_to(np.arange(65, dtype=np.uint8)[:, None, None], (65, 80, 80))
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("3", fine[:9, ::8, ::8], [1, 8, 8])])
    args = [
        str(root),
        "--compare",
        "3",
        "--origin",
        "0",
        "0",
        "--size",
        "8",
        "8",
        "--model-depth",
        "17",
    ]
    assert main(args) == 2
    assert "fitting both stacks" in capsys.readouterr().err
    args.append("--allow-depth-padding")
    assert main([*args, "--json"]) == 1
    content = json.loads(capsys.readouterr().out)["content"]
    assert content["model_window"] == {
        "coarse_start": 0,
        "reference_start": 28,
        "depth": 9,
        "pad_before": 4,
        "pad_after": 4,
        "mae_same_index": 0.0,
        "mae_reference_center": 28.0,
    }
    assert main(args) == 1
    report = capsys.readouterr().out
    assert "coarse [0,9) level 0 [28,37)" in report
    assert "padding before=4 after=4" in report


@pytest.mark.parametrize("shape", [(65, 64, 64), (65, 128, 64), (65, 64, 128)])
def test_model_window_refuses_a_depth_last_flat_read(tmp_path, shape):
    root = tmp_path / "small.zarr"
    _write_headers(
        root,
        [
            ("0", [65, 2 * shape[1], 2 * shape[2]], [1, 1, 1]),
            ("1", list(shape), [1, 2, 2]),
        ],
    )
    assert assess(root)["ok"]
    with pytest.raises(ValueError, match="depth last"):
        assess(root, compare=("1", 0, 0, 8, 8), model_depth=17)


def test_padded_window_uses_reader_offset_for_odd_shortfall(tmp_path):
    root = tmp_path / "even.zarr"
    fine = np.broadcast_to(np.arange(18, dtype=np.uint8)[:, None, None], (18, 32, 32))
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", fine[:8, ::2, ::2], [1, 2, 2])])
    report = assess(
        root, compare=("1", 0, 0, 32, 32), model_depth=17, allow_depth_padding=True
    )
    w = report["content"]["model_window"]
    assert (w["pad_before"], w["pad_after"]) == (4, 5)
    assert w["reference_start"] == 5 and w["mae_reference_center"] == 5
    explicit = assess(
        root,
        compare=("1", 0, 0, 32, 32),
        model_depth=17,
        allow_depth_padding=True,
        direction="forward",
    )
    assert explicit["content"]["model_window"] == {**w, "direction": "forward"}
    with pytest.raises(ValueError, match="level 0"):
        assess(
            root, compare=("1", 0, 0, 32, 32), model_depth=19, allow_depth_padding=True
        )
    with pytest.raises(ValueError, match="requires --model-depth"):
        assess(root, compare=("1", 0, 0, 32, 32), allow_depth_padding=True)


def test_padding_is_explicit_and_does_not_change_an_exact_fit(tmp_path):
    root = tmp_path / "exact.zarr"
    fine = np.zeros((9, 18, 18), dtype=np.uint8)
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", fine[:, ::2, ::2], [1, 2, 2])])
    compare = ("1", 0, 0, 18, 18)
    with pytest.raises(ValueError, match="boolean"):
        assess(root, compare, model_depth=9, allow_depth_padding="false")
    # At a three-way tie the flat reader takes axis zero as depth.
    default = assess(root, compare, model_depth=9)
    assert "pad_before" not in default["content"]["model_window"]
    assert assess(root, compare, model_depth=9, allow_depth_padding=True) == default


def test_model_window_reports_ct_support_beyond_selected_planes(tmp_path, capsys):
    root = tmp_path / "coverage.zarr"
    fine = np.full((9, 12, 16), 25, dtype=np.uint8)
    coarse = fine[:5, ::2, ::2].copy()
    # None of these zeros touches either central three-plane window.
    fine[8, 3, 4] = 0
    coarse[0, 3, 5] = 0
    fine[0, 6, 11] = 0  # Same footprint as the coarse zero.
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", coarse, [1, 2, 2])])
    roi = ("1", 2, 4, 6, 8)
    report = assess(root, roi, model_depth=3)
    assert not report["ok"]
    content = report["content"]
    assert content["model_window"]["mae_reference_center"] == 0
    assert content["nonzero_ct_columns"] == 10
    assert content["total_columns"] == 12
    assert "nonzero_ct_columns" not in assess(root, roi)["content"]
    assert (
        main(
            [
                str(root),
                "--compare",
                "1",
                "--origin",
                "2",
                "4",
                "--size",
                "6",
                "8",
                "--model-depth",
                "3",
            ]
        )
        == 1
    )
    assert "full-stack nonzero CT columns=10/12" in capsys.readouterr().out


def test_nonzero_ct_mask_preserves_xy_and_rejects_nonfinite_samples():
    fine = np.full((5, 4, 6), -1.0)
    coarse = np.ones((2, 2, 3))
    fine[4, 1, 2] = 0
    fine[0, 2, 5] = np.nan
    coarse[1, 1, 0] = np.inf
    mask = nonzero_ct_mask(fine, coarse, 2)
    assert mask.dtype == np.bool_
    np.testing.assert_array_equal(mask, [[True, False, True], [False, True, False]])
    with pytest.raises(ValueError, match="nonempty"):
        nonzero_ct_mask(fine[:0], coarse, 2)
    with pytest.raises(ValueError, match="height and width"):
        nonzero_ct_mask(fine, coarse, 1)


def test_nonzero_ct_mask_requires_explicit_zero_fill_for_masked_arrays():
    data = np.ones((1, 1, 1))
    hidden = np.ma.array(data, mask=True)
    for fine, coarse in [(hidden, data), (data, hidden)]:
        with pytest.raises(ValueError, match="masked CT"):
            nonzero_ct_mask(fine, coarse, 1)
    assert not nonzero_ct_mask(hidden.filled(0), data, 1).any()


@pytest.mark.parametrize("height,width", [(64, 64), (64, 68), (68, 64)])
def test_model_window_checks_native_axes_even_when_coarse_is_depth_first(
    tmp_path, height, width
):
    root = tmp_path / "native.zarr"
    # No chunks are needed to decide how the reader will interpret ZYX.
    _write_headers(
        root,
        [
            ("0", [65, height, width], [1, 1, 1]),
            ("1", [17, height // 2, width // 2], [1, 2, 2]),
        ],
    )
    roi = ("1", 0, 0, 8, 8)
    assert assess(root)["levels"][1]["status"] == "truncated"
    with pytest.raises(ValueError, match="level 0 as depth last"):
        assess(root, roi, model_depth=17)


def test_model_window_checks_native_shape_not_roi(tmp_path):
    root = tmp_path / "native.zarr"
    fine = np.broadcast_to(np.arange(65, dtype=np.uint8)[:, None, None], (65, 68, 68))
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", fine[:17, ::2, ::2], [1, 2, 2])])
    result = assess(root, ("1", 0, 0, 8, 8), model_depth=17)
    assert result["content"]["model_window"]["reference_start"] == 24
    assert not result["ok"]


def test_native_axis_check_is_specific_to_flat_inference(tmp_path):
    root = tmp_path / "small.zarr"
    fine = np.ones((9, 8, 8), np.float32)
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", fine[:3, ::2, ::2], [1, 2, 2])])
    roi = ("1", 0, 0, 8, 8)
    assert assess(root, roi)["content"]["level"] == "1"
    with pytest.raises(ValueError, match="level 0 as depth last"):
        assess(root, roi, model_depth=3)


@pytest.mark.parametrize("observed,expected", [(8, 6), (9, 5), (17, 1)])
def test_reverse_window_keeps_padding_in_output_slots(
    tmp_path, capsys, observed, expected
):
    root = tmp_path / "reverse.zarr"
    fine = np.broadcast_to(np.arange(18, dtype=np.uint8)[:, None, None], (18, 40, 40))
    coarse = fine[:observed, ::2, ::2]
    _write_arrays(root, [("0", fine, [1, 1, 1]), ("1", coarse, [1, 2, 2])])
    args = [
        str(root),
        "--compare",
        "1",
        "--origin",
        "0",
        "0",
        "--size",
        "8",
        "8",
        "--model-depth",
        "17",
        "--allow-depth-padding",
        "--direction",
        "reverse",
    ]
    assert main([*args, "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"]
    window = result["content"]["model_window"]
    assert window["direction"] == "reverse"
    assert window["reference_start"] == expected
    assert window["mae_same_index"] == 0
    assert window["mae_reference_center"] == expected
    if observed == 8:
        assert (window["pad_before"], window["pad_after"]) == (4, 5)
    assert main(args) == 1
    assert (
        f"model reverse coarse [0,{observed}) level 0 [{expected},{expected + observed})"
        in capsys.readouterr().out
    )


def test_direction_requires_one_model_window(tmp_path):
    with pytest.raises(ValueError, match="requires --model-depth"):
        assess(tmp_path, direction="reverse")
    with pytest.raises(ValueError, match="forward or reverse"):
        assess(tmp_path, direction="both", model_depth=17)
