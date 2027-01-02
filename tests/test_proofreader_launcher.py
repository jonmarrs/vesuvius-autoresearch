"""Verify the launcher/config contract without importing Napari or opening a GUI."""

import json
import math
import os
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import zarr

from scripts import launch_proofreader as launcher


def _volumes(tmp_path, shape=(8, 16, 16), label_dtype="u1"):
    ct, labels = tmp_path / "ct.zarr", tmp_path / "labels.zarr"
    for path, dtype in ((ct, "u1"), (labels, label_dtype)):
        zarr.open(str(path), mode="w", shape=shape, dtype=dtype)
    return ct, labels


def _arguments(ct, labels):
    return ["--volume", str(ct), "--predictions", str(labels), "--patch-size", "8"]


@pytest.mark.parametrize("returncode", [0, 23])
def test_launch_from_another_directory_uses_valid_config_and_propagates_exit(
    tmp_path, monkeypatch, returncode
):
    ct, labels = _volumes(tmp_path)
    monkeypatch.chdir(tmp_path)
    previous = tmp_path / "proofreader_config.json"
    previous.write_text("unrelated existing config")
    configs = []

    def run(command, **kwargs):
        assert command[0] == sys.executable
        assert (
            Path(command[1])
            == launcher.ROOT / "villa/segmentation/vc_proofreader/main.py"
        )
        assert kwargs["cwd"] == launcher.ROOT
        config_path = Path(command[command.index("--config") + 1])
        configs.append(config_path)
        config = json.loads(config_path.read_text())
        assert config["patch_size"] == 8
        assert config["min_z"] == 0
        assert config["dataset_out_path"] == str(
            tmp_path / "local_data/Proofread_Patches"
        )
        assert config["volumes"]["Autoresearch_Prediction"] == {
            "volume_path": str(ct),
            "label_path": str(labels),
        }
        return SimpleNamespace(returncode=returncode)

    monkeypatch.setattr(launcher.subprocess, "run", run)
    assert launcher.main(_arguments(ct, labels)) == returncode
    assert previous.read_text() == "unrelated existing config"
    assert not configs[0].exists()


@pytest.mark.parametrize(
    "failure",
    ["shape", "float_labels", "patch_size", "overlap", "same_input", "existing_output"],
)
def test_invalid_handoffs_fail_without_launch_or_output(
    tmp_path, monkeypatch, capsys, failure
):
    ct, labels = _volumes(
        tmp_path, label_dtype="f4" if failure == "float_labels" else "u1"
    )
    monkeypatch.chdir(tmp_path)
    argv = _arguments(ct, labels)
    if failure == "shape":
        zarr.open(str(labels), mode="w", shape=(1, 16, 16), dtype="u1")
    elif failure == "patch_size":
        argv[-1] = "64"
    elif failure == "overlap":
        argv.extend(["--out-dir", str(ct / "patches")])
    elif failure == "same_input":
        argv[argv.index("--predictions") + 1] = str(ct)
    elif failure == "existing_output":
        output = tmp_path / "old_session"
        output.mkdir()
        (output / "progress.json").write_text("previous session")
        argv.extend(["--out-dir", str(output)])
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: pytest.fail("GUI launched")
    )
    assert launcher.main(argv) == 1
    assert "Proofreader launch failed:" in capsys.readouterr().err
    assert not (tmp_path / "local_data").exists()


