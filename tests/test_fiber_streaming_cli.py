"""A tiled filter must not transfer the entire volume or corrupt its artifacts."""

import errno
import io
import json
import os
import stat
import tracemalloc
from pathlib import Path
from types import SimpleNamespace
from weakref import ref

import numpy as np
import pytest

from vesuvius_autoresearch.core import regional_memory
from vesuvius_autoresearch.core.file_modes import current_umask
from vesuvius_autoresearch.fibers import cli, detection, filter_artifacts, streaming


def arguments(source, output, *extra):
    return ["--input", str(source), "--output", str(output), "--device", "cpu", *extra]


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "ct.npy"
    np.save(path, np.random.default_rng(4).random((19, 23, 29)).astype(np.float32))
    return path


@pytest.mark.parametrize("alias", ["direct", "symlink", "hardlink"])
@pytest.mark.parametrize("role", ["output", "preview"])
def test_input_aliases_fail_before_filtering(
    source, tmp_path, monkeypatch, alias, role
):
    original = source.read_bytes()
    alias_path = source
    if alias != "direct":
        alias_path = tmp_path / f"alias_{role}.npy"
        if alias == "symlink":
            alias_path.symlink_to(source)
        else:
            os.link(source, alias_path)
    output = alias_path if role == "output" else tmp_path / "response.npy"
    extra = ["--preview", str(alias_path)] if role == "preview" else []
    monkeypatch.setattr(cli, "_backend", lambda *args: pytest.fail("allocated backend"))
    with pytest.raises(ValueError, match="collision|symlink"):
        cli.main(arguments(source, output, *extra))
    assert source.read_bytes() == original


def test_response_and_preview_cannot_share_an_output(source, tmp_path, monkeypatch):
    output = tmp_path / "result.npy"
    monkeypatch.setattr(cli, "_backend", lambda *args: pytest.fail("allocated backend"))
    with pytest.raises(ValueError, match="collision"):
        cli.main(arguments(source, output, "--preview", str(output)))
    assert not output.exists()


def test_exact_output_name_does_not_get_a_hidden_numpy_suffix(source, tmp_path):
    output = tmp_path / "response.exact"
    assert cli.main(arguments(source, output)) == 0
    assert output.is_file() and not output.with_suffix(".exact.npy").exists()
    np.testing.assert_allclose(
        np.load(output),
        detection.detect_vesselness(np.load(source)),
        atol=1e-7,
    )


@pytest.mark.parametrize("tiled", [False, True], ids=["dense", "tiled"])
@pytest.mark.parametrize("long_name", ["response", "preview"])
def test_long_artifact_names_publish_at_requested_paths(
    source, tmp_path, tiled, long_name
):
    output = tmp_path / (
        "r" * 251 + ".npy" if long_name == "response" else "response.npy"
    )
    preview = tmp_path / (
        "p" + "🧪" * 62 + ".png" if long_name == "preview" else "preview.png"
    )
    extra = ["--tiled", "--block-size", "16"] if tiled else []

    assert cli.main(arguments(source, output, "--preview", str(preview), *extra)) == 0
    expected = detection.detect_vesselness(np.load(source)).astype(np.float32)
    np.testing.assert_array_equal(np.load(output), expected)
    assert preview.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert set(tmp_path.iterdir()) == {source, output, preview}


@pytest.mark.parametrize(
    ("extra", "peak_rss"),
    [([], 125_829_120), (["--tiled", "--block-size", "16"], None)],
    ids=["dense", "streamed"],
)
def test_profile_resources_reports_after_publication(
    source, tmp_path, monkeypatch, capsys, extra, peak_rss
):
    plain = tmp_path / "plain.npy"
    profiled = tmp_path / "profiled.npy"
    observations = []

    def observe_peak():
        assert profiled.is_file()
        observations.append(peak_rss)
        return peak_rss

    monkeypatch.setattr(regional_memory, "process_lifetime_peak_rss_bytes", observe_peak)
    assert cli.main(arguments(source, plain, *extra)) == 0
    assert capsys.readouterr().err == ""
    assert observations == []

    assert cli.main(arguments(source, profiled, *extra, "--profile-resources")) == 0
    observed = capsys.readouterr()
    profile = json.loads(observed.err)
    elapsed = profile.pop("elapsed_seconds")
    assert np.isfinite(elapsed) and elapsed >= 0
    assert profile == {"process_lifetime_peak_rss_bytes": peak_rss}
    assert observations == [peak_rss]
    assert "backend=cpu" in observed.out
    assert plain.read_bytes() == profiled.read_bytes()


