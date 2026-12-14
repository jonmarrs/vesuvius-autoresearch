"""Volume reads and their timings must refer to an explicit, valid workload."""

import hashlib
import json
import subprocess
import sys
import weakref
from pathlib import Path

import numpy as np
import pytest
import zarr

from scripts import benchmark_volume_cartographer as bench
from volume_cartographer_wrapper.volume import (
    FastLocalVolume,
    VolumeCartographerUnavailable,
)

REPO = Path(__file__).resolve().parents[1]


def volume(
    tmp_path, *, shape=(4, 6, 8), chunks=(2, 3, 4), name="source.zarr", order="C"
):
    path = tmp_path / name
    data = np.arange(np.prod(shape), dtype=np.uint16).reshape(shape)
    array = zarr.open(
        str(path), mode="w", shape=shape, chunks=chunks, dtype=data.dtype, order=order
    )
    array[:] = data
    return path, data


@pytest.mark.parametrize(
    "arguments",
    [
        (-1, 0, 0),
        (0, -1, 0),
        (True, 0, 0),
        (0, 1.9, 0),
        (2, 0, 0),
        (0, 100, 0),
        (0, 0, 999),
        (-1, 0, 0, 1, 1, 1),
        (True, 0, 0, 1, 1, 1),
        (0, 0.9, 0, 1, 1, 1),
        (4, 0, 0, 1, 1, 1),
        (0, 0, 0, 0, 1, 1),
        (0, 0, 0, -1, 1, 1),
        (0, 0, 0, True, 1, 1),
        (0, 0, 0, 1.9, 1, 1),
    ],
)
def test_invalid_read_requests_fail_before_payload_read(
    tmp_path, arguments, monkeypatch
):
    path, _ = volume(tmp_path)
    source = FastLocalVolume(path)

    class Forbidden:
        def __getitem__(self, key):
            pytest.fail("invalid request reached payload decoding")

    monkeypatch.setattr(source, "_zarr", Forbidden())
    with pytest.raises(ValueError):
        source.get_chunk(*arguments)


@pytest.mark.parametrize("shape", [(4, 6), (1, 4, 6, 8), (0, 6, 8)])
def test_nonvolume_arrays_are_rejected_at_open(tmp_path, shape):
    path = tmp_path / "bad.zarr"
    zarr.open(str(path), mode="w", shape=shape, dtype="uint16")
    with pytest.raises(ValueError):
        FastLocalVolume(path)


@pytest.mark.parametrize(
    ("key", "value", "diagnostic"),
    [
        ("shape", [4.25, 6, 8], "invalid Zarr shape"),
        ("shape", [True, 6, 8], "invalid Zarr shape"),
        ("chunks", [0, 3, 4], "invalid Zarr chunk geometry"),
        ("chunks", [2, 3], "invalid Zarr chunk geometry"),
        ("chunks", [2.5, 3, 4], "invalid Zarr chunk geometry"),
        ("chunks", [True, 3, 4], "invalid Zarr chunk geometry"),
        ("dimension_separator", "_", "invalid Zarr chunk separator"),
    ],
)
def test_invalid_array_metadata_is_refused_before_reading_voxels(
    tmp_path, key, value, diagnostic
):
    path, _ = volume(tmp_path)
    metadata_path = path / ".zarray"
    metadata = json.loads(metadata_path.read_bytes())
    metadata[key] = value
    metadata_path.write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match=diagnostic) as error:
        FastLocalVolume(path)
    assert str(path) in str(error.value)


@pytest.mark.parametrize("raw", ["null", "{}", "{not JSON", "[]"])
def test_malformed_zarr_metadata_names_the_selected_array(tmp_path, raw):
    path = tmp_path / "multiscale.zarr"
    group = zarr.open_group(str(path), mode="w")
    group.create_dataset("0", shape=(4, 6, 8), dtype="uint16")
    array_path = path / "0"
    (array_path / ".zarray").write_text(raw)
    with pytest.raises(ValueError, match="cannot open local Zarr volume") as error:
        FastLocalVolume(path)
    assert str(array_path) in str(error.value)


def test_compact_metadata_preserves_actual_chunk_separator(tmp_path):
    path = tmp_path / "nested.zarr"
    zarr.open(
        str(path),
        mode="w",
        shape=(4, 6, 8),
        chunks=(2, 3, 4),
        dtype="uint16",
        dimension_separator="/",
    )
    metadata = path / ".zarray"
    metadata.write_text(
        json.dumps(json.loads(metadata.read_text()), separators=(",", ":"))
    )
    assert FastLocalVolume(path).sep == "/"


def test_percent_encoded_file_uri_opens_the_actual_local_path(tmp_path):
    path, data = volume(tmp_path, name="scan with spaces.zarr")
    source = FastLocalVolume(path.as_uri())
    np.testing.assert_array_equal(source.get_chunk(0, 0, 0, 2, 3, 4), data[:2, :3, :4])


def test_remote_file_authority_is_not_silently_treated_as_local(tmp_path):
    path, _ = volume(tmp_path)
    with pytest.raises(VolumeCartographerUnavailable):
        FastLocalVolume(f"file://another-host{path}")


