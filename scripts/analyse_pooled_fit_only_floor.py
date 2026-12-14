"""Pooled fit-only noise floor across three current-tier configs.

Implements `docs/preregistration/2026-09-22_pooled_fit_only_floor.md`. **Written
while detfit_ns1 was still flattening**, before any arm of this study scored.

Why pooled WITHIN-group and not a CV of all twelve: the three configs sit at
different means and answer different manipulations, so between-group spread is
signal. Pooling relative deviations within each group is the one-way ANOVA step
written out, the same estimator `measure_noise_floor.py` uses.

Two rules this file enforces structurally:

* **Each positive pooled CV is printed with its chi-square interval.** At df=9 that
  interval still spans 2.65x. Three published floors were retracted after being
  quoted as bare point estimates.
* **The failure branch refuses to pool across instruments.** If the twelve arms
  do not share one VILLA_SHA and one RENDER_IMAGE image_id, no pooled figure is
  emitted -- a floor pooled across instruments is not a floor.
"""

import argparse
import json
import math
import statistics as st
import sys
from fractions import Fraction
from pathlib import Path

from scipy import stats

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repro.spiral_render.artifacts import read_ink_count
from scripts.spiral_fit_inputs import render_provenance

GROUPS = {
    "curbase": [f"detfit_s{i}" for i in range(4, 10)],
    "nosamecur": ["detfit_ns1", "detfit_ns2", "detfit_ns3"],
    "anchor10cov": ["detfit_an1", "detfit_an2", "detfit_an3"],
}
STOCK = {
    "curbase": [f"outer_curbase_s{i}" for i in range(4, 10)],
    "nosamecur": [f"outer_nosamecur_s{i}" for i in (1, 2, 3)],
    "anchor10cov": [
        "outer_anchor10cov_pilot",
        "outer_anchor10cov_s2",
        "outer_anchor10cov_s3",
    ],
}
LO, HI = 0.055, 0.075  # registered band boundaries
PRED_LO, PRED_HI = 0.040, 0.075  # registered prediction 1


def ink(so: Path, arm: str) -> int:
    p = so / arm / "ink_metric" / "metrics.json"
    try:
        return read_ink_count(p, allow_summary_only=True)
    except FileNotFoundError as exc:
        raise ValueError(f"{arm} not scored. A partial sample is refused.") from exc
    except (OSError, ValueError) as exc:
        raise ValueError(f"{arm}: cannot read ink count: {exc}") from exc


def provenance(so: Path, arms: list[str]) -> tuple[set[str], set[str]]:
    return render_provenance(so, arms)


def pooled_cv(
    by_group: dict[str, list[int]], series: str = "fit-only"
) -> tuple[float, int]:
    if not by_group:
        raise ValueError(f"{series}: no groups to pool")
    devs, df = [], 0
    for group, v in by_group.items():
        if len(v) < 2:
            raise ValueError(f"{series} {group}: at least two scores are required")
        m = st.mean(v)
        if m == 0:
            raise ValueError(
                f"{series} {group}: relative spread is undefined for zero mean ink"
            )
        devs += [(x - m) / m for x in v]
        df += len(v) - 1
    return (sum(d * d for d in devs) / df) ** 0.5, df


def squared_cv(counts: list[int]) -> Fraction:
    """Rank validated groups by exact sample CV² so rescaling preserves ties."""
    n, total = len(counts), sum(counts)
    # Each relative deviation is (n * x - total) / total.
    return Fraction(sum((n * x - total) ** 2 for x in counts), (n - 1) * total**2)


def ci(cv: float, df: int, alpha: float = 0.05) -> tuple[float, float] | None:
    if cv == 0:
        return None
    return (
        cv * math.sqrt(df / stats.chi2.ppf(1 - alpha / 2, df)),
        cv * math.sqrt(df / stats.chi2.ppf(alpha / 2, df)),
    )


def fmt_cv(value: float) -> str:
    """Keep small positive spreads distinguishable from zero."""
    return f"{value:.3g}" if 0 < value < 0.0001 else f"{value:.4f}"


def fmt(cv: float, df: int) -> str:
    interval = ci(cv, df)
    if interval is None:
        return f"0.0000  [95% CI unavailable (zero variance)]  df={df}"
    lo, hi = interval
    return f"{fmt_cv(cv)}  [95% CI {fmt_cv(lo)}, {fmt_cv(hi)}]  df={df}"


def mde_3v3(cv: float) -> float | None:
    return 2.802 * cv * math.sqrt(2 / 3) if cv > 0 else None


