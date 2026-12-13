"""Inputs for analyses that pair fit geometry with rendered ink."""

from collections.abc import Iterable
from pathlib import Path


def is_satisfied_area_fraction(value: object) -> bool:
    """Accept JSON numbers in [0, 1], excluding booleans even at the endpoints."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value <= 1
    )


def resolve_fit_dirs(
    root: Path, tags: Iterable[str], *, allow_missing: bool = False
) -> dict[str, Path]:
    """Require a unique directory per arm, including incomplete reruns in the count."""
    entries = list(root.iterdir())
    fits = {}
    for tag in tags:
        matches = [
            p for p in entries if p.name.endswith(f"-patch_{tag}") and p.is_dir()
        ]
        if allow_missing and not matches:
            continue
        if len(matches) != 1:
            raise ValueError(
                f"{tag}: expected one fit directory under {root}, found {len(matches)}"
            )
        fits[tag] = matches[0]
    return fits
