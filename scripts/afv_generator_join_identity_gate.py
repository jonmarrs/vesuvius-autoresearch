"""Finding 140, addendum 9, stage 2: the identity gate measured against main and the join-distance guard.

Stage 1 (`afv_generator_join_identity.py`) chose an overlap statistic and its bound. The owner's local villa branch
`fiber-trim-join-identity` adds the gate to the join-distance guard: each time `trim_zone` stitches the zone, a trimmed
spline the catalogue joins by an overlap whose median exceeds `JOIN_MEDIAN` or whose statistic exceeds its bound is
restored and the zone stitched again. Three arms on addendum 2's cached fields, as addendum 8 ran its two: `main`
(addendum 6's row), `guard` (`cfd5ae0cf`, addendum 8's row) and `gate`. Described beside the verdict: the written fibers
that switch annotated fibers in each arm.

Usage (the generator's venv, CPU), with ARGS = --out DIR --pr PKG_2434 --pr1934 PR_SRC --guard GUARD_STITCH
--gate GATE_STITCH --a6 RECORD --a8 RECORD:
  python -I scripts/afv_generator_join_identity_gate.py cube SET CUBE --fields DIR ARGS
  python -I scripts/afv_generator_join_identity_gate.py zone --work F107_WORK ARGS
  python -I scripts/afv_generator_join_identity_gate.py record --out DIR --a6 RECORD --a8 RECORD --record RECORD
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afv_generator_block_seams as bs  # noqa: E402
import afv_generator_cross_block_duplicates as xd  # noqa: E402
import afv_generator_cube_inputs as ci  # noqa: E402
import afv_generator_join_identity as ji  # noqa: E402
import afv_generator_seam_confirmation as sc  # noqa: E402
import afv_generator_seam_repair as sr  # noqa: E402
import afv_generator_zone_inputs as zi  # noqa: E402

GATE_COMMIT = "b8b66c13d"  # the owner's villa branch fiber-trim-join-identity (local), on 05369de89
GATE_STITCH_SHA256 = "a69dc16fed220dbfcca8a7e348e3e09a822f27d4d4c4b499dc5bc84986a0b59b"
ARMS = ("main", "guard", "gate")
SWITCH_RUN = 15  # samples, STEP (1 voxel) apart: a run along one annotated fiber this long counts


def longest_runs(owners: np.ndarray) -> dict[int, int]:
    """For each annotated fiber, the longest run of consecutive samples assigned to it."""
    best: dict[int, int] = {}
    run, last = 0, -1
    for o in owners.tolist():
        run = run + 1 if o == last and o >= 0 else (1 if o >= 0 else 0)
        last = o
        if o >= 0:
            best[o] = max(best.get(o, 0), run)
    return best


def switches(fibers: list[np.ndarray], annotation: ji.Annotation) -> int:
    """Written fibers that follow two or more annotated fibers for runs of at least SWITCH_RUN samples each."""
    n = 0
    for points in fibers:
        line, _s = bs.dense(np.asarray(points, np.float64), ji.STEP)
        runs = longest_runs(annotation.assign(line))
        n += sum(v >= SWITCH_RUN for v in runs.values()) >= 2
    return n


def load(args):
    """Gate the #2434 package and both pinned files, put the package on the path, and load the guard and the gate."""
    problems = sr.package_problems(args.pr1934, args.pr)
    for path, want, what in ((args.guard, sr.GUARD_STITCH_SHA256, f"{sr.GUARD_COMMIT}'s"),
                             (args.gate, GATE_STITCH_SHA256, f"{GATE_COMMIT}'s")):  # fmt: skip
        if sr.sha(path) != want:
            problems.append(f"{path.name} sha256 {sr.sha(path)[:16]}, not {what}")
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.gate)
    sc.scrollgt_on_path()
    if not sr.joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    return sr.module(args.guard, "stitch_guard"), sr.module(args.gate, "stitch_gate")


