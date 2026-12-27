"""Does a reader read PHerc. 1447 better on the new reconstruction? Scored against people's ink labels.

Registration: docs/preregistration/2026-12-25_reader_v5_on_1447.md. The score of a map on a winding is the pixel ROC AUC
inside the labels' certainty mask (ink: label above 127), as the reader's author scores it. The change is new minus old,
averaged over the two windings; its interval draws squares of 512 pixels with replacement within each winding.

    compare_labelled.py DATA OUT.json --reader v5 [--reader reader_v3 ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

WINDINGS = ("w058", "w060")
GAIN = 0.01  # the smallest change in the mean AUC that is called one
SQUARE = 512
DRAWS = 4000
BINS = 2048
PUBLISHED_V5 = {"w058": 0.8830, "w060": 0.8230}  # the author's results/numbers.json
BLURS = (4.0, 8.0)


def counts(values: np.ndarray, ink: np.ndarray, use: np.ndarray) -> np.ndarray:
    """(squares, blank or ink, bins): how often each level of the map falls on ink and on blank papyrus."""
    edges = np.unique(np.quantile(values[use], np.linspace(0, 1, BINS + 1)[1:-1]))
    level = np.searchsorted(edges, values[use], side="right")
    rows, cols = np.nonzero(use)
    square = (rows // SQUARE) * (values.shape[1] // SQUARE + 1) + cols // SQUARE
    _, square = np.unique(square, return_inverse=True)
    n, bins = int(square.max()) + 1, len(edges) + 1
    flat = (square * 2 + ink[use]) * bins + level
    return np.bincount(flat, minlength=n * 2 * bins).reshape(n, 2, bins).astype(float)


def auc(c: np.ndarray) -> np.ndarray:
    """ROC AUC from (..., blank or ink, bins) counts; pixels in one bin count as ties."""
    blank, ink = c[..., 0, :], c[..., 1, :]
    below = np.cumsum(blank, -1) - blank
    with np.errstate(invalid="ignore"):  # a draw of squares without ink has no AUC
        return (ink * (below + blank / 2)).sum(-1) / (ink.sum(-1) * blank.sum(-1))


def blurred(values: np.ndarray, there: np.ndarray, sigma: float) -> np.ndarray:
    w = ndimage.gaussian_filter(there.astype(np.float32), sigma)
    v = ndimage.gaussian_filter(np.where(there, values, 0).astype(np.float32), sigma)
    return np.where(there, v / np.maximum(w, 1e-6), 0)


def labels_of(data: Path, winding: str) -> tuple[np.ndarray, np.ndarray]:
    import cv2

    folder = data / "p1447" / "data" / winding / "labels"
    ink, mask = (cv2.imread(str(folder / f"{n}.png"), cv2.IMREAD_GRAYSCALE) for n in ("inklabels", "mask"))  # fmt: skip
    if ink is None or mask is None:
        raise SystemExit(f"no labels in {folder}")
    return ink > 127, mask > 0


def verdict(change: float, low: float, high: float) -> str:
    if low > 0 and change >= GAIN:
        return "NEW_READS_BETTER"
    if high < 0 and change <= -GAIN:
        return "OLD_READS_BETTER"
    if low > -GAIN and high < GAIN:
        return "ABOUT_THE_SAME"
    return "NOT_SETTLED"


def paired(per_winding: dict[str, dict[str, np.ndarray]], seed: int = 160) -> dict:
    """{winding: {old, new: counts}} -> the change in each winding, their mean and its interval."""
    rng, changes, out = np.random.default_rng(seed), [], {}
    for w, c in per_winding.items():
        n = len(c["old"])
        weight = rng.multinomial(n, np.full(n, 1 / n), size=DRAWS).astype(float)
        drawn = {a: auc((weight @ c[a].reshape(n, -1)).reshape(DRAWS, 2, -1)) for a in ("old", "new")}  # fmt: skip
        whole = {a: float(auc(c[a].sum(0))) for a in ("old", "new")}
        changes.append(drawn["new"] - drawn["old"])
        low, high = np.nanpercentile(changes[-1], [2.5, 97.5])
        out[w] = {"old": round(whole["old"], 4), "new": round(whole["new"], 4), "change": round(whole["new"] - whole["old"], 4),
                  "interval": [round(float(low), 4), round(float(high), 4)], "squares": n}  # fmt: skip
    change = float(np.mean([out[w]["new"] - out[w]["old"] for w in out]))
    low, high = (float(v) for v in np.nanpercentile(np.mean(changes, 0), [2.5, 97.5]))
    return {"windings": out, "change": round(change, 4), "interval": [round(low, 4), round(high, 4)], "verdict": verdict(change, low, high)}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--reader", action="append", required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists")
        return 2
    base = args.data / "p1447"
    result: dict = {"gain_line": GAIN, "square_pixels": SQUARE, "draws": DRAWS, "readers": {}}  # fmt: skip
    for reader in args.reader:
        plain, smooth, guard = {}, {s: {} for s in BLURS}, {}  # type: ignore[var-annotated]
        for w in WINDINGS:
            ink, mask = labels_of(args.data, w)
            stacks = {a: np.load(base / "layers" / a / f"{w}.npy", mmap_mode="r") for a in ("old", "new")}  # fmt: skip
            there = {a: np.asarray(s[s.shape[0] // 2]) > 0 for a, s in stacks.items()}
            use = mask & there["old"] & there["new"]
            maps = {a: np.load(base / "maps" / reader / f"{a}_{w}.npy") for a in ("old", "new")}  # fmt: skip
            plain[w] = {a: counts(m, ink, use) for a, m in maps.items()}
            for s in BLURS:
                smooth[s][w] = {a: counts(blurred(m, there[a], s), ink, use) for a, m in maps.items()}  # fmt: skip
            result.setdefault("labels", {})[w] = {"pixels": int(use.sum()), "of_the_mask": round(float(use.sum() / mask.sum()), 4), "ink": round(float(ink[use].mean()), 4)}  # fmt: skip
            again = base / "maps" / reader / f"published_{w}.npy"
            if again.exists():
                guard[w] = round(
                    float(auc(counts(np.load(again), ink, mask).sum(0))), 4
                )
        result["readers"][reader] = {"as_released": paired(plain), **({"on_the_published_layers": guard} if guard else {}),
                                     "both_maps_blurred": {f"sigma_{s:g}": paired(smooth[s]) for s in BLURS}}  # fmt: skip
    if "v5" in result["readers"]:
        got = result["readers"]["v5"].get("on_the_published_layers", {})
        result["guard"] = {"author": PUBLISHED_V5, "here": got, "within_0.005": bool(got) and all(abs(got[w] - PUBLISHED_V5[w]) <= 0.005 for w in WINDINGS)}  # fmt: skip
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
