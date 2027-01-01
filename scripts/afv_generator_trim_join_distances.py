"""Finding 140, addendum 7: how far apart the traces are that the joins-only trim lets the catalogue join.

villa's fifth review of #2711 found two traces 1.4 voxels apart, with staggered ends, written as one fiber: the
catalogue joins overlapping same-family traces whose median distance is within 1.5 voxels once the trim has dropped
their bent ends. This measures, on finding 140's cubes and finding 107's zone, the catalogue's own distances for the
joins the trim takes part in, to tell whether a tighter distance for those joins alone would cost the trim's gain.

Each cube is run as addendum 4 ran the joins-only trim (`a18fa07c1`, whose source #2711's head `6be48f2ea` carries),
with every catalogue the run builds recorded as it closes: main's, then each of `trim_zone`'s rounds. Where the trims
stand, each accepted join (a catalogue link) of the last round with a trimmed source is the trim's. For an overlap
join, the catalogue's median distance between the two traces is recorded; for a gap join, its lateral offset.
main's own overlap joins are recorded beside them.

Usage (the generator's venv, CPU), with ARGS = --out DIR --pr PKG_2434 --pr1934 PR_SRC --joins JOINS_STITCH --a6 RECORD:
  python -I scripts/afv_generator_trim_join_distances.py cube SET CUBE --fields DIR ARGS
  python -I scripts/afv_generator_trim_join_distances.py zone --work F107_WORK ARGS
  python -I scripts/afv_generator_trim_join_distances.py record --out DIR --record RECORD
The main and joins-only arms must write addendum 6's fibers (count and length) and the trim's check must fail
addendum 6's fibers round by round, or the cube's result says it does not reproduce.
"""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afv_generator_block_seams as bs  # noqa: E402
import afv_generator_cross_block_duplicates as xd  # noqa: E402
import afv_generator_cube_inputs as ci  # noqa: E402
import afv_generator_default_zone as dz  # noqa: E402
import afv_generator_seam_confirmation as sc  # noqa: E402
import afv_generator_seam_repair as sr  # noqa: E402
import afv_generator_zone_inputs as zi  # noqa: E402

LINE = 1.0  # voxels: the distance the registration names, under the review's 1.4
TIGHT_SHARE = 0.9  # of the trim's overlap joins on Scroll 3 at or under LINE
ARMS = ("main", "joins")


def snapshot(catalog) -> dict:
    """A closing catalogue's accepted joins, each with its two ends as (block, source index, end), and every source's
    length by (block, source index)."""
    db = catalog.db
    sources = {int(sid): (str(job), int(index), float(length), alias)
               for sid, job, index, length, alias in db.execute(
                   "SELECT id, job_id, source_index, length, alias FROM sources")}  # fmt: skip
    links = []
    for cid, a, ea, b, eb in db.execute(
        "SELECT id, a, ea, b, eb FROM links ORDER BY id"
    ):
        kind, info = db.execute(
            "SELECT kind, info FROM candidates WHERE id=?", (cid,)
        ).fetchone()
        ends = sorted([(*sources[a][:2], int(ea)), (*sources[b][:2], int(eb))])
        links.append(
            {
                "kind": str(kind),
                "ends": [list(e) for e in ends],
                "info": json.loads(info),
            }
        )
    return {
        "lengths": {
            f"{job}:{index}": length for job, index, length, _a in sources.values()
        },
        "aliased": sum(alias is not None for *_r, alias in sources.values()),
        "links": links,
    }


@contextmanager
def recording(mod):
    """Every Stitcher `mod` builds while this holds is snapshotted as it closes, in order."""
    shots: list[dict] = []
    base = mod.Stitcher

    class Recording(base):  # type: ignore[misc, valid-type]
        def close(self):
            shots.append(snapshot(self.catalog))
            super().close()

    mod.Stitcher = Recording
    try:
        yield shots
    finally:
        mod.Stitcher = base


def link_key(link: dict) -> tuple:
    return (link["kind"], *(tuple(e) for e in link["ends"]))


def distances(link: dict) -> dict:
    """The catalogue's own measures of one join: an overlap's median and 90th-percentile distance and overlap length,
    a gap's length and lateral offset."""
    info = link["info"]
    if link["kind"] == "overlap":
        m = info["metrics"]
        return {
            "median": m["medianDistance"],
            "p90": m["p90Distance"],
            "overlap": info["overlapLength"],
        }
    return {k: info[k] for k in ("distance", "lateralVoxels") if k in info}


def trim_joins(main: dict, trimmed: dict) -> list[dict]:
    """The joins of the trimmed catalogue with at least one trimmed source (a source whose length is not main's),
    each with whether main's catalogue makes the same join and the catalogue's distances."""
    made = {link_key(link) for link in main["links"]}
    out = []
    for link in trimmed["links"]:
        cut = [e for e in link["ends"]
               if abs(trimmed["lengths"][f"{e[0]}:{e[1]}"] - main["lengths"].get(f"{e[0]}:{e[1]}", -1.0)) > 1e-6]  # fmt: skip
        if cut:
            out.append({"kind": link["kind"], "in_main": link_key(link) in made, "trimmed_sources": len(cut),
                        **distances(link)})  # fmt: skip
    return out