@pytest.mark.parametrize("last_label", [255, 256])
@pytest.mark.parametrize(
    ("chunks", "expected_spans"),
    [
        ((80, 8, 8), [(0, 80), (80, 80)]),
        ((128, 32, 64), [(0, 128), (128, 128)]),
        ((80, 64, 64), [(0, 64), (64, 16), (80, 49)]),
    ],
)
def test_unrecorded_label_scan_keeps_bounded_reads_within_chunks(
    tmp_path, monkeypatch, capsys, last_label, chunks, expected_spans
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    _, height, width = chunks
    shape = (129, height, width)
    ct, labels = _volumes(tmp_path, shape=shape, label_dtype="u2")
    array = zarr.open_array(
        str(labels), mode="w", shape=shape, chunks=chunks, dtype="u2"
    )
    array[:] = 1
    array[-1, -1, -1] = last_label
    get_chunk = FastLocalVolume.get_chunk
    reads, launches = [], []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    def launch(command, **kwargs):
        launches.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    monkeypatch.setattr(launcher.subprocess, "run", launch)
    monkeypatch.chdir(tmp_path)
    status = launcher.main(_arguments(ct, labels))

    expected_reads = [(z, 0, 0, depth, height, width) for z, depth in expected_spans]
    if last_label == 256:
        assert reads in (expected_reads, expected_reads[-1:])
        assert status == 1 and not launches
        assert "proofreader labels must be in 0..255" in capsys.readouterr().err
    else:
        assert sorted(reads) == expected_reads
        assert status == 0 and len(launches) == 1


@pytest.mark.parametrize(
    ("shape", "chunks", "expected_decodes"),
    [
        ((16, 128, 128), (64, 128, 128), 1),
        ((17, 128, 128), (64, 128, 128), 2),
        ((75, 76, 91), (75, 76, 91), 2),
    ],
)
@pytest.mark.parametrize("last_label", [255, 256])
@pytest.mark.parametrize("fill", [0, None, 256])
def test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent(
    tmp_path, monkeypatch, capsys, shape, chunks, expected_decodes, last_label, fill
):
    from numcodecs import Zlib

    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=chunks,
        dtype="u2",
        compressor=Zlib(level=1),
        fill_value=fill,
    )
    array[:] = 1
    array[-1, -1, -1] = last_label
    decode = Zlib.decode
    get_chunk = FastLocalVolume.get_chunk
    decodes = []

    def track_decode(self, *args, **kwargs):
        decodes.append(self)
        return decode(self, *args, **kwargs)

    def bounded_read(self, *region):
        assert math.prod(region[3:]) <= 64**3
        return get_chunk(self, *region)

    monkeypatch.setattr(Zlib, "decode", track_decode)
    monkeypatch.setattr(FastLocalVolume, "get_chunk", bounded_read)
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0)
    )
    monkeypatch.chdir(tmp_path)
    status = launcher.main(_arguments(ct, labels))

    assert len(decodes) == expected_decodes
    if last_label == 256:
        assert status == 1
        assert "proofreader labels must be in 0..255" in capsys.readouterr().err
    else:
        assert status == 0


@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize(
    ("dtype", "fill"),
    [("bool", None), ("u1", None), ("i2", None), ("i2", -1), ("u2", 256)],
)
def test_unrecorded_invalid_fill_requires_all_chunks(
    tmp_path, monkeypatch, capsys, separator, dtype, fill
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    shape = (9, 10, 11)
    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=(4, 8, 8),
        dtype=dtype,
        fill_value=fill,
        dimension_separator=separator,
    )
    array[:] = 1
    monkeypatch.chdir(tmp_path)
    launches = []

    def launch(command, **kwargs):
        launches.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(launcher.subprocess, "run", launch)
    argv = _arguments(ct, labels)
    assert launcher.main(argv) == 0
    assert len(launches) == 1

    key = separator.join(("2", "1", "1"))
    chunk = labels / key
    chunk.unlink()
    chunk.mkdir()
    get_chunk = FastLocalVolume.get_chunk
    reads = []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: pytest.fail("GUI launched")
    )
    assert launcher.main(argv) == 1
    assert not reads, f"read {len(reads)} label chunks before detecting the missing key"
    diagnostic = capsys.readouterr().err
    expected_fill = "undefined fill_value" if fill is None else f"fill_value={fill}"
    assert expected_fill in diagnostic
    assert str(labels) in diagnostic
    assert f"missing chunk {key}" in diagnostic
    assert not (tmp_path / "local_data").exists()


