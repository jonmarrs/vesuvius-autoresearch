"""Test whether the gap-expander fix changes recovered ink, BASE n=4 vs GAP n=3.

**Written 2026-09-02 while gap133s3 was still fitting and before either new outer
render existed.** It implements the rule in
`docs/preregistration/2026-09-02_gap_fix_ink_six_fits.md` and nothing else.

Two things it refuses to do, both of which would be easy and wrong:

* pool the two arms for the satisfaction quality gate. The arms are SUPPOSED to
  differ on satisfied_area -- that difference is finding 12 -- so a pooled gate
  would test the effect that defines the arms. Pooled, the seven fits span 0.0098
  against a 0.01 band and would scrape through by 0.0002. Gates are per arm.
* confuse the design's detectable effect with an observed bound. The registered
  CV gives the design estimate. The Welch interval describes the supplied fits.
"""

import argparse
import json
import math
import statistics
from pathlib import Path

from scipy import stats

METRICS = (
    "total_fg_pixels",
    "overall_fg_fraction",
    "overall_line_score",
    "overall_column_score",
)
PRIMARY = "total_fg_pixels"

# Fractions/scores in [0, 1], not percents: 35.0 for a 0.35 line score (or
# 84.0 for a 0.84 satisfied area) is corrupt input. Percent-scale satisfied
# areas all equal pool straight through the quality gate, whose spread is 0
# either way, and a percent-scale score mixed with fraction-scale siblings
# fabricates an arm difference in the secondary metrics.
FRACTION_METRICS = (
    "overall_fg_fraction",
    "overall_line_score",
    "overall_column_score",
    "satisfied_area_fraction",
)

BASE_ARMS = ("baseline01", "seed02", "seed03", "seed04")
GAP_ARMS = ("gap133", "gap133s2", "gap133s3")

QUALITY_BAND = 0.01  # within an arm, never pooled across arms
BASE_SAT_MAX = 0.8404  # the control gap133s3 should clear, from finding 12
ALPHA = 0.05
# SUPERSEDED CONSTANT -- do not copy into new code.
# The pinned tier's real seed CV is 0.0514 (df=18, reports/noise_floor_by_tier.md);
# this df=3 value understates the MDE by ~23%. Retained ONLY so this script still
# reproduces the MDE its registration promised. New studies must take the CV from
# scripts/measure_noise_floor.py for the tier they actually run on.
OUTER_CV = 0.0421


def detectable_effect(n_base: int, n_gap: int, cv: float = OUTER_CV) -> float:
    """Smallest relative difference this arm has ~80% power to see, two-sided."""
    se = cv * math.sqrt(1 / n_base + 1 / n_gap)
    return (stats.norm.ppf(1 - ALPHA / 2) + stats.norm.ppf(0.80)) * se


def welch(base: list[float], gap: list[float]) -> dict:
    mb, mg = statistics.mean(base), statistics.mean(gap)
    rel = (mg - mb) / mb
    vb, vg = statistics.variance(base), statistics.variance(gap)
    se = math.sqrt(vb / len(base) + vg / len(gap))
    if se == 0.0:
        # Both arms constant. Welch's df is 0/0 here, and a metric with no spread
        # supports no inference either way: say so rather than crash seven hours
        # of compute on a division, or emit a p-value the data cannot carry.
        return {
            "mean_base": mb,
            "mean_gap": mg,
            "rel_diff": rel,
            "ci": [float("nan"), float("nan")],
            "t": float("nan"),
            "p": float("nan"),
            "df": float("nan"),
            "degenerate": True,
        }
    t, p = stats.ttest_ind(gap, base, equal_var=False)
    # CI on the difference of means, Welch df, expressed relative to the base mean
    df = (vb / len(base) + vg / len(gap)) ** 2 / (
        (vb / len(base)) ** 2 / (len(base) - 1) + (vg / len(gap)) ** 2 / (len(gap) - 1)
    )
    crit = stats.t.ppf(1 - ALPHA / 2, df)
    lo, hi = ((mg - mb) - crit * se) / mb, ((mg - mb) + crit * se) / mb
    return {
        "mean_base": mb,
        "mean_gap": mg,
        "rel_diff": rel,
        "ci": [lo, hi],
        "t": float(t),
        "p": float(p),
        "df": df,
        "degenerate": False,
    }


