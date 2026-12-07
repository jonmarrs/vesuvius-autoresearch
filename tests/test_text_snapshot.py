"""Bounded source captures keep their bytes and reject unsafe file replacements."""

import hashlib
import os
import stat
import subprocess
import sys
import tracemalloc
from io import BytesIO
from pathlib import Path

import pytest

from scripts.text_snapshot import Snapshot, capture_bytes
from vesuvius_autoresearch.core import file_capture
from vesuvius_autoresearch.core.file_capture import capture_sha256, capture_stream

ROOT = Path(__file__).resolve().parents[1]


def capture_stream_to_completion(path, limit):
    with capture_stream(path, limit):
        pass


@pytest.mark.parametrize(
    ("scratch_size", "expected_sizes"),
    [(None, [11, 8, 5, 2]), (5, [5, 5, 5, 2]), (40, [11, 8, 5, 2])],
)
def test_streaming_capture_reuses_its_buffer_for_bounded_short_reads(
    scratch_size, expected_sizes
):
    buffers, sizes = [], []
    scratch = None if scratch_size is None else bytearray(scratch_size)

    class ShortReads(BytesIO):
        def readinto(self, target):
            buffers.append(target.obj)
            sizes.append(len(target))
            return super().readinto(target[:3])

    with ShortReads(b"abcdefghijklmnopq") as stream:
        payload = b"".join(
            bytes(block) for block in file_capture._read_blocks(stream, 11, scratch=scratch)
        )
        assert stream.tell() == 11
    assert payload == b"abcdefghijk"
    assert sizes == expected_sizes
    assert all(buffer is buffers[0] for buffer in buffers)
    if scratch is not None:
        assert buffers[0] is scratch


def test_in_memory_snapshot_bounds_allocations(tmp_path):
    path = tmp_path / "encoded.bin"
    raw = b"a" * ((8 << 20) - 17) + b"z" * 17
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()

    tracemalloc.start()
    try:
        with capture_stream(path, len(raw)) as (resolved, snapshot, captured, size):
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            assert isinstance(snapshot, BytesIO)
            assert snapshot.tell() == 0
            assert snapshot.read() == raw
    finally:
        tracemalloc.stop()

    assert (resolved, captured, size) == (path.resolve(), digest, len(raw))
    assert snapshot.closed
    assert peak < len(raw) + (1 << 19)


@pytest.mark.parametrize("limit", [-2, 0, True, 1.5, "128"])
def test_invalid_limits_are_refused_before_any_path_access(
    tmp_path, monkeypatch, limit
):
    monkeypatch.setattr(
        Path, "resolve", lambda *a, **k: pytest.fail("validate the limit before I/O")
    )
    with pytest.raises(ValueError, match="positive integer"):
        Snapshot.read(tmp_path / "source.txt", limit)


