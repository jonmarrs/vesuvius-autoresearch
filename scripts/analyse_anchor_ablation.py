"""Anchor-count ablation: how many absolute winding anchors does READING need?

Implements the amended design and the 2026-09-13 endpoint correction in
`docs/preregistration/2026-09-12_anchor_ablation.md`.

The fit uses 50 of the 59 anchors in its z range. The ablated arms retain
10 with matched z coverage. Recovered ink alone decides the verdict.

The patch set is identical across arms, but absolute winding and patch fit
compete in the loss. Removing anchors can raise `satisfied_area_fraction`
without improving geometry. We report this secondary comparison separately.

**Every ablated arm must pass the winding-identity gate.** The strip is selected by
winding NAME, and thinning anchors could make w120 denote a different wrap.
An arm whose numbering shifted is comparing different papyrus, so it is
EXCLUDED and reported as excluded -- never silently dropped, and never used to
reselect the anchor count.

The design used the then-current tier's CV of 0.0125 instead of the pinned
tree's 0.0421. Later measurements superseded that estimate. See
`reports/noise_floor_by_tier.md`.
"""

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyse_gap_ink_arm import separation, welch  # noqa: E402

ALPHA = 0.05
INK = "total_fg_pixels"
GEOM = "satisfied_area_fraction"
SECONDARY = ("overall_fg_fraction", "overall_line_score", "overall_column_score")

# Tags match the dataset they use (spiral_s1_anchor10cov) and the pilot tag.
# The bare "anchor10" name belongs to the SUPERSEDED z-collapsed dataset and
# must not be reused, or an arm from the wrong dataset would analyse cleanly.
# Arm 1 keeps the tag of the fit that IS arm 1 -- anchor10cov_pilot, seed 1 on
# the coverage-matched dataset (preregistration amendment 2). Naming it
# "anchor10cov_s1" would mean passing a file whose path says "pilot" under a tag
# that does not, with nothing checking the two agreed. The honest tag is
# self-verifying, and the 3-arm count still refuses both being passed.
ABLATED_ARMS = ("anchor10cov_pilot", "anchor10cov_s2", "anchor10cov_s3")
BASELINE_ARMS = ("curbase_s1", "curbase_s2", "curbase_s3")
REQUIRED_ABLATED = 3
REQUIRED_BASELINE = 3

# reports/noise_floor_by_tier.md -- CURRENT tier, pooled within-arm, df=4.
# SUPERSEDED after this study: a third arm moved the current-tier pooled CV
# to 0.0263 (df=6), so the 2.9% MDE below was optimistic and the study
# actually bounded +/-10%. Kept because it is the value the registration
# used. reports/noise_floor_by_tier.md carries the retraction.
CURRENT_CV = 0.0125
# 59 anchors exist but 9 lie outside the fit's z-ROI and are never used;
# the manipulation is 50 -> 10. See the 2026-09-12 amendment.
N_ANCHORS_FULL = 50
N_ANCHORS_ABLATED = 10

PREDICTION = "NONE registered on either endpoint"


def load(spec: str) -> dict:
    tag, _, paths = spec.partition("=")
    mp, _, sp = paths.partition(",")
    m = json.loads(Path(mp).read_text())["summary"]
    row = {"tag": tag, INK: m[INK], **{k: m[k] for k in SECONDARY}}
    if sp:
        row[GEOM] = json.loads(Path(sp).read_text())["summary"][GEOM]
    for metric in (INK, GEOM):
        if metric in row:
            value = row[metric]
            # math.isfinite() raises OverflowError on an int beyond ~1.8e308,
            # and JSON parses a 400-digit integer literal as exactly that:
            # corrupt input must be refused by name, not crash the analysis.
            try:
                finite = type(value) in (int, float) and math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite or value < 0:
                raise SystemExit(f"{tag} needs a finite nonnegative {metric}")
    return row


def mde(n_a: int, n_b: int, cv: float = CURRENT_CV) -> float:
    return 2.802 * cv * (1 / n_a + 1 / n_b) ** 0.5


