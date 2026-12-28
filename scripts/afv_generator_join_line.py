"""Finding 140, addendum 10: the trim's join line at 0.8 voxels, measured against main and addendum 9's crossing gate.

The owner's local villa branch `fiber-trim-join-identity` at `a3ada154c` (on `b8b66c13d`, the crossing gate) lowers
`JOIN_MEDIAN` from 1 voxel to 0.8 and changes nothing else in `stitch.py`. Two arms on addendum 2's cached fields, as
addendum 9's stage 2 ran its three: `main` (must equal addendum 9's main row, its switch count included) and `line`.
The gate's rows are addendum 9's, not rerun. Described beside the verdict: the written fibers that switch annotated
fibers, as addendum 9 counts them.

Usage (the generator's venv, CPU), with ARGS = --out DIR --pr PKG_2434 --pr1934 PR_SRC --line LINE_STITCH --a9 RECORD:
  python -I scripts/afv_generator_join_line.py cube SET CUBE --fields DIR ARGS
  python -I scripts/afv_generator_join_line.py zone --work F107_WORK ARGS
  python -I scripts/afv_generator_join_line.py record --out DIR --a9 RECORD --record RECORD
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afv_generator_block_seams as bs  # noqa: E402
import afv_generator_cross_block_duplicates as xd  # noqa: E402
import afv_generator_join_identity as ji  # noqa: E402
import afv_generator_join_identity_gate as jg  # noqa: E402
import afv_generator_seam_confirmation as sc  # noqa: E402
import afv_generator_seam_repair as sr  # noqa: E402

LINE_COMMIT = "a3ada154c"  # the owner's villa branch fiber-trim-join-identity (local), on b8b66c13d
LINE_STITCH_SHA256 = "12e1560b87dbfcbfafdadc357d2b440df9dd1bf6a16f8773990447516f71eb21"
JOIN_MEDIAN = 0.8
ARMS = ("main", "line")
REFERENCE_RECORDS = {
    "scroll3": sc.RECORD_106,
    "confirm": ROOT / "reports/afv_generator_seam_confirmation.json",
}


def load(args):
    """Gate the #2434 package and the pinned file, put the package on the path, and load the line's stitch."""
    problems = sr.package_problems(args.pr1934, args.pr)
    if sr.sha(args.line) != LINE_STITCH_SHA256:
        problems.append(
            f"{args.line.name} sha256 {sr.sha(args.line)[:16]}, not {LINE_COMMIT}'s"
        )
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.line)
    sc.scrollgt_on_path()
    if not sr.joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    line = sr.module(args.line, "stitch_line")
    if line.JOIN_MEDIAN != JOIN_MEDIAN or line.JOIN_CROSSING != 0.7:
        raise SystemExit(
            f"gate failed: JOIN_MEDIAN {line.JOIN_MEDIAN}, JOIN_CROSSING {line.JOIN_CROSSING}"
        )
    return line