def test_dense_cli_bounds_score_validation_allocations(source, tmp_path, monkeypatch):
    scores = np.full((32, 64, 128), 0.25, dtype=np.float32)
    np.save(source, np.ones_like(scores))
    output = tmp_path / "response.npy"
    save = np.save
    peak = None

    def detect(_):
        tracemalloc.start()
        return scores

    def save_output(*args, **kwargs):
        nonlocal peak
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        save(*args, **kwargs)

    monkeypatch.setattr(cli, "detect_vesselness", detect)
    monkeypatch.setattr(np, "save", save_output)
    try:
        assert cli.main(arguments(source, output)) == 0
    finally:
        tracemalloc.stop()

    assert peak is not None and peak < scores.size
    np.testing.assert_array_equal(np.load(output), scores)


@pytest.mark.parametrize("dtype", [np.uint16, np.float16])
def test_dense_cli_releases_arrays_before_save_and_preview(tmp_path, monkeypatch, dtype):
    source, output, preview = (tmp_path / name for name in ("ct.npy", "result.npy", "preview.png"))
    np.save(source, np.ones((5, 7, 9), dtype=dtype))
    save = np.save
    write_preview = filter_artifacts.write_preview
    arrays = {}
    observed = []

    def detect(volume):
        assert volume.dtype == dtype
        assert not volume.flags.writeable and not volume.flags.owndata
        result = np.full(volume.shape, 0.25, dtype=np.float32)
        arrays["input"] = ref(volume)
        arrays["response"] = ref(result)
        return result

    def save_output(*args, **kwargs):
        observed.append(("save", arrays["input"]() is not None))
        save(*args, **kwargs)

    def render(path, projection):
        observed.append(("preview", arrays["response"]() is not None))
        np.testing.assert_array_equal(projection, np.full((7, 9), 0.25, dtype=np.float32))
        write_preview(path, projection)

    monkeypatch.setattr(cli, "detect_vesselness", detect)
    monkeypatch.setattr(np, "save", save_output)
    monkeypatch.setattr(filter_artifacts, "write_preview", render)

    assert cli.main(arguments(source, output, "--preview", str(preview))) == 0
    assert observed == [("save", False), ("preview", False)]
    np.testing.assert_array_equal(np.load(output), np.full((5, 7, 9), 0.25, dtype=np.float32))
    assert preview.is_file()


@pytest.mark.parametrize(
    "bad_value",
    [np.nan, np.inf, -np.inf, np.finfo(np.float64).max],
    ids=["nan", "posinf", "neginf", "float32-overflow"],
)
def test_dense_cli_refuses_nonfinite_float32_scores(source, tmp_path, monkeypatch, bad_value):
    scores = np.zeros(np.load(source).shape, dtype=np.float64)
    scores.flat[-1] = bad_value
    output, preview = tmp_path / "response.npy", tmp_path / "preview.png"
    output.write_bytes(b"previous response")
    preview.write_bytes(b"previous preview")
    monkeypatch.setattr(cli, "detect_vesselness", lambda _: scores)

    with np.errstate(over="ignore"), pytest.raises(ValueError, match="filter output must be finite"):
        cli.main(arguments(source, output, "--preview", str(preview)))

    assert output.read_bytes() == b"previous response"
    assert preview.read_bytes() == b"previous preview"


def test_failed_numpy_serialization_preserves_previous_output(
    source, tmp_path, monkeypatch
):
    output = tmp_path / "response.npy"
    output.write_bytes(b"previous complete array")

    def fail(stream, *args, **kwargs):
        stream.write(b"partial array")
        raise OSError("disk full")

    monkeypatch.setattr(np.lib.format, "write_array", fail)
    with pytest.raises(OSError, match="disk full"):
        cli.main(arguments(source, output))
    assert output.read_bytes() == b"previous complete array"