@pytest.mark.parametrize(("separator", "fill"), [(".", 0), ("/", 3)])
@pytest.mark.parametrize("last_label", [255, 256])
def test_unrecorded_label_scan_skips_missing_chunks_with_valid_fill(
    tmp_path, monkeypatch, capsys, separator, fill, last_label
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    shape, chunks = (1025, 8, 8), (8, 8, 8)
    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=chunks,
        dtype="u2",
        fill_value=fill,
        dimension_separator=separator,
    )
    array[0] = 42
    array[-1] = last_label
    decoy = labels / separator.join(("01", "0", "0"))
    decoy.parent.mkdir(parents=True, exist_ok=True)
    decoy.write_bytes(b"not a canonical chunk")
    out_of_grid = labels / separator.join(("129", "0", "0"))
    out_of_grid.parent.mkdir(parents=True, exist_ok=True)
    out_of_grid.write_bytes(b"outside the volume")

    is_file = Path.is_file
    probes = []

    def track_file(path):
        if path.is_relative_to(labels) and path.name != ".zarray":
            probes.append(path)
        return is_file(path)

    monkeypatch.setattr(Path, "is_file", track_file)
    get_chunk = FastLocalVolume.get_chunk
    reads, launches = [], []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    def launch(command, **kwargs):
        launches.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    monkeypatch.setattr(launcher.subprocess, "run", launch)
    monkeypatch.chdir(tmp_path)
    status = launcher.main(_arguments(ct, labels))
    assert not probes, f"checked {len(probes)} logical chunk paths"
    expected_reads = [(0, 0, 0, *chunks), (1024, 0, 0, *chunks)]
    if last_label == 256:
        assert reads in (expected_reads, expected_reads[-1:])
        assert status == 1 and not launches
        assert "proofreader labels must be in 0..255" in capsys.readouterr().err
    else:
        assert sorted(reads) == expected_reads
        assert status == 0 and len(launches) == 1


@pytest.mark.parametrize("separator", [".", "/"])
def test_unrecorded_label_scan_can_read_chunks_without_listing(
    tmp_path, monkeypatch, separator
):
    ct, labels = _volumes(tmp_path)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype="u2",
        fill_value=0,
        dimension_separator=separator,
    )
    array[-1, -1, -1] = 256
    restricted = labels / "1" if separator == "/" else labels
    scandir = os.scandir
    blocked = []

    def restrict_listing(path):
        if Path(path) == restricted:
            blocked.append(path)
            raise PermissionError("directory listing denied")
        return scandir(path)

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", restrict_listing)
        with pytest.raises(ValueError, match="proofreader labels must be in 0..255"):
            launcher._inputs(ct, labels, tmp_path / "out", 8)
    assert len(blocked) == 1


@pytest.mark.parametrize("last_label", [255, 256])
def test_denied_slash_listing_only_probes_that_subtree(
    tmp_path, monkeypatch, capsys, last_label
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    shape, chunks = (1025, 16, 16), (8, 8, 8)
    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(labels), mode="w", shape=shape, chunks=chunks, dtype="u2",
        fill_value=3, dimension_separator="/",
    )  # fmt: skip
    array[0, 0, 0] = 42
    array[-1, -1, -1] = last_label
    restricted = labels / "128" / "1"
    scandir, is_file = os.scandir, Path.is_file
    get_chunk = FastLocalVolume.get_chunk
    probes, reads = [], []

    def restrict_listing(path):
        if isinstance(path, int):
            return scandir(path)
        current = Path(path)
        if current == restricted:
            raise PermissionError("directory listing denied")
        if current == labels:
            with scandir(path) as entries:
                return nullcontext(sorted(entries, key=lambda entry: entry.name))
        return scandir(path)

    def track_file(path):
        if path.is_relative_to(labels) and path.name != ".zarray":
            probes.append(path)
        return is_file(path)

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", restrict_listing)
        patch.setattr(Path, "is_file", track_file)
        patch.setattr(FastLocalVolume, "get_chunk", track_read)
        status = launcher.main([*_arguments(ct, labels), "--preflight-only"])

    assert status == int(last_label == 256)
    if status:
        assert "proofreader labels must be in 0..255" in capsys.readouterr().err
    assert reads == [(0, 0, 0, *chunks), (1024, 8, 8, *chunks)]
    assert probes == [restricted / "0", restricted / "1"]


