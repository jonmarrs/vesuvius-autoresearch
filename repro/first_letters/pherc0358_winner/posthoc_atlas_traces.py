"""Finding 154, after the record (not registered): on which side of the winners' sheet do the starts and surfaces lie?

    posthoc_atlas_traces.py OUT.json STUDY_DIR

Offsets are along the winners' normals, in voxels, taken where something of the other surface lies within finding 110's sideways
limit. One sign over most of the zone, about a sheet away, means a neighbouring sheet; both signs, or part on and part off,
means a jump on one side or the other.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import atlas_record as ar  # noqa: E402

analysis, ct, tw = ar.analysis, ar.ct, ar.tw


def seen_from(points: np.ndarray, normals: np.ndarray, xyz: np.ndarray, normal_side: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Per point: the offset to the nearest node of xyz along the point's normal, and how far that node is sideways.

    With normal_side (the nodes' own normals) sideways is measured across those, as finding 110 does."""
    _, j = cKDTree(xyz).query(points)
    step = xyz[j] - points
    across = normals if normal_side is None else normal_side[j]
    along = np.einsum("ij,ij->i", step, across)
    sideways = np.sqrt(np.maximum((step**2).sum(1) - along**2, 0.0))
    return np.einsum("ij,ij->i", step, normals), sideways


def start_offset(start: np.ndarray, nodes: np.ndarray, normals: np.ndarray) -> tuple[float, float]:  # fmt: skip
    """A start's offset from the surface along its normal at the nearest node, and the distance sideways."""
    _, j = cKDTree(nodes).query(start)
    step = start - nodes[j]
    along = float(step @ normals[j])
    return along, float(np.sqrt(max(float(step @ step) - along**2, 0.0)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("study", type=Path)
    a = ap.parse_args(argv)
    inputs = ct.FL / "pherc0358_winner_f148/inputs"
    c = tw.reference(argparse.Namespace(
        winner=inputs / "PHerc0358_siteB_X5c.tifxyz", zone=inputs / "PHerc0358_siteB_X5_signs_zone.json",
        theirs=ct.FL / "pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz"))  # fmt: skip
    ref, cells = c["ref"], c["cells"]
    valid = np.isfinite(ref).all(-1) & (ref > 0).all(-1)
    normals, ok = analysis.grid_normals(ref, valid)
    keep = valid & ok
    zone, zone_n = ref[cells & keep], normals[cells & keep]
    grown = ar.growth(a.study)
    starts, surfaces = {}, {}
    for s in json.loads((a.study / "seeds.json").read_text())["seeds"]:
        name = s["name"]
        off, side = start_offset(np.asarray(s["xyz"], float), ref[keep], normals[keep])
        beside = side <= analysis.LATERAL_MAX
        starts[name] = {"offset": round(off, 1) if beside else None, "on_the_winners_sheet": beside and abs(off) <= analysis.ACCEPT,
                        "skipped_on": grown[name].get("skipped_on")}  # fmt: skip
        if starts[name]["skipped_on"]:
            continue
        xyz, v = analysis.load_tifxyz(a.study / "grown/thinned" / name)
        n, good = analysis.grid_normals(xyz, v)
        off_z, side_z = seen_from(zone, zone_n, xyz[v & good], n[v & good])
        d = off_z[side_z <= analysis.LATERAL_MAX]
        if len(d) < 0.02 * len(zone):
            surfaces[name] = {"beside": round(len(d) / len(zone), 4)}
            continue
        p10, p50, p90 = (round(float(q), 1) for q in np.percentile(d, (10, 50, 90)))
        surfaces[name] = {"beside": round(len(d) / len(zone), 4), "within_4": round(float((np.abs(d) <= analysis.ACCEPT).mean()), 4),
                          "above": round(float((d > analysis.ACCEPT).mean()), 4), "below": round(float((d < -analysis.ACCEPT).mean()), 4),
                          "p10": p10, "median": p50, "p90": p90}  # fmt: skip
    out = {"finding": 154, "registered": False, "units": "voxels along the winners' normals", "starts": starts, "surfaces": surfaces}  # fmt: skip
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(a.out, sum(s["on_the_winners_sheet"] for s in starts.values()), "of", len(starts), "starts on the winners' sheet")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
