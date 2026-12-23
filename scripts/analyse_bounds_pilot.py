"""Strip-extent pilot: does the bounds knob move extent more than seed noise?

Implements `docs/preregistration/2026-09-19_strip_extent_pilot.md` and nothing else.
**Written while `bounds_lo` is still fitting and neither arm has a number**, for the
reason findings 38-43 taught the hard way: five of those were computed in heredocs,
were unreproducible, and were skipped by the claims auditor because no artifact
existed. This writes `reports/bounds_pilot_verdict.json`.

The pilot asks ONE question and this module refuses to answer any other: does
`model_flow_bounds_radius` move `total_pixels` materially more than reseeding does?
It says nothing about ink. Two arms cannot.

The floor is not invented here. `reports/outer_winding_noise_floor.md` measured strip
area CV at **0.0199** across fits differing only in seed, and that is what a
deliberate manipulation has to beat.
"""

import argparse
import json
import math
import statistics as st
import sys
from pathlib import Path

SPIRAL_OUT = "/home/jon/openclaw-workspace/Neo-VM/spiral_out"
ARMS = ("bounds_lo", "bounds_hi")
RADIUS = {"bounds_lo": 2720, "bounds_hi": 3680}  # default 3200, -/+15%
SEED_AREA_CV = 0.0199
# curbase_s1-s9: the seed-only distribution this manipulation is measured against.
REFERENCE = tuple(f"curbase_s{i}" for i in range(1, 10))

GO, MARGINAL = 0.15, 0.06


def _finite_number(v) -> bool:
    """int/float (not bool) within float range. math.isfinite() itself raises
    OverflowError on an int beyond ~1.8e308, and JSON parses a 400-digit
    integer literal as exactly that, so the validators must not call it
    unguarded or corrupt input crashes instead of being refused by name."""
    if type(v) not in (int, float):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:
        return False


def area_of(root: str, tag: str) -> float | None:
    p = Path(root) / f"outer_{tag}" / "ink_metric" / "metrics.json"
    if not p.exists():
        return None
    # A present-but-corrupt metrics file is not a missing arm: refusing by
    # name keeps it from being silently dropped (reference arms) or pooled
    # into a verdict. total_pixels is a pixel count, so it must be a
    # positive finite number -- zero or negative area is a broken render,
    # and delta against it is >= 2, which read as GO; nan/inf fell through
    # verdict() to NO GO; a bool or a numeric string is not a count either.
    try:
        value = json.loads(p.read_text())["summary"]["total_pixels"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"{tag}: cannot read total_pixels from {p}: {exc}") from exc
    if not _finite_number(value) or value <= 0:
        raise SystemExit(
            f"{tag}: total_pixels {value!r} is not a positive finite count; "
            "no verdict can be reported"
        )
    return float(value)


def relative_delta(lo: float, hi: float) -> float:
    """|hi-lo| over the mean, computed scale-invariantly.

    Finite areas near 1e308 overflow (hi+lo)/2 to inf, and the quotient
    then collapses to 0 -- a fabricated NO GO. Dividing through by the
    peak first keeps every intermediate in [0, 1].
    """
    if not (_finite_number(lo) and _finite_number(hi)) or lo <= 0 or hi <= 0:
        raise SystemExit(
            f"no relative delta can be reported for areas {lo!r} and {hi!r}"
        )
    peak = max(lo, hi)
    a, b = lo / peak, hi / peak
    return abs(b - a) / ((a + b) / 2)


def verdict(delta: float) -> tuple[str, str]:
    if not _finite_number(delta) or delta < 0:
        # A nan delta is neither >= GO nor >= MARGINAL, so it fell through
        # to NO GO below -- a verdict, not a refusal.
        raise SystemExit(f"no verdict can be reported for delta {delta!r}")
    if delta >= GO:
        return "GO", (
            f"{delta:.1%} is about {delta / SEED_AREA_CV:.0f}x the seed-noise CV and more than "
            "twice the incidental spread that made the arm-level study uninformative. The "
            "six-arm study is worth its ~33h."
        )
    if delta >= MARGINAL:
        return "MARGINAL", (
            f"{delta:.1%} beats the 6.5% incidental spread but not decisively. The six-arm "
            "study would need more arms than budgeted -- a FRESH decision, not an automatic go."
        )
    return "NO GO", (
        f"{delta:.1%} is no more than fitting already produces by accident. The question is not "
        "answerable by this route, and the direction closes for ~11h instead of ~33h."
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spiral-out", default=SPIRAL_OUT)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    areas = {t: area_of(args.spiral_out, t) for t in ARMS}
    missing = [t for t, v in areas.items() if v is None]
    if missing:
        raise SystemExit(
            f"not scored yet: {', '.join(missing)}. A partial sample is refused, not reported."
        )

    ref = [v for v in (area_of(args.spiral_out, t) for t in REFERENCE) if v is not None]
    print(f"{'arm':<14}{'radius':>8}{'total_pixels':>16}")
    for t in ARMS:
        print(f"{t:<14}{RADIUS[t]:>8}{areas[t]:>16,.0f}")

    lo, hi = areas["bounds_lo"], areas["bounds_hi"]
    delta = relative_delta(lo, hi)
    print(f"\n|delta area| = {delta:.2%}   (seed-noise CV {SEED_AREA_CV:.2%})")
    print(f"  ratio to seed noise: {delta / SEED_AREA_CV:.1f}x")

    if len(ref) >= 3:
        # Scale-invariant for the same reason as relative_delta: reference
        # areas near 1e308 overflow stdev/mean ("intermediate overflow in
        # fsum") and crashed instead of printing the live check.
        peak = max(ref)
        scaled = [v / peak for v in ref]
        cv = st.stdev(scaled) / st.mean(scaled)
        print(f"  reference curbase area CV over {len(ref)} seed-only arms: {cv:.2%}")
        print(
            "    (the registered floor came from a different set; this is a live check)"
        )

    tag, why = verdict(delta)
    print(f"\nVERDICT: {tag}\n  {why}")
    print(
        "\nThis says NOTHING about ink. Two arms cannot, and the registration does not claim it."
    )

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "arms": {
                        t: {"radius": RADIUS[t], "total_pixels": areas[t]} for t in ARMS
                    },
                    "delta_area": round(delta, 5),
                    "seed_area_cv": SEED_AREA_CV,
                    "ratio_to_seed_noise": round(delta / SEED_AREA_CV, 3),
                    "verdict": tag,
                },
                indent=1,
            )
            + "\n"
        )
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