@pytest.mark.parametrize(("recorded", "peak_rss"), [(False, 65536), (True, None)])
def test_profile_resources_reports_preflight_before_launched_child(
    tmp_path, monkeypatch, capsys, recorded, peak_rss
):
    from vesuvius_autoresearch.core import regional_memory

    ct, labels = _volumes(tmp_path)
    output = tmp_path / "session"
    argv = [*_arguments(ct, labels), "--out-dir", str(output), "--profile-resources"]
    if recorded:
        argv.append("--record-session")
    times = iter((100.0, 100.25))
    monkeypatch.setattr(launcher, "perf_counter", lambda: next(times), raising=False)
    monkeypatch.setattr(
        regional_memory, "process_lifetime_peak_rss_bytes", lambda: peak_rss
    )

    def launch(command, **kwargs):
        streams = capsys.readouterr()
        assert json.loads(streams.err) == {
            "elapsed_seconds": 0.25,
            "process_lifetime_peak_rss_bytes": peak_rss,
        }
        assert "Launching VC Proofreader" in streams.out
        assert (output / "autoresearch_session.json").is_file() == recorded
        return SimpleNamespace(returncode=23)

    monkeypatch.setattr(launcher.subprocess, "run", launch)
    assert launcher.main(argv) == 23
    assert not capsys.readouterr().err


@pytest.mark.parametrize("recorded", [False, True])
@pytest.mark.parametrize("last_label", [255, 256])
def test_preflight_only_validates_without_launch_or_receipt(
    tmp_path, monkeypatch, capsys, recorded, last_label
):
    from vesuvius_autoresearch.core import proofreader_session

    ct, labels = _volumes(tmp_path, label_dtype="u2")
    zarr.open_array(str(labels), mode="r+")[-1, -1, -1] = last_label
    output = tmp_path / "session"
    argv = [
        *_arguments(ct, labels),
        "--out-dir",
        str(output),
        "--preflight-only",
        "--profile-resources",
    ]
    if recorded:
        argv.append("--record-session")

    fingerprint_inventory = proofreader_session._fingerprint_inventory
    hash_source_files = proofreader_session._hash_source_files
    inventoried, hashed = [], []

    def observe_inventory(path, budget):
        inventoried.append(path)
        return fingerprint_inventory(path, budget)

    def observe_hash(path, *args):
        hashed.append(path)
        return hash_source_files(path, *args)

    monkeypatch.setattr(
        proofreader_session, "_fingerprint_inventory", observe_inventory
    )
    monkeypatch.setattr(proofreader_session, "_hash_source_files", observe_hash)
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: pytest.fail("GUI launched")
    )
    status = launcher.main(argv)
    streams = capsys.readouterr()
    assert inventoried == ([ct, labels] if recorded else [])
    assert hashed == ([ct, labels] if recorded and last_label == 255 else [])
    assert not output.exists()
    if last_label == 255:
        assert status == 0 and streams.out == "Proofreader preflight passed.\n"
        assert json.loads(streams.err)["elapsed_seconds"] >= 0
    else:
        assert status == 1 and not streams.out
        assert "proofreader labels must be in 0..255" in streams.err
        assert "elapsed_seconds" not in streams.err


@pytest.mark.parametrize(
    ("dtype", "limit", "expected_status", "expected_decodes"),
    [("u2", 4096, 1, 0), ("u2", 2**21, 0, 2), ("u2", None, 0, 2), ("u1", 4096, 0, 0)],
)
def test_regular_preflight_bounds_decoded_label_chunks_when_requested(
    tmp_path, monkeypatch, capsys, dtype, limit, expected_status, expected_decodes
):
    from numcodecs import Zlib

    from volume_cartographer_wrapper.volume import FastLocalVolume

    shape = (17, 128, 128)
    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=(64, 128, 128),
        dtype=dtype,
        compressor=Zlib(level=6),
    )
    array[:] = 1
    assert (labels / "0.0.0").stat().st_size < 4096
    decode = Zlib.decode
    get_chunk = FastLocalVolume.get_chunk
    decodes = []

    def track_decode(self, *args, **kwargs):
        decodes.append(self)
        return decode(self, *args, **kwargs)

    def bounded_read(self, *region):
        assert math.prod(region[3:]) <= 64**3
        return get_chunk(self, *region)

    monkeypatch.setattr(Zlib, "decode", track_decode)
    monkeypatch.setattr(FastLocalVolume, "get_chunk", bounded_read)
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: pytest.fail("GUI launched")
    )
    output = tmp_path / "session"
    argv = [*_arguments(ct, labels), "--out-dir", str(output), "--preflight-only"]
    if limit is not None:
        argv.extend(["--max-file-bytes", str(limit)])

    status = launcher.main(argv)
    streams = capsys.readouterr()
    assert (status, len(decodes)) == (expected_status, expected_decodes)
    assert not output.exists()
    if expected_status:
        assert "decoded label chunk exceeds max_file_bytes=4096" in streams.err
        assert "2097152 bytes" in streams.err
    else:
        assert streams.out == "Proofreader preflight passed.\n"


