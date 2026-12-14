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


def _render_fields(path: Path) -> list[str]:
    try:
        return path.read_text().split()
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{path}: cannot read render provenance: {exc}") from exc


def _unique_value(fields: list[str], prefix: str) -> str | None:
    """A repeated setting is usable only when all its values agree."""
    values = {
        field.removeprefix(prefix) for field in fields if field.startswith(prefix)
    }
    return values.pop() if len(values) == 1 else None


def read_scored_render(work: Path) -> dict:
    """Validate scorer counts before converting to the upstream reports' float format."""
    # Geometry-only scripts also import this module with just scripts/ on sys.path.
    from repro.spiral_render.artifacts import read_ink_count

    metrics = work / "ink_metric" / "metrics.json"
    try:
        ink = float(read_ink_count(metrics, allow_summary_only=True))
    except (OSError, ValueError, OverflowError) as exc:
        raise ValueError(
            f"{work.name}: cannot read ink count from {metrics}: {exc}"
        ) from exc

    fields = (work / "RENDER_IMAGE").read_text().split()
    return {
        "ink": ink,
        "villa_sha": (work / "VILLA_SHA").read_text().strip(),
        "image_id": _unique_value(fields, "image_id="),
        "flatten_deterministic": _unique_value(fields, "flatten_deterministic="),
    }


def _recorded_value(path: Path, fields: list[str], prefix: str = "") -> str:
    """Require one known value, allowing identical repeated records."""
    value = _unique_value(fields, prefix)
    # setup_workdir.sh writes "unknown" if Docker inspection fails.
    if value is None or value.lower() in ("", "unknown"):
        raise ValueError(
            f"{path}: missing, unknown or conflicting {prefix.rstrip('=') or 'revision'}"
        )
    return value


def render_ids(work: Path, *, require_deterministic: bool = False) -> tuple[str, str]:
    """Read one arm's Villa revision and image ID from its setup records."""
    tree = work / "VILLA_SHA"
    sha = _recorded_value(tree, _render_fields(tree))
    image = work / "RENDER_IMAGE"
    fields = _render_fields(image)
    image_id = _recorded_value(image, fields, "image_id=")
    if (
        require_deterministic
        and _recorded_value(image, fields, "flatten_deterministic=") != "1"
    ):
        raise ValueError(f"{image}: expected flatten_deterministic=1")
    return sha, image_id


def render_provenance(root: Path, arms: Iterable[str]) -> tuple[set[str], set[str]]:
    """Validate each arm before counting distinct trees and images across arms."""
    shas, images = set(), set()
    for arm in arms:
        sha, image_id = render_ids(root / arm)
        shas.add(sha)
        images.add(image_id)
    return shas, images
