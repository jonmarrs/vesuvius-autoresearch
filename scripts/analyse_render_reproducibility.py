"""Is the render reproducible on one villa tree? Decides the registered bands.

Implements `docs/preregistration/2026-09-20_is_the_noise_floor_actually_the_render.md`,
written while the repeat was at band ~10/34 and committed before it scored.

The pair: `radial_work_rad0` and `radial_work_rad0b`. Same mesh set (hash
`4576eacfa2d40cdd`), same pinned villa `be09a8503`, byte-identical
`render_ink.py`, same machine. They differ in nothing but being run twice.

This matters beyond the radial study. Every arm in the corpus is a separate fit
AND a separate render+score, so the "seed CV" of 0.0514 contains both and has
never been decomposed. If the render alone contributes several percent, extra fit
seeds buy much less than assumed, because the variance is downstream of the fit.
"""

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

SEED_CV_PINNED = 0.0514  # reports/noise_floor_by_tier.md, df=18
CLAIMED_FLOOR = 0.0142
DOMINATES_AT = Fraction(3, 100)  # exact: float(0.03) sits below 3%
FLOOR_EXACT = Fraction(142, 10000)  # exact: float(0.0142) sits above 1.42%
SCORER_ONLY = 0.000032  # repro/spiral_render/score_arms.sh header, 3 runs, one strip


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number: {value}")


def _finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # integer literal past the float ceiling
        return False


def summary(p: str, label: str) -> dict:
    try:
        data = json.loads(Path(p).read_text(), parse_constant=_reject_constant)
        s = data["summary"]
        total, fg = s["total_pixels"], s["total_fg_pixels"]
        if type(total) is not int or total <= 0:
            raise ValueError("total_pixels must be a positive integer")
        if type(fg) is not int or not 0 < fg <= total:
            raise ValueError("total_fg_pixels must be an integer in (0, total_pixels]")
        fraction = s["overall_fg_fraction"]
        if not _finite_number(fraction) or not 0 < fraction <= 1:
            raise ValueError("overall_fg_fraction must be a fraction in (0, 1]")
    except (
        KeyError,
        OSError,
        TypeError,
        ValueError,
        OverflowError,
        RecursionError,
    ) as exc:
        # A present-but-corrupt metrics file is not a measurement. Refuse it
        # by name rather than let NaN comparisons fall through to a band.
        raise SystemExit(
            f"{label}: corrupt metrics ({exc}); refused, not reported"
        ) from exc
    return s


def _pct(value: Fraction, digits: int = 2) -> str:
    # The % format multiplies by 100, so float-finite ratios past ~1e306
    # would print inf%; refuse the digits before that window.
    if abs(value) > 10**306:
        return ">1e308%" if value > 0 else "<-1e308%"
    return f"{float(value):+.{digits}%}"


def _pct_abs(value: Fraction) -> str:
    text = _pct(abs(value))
    return text[1:] if text.startswith("+") else text


def _as_float(value: Fraction) -> float | None:
    try:
        return float(value)
    except OverflowError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    A, B = summary(args.a, "run A"), summary(args.b, "run B")
    # Exact ratios: finite counts near the float ceiling must not overflow
    # the registered band comparison into the opposite band.
    ink = Fraction(B["total_fg_pixels"], A["total_fg_pixels"]) - 1
    area = Fraction(B["total_pixels"], A["total_pixels"]) - 1
    frac = Fraction(B["overall_fg_fraction"]) / Fraction(A["overall_fg_fraction"]) - 1
    d = abs(ink)

    print("RENDER REPRODUCIBILITY: same meshes, same tree, run twice\n")
    print(f"{'quantity':<26}{'run A':>16}{'run B':>16}{'rel':>10}")
    print(
        f"{'total_fg_pixels':<26}{A['total_fg_pixels']:>16,}{B['total_fg_pixels']:>16,}{_pct(ink):>10}"
    )
    print(
        f"{'total_pixels (canvas)':<26}{A['total_pixels']:>16,}{B['total_pixels']:>16,}{_pct(area):>10}"
    )
    print(
        f"{'overall_fg_fraction':<26}{A['overall_fg_fraction']:>16.6f}{B['overall_fg_fraction']:>16.6f}{_pct(frac):>10}"
    )

    if d >= DOMINATES_AT:
        band, reading = (
            "RENDER DOMINATES",
            (
                "The render stage is the dominant noise source. The 1.42% floor is wrong, "
                "this study needs a floor near the measured value, and extra fit seeds buy "
                "far less than assumed because the variance is downstream of the fit."
            ),
        )
    elif d > FLOOR_EXACT:
        band, reading = (
            "RENDER MATERIAL",
            (
                "Render noise is material but not dominant. The floor needs revising and the "
                "seed CV is partly render, not purely fit RNG."
            ),
        )
    else:
        band, reading = (
            "RENDER REPRODUCIBLE",
            (
                "The render reproduces on one tree. The ZERO-vs-baseline -5.05% is then "
                "render-code DRIFT between 2026-09-01 and be09a8503 -- its own finding, since "
                "comparisons spanning a villa bump would be unreliable at that scale."
            ),
        )
    print(f"\nBAND: {band}  (|dT| = {_pct_abs(d)})\n  {reading}")
    print(
        f"\nregistered prediction: >=3% (RENDER DOMINATES)  -> "
        f"{'MET' if d >= DOMINATES_AT else 'MISS, recorded as a miss'}"
    )

    print("\nfor context, all on total_fg_pixels:")
    print(f"  scorer alone, one fixed strip      {SCORER_ONLY:.4%}")
    print(f"  THIS pair (render+score, one tree) {_pct_abs(d)}")
    print(f"  claimed 'pipeline determinism'     {CLAIMED_FLOOR:.2%}")
    print(f"  pinned-tier 'seed' CV              {SEED_CV_PINNED:.2%}")
    if d > 0:
        ratio = _as_float(d / Fraction(str(SCORER_ONLY)))
        ratio_text = f"{ratio:,.0f}x" if ratio is not None else ">1e308x"
        print(
            f"\n  render/scorer ratio: {ratio_text} -- the scorer is not the source"
        )
        # NOT a variance share. d is ONE PAIR DIFFERENCE and SEED_CV_PINNED is a
        # CV; dividing them compares different quantities. Done properly a single
        # difference gives sigma = |d|/(2/sqrt(pi)), whose df=1 chi-square interval
        # spans [0.96%, 68.6%] here -- a variance share anywhere from 3% to 100%.
        # One pair cannot apportion the seed CV, so no share is printed.
        print(
            f"  pinned 'seed' CV is {SEED_CV_PINNED:.2%}, shown for SCALE ONLY: a pair"
        )
        print("  difference and a CV are different quantities, and one pair cannot")
        print("  apportion that variance (df=1 CI on sigma spans 0.96%-68.6%).")

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "ink": _as_float(ink),
                    "canvas": _as_float(area),
                    "fg_fraction": _as_float(frac),
                    "band": band,
                    "prediction_met": d >= DOMINATES_AT,
                },
                indent=1,
            )
            + "\n"
        )
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
