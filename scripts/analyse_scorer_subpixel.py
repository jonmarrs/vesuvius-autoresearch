"""Does the scorer alone amplify a half-pixel re-sample?

Implements `docs/preregistration/2026-09-24_scorer_subpixel.md`. **Written before the
arm was built or scored.**

`rs_t005` (a rendered half-pixel re-sample, layout fixed) re-drew 0.088 per 2 kpx
block against `flat_study_zero`. `sp_half` is `flat_study_zero`'s own pixels
interpolated half a pixel along x, with no render. If it re-draws most of 0.088,
the scorer amplifies sub-pixel image changes; if little, the sensitivity lives in
how the render samples the volume.

Also reports, descriptively, how much the PIXELS change in both arms.
"""

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse_resampling_or_distortion import (  # noqa: E402
    aligned_block_sd,
    fg_columns,
    parse_trim,
)
from build_shifted_strip_arm import load_strip  # noqa: E402

ZERO, ARM, RENDERED = "flat_study_zero", "sp_half", "rs_t005"
RENDERED_SD = 0.0882  # reports/re_sampling_is_enough.md
LO, HI = 0.02, 0.06
INK = "total_fg_pixels"


def _finite_nonnegative(value, name: str):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")
    if isinstance(value, np.integer):
        value = int(value)
    elif isinstance(value, np.floating):
        value = float(value)
    if not isinstance(value, (int, float, Fraction)):
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")
    return value


def _load_count(path: Path, label: str) -> int:
    def _reject(constant):
        raise ValueError(f"{label} metrics contain non-finite constant {constant}")

    def _no_duplicates(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"{label} metrics contain duplicate key {k!r}")
            out[k] = v
        return out

    try:
        data = json.loads(
            path.read_text(),
            parse_constant=_reject,
            object_pairs_hook=_no_duplicates,
        )
        value = data["summary"][INK]
    except ValueError:
        raise
    except (KeyError, TypeError, OSError, RecursionError) as e:
        raise ValueError(f"{label} metrics unreadable or missing summary.{INK}") from e
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"{label} {INK} must be a positive integer count, got {value!r}"
        )
    if isinstance(value, float) and not value.is_integer():
        raise ValueError(
            f"{label} {INK} must be a positive integer count, got {value!r}"
        )
    out = int(value)
    if out <= 0:
        raise ValueError(
            f"{label} {INK} must be a positive integer count, got {value!r}"
        )
    return out


def verdict(sd: float) -> tuple[str, str]:
    sd = _finite_nonnegative(sd, "sd")
    if sd >= HI:
        return "SCORER AMPLIFIES", (
            "The strip's own pixels, moved half a pixel with no render, re-draw most of what the "
            "rendered re-sample did: the scorer turns sub-pixel image changes into block-level ink."
        )
    if sd <= LO:
        return "RENDER-SIDE", (
            "An image-level half-pixel shift re-draws little; the rendered re-sample's effect comes "
            "from how the volume is sampled, not from the scorer's response to sub-pixel shifts."
        )
    return (
        "BOTH",
        "The scorer amplifies part of it; the render's sampling contributes the rest.",
    )


def pixel_stats(a: np.ndarray, b: np.ndarray) -> dict[str, float | None]:
    """Descriptive pixel change; undefined entries are None, never NaN."""
    a = np.asarray(a)
    b = np.asarray(b)
    if a.shape != b.shape:
        raise ValueError(f"pixel shapes differ: {a.shape} vs {b.shape}")
    if a.dtype.kind == "f" and not np.isfinite(a).all():
        raise ValueError("pixel array contains non-finite values")
    if b.dtype.kind == "f" and not np.isfinite(b).all():
        raise ValueError("pixel array contains non-finite values")
    m = (a > 8) | (b > 8)
    if not m.any():
        return {"mean_abs_diff": None, "p90_abs_diff": None, "r": None}
    d = np.abs(a[m].astype(float) - b[m].astype(float))
    x, y = a[m].astype(float), b[m].astype(float)
    r = None
    if x.std() > 0 and y.std() > 0:
        value = float(np.corrcoef(x, y)[0, 1])
        r = value if math.isfinite(value) else None

    def _finite_or_none(value: float) -> float | None:
        return value if math.isfinite(value) else None

    return {
        "mean_abs_diff": _finite_or_none(float(d.mean())),
        "p90_abs_diff": _finite_or_none(float(np.percentile(d, 90))),
        "r": r,
    }