def test_valid_edge_chunks_and_voxel_clipping_are_explicit(tmp_path):
    path, data = volume(tmp_path, shape=(5, 7, 9))
    source = FastLocalVolume(path)
    np.testing.assert_array_equal(source.get_chunk(2, 2, 2), data[4:, 6:, 8:])
    np.testing.assert_array_equal(
        source.get_chunk(3, 5, 7, 100, 100, 100), data[3:, 5:, 7:]
    )
    np.testing.assert_array_equal(
        source.get_chunk(np.int64(1), np.int64(1), np.int64(1)), data[2:4, 3:6, 4:8]
    )
    assert source.dtype == data.dtype


@pytest.mark.parametrize(
    "argument",
    [
        (float("nan"), 0, 0),
        (float("inf"), 0, 0),
        ("1", 0, 0),
        (0, 0, 0, 1, None, 1),
        (10**100, 0, 0),
    ],
)
def test_invalid_scalar_values_are_refused(tmp_path, argument):
    path, _ = volume(tmp_path)
    with pytest.raises(ValueError):
        FastLocalVolume(path).get_chunk(*argument)


@pytest.mark.parametrize("kind", ["empty_group", "wrong_level", "complex", "text"])
def test_wrong_volume_kinds_are_refused(tmp_path, kind):
    path = tmp_path / "bad.zarr"
    if kind in {"empty_group", "wrong_level"}:
        group = zarr.open_group(str(path), mode="w")
        if kind == "wrong_level":
            group.create_dataset("1", shape=(4, 6, 8), dtype="uint8")
    else:
        zarr.open(
            str(path),
            mode="w",
            shape=(4, 6, 8),
            dtype="complex64" if kind == "complex" else "S4",
        )
    with pytest.raises(ValueError):
        FastLocalVolume(path)


@pytest.mark.parametrize(
    "uri",
    [
        "https://example.invalid/volume.zarr",
        "s3://bucket/data",
        "file:relative",
        "ftp://example.invalid/data",
    ],
)
def test_nonlocal_and_relative_uris_are_refused(uri):
    with pytest.raises(VolumeCartographerUnavailable):
        FastLocalVolume(uri)


def test_group_zero_and_localhost_file_uri_are_explicit(tmp_path):
    path = tmp_path / "root.zarr"
    data = np.arange(192, dtype=np.uint16).reshape(4, 6, 8)
    group = zarr.open_group(str(path), mode="w")
    group.create_dataset("0", data=data, chunks=(2, 3, 4))
    source = FastLocalVolume(f"file://localhost{path}")
    assert source.source_path == path
    assert source.path == path / "0"
    np.testing.assert_array_equal(source.get_chunk(1, 1, 1), data[2:4, 3:6, 4:8])


@pytest.mark.parametrize("order", ["C", "F"])
def test_benchmark_measures_identical_requested_values_and_records_limits(
    tmp_path, order
):
    path, data = volume(tmp_path, order=order)
    report = bench.benchmark(
        path, origin_zyx=(1, 2, 3), shape_zyx=(2, 3, 4), iterations=4, warmup=1
    )
    assert report["shape_zyx"] == [2, 3, 4]
    assert report["origin_zyx"] == [1, 2, 3]
    assert (
        report["payload_sha256"]
        == hashlib.sha256(data[1:3, 2:5, 3:7].tobytes()).hexdigest()
    )
    assert report["bytes_per_read"] == 48
    assert report["decoded_chunk_bytes"] == 48
    assert report["max_decoded_chunk_bytes"] == 64 * 1024**2
    assert report["backend"] == "volume-cartographer-zarr"
    assert report["native_volume_cartographer_measured"] is False
    for result in report["timings"].values():
        assert len(result["samples_ns"]) == 4
        assert 0 < result["min_ns"] <= result["median_ns"] <= result["max_ns"]
    assert (
        report["direct_over_wrapper_median_ratio"]
        == report["timings"]["direct_zarr"]["median_ns"]
        / report["timings"]["wrapper_zarr"]["median_ns"]
    )
    assert np.isfinite(report["direct_over_wrapper_median_ratio"])


def test_payload_hash_preserves_order_and_raw_bits_across_blocks(monkeypatch):
    # These big-endian voxels contain distinct NaN payloads and signed zeros.
    bits = np.array(
        [0x7FC00001, 0x7FC00002, 0x80000000, 0, 0x3F800000, 0xBF800000],
        dtype=">u4",
    )
    values = np.tile(bits, 8).astype(">u4").reshape(2, 3, 8).view(">f4")
    monkeypatch.setattr(bench, "HASH_BLOCK_BYTES", 20)
    for value in (values, np.asfortranarray(values), values[::-1, :, ::-2]):
        expected = hashlib.sha256(value.tobytes(order="C")).hexdigest()
        assert bench._payload_sha256(value) == expected


