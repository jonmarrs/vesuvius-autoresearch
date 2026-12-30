"""Finding 165: do Reader V5 and Studio agree more where PHerc. 358's known letters are than elsewhere on the band?

Registration: docs/preregistration/2026-12-30_reader_agreement_0358.md.

    reader_agreement.py measure OUT AGREEMENT.json             each window's r of both layer orders with Studio's map
    reader_agreement.py judge OUT PLACE.json AGREEMENT.json    the verdict, on stdout

OUT is band_v5.py's, with glyph.json of both orders and `studio` as finding 164 lays them out. PLACE says how many cells of
the awarded letters each window holds. The windows are ranked by the agreement of the reading order, highest first, and
the letters' mean rank, each window counting by the cells it holds, is set against that of the same pattern of cells
moved along the spiral to every other start.
"""

from __future__ import annotations

import json
import math
import sys
from functools import partial
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from band_v5_record import SMALL, small, windows  # noqa: E402
from known_text_chance import check_whole  # noqa: E402
from known_text_v5 import (  # noqa: E402
    MIN_PLACE_CELLS,
    Window,
    judge as ranking_verdict,
)

WIDTH = 2600  # glyph.py's window, in pixels
FEWEST = 100  # cells of SMALL x SMALL pixels wholly on the sheet
LINE = 0.05
ORDERS = ("reading", "reversed")


def windows_agree(
    ours: np.ndarray, studio: np.ndarray, sheet: np.ndarray, starts: list[int]
) -> list[float | None]:
    """Pearson's r of two maps of one winding in each window, over the cells wholly on the sheet."""
    a, b, on = small(ours), small(studio), small(sheet) > 0.999
    out: list[float | None] = []
    for x0 in starts:
        cut = slice(x0 // SMALL, (x0 + WIDTH) // SMALL)
        k = on[:, cut]
        x, y = a[:, cut][k], b[:, cut][k]
        fit = len(x) >= FEWEST and x.std() > 0 and y.std() > 0
        out.append(round(float(np.corrcoef(x, y)[0, 1]), 4) if fit else None)
    return out


def measure_one(out: Path, item: tuple[str, list[int]]) -> tuple[str, list[dict]]:
    import zarr

    name, starts = item
    sheet = np.asarray(zarr.open(str(out / "sheet" / f"{name}_2.zarr"), mode="r")["0"][1]) > 0  # fmt: skip
    studio = np.load(out / "studio" / "maps" / f"{name}.npy")
    if studio.shape != sheet.shape:
        raise SystemExit(f"{name}: Studio's map is {studio.shape}, the sheet {sheet.shape}")  # fmt: skip
    r = {o: windows_agree(np.load(out / o / "maps" / f"{name}.npy"), studio, sheet, starts) for o in ORDERS}  # fmt: skip
    return name, [{"x0": x, **{o: r[o][i] for o in ORDERS}} for i, x in enumerate(starts)]  # fmt: skip


def measure(out: Path, workers: int = 3) -> dict[str, list[dict]]:
    names = (out / "windings.txt").read_text().split()
    record = json.loads((out / "reading" / "glyph.json").read_text())
    check_whole(record, names, "reading")
    starts = [(w, [x["x0"] for x in record["windings"][w] if x["glyph"] is not None]) for w in names]  # fmt: skip
    with Pool(workers) as pool:
        return dict(pool.imap(partial(measure_one, out), starts))


def along_the_spiral(keys) -> list[Window]:
    return sorted(keys, key=lambda k: (int(k[0][1:]), k[1]))


def ranks(scores: dict[Window, float | None]) -> dict[Window, int]:
    """1 for the highest; ties by winding and place; a window without a score comes last."""
    value = {k: -math.inf if v is None else v for k, v in scores.items()}
    order = sorted(along_the_spiral(scores), key=lambda k: value[k], reverse=True)
    return {k: i for i, k in enumerate(order, 1)}


def shift_test(scores: dict[Window, float | None], cells: dict[Window, int]) -> dict:
    """The letters' mean rank against that of the same pattern of cells at every other start along the spiral."""
    keys, rank = along_the_spiral(scores), ranks(scores)
    r = np.array([rank[k] for k in keys], float)
    held = np.array([cells.get(k, 0) for k in keys], float)
    if not held.any():
        raise SystemExit("no scored window holds the letters")
    moved = np.array([r @ np.roll(held, s) for s in range(len(keys))]) / held.sum()
    p = float((moved <= moved[0] + 1e-9).mean())  # its own start is one of them
    first = {f"first_with_{n}_cells": min((rank[k] for k in keys if cells.get(k, 0) >= n), default=None) for n in (MIN_PLACE_CELLS, 10 * MIN_PLACE_CELLS)}  # fmt: skip
    return {"windows": len(keys), "mean_rank": round(float(moved[0]), 1), "p": round(p, 4), **first}  # fmt: skip


def judge(
    agree: dict, reading: dict, reversed_: dict, place: dict, studio: dict
) -> dict:
    cells = {(w, x["x0"]): x["place_cells"] for w, v in place["windows"].items() for x in v["by_window"] if x["place_cells"]}  # fmt: skip
    r = {o: {(w, x["x0"]): x[o] for w, xs in agree.items() for x in xs} for o in ORDERS}
    glyph = {o: windows(g) for o, g in zip(ORDERS, (reading, reversed_), strict=True)}
    if r["reading"].keys() != glyph["reading"].keys():
        raise SystemExit("the agreement and the glyph scores are not of the same windows")  # fmt: skip
    lost = sorted(k for k, n in cells.items() if n >= MIN_PLACE_CELLS and k not in r["reading"])  # fmt: skip
    middle = {o: round(float(np.median([v for v in r[o].values() if v is not None])), 3) for o in ORDERS}  # fmt: skip
    test = shift_test(r["reading"], cells)
    if lost or middle["reading"] <= middle["reversed"]:
        verdict = "NOT_READ"
    else:
        verdict = "AGREEMENT_FINDS_THE_PLACE" if test["p"] <= LINE else "AGREEMENT_DOES_NOT_FIND_THE_PLACE"  # fmt: skip
    return {
        "verdict": verdict,
        "line": LINE,
        "agreement": test,
        "median_r_with_studio": middle,
        "windows_of_the_letters_not_scored": [list(k) for k in lost],
        "described": {
            "windows_of_the_letters": [{"winding": k[0], "x0": k[1], "cells": n, "r": r["reading"].get(k), "rank": ranks(r["reading"]).get(k)}
                                       for k, n in sorted(cells.items(), key=lambda x: -x[1]) if n >= MIN_PLACE_CELLS],
            "agreement_of_the_reversed_order": shift_test(r["reversed"], cells),
            "glyph_order": shift_test(glyph["reading"], cells),
            "glyph_order_of_studios_maps": shift_test(windows(studio), cells),
            "finding_164s_verdict": {k: v for k, v in ranking_verdict(reading, reversed_, place, studio).items() if k != "described"},
        },
    }  # fmt: skip


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "measure":
        got = measure(Path(argv[1]))
        Path(argv[2]).write_text(json.dumps(got) + "\n")
        return 0
    if len(argv) == 4 and argv[0] == "judge":
        out = Path(argv[1])
        files = (argv[3], out / "reading/glyph.json", out / "reversed/glyph.json", argv[2], out / "studio/glyph.json")  # fmt: skip
        print(json.dumps(judge(*(json.loads(Path(p).read_text()) for p in files)), indent=1))  # fmt: skip
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