@pytest.mark.parametrize("filter_name", ["ridges", "vesselness"])
@pytest.mark.parametrize("dtype", [np.uint16, np.float16, np.float32, np.float64])
def test_streaming_matches_existing_tiled_filter(tmp_path, filter_name, dtype):
    rng = np.random.default_rng(42)
    raw = rng.integers(0, 60000, (21, 25, 29)).astype(dtype)
    source = tmp_path / "ct.npy"
    output = tmp_path / "response.npy"
    np.save(source, raw)
    reference = getattr(detection, f"detect_{filter_name}_tiled")(
        raw,
        block_size=8,
        halo=10,
    ).astype(np.float32)
    before = source.read_bytes()
    assert (
        cli.main(
            arguments(
                source,
                output,
                "--filter",
                filter_name,
                "--tiled",
                "--block-size",
                "8",
                "--halo",
                "10",
            )
        )
        == 0
    )
    result = np.load(output)
    assert result.shape == raw.shape and result.dtype == np.float32
    np.testing.assert_array_equal(result, reference)
    reference_file = tmp_path / "reference.npy"
    np.save(reference_file, reference, allow_pickle=False)
    assert output.read_bytes() == reference_file.read_bytes()
    assert source.read_bytes() == before


@pytest.mark.parametrize("to_device", [np.asarray, np.copy], ids=["default", "copy"])
def test_wide_float64_ct_smooths_in_dense_and_streamed_modes(to_device):
    reference = np.ones((19, 21, 33), dtype=np.float64)
    reference[..., :15] = -1
    reference[..., 15] = 0
    reference[8:11, 8:11, 5:8] = 0
    volume = reference * np.ldexp(1.0, 1023)
    volume.flags.writeable = False
    expected = detection.detect_ridges(reference)
    output = np.empty(volume.shape, dtype=np.float32)

    with np.errstate(over="raise", invalid="raise"):
        dense = detection.detect_ridges(volume)
        np.testing.assert_array_equal(dense, expected)
        tiled = detection.detect_ridges_tiled(volume, block_size=12, halo=10)
        np.testing.assert_array_equal(tiled, expected)
        streaming.filter_into(
            volume, output, filter_name="ridges", block_size=12, halo=10, to_device=to_device
        )
    np.testing.assert_array_equal(output, expected.astype(np.float32))


def test_tiled_transfer_is_bounded_by_halo_blocks(source, tmp_path, monkeypatch):
    shape = (29, 31, 33)
    np.save(source, np.ones(shape, np.float32))
    calls = []

    def transfer(volume):
        calls.append(volume.shape)
        assert all(value <= 28 for value in volume.shape), "transferred the full volume"
        return np.asarray(volume)

    fake = SimpleNamespace(asarray=transfer, asnumpy=np.asarray)
    # Model a working GPU's transfer boundary; numeric filtering remains CPU.
    monkeypatch.setattr(
        cli, "_array_backend", lambda device: (fake, "gpu"), raising=False
    )
    monkeypatch.setattr(
        cli, "_backend", lambda *args: pytest.fail("used dense transfer")
    )
    output = tmp_path / "response.npy"
    assert (
        cli.main(
            arguments(
                source,
                output,
                "--tiled",
                "--block-size",
                "8",
                "--halo",
                "24",
            )
        )
        == 0
    )
    tile_count = 4 * 4 * 5
    assert len(calls) == 2 * tile_count
    assert calls[0] == (16, 16, 16)
    assert all(max(block) <= 24 for block in calls[:tile_count])
    assert calls[tile_count] == (18, 18, 18)
    assert shape not in calls
    np.testing.assert_array_equal(np.load(output), np.zeros(shape, np.float32))