def test_default_benchmark_chunk_budget_rejects_large_chunks_before_payload_reads(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "sparse.zarr"
    zarr.open_array(
        str(path), mode="w", shape=(1, 1, 1), chunks=(72, 1024, 1024), dtype="u1"
    )
    reads = []
    getitem = zarr.Array.__getitem__

    def record_read(array, selection):
        reads.append(selection)
        return getitem(array, selection)

    monkeypatch.setattr(zarr.Array, "__getitem__", record_read)
    output = tmp_path / "timings.json"
    args = [
        "--input", str(path),
        "--shape-zyx", "1", "1", "1",
        "--iterations", "2",
        "--warmup", "0",
        "--output", str(output),
    ]  # fmt: skip
    assert bench.main(args) == 1
    captured = capsys.readouterr()
    assert "75497472 bytes" in captured.err
    assert "max_decoded_chunk_bytes=67108864" in captured.err
    assert captured.out == "" and not output.exists() and reads == []


def test_benchmark_chunk_budget_accepts_exact_chunk_size_with_small_payload_limit(
    tmp_path, capsys
):
    path, data = volume(tmp_path)
    output = tmp_path / "timings.json"
    options = [
        "--input", str(path),
        "--shape-zyx", "1", "1", "1",
        "--iterations", "2",
        "--warmup", "0",
        "--max-read-bytes", "2",
        "--output", str(output),
    ]  # fmt: skip
    assert bench.main([*options, "--max-decoded-chunk-bytes", "47"]) == 1
    assert "48 bytes" in capsys.readouterr().err
    assert not output.exists()

    assert bench.main([*options, "--max-decoded-chunk-bytes", "48"]) == 0
    report = json.loads(output.read_bytes())
    assert report["bytes_per_read"] == 2
    assert report["decoded_chunk_bytes"] == report["max_decoded_chunk_bytes"] == 48
    assert (
        report["payload_sha256"]
        == hashlib.sha256(data[:1, :1, :1].tobytes()).hexdigest()
    )


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("shape", [8, 6, 8]),
        ("chunks", [1, 3, 4]),
        ("dtype", "|u1"),
        ("dimension_separator", "/"),
        ("order", "F"),
        ("compressor", {"id": "zlib", "level": 1}),
        ("filters", [{"id": "shuffle", "elementsize": 2}]),
        ("fill_value", 9),
    ],
)
def test_benchmark_rejects_schema_changes_between_reader_opens(
    tmp_path, monkeypatch, capsys, field, replacement
):
    path = tmp_path / "sparse.zarr"
    array = zarr.open_array(
        str(path),
        mode="w",
        shape=(4, 6, 8),
        chunks=(2, 3, 4),
        dtype="u2",
        fill_value=7,
        dimension_separator=".",
    )
    if field == "fill_value":
        # The timed region is stored and will return the same bytes with either fill.
        array[:2, :3, :4] = 8
    metadata = path / ".zarray"
    open_wrapper = bench.FastLocalVolume
    getitem = zarr.Array.__getitem__
    reads = []

    def open_then_change(*args, **kwargs):
        wrapper = open_wrapper(*args, **kwargs)
        parsed = json.loads(metadata.read_bytes())
        parsed[field] = replacement
        metadata.write_text(json.dumps(parsed))
        return wrapper

    def record_read(array, selection):
        reads.append(selection)
        return getitem(array, selection)

    monkeypatch.setattr(bench, "FastLocalVolume", open_then_change)
    monkeypatch.setattr(zarr.Array, "__getitem__", record_read)
    output = tmp_path / "timings.json"
    args = [
        "--input", str(path),
        "--shape-zyx", "1", "2", "3",
        "--iterations", "2",
        "--warmup", "0",
        "--output", str(output),
    ]  # fmt: skip
    assert bench.main(args) == 1
    captured = capsys.readouterr()
    assert f"benchmark readers opened different array metadata: {path}" in captured.err
    assert captured.out == ""
    assert reads == []
    assert not output.exists()


def test_benchmark_distinguishes_signed_zero_in_codec_settings(
    tmp_path, monkeypatch, capsys
):
    from numcodecs import FixedScaleOffset

    path = tmp_path / "sparse.zarr"
    zarr.open_array(
        str(path),
        mode="w",
        shape=(2, 3, 4),
        chunks=(2, 3, 4),
        dtype="f4",
        fill_value=7,
        filters=[FixedScaleOffset(offset=0.0, scale=1, dtype="f4")],
    )
    open_wrapper = bench.FastLocalVolume

    def open_then_change(*args, **kwargs):
        wrapper = open_wrapper(*args, **kwargs)
        metadata = path / ".zarray"
        parsed = json.loads(metadata.read_bytes())
        parsed["filters"][0]["offset"] = -0.0
        metadata.write_text(json.dumps(parsed))
        return wrapper

    def unexpected_read(*args, **kwargs):
        pytest.fail("a reader decoded voxels despite mismatched codec settings")

    monkeypatch.setattr(bench, "FastLocalVolume", open_then_change)
    monkeypatch.setattr(zarr.Array, "__getitem__", unexpected_read)
    output = tmp_path / "timings.json"
    assert bench.main(cli_args(path, output)) == 1
    captured = capsys.readouterr()
    assert f"benchmark readers opened different array metadata: {path}" in captured.err
    assert captured.out == "" and not output.exists()


