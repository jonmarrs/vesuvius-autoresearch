"""Select fit runs for analyses that pair geometry with rendered ink."""

from collections.abc import Iterable
from pathlib import Path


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