@pytest.mark.parametrize("dtype", [np.uint16, np.float16])
def test_streaming_cpu_range_reuses_promoted_tile(monkeypatch, dtype):
    volume = np.zeros((17, 20, 23), dtype=dtype)[..., ::-1]
    volume.flags.writeable = False
    output = np.empty(volume.shape, dtype=np.float32)

    class ReachedSmoothing(Exception):
        pass

    def stop_at_smoothing(block, *, sigma, output=None):
        assert block.shape == (16, 16, 16)
        assert block.dtype == np.float32
        assert block.flags.writeable and not np.shares_memory(block, volume)
        assert output is block
        raise ReachedSmoothing

    monkeypatch.setattr(detection.ndimage, "gaussian_filter", stop_at_smoothing)
    with pytest.raises(ReachedSmoothing):
        streaming.filter_into(volume, output, filter_name="ridges", block_size=8, halo=10)


def test_streaming_releases_range_input_after_smoothing(monkeypatch):
    volume = np.random.default_rng(72).integers(0, 4096, (17, 20, 23), dtype=np.uint16)
    output = np.empty(volume.shape, dtype=np.float32)

    class SmoothedTile:
        def __init__(self, block, *, sigma):
            self.source_ref = ref(block)
            self.values = detection.ndimage.gaussian_filter(block, sigma=sigma)

        def __getitem__(self, interior):
            assert self.source_ref() is None
            return self.values[interior]

    ndimage = SimpleNamespace(gaussian_filter=SmoothedTile)
    monkeypatch.setattr(streaming, "get_backend", lambda _: (np, ndimage))
    streaming.filter_into(
        volume, output, filter_name="ridges", block_size=8, halo=10, to_device=np.copy
    )

    np.testing.assert_array_equal(output, detection.detect_ridges(volume).astype(np.float32))


@pytest.mark.parametrize("dtype", [np.uint16, np.float16])
def test_streaming_cpu_scores_from_the_original_tile(monkeypatch, dtype):
    volume = np.zeros((17, 20, 23), dtype=dtype)[..., ::-1]
    volume.flags.writeable = False
    output = np.empty(volume.shape, dtype=np.float32)

    class ReachedScoring(Exception):
        pass

    def stop_at_scoring(block, *args, **kwargs):
        assert block.shape == (17, 18, 18)
        assert block.dtype == dtype
        assert not block.flags.writeable and np.shares_memory(block, volume)
        raise ReachedScoring

    monkeypatch.setattr(streaming, "_score_filter_block", stop_at_scoring)
    with pytest.raises(ReachedScoring):
        streaming.filter_into(volume, output, filter_name="ridges", block_size=8, halo=10)


@pytest.mark.parametrize("filter_name", ["ridges", "vesselness"])
def test_streaming_allocates_hessians_only_for_output_voxels(monkeypatch, filter_name):
    volume = np.random.default_rng(4090).random((17, 20, 23), dtype=np.float32)
    output = np.empty_like(volume)
    zeros = np.zeros
    matrix_shapes = []
    transfer_shapes = []
    input_ref = None

    def track_matrix(shape, *args, **kwargs):
        if isinstance(shape, tuple) and len(shape) == 5 and shape[-2:] == (3, 3):
            matrix_shapes.append(shape[:-2])
        return zeros(shape, *args, **kwargs)

    def to_device(block):
        nonlocal input_ref
        transferred = block.copy()
        input_ref = ref(transferred)
        return transferred

    class HostCopy:
        def __init__(self, response):
            self.response_ref = ref(response)
            self.values = response.copy()

        def __array__(self, dtype=None, copy=None):
            assert self.response_ref() is None
            return np.asarray(self.values, dtype=dtype, copy=copy)

    def to_host(response):
        assert input_ref is not None and input_ref() is None
        transfer_shapes.append(response.shape)
        return HostCopy(response)

    monkeypatch.setattr(np, "zeros", track_matrix)
    streaming.filter_into(
        volume,
        output,
        filter_name=filter_name,
        block_size=8,
        halo=10,
        to_device=to_device,
        to_host=to_host,
    )

    expected_shapes = [
        output[destination].shape
        for _, _, destination in streaming.blocks(volume.shape, 8, 10)
    ]
    assert matrix_shapes == expected_shapes
    assert transfer_shapes == expected_shapes


