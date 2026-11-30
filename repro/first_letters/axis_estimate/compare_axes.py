"""How far villa's estimated scroll axis lies from the published (hand-placed) one, in voxels and in sheets.

    compare_axes.py PUB_DIR_ROOT SLAB_ROOT OUT.json

For each scroll with a published axis (the band datasets on this machine): the distance from the estimate
(run_vc_gen_umbilicus.sh, control points interpolated along z) to the published axis over the read band's z range,
every 50 slices; and at z 10000, 10250, 10500 and 10700 the sheets of the surface prediction crossed on the straight
segment between them, on the level-2 slab fetch_slab.py downloaded (axis_tolerance.crossings). Described only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pherc0211_control"))

import axis_tolerance as at  # noqa: E402

FL = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters")
BANDS = {  # scroll: (run directory holding the published axis, the read band)
    "PHerc0343": ("pherc343_mesh", (9500, 11000)),
    "PHerc0211": ("pherc0211_band_z7650", (7650, 9150)),
    "PHerc0125": ("pherc0125_band", (10250, 11750)),
    "PHerc0358": ("pherc0358_band", (8872, 10372)),
    "PHerc0813": ("pherc0813_band", (9996, 11496)),
    "PHerc0800": ("pherc0800_band", (10250, 11750)),
    "PHerc0826": ("pherc0826_band", (10250, 11750)),
}
SHEET_Z = (10000, 10250, 10500, 10700)


def main(argv: list[str]) -> int:
    pub_root, slab_root, out = Path(argv[0]), Path(argv[1]), Path(argv[2])
    if out.exists():
        print(f"{out} exists", file=sys.stderr)
        return 2
    import zarr

    result = {}
    for scroll, (band_dir, (lo, hi)) in BANDS.items():
        hand = json.loads((FL / band_dir / "dataset" / "umbilicus.json").read_text())
        est = json.loads(
            (pub_root / f"pub_{scroll}" / "umbilicus_est.json").read_text()
        )
        h, e = at.axis_at(hand["control_points"]), at.axis_at(est["control_points"])
        zs = np.arange(lo, hi + 1, 50.0)
        d = np.hypot(*(e(zs) - h(zs)))
        level = zarr.open(str(slab_root / f"slab_{scroll}.zarr"), mode="r")[
            str(at.LEVEL)
        ]
        sheets = {}
        for z in SHEET_Z:
            mask = np.asarray(level[int(round(z / 2**at.LEVEL))]) > 0
            sheets[str(z)] = at.crossings(mask, h(z) / 2**at.LEVEL, e(z) / 2**at.LEVEL)
        result[scroll] = {
            "band": [lo, hi],
            "distance_voxels_median": round(float(np.median(d)), 1),
            "distance_voxels_max": round(float(d.max()), 1),
            "sheets_between": sheets,
        }
        print(scroll, json.dumps(result[scroll]))
    out.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
