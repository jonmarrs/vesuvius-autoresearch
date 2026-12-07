"""Bounded captures of regular files for parsing and content identification."""

import hashlib
import os
import stat
from contextlib import ExitStack, contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryFile

MAX_VALIDATION_IMAGE_BYTES = 512 * 1024**2
CAPTURE_BLOCK_BYTES = 1 << 20
_CAPTURE_MEMORY_LIMIT = 8 * 1024**2


def _nonblocking_open(path, flags):
    return os.open(path, flags | getattr(os, "O_NONBLOCK", 0))


@contextmanager
def _open_bounded_file(path, limit):
    """Bound reads by the opened file's size plus one byte to detect growth."""
    if type(limit) is not int or limit < 1:
        raise ValueError("capture limit must be a positive integer")
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError(f"input must be a regular file: {path}")
    with open(path, "rb", opener=_nonblocking_open) as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(f"input must be a regular file: {path}")
        if before.st_size > limit:
            raise ValueError(f"input exceeds {limit} bytes: {path}")
        yield path, stream, before.st_size + 1
        size = stream.tell()
        if size > limit:
            raise ValueError(f"input exceeds {limit} bytes: {path}")
        after = os.fstat(stream.fileno())
        if size != before.st_size or (
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        ) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError(f"input changed while capturing: {path}")


def capture_bytes(path, limit):
    """Capture one regular file without reserving the entire allowed byte budget."""
    with _open_bounded_file(path, limit) as (path, stream, read_limit):
        data = stream.read(read_limit)
    return path, data


def stream_matches_bytes(stream, data: bytes) -> bool:
    """Compare a binary stream to the expected bytes through EOF."""
    for offset in range(0, len(data), CAPTURE_BLOCK_BYTES):
        expected = data[offset : offset + CAPTURE_BLOCK_BYTES]
        if stream.read(len(expected)) != expected:
            return False
    return not stream.read(1)


@contextmanager
def open_changed_file(path, limit, previous: bytes):
    """Yield a bounded read from the start on mismatch, or None on a match."""
    with _open_bounded_file(path, limit) as (_, stream, read_limit):
        if read_limit == len(previous) + 1:
            if stream_matches_bytes(stream, previous):
                yield None
                return
            stream.seek(0)
        yield stream, read_limit


def _read_blocks(stream, remaining, *, scratch: bytearray | None = None):
    """Yield borrowed views. Consume each block before advancing the iterator."""
    block_size = min(CAPTURE_BLOCK_BYTES, remaining)
    if not scratch:
        scratch = bytearray(block_size)
    buffer = memoryview(scratch)[:block_size]
    while remaining:
        size = stream.readinto(buffer[:remaining])
        if not size:
            return
        remaining -= size
        yield buffer[:size]


@contextmanager
def capture_stream(path, limit):
    """Yield the resolved path, seekable snapshot, SHA-256 and byte count."""
    digest = hashlib.sha256()
    with ExitStack() as cleanup:
        with _open_bounded_file(path, limit) as (resolved, stream, remaining):
            if remaining - 1 <= _CAPTURE_MEMORY_LIMIT:
                data = stream.read(remaining)
                size = len(data)
                digest.update(data)
                snapshot = cleanup.enter_context(BytesIO(data))
                del data
            else:
                snapshot = cleanup.enter_context(TemporaryFile())
                for block in _read_blocks(stream, remaining):
                    snapshot.write(block)
                    digest.update(block)
                    del block  # Drop the view before yielding the snapshot.
                size = snapshot.tell()
        snapshot.seek(0)
        yield resolved, snapshot, digest.hexdigest(), size


def capture_sha256_and_size(
    path, limit, *, scratch: bytearray | None = None
) -> tuple[str, int]:
    """Hash a bounded read, optionally reusing a caller-owned bytearray."""
    digest = hashlib.sha256()
    with _open_bounded_file(path, limit) as (_, stream, remaining):
        for block in _read_blocks(stream, remaining, scratch=scratch):
            digest.update(block)
        size = stream.tell()
    return digest.hexdigest(), size


def capture_sha256(path, limit) -> str:
    """Hash a bounded regular file with a fixed-size read buffer."""
    return capture_sha256_and_size(path, limit)[0]