def separation(base: list[float], gap: list[float]) -> str:
    """Assumption-free confirmatory check. Under the null every split of the fits into
    the two arms is equally likely, so one complete separation in a named direction has
    probability 1/C(n_base + n_gap, n_gap): 2.86% at 4 vs 3 (this study), 5% at 3 vs 3,
    1.19% at 3 vs 6, 0.108% at 6 vs 6. Callers pass their control first."""
    p = f"p={100 / math.comb(len(base) + len(gap), len(gap)):.3g}% one direction"
    if max(gap) < min(base):
        return f"COMPLETE, all GAP below all BASE ({p})"
    if min(gap) > max(base):
        return f"COMPLETE, all GAP above all BASE ({p})"
    return "none"


def quality_gate(rows: list[dict], arm: str) -> list[dict]:
    """Per arm. Pooling the arms here would test finding 12, not fit quality."""
    sats = [
        r["satisfied_area_fraction"] for r in rows if "satisfied_area_fraction" in r
    ]
    if sats and len(sats) != len(rows):
        # Partial satisfaction used to skip the gate for the whole arm, so
        # one missing json pooled an outlier the supplied jsons would have
        # dropped. No satisfaction at all is the registered optional case
        # and still skips; some-but-not-all is a broken input set.
        missing = [r["tag"] for r in rows if "satisfied_area_fraction" not in r]
        raise SystemExit(
            f"{arm}: satisfaction json supplied for only part of the arm "
            f"(missing {', '.join(missing)}); refusing to pool with the "
            "quality gate disabled"
        )
    if len(sats) < 2:
        print(
            f"  {arm}: quality gate SKIPPED, not every fit carried a satisfaction json"
        )
        return rows
    spread = max(sats) - min(sats)
    if spread <= QUALITY_BAND:
        print(
            f"  {arm}: satisfied_area spread {spread:.4f} <= {QUALITY_BAND} -> pooled"
        )
        return rows
    centre = statistics.median(sats)
    keep = [
        r for r in rows if abs(r["satisfied_area_fraction"] - centre) <= QUALITY_BAND
    ]
    dropped = [r["tag"] for r in rows if r not in keep]
    print(
        f"  {arm}: spread {spread:.4f} > {QUALITY_BAND}; NOT pooling {', '.join(dropped)}"
    )
    return keep


def load(spec: str) -> dict:
    tag, _, paths = spec.partition("=")
    mp, _, sp = paths.partition(",")
    m = json.loads(Path(mp).read_text())["summary"]
    row = {"tag": tag, **{k: m[k] for k in METRICS}}
    if sp:
        row["satisfied_area_fraction"] = json.loads(Path(sp).read_text())["summary"][
            "satisfied_area_fraction"
        ]
    for metric, value in row.items():
        if metric == "tag":
            continue
        # math.isfinite() raises OverflowError on an int beyond ~1.8e308,
        # and JSON parses a 400-digit integer literal as exactly that:
        # corrupt input must be refused by name, not crash the analysis.
        try:
            finite = type(value) in (int, float) and math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite or value < 0:
            raise SystemExit(f"{tag} needs a finite nonnegative {metric}")
        if metric in FRACTION_METRICS and value > 1:
            raise SystemExit(f"{tag} {metric} {value!r} is not a fraction in [0, 1]")
    return row


def compare_metric(
    metric: str, base: list[float], gap: list[float], *, required: bool
) -> dict:
    """Require a test for a prediction. Keep descriptive data for optional metrics."""
    if not any(base):
        reason = "zero baseline"
        result: dict = {
            "mean_base": 0,
            "mean_gap": statistics.mean(gap),
            "rel_diff": None,
        }
    else:
        result = welch(base, gap)
        if result["degenerate"]:
            reason = "zero variance in both arms"
        elif not all(
            math.isfinite(v)
            for v in (
                result["rel_diff"],
                result["p"],
                result["t"],
                result["df"],
                *result["ci"],
            )
        ):
            reason = "nonfinite Welch statistics"
        else:
            return result

    if required:
        raise SystemExit(f"{metric} has {reason}. No prediction can be scored.")
    if result["rel_diff"] is not None and not math.isfinite(result["rel_diff"]):
        result["rel_diff"] = None
    result.update(
        degenerate=True, ci=[None, None], t=None, p=None, df=None, reason=reason
    )
    return result