@pytest.mark.parametrize("invalid", ["{}", "null", "{not JSON"])
def test_benchmark_reports_unreadable_second_open_without_reading_voxels(
    tmp_path, monkeypatch, capsys, invalid
):
    source = tmp_path / "multiscale.zarr"
    group = zarr.open_group(str(source), mode="w")
    group.create_dataset("0", shape=(4, 6, 8), chunks=(2, 3, 4), dtype="u2")
    selected = source / "0"
    open_wrapper = bench.FastLocalVolume

    def open_then_corrupt(*args, **kwargs):
        wrapper = open_wrapper(*args, **kwargs)
        (selected / ".zarray").write_text(invalid)
        return wrapper

    def unexpected_read(*args, **kwargs):
        pytest.fail("a reader decoded voxels despite invalid second-open metadata")

    monkeypatch.setattr(bench, "FastLocalVolume", open_then_corrupt)
    monkeypatch.setattr(zarr.Array, "__getitem__", unexpected_read)
    output = tmp_path / "timings.json"
    assert bench.main(cli_args(source, output)) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith(
        f"Volume-read benchmark failed: cannot open local Zarr volume {selected}:"
    )
    assert captured.out == "" and not output.exists()


def test_reports_distinguish_storage_settings_for_identical_voxels(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "ct.zarr"
    shape = (2, 3, 4)
    values = np.arange(24, dtype="u2").reshape(shape)
    monkeypatch.setattr(bench, "timed", lambda read: (read(), 10))
    records = []
    for order, compressor, filters, fill in (
        ("C", zarr.Zlib(level=1), None, 0),
        ("F", zarr.Zlib(level=4), [zarr.Shuffle(elementsize=2)], 3),
    ):
        array = zarr.open_array(
            str(path), mode="w", shape=shape, chunks=shape, dtype=values.dtype,
            order=order, compressor=compressor, filters=filters, fill_value=fill,
        )  # fmt: skip
        array[:] = values
        output = tmp_path / f"{order}.json"
        assert bench.main(cli_args(path, output)) == 0
        captured = capsys.readouterr()
        assert captured.err == "" and captured.out == output.read_text()
        records.append(json.loads(captured.out))

    assert records[0].pop("decode_settings") == {
        "order": "C",
        "compressor": {"id": "zlib", "level": 1},
        "filters": [],
        "fill_value": 0,
    }
    assert records[1].pop("decode_settings") == {
        "order": "F",
        "compressor": {"id": "zlib", "level": 4},
        "filters": [{"id": "shuffle", "elementsize": 2}],
        "fill_value": 3,
    }
    assert records[0] == records[1]


@pytest.mark.parametrize(
    ("fill", "recorded_fill"),
    [(float("nan"), "NaN"), (float("inf"), "Infinity"),
     (float("-inf"), "-Infinity"), (-0.0, -0.0)],
)  # fmt: skip
def test_benchmark_accepts_equal_special_fill_values(tmp_path, fill, recorded_fill):
    path = tmp_path / "sparse.zarr"
    dtype = np.dtype(">f4")
    array = zarr.open_array(
        str(path),
        mode="w",
        shape=(4, 6, 8),
        chunks=(2, 3, 4),
        dtype=dtype,
        fill_value=fill,
    )
    if fill == 0:
        # Zarr's writer normalizes signed zero. Declare it explicitly for this read.
        metadata = path / ".zarray"
        header = json.loads(metadata.read_text())
        header["fill_value"] = fill
        metadata.write_text(json.dumps(header))
        array = zarr.open_array(str(path), mode="r")
    shape = (1, 2, 3)
    report = bench.benchmark(
        path, origin_zyx=(0, 0, 0), shape_zyx=shape, iterations=2, warmup=0
    )
    expected = array[:1, :2, :3]
    assert report["payload_sha256"] == hashlib.sha256(expected.tobytes()).hexdigest()
    settings = json.loads(json.dumps(report, allow_nan=False))["decode_settings"]
    assert settings["fill_value"] == recorded_fill
    if fill == 0:
        assert np.signbit(settings["fill_value"])


@pytest.mark.parametrize(
    ("offset", "reported_offset"),
    [(float("inf"), "Infinity"), (float("nan"), "NaN"), (-0.0, -0.0)],
)
def test_benchmark_serializes_special_codec_settings(
    tmp_path, capsys, offset, reported_offset
):
    from numcodecs import FixedScaleOffset

    path = tmp_path / "sparse.zarr"
    zarr.open_array(
        str(path),
        mode="w",
        shape=(2, 3, 4),
        chunks=(2, 3, 4),
        dtype="f4",
        compressor=None,
        filters=[FixedScaleOffset(offset=offset, scale=1, dtype="f4")],
    )
    output = tmp_path / "timings.json"
    assert bench.main(cli_args(path, output)) == 0
    captured = capsys.readouterr()
    assert captured.err == "" and captured.out == output.read_text()
    settings = json.loads(captured.out)["decode_settings"]
    assert settings["compressor"] is None
    assert json.dumps(settings["filters"][0]["offset"]) == json.dumps(reported_offset)


@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize("remove_after", [0, 1])
def test_benchmark_refuses_missing_undefined_chunks_during_either_read(
    tmp_path, monkeypatch, capsys, separator, remove_after
):
    source = tmp_path / "ct.zarr"
    group = zarr.open_group(str(source), mode="w")
    array = group.create_dataset(
        "0",
        shape=(5, 9, 9),
        chunks=(2, 4, 4),
        dtype="u1",
        fill_value=None,
        dimension_separator=separator,
    )
    array[:] = 197
    selected = source / "0"
    key = separator.join(("2", "2", "2"))
    get_selection = zarr.Array._get_selection
    requests = []

    def read_into_seeded_buffer(array, indexer, out=None, fields=None):
        if len(requests) == remove_after:
            (selected / key).unlink()
        requests.append(indexer.shape)
        # A permissive read can leave a missing voxel equal to the same buffer seed.
        return get_selection(
            array,
            indexer,
            out=np.full(indexer.shape, 197, dtype=array.dtype),
            fields=fields,
        )

    monkeypatch.setattr(zarr.Array, "_get_selection", read_into_seeded_buffer)
    report = tmp_path / "timings.json"
    args = [
        "--input", source.as_uri(),
        "--origin-zyx", "1", "3", "3",
        "--shape-zyx", "4", "6", "6",
        "--warmup", "0",
        "--iterations", "2",
        "--output", str(report),
    ]  # fmt: skip
    assert bench.main(args) == 1
    output = capsys.readouterr()
    assert output.out == "" and not report.exists()
    assert f"{selected}: undefined fill_value and missing chunk {key}" in output.err
    assert requests == [(4, 6, 6)] * (remove_after + 1)

    result = bench.benchmark(
        source, origin_zyx=(0, 0, 0), shape_zyx=(1, 1, 1), iterations=2, warmup=0
    )
    assert result["payload_sha256"] == hashlib.sha256(bytes([197])).hexdigest()
    assert result["decode_settings"]["fill_value"] is None


@pytest.mark.parametrize(
    "change",
    [
        {"origin_zyx": (-1, 0, 0)},
        {"origin_zyx": (0.5, 0, 0)},
        {"origin_zyx": (0, 0)},
        {"shape_zyx": (0, 1, 1)},
        {"shape_zyx": (100, 1, 1)},
        {"iterations": 1},
        {"iterations": 3},
        {"iterations": True},
        {"iterations": 1002},
        {"warmup": -1},
        {"warmup": 1001},
        {"max_read_bytes": 47},
        {"max_read_bytes": False},
        {"max_decoded_chunk_bytes": 0},
        {"max_decoded_chunk_bytes": True},
    ],
)
def test_invalid_benchmark_settings_never_read_payload(tmp_path, monkeypatch, change):
    path, _ = volume(tmp_path)
    args = {
        "origin_zyx": (1, 2, 3),
        "shape_zyx": (2, 3, 4),
        "iterations": 4,
        "warmup": 0,
        **change,
    }

    def forbidden(*args, **kwargs):
        pytest.fail("invalid benchmark reached payload decoding")

    monkeypatch.setattr(zarr.Array, "__getitem__", forbidden)
    with pytest.raises(ValueError):
        bench.benchmark(path, **args)


@pytest.mark.parametrize(
    "failure",
    ["wrong_shape", "wrong_dtype", "different_values", "read_error", "source_mutation"],
)
def test_invalid_benchmark_reads_cannot_produce_a_report(
    tmp_path, monkeypatch, failure
):
    path, _ = volume(tmp_path)
    original = FastLocalVolume.get_chunk
    calls = 0

    def altered(self, *args):
        nonlocal calls
        calls += 1
        result = original(self, *args)
        if failure == "wrong_shape":
            return result[:1]
        if failure == "wrong_dtype":
            return result.astype(np.float32)
        if failure == "different_values":
            return result + 1
        if failure == "read_error":
            raise OSError("controlled read failure")
        if calls == 1:
            writable = zarr.open(str(path), mode="r+")
            writable[1, 2, 3] += 1
        return result

    monkeypatch.setattr(FastLocalVolume, "get_chunk", altered)
    with pytest.raises((OSError, ValueError)):
        bench.benchmark(
            path, origin_zyx=(1, 2, 3), shape_zyx=(2, 3, 4), iterations=4, warmup=0
        )


@pytest.mark.parametrize(("field", "replacement"), [("fill_value", 7), ("order", "F")])
def test_benchmark_refuses_metadata_changes_during_reads(
    tmp_path, monkeypatch, capsys, field, replacement
):
    path, _ = volume(tmp_path)
    metadata = path / ".zarray"
    original = FastLocalVolume.get_chunk
    calls = 0

    def read_then_change(self, *args):
        nonlocal calls
        value = original(self, *args)
        calls += 1
        if calls == 1:
            settings = json.loads(metadata.read_text())
            settings[field] = replacement
            metadata.write_text(json.dumps(settings))
        return value

    monkeypatch.setattr(FastLocalVolume, "get_chunk", read_then_change)
    output = tmp_path / "timings.json"

    assert bench.main(cli_args(path, output)) == 1
    captured = capsys.readouterr()
    assert f"benchmark source metadata changed during reads: {path}" in captured.err
    assert captured.out == ""
    assert not output.exists()


def test_benchmark_refuses_level_retargeted_during_reads(tmp_path, monkeypatch, capsys):
    first, _ = volume(tmp_path, name="first.zarr")
    second, _ = volume(tmp_path, name="second.zarr")
    group = tmp_path / "group.zarr"
    zarr.open_group(str(group), mode="w")
    level = group / "0"
    level.symlink_to(first, target_is_directory=True)
    original = FastLocalVolume.get_chunk

    def read_then_retarget(self, *args):
        value = original(self, *args)
        if level.resolve() == first:
            level.unlink()
            level.symlink_to(second, target_is_directory=True)
        return value

    monkeypatch.setattr(FastLocalVolume, "get_chunk", read_then_retarget)
    output = tmp_path / "timings.json"

    assert bench.main(cli_args(group, output)) == 1
    captured = capsys.readouterr()
    assert f"benchmark source paths changed during reads: {group}" in captured.err
    assert captured.out == ""
    assert not output.exists()


def test_benchmark_refuses_payload_changed_after_final_timed_read(
    tmp_path, monkeypatch, capsys
):
    path, data = volume(tmp_path)
    writable = zarr.open_array(str(path), mode="r+")
    original = zarr.Array.__getitem__
    reads = 0

    def read_then_change(self, selection):
        nonlocal reads
        value = original(self, selection)
        reads += 1
        if reads == 8:  # Four measured rounds with two calls each and no warmup.
            writable[selection] = data[selection] + 1
        return value

    monkeypatch.setattr(zarr.Array, "__getitem__", read_then_change)
    output = tmp_path / "timings.json"

    assert bench.main(cli_args(path, output)) == 1
    captured = capsys.readouterr()
    assert "benchmark reads differ or source payload changed" in captured.err
    assert captured.out == ""
    assert not output.exists()


def test_benchmark_balances_order_and_keeps_validation_outside_timing(
    tmp_path, monkeypatch
):
    path, _ = volume(tmp_path)
    calls, durations = [], []
    original_getitem, original_chunk = zarr.Array.__getitem__, FastLocalVolume.get_chunk
    inside_wrapper = False

    def chunk(self, *args):
        nonlocal inside_wrapper
        inside_wrapper = True
        calls.append("wrapper_zarr")
        try:
            return original_chunk(self, *args)
        finally:
            inside_wrapper = False

    def direct(self, key):
        if not inside_wrapper:
            calls.append("direct_zarr")
        return original_getitem(self, key)

    clock = iter(range(0, 10000, 10))
    monkeypatch.setattr(bench.time, "perf_counter_ns", lambda: next(clock))
    monkeypatch.setattr(zarr.Array, "__getitem__", direct)
    monkeypatch.setattr(FastLocalVolume, "get_chunk", chunk)
    original_hash = bench.hashlib.sha256

    def expensive_hash(*args, **kwargs):
        # A deterministic simulated verification cost must not enter read times.
        next(clock)
        return original_hash(*args, **kwargs)

    monkeypatch.setattr(bench.hashlib, "sha256", expensive_hash)
    report = bench.benchmark(
        path, origin_zyx=(1, 2, 3), shape_zyx=(2, 3, 4), iterations=4, warmup=1
    )
    assert calls == [
        "direct_zarr",
        "wrapper_zarr",
        "wrapper_zarr",
        "direct_zarr",
        "direct_zarr",
        "wrapper_zarr",
        "wrapper_zarr",
        "direct_zarr",
        "direct_zarr",
        "wrapper_zarr",
        "direct_zarr",  # Untimed read from the reopened source.
    ]
    assert all(value["samples_ns"] == [10] * 4 for value in report["timings"].values())
    assert report["initialization_ns"] == {"direct_zarr": 10, "wrapper_zarr": 10}


def test_benchmark_releases_each_payload_before_the_next_decode(tmp_path, monkeypatch):
    path, _ = volume(tmp_path)
    getitem = zarr.Array.__getitem__
    previous = None

    def read(self, selection):
        nonlocal previous
        assert previous is None or previous() is None, "previous read is still live"
        value = getitem(self, selection)
        previous = weakref.ref(value)
        return value

    monkeypatch.setattr(zarr.Array, "__getitem__", read)
    bench.benchmark(
        path, origin_zyx=(1, 2, 3), shape_zyx=(2, 3, 4), iterations=2, warmup=1
    )


def test_zero_duration_does_not_become_an_infinite_ratio(tmp_path, monkeypatch):
    path, _ = volume(tmp_path)
    monkeypatch.setattr(bench.time, "perf_counter_ns", lambda: 0)
    with pytest.raises(ValueError, match="positive duration"):
        bench.benchmark(path, origin_zyx=(1, 2, 3), shape_zyx=(2, 3, 4))


def cli_args(source, output):
    return [
        "--input",
        str(source),
        "--shape-zyx",
        "2",
        "3",
        "4",
        "--iterations",
        "4",
        "--warmup",
        "0",
        "--output",
        str(output),
    ]


def test_actual_cli_runs_outside_checkout_and_publishes_a_real_report(tmp_path):
    path, _ = volume(tmp_path)
    output = tmp_path / "timings.json"
    result = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts/benchmark_volume_cartographer.py"),
            *cli_args(path, output),
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == json.loads(output.read_text())
    assert json.loads(output.read_text())["source"] == str(path)


@pytest.mark.parametrize("peak_rss", [65536, None])
def test_resource_profile_leaves_the_timing_report_intact(
    tmp_path, monkeypatch, capsys, peak_rss
):
    from vesuvius_autoresearch.core import regional_memory

    path, _ = volume(tmp_path)
    plain = tmp_path / "plain.json"
    profiled = tmp_path / "profiled.json"
    ticks = iter(range(100))
    wall_times = iter((100.0, 100.25))
    rss_observations = []

    def peak():
        rss_observations.append(peak_rss)
        return peak_rss

    monkeypatch.setattr(bench.time, "perf_counter_ns", lambda: next(ticks))
    monkeypatch.setattr(bench.time, "perf_counter", lambda: next(wall_times))
    monkeypatch.setattr(regional_memory, "process_lifetime_peak_rss_bytes", peak)

    assert bench.main(cli_args(path, plain)) == 0
    original = capsys.readouterr()
    assert original.err == ""
    assert rss_observations == []

    assert bench.main([*cli_args(path, profiled), "--profile-resources"]) == 0
    observed = capsys.readouterr()
    assert original.out == observed.out == profiled.read_text() == plain.read_text()
    assert rss_observations == [peak_rss]
    assert json.loads(observed.err) == {
        "elapsed_seconds": 0.25,
        "process_lifetime_peak_rss_bytes": peak_rss,
    }


def test_invalid_profiled_benchmark_prints_only_the_diagnostic(tmp_path, capsys):
    path, _ = volume(tmp_path)
    output = tmp_path / "timings.json"
    assert (
        bench.main(
            [*cli_args(path, output), "--profile-resources", "--iterations", "3"]
        )
        == 1
    )
    observed = capsys.readouterr()
    assert observed.out == ""
    assert observed.err.splitlines() == [
        "Volume-read benchmark failed: iterations must be even to balance the first-read order"
    ]
    assert not output.exists()


def test_report_is_refused_inside_linked_level_zero(tmp_path, capsys):
    selected, _ = volume(tmp_path, name="selected array.zarr")
    group = tmp_path / "input group.zarr"
    zarr.open_group(str(group), mode="w")
    (group / "0").symlink_to(selected, target_is_directory=True)
    output = selected / "timings.json"
    files_before = set(selected.iterdir())

    assert bench.main(cli_args(group.as_uri(), output)) == 1

    stdout, stderr = capsys.readouterr()
    assert not stdout
    assert "source and output paths must not overlap" in stderr
    assert set(selected.iterdir()) == files_before


def test_report_cannot_land_in_array_selected_after_preflight(
    tmp_path, monkeypatch, capsys
):
    first, _ = volume(tmp_path, name="first.zarr")
    second, _ = volume(tmp_path, name="second.zarr")
    group = tmp_path / "group.zarr"
    zarr.open_group(str(group), mode="w")
    level = group / "0"
    level.symlink_to(first, target_is_directory=True)
    output = second / "timings.json"
    benchmark = bench.benchmark

    def retarget_then_measure(*args, **kwargs):
        level.unlink()
        level.symlink_to(second, target_is_directory=True)
        measured = benchmark(*args, **kwargs)
        assert measured["source"] == str(second)
        return measured

    monkeypatch.setattr(bench, "benchmark", retarget_then_measure)
    assert bench.main(cli_args(group, output)) == 1
    stdout, stderr = capsys.readouterr()
    assert not stdout
    assert "source and output paths must not overlap" in stderr
    assert not output.exists()


@pytest.mark.parametrize(
    "where", ["source_array", "source_group", "existing", "broken_link", "wrong_suffix"]
)
def test_invalid_report_destinations_are_preserved(tmp_path, where):
    path, _ = volume(tmp_path)
    output = tmp_path / "timings.json"
    if where == "source_array":
        output = path / "timings.json"
    elif where == "source_group":
        group = tmp_path / "group.zarr"
        group.mkdir()
        path.rename(group / "0")
        path = group
        output = path / "timings.json"
    elif where == "existing":
        output.write_text("prior result")
    elif where == "broken_link":
        output.symlink_to(tmp_path / "absent")
    else:
        output = tmp_path / "timings.txt"
    assert bench.main(cli_args(path, output)) == 1
    if where == "existing":
        assert output.read_text() == "prior result"
    elif where == "broken_link":
        assert output.is_symlink()
    else:
        assert not output.exists()


@pytest.mark.parametrize("profile", [False, True])
def test_failed_report_write_cleans_up_staging(tmp_path, monkeypatch, capsys, profile):
    path, _ = volume(tmp_path)
    output = tmp_path / "timings.json"

    def fail(*args, **kwargs):
        raise OSError("controlled publication failure")

    monkeypatch.setattr(Path, "write_text", fail)
    args = cli_args(path, output)
    if profile:
        args.append("--profile-resources")
    assert bench.main(args) == 1
    stdout, stderr = capsys.readouterr()
    assert stdout == ""
    assert stderr.splitlines() == [
        "Volume-read benchmark failed: controlled publication failure"
    ]
    assert not output.exists()
    assert not list(tmp_path.glob(".timings-*"))


def test_missing_source_is_an_explicit_cli_failure_and_help_is_usable(tmp_path):
    output = tmp_path / "timings.json"
    result = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts/benchmark_volume_cartographer.py"),
            *cli_args(tmp_path / "absent", output),
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 1
    assert "Volume-read benchmark failed" in result.stderr
    assert not output.exists()
    assert not result.stdout
    help_result = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts/benchmark_volume_cartographer.py"),
            "--help",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=False,
    )
    assert help_result.returncode == 0