def main_overlaps(main: dict) -> list[float]:
    return [
        link["info"]["metrics"]["medianDistance"]
        for link in main["links"]
        if link["kind"] == "overlap"
    ]


def written_row(traces) -> dict:
    fibers = [np.asarray(t["points"], np.float64) for t in traces]
    return {
        "written": len(fibers),
        "length": round(float(sum(bs.dense(f)[1][-1] for f in fibers)), 1),
    }


def measure(blocks, joins, reach_low, reach_high) -> dict:
    """The joins-only arm, as addendum 6 ran it, with its catalogues recorded."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack

    with recording(joins) as shots:
        main, written, check = sr.stitch_joins(blocks, joins, reach_low, reach_high,
                                               ExteriorBlack(reach_low, reach_high))  # fmt: skip
    rounds = shots[1:]
    if len(rounds) != check["rounds"]:
        raise RuntimeError(
            f"{len(rounds)} trim catalogues recorded for {check['rounds']} rounds"
        )
    joined = trim_joins(shots[0], rounds[-1]) if check["kept"] else []
    return {"rows": {"main": written_row(main), "joins": written_row(written)}, "check": check,
            "trim_joins": joined, "main_overlaps": main_overlaps(shots[0]),
            "aliased": {"main": shots[0]["aliased"], "joins": rounds[-1]["aliased"] if check["kept"] else None}}  # fmt: skip


def problems_of(
    result: dict, recorded_rows: dict, recorded_check: dict, row=lambda r: r
) -> list[str]:
    """How a cube's or the zone's run differs from addendum 6's: fibers written (count and length) by main and the
    joins-only arm, and the joins-only arm's check round by round."""
    out = [f"{arm} does not write addendum 6's fibers" for arm in ARMS
           if result["rows"][arm] != {k: row(recorded_rows[arm])[k] for k in ("written", "length")}]  # fmt: skip
    if result["check"]["failed_by_round"] != recorded_check["failed_by_round"]:
        out.append("the joins-only trim's check does not fail addendum 6's fibers")
    return out


def load(args):
    problems = sr.package_problems(args.pr1934, args.pr)
    if sr.sha(args.joins) != sr.JOINS_STITCH_SHA256:
        problems.append(f"{args.joins.name} is not {sr.JOINS_COMMIT}'s stitch.py")
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.joins)
    sc.scrollgt_on_path()
    if not sr.joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    return sr.module(args.joins, "stitch_joins")


def cube(args) -> None:
    cubes, _key = sr.SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_file = args.out / args.set / args.cube / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: each cube runs once")
    recorded = json.loads(args.a6.read_text())["cubes"][args.set][args.cube]
    joins = load(args)
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
    else:
        ct = sc.cube_image(args.cube)
    n, blocks, digests = ci.cube_blocks(cli, args.cube, ct, args.fields / args.cube)
    result = measure(blocks, joins, np.zeros(3, int), np.asarray(ct.shape[::-1]))
    problems = problems_of(result, recorded["rows"], recorded["check"]["joins"])
    write(out_file, {"set": args.set, "cube": args.cube, "size": n, "block": n // 2, **result,
                     "cube_fields_sha256": ci.checked_hashes(digests),
                     "reproduced": not problems, "problems": problems})  # fmt: skip


def zone(args) -> None:
    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    producer, reference = zi.zone_record(args.work)
    recorded = json.loads(args.a6.read_text())["zone"]
    joins = load(args)
    from vesuvius.afv_spline_generator import cli

    blocks, reach_low, reach_high, fields = zi.zone_blocks(
        args.work, cli, producer, reference
    )
    result = measure(blocks, joins, reach_low, reach_high)
    problems = problems_of(
        result, recorded["rows"], recorded["check"]["joins"], row=lambda r: r["zone"]
    )
    write(
        out_file,
        {
            "cube": dz.CUBE,
            **result,
            "context_sha256": producer["context_sha256"],
            "zone_fields": fields,
            "reproduced": not problems,
            "problems": problems,
        },
    )


def write(path: Path, out: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1))
    print(f"{path.parent.name}: trim joins {len(out['trim_joins'])} "
          f"({sum(j['kind'] == 'overlap' for j in out['trim_joins'])} overlap), main overlaps "
          f"{len(out['main_overlaps'])}: {out['problems'] or 'reproduced'}", flush=True)  # fmt: skip


def spread(values: list[float]) -> dict:
    """How a list of distances is spread: count, share at or under LINE, and quantiles."""
    if not values:
        return {"n": 0}
    v = np.asarray(values, float)
    return {"n": len(v), "at_or_under_line": int((v <= LINE).sum()), "share_at_or_under_line": round(float((v <= LINE).mean()), 4),
            **{f"q{q}": round(float(np.percentile(v, q)), 3) for q in (50, 90, 95)}, "max": round(float(v.max()), 3),
            "over_line": sorted(round(float(x), 3) for x in v[v > LINE])}  # fmt: skip


