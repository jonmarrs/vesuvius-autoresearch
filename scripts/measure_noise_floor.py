"""Measure seed-to-seed noise in `total_fg_pixels`, per code tier, from the fits.

Every analysis script in this repo hardcodes `OUTER_CV = 0.0421`. That number is
real -- `reports/outer_winding_noise_floor.md`, and this script reproduces it
exactly from its own four fits -- but it carries **df = 3**, and a CV at df = 3
has a 95% CI spanning a factor of six. It has since been used to state the power
of studies on a *different* tree.

This replaces the constant with a measurement:

* **pooled WITHIN-ARM relative deviations**, so arms with different manipulations
  contribute their seed noise without their effects. This is the pooled-variance
  step of a one-way ANOVA, written out.
* **per tier**. Pinned villa-spiral `6847063f` and current villa are different
  instruments; `reports/corpus_is_on_superseded_code.md`. Pooling them would
  average a quiet instrument with a noisy one and describe neither.

Pooling the two tiers is **not offered**, for the reason `correlate_geometry_ink.py`
learned the hard way: an option to do the invalid thing eventually gets used.

Usage:  measure_noise_floor.py [--spiral-out DIR] [--json OUT]
"""

import argparse
import json
import statistics as st
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from repro.spiral_render.artifacts import read_ink_count  # noqa: E402

try:
    from scipy import stats
except ImportError:  # pragma: no cover
    stats = None

INK = "total_fg_pixels"
Z = 2.802  # two-sided 0.05, 80% power

# Arms grouped by the manipulation they share. Seeds WITHIN a group differ only
# by RNG, so their spread is noise; BETWEEN groups is signal and never pooled.
PINNED_GROUPS = {
    "baselines": ("baseline01", "seed02", "seed03", "seed04", "seed05", "seed06"),
    "gap133": ("gap133", "gap133s2", "gap133s3", "gap133s4", "gap133s5", "gap133s6"),
    "boot090": ("boot090s1", "boot090s2", "boot090s3"),
    "rand090": ("rand090s1", "rand090s2", "rand090s3"),
    "nosame": ("nosame_s1", "nosame_s2", "nosame_s3"),
    "strip090": ("strip090s1", "strip090s2", "strip090s3"),
}
CURRENT_GROUPS = {
    # SPLIT BY VILLA TREE, 2026-09-19. Nine curbase seeds exist and only these
    # first three were ever used, which is how the tier's CV came to be quoted as
    # 0.0124. s1-s3 were fitted 09-07/08 on submodule d8c5f488a; s4-s9 on 09-13/15,
    # AFTER the 09-11 13:22 bump to be09a8503 (their script header still says
    # d8c5f488a -- it was copied from s1 and is stale, the directory dates are the
    # reliable record). Their means differ by 4.91%, so pooling them as one group
    # would book a code difference as seed noise. (09-28: the split is the RENDER,
    # measured inert; one group gives 0.0556 vs 0.0536, so this choice is
    # immaterial -- reports/six_unused_seeds_double_the_current_floor.md. The
    # "stale" d8c5f488a header was in fact RIGHT about the fit.)
    # Kept as two groups: the pooled
    # WITHIN-group statistic is what the floor needs, and it takes both.
    "curbase_d8c5f488a": ("curbase_s1", "curbase_s2", "curbase_s3"),
    "curbase_be09a8503": (
        "curbase_s4",
        "curbase_s5",
        "curbase_s6",
        "curbase_s7",
        "curbase_s8",
        "curbase_s9",
    ),
    "nosamecur": ("nosamecur_s1", "nosamecur_s2", "nosamecur_s3"),
    # The anchor ablation's three arms, run (reports/anchor_ablation_verdict.md); a
    # group with fewer than two fits is skipped rather than counted.
    "anchor10cov": ("anchor10cov_pilot", "anchor10cov_s2", "anchor10cov_s3"),
}
TIERS = {"pinned": PINNED_GROUPS, "current": CURRENT_GROUPS}


# Cross-check against the single tier table. These groups and
# scripts/arm_tiers.py encode the same fact in two shapes, and the last time
# that fact lived in two places it drifted for three arms without anyone
# noticing (see arm_tiers.py). Checking at import makes a future divergence
# fail here, loudly, instead of silently skewing a correlation.
def _check_groups_against_tier_table() -> None:
    from arm_tiers import UnknownArm, tier_of

    for tier, groups in TIERS.items():
        for group, arms in groups.items():
            for arm in arms:
                try:
                    got = tier_of(arm)
                except UnknownArm as e:
                    raise SystemExit(f"{group}/{arm}: {e}") from None
                if got != tier:
                    raise SystemExit(
                        f"TIER DISAGREEMENT: measure_noise_floor puts {arm!r} in "
                        f"{tier!r}, arm_tiers.py says {got!r}. One is wrong; fix "
                        f"the table, do not paper over it."
                    )


_check_groups_against_tier_table()

# The published df=3 figure, kept so the script can show what it is replacing.
PUBLISHED_PINNED_CV = 0.0421


def load(spiral_out: str) -> dict[str, float]:
    out = {}
    for metrics in Path(spiral_out).glob("outer_*/ink_metric/metrics.json"):
        tag = metrics.parents[1].name.removeprefix("outer_")
        try:
            out[tag] = read_ink_count(metrics, allow_summary_only=True)
        except (OSError, ValueError) as exc:
            raise ValueError(f"{tag}: cannot read {INK} from {metrics}: {exc}") from exc
    return out