@pytest.mark.parametrize("recorded", [False, True])
def test_decoded_label_budget_is_checked_before_chunk_coverage(
    tmp_path, monkeypatch, capsys, recorded
):
    from vesuvius_autoresearch.core import proofreader_session

    shape = (8, 16, 16)
    ct, labels = _volumes(tmp_path, shape=shape)
    volume = zarr.open_array(
        str(ct), mode="w", shape=shape, chunks=(1, 8, 8), dtype="u1", fill_value=None
    )
    volume[:] = 42
    zarr.open_array(str(labels), mode="w", shape=shape, chunks=(16, 32, 32), dtype="u2")
    coverage = proofreader_session._check_ct_chunk_coverage
    checked = []

    def track_coverage(*args, **kwargs):
        checked.append(True)
        return coverage(*args, **kwargs)

    monkeypatch.setattr(proofreader_session, "_check_ct_chunk_coverage", track_coverage)
    output = tmp_path / "session"
    argv = [
        *_arguments(ct, labels),
        "--preflight-only", "--out-dir", str(output),
        "--max-file-bytes", "4096",
    ]  # fmt: skip
    if recorded:
        argv.append("--record-session")

    assert launcher.main(argv) == 1
    assert "decoded label chunk exceeds max_file_bytes=4096" in capsys.readouterr().err
    assert not checked
    assert not output.exists()

    argv[argv.index("--max-file-bytes") + 1] = "32768"
    assert launcher.main(argv) == 0
    assert capsys.readouterr().out == "Proofreader preflight passed.\n"
    assert checked == [True]
    assert not output.exists()


@pytest.mark.parametrize("recorded", [False, True])
@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize(("fill", "missing"), [(None, False), (None, True), (0, True)])
def test_ct_coverage_requires_defined_values(
    tmp_path, monkeypatch, capsys, recorded, separator, fill, missing
):
    shape = (9, 10, 11)
    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(ct),
        mode="w",
        shape=shape,
        chunks=(4, 8, 8),
        dtype="u1",
        fill_value=fill,
        dimension_separator=separator,
    )
    array[:] = 42
    key = separator.join(("2", "1", "1"))
    if missing:
        (ct / key).unlink()
        (ct / key).mkdir()
    output = tmp_path / "session"
    argv = [*_arguments(ct, labels), "--out-dir", str(output)]
    if recorded:
        argv.append("--record-session")
    launches = []

    def launch(command, **kwargs):
        launches.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(launcher.subprocess, "run", launch)
    result = launcher.main(argv)
    if fill is None and missing:
        assert result == 1 and not launches and not output.exists()
        diagnostic = capsys.readouterr().err
        assert "CT Zarr" in diagnostic and "undefined fill_value" in diagnostic
        assert str(ct) in diagnostic
        if not recorded:
            assert f"missing chunk {key}" in diagnostic
    else:
        assert result == 0 and len(launches) == 1
        assert (output / "autoresearch_session.json").is_file() == recorded