def test_capture_preserves_raw_utf8_bom_bytes_and_existing_verification(tmp_path):
    path = tmp_path / "source.txt"
    raw = b"\xef\xbb\xbf" + "κ".encode()
    path.write_bytes(raw)
    source = Snapshot.read(path, len(raw))
    assert source.text() == "κ"
    assert source.provenance() == {
        "path": str(path.resolve()),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    with pytest.raises(ValueError, match="exceeds"):
        Snapshot.read(path, len(raw) - 1)
    source.copy_into(tmp_path / "copy", path.name)
    assert (tmp_path / "copy/sources/source.txt").read_bytes() == raw
    source.verify()
    path.write_bytes(b"\xef\xbb\xbf" + "ω".encode())
    with pytest.raises(ValueError, match="changed"):
        source.verify()


def test_snapshot_copy_bounds_readback_allocations(tmp_path):
    path = tmp_path / "source.txt"
    raw = b"a" * (8 << 20) + b"z" * 17
    path.write_bytes(raw)
    source = Snapshot.read(path, len(raw))

    tracemalloc.start()
    try:
        index = source.copy_into(tmp_path / "bundle", path.name)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert (tmp_path / "bundle/sources/source.txt").read_bytes() == raw
    assert index == {
        "sources/source.txt": {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
    }
    assert peak < (3 << 19), f"copy verification allocated {peak:,} bytes at peak"


@pytest.mark.parametrize("replacement", [b"sourc", b"sourcf", b"source!"])
def test_snapshot_copy_rejects_changed_readback(tmp_path, monkeypatch, replacement):
    path = tmp_path / "source.txt"
    path.write_bytes(b"source")
    source = Snapshot.read(path, 16)
    write_bytes = Path.write_bytes

    def write_corrupt_copy(destination, data):
        assert data == source.data
        return write_bytes(destination, replacement)

    monkeypatch.setattr(Path, "write_bytes", write_corrupt_copy)
    with pytest.raises(ValueError, match="source snapshot copy verification failed"):
        source.copy_into(tmp_path / "bundle", path.name)


def test_snapshot_recheck_bounds_allocations(tmp_path):
    path = tmp_path / "source.txt"
    raw = b"a" * (8 << 20) + b"z" * 17
    path.write_bytes(raw)
    source = Snapshot.read(path, len(raw))

    tracemalloc.start()
    try:
        source.verify()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < (3 << 19), f"source recheck allocated {peak:,} bytes at peak"


@pytest.mark.parametrize("extra_bytes", [b"", b"!"])
def test_snapshot_recheck_bounds_allocations_for_valid_changes(tmp_path, extra_bytes):
    path = tmp_path / "source.txt"
    raw = b"a" * ((8 << 20) - 1) + "🗞".encode()
    path.write_bytes(raw)
    source = Snapshot.read(path, len(raw) + len(extra_bytes))
    path.write_bytes(b"b" + raw[1:] + extra_bytes)

    tracemalloc.start()
    try:
        with pytest.raises(ValueError, match="input changed before publication"):
            source.verify()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < (3 << 20), f"changed-source recheck allocated {peak:,} bytes at peak"


@pytest.mark.parametrize("replacement", [b"sourc", b"sourcf", b"source!"])
def test_snapshot_recheck_rejects_changed_sources(tmp_path, replacement):
    path = tmp_path / "source.txt"
    path.write_bytes(b"source")
    source = Snapshot.read(path, 16)
    path.write_bytes(replacement)
    with pytest.raises(ValueError, match="input changed before publication"):
        source.verify()


def test_snapshot_recheck_preserves_utf8_diagnostic(tmp_path):
    path = tmp_path / "source.txt"
    raw = b"\xef\xbb\xbf" + b"a" * (1 << 16)
    path.write_bytes(raw)
    source = Snapshot.read(path, len(raw))
    malformed = raw[:-1] + b"\xff"
    path.write_bytes(malformed)

    with pytest.raises(UnicodeDecodeError) as expected:
        malformed.decode("utf-8-sig")
    with pytest.raises(UnicodeDecodeError) as caught:
        source.verify()
    assert caught.value.args == expected.value.args


@pytest.mark.parametrize("replacement", [b"source", b"\xffource"])
def test_snapshot_recheck_prioritizes_descriptor_changes(
    tmp_path, monkeypatch, replacement
):
    path = tmp_path / "source.txt"
    path.write_bytes(b"source")
    source = Snapshot.read(path, 16)
    path.write_bytes(replacement)
    fstat = os.fstat

    def inspect(descriptor):
        info = fstat(descriptor)
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
        return info

    monkeypatch.setattr(os, "fstat", inspect)
    with pytest.raises(ValueError, match="changed while capturing"):
        source.verify()


def test_text_snapshot_validates_large_utf8_without_full_decode(tmp_path):
    path = tmp_path / "source.txt"
    # A four-byte character straddles the 2 MiB boundary.
    raw = b"\xef\xbb\xbf" + b"a" * ((2 << 20) - 4) + "🗞".encode()
    path.write_bytes(raw)

    tracemalloc.start()
    try:
        source = Snapshot.read(path, len(raw))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert source.data == raw
    assert peak < len(raw) + (1 << 20), f"capture allocated {peak:,} bytes at peak"


@pytest.mark.parametrize(
    "raw",
    [
        b"\xef",
        b"\xef\xbb",
        b"a" * ((1 << 16) - 1) + b"\xf0!",
        b"\xef\xbb\xbf" + b"a" * (1 << 16) + b"\xe2\x82",
    ],
)
def test_text_snapshot_preserves_utf8_errors(tmp_path, raw):
    path = tmp_path / "source.txt"
    path.write_bytes(raw)
    with pytest.raises(UnicodeDecodeError) as expected:
        raw.decode("utf-8-sig")
    with pytest.raises(UnicodeDecodeError) as captured:
        Snapshot.read(path, len(raw))
    assert captured.value.args == expected.value.args


def test_growth_after_descriptor_size_check_cannot_exceed_the_capture_limit(
    tmp_path, monkeypatch
):
    path = tmp_path / "source.txt"
    path.write_bytes(b"small")
    fstat = os.fstat
    changed = []

    def inspect(descriptor):
        info = fstat(descriptor)
        path.write_bytes(b"larger than the original file")
        changed.append(True)
        return info

    monkeypatch.setattr(os, "fstat", inspect)
    with pytest.raises(ValueError, match="exceeds"):
        Snapshot.read(path, 5)
    assert changed == [True]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="POSIX FIFO")
def test_a_fifo_replacing_a_regular_source_cannot_block_capture(tmp_path):
    path = tmp_path / "source.txt"
    path.write_text("source")
    code = """
import os, sys
from pathlib import Path
from scripts.text_snapshot import Snapshot

path = Path(sys.argv[1])
original = Path.is_file
swapped = []

def is_file(self):
    regular = original(self)
    if self == path and regular:
        self.unlink()
        os.mkfifo(self)
        swapped.append(True)
    return regular

Path.is_file = is_file
try:
    Snapshot.read(path, 64)
except ValueError as exc:
    assert "regular file" in str(exc), exc
else:
    raise AssertionError("a FIFO was read as a text source")
assert swapped == [True]
"""
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    assert stat.S_ISFIFO(path.stat().st_mode)


def test_the_descriptor_size_is_checked_before_any_bytes_are_read(
    tmp_path, monkeypatch
):
    """The descriptor's size refuses an oversized file before reading. Here `fstat` reports one byte over the limit
    while the file's bytes would fit, so only that size check can refuse it; the read-length check cannot."""
    path = tmp_path / "source.txt"
    path.write_bytes(b"small")
    fstat = os.fstat

    def oversized(descriptor):
        info = list(fstat(descriptor))
        info[stat.ST_SIZE] = 6
        return os.stat_result(info)

    monkeypatch.setattr(os, "fstat", oversized)
    with pytest.raises(ValueError, match="exceeds 5 bytes"):
        Snapshot.read(path, 5)


def test_binary_capture_does_not_require_utf8(tmp_path):
    path = tmp_path / "weights.pt"
    path.write_bytes(b"\x00\xff\xfe")
    assert capture_bytes(path, 2**32) == (path.resolve(), b"\x00\xff\xfe")
    with pytest.raises(UnicodeDecodeError):
        Snapshot.read(path, 2**32)


@pytest.mark.parametrize("replacement", [b"longer file", b"x", b"other"])
@pytest.mark.parametrize(
    "capture", [capture_bytes, capture_sha256, capture_stream_to_completion]
)
def test_changed_descriptor_is_rejected_even_below_the_budget(
    tmp_path, monkeypatch, replacement, capture
):
    path = tmp_path / "source.txt"
    path.write_bytes(b"small")
    fstat = os.fstat
    inspections = []

    def inspect(descriptor):
        info = fstat(descriptor)
        if not inspections:
            path.write_bytes(replacement)
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
        inspections.append(info)
        return info

    monkeypatch.setattr(os, "fstat", inspect)
    with pytest.raises(ValueError, match="changed while capturing"):
        capture(path, 128)
    assert len(inspections) == 2


@pytest.mark.parametrize(
    "capture", [capture_bytes, capture_sha256, capture_stream_to_completion]
)
def test_a_descriptor_that_under_reports_its_size_is_not_captured_truncated(
    tmp_path, monkeypatch, capture
):
    # Both inspections agree on a size smaller than the file. Only the captured
    # length can show the difference; otherwise a truncated read would be kept.
    path = tmp_path / "weights.pt"
    path.write_bytes(b"0123456789")
    fstat = os.fstat

    def under_reported(descriptor):
        info = list(fstat(descriptor))
        info[stat.ST_SIZE] = 4
        return os.stat_result(info)

    monkeypatch.setattr(os, "fstat", under_reported)
    with pytest.raises(ValueError, match="changed while capturing"):
        capture(path, 128)


def test_a_capture_names_the_file_a_link_resolves_to(tmp_path):
    target = tmp_path / "weights.pt"
    target.write_bytes(b"\x01\x02")
    link = tmp_path / "link.pt"
    link.symlink_to(target)
    assert capture_bytes(link, 16) == (target.resolve(), b"\x01\x02")


@pytest.mark.parametrize(
    "capture", [capture_bytes, capture_sha256, capture_stream_to_completion]
)
def test_a_file_growing_while_captured_is_read_one_byte_past_its_size(
    tmp_path, monkeypatch, capture
):
    # Five bytes when inspected and twenty when read. The read stops at six,
    # under the eight-byte budget, so the file is reported as changed rather
    # than read on to the end and reported as oversized.
    path = tmp_path / "source.txt"
    path.write_bytes(b"small")
    fstat = os.fstat
    inspections = []

    def grow(descriptor):
        info = fstat(descriptor)
        if not inspections:
            path.write_bytes(b"x" * 20)
        inspections.append(info)
        return info

    monkeypatch.setattr(os, "fstat", grow)
    with pytest.raises(ValueError, match="changed while capturing"):
        capture(path, 8)


@pytest.mark.parametrize(
    "capture", [capture_bytes, capture_sha256, capture_stream_to_completion]
)
def test_a_same_size_rewrite_with_its_mtime_restored_is_still_seen(
    tmp_path, monkeypatch, capture
):
    # Copy tools that keep timestamps leave only the change time to show it.
    import time

    path = tmp_path / "source.txt"
    path.write_bytes(b"small")
    time.sleep(0.05)  # past a coarse filesystem timestamp tick
    fstat = os.fstat
    inspections = []

    def rewrite(descriptor):
        info = fstat(descriptor)
        if not inspections:
            path.write_bytes(b"other")
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        inspections.append(info)
        return info

    monkeypatch.setattr(os, "fstat", rewrite)
    with pytest.raises(ValueError, match="changed while capturing"):
        capture(path, 128)
    first, second = inspections
    assert (first.st_size, first.st_mtime_ns) == (second.st_size, second.st_mtime_ns)
    assert first.st_ctime_ns != second.st_ctime_ns
