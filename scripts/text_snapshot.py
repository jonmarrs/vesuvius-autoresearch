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
    capture_changed_bytes,
    stream_matches_bytes,
)

_UTF8_BLOCK_BYTES = 64 * 1024


def _validate_utf8(data):
    # A BOM is valid UTF-8. Only text() needs to strip it from the result.
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        for offset in range(0, len(data), _UTF8_BLOCK_BYTES):
            decoder.decode(data[offset : offset + _UTF8_BLOCK_BYTES])
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        # Preserve the full-input error and byte positions for invalid input.
        data.decode("utf-8-sig")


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
        changed = capture_changed_bytes(self.path, self.limit, self.data)
        _validate_utf8(self.data if changed is None else changed)
        if changed is not None:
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
