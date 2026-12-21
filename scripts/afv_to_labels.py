"""Turn an Automated Fiber Volume (.afv, villa volume-cartographer/docs/fiber-collections.md) into an instance labelling
ScrollGT can score.

An .afv stores each fiber as a polyline in native L0 XYZ voxels, split into blocks of at most 256 segments that share
their boundary point. ScrollGT scores a (Z, Y, X) integer labelling, 0 = background. Each polyline is sampled every
`step` voxels; each sampled voxel takes the id of the fiber whose sample lies nearest its centre (ties: lower fiber
id). ScrollGT's tolerance then grows the labelling by nearest-label, so a thin centreline is a valid entrant.

Optionally an affine (4x4, native XYZ -> cube frame XYZ) and a translation are applied before the cube origin is
subtracted, for collections on another scan of the same scroll.

Usage: .venv/bin/python scripts/afv_to_labels.py AFV --origin-zyx Z Y X --size N --out labels.npy
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from itertools import groupby
from operator import itemgetter
from pathlib import Path

import numpy as np


def _check_native_frame(
    con: sqlite3.Connection, path: Path, expected_coordinate_space: str | None
) -> None:
    """Check the coordinate declarations needed for native AFV import."""
    space = "vc_open_data_coordinate_space"
    if expected_coordinate_space is not None and (
        not isinstance(expected_coordinate_space, str)
        or not expected_coordinate_space.strip()
    ):
        raise ValueError("expected_coordinate_space must be a nonblank string")
    values = dict(
        con.execute("SELECT key, value FROM metadata WHERE key IN ('frame', 'root')")
    )
    for section in ("frame", "root"):
        fields = json.loads(values.get(section, "null"))
        if not isinstance(fields, dict):
            raise ValueError(f"{path}: expected a JSON object for {section}")
        if expected_coordinate_space is not None and (
            section == "frame" or space in fields
        ):
            if fields.get(space) != expected_coordinate_space:
                raise ValueError(
                    f"{path}: expected {section}.{space} = {expected_coordinate_space!r}"
                )
        for key, expected in (
            ("vc_open_data_source_coordinate_level", 0),
            ("vc_open_data_source_coordinate_scale_factor", 1),
        ):
            value = fields.get(key, expected)
            if isinstance(value, bool) or value != expected:
                raise ValueError(f"{path}: expected {section}.{key} = {expected}")
        if section == "root":
            scale = fields.get("scale", 1)
            if isinstance(scale, bool) or scale != 1:
                raise ValueError(f"{path}: expected root.scale = 1")
            for key, declaration in (
                ("coordinate_order", "XYZ"),
                ("coordinate_units", "voxel"),
            ):
                if fields.get(key) != declaration:
                    raise ValueError(f"{path}: expected root.{key} = {declaration}")


def _block_points(blob: bytes, fid: int, first: int) -> np.ndarray:
    # Each block stores 1–256 segments as little-endian float64 XYZ vertices.
    if not isinstance(blob, bytes) or len(blob) % 24 or not 2 <= len(blob) // 24 <= 257:
        raise ValueError(f"fiber {fid}: invalid block size at segment {first}")
    p = np.frombuffer(blob, dtype="<f8").reshape(-1, 3)
    if not np.isfinite(p).all():
        raise ValueError(f"fiber {fid}: nonfinite coordinates at segment {first}")
    return p


def _checked_blocks(fid: int, expected: int, rows):
    """Check continuity and count while yielding each shared endpoint only once."""
    segments = 0
    previous = None
    for first, points in rows:
        if first != segments:
            raise ValueError(
                f"fiber {fid}: expected first_segment {segments}, got {first}"
            )
        if previous is not None and not np.array_equal(previous, points[0]):
            raise ValueError(f"fiber {fid}: mismatched shared point at segment {first}")
        yield points if previous is None else points[1:]
        previous = points[-1]
        segments += len(points) - 1
    if previous is None or segments + 1 != expected:
        raise ValueError(f"fiber {fid}: blocks disagree with point_count {expected}")


def _indexed_blocks(rows):
    for fid, _, bid, first, blob, *bounds in rows:
        if bid is None:  # The declared fiber has no blocks.
            continue
        if None in bounds:
            raise ValueError(f"block {bid}: missing spatial bounds")
        points = _block_points(blob, fid, first)
        # SQLite RTree rounds outward to float32. Containment is sufficient.
        if not (np.all(points >= bounds[:3]) and np.all(points <= bounds[3:])):
            raise ValueError(f"block {bid}: spatial bounds exclude vertices")
        yield first, points


def _verify_block_index(con: sqlite3.Connection) -> None:
    """Start from declared fibers so deleting both a block and its box cannot hide it."""
    orphan = con.execute(
        "SELECT b.id FROM blocks b LEFT JOIN fibers f ON f.id = b.fiber_id "
        "WHERE f.id IS NULL LIMIT 1"
    ).fetchone()
    if orphan:
        raise ValueError(f"block {orphan[0]}: missing fiber declaration")
    rows = con.execute(
        "SELECT f.id, f.point_count, b.id, b.first_segment, b.points, "
        "r.min_x, r.min_y, r.min_z, r.max_x, r.max_y, r.max_z "
        "FROM fibers f LEFT JOIN blocks b ON b.fiber_id = f.id "
        "LEFT JOIN block_bounds r ON r.id = b.id ORDER BY f.id, b.first_segment"
    )
    fibers = points = 0
    for (fid, expected), blocks in groupby(rows, key=itemgetter(0, 1)):
        fibers += 1
        for part in _checked_blocks(fid, expected, _indexed_blocks(blocks)):
            points += len(part)

    # A path removed along with all its blocks leaves no join rows to check.
    # Older collections may lack these exporter totals.
    counts = {"fiber_count": fibers, "point_count": points}
    for key, raw in con.execute(
        "SELECT key, value FROM metadata WHERE key IN ('fiber_count', 'point_count')"
    ):
        try:
            declared = json.loads(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid AFV metadata {key}") from exc
        if type(declared) is not int or declared < 0:
            raise ValueError(f"AFV metadata {key} must be a nonnegative integer")
        if declared != counts[key]:
            raise ValueError(
                f"AFV metadata {key} declares {declared}, verified {counts[key]}"
            )


def read_afv(
    path: Path,
    bbox_xyz: tuple[np.ndarray, np.ndarray] | None = None,
    *,
    require_native_frame: bool = False,
    verify_block_index: bool = False,
    expected_coordinate_space: str | None = None,
) -> dict[int, np.ndarray]:
    """fiber id -> (N, 3) float64 XYZ polyline. With bbox_xyz=(lo, hi), only fibers with a block intersecting it.

    expected_coordinate_space implies native frame checks and requires an exact frame ID
    match. If root also declares a coordinate space it must agree.
    verify_block_index checks every declared path, spatial bounds and any exported
    fiber_count and point_count totals before selection.
    """
    con = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    try:
        if con.execute("PRAGMA application_id").fetchone()[0] != 0x56434643:
            raise ValueError(f"{path}: not an Automated Fiber Volume (application_id)")
        if con.execute(
            "SELECT value FROM metadata WHERE key = 'complete'"
        ).fetchone() != ("true",):
            raise ValueError(f"{path}: incomplete .afv")
        if require_native_frame or expected_coordinate_space is not None:
            _check_native_frame(con, path, expected_coordinate_space)
        if verify_block_index:
            _verify_block_index(con)
        if bbox_xyz is None:
            selected = con.execute("SELECT id, point_count FROM fibers ORDER BY id")
        else:
            # Python floats: sqlite3 binds a numpy integer as a BLOB, and the RTree comparison then silently
            # matches nothing.
            lo, hi = ([float(v) for v in np.asarray(b, dtype=float)] for b in bbox_xyz)
            selected = con.execute(
                "SELECT DISTINCT b.fiber_id, f.point_count FROM block_bounds r JOIN blocks b ON b.id = r.id "
                "LEFT JOIN fibers f ON f.id = b.fiber_id WHERE r.max_x >= ? AND "
                "r.min_x <= ? AND r.max_y >= ? AND r.min_y <= ? AND r.max_z >= ? AND r.min_z <= ? ORDER BY b.fiber_id",
                (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))  # fmt: skip
        out = {}
        for fid, expected in selected:
            rows = con.execute(
                "SELECT first_segment, points FROM blocks WHERE fiber_id = ? ORDER BY first_segment",
                (fid,),
            )
            blocks = ((first, _block_points(blob, fid, first)) for first, blob in rows)
            out[int(fid)] = np.concatenate(list(_checked_blocks(fid, expected, blocks)))
        return out
    finally:
        con.close()


def to_cube_zyx(
    xyz: np.ndarray,
    origin_zyx,
    affine: np.ndarray | None = None,
    shift_zyx=(0.0, 0.0, 0.0),
    *,
    require_inside_zyx: tuple[int, int, int] | None = None,
) -> np.ndarray:
    """Native XYZ -> cube-local ZYX: optional affine (to the cube's frame), minus a translation, minus the origin.

    For paths generated entirely inside one crop, supply its shape as
    require_inside_zyx to reject out-of-frame points before fitting.
    Regional queries can legitimately return paths crossing the boundary.
    """
    if affine is not None:
        xyz = xyz @ affine[:3, :3].T + affine[:3, 3]
    local = xyz[:, ::-1] - np.asarray(shift_zyx, float) - np.asarray(origin_zyx, float)
    if require_inside_zyx is not None:
        shape = np.asarray(require_inside_zyx)
        if shape.shape != (3,) or shape.dtype.kind not in "iu" or np.any(shape <= 0):
            raise ValueError("expected a positive integer ZYX crop shape")
        if local.shape != (len(xyz), 3) or not np.all((local >= 0) & (local < shape)):
            raise ValueError("fiber has coordinates outside the expected ZYX crop")
    return local


def rasterize(
    fibers_zyx: dict[int, np.ndarray], shape, step: float = 0.25
) -> np.ndarray:
    """Thin centreline labelling: label = 1 + rank of the fiber id; nearest sample wins a voxel, ties to the lower id."""
    vox, dist, lab = [], [], []
    for rank, fid in enumerate(sorted(fibers_zyx)):
        p = fibers_zyx[fid]
        if len(p) == 0:
            continue
        seg = np.diff(p, axis=0)
        n = np.maximum(np.ceil(np.linalg.norm(seg, axis=1) / step).astype(int), 1)
        t = np.concatenate([np.arange(k) / k for k in n]) if len(n) else np.zeros(0)
        start = np.repeat(p[:-1], n, axis=0)
        samples = np.concatenate(
            [start + np.repeat(seg, n, axis=0) * t[:, None], p[-1:]]
        )
        idx = np.rint(samples).astype(np.int64)
        ok = np.all((idx >= 0) & (idx < np.asarray(shape)), axis=1)
        vox.append(idx[ok])
        dist.append(np.linalg.norm(samples[ok] - idx[ok], axis=1))
        lab.append(np.full(int(ok.sum()), rank + 1, dtype=np.int64))
    out = np.zeros(shape, dtype=np.int32)
    if not vox:
        return out
    v, d, lb = np.concatenate(vox), np.concatenate(dist), np.concatenate(lab)
    flat = np.ravel_multi_index(v.T, shape)
    order = np.lexsort((lb, d, flat))  # by voxel, then distance, then label
    flat, lb = flat[order], lb[order]
    first = np.ones(len(flat), bool)
    first[1:] = flat[1:] != flat[:-1]
    out.ravel()[flat[first]] = lb[first]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("afv", type=Path)
    ap.add_argument("--origin-zyx", type=float, nargs=3, required=True)
    ap.add_argument("--size", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument(
        "--require-native-frame",
        action="store_true",
        help="Check native L0 XYZ voxel metadata before scoring files destined for Villa's object store.",
    )
    ap.add_argument(
        "--expected-coordinate-space",
        help="Require a native frame matching the target CT coordinate space before scoring.",
    )
    ap.add_argument(
        "--verify-block-index",
        action="store_true",
        help="Check all fibers, block bounds and available export totals before selection.",
    )
    args = ap.parse_args()
    shape = (args.size,) * 3
    o = np.asarray(args.origin_zyx)[::-1]
    fibers = read_afv(
        args.afv,
        (o - 2, o + args.size + 2),
        require_native_frame=args.require_native_frame,
        verify_block_index=args.verify_block_index,
        expected_coordinate_space=args.expected_coordinate_space,
    )
    labels = rasterize(
        {k: to_cube_zyx(v, args.origin_zyx) for k, v in fibers.items()}, shape
    )
    np.save(args.out, labels)
    print(f"{len(fibers)} fibers near the cube; {int((labels > 0).sum())} labelled voxels; "
          f"{len(np.unique(labels)) - 1} instances")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
