"""Shared inputs and uncertainty reporting for the fit-only floor studies."""

import math
from pathlib import Path

from scipy import stats

from repro.spiral_render.artifacts import read_ink_count


def ink(so: Path, arm: str) -> int:
    p = so / arm / "ink_metric" / "metrics.json"
    try:
        return read_ink_count(p, allow_summary_only=True)
    except FileNotFoundError as exc:
        raise ValueError(f"{arm} not scored. A partial sample is refused.") from exc
    except (OSError, ValueError) as exc:
        raise ValueError(f"{arm}: cannot read ink count: {exc}") from exc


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