def summary(results: dict) -> dict:
    """One set's trim joins and main's overlap joins, pooled over its cubes."""
    joins = [j for r in results.values() for j in r["trim_joins"]]
    overlaps = [j for j in joins if j["kind"] == "overlap"]
    gaps = [j for j in joins if j["kind"] != "overlap"]
    return {
        "cubes": len(results),
        "trim_overlap": spread([j["median"] for j in overlaps]),
        "trim_overlap_not_in_main": spread(
            [j["median"] for j in overlaps if not j["in_main"]]
        ),
        "trim_gap": {
            "n": len(gaps),
            "kinds": sorted({j["kind"] for j in gaps}),
            "lateral": spread(
                [j["lateralVoxels"] for j in gaps if "lateralVoxels" in j]
            ),
        },  # fmt: skip
        "main_overlap": spread(
            [x for r in results.values() for x in r["main_overlaps"]]
        ),
        "by_cube": {
            c: {
                "trim_overlap": sum(j["kind"] == "overlap" for j in r["trim_joins"]),
                "over_line": sum(
                    j["kind"] == "overlap" and j["median"] > LINE
                    for j in r["trim_joins"]
                ),
            }
            for c, r in results.items()
        },  # fmt: skip
    }


def verdict(s3: dict) -> str:
    t = s3["trim_overlap"]
    if not t["n"]:
        return "NO_TRIM_JOINS"
    return (
        "TRIM_JOINS_TIGHT"
        if t["share_at_or_under_line"] >= TIGHT_SHARE
        else "TRIM_JOINS_SPREAD"
    )


def saved_zone_problems(row: dict) -> list[str]:
    problems = zi.field_problems(row)
    if row.get("cube") != dz.CUBE:
        problems.append("wrong zone cube")
    # The original zone row predates both the context and prediction hashes.
    if "context_sha256" in row or "zone_fields" in row:
        expected = json.loads(xd.RECORD_107.read_text())["result"]["context_sha256"]
        if row.get("context_sha256") != expected:
            problems.append("wrong zone context hash")
        if "zone_fields" not in row:
            problems.append("missing zone field hashes")
    return problems


def record(args) -> None:
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    results, missing = {}, []
    for s, (cubes, _k) in sr.SETS.items():
        for c in cubes:
            f = args.out / s / c / "result.json"
            if f.exists():
                results.setdefault(s, {})[c] = json.loads(f.read_text())
            else:
                missing.append(f"{s}/{c}")
    zf = args.out / "zone" / "result.json"
    zone_result = json.loads(zf.read_text()) if zf.exists() else None
    if zone_result is None:
        missing.append("zone")
    problems = ci.saved_cube_problems(results, allow_size_only=True)
    runs = [
        (f"{group}/{cube}", row)
        for group, cubes in results.items()
        for cube, row in cubes.items()
    ]
    if zone_result is not None:
        problems.extend(f"zone: {p}" for p in saved_zone_problems(zone_result))
        runs.append(("zone", zone_result))
    for label, row in runs:
        problems.extend(f"{label}: {p}" for p in row["problems"])
        if row.get("reproduced") is not True and not row["problems"]:
            problems.append(f"{label}: reproduction did not pass")
    sets = {s: summary(results[s]) for s in results}
    out = {"finding": 140, "addendum": 7, "line": LINE, "tight_share": TIGHT_SHARE,
           "verdict": "DOES_NOT_RUN" if problems or missing else verdict(sets["scroll3"]),
           "problems": problems, "missing": missing, **sets,
           "zone": summary({"zone": zone_result}) if zone_result else None,
           "sha256": {"joins_stitch": sr.JOINS_STITCH_SHA256, **sr.PACKAGE_2434_SHA256},
           "cubes": results, "zone_run": zone_result}  # fmt: skip
    args.record.write_text(json.dumps(out, indent=1))
    print(
        f"verdict {out['verdict']}: Scroll 3 trim overlap joins {sets.get('scroll3', {}).get('trim_overlap')}",
        flush=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = ("--out", "--pr", "--pr1934", "--joins", "--a6")
    c = sub.add_parser("cube")
    c.add_argument("set", choices=sorted(sr.SETS))
    c.add_argument("cube")
    for name in ("--fields", *common):
        c.add_argument(name, type=Path, required=True)
    z = sub.add_parser("zone")
    for name in ("--work", *common):
        z.add_argument(name, type=Path, required=True)
    r = sub.add_parser("record")
    for name in ("--out", "--record"):
        r.add_argument(name, type=Path, required=True)
    args = ap.parse_args()
    {"cube": cube, "zone": zone, "record": record}[args.cmd](args)


if __name__ == "__main__":
    main()