@pytest.mark.parametrize("recorded", [False, True])
@pytest.mark.parametrize("separator", [".", "/"])
def test_label_range_scan_refuses_chunk_removed_after_coverage(
    tmp_path, monkeypatch, capsys, recorded, separator
):
    shape = (8, 16, 16)
    ct, labels = _volumes(tmp_path, shape=shape)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=(4, 8, 8),
        dtype="u2",
        fill_value=None,
        dimension_separator=separator,
    )
    array[:] = 197
    key = separator.join(("0", "0", "0"))
    chunk = labels / key
    get_selection = zarr.Array._get_selection
    label_reads = []

    def remove_before_fetch(array, indexer, out=None, fields=None):
        if array.store.path == str(labels):
            label_reads.append(indexer.shape)
            if len(label_reads) == 1:
                chunk.unlink()
                # Missing undefined-fill chunks leave the destination untouched.
                out = np.full(indexer.shape, 197, dtype=array.dtype)
        return get_selection(array, indexer, out=out, fields=fields)

    launches = []

    def launch(command, **kwargs):
        launches.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(zarr.Array, "_get_selection", remove_before_fetch)
    monkeypatch.setattr(launcher.subprocess, "run", launch)
    output = tmp_path / "session"
    argv = [*_arguments(ct, labels), "--out-dir", str(output)]
    if recorded:
        argv.append("--record-session")

    assert launcher.main(argv) == 1
    assert not chunk.exists()
    assert label_reads == [(4, 8, 8)]
    assert not launches and not output.exists()
    assert f"undefined fill_value and missing chunk {key}" in capsys.readouterr().err