def test_streaming_bounds_host_score_validation_allocations(monkeypatch):
    volume = np.ones((32, 64, 128), dtype=np.float32)
    output = np.empty_like(volume)
    scores = np.full_like(volume, 0.25)
    monkeypatch.setattr(streaming, "_score_filter_block", lambda *args, **kwargs: scores)

    def to_host(response):
        # Isolate the allocations after the score tile has arrived.
        tracemalloc.start()
        return response

    try:
        streaming.filter_into(volume, output, filter_name="ridges", to_host=to_host)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < scores.size  # A voxel-sized Boolean mask exceeds this bound.
    np.testing.assert_array_equal(output, scores)


@pytest.mark.parametrize(
    "shape", [(17, 16, 18), (16, 17, 18), (16, 18, 17), (17, 17, 17)]
)
@pytest.mark.parametrize("filter_name", ["ridges", "vesselness"])
@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_minimum_halo_streaming_matches_dense_at_singleton_boundary(
    shape, filter_name, dtype
):
    volume = np.random.default_rng(2026).random(shape).astype(dtype)
    output = np.empty(shape, dtype=np.float32)
    streaming.filter_into(
        volume, output, filter_name=filter_name, block_size=8, halo=10
    )
    reference = getattr(detection, f"detect_{filter_name}")(volume.copy()).astype(
        np.float32
    )
    np.testing.assert_array_equal(output, reference)


@pytest.mark.parametrize("filter_name", ["ridges", "vesselness"])
def test_minimum_halo_cli_matches_dense_at_singleton_boundary(tmp_path, filter_name):
    volume = np.random.default_rng(2026).random((17, 17, 17))
    source, output = tmp_path / "ct.npy", tmp_path / "response.npy"
    np.save(source, volume)
    assert (
        cli.main(
            arguments(
                source,
                output,
                "--filter",
                filter_name,
                "--tiled",
                "--block-size",
                "8",
                "--halo",
                "10",
            )
        )
        == 0
    )
    reference = getattr(detection, f"detect_{filter_name}")(volume.copy()).astype(
        np.float32
    )
    np.testing.assert_array_equal(np.load(output), reference)


def test_tiled_cli_memory_maps_input_and_output(source, tmp_path, monkeypatch):
    from vesuvius_autoresearch.fibers import streaming

    original = streaming.filter_into
    seen = []

    def inspect(volume, output, **kwargs):
        assert isinstance(volume, np.memmap) and volume.mode == "r"
        assert isinstance(output, np.memmap)
        seen.append(True)
        return original(volume, output, **kwargs)

    monkeypatch.setattr(streaming, "filter_into", inspect)
    assert cli.main(arguments(source, tmp_path / "out.npy", "--tiled")) == 0
    assert seen


def test_invalid_halo_fails_before_backend_allocation(source, tmp_path, monkeypatch):
    monkeypatch.setattr(
        cli, "_backend", lambda *args: pytest.fail("allocated dense GPU")
    )
    monkeypatch.setattr(
        cli, "_array_backend", lambda *args: pytest.fail("probed GPU"), raising=False
    )
    with pytest.raises(ValueError, match="halo"):
        cli.main(arguments(source, tmp_path / "out.npy", "--tiled", "--halo", "1"))


@pytest.mark.parametrize(
    ("where", "bad_value"),
    [
        ("input", np.nan),
        ("filter response", np.nan),
        ("filter response", np.inf),
        ("filter response", -np.inf),
    ],
    ids=["input-nan", "response-nan", "response-posinf", "response-neginf"],
)
def test_nonfinite_late_block_never_replaces_previous_output(
    source, tmp_path, monkeypatch, where, bad_value
):
    volume = np.random.default_rng(5).random((31, 33, 35)).astype(np.float32)
    if where == "input":  # refused by the input check, before any block
        volume[-1, -1, -1] = bad_value
    else:  # every earlier block filters cleanly; the last one does not
        count = sum(1 for _ in streaming.blocks(volume.shape, 8, 16))
        calls, real = [], streaming._vesselness_response

        def late_nonfinite(*args):
            calls.append(None)
            result = real(*args)
            if len(calls) == count:
                result.flat[-1] = bad_value
            return result

        monkeypatch.setattr(streaming, "_vesselness_response", late_nonfinite)
    np.save(source, volume)
    output = tmp_path / "out.npy"
    output.write_bytes(b"previous complete array")
    with pytest.raises(ValueError, match="finite"):
        cli.main(arguments(source, output, "--tiled", "--block-size", "8"))
    assert output.read_bytes() == b"previous complete array"