def arms(blocks, line, reach_low, reach_high, row_of, annotation, label: str):
    """main and the line, each written and scored, with the line's check, how many trimmed splines it restored each
    time it stitched, and the fibers each arm writes that switch annotated fibers."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    written, seconds = {}, {}
    start = time.perf_counter()
    written["main"] = xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                       ExteriorBlack(reach_low, reach_high), Catalog)  # fmt: skip
    seconds["main"] = round(time.perf_counter() - start, 1)
    restored: list[int] = []
    own = line._distant_joins

    def counted(*a, **k):
        found = own(*a, **k)
        restored.append(len(found))
        return found

    line._distant_joins = counted
    try:
        inner, written["line"], check = sr.stitch_joins(blocks, line, reach_low, reach_high,
                                                        ExteriorBlack(reach_low, reach_high))  # fmt: skip
    finally:
        line._distant_joins = own
    seconds["line"] = check["seconds"]["total"]
    check["main_identical"] = sr.digest(inner) == sr.digest(written["main"])
    check["restored_by_stitch"] = restored
    pairs = {
        arm: [(np.asarray(t["points"], np.float64), int(t["family"])) for t in w]
        for arm, w in written.items()
    }
    rows = {
        arm: row_of([p for p, _f in v], [f for _p, f in v]) for arm, v in pairs.items()
    }
    for arm, v in pairs.items():
        rows[arm]["switches"] = jg.switches([p for p, _f in v], annotation)
    kept = {"line": sr.kept_main(pairs["main"], pairs["line"], copies=True)}
    k = kept["line"]
    print(f"{label} line written {len(pairs['line']):5d} {seconds['line']:7.1f}s lost {k['lost']} absorbed "
          f"{k['absorbed']} restored {restored} switches {[rows[a]['switches'] for a in ARMS]}", flush=True)  # fmt: skip
    return rows, kept, {"line": check}, seconds


def gated_problems(rows: dict, checks: dict, a9_main: dict) -> list[str]:
    """main must be addendum 9's main row, switch count included, and the line's own stitch of main must be main."""
    out = (
        []
        if json.loads(json.dumps(rows["main"])) == a9_main
        else ["main does not reproduce addendum 9's row"]
    )
    out += (
        []
        if checks["line"].get("main_identical") is True
        else ["the line arm's own main stitch differs from main"]
    )
    return out


def _result(args, extra: dict, rows, kept, checks, seconds, problems) -> dict:
    return {"finding": 140, "addendum": 10, **extra, "rows": rows, "kept": kept, "checks": checks,
            "seconds": seconds, "reproduced": not problems, "problems": problems,
            "sha256": {"line_stitch": sr.sha(args.line), **sr.PACKAGE_2434_SHA256}}  # fmt: skip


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


def cube(args) -> None:
    cubes, _key = sr.SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_file = args.out / args.set / args.cube / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: each cube runs once")
    a9 = json.loads(args.a9.read_text())["cubes"][args.set][args.cube]["rows"]
    line = load(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    n = sc.size_of(args.cube)
    if ct.shape != (n,) * 3:
        raise SystemExit(f"gate failed: {args.cube} CT shape {ct.shape}")
    fields = args.fields / args.cube
    digests = {}

    def read_field(arm, i, sl):
        return paired_field(fields / f"prob_{arm}_{i}.npy", ct[sl].shape, digests)

    blocks = sc.blocks_of(cli, "real", ct, read_field)
    if len(blocks) != 8:
        raise SystemExit("gate failed: expected eight cube crops")
    reference = crossing_reference(
        fields / "one_main_fibers.npz", reference_count(args.set, args.cube)
    )
    annotation = ji.annotation_of(args.set, args.cube)
    rows, kept, checks, seconds = arms(
        blocks, line, np.zeros(3, int), np.asarray(ct.shape[::-1]),
        lambda fibers, families: sr.score(fibers, families, skel, reference, n), annotation, args.cube)  # fmt: skip
    problems = gated_problems(rows, checks, a9["main"])
    if not valid_field_hashes(digests, "real"):
        raise SystemExit("gate failed: incomplete cube field hashes")
    out = _result(args, {"set": args.set, "cube": args.cube, "size": n, "block": n // 2,
                         "cube_fields_sha256": digests},
                  rows, kept, checks, seconds, problems)  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def valid_field_hashes(digests, arm):
    return (
        isinstance(digests, dict)
        and set(digests) == {f"prob_{arm}_{i}.npy" for i in range(8)}
        and all(valid_digest(d) for d in digests.values())
    )


def zone_digests(work, recorded, reference, crops):
    """Bind a new run to its producer. Only the published result predates manifests."""
    path = work / "zone-fields.json"
    if not path.exists() and recorded == reference:
        # No independent hashes survive for finding 107. Pin each main read
        # in memory so the other arm must at least consume identical bytes.
        return {}
    try:
        raw = path.read_bytes()
        manifest = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"gate failed: unreadable zone manifest: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != recorded.get("zone_fields_sha256"):
        raise SystemExit("gate failed: zone manifest differs from the producer result")
    inputs = manifest.get("inputs") if isinstance(manifest, dict) else None
    expected = {
        "version": 1,
        "context_sha256": reference["context_sha256"],
        "crops_xyz": [[lo.tolist(), hi.tolist()] for _, _, lo, hi in crops],
        **{
            k: reference["settings"][k]
            for k in ("device", "mirror", "model", "revision")
        },
    }
    if not isinstance(inputs, dict) or any(
        inputs.get(k) != v for k, v in expected.items()
    ):
        raise SystemExit("gate failed: zone prediction inputs differ from finding 107")
    digests = manifest.get("sha256")
    if not valid_field_hashes(digests, "block"):
        raise SystemExit("gate failed: incomplete zone field hashes")
    return digests


def paired_field(path, shape, digests):
    import afv_generator_default_zone as dz

    data = np.load(path)
    digest = dz.field_digest(data, shape)
    if digests.setdefault(path.name, digest) != digest:
        raise SystemExit(f"gate failed: changed prediction field {path.name}")
    return data


def zone(args) -> None:
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded = json.loads((work / "result.json").read_text())
    if recorded.get("smoke") or (work / "zone-smoke.txt").exists():
        raise SystemExit(
            "gate failed: smoke predictions cannot establish a zone comparison"
        )
    reference = json.loads(xd.RECORD_107.read_text())["result"]
    if recorded["context_sha256"] != reference["context_sha256"]:
        raise SystemExit("gate failed: the recorded scan is not finding 107's")
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    a9 = json.loads(args.a9.read_text())["zone"]["rows"]
    line = load(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    crops = dz.block_crops(cli, shape_xyz)
    if len(crops) != 8:
        raise SystemExit("gate failed: expected eight zone crops")
    digests = zone_digests(work, recorded, reference, crops)
    for i, (origin, size, low, high) in enumerate(crops):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append(
            (
                low,
                high,
                origin,
                size,
                np.asarray(ct[sl]),
                (
                    lambda i=i, shape=ct[sl].shape: paired_field(
                        work / f"prob_block_{i}.npy", shape, digests
                    )
                ),
            )
        )
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    annotation = ji.annotation_of("scroll3", dz.CUBE, (dz.PAD,) * 3)
    rows, kept, checks, seconds = arms(
        blocks, line, reach_low, reach_high,
        lambda fibers, families: sr.zone_row(fibers, families, skel, dz), annotation, "zone")  # fmt: skip
    problems = gated_problems(rows, checks, a9["main"])
    out = _result(args, {"cube": dz.CUBE}, rows, kept, checks, seconds, problems)
    out["sha256"]["context"] = recorded["context_sha256"]
    out["zone_fields"] = {
        "manifest_sha256": recorded.get("zone_fields_sha256"),
        "sha256": digests,
    }
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def summary(results: dict, a9_cubes: dict) -> dict:
    """The line over main, with addendum 9's gate beside it, over one set's cubes."""
    g = {c: sr.gain(r["rows"]["line"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: sr.gain(r["rows"]["line"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    g_gate = {
        c: sr.gain(a9_cubes[c]["rows"]["gate"], r["rows"]["main"])
        for c, r in results.items()
    }
    restored = {
        c: sum(r["checks"]["line"]["restored_by_stitch"]) for c, r in results.items()
    }
    gate_rows = {c: a9_cubes[c]["rows"]["gate"] for c in results}
    # Both arms record switches. Prediction 4 compares the entire row.
    same = sorted(c for c, r in results.items() if r["rows"]["line"] == gate_rows[c])
    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "gate_median_gain_tol4": round(statistics.median(g_gate.values()), 4),
        "same_as_gate": len(same),
        "same_as_gate_cubes": same,
        "merges_tol2": {"main": sum(r["rows"]["main"]["tol2"]["merges"] for r in results.values()),
                        "gate": sum(v["tol2"]["merges"] for v in gate_rows.values()),
                        "line": sum(r["rows"]["line"]["tol2"]["merges"] for r in results.values())},
        "lost_crossings": {"main": sum(r["rows"]["main"]["crossings"]["lost"] for r in results.values()),
                           "gate": sum(v["crossings"]["lost"] for v in gate_rows.values()),
                           "line": sum(r["rows"]["line"]["crossings"]["lost"] for r in results.values())},
        "switches": {"main": sum(r["rows"]["main"]["switches"] for r in results.values()),
                     "gate": sum(v["switches"] for v in gate_rows.values()),
                     "line": sum(r["rows"]["line"]["switches"] for r in results.values())},
        "kept": {k: sum(r["kept"]["line"][k] for r in results.values()) for k in ("lost", "absorbed", "copies")},
        "restored": sum(restored.values()),
        "cubes_with_restored": sum(v > 0 for v in restored.values()),
        "line_over_main_seconds_median": round(statistics.median(r["seconds"]["line"] / r["seconds"]["main"]
                                                                 for r in results.values()), 2),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
        "by_cube_gate_gain_tol4": {c: round(v, 4) for c, v in g_gate.items()},
    }  # fmt: skip


def verdict(s3: dict, not_kept_anywhere: int) -> str:
    """Up on 7 of 8, within half a point of the gate's median gain, and within addendum 3's line on lost crossings;
    any fiber lost or absorbed fails."""
    if not_kept_anywhere:
        return "LINE_CHECK_DOES_NOT_HOLD"
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= sr.UP_LINE
        and s3["median_gain_tol4"] >= s3["gate_median_gain_tol4"] - sr.GUARD_MARGIN
        and lost["line"] <= lost["main"] + sr.LOST_MARGIN
    ):
        return "LINE_KEEPS_THE_GAIN"
    return "LINE_COSTS_THE_GAIN"


def _valid_seconds(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value < math.inf
        and value == round(value, 1)
    )


def _valid_trim_history(check: dict) -> bool:
    """Replay the stopping rules of trim_zone at LINE_COMMIT."""
    rounds = check.get("rounds")
    kept = check.get("kept")
    failed = check.get("failed_by_round")
    restored = check.get("restored_by_stitch")
    if type(rounds) is not int or not 0 <= rounds <= 4 or type(kept) is not bool:
        return False
    for counts in (failed, restored):
        if not isinstance(counts, list) or any(
            type(n) is not int or n < 0 for n in counts
        ):
            return False
    # Distant joins force a rebuild. Only a build with no restorations reaches coverage.
    if rounds != len(failed) or rounds != restored.count(0):
        return False
    if 0 in failed[:-1] or kept != bool(failed and failed[-1] == 0):
        return False
    # Before the last round a rebuild can exhaust the trims without another check.
    return not (kept or rounds == 4) or restored[-1] == 0


def _consistent_erl(score: dict) -> bool:
    """Both ERLs must admit the same coverage after independent rounding."""
    keys = ("erl", "erl_merge_penalized", "erl_covered", "erl_merge_penalized_covered")
    values = [score.get(key) for key in (*keys, "coverage")]
    if any(type(x) not in (int, float) or not 0 <= x < math.inf for x in values):
        return False
    raw, penalized, covered, covered_pen, coverage = values
    if coverage > 1 or penalized > raw or covered_pen > covered:
        return False

    # ScrollGT v3 prints ERL to hundredths and coverage to ten-thousandths.
    # Work in decimal display units so touching intervals remain admissible.
    half_erl = Fraction(1, 200)
    half_coverage = Fraction(1, 20000)
    center = Fraction(str(coverage))
    low, high = max(0, center - half_coverage), min(1, center + half_coverage)
    for total, conditional in ((raw, covered), (penalized, covered_pen)):
        # total = coverage * conditional. A zero lower denominator imposes no upper bound.
        x, y = Fraction(str(total)), Fraction(str(conditional))
        low = max(low, (x - half_erl) / (y + half_erl))
        if y > half_erl:
            high = min(high, (x + half_erl) / (y - half_erl))
    return low <= high


def duplicate_sample_bounds(row: dict) -> tuple[int, int, int]:
    """Return total samples and conservative low/high overlap counts for full paths.

    Only use rows recording the sum of last half-voxel sample positions.
    The default zone's clipped inner cube lacks that denominator.
    """
    written = row.get("written")
    length = row.get("length")
    share = row.get("duplicated_share")
    if type(written) is not int or written < 0:
        raise ValueError("invalid written count")
    if type(length) not in (int, float) or not 0 <= length < math.inf:
        raise ValueError("invalid sampled length")
    steps = 2 * Fraction(length)
    if steps.denominator != 1 or (not written and steps):
        raise ValueError("length inconsistent with half-voxel paths")
    if (
        type(share) not in (int, float)
        or not 0 <= share <= 1
        or round(share, 4) != share
    ):
        raise ValueError("invalid four-place duplicate share")
    if written < 2 and share:
        raise ValueError("overlap requires two paths")

    # dense() includes the initial sample of each path. Allow both rounding ties.
    total = int(steps) + written
    center = Fraction(str(share))
    half = Fraction(1, 20000)
    low = max(0, math.ceil(total * (center - half)))
    high = min(total, math.floor(total * (center + half))) if written >= 2 else 0
    # A same-family pair within the radius contributes in both directions.
    if low == 1:
        low = 2
    if high == 1:
        high = 0
    if low > high:
        raise ValueError("no possible overlap count matches the share")
    return total, low, high


def _crossing_problem(rows: dict, prior: dict) -> str | None:
    """Each cube arm partitions the same single-block reference windows."""
    total = None
    for arm, row in (
        ("main", rows.get("main")),
        ("line", rows.get("line")),
        ("prior main", prior.get("main")),
        ("gate", prior.get("gate")),
    ):
        counts = row.get("crossings") if isinstance(row, dict) else None
        if (
            not isinstance(counts, dict)
            or counts.keys() != {"whole", "broken", "lost"}
            or any(type(n) is not int or n < 0 for n in counts.values())
        ):
            return f"invalid {arm} crossing counts"
        if total is None:
            total = sum(counts.values())
        elif sum(counts.values()) != total:
            return f"{arm} crossing total differs from main"
    return None


def _consistent_counts(score: dict) -> bool:
    """Check ScrollGT v3 run counts after validating the annotated target and ERLs."""
    fields = ("splits", "merges", "merged_instances", "n_pred_instances")
    if any(type(score.get(k)) is not int or score[k] < 0 for k in fields):
        return False
    merges = score["merges"]
    merged = score["merged_instances"]
    predicted = score["n_pred_instances"]
    # An instance touching k distinct traces contributes k - 1 merges.
    max_merges = merged * (score["n_gt_fibers"] - 1)
    if merged > predicted or not merged <= merges <= max_merges:
        return False
    if not predicted and (score["splits"] or score["coverage"]):
        return False
    # Without a shared instance there is nothing to penalize. Conversely,
    # if every instance is shared, no penalized run can survive.
    for raw, penalized in (
        ("erl", "erl_merge_penalized"),
        ("erl_covered", "erl_merge_penalized_covered"),
    ):
        if not merged and score[raw] != score[penalized]:
            return False
        if merged == predicted and score[penalized] != 0:
            return False
    return True


def _paired_score_problem(rows: dict, reference: dict, *, zone: bool) -> str | None:
    """Require one scoring protocol and annotated target across both tolerances."""
    target = None
    for arm, row in (
        ("main", rows.get("main")),
        ("line", rows.get("line")),
        ("gate", reference.get("gate")),
        ("prior main", reference.get("main")),
    ):
        if not isinstance(row, dict):
            return f"missing {arm} scores"
        full = row.get("zone") if zone else row
        if not isinstance(full, dict):
            return f"missing {arm} zone"
        try:
            duplicate_sample_bounds(full)
        except ValueError as exc:
            return f"invalid {arm} overlap: {exc}"
        # Each written path can contribute at most one switch warning.
        # On the zone, switches() sees full paths before clipping to the cube.
        switches = row.get("switches")
        if type(switches) is not int or not 0 <= switches <= full["written"]:
            return f"invalid {arm} switch count"
        if zone:
            row = row.get("cube")
        if not isinstance(row, dict):
            return f"missing {arm} scores"
        instances = None
        for tolerance in bs.TOLS:
            key = f"tol{int(tolerance)}"
            score = row.get(key)
            if not isinstance(score, dict):
                return f"missing {arm} {key} score"
            count = score.get("n_gt_fibers")
            length = score.get("gt_length")
            erl = score.get("erl_merge_penalized")
            if (
                score.get("tolerance") != tolerance
                or score.get("scoring_version") != 3
                or type(count) is not int
                or count <= 0
                or type(length) not in (int, float)
                or not 0 < length < math.inf
                or not _consistent_erl(score)
                or not _consistent_counts(score)
                or (arm == "main" and erl == 0)
            ):
                return f"invalid {arm} {key} score"
            if instances is not None and score["n_pred_instances"] != instances:
                return f"{arm} {key} prediction count changed with tolerance"
            instances = score["n_pred_instances"]
            if target is None:
                target = (count, length)
            elif (count, length) != target:
                return f"{arm} {key} annotated target differs from main"
    return None


def saved_problems(
    result: dict, reference: dict, cube: str, group: str | None = None
) -> list[str]:
    """Recheck the registered controls even for rows skipped by the resume script."""
    problems = list(result["problems"])
    if result.get("reproduced") is not True:
        problems.append("reproduction did not pass")
    if (
        result.get("finding"),
        result.get("addendum"),
        result.get("set"),
        result.get("cube"),
    ) != (140, 10, group, cube):
        problems.append("wrong study or input")
    expected = {"line_stitch": LINE_STITCH_SHA256, **sr.PACKAGE_2434_SHA256}
    if group is None:
        zone = json.loads(xd.RECORD_107.read_text())["result"]
        expected["context"] = zone["context_sha256"]
        # Published rows predate field digests. Validate new metadata before
        # carrying it through a resumed run without access to the arrays.
        if "zone_fields" in result:
            fields = result["zone_fields"]
            if (
                not isinstance(fields, dict)
                or set(fields) != {"manifest_sha256", "sha256"}
                or not valid_field_hashes(fields["sha256"], "block")
                or not (
                    fields["manifest_sha256"] is None
                    or valid_digest(fields["manifest_sha256"])
                )
            ):
                problems.append("invalid zone field hashes")
    else:
        n = sc.size_of(cube)
        if result.get("size") != n or result.get("block") != n // 2:
            problems.append("wrong cube size or block size")
        # Published rows predate per-block hashes.
        if "cube_fields_sha256" in result and not valid_field_hashes(
            result["cube_fields_sha256"], "real"
        ):
            problems.append("invalid cube field hashes")
    if result.get("sha256") != expected:
        problems.append("wrong stitcher, package or context hash")
    checks = result.get("checks")
    if not isinstance(checks, dict) or not isinstance(checks.get("line"), dict):
        return [*problems, "missing line checks"]
    rows = result.get("rows")
    prior = reference.get("rows")
    if not isinstance(rows, dict) or not isinstance(prior, dict) or "main" not in prior:
        return [*problems, "missing scoring rows"]
    problem = _paired_score_problem(rows, prior, zone=group is None)
    if problem:
        return [*problems, problem]
    if group is not None:  # The zone has no single-block crossing reference.
        problem = _crossing_problem(rows, prior)
        if problem:
            return [*problems, problem]
    baseline = prior["main"]
    problems.extend(gated_problems(rows, checks, baseline))
    check = checks["line"]
    if not _valid_trim_history(check):
        problems.append("inconsistent trim history")
    elif not check["kept"] and result["rows"]["line"] != result["rows"]["main"]:
        problems.append("discarded trims did not reproduce main")
    seconds = result.get("seconds")
    if not isinstance(seconds, dict):
        seconds = {}
    for arm in ARMS:
        value = seconds.get(arm)
        if not _valid_seconds(value) or value == 0:
            problems.append(f"invalid {arm} runtime")
    timing = check.get("seconds")
    if not isinstance(timing, dict) or not all(
        _valid_seconds(timing.get(key))
        for key in ("fit_stitch_and_write", "trim_zone", "total")
    ):
        problems.append("invalid stitch timing")
    else:
        if seconds.get("line") != timing["total"]:
            problems.append("line runtime differs from stitch timing")
        # The recorder rounds both stages and their total independently to tenths.
        stages = timing["fit_stitch_and_write"] + timing["trim_zone"]
        if abs(round(stages - timing["total"], 1)) > 0.1:
            problems.append("stitch stages disagree with total")
    kept = result["kept"]["line"]
    if any(
        type(kept[key]) is not int or kept[key] < 0
        for key in ("lost", "absorbed", "not_kept")
    ):
        problems.append("invalid fiber count")
    elif kept["lost"] + kept["absorbed"] != kept["not_kept"]:
        problems.append("inconsistent count of lost or absorbed fibers")
    return problems


def record(args) -> None:
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    a9 = json.loads(args.a9.read_text())
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in sr.SETS}  # fmt: skip
    zone_file = args.out / "zone" / "result.json"
    zone_result = json.loads(zone_file.read_text()) if zone_file.exists() else None
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in sr.SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    missing += [] if zone_result else ["zone"]
    problems = []
    for group, cubes in results.items():
        for cube, result in cubes.items():
            if cube not in sr.SETS[group][0]:
                problems.append(f"{group}/{cube}: unregistered cube")
                continue
            reference = a9["cubes"][group][cube]
            for problem in saved_problems(result, reference, cube, group):
                problems.append(f"{group}/{cube}: {problem}")
    if zone_result:
        import afv_generator_default_zone as dz

        for problem in saved_problems(zone_result, a9["zone"], dz.CUBE):
            problems.append(f"zone: {problem}")
    valid = not (problems or missing)
    s3 = summary(results["scroll3"], a9["cubes"]["scroll3"]) if valid else None
    anywhere = None
    if valid:
        anywhere = sum(
            r["kept"]["line"]["not_kept"]
            for rs in results.values()
            for r in rs.values()
        )
        anywhere += zone_result["kept"]["line"]["not_kept"]
    zone_out = None
    if valid:
        zone_out = {k: zone_result[k] for k in ("rows", "kept", "checks", "seconds")}
        if "zone_fields" in zone_result:
            zone_out["zone_fields"] = zone_result["zone_fields"]
        zone_out["gate_row"] = a9["zone"]["rows"]["gate"]
        zone_out["same_as_gate"] = zone_out["rows"]["line"] == zone_out["gate_row"]
    out = {"finding": 140, "addendum": 10,
           "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict(s3, anywhere),
           "problems": problems, "missing": missing, "not_kept_with_line_anywhere": anywhere, "scroll3": s3,
           "confirm": summary(results["confirm"], a9["cubes"]["confirm"]) if valid else None,
           "zone": zone_out,
           "lines": {"join_median": JOIN_MEDIAN, "up": sr.UP_LINE, "gate_margin": sr.GUARD_MARGIN,
                     "lost_margin": sr.LOST_MARGIN, "switch_run": jg.SWITCH_RUN},
           "sha256": {"line_stitch": LINE_STITCH_SHA256, **sr.PACKAGE_2434_SHA256},
           "cubes": results}  # fmt: skip
    args.record.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("verdict", "problems", "missing", "not_kept_with_line_anywhere", "scroll3",
                                          "confirm")}, indent=1))  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = ("--out", "--pr", "--pr1934", "--line", "--a9")
    c = sub.add_parser("cube")
    c.add_argument("set", choices=sorted(sr.SETS))
    c.add_argument("cube")
    for name in ("--fields", *common):
        c.add_argument(name, type=Path, required=True)
    z = sub.add_parser("zone")
    for name in ("--work", *common):
        z.add_argument(name, type=Path, required=True)
    r = sub.add_parser("record")
    for name in ("--out", "--a9", "--record"):
        r.add_argument(name, type=Path, required=True)
    args = ap.parse_args()
    {"cube": cube, "zone": zone, "record": record}[args.cmd](args)


if __name__ == "__main__":
    main()
