"""Where is the ink maximum relative to the fitted surface?

Implements `docs/preregistration/2026-09-22_ink_maximum_offset.md`. **Written
before any new arm was built**, while the pooled-floor chain held the GPU.

Seven offsets of ONE flattened surface, rendered with the flatten held fixed, so
the floor is F = 0.0014% (24 px) rather than the 3.04% a re-flatten would cost.

**Amended 2026-09-22, before any new arm was built** (see the registration's
amendment): the lever verdict is read off the OBSERVED arms -- does any displaced
offset out-score 0 vx by MARGIN * F? The parabola is kept as description only.
The registered rule took the gain from the fitted vertex, and a symmetric
quadratic through the known-asymmetric response (-19.77% in, -4.48% out) puts
its vertex outward even when the true maximum is exactly 0 vx: on such a curve it
returned LEVER EXISTS, PREDICTION MET with every displaced arm below 0 vx
(tests/test_analyse_ink_maximum_offset.py::test_asymmetry_alone_is_not_a_lever).

The branch worth stating in code: **if the parabola fits badly the vertex is not
reported at all.** A quadratic is a local convenience assumed from two points,
not a law, and this project has watched a per-voxel ratio fail to extrapolate
three times. R^2 < 0.8 means the model, not the hypothesis, is what the data
speak to.
"""

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.spiral_fit_inputs import render_provenance

# offset (vx) -> work dir. -4/0/+4 come from the displacement study.
ARMS = {
    -4.0: "flat_study_in",
    -2.0: "offset_m2",
    0.0: "flat_study_zero",
    1.0: "offset_p1",
    2.0: "offset_p2",
    3.0: "offset_p3",
    4.0: "flat_study_out",
}
F = 1.4127e-05  # 24 px / 1,698,831 -- reports/flat_displacement_floor.json (was typed 10x too big)
MARGIN = 3.0  # an effect must clear MARGIN * F
PRED_LO, PRED_HI = 0.4, 2.4  # registered band for the vertex
R2_MIN = 0.8  # below this, no vertex is claimed
INK = "total_fg_pixels"


def ink(so: Path, arm: str) -> float:
    p = so / arm / "ink_metric" / "metrics.json"
    if not p.exists():
        raise SystemExit(
            f"{arm} not scored. All seven offsets are required; a partial sweep is "
            f"refused, not reported."
        )
    score = json.loads(p.read_text(), parse_int=float)["summary"][INK]
    if not isinstance(score, float) or not math.isfinite(score) or score < 0:
        raise SystemExit(f"{arm}: {INK} must be a finite nonnegative number")
    return score


def require_all_scored(so: Path) -> None:
    """Refuse a partial sweep BEFORE touching provenance, so a missing arm gives
    the registered refusal rather than a FileNotFoundError from a provenance read."""
    missing = [
        a
        for a in ARMS.values()
        if not (so / a / "ink_metric" / "metrics.json").exists()
    ]
    if missing:
        raise SystemExit(
            f"not scored: {', '.join(missing)}. All seven offsets are required; a "
            f"partial sweep is refused, not reported."
        )


def provenance(so: Path) -> tuple[set[str], set[str]]:
    return render_provenance(so, ARMS.values())


