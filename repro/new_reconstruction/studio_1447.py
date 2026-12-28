"""Finding 162: Studio, the reader of our band reads, against Reader V5 on ink that people labelled.

Registration: docs/preregistration/2026-12-28_studio_vs_reader_v5.md. PHerc. 1447, windings w058 and w060: no pixel of
that scroll is in either reader's training data, by their authors' lists.

    studio_1447.py planes DATA OUT_DIR             Studio's 16 planes of both windings, both volumes, both layer orders
    studio_1447.py score  DATA MAPS_DIR OUT.json   the registered comparison, once

The maps between the two steps are made by the winner's own inference.py (run_studio_1447.sh).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from compare_labelled import WINDINGS, auc, blurred, counts, labels_of
from compare_tuned import DRAWS, GAIN, change

ARMS, ORDERS, BLURS = ("old", "new"), ("up", "down"), (4.0, 8.0)
STEP, MARGIN = 64, 192  # Studio's windows start every 64 pixels and are 128 wide


def planes_of(middle: int, order: str) -> list[int]:
    """Studio's planes run from 8 layers on one side of the surface to 7 on the other, as in finding 124."""
    turn = 1 if order == "up" else -1
    return [middle + turn * k for k in range(-8, 8)]


def window(mask: np.ndarray) -> tuple[slice, slice]:
    """The labelled part and a margin, cut on Studio's own grid so that its windows are those of the whole page."""
    out = []
    for axis, size in enumerate(mask.shape):
        there = np.nonzero(mask.any(1 - axis))[0]
        first = max(0, (int(there[0]) - MARGIN) // STEP * STEP)
        last = min(size, -(-(int(there[-1]) + 1 + MARGIN) // STEP) * STEP)
        out.append(slice(first, last))
    return out[0], out[1]


def scored(data: Path, winding: str) -> tuple[np.ndarray, np.ndarray]:
    """(ink, what is scored): the certainty mask where both volumes have papyrus, as in findings 160 and 161."""
    ink, mask = labels_of(data, winding)
    for arm in ARMS:
        layers = np.load(data / "p1447" / "layers" / arm / f"{winding}.npy", mmap_mode="r")  # fmt: skip
        mask = mask & (np.asarray(layers[layers.shape[0] // 2]) > 0)
    return ink, mask


def planes_cmd(data: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for w in WINDINGS:
        part = window(labels_of(data, w)[1])
        for arm in ARMS:
            layers = np.load(data / "p1447" / "layers" / arm / f"{w}.npy", mmap_mode="r")  # fmt: skip
            for order in ORDERS:
                stack = np.stack([np.asarray(layers[k][part]) for k in planes_of(layers.shape[0] // 2, order)])  # fmt: skip
                np.save(out / f"{arm}_{w}_{order}.npy", stack)
                print(json.dumps({"planes": f"{arm}_{w}_{order}", "shape": stack.shape}))  # fmt: skip


def ranks(values: np.ndarray) -> np.ndarray:
    """Each value's place among the others, 0 to 1, so that two readers' maps can be averaged."""
    order = np.unique(np.quantile(values, np.linspace(0, 1, 4097)))
    return np.interp(values, order, np.linspace(0, 1, len(order))).astype(np.float32)


def score(data: Path, maps: Path) -> dict:
    v5, studio, ink, use = {}, {}, {}, {}  # type: ignore[var-annotated]
    for w in WINDINGS:
        whole_ink, whole_use = scored(data, w)
        part = window(labels_of(data, w)[1])
        ink[w], use[w] = whole_ink[part], whole_use[part]
        if use[w].sum() != whole_use.sum():
            raise SystemExit(f"{w}: the window leaves labels out")
        for arm in ARMS:
            v5[arm, w] = np.load(data / "p1447" / "maps" / "v5" / f"{arm}_{w}.npy", mmap_mode="r")[part]  # fmt: skip
            for order in ORDERS:
                got = np.load(maps / f"{arm}_{w}_{order}.npy")
                if got.shape != use[w].shape or not np.isfinite(got).all():
                    raise SystemExit(f"{arm}_{w}_{order}: not a map of this window")
                studio[arm, w, order] = got

    def table(m: np.ndarray, w: str, blur: float = 0) -> list[np.ndarray]:
        m = blurred(np.asarray(m), np.ones(m.shape, bool), blur) if blur else np.asarray(m)  # fmt: skip
        return [counts(m, ink[w], use[w])]

    by_order = {o: {a: {w: round(float(auc(table(studio[a, w, o], w)[0].sum(0))), 4) for w in WINDINGS} for a in ARMS} for o in ORDERS}  # fmt: skip
    order = max(ORDERS, key=lambda o: float(np.mean(list(by_order[o]["old"].values()))))  # fmt: skip

    def compare(blur: float = 0) -> dict:
        t = {a: {"v5": {w: table(v5[a, w], w, blur) for w in WINDINGS},
                 "studio": {w: table(studio[a, w, order], w, blur) for w in WINDINGS}} for a in ARMS}  # fmt: skip
        return {"v5_less_studio_on_new": change(t["new"]["v5"], t["new"]["studio"], 162),
                "v5_less_studio_on_old": change(t["old"]["v5"], t["old"]["studio"], 162),
                "studio_new_less_old": change(t["new"]["studio"], t["old"]["studio"], 162)}  # fmt: skip

    mean = {}
    for w in WINDINGS:
        m = np.zeros(use[w].shape, np.float32)
        m[use[w]] = (ranks(np.asarray(v5["new", w])[use[w]]) + ranks(studio["new", w, order][use[w]])) / 2  # fmt: skip
        mean[w] = [counts(m, ink[w], use[w])]
    return {"finding": 162, "gain_line": GAIN, "draws": DRAWS, "layer_order": {"used": order, "auc": by_order},
            "scored_pixels": {w: int(use[w].sum()) for w in WINDINGS}, "as_registered": compare(),
            "both_maps_blurred": {f"sigma_{s:g}": compare(s) for s in BLURS},
            "mean_of_both_less_v5_on_new": change(mean, {w: table(v5["new", w], w) for w in WINDINGS}, 162)}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    for name, extra in (("planes", ("out",)), ("score", ("maps", "out"))):
        p = sub.add_parser(name)
        for a in ("data", *extra):
            p.add_argument(a, type=Path)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: this is done once")
        return 2
    if args.what == "planes":
        planes_cmd(args.data, args.out)
        return 0
    result = score(args.data, args.maps)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