def test_help_does_not_load_scientific_or_gui_dependencies(tmp_path):
    result = subprocess.run(
        [sys.executable, "-S", str(Path(launcher.__file__).resolve()), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert "categorical" in result.stdout


@pytest.mark.parametrize("record", [False, True])
def test_malformed_source_metadata_is_reported_before_gui(
    tmp_path, monkeypatch, capsys, record
):
    ct, labels = _volumes(tmp_path)
    (ct / ".zarray").write_text("null")
    output = tmp_path / "session"
    argv = [*_arguments(ct, labels), "--out-dir", str(output)]
    if record:
        argv.append("--record-session")
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: pytest.fail("GUI launched")
    )
    assert launcher.main(argv) == 1
    diagnostic = capsys.readouterr().err
    assert "cannot open local Zarr volume" in diagnostic and str(ct) in diagnostic
    assert not output.exists()


@pytest.mark.parametrize(
    ("dtype", "values", "accepted"),
    [
        ("u2", [0, 255], True),
        ("u2", [256], False),
        ("u2", [300], False),
        ("u2", [65535], False),
        ("i2", [-1], False),
        ("i2", [-32768], False),
        ("i2", [0, 255], True),
        ("u8", [2**64 - 1], False),
        ("u1", [0, 255], True),
        ("b1", [False, True], True),
    ],
)
def test_label_range_is_lossless_before_launch_and_preserves_inputs(
    tmp_path, monkeypatch, capsys, dtype, values, accepted
):
    ct, labels = _volumes(tmp_path, shape=(66, 8, 8), label_dtype=dtype)
    array = zarr.open(str(labels), mode="r+")
    array[0, 0, 0] = values[0]
    array[-1, -1, -1] = values[-1]  # Beyond the first bounded scan block.
    before_values = array[:]
    before = {
        str(path.relative_to(tmp_path)): path.read_bytes()
        for path in tmp_path.rglob("*")
        if path.is_file()
    }
    launched = []

    def run(command, **kwargs):
        launched.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(launcher.subprocess, "run", run)
    monkeypatch.chdir(tmp_path)
    assert launcher.main(_arguments(ct, labels)) == (0 if accepted else 1)
    assert len(launched) == int(accepted)
    if not accepted:
        assert "0..255" in capsys.readouterr().err
    np.testing.assert_array_equal(zarr.open(str(labels), mode="r")[:], before_values)
    assert {
        str(path.relative_to(tmp_path)): path.read_bytes()
        for path in tmp_path.rglob("*")
        if path.is_file()
    } == before


@pytest.mark.parametrize("axis", [0, 1, 2])
def test_label_range_checks_every_axis_with_bounded_reads(tmp_path, monkeypatch, axis):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    shape = [64, 64, 64]
    shape[axis] = 66
    ct, labels = _volumes(tmp_path, shape=tuple(shape), label_dtype="u2")
    array = zarr.open_array(
        str(labels), mode="w", shape=tuple(shape), chunks=tuple(shape), dtype="u2"
    )
    array[-1, -1, -1] = 300
    before = zarr.open(str(labels), mode="r")[:]
    reads = []
    original = FastLocalVolume.get_chunk

    def read(self, z, y, x, depth, height, width):
        reads.append(((z, y, x), (depth, height, width)))
        assert max(depth, height, width) <= 64
        return original(self, z, y, x, depth, height, width)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", read)
    with pytest.raises(ValueError, match="0..255"):
        launcher._inputs(ct, labels, tmp_path / "out", 8)
    assert any(origin[axis] == 64 for origin, _ in reads)
    np.testing.assert_array_equal(zarr.open(str(labels), mode="r")[:], before)


def test_only_a_plain_launch_checks_the_arrays_in_its_preflight(tmp_path, monkeypatch):
    """A recorded launch leaves the grid and label checks to receipt creation, after its sources are hashed, so
    its preflight opens neither array. A plain launch checks them, the patch against every axis included."""
    from volume_cartographer_wrapper import volume

    ct, labels = _volumes(tmp_path, label_dtype="u2")
    zarr.open(str(labels), mode="r+")[0, 0, 0] = 300
    original, opened = volume.FastLocalVolume, []

    def open_volume(path, **kwargs):
        opened.append(path)
        return original(path, **kwargs)

    monkeypatch.setattr(volume, "FastLocalVolume", open_volume)
    output = tmp_path / "out"
    selected = launcher._inputs(ct, labels, output, 8, record_session=True)
    assert selected == (ct.resolve(), labels.resolve())
    assert not opened
    with pytest.raises(ValueError, match="0..255"):
        launcher._inputs(ct, labels, output, 8)
    zarr.open(str(labels), mode="r+")[0, 0, 0] = 1
    with pytest.raises(ValueError, match="patch_size must fit every CT axis"):
        launcher._inputs(ct, labels, output, 9)
    assert opened


@pytest.mark.parametrize(
    ("role", "owner"), [("ct", "CT array"), ("labels", "label array")]
)
def test_an_output_inside_a_linked_level_zero_is_refused(tmp_path, role, owner):
    """An OME store's level 0 may be a link out of the store. The launcher checks the output against the
    selected array as well as its source, so a dataset cannot be written inside the linked level."""
    ct, labels = _volumes(tmp_path)
    level = tmp_path / "elsewhere" / "level0"
    zarr.open(str(level), mode="w", shape=(8, 16, 16), dtype="u1")
    store = ct if role == "ct" else labels
    for path in store.iterdir():
        path.unlink()
    zarr.open_group(str(store), mode="w")
    (store / "0").symlink_to(level, target_is_directory=True)
    with pytest.raises(ValueError, match=f"proofreader dataset .* overlaps {owner}"):
        launcher._inputs(ct, labels, level / "session", 8)


# --- review of #728: regular launches check coverage for an out-of-range fill ---


@pytest.mark.parametrize("fill", [255, 256])
def test_regular_coverage_counts_255_as_a_label_fill(tmp_path, fill):
    """255 is a valid uint8 label, so missing chunks may use it; 256 needs every chunk."""
    ct, labels = _volumes(tmp_path)
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype="u2",
        fill_value=fill,
    )
    array[:4] = 7
    assert not (labels / "1.0.0").exists()
    output = tmp_path / "out"
    if fill == 255:
        assert launcher._inputs(ct, labels, output, 8) == (
            ct.resolve(),
            labels.resolve(),
        )
        return
    with pytest.raises(ValueError) as refused:
        launcher._inputs(ct, labels, output, 8)
    assert str(refused.value) == (
        "proofreader labels must be in 0..255; "
        f"missing chunk 1.0.0 uses fill_value=256: {labels.resolve()}"
    )


# --- review of #732: a regular scan with a valid fill reads only stored chunk files ---


def _sparse_labels(labels, separator):
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype="u2",
        fill_value=0,
        dimension_separator=separator,
    )
    array[:4] = 1
    return [(0, y, x, 4, 8, 8) for y in (0, 8) for x in (0, 8)]


def _track_reads(monkeypatch):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    get_chunk = FastLocalVolume.get_chunk
    reads = []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    return reads