def describe_parabola(xs: np.ndarray, ys: np.ndarray, zero: float) -> dict[str, float]:
    """Describe a nonconstant sweep independently of the observed-gain verdict."""
    c = np.polyfit(xs, ys, 2)
    fit = np.polyval(c, xs)
    ss_res = float(((ys - fit) ** 2).sum())
    ss_tot = float(((ys - ys.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot
    print(f"  parabola R^2 = {r2:.4f}   (vertex described only if >= {R2_MIN})")
    if r2 < R2_MIN or c[0] >= 0:
        why = (
            "the parabola does not describe the sweep"
            if r2 < R2_MIN
            else "the fitted quadratic opens upward -- there is no maximum"
        )
        print(f"  NO VERTEX CLAIMED -- {why}; the sweep is reported as a curve.")
        return {"r2": r2}
    x0 = float(-c[1] / (2 * c[0]))
    model_gain = float((np.polyval(c, x0) - zero) / zero)
    print(
        f"  vertex x0 = {x0:+.2f} vx, model gain {model_gain:+.2%} "
        f"(registered: +1.42 vx, 1.36%) -- NOT used for the verdict"
    )
    return {"r2": r2, "x0": x0, "model_gain": model_gain}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    so = Path(a.spiral_out)

    require_all_scored(so)
    try:
        shas, imgs = provenance(so)
    except ValueError as exc:
        print(f"VERDICT: VOID -- {exc}")
        return 1
    print("INK MAXIMUM OFFSET: seven displacements of one flattened surface\n")
    print(f"  provenance: {len(shas)} VILLA_SHA, {len(imgs)} image_id")
    if len(shas) != 1 or len(imgs) != 1:
        print("\nVERDICT: VOID -- the offsets were not rendered on one instrument.")
        return 1

    xs = np.array(sorted(ARMS))
    ys = np.array([ink(so, ARMS[x]) for x in xs], dtype=float)
    zero = ys[list(xs).index(0.0)]
    if zero == 0:
        raise SystemExit(
            f"{ARMS[0.0]}: a positive {INK} is required to measure relative gain"
        )

    print(f"\n{'offset':>8}{'total_fg':>14}{'vs 0 vx':>10}")
    for x, y in zip(xs, ys, strict=False):
        print(f"{x:>+8.0f}{y:>14,.0f}{(y - zero) / zero:>+10.2%}")

    # ---- the decision: model-free, on the observed arms ----------------------
    displaced = [(x, y) for x, y in zip(xs, ys, strict=True) if x != 0.0]
    best_x, best_y = max(displaced, key=lambda p: p[1])
    obs_gain = (best_y - zero) / zero
    lever = obs_gain >= MARGIN * F
    # Compare the observations directly: even a constant array can have
    # a slightly different rounded mean and a spurious nonzero variance.
    constant = bool(np.all(ys == zero))
    out: dict[str, object] = {
        "offsets": dict(zip(map(float, xs), map(float, ys), strict=True)),
        "best_displaced_offset": None if constant else float(best_x),
        "observed_gain": float(obs_gain),
        "margin": MARGIN * F,
    }
    if constant:
        print("  All offsets tie with 0 vx. Observed gain is zero.")
        print("  NO VERTEX CLAIMED -- parabola R^2 undefined for identical scores.")
        out["r2"] = None
        x0 = None
    else:
        print(
            f"\n  best displaced arm: {best_x:+.0f} vx at {obs_gain:+.4%} vs 0 vx "
            f"(lever needs >= {MARGIN * F:+.4%} = {MARGIN:g} x F)"
        )
        fit = describe_parabola(xs, ys, zero)
        out.update(fit)
        x0 = fit.get("x0")

    if lever:
        v = "LEVER EXISTS"
        read = (
            f"Rendering at {best_x:+.0f} vx scores {obs_gain:+.2%} over the fitted surface "
            f"with no change to the fit -- an objective-gaming route in the "
            f"duplicate-coverage class."
        )
    else:
        v = "NO FREE LEVER"
        read = (
            f"No observed gain reaches {MARGIN:g} x F. F measures variation across repeats "
            "of identical content. With displaced content, rescoring noise can "
            "hide small gains."
        )
    print(f"\nVERDICT: {v}\n  {read}")
    if x0 is not None:
        met = PRED_LO <= x0 <= PRED_HI
        print(
            f"  prediction 1 (vertex in [{PRED_LO}, {PRED_HI}] vx): "
            f"{'in band' if met else 'MISS, recorded as a miss'} -- but asymmetry alone"
        )
        print("  puts a symmetric fit's vertex outward, so this does not discriminate.")
    print(f"  prediction 2 (gain ~1.4%): best observed arm {obs_gain:+.2%}")
    print(
        "\n  A gain here is the METRIC moving. The scorer reads texture, and this study"
    )
    print("  has no legibility endpoint -- it does not show more text is readable.")

    out["verdict"] = v
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, allow_nan=False) + "\n")
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