@pytest.mark.parametrize(
    "codec",
    [{"compressor": {"id": "zlib", "level": 1, "bogus": 1}}, {"filters": [5]}],
)
def test_unusable_codec_metadata_is_refused_with_the_array_path(tmp_path, codec):
    """Zarr raises TypeError when it builds a codec from these entries. #553 reports it as the reader's own
    ValueError, which the proofreader launcher catches, rather than a traceback."""
    path, _ = volume(tmp_path)
    metadata_path = path / ".zarray"
    metadata = json.loads(metadata_path.read_bytes())
    metadata.update(codec)
    metadata_path.write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="cannot open local Zarr volume") as error:
        FastLocalVolume(path)
    assert str(path) in str(error.value)
    assert isinstance(error.value.__cause__, TypeError)


@pytest.mark.parametrize("order", [1, "A", None])
def test_a_memory_order_other_than_c_or_f_is_refused_at_open(tmp_path, order):
    """Zarr v2 stores chunks in C or F order. Zarr 2.18 opens any other value, then raises TypeError, or reads in
    a layout the store never named, at the first chunk. The reader refuses it at open, with the array's path."""
    path, _ = volume(tmp_path)
    metadata_path = path / ".zarray"
    metadata = json.loads(metadata_path.read_bytes())
    metadata["order"] = order
    metadata_path.write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="invalid Zarr memory order") as error:
        FastLocalVolume(path)
    assert str(path) in str(error.value)