@pytest.mark.parametrize("separator", [".", "/"])
def test_a_directory_at_a_chunk_key_is_not_read(tmp_path, monkeypatch, separator):
    """Zarr reads a directory at a chunk key as the fill, so reading it would only cost time."""
    ct, labels = _volumes(tmp_path)
    stored = _sparse_labels(labels, separator)
    (labels / separator.join(("1", "0", "0"))).mkdir(parents=True)
    reads = _track_reads(monkeypatch)
    launcher._inputs(ct, labels, tmp_path / "out", 8)
    assert sorted(reads) == stored


def test_a_denied_listing_reads_only_the_stored_chunks(tmp_path, monkeypatch):
    ct, labels = _volumes(tmp_path)
    stored = _sparse_labels(labels, ".")
    scandir = os.scandir
    blocked = []

    def restrict_listing(path):
        if Path(path) == labels.resolve():
            blocked.append(path)
            raise PermissionError("directory listing denied")
        return scandir(path)

    with monkeypatch.context() as patch:
        reads = _track_reads(patch)
        patch.setattr(os, "scandir", restrict_listing)
        launcher._inputs(ct, labels, tmp_path / "out", 8)
    assert len(blocked) == 1
    # The fallback probes the expected keys in grid order and reads the four that exist.
    assert reads == stored


# --- review of #742: preflight resources are reported only on request ---
def test_a_launch_without_profile_resources_writes_nothing_to_stderr(
    tmp_path, monkeypatch, capsys
):
    root = tmp_path / "root"
    proofreader = root / "villa/segmentation/vc_proofreader/main.py"
    proofreader.parent.mkdir(parents=True)
    proofreader.touch()
    monkeypatch.setattr(launcher, "ROOT", root)
    ct, labels = _volumes(tmp_path)
    argv = [*_arguments(ct, labels), "--out-dir", str(tmp_path / "session")]

    def launch(command, **kwargs):
        assert command[1] == str(proofreader)
        assert not capsys.readouterr().err
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(launcher.subprocess, "run", launch)
    assert launcher.main(argv) == 0
    assert not capsys.readouterr().err


# --- review of #744: a recorded launch names its receipt before the GUI starts ---
def test_a_recorded_launch_names_its_receipt_before_the_child_starts(
    tmp_path, monkeypatch, capsys
):
    root = tmp_path / "root"
    proofreader = root / "villa/segmentation/vc_proofreader/main.py"
    proofreader.parent.mkdir(parents=True)
    proofreader.write_text("a stand-in for the pinned source")
    monkeypatch.setattr(launcher, "ROOT", root)
    ct, labels = _volumes(tmp_path)
    output = (tmp_path / "session").resolve()
    argv = [*_arguments(ct, labels), "--out-dir", str(output), "--record-session"]

    def launch(command, **kwargs):
        lines = capsys.readouterr().out.splitlines()
        receipt = output / "autoresearch_session.json"
        assert receipt.is_file()
        assert lines[0] == f"Initial input record: {receipt}"
        assert lines[1] == f"Launching VC Proofreader; approved patches go to {output}"
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(launcher.subprocess, "run", launch)
    assert launcher.main(argv) == 0


# --- review of #747: without the flag, a regular launch has no decoded chunk cap ---
def test_regular_preflight_has_no_default_decoded_label_chunk_cap(
    tmp_path, monkeypatch, capsys
):
    shape = (8, 16, 16)
    ct, labels = _volumes(tmp_path, shape=shape)
    # A 128 MiB declared chunk, over the recorded default of 64 MiB. No chunk
    # is stored and the fill is in range, so the regular scan decodes nothing.
    zarr.open_array(
        str(labels), mode="w", shape=shape, chunks=(64, 1024, 1024), dtype="u2"
    )
    monkeypatch.setattr(
        launcher.subprocess, "run", lambda *a, **k: pytest.fail("GUI launched")
    )
    output = tmp_path / "session"
    argv = [*_arguments(ct, labels), "--out-dir", str(output), "--preflight-only"]

    assert launcher.main(argv) == 0
    assert capsys.readouterr().out == "Proofreader preflight passed.\n"
    assert launcher.main([*argv, "--max-file-bytes", str(64 * 1024**2)]) == 1
    error = capsys.readouterr().err
    assert "decoded label chunk exceeds max_file_bytes=67108864" in error
    assert not output.exists()