def arms(blocks, guard, gate, reach_low, reach_high, row_of, annotation, label: str):
    """main, the guard and the gate, each written and scored, with each trim's check, how many trimmed splines it
    restored each time it stitched, and the fibers each arm writes that switch annotated fibers."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    written, seconds, checks = {}, {}, {}
    start = time.perf_counter()
    written["main"] = xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                       ExteriorBlack(reach_low, reach_high), Catalog)  # fmt: skip
    seconds["main"] = round(time.perf_counter() - start, 1)
    for arm, mod in (("guard", guard), ("gate", gate)):
        restored: list[int] = []
        own = mod._distant_joins

        def counted(*a, own=own, restored=restored, **k):
            found = own(*a, **k)
            restored.append(len(found))
            return found

        mod._distant_joins = counted
        try:
            inner, written[arm], check = sr.stitch_joins(blocks, mod, reach_low, reach_high,
                                                         ExteriorBlack(reach_low, reach_high))  # fmt: skip
        finally:
            mod._distant_joins = own
        seconds[arm] = check["seconds"]["total"]
        check["main_identical"] = sr.digest(inner) == sr.digest(written["main"])
        check["restored_by_stitch"] = restored
        checks[arm] = check
    pairs = {
        arm: [(np.asarray(t["points"], np.float64), int(t["family"])) for t in w]
        for arm, w in written.items()
    }
    rows = {
        arm: row_of([p for p, _f in v], [f for _p, f in v]) for arm, v in pairs.items()
    }
    for arm, v in pairs.items():
        rows[arm]["switches"] = switches([p for p, _f in v], annotation)
    kept = {
        arm: sr.kept_main(pairs["main"], pairs[arm], copies=True)
        for arm in ("guard", "gate")
    }
    k = kept["gate"]
    print(f"{label} gate written {len(pairs['gate']):5d} {seconds['gate']:7.1f}s lost {k['lost']} absorbed "
          f"{k['absorbed']} restored {checks['gate']['restored_by_stitch']} switches "
          f"{[rows[a]['switches'] for a in ARMS]}", flush=True)  # fmt: skip
    return rows, kept, checks, seconds


def gated_problems(
    rows: dict, checks: dict, a6_main: dict, a8_guard: dict, strip=lambda r: r
) -> list[str]:
    """main must be addendum 6's row and the guard addendum 8's (without the switch counts, which are new), and each
    trim's own stitch of main must be main."""

    def plain(row):
        return {k: v for k, v in json.loads(json.dumps(row)).items() if k != "switches"}

    out = (
        []
        if strip(plain(rows["main"])) == a6_main
        else ["main does not reproduce addendum 6's row"]
    )
    out += (
        []
        if strip(plain(rows["guard"])) == a8_guard
        else ["the guard does not reproduce addendum 8's row"]
    )
    out += [f"the {arm} arm's own main stitch differs from main" for arm in ("guard", "gate")
            if not checks[arm]["main_identical"]]  # fmt: skip
    return out


def guard_row(record: dict, *path: str) -> dict:
    """Historical guard rows can lack field hashes, but the row itself is required."""
    row = record
    for key in path:
        if not isinstance(row, dict) or key not in row:
            raise SystemExit(f"gate failed: missing guard row {'/'.join(path)}")
        row = row[key]
    if (
        not isinstance(row, dict)
        or not isinstance(row.get("rows"), dict)
        or not isinstance(row["rows"].get("guard"), dict)
        or not row["rows"]["guard"]
    ):
        raise SystemExit(f"gate failed: missing guard row {'/'.join(path)}")
    return row