def relative_ci(base: list[float], abl: list[float], alpha: float = 0.05):
    """Welch confidence interval on the RELATIVE difference (abl - base) / base.

    The registration says a null is reported post-hoc as the interval the data
    actually exclude, not as the design-stage MDE. That instruction was written
    because `decoupling_does_not_cleanly_reproduce.md` published a bound of 9.6%
    -- computed from the wrong tier's CV -- for data that excluded +/-3%. An MDE
    describes what the design could have seen; only the interval describes what
    these numbers rule out.

    Implemented here so it is produced automatically rather than recomputed by
    hand next to the verdict, which is how the wrong bound got published.
    """
    import statistics as st

    try:
        from scipy import stats
    except ImportError:  # pragma: no cover
        return None
    n_a, n_b = len(base), len(abl)
    if n_a < 2 or n_b < 2:
        return None
    mb, ma = st.mean(base), st.mean(abl)
    vb, va = st.variance(base), st.variance(abl)
    se = (vb / n_a + va / n_b) ** 0.5
    if se == 0.0 or mb == 0.0:
        return None
    num = (vb / n_a + va / n_b) ** 2
    den = (vb / n_a) ** 2 / (n_a - 1) + (va / n_b) ** 2 / (n_b - 1)
    df = num / den if den else float("nan")
    tcrit = stats.t.ppf(1 - alpha / 2, df)
    d = ma - mb
    return {
        "rel": d / mb,
        "lo": (d - tcrit * se) / mb,
        "hi": (d + tcrit * se) / mb,
        "df": df,
    }


