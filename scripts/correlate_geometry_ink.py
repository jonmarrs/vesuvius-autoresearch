"""Across every scored fit we hold: does `satisfied_area` predict recovered ink?

Four pre-registered studies each found the two moving independently. This asks
the same question of the whole corpus at once, which is a different and stronger
form of the claim -- and, more usefully, bounds how large a relationship the data
can still hide.

**The headline is the interval, not the point estimate.** At n=24 a correlation
of -0.12 carries a 95% interval of roughly [-0.50, +0.30]. That is not "no
relationship": it excludes a STRONG POSITIVE one, which is precisely what a
usable guard would need (higher satisfaction should mean more ink). Reporting the
point estimate alone would overclaim in the direction we already believe, which
is the error this project keeps having to correct.

Deliberately observational. The arms differ in patch selection, config flags and
constraint sets, so this is a correlation across heterogeneous manipulations, not
a controlled comparison. Subgroups are printed for that reason.
"""

import argparse
import glob
import json
import math
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

ALL_FITS = "all fits in tier"
BASELINES = ("baseline01", "seed02", "seed03", "seed04", "seed05", "seed06")

# Fits come in two NON-COMPARABLE tiers. Current villa recovers 67.6% more ink
# than the pinned tree through a byte-identical scorer
# (reports/current_code_baseline.md), so pooling them manufactures a spread that
# is the code change rather than a relationship. Before this split the script
# silently reported 27 fits at "100% spread" and r = -0.090, an artefact.
# Tier membership lives in ONE place, scripts/arm_tiers.py. It used to be a local
# `CURRENT_TREE_PREFIXES` tuple here, and it DRIFTED: when the anchor study ran on
# current villa nobody updated the tuple, so three current-tier fits fell through
# the `else "pinned"` default and were pooled into the pinned correlation. That
# moved r from -0.121 to -0.008 and stretched the tier's ink range from
# 1.45-1.83M to 1.45-2.95M. An unknown arm now RAISES instead of defaulting.
from arm_tiers import (  # noqa: E402  (re-exported; callers import it here)
    TIERS,
    tier_of,
)
from spiral_fit_inputs import is_satisfied_area_fraction  # noqa: E402

from repro.spiral_render.artifacts import read_ink_count  # noqa: E402

__all__ = ["collect", "pearson", "tier_of"]


def collect(spiral_out):
    root = Path(spiral_out)
    rows = []
    for metrics in sorted(root.glob("outer_*/ink_metric/metrics.json")):
        tag = metrics.parents[1].name.removeprefix("outer_")
        fits = glob.glob(f"*patch_{glob.escape(tag)}/", root_dir=root)
        if not fits:
            continue
        if len(fits) != 1:
            raise ValueError(
                f"{tag}: expected one fit directory, found {len(fits)} under {root}"
            )
        sat = root / fits[0] / "satisfaction_metrics_fitted.json"
        if not sat.is_file():
            continue
        # Dropping a corrupt score would silently change the correlation sample.
        try:
            area = json.loads(sat.read_text())["summary"]["satisfied_area_fraction"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"{tag}: cannot read satisfied_area_fraction from {sat}"
            ) from exc
        if not is_satisfied_area_fraction(area):
            raise ValueError(
                f"{tag}: satisfied_area_fraction must be a number in [0, 1]"
            )
        try:
            ink = read_ink_count(metrics, allow_summary_only=True)
        except (OSError, ValueError) as exc:
            raise ValueError(
                f"{tag}: cannot read total_fg_pixels from {metrics}: {exc}"
            ) from exc
        rows.append({"tag": tag, "satisfied_area": area, "total_fg_pixels": ink})
    return rows


def pearson(xs, ys):
    if len(xs) < 2:
        return float("nan")
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys, strict=False))
    den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
    return num / den if den else float("nan")


def fisher_ci(r, n, z=1.96):
    """Fisher interval for n >= 4 and -1 < r < 1, otherwise None."""
    if n < 4 or not -1 < r < 1:
        return None
    zz = 0.5 * math.log((1 + r) / (1 - r))
    se = 1 / math.sqrt(n - 3)
    return math.tanh(zz - z * se), math.tanh(zz + z * se)


def subgroups(rows):
    return {
        ALL_FITS: rows,
        "seed-only baselines": [r for r in rows if r["tag"] in BASELINES],
        "patch-selection arms": [
            r for r in rows if r["tag"].startswith(("boot090", "rand090", "strip090"))
        ],
        "constraint-ablation arms": [r for r in rows if r["tag"].startswith("nosame_")],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    args = ap.parse_args()

    try:
        rows = collect(args.spiral_out)
    except ValueError as exc:
        ap.error(str(exc))
    if not rows:
        raise SystemExit(
            f"no scored fits with satisfaction found under {args.spiral_out}"
        )

    tiers = {t: [] for t in TIERS}  # every tier the table knows, so none can KeyError
    for r in rows:
        tiers[tier_of(r["tag"])].append(r)

    print(f"{len(rows)} fits with both endpoints, in NON-COMPARABLE TIERS.")
    print(
        "  Current villa recovers 67.6% more ink than the pinned tree through a\n"
        "  byte-identical scorer, so a POOLED correlation is an artefact and is\n"
        "  deliberately not computed."
    )

    for tier in TIERS:
        trows = tiers[tier]
        if not trows:
            continue
        inks = [x["total_fg_pixels"] for x in trows]
        print(
            f"\n=== {tier} tree: {len(trows)} fits, "
            f"ink {min(inks):,.0f} .. {max(inks):,.0f} ==="
        )
        print(f"  {'group':<26}{'n':>4}{'r':>9}{'95% CI':>22}")
        tier_ci = None
        for name, g in subgroups(trows).items():
            if len(g) < 3:
                continue
            r = pearson(
                [x["satisfied_area"] for x in g], [x["total_fg_pixels"] for x in g]
            )
            ci = fisher_ci(r, len(g))
            if name == ALL_FITS:
                tier_ci = ci
            estimate = f"{r:.3f}" if math.isfinite(r) else "n/a"
            if ci is not None:
                interval = f"[{ci[0]:+.2f}, {ci[1]:+.2f}]"
            elif not math.isfinite(r):
                interval = "undefined correlation"
            elif len(g) < 4:
                interval = "n too small for a CI"
            else:
                interval = "no finite Fisher CI"
            print(f"  {name:<26}{len(g):>4}{estimate:>9}{interval:>22}")
        if tier_ci is not None:
            print(
                f"  a guard needs a meaningfully POSITIVE r; this tier tops out "
                f"at {tier_ci[1]:+.2f}"
            )
        elif len(trows) < 4:
            print("  too few fits in this tier for a tier-level interval")
        else:
            print("  no tier-level bound available")

    print(
        "\n  Observational across heterogeneous manipulations -- not a controlled "
        "comparison."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