def test_a_fortran_order_volume_is_read_in_its_own_layout(tmp_path):
    path = tmp_path / "fortran.zarr"
    data = np.arange(4 * 6 * 8, dtype=np.uint16).reshape(4, 6, 8)
    zarr.open(
        str(path),
        mode="w",
        shape=data.shape,
        chunks=(2, 3, 4),
        dtype=data.dtype,
        order="F",
    )[:] = data
    source = FastLocalVolume(path)
    np.testing.assert_array_equal(
        source.get_chunk(1, 2, 3, 3, 4, 5), data[1:4, 2:6, 3:8]
    )


@pytest.mark.parametrize(
    ("where", "diagnostic"),
    [
        ("declared_root", "source and output paths must not overlap"),
        ("linked_level", "source and output paths must not overlap"),
        ("suffix", "benchmark report must end in .json"),
    ],
)
def test_a_report_destination_is_refused_before_any_timed_read(
    tmp_path, monkeypatch, capsys, where, diagnostic
):
    """#555 plans both the declared root and the selected array before timing: a destination in either, or one
    without a .json suffix, is refused without a read. The linked level 0 is the case only the array path catches."""
    selected, _ = volume(tmp_path, name="selected.zarr")
    group = tmp_path / "group.zarr"
    zarr.open_group(str(group), mode="w")
    (group / "0").symlink_to(selected, target_is_directory=True)
    output = {
        "declared_root": group / "timings.json",
        "linked_level": selected / "timings.json",
        "suffix": tmp_path / "timings.txt",
    }[where]
    monkeypatch.setattr(
        bench, "benchmark", lambda *a, **k: pytest.fail("the reads were timed")
    )
    assert bench.main(cli_args(group, output)) == 1
    stdout, stderr = capsys.readouterr()
    assert not stdout
    assert diagnostic in stderr
    assert not output.exists()