@pytest.mark.parametrize("tiled", [False, True])
@pytest.mark.parametrize("readonly", [False, True])
def test_preview_matches_the_published_response_and_permissions(
    source, tmp_path, tiled, readonly
):
    from matplotlib import pyplot as plt
    from PIL import Image

    output, preview = tmp_path / "array.exact", tmp_path / "image.exact"
    extra = ["--tiled", "--block-size", "8", "--halo", "10"] if tiled else []
    args = arguments(source, output, "--preview", str(preview), *extra)
    assert cli.main(args) == 0
    assert stat.S_IMODE(output.stat().st_mode) == 0o666 & ~current_umask()
    assert stat.S_IMODE(preview.stat().st_mode) == 0o666 & ~current_umask()
    reference = io.BytesIO()
    plt.imsave(reference, np.load(output).mean(axis=0), cmap="magma", format="png")
    reference.seek(0)
    with Image.open(preview) as actual, Image.open(reference) as expected:
        assert actual.format == "PNG"
        np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected))
    output_mode = 0o444 if readonly else 0o640
    preview_mode = 0o400 if readonly else 0o604
    output.chmod(output_mode)
    preview.chmod(preview_mode)
    assert cli.main(args) == 0
    assert stat.S_IMODE(output.stat().st_mode) == output_mode
    assert stat.S_IMODE(preview.stat().st_mode) == preview_mode
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "array.exact",
        "ct.npy",
        "image.exact",
    ]


def test_failed_preview_serialization_keeps_both_previous_artifacts(
    source, tmp_path, monkeypatch
):
    from vesuvius_autoresearch.fibers import filter_artifacts

    output, preview = tmp_path / "array.npy", tmp_path / "preview.png"
    output.write_bytes(b"old complete response")
    preview.write_bytes(b"old complete preview")

    def fail(path, projection):
        path.write_bytes(b"partial PNG")
        raise OSError("preview save failed")

    monkeypatch.setattr(filter_artifacts, "write_preview", fail)
    with pytest.raises(OSError, match="preview save failed"):
        cli.main(arguments(source, output, "--preview", str(preview), "--tiled"))
    assert output.read_bytes() == b"old complete response"
    assert preview.read_bytes() == b"old complete preview"
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "array.npy",
        "ct.npy",
        "preview.png",
    ]


@pytest.mark.parametrize("failure", ["response", "preview"])
def test_publication_failure_cannot_leave_the_old_requested_preview(
    source, tmp_path, monkeypatch, failure
):
    from vesuvius_autoresearch.fibers import filter_artifacts

    output, preview = tmp_path / "array.npy", tmp_path / "preview.png"
    output.write_bytes(b"old response")
    preview.write_bytes(b"old preview")
    replace = filter_artifacts.os.replace

    def fail(src, dst):
        if Path(dst) == (output if failure == "response" else preview):
            raise OSError("rename failed")
        return replace(src, dst)

    monkeypatch.setattr(filter_artifacts.os, "replace", fail)
    with pytest.raises(OSError, match="rename failed"):
        cli.main(arguments(source, output, "--preview", str(preview), "--tiled"))
    assert not preview.exists()
    if failure == "response":
        assert output.read_bytes() == b"old response"
    else:
        assert np.load(output).shape == np.load(source).shape
    assert sorted(path.name for path in tmp_path.iterdir()) == ["array.npy", "ct.npy"]