def verdict(ink: dict, geom: dict | None) -> tuple[str, str]:
    """Only recovered ink determines the registered verdict."""
    if ink["degenerate"]:
        raise SystemExit(
            f"{INK} has zero variance in both groups. No inference is possible."
        )
    if not math.isfinite(ink["p"]):
        raise SystemExit(f"{INK} has no finite Welch p-value.")
    ink_sig = ink["p"] < ALPHA
    if ink_sig and ink["rel_diff"] < 0:
        return "ANCHORS MATTER FOR READING", (
            f"cutting {N_ANCHORS_FULL} anchors to {N_ANCHORS_ABLATED} significantly "
            "REDUCED recovered ink. The hand-drawn annotations villa asks for are "
            "buying reading, and this quantifies how much."
        )
    if ink_sig and ink["rel_diff"] > 0:
        return "FEWER ANCHORS READ BETTER", (
            "cutting anchors significantly INCREASED recovered ink. Surprising, and "
            "the first thing to check is whether the retained anchors are better "
            "placed rather than fewer being better in itself."
        )
    return "NULL", (
        "No significant change in recovered ink was detected when cutting "
        f"{N_ANCHORS_FULL} anchors to {N_ANCHORS_ABLATED}. "
        "A nonzero effect remains possible."
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("arms", nargs="+", help="tag=metrics.json[,satisfaction.json]")
    ap.add_argument(
        "--excluded",
        nargs="*",
        default=[],
        help="arms excluded by the winding-identity gate; reported, not hidden",
    )
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    rows = [load(s) for s in args.arms]
    tags = [r["tag"] for r in rows]
    if len(set(tags)) != len(tags):
        raise SystemExit(f"an arm was passed twice: {tags}")
    known = ABLATED_ARMS + BASELINE_ARMS
    unknown = [t for t in tags if t not in known]
    if unknown:
        raise SystemExit(f"unregistered arm(s) {unknown}")

    abl = [r for r in rows if r["tag"] in ABLATED_ARMS]
    base = [r for r in rows if r["tag"] in BASELINE_ARMS]
    if len(abl) != REQUIRED_ABLATED or len(base) != REQUIRED_BASELINE:
        raise SystemExit(
            f"needs exactly {REQUIRED_ABLATED} ablated and {REQUIRED_BASELINE} "
            f"baseline arms, got {len(abl)} and {len(base)}. A partial sample is "
            "refused, not reported."
        )

    print(f"ANCHOR ABLATION {N_ANCHORS_FULL} -> {N_ANCHORS_ABLATED}, alpha = {ALPHA}.")
    if args.excluded:
        print(
            f"EXCLUDED by the winding-identity gate: {', '.join(args.excluded)} "
            "(numbering shifted; those arms compare different papyrus)"
        )
    print(f"\n{'arm':<16}{'satisfied_area':>16}{'total_fg':>14}")
    for r in abl + base:
        g = r.get(GEOM)
        print(
            f"{r['tag']:<16}{(f'{g:.4f}' if g is not None else '-'):>16}"
            f"{r[INK]:>14,.0f}"
        )

    if any(GEOM in r for r in rows):
        print(
            "  Removing anchors can raise patch satisfaction by relaxing a competing constraint."
        )
        print("  Higher satisfaction alone cannot establish better geometry.")

    m = mde(len(abl), len(base))
    print(
        f"\nn = {len(abl)} vs {len(base)}. Design-stage ink MDE at 80% power "
        f"was {m:.1%} (registered CV {CURRENT_CV})."
    )

    if not any(r[INK] for r in base):
        raise SystemExit(f"{INK} has a zero baseline. Relative change is undefined.")
    ink = welch([r[INK] for r in base], [r[INK] for r in abl])
    geom = None
    if all(GEOM in r for r in rows):
        if not any(r[GEOM] for r in base):
            print("  Patch comparison unavailable with a zero baseline.")
        else:
            geom = welch([r[GEOM] for r in base], [r[GEOM] for r in abl])
            if geom["degenerate"]:
                # Keep descriptive statistics while replacing the shared helper's NaNs.
                geom.update(t=None, p=None, df=None, ci=[None, None])
                print(
                    "  Patch inference unavailable with zero variance in both groups."
                )

    tag, why = verdict(ink, geom)

    print(f"\n{'endpoint':<30}{'BASELINE':>13}{'ABLATED':>13}{'rel':>9}{'p':>9}")
    print(
        f"{'ink  ' + INK:<30}{ink['mean_base']:>13,.4g}{ink['mean_gap']:>13,.4g}"
        f"{ink['rel_diff']:>9.2%}{ink['p']:>9.4f}"
    )
    if geom:
        p = "-" if geom["degenerate"] else f"{geom['p']:.4f}"
        print(
            f"{'patch ' + GEOM:<30}{geom['mean_base']:>13.4f}{geom['mean_gap']:>13.4f}"
            f"{geom['rel_diff']:>9.2%}{p:>9}"
        )
    print(
        f"  ink separation: {separation([r[INK] for r in base], [r[INK] for r in abl])}"
    )

    print(f"\nVERDICT: {tag}\n  {why}")
    if tag == "NULL":
        print(f"  NULL READING on ink: design-stage MDE was about {m:.1%}.")
        ci = relative_ci([r[INK] for r in base], [r[INK] for r in abl])
        if ci:
            print(
                f"  The data EXCLUDE any ink effect outside "
                f"[{ci['lo']:+.2%}, {ci['hi']:+.2%}] (Welch df={ci['df']:.1f})."
            )
            print("  QUOTE THAT INTERVAL, not the MDE: the MDE describes the design,")
            print("  the interval describes these numbers.")
    print(f"\nregistered prediction: {PREDICTION}")

    if args.out:
        Path(args.out).write_text(
            json.dumps(
                {
                    "alpha": ALPHA,
                    "mde": m,
                    "cv": CURRENT_CV,
                    "ink": ink,
                    "ink_relative_ci": relative_ci(
                        [r[INK] for r in base], [r[INK] for r in abl]
                    ),
                    "geometry": geom,
                    "verdict": tag,
                    "excluded_arms": args.excluded,
                    "n_anchors": [N_ANCHORS_FULL, N_ANCHORS_ABLATED],
                },
                indent=1,
                allow_nan=False,
            )
            + "\n"
        )
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
