"""Finding 141: does a fit whose scroll axis is 15 sheets off still read the text at PHerc. 211's winner place?

Registration: docs/preregistration/2026-11-29_first_letters_axis_tolerance.md.

    shift    HAND.json OUT.json DY DX
             The published axis with every control point moved by (DY, DX) voxels; nothing else changes.
    between  PLANE_ZARR HAND.json AXIS.json OUT.json --z Z...
             Described: the sheets of the surface prediction crossed on the straight segment from the published
             axis to AXIS at each Z, on the prediction's level-2 plane (a crossing is a run of foreground after at
             least GAP background samples).
    compare  OUT.json (finding 137's compare arguments, arms right and wrong)
             Finding 137's comparison and table, under this finding's names: the shifted fit's four windings
             against finding 124's.
    summary  OUT.json LONG.json CROSS.json
             The registered verdict over both arms.

PHerc. 211's First Letters prize was awarded on 2026-11-15, so the place is a positive control and may be viewed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import wrong_hand as f137  # noqa: E402

LEVEL = 2  # the surface prediction's level the sheets are counted on (4 voxels a pixel)
GAP = 2  # background samples that must precede a counted run

ARM_VERDICTS = {
    "WRONG_HAND_READS_ALIKE": "AXIS_READS_ALIKE",
    "WRONG_HAND_READS_PARTLY": "AXIS_READS_PARTLY",
    "WRONG_HAND_DOES_NOT_READ": "AXIS_DOES_NOT_READ",
    "DOES_NOT_RUN": "DOES_NOT_RUN",
}


def shift(hand: dict, dy: float, dx: float) -> dict:
    """The published axis with every control point moved by (dy, dx) voxels."""
    out = json.loads(json.dumps(hand))
    for p in out["control_points"]:
        p["y"] = p["y"] + dy
        p["x"] = p["x"] + dx
    meta = out.setdefault("metadata", {})
    meta["finding_141_shift_yx"] = [dy, dx]
    return out


def axis_at(points: list[dict]):
    p = sorted(points, key=lambda q: q["z"])
    z = np.array([q["z"] for q in p], float)
    y = np.array([q["y"] for q in p], float)
    x = np.array([q["x"] for q in p], float)
    return lambda zz: np.array([np.interp(zz, z, y), np.interp(zz, z, x)])


def crossings(mask: np.ndarray, a: np.ndarray, b: np.ndarray, gap: int = GAP) -> int:
    """Runs of foreground on the segment a-b (pixel coordinates), each after at least `gap` background samples."""
    n = max(int(np.ceil(np.hypot(*(b - a)))) + 1, 2)
    t = np.linspace(0, 1, n)
    ys, xs = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
    ok = (ys >= 0) & (ys < mask.shape[0]) & (xs >= 0) & (xs < mask.shape[1])
    v = np.zeros(n, bool)
    v[ok] = mask[ys[ok].astype(int), xs[ok].astype(int)]
    runs, background = 0, gap
    for on in v:
        if on and background >= gap:
            runs += 1
        background = 0 if on else background + 1
    return runs


def between(plane_zarr: Path, hand: dict, axis: dict, zs: list[float]) -> dict:
    import zarr

    level = zarr.open(str(plane_zarr), mode="r")[str(LEVEL)]
    h, a = axis_at(hand["control_points"]), axis_at(axis["control_points"])
    rows = {}
    for z in zs:
        mask = np.asarray(level[int(round(z / 2**LEVEL))]) > 0
        rows[str(int(z))] = {
            "distance_voxels": round(float(np.hypot(*(a(z) - h(z)))), 1),
            "sheets": crossings(mask, h(z) / 2**LEVEL, a(z) / 2**LEVEL),
        }
    sheets = [r["sheets"] for r in rows.values()]
    return {
        "level": LEVEL,
        "gap": GAP,
        "by_z": rows,
        "sheets_median": float(np.median(sheets)),
    }


OUTER = (
    1000.0,
    1500.0,
)  # voxels from the published axis: from about twice either shift to where, in finding
# 119's fit, the windings leave the papyrus (median excess 0 beyond 1,500)
OUTER_MARGIN = (
    0.03  # excess below the published-axis fit's that still counts as holding
)


def winding_distances(mesh_dir: Path, hand: dict) -> dict[str, float]:
    """Each raw winding's median distance (voxels, in the slice plane) from the published axis."""
    sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
    import mesh_step_analysis as analysis

    h = axis_at(hand["control_points"])
    out = {}
    for d in sorted(Path(mesh_dir).iterdir()):
        if not d.is_dir() or not d.name.startswith("w") or d.name.endswith("_spliced"):
            continue
        xyz, valid = analysis.load_tifxyz(d)
        p = xyz[valid].astype(np.float64)
        if not len(p):
            continue
        a = h(p[:, 2])
        out[d.name] = round(
            float(np.median(np.hypot(p[:, 1] - a[0], p[:, 0] - a[1]))), 1
        )
    return out


def by_distance(quality: dict, distances: dict[str, float]) -> dict:
    """Excess of scored windings by median distance from the published axis: outer ones and bins.

    A winding the quality step left unscored (null, or not a dict with an excess) is left out.
    """
    rows = []
    for name, entry in quality["windings"].items():
        excess = entry.get("excess") if isinstance(entry, dict) else None
        if name in distances and excess is not None:
            rows.append((distances[name], excess))
    bins = {}
    for lo, hi in ((0, 500), (500, 1000), (1000, 1500), (1500, None)):
        sel = [e for d, e in rows if d >= lo and (hi is None or d < hi)]
        bins[f"{lo}-{hi if hi is not None else ''}"] = {
            "windings": len(sel),
            "excess_median": round(float(np.median(sel)), 4) if sel else None,
        }
    outer = [e for d, e in rows if OUTER[0] <= d < OUTER[1]]
    return {
        "bins": bins,
        "outer_windings": len(outer),
        "outer_excess_median": round(float(np.median(outer)), 4) if outer else None,
    }