def test_source_changes_refuse_publication(source, tmp_path, monkeypatch):
    from vesuvius_autoresearch.fibers import streaming

    output = tmp_path / "out.npy"
    output.write_bytes(b"old response")
    original = streaming.filter_into

    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        info = source.stat()
        os.utime(source, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
        return result

    monkeypatch.setattr(streaming, "filter_into", changed)
    with pytest.raises(ValueError, match="input CT changed"):
        cli.main(arguments(source, output, "--tiled"))
    assert output.read_bytes() == b"old response"


@pytest.mark.parametrize("role", ["response", "preview"])
def test_output_aliases_created_during_filtering_are_rechecked(
    source, tmp_path, monkeypatch, role
):
    from vesuvius_autoresearch.fibers import streaming

    output, preview = tmp_path / "out.npy", tmp_path / "preview.png"
    before = source.read_bytes()
    original = streaming.filter_into

    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        (output if role == "response" else preview).symlink_to(source)
        return result

    monkeypatch.setattr(streaming, "filter_into", changed)
    with pytest.raises(ValueError, match="symlink|collision"):
        cli.main(arguments(source, output, "--preview", str(preview), "--tiled"))
    assert source.read_bytes() == before


@pytest.mark.parametrize("kind", ["directory", "fifo", "broken_symlink"])
@pytest.mark.parametrize("role", ["response", "preview"])
def test_nonregular_outputs_fail_before_device_resolution(
    source, tmp_path, monkeypatch, kind, role
):
    invalid = tmp_path / "invalid"
    if kind == "directory":
        invalid.mkdir()
    elif kind == "fifo":
        os.mkfifo(invalid)
    else:
        invalid.symlink_to(tmp_path / "absent")
    monkeypatch.setattr(cli, "_array_backend", lambda *args: pytest.fail("probed GPU"))
    output = invalid if role == "response" else tmp_path / "out.npy"
    preview = invalid if role == "preview" else tmp_path / "preview.png"
    with pytest.raises(ValueError, match="regular file|symlink"):
        cli.main(arguments(source, output, "--preview", str(preview), "--tiled"))


def test_tiled_allocation_failure_is_not_retried_on_cpu(source, tmp_path, monkeypatch):
    output = tmp_path / "out.npy"
    output.write_bytes(b"old response")
    calls = []

    def fail(volume):
        calls.append(volume.shape)
        raise MemoryError("GPU out of memory")

    fake = SimpleNamespace(asarray=fail, asnumpy=np.asarray)
    monkeypatch.setattr(cli, "_array_backend", lambda *args: (fake, "gpu"))
    with pytest.raises(MemoryError, match="GPU out of memory"):
        cli.main(arguments(source, output, "--tiled"))
    assert len(calls) == 1
    assert output.read_bytes() == b"old response"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["ct.npy", "out.npy"]


def test_fortran_order_streaming_preserves_the_response(source, tmp_path):
    volume = np.asfortranarray(np.load(source))
    np.save(source, volume)
    output = tmp_path / "out.npy"
    assert (
        cli.main(
            arguments(source, output, "--tiled", "--block-size", "8", "--halo", "10")
        )
        == 0
    )
    expected = detection.detect_vesselness_tiled(volume, block_size=8, halo=10).astype(
        np.float32
    )
    np.testing.assert_array_equal(np.load(output), expected)


def test_output_reservation_failure_happens_before_device_transfer(
    source, tmp_path, monkeypatch
):
    from vesuvius_autoresearch.fibers import filter_artifacts

    output = tmp_path / "out.npy"
    output.write_bytes(b"old response")

    def fail(*args):
        raise OSError(errno.ENOSPC, "disk full")

    fake = SimpleNamespace(
        asarray=lambda *args: pytest.fail("transferred a block"),
        asnumpy=np.asarray,
    )
    monkeypatch.setattr(cli, "_array_backend", lambda *args: (fake, "gpu"))
    monkeypatch.setattr(filter_artifacts.os, "posix_fallocate", fail, raising=False)
    with pytest.raises(OSError, match="disk full"):
        cli.main(arguments(source, output, "--tiled"))
    assert output.read_bytes() == b"old response"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["ct.npy", "out.npy"]


def test_unsupported_reservation_keeps_filesystem_compatibility(
    source, tmp_path, monkeypatch
):
    from vesuvius_autoresearch.fibers import filter_artifacts

    def unsupported(*args):
        raise OSError(errno.EOPNOTSUPP, "not supported")

    monkeypatch.setattr(
        filter_artifacts.os, "posix_fallocate", unsupported, raising=False
    )
    output = tmp_path / "out.npy"
    assert cli.main(arguments(source, output, "--tiled")) == 0
    assert np.isfinite(np.load(output)).all()
