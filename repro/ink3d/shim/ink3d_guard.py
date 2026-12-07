"""Make stos's local raw-zarr reader refuse a chunk that was never fetched.

stos's ``RawZarrVolume`` reads a missing chunk file as zeros, which is right for a full copy and silently wrong for
the sparse local copies this study uses. ``fetch`` (chunks.py) writes every planned chunk, an all-zero file where the
bucket holds none, so here a missing file means a read outside the plan: it raises instead. Imported by the
``vesuvius`` pointer package, so it holds in DataLoader workers too.
"""

from __future__ import annotations

import importlib.abc
import importlib.util
import sys

TARGET = "vesuvius.ink_detection.stos.data"


def _patch(module) -> None:
    cls = module.RawZarrVolume
    if getattr(cls, "_ink3d_guarded", False):
        return
    original = cls._chunk_path

    def checked(self, cz, cy, cx):
        path = original(self, cz, cy, cx)
        if not path.is_file():
            raise RuntimeError(
                f"chunk {path} is outside the fetched plan (finding 143's guard)"
            )
        return path

    cls._chunk_path = checked
    cls._ink3d_guarded = True


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name != TARGET:
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(name)
        finally:
            sys.meta_path.insert(0, self)
        if spec is None or spec.loader is None:
            return spec
        loader = spec.loader
        exec_module = loader.exec_module

        def exec_and_patch(module):
            exec_module(module)
            _patch(module)

        loader.exec_module = exec_and_patch
        return spec


if not any(isinstance(f, _Finder) for f in sys.meta_path):
    sys.meta_path.insert(0, _Finder())
