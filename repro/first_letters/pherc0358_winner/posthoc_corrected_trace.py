"""Finding 153, after the record's scores and not registered: where the winners' zone lies about the corrected trace, and
what the corrected trace and its uncorrected twin read on the cells both reach; and each correction graded against the
winners' surface. Writes the study's record.

    posthoc_corrected_trace.py OUT.json STUDY_DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corrected_trace as ct  # noqa: E402
import trace_vs_winners as tw  # noqa: E402

analysis = tw.analysis
BESIDE = 12.0  # voxels sideways: a zone node with a trace node this near lies beside the trace
ON = 4.0  # voxels along the normal: finding 149's reach
SCRIPTS = ("corrected_trace.py", "run_corrected_trace.sh", "trace_pages.py", "trace_vs_winners.py", "run_render_page.sh",
           "run_reader_v3_band.sh", "trace_seeds.py", "section_numbers.py", "offset_map.py", "posthoc_corrected_trace.py")  # fmt: skip


def lies(points: np.ndarray, xyz: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:  # fmt: skip
    """For each point: the nearest node of a surface, the offset along its normal and sideways, and the distance."""
    from scipy.spatial import cKDTree

    n, ok = analysis.grid_normals(xyz, valid)
    ok = ok & valid
    distance, i = cKDTree(xyz[ok]).query(points)
    along = ((points - xyz[ok][i]) * n[ok][i]).sum(1)
    side = np.sqrt(np.maximum(distance**2 - along**2, 0.0))
    return np.argwhere(ok)[i], along, side, distance


def place(points: np.ndarray, whole: tuple, kept: np.ndarray) -> dict:
    """How a set of points (the zone's nodes) lies about a trace, before and after its left-out parts."""
    node, along, side, distance = lies(points, *whole)
    beside = side <= BESIDE
    inside = kept[node[:, 0], node[:, 1]]

    def group(m: np.ndarray) -> dict:
        off = np.abs(along[m])
        return {"share": round(float(m.mean()), 3), "median_offset": round(float(np.median(off)), 1) if m.any() else None,
                "within_4": round(float((off <= ON).mean()), 2) if m.any() else None}  # fmt: skip

    left = node[:, 1] < whole[1].shape[1] // 7  # the leftmost seventh of the grid
    return {"beside_the_kept_part": group(beside & inside), "beside_a_part_left_out": group(beside & ~inside),
            "not_beside_the_trace": {"share": round(float((~beside).mean()), 3),
                                     "of_it_nearest_the_left_edge": round(float(left[~beside].mean()), 2),
                                     "median_distance": round(float(np.median(distance[~beside])))}}  # fmt: skip


def grade(before: float, after: float, by: float = 2.0) -> str:
    return "closer" if after < before - by else "further" if after > before + by else "same"  # fmt: skip


def grades(
    folder: Path, log: list[dict], theirs: tuple[np.ndarray, np.ndarray]
) -> dict:
    """Each place corrected, against the winners' surface: how far the trace lay from it and how far my points lie.

    Only points with the winners' surface alongside (a node within 4 voxels sideways) are graded. Medians over a place.
    """
    out: dict[str, dict] = {}
    for e in log:
        if e["step"] != "correct":
            continue
        xyz, valid = analysis.load_tifxyz(folder / e["of"])
        n, _ = analysis.grid_normals(xyz, valid)
        places = []
        for group in e["points"]:
            r, c, o = (np.array(v) for v in zip(*group, strict=True))
            base = xyz[r, c]
            _, was, side_was, _ = lies(base, *theirs)
            _, now, side_now, _ = lies(base + o[:, None] * n[r, c], *theirs)
            beside = (side_was <= ON) & (side_now <= ON)
            if beside.any():
                a, b = float(np.median(np.abs(was[beside]))), float(np.median(np.abs(now[beside])))  # fmt: skip
                places.append({"at": [int(r[0]), int(c[0])], "before": round(a, 1), "after": round(b, 1), "grade": grade(a, b)})  # fmt: skip
        count = Counter(p["grade"] for p in places)
        out[e["surface"]] = {"places": len(e["points"]), "graded": len(places), **{k: count[k] for k in ("closer", "same", "further")},
                             "median_before": round(float(np.median([p["before"] for p in places])), 1) if places else None,
                             "median_after": round(float(np.median([p["after"] for p in places])), 1) if places else None,
                             "each": places}  # fmt: skip
    return out


def trace_summary(log: list[dict]) -> dict:
    steps = Counter(e["step"] for e in log)
    passes = [e for e in log if e["step"] == "correct"]
    return {"rounds": steps["start"] + steps["grow"], "passes": steps["correct"], "looks": steps["look"], "numbers": steps["numbers"],
            "places": sum(len(e["points"]) for e in passes), "points": sum(len(g) for e in passes for g in e["points"]),
            "cut_outs": sum(bool(e["drop"]) for e in passes), "began": log[0]["at"], "frozen": log[-1]["at"],
            "nodes": log[-1]["nodes"], "kept": log[-1]["kept"], "sha256": log[-1]["sha256"]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("study", type=Path)
    a = ap.parse_args(argv)
    inputs = ct.FL / "pherc0358_winner_f148/inputs"
    c = tw.reference(argparse.Namespace(
        winner=inputs / "PHerc0358_siteB_X5c.tifxyz", zone=inputs / "PHerc0358_siteB_X5_signs_zone.json",
        theirs=ct.FL / "pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz"))  # fmt: skip
    from scipy.spatial import cKDTree

    zone = c["ref"][c["zone"]]
    lo, hi, tree = zone.min(0) - analysis.ACCEPT, zone.max(0) + analysis.ACCEPT, cKDTree(zone)  # fmt: skip
    maps, sets = {}, {}
    for name, page in (("corrected", "corrected_A"), ("twins", "twin_A")):
        folder = a.study / name
        s = tw.sv.side(folder / f"pages/{page}.tifxyz", folder / f"page_renders/{page}_{tw.sv.SLICES}.zarr", lo, hi, tree)  # fmt: skip
        assert s is not None
        which, cell, _ = analysis.transfer(c["ref"], c["zone"], [(s["points"], s["ok"])])  # fmt: skip
        m = tw.carried_map([s], [page], which, cell, folder / "v3", tw.READING)
        maps[name] = (m, c["cells"] & (which == 0) & np.isfinite(m))
        run = json.loads((folder / "run/trace_vs_winners.json").read_text())
        reach = json.loads((folder / "reach.json").read_text())["traces"][page]
        sets[name] = {"verdict": run["verdict"], "registered": run["registered"], "reach": reach,
                      **{k: run["described"]["each_trace"][page][k] for k in ("r_where_it_reaches", "on_cells_both_reach", "by_sign_row", "sign_boxes")}}  # fmt: skip
        own = maps[name][1]
        energy = c["theirs_hp"][c["cells"]] ** 2
        sets[name]["share_of_their_strokes_reached"] = round(float(energy[own[c["cells"]]].sum() / energy.sum()), 4)  # fmt: skip
    both = maps["corrected"][1] & maps["twins"][1]
    theirs = analysis.highpass(np.where(both, c["theirs_hp"], 0.0), both)[both]
    shared = {"cells": int(both.sum()), **{n: round(float(np.corrcoef(theirs, tw.zone_hp(m, both)[both])[0, 1]), 4) for n, (m, _) in maps.items()}}  # fmt: skip
    log = json.loads((a.study / "trace_A/log.json").read_text())
    whole = analysis.load_tifxyz(a.study / "trace_A" / log[-1]["of"])
    kept = analysis.load_tifxyz(a.study / "trace_A/frozen")[1]
    before = json.loads((a.study / "before.json").read_text())
    out = {"finding": 153, "registration": "docs/preregistration/2026-12-22_first_letters_0358_corrected_trace.md",
           "registration_commit": "0da41522", "freeze_commit": "78dd79ed", "trace_B_not_made_commit": "206d64c2",
           "verdict": sets["corrected"]["verdict"], "trace_A": trace_summary(log), "checks": before["checks"],
           "corrected": sets["corrected"], "uncorrected_twin": sets["twins"],
           "posthoc": {"cells_both_reach": shared, "zone_about_the_trace": place(zone, whole, kept),
                       "corrections_against_the_winners_surface": grades(a.study / "trace_A", log, (c["ref"], c["valid"]))},
           "scripts_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in SCRIPTS}}  # fmt: skip
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
