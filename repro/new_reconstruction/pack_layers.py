"""Pack drawn layers (.npy, 31 x height x width) as the Zarr group villa's own reader takes.

pack_layers.py LAYERS.npy OUT.zarr
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from render import CHUNK, write_block, write_group


def main(argv: list[str]) -> int:
    layers, out = np.load(argv[0], mmap_mode="r"), Path(argv[1])
    if out.exists():
        print(f"{out} exists")
        return 2
    part, wrote = out.with_name(out.name + ".part"), 0
    write_group(part, layers.shape[1:])
    for row in range(0, layers.shape[1], CHUNK):
        wrote += write_block(part, row, 0, np.asarray(layers[:, row : row + CHUNK]))
    part.rename(out)
    print(json.dumps({"layers": argv[0], "chunks": wrote}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
