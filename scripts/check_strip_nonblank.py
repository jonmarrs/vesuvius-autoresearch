"""Enforce the registered non-blank control on a rendered ink strip.

Every outer-winding pre-registration in this work carries the same control: the
strip must render non-blank (`p95 > 0`), because an unscaled or misconfigured
render exits 0 and writes an entirely BLACK strip, reported only as `p95=0.0` in
passing (see repro/spiral_render/README.md section 3). A blank arm would then be
scored as "no ink" rather than "no render", which is the worst kind of failure:
silent, plausible, and in the direction of a null.

Until now that control was checked by hand, which means it was checked when I
remembered. This runs it.

The rule, taken verbatim from the registrations ("p95 > 0 on the five full
tiles"):
  * the FULL tiles must have p95 > 0;
  * the trailing sliver is EXEMPT. It is the remainder of the strip width, 70 to
    750 px across the arms measured, and the registration does not test it. An
    earlier version of this script additionally demanded p99 > 0 there, which is
    stricter than the protocol and produced a false positive: gap133s5's sliver
    is 70 px wide and entirely empty, and the arm was reported VOID although its
    five full tiles read p95 254/186/174/238/122. A 70 px remainder carrying no
    ink is not evidence of a render fault;
  * the strip as a whole must have a plausible nonzero fraction (advisory: this
    warns, it does not void).

KNOWN LIMITATION: `p95 > 0` cannot separate "sparse ink" from "no render". A strip
that is only a few percent inked has p95 = 0 and is voided as BLANK even though it
carries signal. That is safe HERE only because every measured arm sits at 44.8% to
48.6% nonzero, nowhere near the boundary. A future ROI that renders genuinely
sparse strips would need this control re-specified before it is trusted, because
it would void real data.

Usage:
    check_strip_nonblank.py <arm_dir_or_ink_dir> [...]
"""

import argparse
import glob
import os
import sys

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

# Observed nonzero fraction across measured arms, kept current rather than
# recorded once: the first four ran 44.8-47.2%, and the 2026-09-04 bootstrap arms
# ran 48.0 / 47.9 / 48.6%, so the range is now 44.8-48.6%. The bootstrap arms sit
# consistently just above the earlier ones, which is expected -- a different patch
# set gives a different fit and so a slightly different flattened coverage -- and
# is a coverage figure, not the ink endpoint. The advisory band below stays wide
# on purpose; it exists to catch a render that broke, not to police this drift.
NONZERO_LO = 0.20
NONZERO_HI = 0.80

# A sliver narrower than this is treated as the padding tile and exempted from
# the p95 rule. Real tiles in this study are 16,384 px wide.
SLIVER_MAX_WIDTH = 4000

# Distinguishes "wrong path / render absent" from "render wrote black".
_NO_TILES = "NO TILES"


# Layouts that have actually held the tiles. `ink_metric/predictions` is what the
# render pipeline writes for the outer arms; `meshes/ink` was the earlier layout.
# Passing an ARM directory used to resolve to the arm directory itself, find no
# tiles, and report the arm VOID -- see `_NO_TILES` below for why that is bad.
_TILE_SUBDIRS = (
    ("ink_metric", "predictions"),
    ("meshes", "ink"),
)


def ink_dir(path: str) -> str:
    for parts in _TILE_SUBDIRS:
        cand = os.path.join(path, *parts)
        if os.path.isdir(cand):
            return cand
    return path


def measure_strip(path: str) -> tuple[bool, list[str], float | None]:
    """Return the p95 check, diagnostics and pixel-weighted nonzero fraction."""
    d = ink_dir(path)
    tiles = sorted(glob.glob("*_flat*.jpg", root_dir=d))
    notes: list[str] = []
    if not tiles:
        # NOT "void". No tiles means the render did not write here, or this is the
        # wrong directory; a blank strip means the render wrote black. Those demand
        # opposite responses -- re-point vs discard the arm -- and this script used
        # to call both VOID, which is a confident destructive verdict on what is
        # usually a mistyped path.
        notes = [
            f"{_NO_TILES}: no *_flat*.jpg tiles under {d}",
            f"  looked for {' and '.join('/'.join(x) for x in _TILE_SUBDIRS)} under the "
            "given path, then the path itself",
            "  this is NOT a blank-strip verdict; check the path before voiding "
            "anything",
        ]
        return False, notes, None

    total = nonzero = 0
    ok = True
    for name in tiles:
        with Image.open(os.path.join(d, name)) as tile:
            arr = np.asarray(tile.convert("L"))
        p95 = float(np.percentile(arr, 95))
        p99 = float(np.percentile(arr, 99))
        h, w = arr.shape
        total += arr.size
        nonzero += int((arr > 0).sum())
        sliver = w < SLIVER_MAX_WIDTH
        tag = "sliver" if sliver else "full"
        verdict = "ok"
        if p95 <= 0 and not sliver:
            verdict = "BLANK"
            ok = False
        elif p95 <= 0 and sliver:
            # Exempt, per the registration. Reported so an all-empty sliver is
            # visible, but it does not void an arm whose full tiles are inked.
            verdict = "empty sliver (exempt, not tested by the registration)"
        notes.append(
            f"  {name:<26} {w}x{h:<6} {tag:<7} p95={p95:6.1f} p99={p99:6.1f}  {verdict}"
        )
        del arr

    frac = nonzero / total if total else 0.0
    notes.append(f"  strip: {total:,} px, nonzero {100 * frac:.1f}%")
    if not (NONZERO_LO <= frac <= NONZERO_HI):
        notes.append(
            f"  WARNING nonzero {100 * frac:.1f}% outside the {100 * NONZERO_LO:.0f}-"
            f"{100 * NONZERO_HI:.0f}% seen in every measured arm"
        )
    return ok, notes, frac


def check(path: str) -> tuple[bool, list[str]]:
    """The general control keeps the coverage band advisory."""
    ok, notes, _ = measure_strip(path)
    return ok, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("arms", nargs="+")
    args = ap.parse_args()

    failed = []
    missing = []
    for a in args.arms:
        ok, notes = check(a)
        no_tiles = any(n.startswith(_NO_TILES) for n in notes)
        label = "PASS" if ok else (_NO_TILES if no_tiles else "FAIL")
        print(f"{os.path.basename(os.path.normpath(a))}: {label}")
        for n in notes:
            print(n)
        if not ok:
            failed.append(a)
            if no_tiles:
                missing.append(a)

    if failed:
        blank = [a for a in failed if a not in missing]
        if blank:
            print(
                f"\nCONTROL FAILED for {len(blank)} arm(s). A blank strip means a "
                "render fault, not absent ink; the arm is VOID and must not be scored."
            )
        if missing:
            print(
                f"\nNO TILES FOUND for {len(missing)} path(s). This is not a blank "
                "strip and says NOTHING about the arm: the render may not have run "
                "yet, or the path may be wrong. Do not void an arm on this."
            )
        return 1
    print("\nregistered non-blank control: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
