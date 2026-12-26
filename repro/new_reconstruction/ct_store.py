"""Read blocks of villa's open CT volumes over HTTP: raw Zarr v2 (the scans as first published) and Zarr v3 shards of
`vc-delta3d` chunks (the reconstructions of December 2026, and the first ones packed again).

With `keep`, every chunk read is kept under the cache folder, one file per chunk, so that a run can be repeated without
the network; a chunk the store does not hold is all zero (the volumes are masked), and is kept as an empty file. Without
it, only the last `HELD` bytes of decoded chunks are held, in memory: a whole surface's chunks do not fit the disk.
"""

from __future__ import annotations

import http.client
import json
import threading
import time
import urllib.parse
from collections import OrderedDict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

OPEN_DATA = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
EMPTY = (1 << 64) - 1  # a shard index entry for a chunk that was not written
TRIES = 5
HELD = (
    2_000_000_000  # bytes of decoded chunks held in memory when nothing is kept on disk
)


_connections = threading.local()


def fetch(url: str, span: str | None = None, timeout: float = 120) -> bytes | None:
    """The body, or None where the store has no such object. Each thread keeps its connection open."""
    where = urllib.parse.urlsplit(url)
    for attempt in range(TRIES):
        link = getattr(_connections, "links", {}).get(where.netloc)
        try:
            if link is None:
                link = http.client.HTTPSConnection(where.netloc, timeout=timeout)
                _connections.links = {where.netloc: link}
            link.request("GET", where.path, headers={"Range": f"bytes={span}"} if span else {})  # fmt: skip
            reply = link.getresponse()
            body = reply.read()  # raises IncompleteRead on a short body
            if reply.status in (200, 206):
                return body
            if reply.status == 404:
                return None
            raise OSError(f"HTTP {reply.status} for {url}")
        except (OSError, http.client.HTTPException):
            _connections.links = {}
            if link is not None:
                link.close()
            if attempt == TRIES - 1:
                raise
        time.sleep(2**attempt)
    raise AssertionError("not reached")


