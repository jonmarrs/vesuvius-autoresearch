"""align.py's mapping, scored on places another project measured: `test/points.csv` of AndreasHad04/vctomo-align (HARMOS, MIT).

Each row of that file is a place of an old volume and where a 64-voxel block around it was found in the new one. Errors are in voxels, in
all and across the sheet, the direction that matters for a surface.

    check_alignment.py POINTS.csv RECORD.json    # RECORD: reports/new_reconstruction_ink.json, whose `alignment` holds the mappings
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from align import mapping_of


def score(rows: list[dict], coefficients: list) -> dict:
    def at(*names: str) -> np.ndarray:
        return np.array([[float(r[n]) for n in names] for r in rows])

    old, new, normal = at("z_old", "y_old", "x_old"), at("z_new_block", "y_new_block", "x_new_block"), at("nz", "ny", "nx")  # fmt: skip
    miss = mapping_of(coefficients)(old) - new
    out: dict = {"points": len(rows)}
    for name, e in (("in_all", np.linalg.norm(miss, axis=1)), ("across_the_sheet", np.abs((miss * normal).sum(1))),
                    ("in_all_with_no_mapping", np.linalg.norm(old - new, axis=1))):  # fmt: skip
        out[name] = {"median": round(float(np.median(e)), 3), "p95": round(float(np.percentile(e, 95)), 3)}  # fmt: skip
    return out


def main(argv: list[str]) -> int:
    points, record = Path(argv[0]), json.loads(Path(argv[1]).read_text())
    with points.open() as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "kept"]
    print(json.dumps({s: score([r for r in rows if r["scroll"] == s], a["coefficients"]) for s, a in record["alignment"].items()}, indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
