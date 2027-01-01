"""Ink decision shared by the September 6 and 11 same-winding ablations.

Both registrations use a two-sided Welch test on recovered ink. Each
study keeps its own arms, design estimate and geometry prediction.
"""

import math

ALPHA = 0.05
INK = "total_fg_pixels"


def verdict(ink: dict) -> tuple[str, str]:
    """The registered rule. Geometry is deliberately not an input to it."""
    if ink["degenerate"]:
        raise SystemExit(
            f"{INK} has zero variance in both groups. No inference is possible."
        )
    if not math.isfinite(ink["p"]):
        raise SystemExit(f"{INK} has no finite Welch p-value.")
    if ink["p"] >= ALPHA:
        return "NULL", (
            "Removing 5,413 same-winding constraints produced no statistically "
            "significant change in recovered ink. A nonzero effect remains possible."
        )
    if ink["rel_diff"] < 0:
        return "CONSTRAINTS HELP READING", (
            "removing them costs ink: the constraints earn their cost on the endpoint "
            "that matters, validating villa's emphasis with reading rather than "
            "geometry. This is a MISS against my registered prediction."
        )
    return "REMOVING THEM HELPS", (
        "ink rose when constraints were removed. Surprising; needs a mechanism "
        "before it is believed, and is a MISS against my registered prediction."
    )