def test_an_upper_case_json_suffix_is_a_json_report(tmp_path, capsys):
    path, _ = volume(tmp_path)
    output = tmp_path / "timings.JSON"
    assert bench.main(cli_args(path, output)) == 0
    assert json.loads(output.read_text())["source"] == str(path)
    capsys.readouterr()


def test_report_cannot_land_in_a_root_selected_after_preflight(
    tmp_path, monkeypatch, capsys
):
    """The declared root is a link retargeted between planning and the benchmark open, to another group whose
    level 0 is the same array. Only the measured root, not the measured array, contains the destination."""
    array, _ = volume(tmp_path, name="array.zarr")
    planned, measured = tmp_path / "planned.zarr", tmp_path / "measured.zarr"
    for group in (planned, measured):
        zarr.open_group(str(group), mode="w")
        (group / "0").symlink_to(array, target_is_directory=True)
    root = tmp_path / "input.zarr"
    root.symlink_to(planned, target_is_directory=True)
    output = measured / "timings.json"
    benchmark = bench.benchmark

    def retarget_then_measure(*args, **kwargs):
        root.unlink()
        root.symlink_to(measured, target_is_directory=True)
        record = benchmark(*args, **kwargs)
        assert record["source_input"] == str(measured)
        assert record["source"] == str(array)
        return record

    monkeypatch.setattr(bench, "benchmark", retarget_then_measure)
    assert bench.main(cli_args(root, output)) == 1
    stdout, stderr = capsys.readouterr()
    assert not stdout
    assert "source and output paths must not overlap" in stderr
    assert not output.exists()


def test_the_reader_decodes_a_file_uri_before_it_selects_the_array(tmp_path):
    """#557's shared selector works on paths. The reader's local_volume_array_path, which the proofreader launcher
    and this benchmark also use, decodes a percent-encoded file URI first, then returns a group's linked level 0."""
    from volume_cartographer_wrapper.volume import local_volume_array_path

    array, _ = volume(tmp_path, name="array.zarr")
    group = tmp_path / "a group #1.zarr"
    zarr.open_group(str(group), mode="w")
    (group / "0").symlink_to(array, target_is_directory=True)
    uri = group.as_uri()
    assert "%20%231" in uri
    assert local_volume_array_path(uri) == array.resolve()
