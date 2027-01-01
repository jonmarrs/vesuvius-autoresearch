"""Shared cached prediction and crossing checks for finding 140's join studies."""

import json
from pathlib import Path

import afv_generator_seam_confirmation as sc
import afv_generator_zone_inputs as zi
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_RECORDS = {
    "scroll3": sc.RECORD_106,
    "confirm": ROOT / "reports/afv_generator_seam_confirmation.json",
}


def reference_count(group: str, cube: str) -> int:
    """Both studies saved one_main_fibers.npz from the same traces counted as written."""
    record = json.loads(REFERENCE_RECORDS[group].read_text())
    return record["cubes"][cube]["rows"]["one/main"]["written"]


def crossing_reference(path: Path, expected_count: int):
    """Load each NPZ member once. A slice must never silently truncate a fiber."""
    with np.load(path) as ref:
        points, offsets, family = ref["points"], ref["offsets"], ref["family"]
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or points.dtype.kind not in "fiu"
        or not np.isfinite(points).all()
        or expected_count <= 0
        or family.shape != (expected_count,)
        or family.dtype.kind not in "iu"
        or not np.isin(family, (0, 1)).all()
        or offsets.shape != (len(family) + 1,)
        or offsets.dtype.kind not in "iu"
        or offsets[0] != 0
        or offsets[-1] != len(points)
        or np.any(offsets[1:] <= offsets[:-1])
        or np.any(np.diff(offsets) < 2)
    ):
        raise SystemExit(f"gate failed: invalid single-block reference {path}")
    fibers = [points[a:b] for a, b in zip(offsets[:-1], offsets[1:], strict=True)]
    return fibers, family.tolist()


def cube_blocks(cli, cube, ct, fields):
    """Pin the actual arrays on first read and check each subsequent arm."""
    n = sc.size_of(cube)
    if ct.shape != (n,) * 3:
        raise SystemExit(f"gate failed: {cube} CT shape {ct.shape}")
    digests = {}

    def read_field(arm, i, sl):
        return zi.paired_field(fields / f"prob_{arm}_{i}.npy", ct[sl].shape, digests)

    blocks = sc.blocks_of(cli, "real", ct, read_field)
    if len(blocks) != 8:
        raise SystemExit("gate failed: expected eight cube crops")
    return n, blocks, digests


def field_problems(result, prior=None, *, prior_name="gate"):
    """Published rows predate digests. Compare predictions when the prior row has hashes."""
    key = "cube_fields_sha256"
    if key in result and not zi.valid_field_hashes(result[key], "real"):
        return ["invalid cube field hashes"]
    if prior is not None and key in prior:
        if not zi.valid_field_hashes(prior[key], "real"):
            return [f"invalid {prior_name} cube field hashes"]
        if result.get(key) != prior[key]:
            return [f"cube fields do not reproduce the {prior_name} inputs"]
    return []


def checked_hashes(digests):
    if not zi.valid_field_hashes(digests, "real"):
        raise SystemExit("gate failed: incomplete cube field hashes")
    return digests


def saved_cube_problems(results, *, allow_size_only=False, guard=None):
    """Recheck saved cube inputs before selecting a gate or computing its verdict."""
    problems = []
    for group, cubes in results.items():
        for cube, row in cubes.items():
            label = f"{group}/{cube}"
            if (row.get("set"), row.get("cube")) != (group, cube):
                problems.append(f"{label}: wrong cube or set")
                continue
            n = sc.size_of(cube)
            # The original stage-one rows recorded only the cube size.
            legacy = allow_size_only and "cube_fields_sha256" not in row
            if legacy and "block" in row:
                problems.append(f"{label}: missing cube field hashes")
            if row.get("size") != n or (not legacy and row.get("block") != n // 2):
                problems.append(f"{label}: wrong cube size or block size")
            prior = guard[group][cube] if guard is not None else None
            problems.extend(
                f"{label}: {problem}"
                for problem in field_problems(row, prior, prior_name="guard")
            )
    return problems