def report_metrics(base: list[dict], gap: list[dict], *, alpha: float) -> dict:
    """Report the same endpoints at the calling study's significance threshold."""
    results = {}
    print(
        f"\n{'metric':<24}{'BASE mean':>13}{'GAP mean':>13}{'rel':>9}{'p':>9}  verdict"
    )
    for metric in METRICS:
        control = [r[metric] for r in base]
        treatment = [r[metric] for r in gap]
        w = compare_metric(metric, control, treatment, required=metric == PRIMARY)
        if w["degenerate"]:
            verdict = "degenerate"
            rel = prob = "-"
            detail = f" ({w['reason']})"
        else:
            verdict = "not established"
            if w["p"] < alpha:
                verdict = "REDUCES" if w["rel_diff"] < 0 else "INCREASES"
            rel = f"{w['rel_diff']:.2%}"
            prob = f"{w['p']:.4f}"
            detail = " <- PRIMARY" if metric == PRIMARY else ""
        w["verdict"] = verdict
        w["separation"] = separation(control, treatment)
        results[metric] = w
        print(
            f"{metric:<24}{w['mean_base']:>13,.4g}{w['mean_gap']:>13,.4g}"
            f"{rel:>9}{prob:>9}  {verdict}{detail}"
        )
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arms", nargs="+", help="tag=metrics.json[,satisfaction.json]")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    rows = [load(s) for s in args.arms]
    tags = [r["tag"] for r in rows]
    if len(set(tags)) != len(tags):
        raise SystemExit(f"an arm was passed twice: {tags}")
    unknown = [t for t in tags if t not in BASE_ARMS + GAP_ARMS]
    if unknown:
        raise SystemExit(
            f"unregistered arm(s) {unknown}; registered are {BASE_ARMS + GAP_ARMS}"
        )

    base = [r for r in rows if r["tag"] in BASE_ARMS]
    gap = [r for r in rows if r["tag"] in GAP_ARMS]
    if len(base) < 2 or len(gap) < 2:
        raise SystemExit(f"need >=2 fits per arm, have BASE={len(base)} GAP={len(gap)}")

    print(
        f"{'fit':<12}{'arm':<6}{'sat':>8}{'total_fg':>12}{'fg_frac':>10}{'line':>8}{'col':>8}"
    )
    for r in base + gap:
        sa = r.get("satisfied_area_fraction")
        print(
            f"{r['tag']:<12}{'BASE' if r['tag'] in BASE_ARMS else 'GAP':<6}"
            f"{(f'{sa:.4f}' if sa is not None else '-'):>8}"
            f"{r['total_fg_pixels']:>12,.0f}{r['overall_fg_fraction']:>10.5f}"
            f"{r['overall_line_score']:>8.3f}{r['overall_column_score']:>8.3f}"
        )

    print(
        "\nquality gates, per arm (never pooled: the arms differ on satisfaction by design)"
    )
    base, gap = quality_gate(base, "BASE"), quality_gate(gap, "GAP")

    if len(base) < 2 or len(gap) < 2:
        raise SystemExit(
            f"need >=2 fits per arm after the quality gate, have BASE={len(base)} GAP={len(gap)}"
        )

    s3 = next((r for r in gap if r["tag"] == "gap133s3"), None)
    if s3 and "satisfied_area_fraction" in s3:
        ok = s3["satisfied_area_fraction"] > BASE_SAT_MAX
        print(
            f"\ncontrol: gap133s3 satisfied_area {s3['satisfied_area_fraction']:.4f} vs BASE max "
            f"{BASE_SAT_MAX} -> {'reproduces finding 12' if ok else 'DOES NOT reproduce finding 12, arm FLAGGED'}"
        )

    mde = detectable_effect(len(base), len(gap))
    print(
        f"\nn = {len(base)} BASE vs {len(gap)} GAP. Minimum detectable ink change at 80% power (design estimate): {mde:.1%}"
    )

    results = report_metrics(base, gap, alpha=ALPHA)
    p = results[PRIMARY]
    print(
        f"\nPRIMARY {PRIMARY}: rel {p['rel_diff']:.2%}, 95% CI {p['ci'][0]:.2%} to {p['ci'][1]:.2%}, "
        f"t={p['t']:.3f}, df={p['df']:.2f}, p={p['p']:.4f}"
    )
    print(f"  complete separation: {p['separation']}")
    print(
        f"\nregistered prediction: the difference of means is NEGATIVE -> "
        f"{'MET' if p['rel_diff'] < 0 else 'MISS, recorded as a miss'}"
    )
    if p["p"] >= ALPHA:
        print("  NULL READING: the ink change is not established at this power.")

    if args.out:
        Path(args.out).write_text(
            json.dumps(
                {
                    "base": [r["tag"] for r in base],
                    "gap": [r["tag"] for r in gap],
                    "mde": mde,
                    "results": results,
                },
                indent=1,
                allow_nan=False,
            )
            + "\n"
        )
        print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