def _fmt(value: float | None, spec: str) -> str:
    return "n/a" if value is None else format(value, spec)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    so = Path(a.spiral_out)
    for name in (ZERO, ARM):
        if not (so / name / "ink_metric" / "metrics.json").exists():
            raise SystemExit(f"{name} not scored -- refused, not reported.")
    try:
        ink_zero = _load_count(so / ZERO / "ink_metric" / "metrics.json", ZERO)
        ink_arm = _load_count(so / ARM / "ink_metric" / "metrics.json", ARM)
        zero_cols = fg_columns(so / ZERO)
        arm_cols = fg_columns(so / ARM)
        sd = _finite_nonnegative(aligned_block_sd(zero_cols, arm_cols, 0), "sd")
    except (ValueError, ZeroDivisionError, OSError) as e:
        print(f"VERDICT: VOID -- corrupt measurement refused: {e}")
        return 1
    ratio_exact = Fraction(ink_arm, ink_zero)
    try:
        ink_ratio: float | None = float(ratio_exact)
        if not math.isfinite(ink_ratio):
            ink_ratio = None
    except OverflowError:
        ink_ratio = None

    print(
        "SCORER SUB-PIXEL: the reference's own pixels, moved half a pixel, no render\n"
    )
    print(
        f"  {ARM}: per-block sd {sd:.4f}  ink {_fmt(ink_ratio, '.4f')}  "
        f"(rendered half-pixel {RENDERED}: {RENDERED_SD}; whole-pixel moves ~0.0001)"
    )

    # Descriptive only: a missing/corrupt strip, image, or render log must
    # degrade to n/a, never kill the primary verdict above.
    undefined = {"mean_abs_diff": None, "p90_abs_diff": None, "r": None}
    ps_arm = dict(undefined)
    ps_rend = dict(undefined)
    off = 0
    z = None
    try:
        z = load_strip(so / ZERO / "meshes" / "ink")
        from PIL import Image

        Image.MAX_IMAGE_PIXELS = None
        h = np.asarray(Image.open(so / ARM / "meshes" / "ink" / "w120-129_flat.png"))
        ps_arm = pixel_stats(z, h)
    except (ValueError, OSError, SystemExit, IndexError, AttributeError):
        ps_arm = dict(undefined)
    if z is not None:
        try:
            c, r = parse_trim(so / f"{RENDERED}.render.log")
            rend = load_strip(so / RENDERED / "meshes" / "ink")
            off = c * 10
            zz = z[r * 10 : r * 10 + rend.shape[0], off : off + rend.shape[1]]
            ps_rend = pixel_stats(zz, rend[: zz.shape[0], : zz.shape[1]])
        except (ValueError, OSError, SystemExit, IndexError, AttributeError):
            ps_rend = dict(undefined)
    print(
        f"\n  pixels, image half-pixel vs reference:    mean |d| {_fmt(ps_arm['mean_abs_diff'], '.2f')}  "
        f"p90 {_fmt(ps_arm['p90_abs_diff'], '.0f')}  r {_fmt(ps_arm['r'], '.4f')}"
    )
    print(
        f"  pixels, RENDERED half-pixel vs reference: mean |d| {_fmt(ps_rend['mean_abs_diff'], '.2f')}  "
        f"p90 {_fmt(ps_rend['p90_abs_diff'], '.0f')}  r {_fmt(ps_rend['r'], '.4f')}  (aligned {off} px)"
    )

    v, read = verdict(sd)
    print(f"\nVERDICT (sd {sd:.4f}; bands {LO} / {HI}): {v}\n  {read}")
    if a.json:
        Path(a.json).write_text(
            json.dumps(
                {
                    "sd_2048": float(sd),
                    "ink_ratio": ink_ratio,
                    "pixels_image": ps_arm,
                    "pixels_rendered": ps_rend,
                    "verdict": v,
                },
                indent=1,
                allow_nan=False,
            )
            + "\n"
        )
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
