"""Fit-only noise floor: the within-seed CV with the flatten made deterministic.

Implements `docs/preregistration/2026-09-21_fit_only_noise_floor.md` and nothing
else. **Written while detfit_s4 was rendering, before any arm scored.**

The rule this file exists to enforce: **a positive CV is printed with its
chi-square interval.** At df=5 that interval spans roughly a factor of three,
and this project has quoted a point estimate three times (0.0125, 0.0263,
0.0536) only to watch the next arm land inside the interval it never printed.
The band is decided on the point estimate, as registered, with zero spread
marked explicitly when the interval is unavailable.

All six deterministic arms must record the registered Villa tree,
one shared render image and deterministic flattening.
"""

import argparse
import json
import statistics as st
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.fit_floor_stats import ci as cv_ci, fmt, fmt_mde, ink, mde_3v3
from scripts.spiral_fit_inputs import render_ids

RENDER_TREE = "be09a85035059fd83471b1632b5898c62f2c65b1"
ARMS = tuple(f"detfit_s{i}" for i in range(4, 10))
STOCK_TAGS = tuple(f"curbase_s{i}" for i in range(4, 10))
STOCK_CV = 0.0742  # the same six fits, stock flattens, df=5
LO, HI = 0.030, 0.055  # registered bands


def check_renders(root: Path) -> None:
    images = {}
    for arm in ARMS:
        sha, image_id = render_ids(root / arm, require_deterministic=True)
        if sha != RENDER_TREE:
            raise ValueError(f"{arm}/VILLA_SHA: expected {RENDER_TREE}, got {sha}")
        images[arm] = image_id
    if len(set(images.values())) != 1:
        raise ValueError(
            f"RENDER_IMAGE image_id differs across deterministic fits: {images}"
        )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    so = Path(a.spiral_out)

    try:
        det = {tag: ink(so, arm) for arm, tag in zip(ARMS, STOCK_TAGS, strict=True)}
        stock = {tag: ink(so, f"outer_{tag}") for tag in STOCK_TAGS}
        check_renders(so)
    except ValueError as exc:
        ap.error(str(exc))
    for tag, count in stock.items():
        if count == 0:
            ap.error(
                f"outer_{tag}: zero stock count makes the relative shift undefined"
            )

    vals = list(det.values())
    m = st.mean(vals)
    if m == 0:
        ap.error("zero mean deterministic ink makes the relative spread undefined")
    cv = st.stdev(vals) / m
    df = len(vals) - 1

    print("FIT-ONLY NOISE FLOOR: curbase_s4..s9 re-flattened deterministically\n")
    print(f"{'seed':<12}{'stock':>12}{'deterministic':>15}{'shift':>9}")
    shifts = []
    for tag in STOCK_TAGS:
        d = (det[tag] - stock[tag]) / stock[tag]
        shifts.append(d)
        print(f"{tag:<12}{stock[tag]:>12,}{det[tag]:>15,}{d:>+9.2%}")

    print(f"\n  deterministic-flatten CV  {fmt(cv, df)}")
    print(f"  registered stock CV       {fmt(STOCK_CV, df)}")
    interval = cv_ci(cv, df)
    if interval is not None:
        lo, hi = interval
        print(f"\n  The 95% interval at df={df} spans a factor of {hi / lo:.1f}.")

    if cv < LO:
        band, read = (
            "FLATTEN WAS MOST OF IT",
            (
                "3v3 fit comparisons become materially cheaper with FLATTEN_DETERMINISTIC=1."
            ),
        )
    elif cv <= HI:
        band, read = (
            "COMPARABLE",
            (
                "Fit RNG is comparable to the flatten. Deterministic mode helps but does not "
                "transform the design."
            ),
        )
    else:
        band, read = (
            "FIT RNG DOMINATES",
            ("The flatten's 3% was never the binding constraint on fit comparisons."),
        )
    if cv == 0:
        read = (
            "Zero observed variance cannot establish a noise floor for future designs."
        )
    print(f"\nBAND: {band}\n  {read}")
    print(
        f"registered prediction 1 ({LO}-{HI}): "
        f"{'MET' if LO <= cv <= HI else 'MISS, recorded as a miss'}"
    )

    highest = max(vals)
    leaders = [tag for tag, score in det.items() if score == highest]
    top = leaders[0] if len(leaders) == 1 else None
    if top is None:
        verdict = "TIE" if "curbase_s6" in leaders else "MISS"
        print(
            f"\n  tied top scorers: {', '.join(leaders)} (prediction 2 was curbase_s6 -> {verdict})"
        )
    else:
        print(
            f"\n  top deterministic scorer: {top}  "
            f"(prediction 2 was curbase_s6 -> {'MET' if top == 'curbase_s6' else 'MISS'})"
        )
    print(
        f"  mean det-vs-stock shift {st.mean(shifts):+.2%}, "
        f"signs {sum(s > 0 for s in shifts)}+ / {sum(s < 0 for s in shifts)}-  "
        f"(prediction 3: no particular sign)"
    )
    mde = mde_3v3(cv)
    if mde is None:
        print("\n  MDE at 3v3 unavailable (zero variance)")
    else:
        stock_mde = mde_3v3(STOCK_CV)
        assert stock_mde is not None  # The registered reference is positive.
        print(
            f"\n  MDE at 3v3 from this CV: {fmt_mde(mde)}  "
            f"(was {fmt_mde(stock_mde)} on stock)"
        )

    if a.json:
        Path(a.json).write_text(
            json.dumps(
                {
                    "cv": cv,
                    "ci": interval,
                    "df": df,
                    "stock_cv": STOCK_CV,
                    "band": band,
                    "det": det,
                    "stock": stock,
                    "top": top,
                    **({"tied_top": leaders} if top is None else {}),
                    "mde_3v3": mde,
                },
                indent=1,
            )
            + "\n"
        )
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