def pooled_cv(values_by_group: dict[str, list[float]]) -> tuple[float, int]:
    """Pooled within-group CV and its degrees of freedom.

    Relative deviations, so groups at different means contribute comparably --
    the current tier sits 68% higher than the pinned one on this metric.
    """
    devs: list[float] = []
    df = 0
    for group, v in values_by_group.items():
        if len(v) < 2:
            continue
        m = st.mean(v)
        if m == 0:
            raise ValueError(f"{group}: relative spread is undefined for zero mean ink")
        devs += [(x - m) / m for x in v]
        df += len(v) - 1
    if df == 0:
        raise ValueError("no group had two or more fits; nothing to estimate")
    return (sum(d * d for d in devs) / df) ** 0.5, df


def cv_ci(cv: float, df: int, alpha: float = 0.05) -> tuple[float, float] | None:
    """Chi-square CI. A CV is an interval, not a number -- the lesson of
    `outer_winding_noise_floor.md`, which resolved UNRESOLVED for exactly this."""
    if cv == 0 or stats is None:
        return None
    return (
        cv * (df / stats.chi2.ppf(1 - alpha / 2, df)) ** 0.5,
        cv * (df / stats.chi2.ppf(alpha / 2, df)) ** 0.5,
    )


def mde(cv: float, n_a: int, n_b: int) -> float:
    return Z * cv * (1 / n_a + 1 / n_b) ** 0.5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    try:
        D = load(args.spiral_out)
    except ValueError as exc:
        ap.error(str(exc))
    if not D:
        raise SystemExit(f"no metrics under {args.spiral_out}/outer_*/ink_metric/")

    estimates = {}
    for tier, groups in TIERS.items():
        by_group = {g: [D[t] for t in ts if t in D] for g, ts in groups.items()}
        by_group = {g: v for g, v in by_group.items() if len(v) >= 2}
        if not by_group:
            continue
        try:
            cv, df = pooled_cv(by_group)
        except ValueError as exc:
            ap.error(f"{tier}: {exc}")
        estimates[tier] = by_group, cv, df

    if not estimates:
        ap.error("no known group has two or more fits to estimate seed noise")

    # Only print estimates once every replicated group has passed validation.
    result: dict[str, Any] = {}
    for tier in TIERS:
        if tier not in estimates:
            print(f"{tier}: no group with two or more fits, skipped")
            continue
        by_group, cv, df = estimates[tier]
        ci = cv_ci(cv, df)
        row = {
            "cv": cv,
            "df": df,
            "ci95": ci,
            "n_fits": sum(len(v) for v in by_group.values()),
            "groups": {
                g: {"n": len(v), "mean": st.mean(v), "cv": st.stdev(v) / st.mean(v)}
                for g, v in by_group.items()
            },
            "mde_3v3": mde(cv, 3, 3) if cv > 0 else None,
        }
        result[tier] = row
        print(f"\n=== tier: {tier}  ({row['n_fits']} fits, {len(row['groups'])} arms)")
        print(f"{'arm':<14}{'n':>3}{'mean':>13}{'CV':>9}")
        for g, summary in row["groups"].items():
            print(
                f"{g:<14}{summary['n']:>3}{summary['mean']:>13,.0f}{summary['cv']:>9.4f}"
            )
        spread = f"  pooled within-arm CV {cv:.4f}  df={df}"
        if cv == 0:
            print(f"{spread}  zero variance, 95% CI and MDE unavailable")
            continue
        interval = (
            f"[{ci[0]:.4f}, {ci[1]:.4f}]"
            if ci is not None
            else "unavailable (requires SciPy)"
        )
        print(f"{spread}  95% CI {interval}")
        print(
            f"  -> smallest detectable relative effect at 3v3, 80% power: {row['mde_3v3']:.1%}"
        )

    if "pinned" in result:
        p = result["pinned"]
        print(
            f"\nthe hardcoded constant is {PUBLISHED_PINNED_CV:.4f} at df=3; this tier's "
            f"pooled estimate is {p['cv']:.4f} at df={p['df']}"
        )
        if p["mde_3v3"] is not None:
            print(
                f"  MDE at 3v3: hardcoded {mde(PUBLISHED_PINNED_CV, 3, 3):.1%} vs "
                f"measured {p['mde_3v3']:.1%}"
            )

    if {"pinned", "current"} <= result.keys():
        a, b = result["pinned"], result["current"]
        constant = [tier for tier in TIERS if result[tier]["cv"] == 0]
        if constant or stats is None:
            reason = (
                "zero variance in " + " and ".join(constant)
                if constant
                else "SciPy unavailable"
            )
            result["tier_comparison_unavailable"] = reason
            print(f"\nTier comparison unavailable: {reason}")
        else:
            F = (a["cv"] ** 2) / (b["cv"] ** 2)
            # Both tails can round just above 0.5 at the median.
            tail = min(
                stats.f.cdf(F, a["df"], b["df"]), stats.f.sf(F, a["df"], b["df"])
            )
            pv = min(2 * tail, 1.0)
            result["tier_comparison"] = {
                "F": F,
                "df": [a["df"], b["df"]],
                "p": pv,
                "ratio": a["cv"] / b["cv"],
            }
            print(
                f"\npinned/current: CV ratio {a['cv'] / b['cv']:.1f}x  "
                f"F({a['df']},{b['df']})={F:.2f}  p={pv:.4f}"
            )
            print(
                "  POST-HOC: noticed in the data, not registered. Reported as a "
                "refinement, never as a result."
            )

    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1, allow_nan=False) + "\n")
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
