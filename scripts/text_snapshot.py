"""Bounded file captures and UTF-8 source snapshots for reports and planners."""

import codecs
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

# Keep this stdlib-only helper usable without an editable installation.
SOURCE_ROOT = str(Path(__file__).resolve().parents[1] / "src")
if SOURCE_ROOT not in sys.path:
    sys.path.insert(0, SOURCE_ROOT)

from vesuvius_autoresearch.core.file_capture import (
    capture_bytes,
    open_changed_file,
    stream_matches_bytes,
)

_UTF8_BLOCK_BYTES = 64 * 1024


def _is_valid_utf8(blocks):
    # A BOM is valid UTF-8. Only text() needs to strip it from the result.
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        for block in blocks:
            decoder.decode(block)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return False
    return True


def _validate_utf8(data):
    blocks = (
        data[offset : offset + _UTF8_BLOCK_BYTES]
        for offset in range(0, len(data), _UTF8_BLOCK_BYTES)
    )
    if not _is_valid_utf8(blocks):
        # Preserve the full-input error and byte positions for invalid input.
        data.decode("utf-8-sig")


def _read_utf8_blocks(stream, remaining):
    while remaining:
        block = stream.read(min(remaining, _UTF8_BLOCK_BYTES))
        if not block:
            break
        remaining -= len(block)
        yield block


@dataclass(frozen=True)
class Snapshot:
    path: Path
    data: bytes
    limit: int

    @classmethod
    def read(cls, path, limit):
        path, data = capture_bytes(path, limit)
        _validate_utf8(data)
        return cls(path, data, limit)

    def text(self):
        return self.data.decode("utf-8-sig")

    def provenance(self):
        return {
            "path": str(self.path),
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "bytes": len(self.data),
        }

    def verify(self):
        invalid = None
        with open_changed_file(self.path, self.limit, self.data) as changed:
            if changed is not None:
                stream, read_limit = changed
                if not _is_valid_utf8(_read_utf8_blocks(stream, read_limit)):
                    # Only the exact Unicode error needs a full capture.
                    stream.seek(0)
                    invalid = stream.read(read_limit)
        if changed is None:
            _validate_utf8(self.data)
            return
        if invalid is not None:
            invalid.decode("utf-8-sig")
        raise ValueError(f"input changed before publication: {self.path}")

    def copy_into(self, directory, name):
        path = directory / "sources" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.data)
        with path.open("rb") as stream:
            if not stream_matches_bytes(stream, self.data):
                raise ValueError("source snapshot copy verification failed")
        return {
            f"sources/{name}": {
                "sha256": self.provenance()["sha256"],
                "bytes": len(self.data),
            }
        }
