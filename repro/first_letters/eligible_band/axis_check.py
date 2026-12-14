"""Finding 145's measure: does a band fit on a wrong scroll axis flag that axis from the axis itself?

For each scroll refitted on vc_gen_umbilicus's estimated axis (run_fit.sh's full-axisTAG arm), every raw winding the
quality step scored is placed by its area-weighted median distance from the axis THAT FIT USED (axis_split.py's
measure, finding 142's correction). The registered number is the median excess of the windings closer than 500
voxels to that axis: FLAGGED if it is at or below 0, else NOT_FLAGGED, and NO_INNER_WINDINGS if no winding is that
close (then the check cannot flag). A quality file that scored no winding stops: that missing measurement is not
NO_INNER_WINDINGS and is not a scroll verdict. Windings left unscored are omitted and counted as skipped_unscored.
Both scrolls flagged is CHECK_FLAGS_BOTH; one, CHECK_FLAGS_ONE; none, CHECK_FLAGS_NEITHER. Described beside it, never
part of the verdict: the same windings binned by distance from both the estimated and the hand-placed (published)
axis. Reads meshes and JSON only and writes one JSON.

usage: python -I axis_check.py OUT.json --run SCROLL=RUN_DIR=AXIS_SHA256 [--run ...] [--arm full-axisvcgen]
       [--within 500]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import axis_split  # noqa: E402
import band_index  # noqa: E402

BINS = ((0.0, 500.0), (500.0, 1000.0), (1000.0, 1500.0), (1500.0, float("inf")))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bins(rows: dict[str, dict], key: str) -> dict[str, dict]:
    """The windings binned by one distance; a winding with no area (distance None) goes in no bin."""
    out = {}
    for lo, hi in BINS:
        names = [
            n
            for n, r in sorted(rows.items())
            if r[key] is not None and lo <= r[key] < hi
        ]
        out[f"{int(lo)}-{'' if hi == float('inf') else int(hi)}"] = axis_split.group(
            rows, names
        )
    return out


def scroll_verdict(rows: dict[str, dict], within: float) -> dict:
    """The registered verdict of one scroll from its windings' excess and distance from the fit's own axis."""
    names = [
        n
        for n, r in sorted(rows.items())
        if r["r_own"] is not None and r["r_own"] < within
    ]
    g = axis_split.group(rows, names)
    if not names:
        verdict = "NO_INNER_WINDINGS"
    else:  # the unrounded median decides: a value that rounds to 0.0 but is above 0 is not flagged
        verdict = (
            "FLAGGED"
            if statistics.median(rows[n]["excess"] for n in names) <= 0
            else "NOT_FLAGGED"
        )
    return {"within_voxels": within, "inner": g, "verdict": verdict}


def overall(verdicts: list[str]) -> str:
    flagged = sum(v == "FLAGGED" for v in verdicts)
    if flagged == len(verdicts):
        return "CHECK_FLAGS_BOTH" if len(verdicts) == 2 else "CHECK_FLAGS_ALL"
    return "CHECK_FLAGS_ONE" if flagged == 1 else "CHECK_FLAGS_NEITHER"


def measure_run(run: Path, arm: str, expected_sha: str) -> tuple[dict[str, dict], int]:
    """Scored windings' excess and distances, and how many windings were left unscored.

    A quality file that scored nothing stops before any mesh or hand-axis read. That is a missing
    measurement, not NO_INNER_WINDINGS.
    """
    own = run / f"work/fit_{arm}/dataset/umbilicus.json"
    got = sha256(own)
    if got != expected_sha:
        raise SystemExit(f"{own}: sha256 {got}, registered {expected_sha}")
    quality_path = run / f"work/quality_{arm}.json"
    quality = json.loads(quality_path.read_text())
    windings = quality.get("windings")
    if not isinstance(windings, dict):
        raise SystemExit(f"{quality_path} has no windings table")
    # An unscored winding has no excess. Leave it out before any mesh or hand-axis read.
    scored = [(name, q) for name, q in sorted(windings.items()) if q is not None]
    if not scored:
        raise SystemExit(f"{quality_path} scored no windings; nothing to check")
    mesh_dir = Path(quality["meshes"])
    axes = {
        "r_own": band_index.axis(own),
        "r_hand": band_index.axis(run / "dataset/umbilicus.json"),
    }
    rows = {}
    for name, q in scored:
        xyz, valid = band_index.analysis.load_tifxyz(mesh_dir / name)
        rows[name] = {"excess": q["excess"]}
        for key, ax in axes.items():
            rows[name][key] = axis_split.winding_distance(xyz, valid, ax)[
                "area_weighted_median_r"
            ]
    return rows, len(windings) - len(scored)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument(
        "--run", action="append", required=True, help="SCROLL=RUN_DIR=AXIS_SHA256"
    )
    ap.add_argument("--arm", default="full-axisvcgen")
    ap.add_argument("--within", type=float, default=500.0)
    a = ap.parse_args()
    scrolls = {}
    for spec in a.run:
        scroll, run, sha = spec.split("=")
        rows, skipped_unscored = measure_run(Path(run), a.arm, sha)
        scrolls[scroll] = {
            "run": run,
            "arm": a.arm,
            "axis_sha256": sha,
            "skipped_unscored": skipped_unscored,
            **scroll_verdict(rows, a.within),
            "described_bins_from_own_axis": bins(rows, "r_own"),
            "described_bins_from_hand_axis": bins(rows, "r_hand"),
            "windings": rows,
        }
    record = {
        "finding": 145,
        "measure": axis_split.MEASURE
        + "; the median excess (band_fit_quality.py) of the raw windings closer than "
        f"{int(a.within)} voxels to the axis the fit used",
        "verdict": overall([s["verdict"] for s in scrolls.values()]),
        "scrolls": scrolls,
    }
    a.out.write_text(json.dumps(record, indent=1) + "\n")
    print(
        json.dumps(
            {
                "verdict": record["verdict"],
                **{
                    k: {
                        "verdict": s["verdict"],
                        "inner": s["inner"],
                        "skipped_unscored": s["skipped_unscored"],
                    }
                    for k, s in scrolls.items()
                },
            }
        )
    )


if __name__ == "__main__":
    main()
