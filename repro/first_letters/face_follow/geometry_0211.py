"""Finding 157, described: how much of PHerc. 211's winning surface each surface lies on.

    geometry_0211.py OUT.json --winner-mesh TIFXYZ --z BEGIN END --surface NAME PATH ...

Finding 156's measure (compare_0358.py) at every node of the winner's surface inside the band. PATH is a tifxyz folder or
a surface of face_follow.py. It decides nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_0358 as f156  # noqa: E402


def winner_nodes(mesh: Path, z: tuple[float, float]) -> dict:
    xyz, valid = f156.analysis.load_tifxyz(mesh)
    normal, has = f156.analysis.grid_normals(xyz, valid)
    use = valid & has & (xyz[..., 2] >= z[0]) & (xyz[..., 2] < z[1])
    return {"xyz": xyz[use], "normal": normal[use], "grid": use}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--winner-mesh", type=Path, required=True)
    ap.add_argument("--z", type=float, nargs=2, required=True)
    ap.add_argument("--surface", nargs=2, action="append", required=True, metavar=("NAME", "PATH"))  # fmt: skip
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: it is not written over", file=sys.stderr)
        return 2
    nodes = winner_nodes(args.winner_mesh, tuple(args.z))
    surfaces = {}
    for name, path in args.surface:
        d = f156.off(nodes, *f156.read_surface(Path(path)))
        surfaces[name] = f156.shares(nodes, d)
    result = {"nodes": len(nodes["xyz"]), "surfaces": surfaces}
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