def fmt_mde(value: float) -> str:
    return f"{100 * value:.3g}%" if value < 0.001 else f"{value:.1%}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    so = Path(a.spiral_out)
    all_arms = [x for g in GROUPS.values() for x in g]

    try:
        shas, imgs = provenance(so, all_arms)
    except ValueError as exc:
        print(f"VERDICT: NOT POOLED -- {exc}")
        return 1
    print("POOLED FIT-ONLY FLOOR: three configs, flatten held deterministic\n")
    print(
        f"  provenance: {len(shas)} distinct VILLA_SHA, {len(imgs)} distinct image_id"
    )
    if len(shas) != 1 or len(imgs) != 1:
        print("\nVERDICT: NOT POOLED -- the arms do not share one instrument.")
        print(
            "  A floor pooled across instruments is not a floor. Registered failure branch."
        )
        return 1
    # Check both series before any row of the comparison can be published.
    try:
        det = {g: [ink(so, x) for x in arms] for g, arms in GROUPS.items()}
        stock = {g: [ink(so, x) for x in arms] for g, arms in STOCK.items()}
        cv, df = pooled_cv(det, "fit-only")
        scv, sdf = pooled_cv(stock, "stock")
    except ValueError as exc:
        print(f"VERDICT: NOT POOLED -- {exc}")
        return 1
    print("  -> one tree, one image: pooling is legitimate\n")

    print(f"{'group':<14}{'n':>3}{'det mean':>13}{'det CV':>9}{'stock CV':>10}")
    for g in GROUPS:
        d, s = det[g], stock[g]
        print(
            f"{g:<14}{len(d):>3}{st.mean(d):>13,.0f}"
            f" {fmt_cv(st.stdev(d) / st.mean(d)):>8} {fmt_cv(st.stdev(s) / st.mean(s)):>9}"
        )

    print(f"\n  POOLED fit-only CV   {fmt(cv, df)}")
    print(f"  pooled stock CV      {fmt(scv, sdf)}   (same twelve fits)")
    curbase_cv = st.stdev(det["curbase"]) / st.mean(det["curbase"])
    print(f"  curbase alone        {fmt(curbase_cv, 5)}")

    if cv < LO:
        band, read = (
            "CURBASE WAS UNREPRESENTATIVE",
            (
                "The tier floor is better than 20%. Quote the pooled figure for current-tier designs."
            ),
        )
    elif cv <= HI:
        band, read = (
            "BETWEEN",
            (
                "The tier sits between the quiet groups and curbase; curbase-based designs were "
                "conservative. Quote the pooled figure."
            ),
        )
    else:
        band, read = (
            "CURBASE WAS REPRESENTATIVE",
            (
                "~20% at 3v3 stands as the current-tier floor. Fit comparisons are expensive, full stop."
            ),
        )
    if cv == 0:
        read = (
            "Zero observed variance cannot establish a noise floor for future designs."
        )
    print(f"\nBAND: {band}\n  {read}")
    met = PRED_LO <= cv <= PRED_HI
    print(
        f"registered prediction 1 ({PRED_LO}-{PRED_HI}): "
        f"{'MET' if met else 'MISS, recorded as a miss'}"
    )

    spreads = {g: squared_cv(counts) for g, counts in det.items()}
    highest = max(spreads.values())
    leaders = sorted(g for g, spread in spreads.items() if spread == highest)
    noisiest = leaders[0] if len(leaders) == 1 else None
    if noisiest is None:
        verdict = "TIE" if "curbase" in leaders else "MISS"
        prediction = f"{verdict} -- highest CV shared by {', '.join(leaders)}"
    else:
        prediction = "MET" if noisiest == "curbase" else f"MISS -- {noisiest} is"
    print(f"prediction 2 (curbase stays noisiest): {prediction}")
    print(
        "prediction 3: significance WITHHELD by registration; df=2 groups establish nothing."
    )

    mde = mde_3v3(cv)
    if mde is None:
        print("\n  MDE at 3v3 unavailable (zero variance)")
    else:
        baseline = mde_3v3(curbase_cv)
        comparison = (
            f"  (curbase alone gave {fmt_mde(baseline)})"
            if baseline is not None
            else ""
        )
        print(f"\n  MDE at 3v3 from the pooled CV: {fmt_mde(mde)}{comparison}")

    if a.json:
        Path(a.json).write_text(
            json.dumps(
                {
                    "pooled_cv": cv,
                    "ci": ci(cv, df),
                    "df": df,
                    "stock_pooled_cv": scv,
                    "band": band,
                    "prediction1_met": met,
                    "noisiest": noisiest,
                    **({"tied_noisiest": leaders} if noisiest is None else {}),
                    "mde_3v3": mde,
                    "det": det,
                    "stock": stock,
                },
                indent=1,
            )
            + "\n"
        )
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