def cube(args) -> None:
    cubes, _key = sr.SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_file = args.out / args.set / args.cube / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: each cube runs once")
    a6 = json.loads(args.a6.read_text())["cubes"][args.set][args.cube]["rows"]
    a8 = guard_row(json.loads(args.a8.read_text()), "cubes", args.set, args.cube)
    guard, gate = load(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    fields = args.fields / args.cube
    n, blocks, digests = ci.cube_blocks(cli, args.cube, ct, fields)
    reference = ci.crossing_reference(
        fields / "one_main_fibers.npz", ci.reference_count(args.set, args.cube)
    )
    annotation = ji.annotation_of(args.set, args.cube)
    rows, kept, checks, seconds = arms(
        blocks, guard, gate, np.zeros(3, int), np.asarray(ct.shape[::-1]),
        lambda fibers, families: sr.score(fibers, families, skel, reference, n), annotation, args.cube)  # fmt: skip
    problems = gated_problems(rows, checks, a6["main"], a8["rows"]["guard"])
    problems.extend(
        ci.field_problems({"cube_fields_sha256": digests}, a8, prior_name="guard")
    )
    out = {"finding": 140, "addendum": 9, "stage": 2, "set": args.set, "cube": args.cube, "size": n, "block": n // 2,
           "cube_fields_sha256": ci.checked_hashes(digests),
           "rows": rows, "kept": kept, "checks": checks, "seconds": seconds, "reproduced": not problems,
           "problems": problems, "sha256": {"guard_stitch": sr.sha(args.guard), "gate_stitch": sr.sha(args.gate),
                                             **sr.PACKAGE_2434_SHA256}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def zone(args) -> None:
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    producer, reference = zi.zone_record(args.work)
    a6 = json.loads(args.a6.read_text())["zone"]["rows"]
    a8 = guard_row(json.loads(args.a8.read_text()), "zone")
    guard, gate = load(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    blocks, reach_low, reach_high, fields = zi.zone_blocks(
        args.work, cli, producer, reference
    )
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    annotation = ji.annotation_of("scroll3", dz.CUBE, (dz.PAD,) * 3)
    rows, kept, checks, seconds = arms(
        blocks, guard, gate, reach_low, reach_high,
        lambda fibers, families: sr.zone_row(fibers, families, skel, dz), annotation, "zone")  # fmt: skip
    problems = gated_problems(rows, checks, a6["main"], a8["rows"]["guard"])
    problems.extend(zi.field_problems({"zone_fields": fields}, a8, prior_name="guard"))
    out = {"finding": 140, "addendum": 9, "stage": 2, "cube": dz.CUBE, "rows": rows, "kept": kept, "checks": checks,
           "seconds": seconds, "reproduced": not problems, "problems": problems,
           "sha256": {"guard_stitch": sr.sha(args.guard), "gate_stitch": sr.sha(args.gate),
                      "context": producer["context_sha256"], **sr.PACKAGE_2434_SHA256}}  # fmt: skip
    out["zone_fields"] = fields
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def summary(results: dict, a8_cubes: dict) -> dict:
    """The gate over main, with addendum 8's guard beside it, over one set's cubes."""
    g = {c: sr.gain(r["rows"]["gate"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: sr.gain(r["rows"]["gate"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    g_guard = {
        c: sr.gain(a8_cubes[c]["rows"]["guard"], r["rows"]["main"])
        for c, r in results.items()
    }
    restored = {
        c: sum(r["checks"]["gate"]["restored_by_stitch"]) for c, r in results.items()
    }
    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "guard_median_gain_tol4": round(statistics.median(g_guard.values()), 4),
        "same_as_guard": sum({k: v for k, v in r["rows"]["gate"].items() if k != "switches"}
                             == {k: v for k, v in r["rows"]["guard"].items() if k != "switches"}
                             for r in results.values()),
        "merges_tol2": {a: sum(r["rows"][a]["tol2"]["merges"] for r in results.values()) for a in ARMS},
        "lost_crossings": {a: sum(r["rows"][a]["crossings"]["lost"] for r in results.values()) for a in ARMS},
        "switches": {a: sum(r["rows"][a]["switches"] for r in results.values()) for a in ARMS},
        "kept": {k: sum(r["kept"]["gate"][k] for r in results.values()) for k in ("lost", "absorbed", "copies")},
        "restored": sum(restored.values()),
        "cubes_with_restored": sum(v > 0 for v in restored.values()),
        "gate_over_main_seconds_median": round(statistics.median(r["seconds"]["gate"] / r["seconds"]["main"]
                                                                 for r in results.values()), 2),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
        "by_cube_guard_gain_tol4": {c: round(v, 4) for c, v in g_guard.items()},
    }  # fmt: skip


def verdict(s3: dict, not_kept_anywhere: int) -> str:
    """Up on 7 of 8, within half a point of the guard's median gain, and within addendum 3's line on lost crossings;
    any fiber lost or absorbed fails."""
    if not_kept_anywhere:
        return "GATE_CHECK_DOES_NOT_HOLD"
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= sr.UP_LINE
        and s3["median_gain_tol4"] >= s3["guard_median_gain_tol4"] - sr.GUARD_MARGIN
        and lost["gate"] <= lost["main"] + sr.LOST_MARGIN
    ):
        return "GATE_KEEPS_THE_GAIN"
    return "GATE_COSTS_THE_GAIN"


def record(args) -> None:
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    a8 = json.loads(args.a8.read_text())
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in sr.SETS}  # fmt: skip
    for group, cubes in results.items():
        for cube in cubes:
            if cube not in sr.SETS[group][0]:
                raise SystemExit(f"gate failed: unregistered cube {group}/{cube}")
            guard_row(a8, "cubes", group, cube)
    zone_file = args.out / "zone" / "result.json"
    zone_result = json.loads(zone_file.read_text()) if zone_file.exists() else None
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in sr.SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    missing += [] if zone_result else ["zone"]
    problems = [
        f"{s}/{c}: {p}"
        for s, rs in results.items()
        for c, r in rs.items()
        for p in r["problems"]
    ]
    problems += [f"zone: {p}" for p in zone_result["problems"]] if zone_result else []
    problems.extend(ci.saved_cube_problems(results, guard=a8.get("cubes")))
    if zone_result:
        problems.extend(
            f"zone: {p}"
            for p in zi.field_problems(
                zone_result, guard_row(a8, "zone"), prior_name="guard"
            )
        )
    complete = len(results["scroll3"]) == len(sr.SETS["scroll3"][0])
    s3 = summary(results["scroll3"], a8["cubes"]["scroll3"]) if complete else None
    anywhere = sum(
        r["kept"]["gate"]["not_kept"] for rs in results.values() for r in rs.values()
    )
    anywhere += zone_result["kept"]["gate"]["not_kept"] if zone_result else 0
    out = {"finding": 140, "addendum": 9, "stage": 2,
           "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict(s3, anywhere),
           "problems": problems, "missing": missing, "not_kept_with_gate_anywhere": anywhere, "scroll3": s3,
           "confirm": summary(results["confirm"], a8["cubes"]["confirm"]) if results["confirm"] else None,
           "zone": {k: zone_result[k] for k in ("rows", "kept", "checks", "seconds")} if zone_result else None,
           "lines": {"up": sr.UP_LINE, "guard_margin": sr.GUARD_MARGIN, "lost_margin": sr.LOST_MARGIN,
                     "switch_run": SWITCH_RUN},
           "sha256": {"gate_stitch": GATE_STITCH_SHA256, "guard_stitch": sr.GUARD_STITCH_SHA256,
                      **sr.PACKAGE_2434_SHA256},
           "cubes": results}  # fmt: skip
    if zone_result and "zone_fields" in zone_result:
        out["zone"]["zone_fields"] = zone_result["zone_fields"]
    args.record.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("verdict", "problems", "missing", "not_kept_with_gate_anywhere", "scroll3",
                                          "confirm")}, indent=1))  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = ("--out", "--pr", "--pr1934", "--guard", "--gate", "--a6", "--a8")
    c = sub.add_parser("cube")
    c.add_argument("set", choices=sorted(sr.SETS))
    c.add_argument("cube")
    for name in ("--fields", *common):
        c.add_argument(name, type=Path, required=True)
    z = sub.add_parser("zone")
    for name in ("--work", *common):
        z.add_argument(name, type=Path, required=True)
    r = sub.add_parser("record")
    for name in ("--out", "--a6", "--a8", "--record"):
        r.add_argument(name, type=Path, required=True)
    args = ap.parse_args()
    {"cube": cube, "zone": zone, "record": record}[args.cmd](args)


if __name__ == "__main__":
    main()