def outer_verdict(published: dict, shifted: dict) -> str:
    """The registered geometric line: the shifted fit's windings in OUTER (voxels from the published axis) follow
    sheets as the published-axis fit's do."""
    a, b = published.get("outer_excess_median"), shifted.get("outer_excess_median")
    if a is None or b is None or shifted.get("outer_windings", 0) < 10:
        return "OUTER_NOT_MEASURED"
    return "OUTER_WINDINGS_HOLD" if b >= a - OUTER_MARGIN else "OUTER_WINDINGS_DEGRADE"


def arm_verdict(f137_verdict: str) -> str:
    if f137_verdict not in ARM_VERDICTS:
        raise ValueError(f"unknown verdict {f137_verdict!r}")
    return ARM_VERDICTS[f137_verdict]


def summary(long: str, cross: str) -> str:
    """The registered verdict over the two arms' verdicts."""
    arms = (long, cross)
    if any(v not in ARM_VERDICTS.values() for v in arms):
        raise ValueError(f"unknown arm verdicts {arms!r}")
    if "DOES_NOT_RUN" in arms:
        return "DOES_NOT_RUN"
    if all(v == "AXIS_READS_ALIKE" for v in arms):
        return "TOLERATES_15_SHEETS"
    if "AXIS_DOES_NOT_READ" in arms:
        return "DOES_NOT_TOLERATE_15_SHEETS"
    return "TOLERATES_15_SHEETS_PARTLY"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("compare", "unreached"):
        # Finding 137's command, its record relabelled for this finding.
        out = Path(argv[1])
        if out.exists():
            print(f"{out} exists: this is measured once", file=sys.stderr)
            return 2
        tmp = out.with_suffix(".f137.json")
        rc = f137.main([argv[0], str(tmp), *argv[2:]])
        if not tmp.exists():
            return rc or 1
        result = json.loads(tmp.read_text())
        tmp.unlink()
        result["finding"] = 141
        if "verdict" in result:
            result["f137_verdict"] = result["verdict"]
            result["verdict"] = arm_verdict(result["verdict"])
        out.write_text(json.dumps(result, indent=1) + "\n")
        print(
            json.dumps(
                {
                    "verdict": result.get("verdict"),
                    "registered": result.get("registered"),
                },
                indent=1,
            )
        )
        return 0 if result.get("verdict") != "DOES_NOT_RUN" else 1
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("shift")
    s.add_argument("hand", type=Path)
    s.add_argument("out", type=Path)
    s.add_argument("dy", type=float)
    s.add_argument("dx", type=float)
    b = sub.add_parser("between")
    b.add_argument("plane_zarr", type=Path)
    b.add_argument("hand", type=Path)
    b.add_argument("axis", type=Path)
    b.add_argument("out", type=Path)
    b.add_argument("--z", type=float, nargs="+", required=True)
    g = sub.add_parser("geometry")
    g.add_argument("out", type=Path)
    g.add_argument("hand", type=Path)
    g.add_argument("published_quality", type=Path)
    g.add_argument("published_meshes", type=Path)
    g.add_argument("shifted_quality", type=Path)
    g.add_argument("shifted_meshes", type=Path)
    m = sub.add_parser("summary")
    m.add_argument("out", type=Path)
    m.add_argument("long", type=Path)
    m.add_argument("cross", type=Path)
    m.add_argument("--geometry", type=Path, nargs=2, metavar=("LONG", "CROSS"))
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: this is written once", file=sys.stderr)
        return 2
    if args.command == "shift":
        result = shift(json.loads(args.hand.read_text()), args.dy, args.dx)
    elif args.command == "between":
        result = between(
            args.plane_zarr,
            json.loads(args.hand.read_text()),
            json.loads(args.axis.read_text()),
            args.z,
        )
    elif args.command == "geometry":
        hand = json.loads(args.hand.read_text())
        published = by_distance(
            json.loads(args.published_quality.read_text()),
            winding_distances(args.published_meshes, hand),
        )
        shifted = by_distance(
            json.loads(args.shifted_quality.read_text()),
            winding_distances(args.shifted_meshes, hand),
        )
        result = {"finding": 141, "published_axis_fit": published, "shifted_fit": shifted,
                  "outer_verdict": outer_verdict(published, shifted)}  # fmt: skip
    else:
        arms = {k: json.loads(getattr(args, k).read_text()) for k in ("long", "cross")}
        verdicts = {k: a.get("verdict", "DOES_NOT_RUN") for k, a in arms.items()}
        result = {
            "finding": 141,
            "arms": {
                k: {"verdict": verdicts[k], "registered": arms[k].get("registered")}
                for k in arms
            },
            "verdict": summary(verdicts["long"], verdicts["cross"]),
        }
        if args.geometry:
            for k, path in zip(("long", "cross"), args.geometry, strict=True):
                geo = json.loads(path.read_text()) if path.exists() else {}
                result["arms"][k]["outer_verdict"] = geo.get(
                    "outer_verdict", "OUTER_NOT_MEASURED"
                )
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(
        json.dumps(
            result if args.command != "shift" else {"shift_yx": [args.dy, args.dx]},
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
