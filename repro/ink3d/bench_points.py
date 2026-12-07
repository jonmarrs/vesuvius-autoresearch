"""Finding 143: every CT point villa #2877's PHerc0841 benchmark reads on its 9.366 um scan, for the chunk plan.

    bench_points.py BENCHMARK_PY CACHE_DIR OUT.npy

Loads the benchmark module from its file (pinned in env.sh), takes its default tiles and strict points exactly as its
main() does, and writes each scored point shifted by each of its 9.366 um offsets along the mesh normal, as an
(N, 3) z, y, x array. Run with villa_py (env.sh).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np


def load(path: Path):
    spec = importlib.util.spec_from_file_location("ink3d_surface_benchmark", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


def main(argv: list[str]) -> int:
    bench_py, cache_dir, out = Path(argv[0]), Path(argv[1]), Path(argv[2])
    b = load(bench_py)
    scan = "9.366um"
    chunks = []
    for segment in b.SEGMENTS:
        pts = b.segment_points(segment, cache_dir)
        points = pts.strict & b.tile_mask(
            pts.strict.shape, [tuple(t) for t in b.DEFAULT_TILES.get(segment, [])]
        )
        xyz = pts.xyz[scan]
        normal = b.normals(xyz)
        points &= np.isfinite(normal).all(-1)
        for offset in b.OFFSETS[scan]:
            shifted = xyz[points] + offset * normal[points]
            chunks.append(shifted[:, ::-1])
        print(segment, int(points.sum()), "points")
    zyx = np.concatenate(chunks).astype(np.float32)
    np.save(out, zyx)
    print(len(zyx), "point-offsets", zyx.min(0).round(), zyx.max(0).round())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
