"""Read a stack of layers with Reader V5 (DomRusso2/reader-v5 6b9b3d21, code MIT; weights CC BY-NC 4.0), as released.

    read_v5.py CODE WEIGHTS LAYERS.npy OUT.npy [--reverse]

CODE is the folder that holds the package `reader_v5`. Its own `read_slab` does the reading with the settings of its
published benchmark: one pass, overlap 0.5, the 21 layers around the middle one. Both the code and the weights are
checked against the hashes they had when they were read through and downloaded. Writes the ink map, 0 to 1.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

SHA = {
    "weights": "f0b95b10be83ffdfc92005646b268266768b5b466205a4969b3ea9554d8ef826",
    "infer.py": "72258a3815413a64ed65c8b4338a7c269e59a0bcb187971f8eced5b5282ef788",
    "network.py": "39b367656b8b8e4777d8e0c30c6ffa13bb7e383379aba7e6808de920a2c05a42",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while part := f.read(1 << 20):
            h.update(part)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    for name in ("code", "weights", "layers", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--reverse", action="store_true", help="turn the layers round first")  # fmt: skip
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists")
        return 2
    files = {"weights": args.weights, **{n: args.code / "reader_v5" / n for n in ("infer.py", "network.py")}}  # fmt: skip
    for name, path in files.items():
        if sha256(path) != SHA[name]:
            raise SystemExit(f"{path} is not the file that was checked")
    sys.path.insert(0, str(args.code))
    from reader_v5 import find_direction, load_reader, read_slab

    model, layers = load_reader(args.weights, "cuda"), np.load(args.layers, mmap_mode="r")  # fmt: skip
    layers = np.ascontiguousarray(layers[::-1] if args.reverse else layers)
    turned, forward, reverse = find_direction(model, layers)
    ink, offset = read_slab(model, layers)
    part = args.out.with_suffix(".part.npy")
    np.save(part, ink.astype(np.float32))
    part.rename(args.out)
    there = layers[layers.shape[0] // 2] > 0
    print(json.dumps({"layers": args.layers.name, "reverse": args.reverse, "canvas": ink.shape,
                      "its_own_layer_order": {"would_turn": bool(turned), "forward": round(forward, 3), "reverse": round(reverse, 3)},
                      "focus_offset_layers": {"median": round(float(np.median(offset[there])), 3), "p5_p95": np.round(np.percentile(offset[there], [5, 95]), 3).tolist()}}))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
