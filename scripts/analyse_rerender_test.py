"""Did the 2026-09-11 render-code change move the ink?

Implements `docs/preregistration/2026-09-14_render_code_rerender_test.md`, and is
written while the re-render is at band 12 of 35 -- before its ink number exists.

`curbase_s1`'s existing meshes were re-rendered with current villa code. The fit
is untouched, so any difference in `total_fg_pixels` is the render and scoring
code and nothing else.

The verdict is mechanical on purpose. The threshold was registered before the
number, and applying it by eye while looking at the number is how a +/-2% band
becomes "well, 2.3% is basically 2%".
"""

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

ORIGINAL_TAG = "curbase_s1"
RERENDER_TAG = "curbase_s1rr"
BAND = 0.02  # registered
OLD_SHA_PREFIX = "d8c5f488a"  # the pre-bump render code
AREA_TOLERANCE = 0.05  # >5% strip change means something else moved


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number: {value}")


def _finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # integer literal past the float ceiling
        return False


def summary(spiral_out: str, tag: str) -> dict | None:
    p = Path(spiral_out) / f"outer_{tag}" / "ink_metric" / "metrics.json"
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(), parse_constant=_reject_constant)
        s = data["summary"]
        total, fg = s["total_pixels"], s["total_fg_pixels"]
        if type(total) is not int or total <= 0:
            raise ValueError("total_pixels must be a positive integer")
        if type(fg) is not int or not 0 < fg <= total:
            raise ValueError("total_fg_pixels must be an integer in (0, total_pixels]")
        fraction = s["overall_fg_fraction"]
        if not _finite_number(fraction) or not 0 <= fraction <= 1:
            raise ValueError("overall_fg_fraction must be a fraction in [0, 1]")
        for key in ("overall_line_score", "overall_column_score"):
            if not _finite_number(s[key]):
                raise ValueError(f"{key} must be a finite number")
    except (
        KeyError,
        OSError,
        TypeError,
        ValueError,
        OverflowError,
        RecursionError,
    ) as exc:
        # A present-but-corrupt metrics file is not a measurement. Refuse it
        # by name rather than let NaN comparisons fall through to a verdict.
        raise SystemExit(
            f"{tag}: corrupt metrics ({exc}); refused, not reported"
        ) from exc
    return s


def _pct(value: Fraction, digits: int = 2) -> str:
    try:
        return f"{float(value):+.{digits}%}"
    except OverflowError:
        return ">1e308%" if value > 0 else "<-1e308%"


def villa_sha(spiral_out: str, tag: str) -> str | None:
    p = Path(spiral_out) / f"outer_{tag}" / "VILLA_SHA"
    return p.read_text().strip() if p.is_file() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    a = summary(args.spiral_out, ORIGINAL_TAG)
    b = summary(args.spiral_out, RERENDER_TAG)
    if a is None:
        raise SystemExit(f"{ORIGINAL_TAG} has no metrics; nothing to compare against")
    if b is None:
        raise SystemExit(
            f"{RERENDER_TAG} is not scored yet. A partial result is refused, not reported."
        )

    ink_a, ink_b = a["total_fg_pixels"], b["total_fg_pixels"]
    # Exact ratios: finite counts near the float ceiling must not overflow
    # the registered band comparison into the opposite verdict.
    rel = Fraction(ink_b, ink_a) - 1
    area_rel = Fraction(b["total_pixels"], a["total_pixels"]) - 1

    print(f"{'quantity':<28}{'original':>14}{'re-render':>14}{'rel':>9}")
    for k, lbl in (
        ("total_fg_pixels", "ink"),
        ("total_pixels", "strip"),
        ("overall_fg_fraction", "density"),
        ("overall_line_score", "line"),
        ("overall_column_score", "column"),
    ):
        fmt = ",.0f" if a[k] > 1 else ".5f"
        rel_k = Fraction(b[k]) / Fraction(a[k]) - 1 if a[k] else None
        try:
            rel_text = f"{float(rel_k):>+9.2%}" if rel_k is not None else f"{'n/a':>9}"
        except OverflowError:
            rel_text = f"{'>1e308%':>9}"
        print(f"{lbl + '  ' + k:<28}{a[k]:>14{fmt}}{b[k]:>14{fmt}}{rel_text}")

    # ---- validity gate -------------------------------------------------
    sha = villa_sha(args.spiral_out, RERENDER_TAG)
    gate = []
    if sha is None:
        gate.append("re-render recorded no VILLA_SHA; cannot prove it used new code")
    elif sha.startswith(OLD_SHA_PREFIX):
        gate.append(
            f"re-render used the OLD code ({sha[:9]}); it is not a test of anything"
        )
    if abs(area_rel) > AREA_TOLERANCE:
        gate.append(
            f"strip area moved {_pct(area_rel, 1)}, beyond {AREA_TOLERANCE:.0%} — "
            "something other than render code changed"
        )

    print("\nvalidity gate")
    print(
        f"  re-render VILLA_SHA: {sha[:9] if sha else 'MISSING'}"
        f"  (must NOT be {OLD_SHA_PREFIX})"
    )
    print(
        f"  strip area change:   {_pct(area_rel)}  (must be within "
        f"±{AREA_TOLERANCE:.0%})"
    )

    if gate:
        verdict, why = "VOID", "; ".join(gate)
    elif abs(rel) <= BAND:
        verdict = "RENDER CHANGE IS INERT"
        why = (
            "ink moved less than the registered ±2%. The 09-11 split does not bias "
            "ink, and the same-winding and anchor nulls stand unmodified."
        )
    elif rel > BAND:
        verdict = "RENDER CHANGE ADDS INK"
        why = (
            "the same-winding (+0.28%) and anchor (−0.86%) verdicts each compared a "
            "new-code arm against an old-code baseline. Both must be recomputed "
            "against re-rendered baselines before being trusted."
        )
    else:
        verdict = "RENDER CHANGE REMOVES INK"
        why = (
            "same consequence as adding, opposite sign: both published verdicts "
            "must be recomputed against re-rendered baselines."
        )

    print(
        f"\nink {ink_a:,.0f} -> {ink_b:,.0f}  ({_pct(rel)}), registered band ±{BAND:.0%}"
    )
    print(f"\nVERDICT: {verdict}\n  {why}")

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "original": ink_a,
                    "rerender": ink_b,
                    "rel": float(rel) if abs(rel) < 10**308 else None,
                    "area_rel": float(area_rel) if abs(area_rel) < 10**308 else None,
                    "band": BAND,
                    "villa_sha": sha,
                    "gate_failures": gate,
                    "verdict": verdict,
                },
                indent=1,
            )
            + "\n"
        )
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