class Volume:
    """One level of a uint8 volume; `block` returns any box of it, zero outside the array."""

    def __init__(self, url: str, level: int, cache: Path, workers: int = 16, keep: bool = True) -> None:  # fmt: skip
        self.url, self.cache = f"{url.rstrip('/')}/{level}", cache
        self.keep = keep
        self._pool = ThreadPoolExecutor(workers)
        self._held: OrderedDict[tuple[int, int, int], np.ndarray | None] = OrderedDict()
        cache.mkdir(parents=True, exist_ok=True)
        self._index: dict[tuple[int, int, int], np.ndarray | None] = {}
        self._lock = threading.Lock()
        meta = self._meta("zarr.json")
        self.sharded = meta is not None
        if meta is None:
            meta = self._meta(".zarray")
            if meta is None:
                raise SystemExit(f"no array at {self.url}")
            if (meta["dtype"], meta["compressor"], meta["filters"], meta["order"]) != ("|u1", None, None, "C"):  # fmt: skip
                raise SystemExit(f"not a raw uint8 array: {meta}")
            self.chunk = _cube(meta["chunks"])
        else:
            codec = meta["codecs"][0]
            inner = [c["name"] for c in codec["configuration"]["codecs"]]
            quant = codec["configuration"]["codecs"][-1].get("configuration", {}).get("quant")  # fmt: skip
            if (codec["name"], inner, quant, meta["data_type"]) != ("sharding_indexed", ["bytes", "vc-delta3d"], 1, "uint8"):  # fmt: skip
                raise SystemExit(f"not lossless vc-delta3d shards of uint8: {codec}")
            self.chunk = _cube(codec["configuration"]["chunk_shape"])
            self.shard = _cube(meta["chunk_grid"]["configuration"]["chunk_shape"])
        if meta["fill_value"] != 0:
            raise SystemExit(f"fill value {meta['fill_value']}")
        self.shape: tuple[int, int, int] = tuple(meta["shape"])

    def _meta(self, name: str) -> dict | None:
        kept = self.cache / name.lstrip(".")
        if kept.exists():
            loaded: dict = json.loads(kept.read_text())
            return loaded
        body = fetch(f"{self.url}/{name}")
        if body is None:
            return None
        kept.write_bytes(body)
        fresh: dict = json.loads(body)
        return fresh

    def _shard_index(self, key: tuple[int, int, int]) -> np.ndarray | None:
        with self._lock:
            if key in self._index:
                return self._index[key]
        n = self.shard // self.chunk
        size = n**3 * 16 + 4
        body = fetch(f"{self.url}/c/{key[0]}/{key[1]}/{key[2]}", f"-{size}")
        index = None
        if body is not None:
            import google_crc32c

            if len(body) != size or google_crc32c.value(body[:-4]) != int.from_bytes(body[-4:], "little"):  # fmt: skip
                raise OSError(f"bad shard index {key} at {self.url}")
            index = np.frombuffer(body[:-4], "<u8").reshape(n, n, n, 2)
        with self._lock:
            self._index[key] = index
        return index

    def _raw(self, c: tuple[int, int, int]) -> bytes:
        """The stored bytes of one chunk; b"" if the store holds none."""
        kept = self.cache / f"{c[0]}_{c[1]}_{c[2]}"
        if self.keep and kept.exists():
            return kept.read_bytes()
        if self.sharded:
            n = self.shard // self.chunk
            index = self._shard_index((c[0] // n, c[1] // n, c[2] // n))
            body: bytes | None = b""
            if index is not None:
                start, size = (int(v) for v in index[c[0] % n, c[1] % n, c[2] % n])
                if start != EMPTY:
                    key = f"{c[0] // n}/{c[1] // n}/{c[2] // n}"
                    body = fetch(f"{self.url}/c/{key}", f"{start}-{start + size - 1}")
                    if body is None or len(body) != size:
                        raise OSError(f"chunk {c} at {self.url}: a short read")
        else:
            body = fetch(f"{self.url}/{c[0]}/{c[1]}/{c[2]}")
        if not self.keep:
            return body or b""
        part = kept.with_name(f"{kept.name}.{threading.get_ident()}.part")
        part.write_bytes(body or b"")
        part.replace(kept)
        return body or b""

    def read_chunk(self, c: tuple[int, int, int]) -> np.ndarray | None:
        """One decoded chunk, or None if it is all fill."""
        if self.keep:
            return self._decoded(c)
        with self._lock:
            if c in self._held:
                self._held.move_to_end(c)
                return self._held[c]
        data = self._decoded(c)
        with self._lock:
            self._held[c] = data
            while len(self._held) * self.chunk**3 > HELD:
                self._held.popitem(last=False)
        return data

    def _decoded(self, c: tuple[int, int, int]) -> np.ndarray | None:
        raw = self._raw(c)
        if not raw:
            return None
        if self.sharded:
            import vc_delta3d

            raw = vc_delta3d.decompress(raw, self.chunk**3)
        return np.frombuffer(raw, np.uint8).reshape((self.chunk,) * 3)

    def read_chunks(self, chunks: Iterable[tuple[int, int, int]]) -> dict[tuple[int, int, int], np.ndarray | None]:  # fmt: skip
        wanted = list(chunks)
        return dict(zip(wanted, self._pool.map(self.read_chunk, wanted), strict=True))

    def block(self, start: tuple[int, int, int], size: tuple[int, int, int], only: set[tuple[int, int, int]] | None = None) -> np.ndarray:  # fmt: skip
        """A box of the volume. With `only`, just those chunks are read and the rest of the box is left zero."""
        out = np.zeros(size, np.uint8)
        lo = [max(s, 0) for s in start]
        hi = [min(s + n, m) for s, n, m in zip(start, size, self.shape, strict=True)]
        if any(a >= b for a, b in zip(lo, hi, strict=True)):
            return out
        k = self.chunk
        grid = [range(a // k, (b - 1) // k + 1) for a, b in zip(lo, hi, strict=True)]
        wanted = ((i, j, m) for i in grid[0] for j in grid[1] for m in grid[2])
        for c, data in self.read_chunks(c for c in wanted if only is None or c in only).items():  # fmt: skip
            if data is None:
                continue
            a = [max(lo[d], c[d] * k) for d in range(3)]
            b = [min(hi[d], (c[d] + 1) * k) for d in range(3)]
            out[tuple(slice(a[d] - start[d], b[d] - start[d]) for d in range(3))] = data[tuple(slice(a[d] - c[d] * k, b[d] - c[d] * k) for d in range(3))]  # fmt: skip
        return out


def _cube(shape: list[int]) -> int:
    if len(shape) != 3 or len(set(shape)) != 1:
        raise SystemExit(f"chunks are not cubes: {shape}")
    return int(shape[0])
