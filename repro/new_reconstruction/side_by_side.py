"""Finding 158 as pictures: the old volume's ink map, the new one's, and the finer scan's, on the same papyrus.

side_by_side.py DATA RECORD.json OUT.png

Nothing is chosen by eye. Of each piece, the surface is the one whose gain is the median (the lower of the middle two),
so the picture shows the usual gain and not the best. The crop is the window where the finer scan's map is brightest;
the two maps that are compared have no say in it. Both are drawn on one grey scale.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
WINDOW = (
    240,
    360,
)  # cells of 4 x 4 pixels, 34.6 microns each: 8.3 by 12.4 mm, which every surface can hold
STEP = 20


def median_surface(rows: list[dict]) -> dict:
    ordered = sorted(rows, key=lambda r: (r["change"], r["surface"]))
    return ordered[(len(ordered) - 1) // 2]


def brightest_window(
    key: np.ndarray, there: np.ndarray, size: tuple[int, int] = WINDOW
) -> tuple[int, int]:
    """The corner of the window with the largest mean of `key`, among those with papyrus on 95% of their cells."""

    def sums(a: np.ndarray) -> np.ndarray:
        s = np.pad(a.astype(np.float64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        h, w = size
        return (s[h:, w:] - s[:-h, w:] - s[h:, :-w] + s[:-h, :-w])[::STEP, ::STEP]

    cover = sums(there) / (size[0] * size[1])
    if not (cover >= 0.95).any():
        raise SystemExit("no window lies on the papyrus")
    mean = np.where(
        cover >= 0.95, sums(np.where(there, key, 0)) / np.maximum(cover, 1e-9), -1
    )
    i, j = np.unravel_index(int(mean.argmax()), mean.shape)
    return int(i) * STEP, int(j) * STEP


def grey(maps: list[np.ndarray], there: np.ndarray) -> list[np.ndarray]:
    """The maps on one grey scale, from the 1st to the 99.5th percentile of all of them; dark is ink."""
    low, high = np.percentile(np.concatenate([m[there] for m in maps]), [1, 99.5])
    return [np.where(there, 1 - ((m - low) / (high - low)).clip(0, 1), 1) for m in maps]


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        raise SystemExit(__doc__)
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import tifffile
    from compare import cells_of, published

    data, record = Path(argv[0]), json.loads(Path(argv[1]).read_text())
    rows = record["corrected"]["readers"]["ink9um"]["by_surface"]
    scrolls = sorted({r["scroll"] for r in rows})
    fig, axes = plt.subplots(
        len(scrolls), 3, figsize=(15, 3.9 * len(scrolls)), layout="constrained"
    )
    for line, scroll in zip(axes, scrolls, strict=True):
        row = median_surface([r for r in rows if r["scroll"] == scroll])
        name = row["surface"]
        folder = data / "published" / scroll / "segments" / name / "ink-detection"
        with np.load(data / "corrected" / "cells" / f"{name}.npz") as f:
            key, there, canvas = f["value"], f["there"], tuple(f["canvas"])
        old, on_old = cells_of(tifffile.imread(published(folder)["ink9um"]), canvas)
        new, on_new = cells_of(
            tifffile.imread(data / "maps" / "ink9um" / f"{name}.tif"), canvas
        )
        there = there & on_old & on_new
        i, j = brightest_window(key, there)
        cut = np.s_[i : i + WINDOW[0], j : j + WINDOW[1]]
        pictures = [
            *grey([old[cut], new[cut]], there[cut]),
            *grey([key[cut]], there[cut]),
        ]
        titles = (
            f"{scroll}, old volume (r {row['old']:.3f})",
            f"new volume (r {row['new']:.3f})",
            "answer key: a separate, finer scan",
        )
        for ax, picture, title in zip(line, pictures, titles, strict=True):
            ax.imshow(picture, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
            ax.set_title(title, fontsize=11)
            ax.set_xticks([])
            ax.set_yticks([])
        print(
            json.dumps(
                {
                    "scroll": scroll,
                    "surface": name,
                    "old": row["old"],
                    "new": row["new"],
                    "corner_cells": [i, j],
                }
            )
        )
    fig.savefig(argv[2], dpi=110)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
