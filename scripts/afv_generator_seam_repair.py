"""Finding 140: the repaired seam trim of villa #2711 on findings 106's and 109's cached fiber fields.

Three arms per cube, from the cached `real` fields (each block predicted from its own crop), so only the trim differs:
  main      untrimmed; must equal the cube's recorded real/main row
  trim      finding 106's trim (its first form on Scroll 3, its zone form on Scrolls 1 and 5); must equal the recorded
            real/patched (Scroll 3) or real/trim (Scrolls 1 and 5) row
  repaired  the review-repaired trim: each block trimmed against the untrimmed splines of the blocks whose read box
            meets its own, as villa's `generate` does once it holds each block until its neighbours are fitted

Usage (the generator's venv, CPU):
  python -I scripts/afv_generator_seam_repair.py run SET CUBE --fields DIR --out DIR --pr PR_SRC --old-first PATH \
      --old-zone PATH --repaired PATH
  python -I scripts/afv_generator_seam_repair.py verdict --out DIR --record RECORD
  python -I scripts/afv_generator_seam_repair.py zone --work F107_WORK --out DIR --pr PR_SRC --old-zone PATH \
      --repaired PATH   (addendum 1: finding 107's 1024³ zone, described)
  addendum 2, villa #2434 in both arms (GATED = --out DIR --pr PKG_2434 --pr1934 PR_SRC --repaired HEAD_STITCH
      --gate GATE_OUT --f140 RECORD; GATE_OUT holds `run scroll3 GATE_CUBE`'s result, as finding 140 ran it):
  python -I scripts/afv_generator_seam_repair.py after2434 SET CUBE --fields DIR GATED
  python -I scripts/afv_generator_seam_repair.py zone2434 --work F107_WORK GATED
  python -I scripts/afv_generator_seam_repair.py record2434 --out DIR --gate GATE_OUT --f140 RECORD --record RECORD
  addendum 3, the outcome-checked trim (CHECKED = --out DIR --pr PKG_2434 --pr1934 PR_SRC --repaired HEAD_STITCH
      --checked CHECKED_STITCH --a2 A2_RECORD); main and repaired must equal addendum 2's recorded rows:
  python -I scripts/afv_generator_seam_repair.py checked SET CUBE --fields DIR CHECKED
  python -I scripts/afv_generator_seam_repair.py zonechecked --work F107_WORK CHECKED
  python -I scripts/afv_generator_seam_repair.py recordchecked --out DIR --a2 A2_RECORD --record RECORD
SET is scroll3 (finding 106's eight cubes) or confirm (finding 109's ten).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import statistics
import sys
import tempfile
import time
from bisect import insort
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afv_generator_block_seams as bs  # noqa: E402
import afv_generator_cross_block_duplicates as xd  # noqa: E402
import afv_generator_seam_confirmation as sc  # noqa: E402

SETS = {
    "scroll3": (tuple(bs.HELD_OUT), "real/patched"),
    "confirm": (tuple(sc.CUBES), "real/trim"),
}
UP_LINE, KEEP_MEDIAN, LOSE_MEDIAN, LOST_LINE = 7, 0.06, 0.03, 190

# Addendum 2: #1934's package with villa #2434's diff, the four files it changes, and #2711's head stitch.py.
PATCH_2434_SHA256 = "d4f47ea84dec479f55fd97e3ecc335ddff146d910899c0536a359c900850828a"
PACKAGE_2434_SHA256 = {
    "cleanup.py": "8a488f150cf529fc34d7db973f4e82058c511f040fb0379d9c11b0d0c48258a2",
    "extend/catalog.py": "5310073ba5db29aff3791740cec07702a2695a4978f0bf620ce0f12e6c7838dc",
    "extend/expander.py": "b575b5d7733829ecd948dbfd7c588884c6cec41fe1734736401403b9adb6bc19",
    "extend/stitch.py": "ddd4cfd9a1c2838c4133b932a7f3091231fa18cfa4299393198c411ea96698d5",
}
REPAIRED_HEAD_SHA256 = (
    "60d4bc10e53767f67cdef1759000d638f105d002219cd2a301bde9d98c7927c0"  # 8a7f76803
)
GATE_CUBE = "s3_00994_00494_01994_512"
LOST_MARGIN = 18  # finding 140's 190 = main's 172 + 18

# Addendum 3: the outcome-checked trim, extend/stitch.py of the owner's villa branch fiber-trim-outcome-check
# (c8c642293, on #2711's head 8a7f76803; not pushed). Its trim_zone keeps the trims only where every fiber main
# writes lies within COVER_RADIUS voxels of one written fiber.
CHECKED_COMMIT = "c8c642293"
CHECKED_STITCH_SHA256 = (
    "6f73a0f5200e61c7394c609afcc12d0696ae4a547ed9513f29a4b18ce26885db"
)
COVER_RADIUS = 3.0  # trim_zone's radius (stitch.MATCH_RADIUS)
OFF_BINS = (
    4.0,
    6.0,
    10.0,
)  # how far an uncovered main fiber lies from its nearest single fiber, described


def module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(
        f"vesuvius.afv_spline_generator.extend.{name}", path
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def meeting(blocks) -> list[list[int]]:
    """For each block, the other blocks whose read box meets its own."""
    return [[j for j, (lo2, hi2, *_r) in enumerate(blocks) if j != i and np.all(lo2 < hi) and np.all(lo < hi2)]
            for i, (lo, hi, *_rest) in enumerate(blocks)]  # fmt: skip


def stitch_repaired(blocks, trim, reach_low_xyz, reach_high_xyz, black):
    """`cli.generate` with the repaired trim: every block's splines fitted, then each trimmed against its neighbours'."""
    from vesuvius.afv_spline_generator.cleanup import clean
    from vesuvius.afv_spline_generator.extend.stitch import Stitcher

    fitted = [
        xd.fit_block(i, low, high, ct_block, field, black)
        for i, (low, high, _origin, _size, ct_block, field) in enumerate(blocks)
    ]
    meets = meeting(blocks)
    with tempfile.TemporaryDirectory(prefix="afv-stitch-") as scratch:
        st = Stitcher(scratch)
        try:
            for i, (low, high, origin, size, _ct, _f) in enumerate(blocks):
                neighbours = [(family, np.asarray(points) + blocks[j][0][::-1], blocks[j][0][::-1], blocks[j][1][::-1])
                              for j in meets[i] for family, points in fitted[j]]  # fmt: skip
                traces = trim(
                    fitted[i],
                    low[::-1],
                    high[::-1],
                    reach_low_xyz[::-1],
                    reach_high_xyz[::-1],
                    neighbours,
                )
                st.add_block(f"block-{i}", low.tolist(), (high - low).tolist(), traces,
                             (np.asarray(origin), np.asarray(origin) + np.asarray(size)))  # fmt: skip
            traces = st.stitched()
        finally:
            st.close()
    return clean(traces, bs.MAX_JOIN_ANGLE, bs.MIN_LENGTH, black, bs.BLACK_DISTANCE)


def score(fibers, families, skel, reference, n) -> dict:
    import afv_to_labels
    from scrollgt.fibers.eval_trace import score_tracing

    labels = afv_to_labels.rasterize({k: afv_to_labels.to_cube_zyx(v, (0, 0, 0)) for k, v in enumerate(fibers)},
                                     (n,) * 3)  # fmt: skip
    row = {
        f"tol{int(t)}": score_tracing(skel, labels, tolerance=t).as_row()
        for t in bs.TOLS
    }
    row["written"] = len(fibers)
    row["length"] = round(float(sum(bs.dense(f)[1][-1] for f in fibers)), 1)
    row["duplicated_share"] = round(bs.duplicated_share(fibers, families), 4)
    row["crossings"] = bs.crossing_kinds(
        bs.crossings(reference[0], reference[1], n), fibers, families
    )
    return row


def run(args) -> None:
    cubes, trim_key = SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_dir = args.out / args.set / args.cube
    if (out_dir / "result.json").exists():
        raise SystemExit(f"{out_dir / 'result.json'} exists: each cube runs once")
    fields = args.fields / args.cube
    recorded = json.loads((fields / "result.json").read_text())
    bs.load(
        args.pr, args.old_first
    )  # puts the #1934 head's package and ScrollGT on the path
    sc.scrollgt_on_path()
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    first, zone = (
        module(args.old_first, "stitch_first"),
        module(args.old_zone, "stitch_zone"),
    )
    repaired = module(args.repaired, "stitch_repaired")
    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")

        def old_trim(traces, low, high, _reach_low, reach_high):
            return first.trim_cut_ends(traces, low, high, reach_high)
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
        old_trim = zone.trim_cut_ends
    n = ct.shape[0]
    shape = np.asarray(ct.shape[::-1])

    def field_of(arm, i, sl):
        return np.load(fields / f"prob_real_{i}.npy")

    blocks = sc.blocks_of(cli, "real", ct, field_of)
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    ref = np.load(fields / "one_main_fibers.npz")
    reference = ([ref["points"][a:b] for a, b in zip(ref["offsets"][:-1], ref["offsets"][1:], strict=True)],
                 [int(f) for f in ref["family"]])  # fmt: skip
    zero = np.zeros(3, int)
    rows = {}
    for arm, make in (
        (
            "main",
            lambda: xd.stitch_blocks(
                blocks, sc.untrimmed, zero, shape, ExteriorBlack(zero, shape), Catalog
            ),
        ),
        (
            "trim",
            lambda: xd.stitch_blocks(
                blocks, old_trim, zero, shape, ExteriorBlack(zero, shape), Catalog
            ),
        ),
        (
            "repaired",
            lambda: stitch_repaired(
                blocks, repaired.trim_cut_ends, zero, shape, ExteriorBlack(zero, shape)
            ),
        ),
    ):
        traces = make()
        fibers = [np.asarray(t["points"], np.float64) for t in traces]
        families = [int(t["family"]) for t in traces]
        rows[arm] = score(fibers, families, skel, reference, n)
        r4 = rows[arm]["tol4"]
        print(f"{args.cube} {arm:8s} written {rows[arm]['written']:4d} dup {rows[arm]['duplicated_share']:.3f} "
              f"crossings {rows[arm]['crossings']} | t4 {r4['erl_merge_penalized']} m{r4['merges']}", flush=True)  # fmt: skip
    problems = []
    for arm, key in (("main", "real/main"), ("trim", trim_key)):
        if (
            json.loads(json.dumps(rows[arm])) != recorded["rows"][key]
        ):  # as the record stores it
            problems.append(f"{arm} does not reproduce the recorded {key} row")
    out = {"finding": 140, "set": args.set, "cube": args.cube, "size": n, "block": n // 2, "rows": rows,
           "reproduced": not problems, "problems": problems,
           "sha256": {"old_first": sha(args.old_first), "old_zone": sha(args.old_zone),
                      "repaired_stitch": sha(args.repaired)}}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def zone_row(fibers, families, skel, dz) -> dict:
    """Finding 107's row for one variant of its 1024³ zone (`afv_generator_default_zone.run`'s, unchanged)."""
    import afv_to_labels
    from scrollgt.fibers.eval_trace import score_tracing

    lo, hi = np.full(3, dz.PAD), np.full(3, dz.PAD + dz.SIZE)
    labels = afv_to_labels.rasterize({k: afv_to_labels.to_cube_zyx(v, (dz.PAD,) * 3) for k, v in enumerate(fibers)},
                                     (dz.SIZE,) * 3)  # fmt: skip
    inside = [bs.dense(f)[0] for f in fibers]
    inside = [p[np.all((p >= lo) & (p < hi), axis=1)] for p in inside]
    return {
        "zone": {
            "written": len(fibers),
            "length": round(float(sum(bs.dense(f)[1][-1] for f in fibers)), 1),
            "duplicated_share": round(bs.duplicated_share(fibers, families), 4),
        },
        "cube": {
            "written_inside": sum(len(p) > 0 for p in inside),
            "duplicated_share": round(dz.duplicated_share_in(fibers, families, lo, hi), 4),
            **{f"tol{int(t)}": score_tracing(skel, labels, tolerance=t).as_row() for t in bs.TOLS},
        },
    }  # fmt: skip


def zone(args) -> None:
    """Addendum 1: finding 107's 1024³ zone from its cached fields, main and its trim gated on its recorded rows."""
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work  # finding 107's work directory, read only
    recorded = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if (
        missing
        or recorded["identity_problems"]
        or sha(args.old_zone) != dz.PATCHED_STITCH_SHA256
    ):
        raise SystemExit(f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}, "
                         f"zone trim {sha(args.old_zone)[:16]}")  # fmt: skip
    bs.load(args.pr, args.old_zone)
    sc.scrollgt_on_path()
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    old, repaired = (
        module(args.old_zone, "stitch_zone"),
        module(args.repaired, "stitch_repaired"),
    )
    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append((low, high, origin, size, np.asarray(ct[sl]),
                       (lambda i=i: np.load(work / f"prob_block_{i}.npy"))))  # fmt: skip
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    rows = {}
    for variant, make in (
        ("main", lambda: xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                          ExteriorBlack(reach_low, reach_high), Catalog)),
        ("patched", lambda: xd.stitch_blocks(blocks, old.trim_cut_ends, reach_low, reach_high,
                                             ExteriorBlack(reach_low, reach_high), Catalog)),
        ("repaired", lambda: stitch_repaired(blocks, repaired.trim_cut_ends, reach_low, reach_high,
                                             ExteriorBlack(reach_low, reach_high))),
    ):  # fmt: skip
        traces = make()
        fibers = [np.asarray(t["points"], np.float64) for t in traces]
        families = [int(t["family"]) for t in traces]
        rows[variant] = zone_row(fibers, families, skel, dz)
        z, c = rows[variant]["zone"], rows[variant]["cube"]
        print(f"{variant:8s} zone written {z['written']} dup {z['duplicated_share']:.3f} | cube dup "
              f"{c['duplicated_share']:.3f} t2 {c['tol2']['erl_merge_penalized']} m{c['tol2']['merges']} "
              f"t4 {c['tol4']['erl_merge_penalized']} m{c['tol4']['merges']}", flush=True)  # fmt: skip
    problems = [f"{v} does not reproduce finding 107's row" for v in ("main", "patched")
                if json.loads(json.dumps(rows[v])) != recorded["rows"][v]]  # fmt: skip
    out = {"finding": 140, "addendum": 1, "cube": dz.CUBE, "zone": dz.ZONE, "block": dz.BLOCK, "rows": rows,
           "reproduced": not problems, "problems": problems,
           "sha256": {"old_zone": sha(args.old_zone), "repaired_stitch": sha(args.repaired),
                      "context": recorded["context_sha256"]}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def gain(row, base, tol="tol4") -> float:
    return row[tol]["erl_merge_penalized"] / base[tol]["erl_merge_penalized"] - 1


def summary(results: dict) -> dict:
    g = {c: gain(r["rows"]["repaired"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: gain(r["rows"]["repaired"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    cov = {c: r["rows"]["repaired"]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
           for c, r in results.items()}  # fmt: skip
    cov_trim = {c: r["rows"]["trim"]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
                for c, r in results.items()}  # fmt: skip
    lost = {
        arm: sum(r["rows"][arm]["crossings"]["lost"] for r in results.values())
        for arm in ("main", "trim", "repaired")
    }
    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "merges_tol2": {
            arm: sum(r["rows"][arm]["tol2"]["merges"] for r in results.values())
            for arm in ("main", "trim", "repaired")
        },  # fmt: skip
        "duplicated_share_median": {
            arm: round(
                statistics.median(
                    r["rows"][arm]["duplicated_share"] for r in results.values()
                ),
                4,
            )
            for arm in ("main", "trim", "repaired")
        },  # fmt: skip
        "lost_crossings": lost,
        "coverage_tol4_median_change": {
            "trim": round(statistics.median(cov_trim.values()), 4),
            "repaired": round(statistics.median(cov.values()), 4),
        },  # fmt: skip
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
    }


def verdict(s3: dict) -> str:
    if (
        s3["up_tol4"] >= UP_LINE
        and s3["median_gain_tol4"] >= KEEP_MEDIAN
        and s3["lost_crossings"]["repaired"] <= LOST_LINE
    ):
        return "REPAIR_KEEPS_THE_GAIN"
    if s3["median_gain_tol4"] < LOSE_MEDIAN or s3["up_tol4"] <= 5:
        return "REPAIR_LOSES_THE_GAIN"
    return "REPAIR_PARTLY"


def package_problems(old_src: Path, new_src: Path) -> list[str]:
    """Addendum 2's package gate: #1934's package file for file, but for #2434's four files."""
    old, new = (p / "vesuvius" / "afv_spline_generator" for p in (old_src, new_src))
    names = {p.relative_to(old).as_posix() for p in old.rglob("*.py")}
    found = {p.relative_to(new).as_posix() for p in new.rglob("*.py")}
    problems = [f"{n} missing from the #2434 package" for n in sorted(names - found)]
    problems += [f"{n} is not in #1934's package" for n in sorted(found - names)]
    for n in sorted(names & found):
        want = PACKAGE_2434_SHA256.get(n) or sha(old / n)
        if sha(new / n) != want:
            problems.append(f"{n} sha256 {sha(new / n)[:16]}, want {want[:16]}")
    return problems


def joins_a_shared_end() -> bool:
    """#2434's test case on the loaded stitcher: two splines meeting at one end point chain into one fiber."""
    from vesuvius.afv_spline_generator.extend.stitch import Stitcher

    def line(x0, x1):
        x = np.arange(x0, x1 + 0.25, 0.5)
        return np.stack([np.full_like(x, 48.0), np.full_like(x, 48.0), x], axis=1)

    with tempfile.TemporaryDirectory(prefix="afv-2434-") as scratch:
        st = Stitcher(scratch)
        try:
            st.add_block("block-0", [0, 0, 0], [320, 96, 96], [("V", line(10, 60)), ("V", line(60, 130))],
                         (np.zeros(3), np.array([320, 96, 96])))  # fmt: skip
            return len(list(st.chains())) == 1
        finally:
            st.close()


def gate_problems(gate_dir: Path, f140: dict) -> list[str]:
    """Addendum 2's reproduction gate: the gate cube rerun as finding 140 ran it."""
    path = gate_dir / "scroll3" / GATE_CUBE / "result.json"
    if not path.exists():
        return [f"{path} missing: the gate cube has not run"]
    g, recorded = json.loads(path.read_text()), f140["cubes"]["scroll3"][GATE_CUBE]
    problems = [f"gate: {p}" for p in g["problems"]]
    if g["rows"]["repaired"] != recorded["rows"]["repaired"]:
        problems.append("gate: repaired does not reproduce finding 140's row")
    if g["sha256"] != recorded["sha256"]:
        problems.append("gate: not the files finding 140 ran")
    return problems


def load_2434(args) -> None:
    """Gate the #2434 package and the repaired file, then put the package on the path."""
    f140 = json.loads(args.f140.read_text())
    problems = gate_problems(args.gate, f140) + package_problems(args.pr1934, args.pr)
    if sha(args.repaired) != REPAIRED_HEAD_SHA256:
        problems.append(
            f"repaired stitch.py sha256 {sha(args.repaired)[:16]}, not 8a7f76803's"
        )
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.repaired)
    sc.scrollgt_on_path()
    if not joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )


def after2434(args) -> None:
    """Addendum 2: main and the repaired trim, both with #2434, on finding 140's cached fields."""
    cubes, _key = SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_dir = args.out / args.set / args.cube
    if (out_dir / "result.json").exists():
        raise SystemExit(f"{out_dir / 'result.json'} exists: each cube runs once")
    fields = args.fields / args.cube
    load_2434(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    repaired = module(args.repaired, "stitch_repaired")
    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    n = ct.shape[0]
    shape = np.asarray(ct.shape[::-1])
    blocks = sc.blocks_of(
        cli, "real", ct, lambda arm, i, sl: np.load(fields / f"prob_real_{i}.npy")
    )
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    ref = np.load(fields / "one_main_fibers.npz")
    reference = ([ref["points"][a:b] for a, b in zip(ref["offsets"][:-1], ref["offsets"][1:], strict=True)],
                 [int(f) for f in ref["family"]])  # fmt: skip
    zero = np.zeros(3, int)
    rows = {}
    for arm, make in (
        ("main", lambda: xd.stitch_blocks(blocks, sc.untrimmed, zero, shape, ExteriorBlack(zero, shape), Catalog)),
        ("repaired", lambda: stitch_repaired(blocks, repaired.trim_cut_ends, zero, shape, ExteriorBlack(zero, shape))),
    ):  # fmt: skip
        traces = make()
        fibers = [np.asarray(t["points"], np.float64) for t in traces]
        families = [int(t["family"]) for t in traces]
        rows[arm] = score(fibers, families, skel, reference, n)
        r4 = rows[arm]["tol4"]
        print(f"{args.cube} {arm:8s} written {rows[arm]['written']:4d} dup {rows[arm]['duplicated_share']:.3f} "
              f"crossings {rows[arm]['crossings']} | t4 {r4['erl_merge_penalized']} m{r4['merges']}", flush=True)  # fmt: skip
    out = {"finding": 140, "addendum": 2, "set": args.set, "cube": args.cube, "size": n, "block": n // 2,
           "rows": rows, "sha256": {"repaired_stitch": sha(args.repaired), **PACKAGE_2434_SHA256}}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=1))


def zone2434(args) -> None:
    """Addendum 2 on finding 107's 1024³ zone: main and the repaired trim, both with #2434, described."""
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    load_2434(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    repaired = module(args.repaired, "stitch_repaired")
    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append((low, high, origin, size, np.asarray(ct[sl]),
                       (lambda i=i: np.load(work / f"prob_block_{i}.npy"))))  # fmt: skip
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    rows = {}
    for variant, make in (
        ("main", lambda: xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                          ExteriorBlack(reach_low, reach_high), Catalog)),
        ("repaired", lambda: stitch_repaired(blocks, repaired.trim_cut_ends, reach_low, reach_high,
                                             ExteriorBlack(reach_low, reach_high))),
    ):  # fmt: skip
        traces = make()
        fibers = [np.asarray(t["points"], np.float64) for t in traces]
        families = [int(t["family"]) for t in traces]
        rows[variant] = zone_row(fibers, families, skel, dz)
        z, c = rows[variant]["zone"], rows[variant]["cube"]
        print(f"{variant:8s} zone written {z['written']} dup {z['duplicated_share']:.3f} | cube dup "
              f"{c['duplicated_share']:.3f} t2 {c['tol2']['erl_merge_penalized']} m{c['tol2']['merges']} "
              f"t4 {c['tol4']['erl_merge_penalized']} m{c['tol4']['merges']}", flush=True)  # fmt: skip
    out = {"finding": 140, "addendum": 2, "cube": dz.CUBE, "zone": dz.ZONE, "block": dz.BLOCK, "rows": rows,
           "sha256": {"repaired_stitch": sha(args.repaired), "context": recorded["context_sha256"],
                      **PACKAGE_2434_SHA256}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))


def summary2434(results: dict, f140_cubes: dict) -> dict:
    """Repaired over main, both with #2434; and #2434's own effect on main against finding 140's main row."""
    g = {c: gain(r["rows"]["repaired"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: gain(r["rows"]["repaired"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    on_main = {
        c: gain(r["rows"]["main"], f140_cubes[c]["rows"]["main"])
        for c, r in results.items()
    }
    cov = {c: r["rows"]["repaired"]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
           for c, r in results.items()}  # fmt: skip
    arms = ("main", "repaired")
    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "merges_tol2": {a: sum(r["rows"][a]["tol2"]["merges"] for r in results.values()) for a in arms},
        "duplicated_share_median": {a: round(statistics.median(r["rows"][a]["duplicated_share"]
                                                               for r in results.values()), 4) for a in arms},
        "lost_crossings": {a: sum(r["rows"][a]["crossings"]["lost"] for r in results.values()) for a in arms},
        "coverage_tol4_median_change": round(statistics.median(cov.values()), 4),
        "main_change_from_2434_tol4_median": round(statistics.median(on_main.values()), 4),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
    }  # fmt: skip


def verdict2434(s3: dict) -> str:
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= UP_LINE
        and s3["median_gain_tol4"] >= KEEP_MEDIAN
        and lost["repaired"] <= lost["main"] + LOST_MARGIN
    ):
        return "GAIN_HOLDS_AFTER_2434"
    if s3["median_gain_tol4"] < LOSE_MEDIAN or s3["up_tol4"] <= 5:
        return "GAIN_LOST_AFTER_2434"
    return "GAIN_PARTLY_AFTER_2434"


def record2434(args) -> None:
    """Addendum 2's record, written once: the gate, the verdict on Scroll 3, Scrolls 1 and 5, and the zone."""
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    f140 = json.loads(args.f140.read_text())
    problems = gate_problems(args.gate, f140)
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in SETS}  # fmt: skip
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    zone_file = args.out / "zone" / "result.json"
    s3 = (
        summary2434(results["scroll3"], f140["cubes"]["scroll3"])
        if len(results["scroll3"]) == 8
        else None
    )
    record = {
        "finding": 140,
        "addendum": 2,
        "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict2434(s3),
        "problems": problems,
        "missing": missing,
        "scroll3": s3,
        "confirm": summary2434(results["confirm"], f140["cubes"]["confirm"]) if results["confirm"] else None,
        "zone": json.loads(zone_file.read_text())["rows"] if zone_file.exists() else None,
        "lines": {"up": UP_LINE, "keep_median": KEEP_MEDIAN, "lose_median": LOSE_MEDIAN, "lost_margin": LOST_MARGIN},
        "sha256": {"patch_2434": PATCH_2434_SHA256, "repaired_stitch": REPAIRED_HEAD_SHA256, **PACKAGE_2434_SHA256},
        "cubes": results,
    }  # fmt: skip
    args.record.write_text(json.dumps(record, indent=1) + "\n")
    print(
        json.dumps(
            {
                k: record[k]
                for k in ("verdict", "problems", "missing", "scroll3", "confirm")
            },
            indent=1,
        )
    )


def sampled(points, step: float) -> np.ndarray:
    """The polyline `points` with each segment sampled at most `step` voxels apart, its vertices included."""
    points = np.asarray(points, np.float64)
    if len(points) < 2:
        return points
    return np.concatenate([np.linspace(a, b, 1 + int(np.ceil(np.linalg.norm(b - a) / step)))
                           for a, b in zip(points[:-1], points[1:], strict=True)])  # fmt: skip


def farthest(line: np.ndarray, points: np.ndarray) -> float:
    """The largest distance from a point of `line` to the polyline `points`, by exact point-to-segment distance."""
    points = np.asarray(points, np.float64)
    a, b = (points[:-1], points[1:]) if len(points) > 1 else (points, points)
    ab = b - a
    norm = np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-12)
    worst = 0.0
    for chunk in np.array_split(line, max(1, len(line) // 256)):
        rel = chunk[:, None, :] - a[None]
        t = np.clip(np.einsum("pij,ij->pi", rel, ab) / norm, 0.0, 1.0)
        d = np.linalg.norm(rel - t[..., None] * ab[None], axis=2).min(axis=1)
        worst = max(worst, float(d.max()))
    return worst


def uncovered_main(main, other, radius: float = COVER_RADIUS) -> dict:
    """How the fibers `main` writes fare in `other` (each a list of (points, family)).

    A main fiber is covered when one fiber of `other`, of its family, lies within `radius` voxels of every point of
    it (its segments sampled every 0.25 voxels; exact distance to the other fiber's segments). Independent of
    trim_zone's own check, which samples both fibers every 0.5 voxels and measures to the samples. For an uncovered
    fiber, `off` bins its distance from the nearest single fiber of its family (`none`: none within 10 voxels).
    """
    from scipy.spatial import cKDTree

    def key(points, family):
        return family, np.ascontiguousarray(points, np.float64).tobytes()

    same = {key(p, f) for p, f in other}
    dense = [sampled(p, 0.5) for p, _f in other]
    owner = np.repeat(np.arange(len(other)), [len(d) for d in dense])
    tree = cKDTree(np.concatenate(dense)) if other else None
    out: dict = {"fibers": len(main), "identical": 0, "uncovered": 0, "uncovered_length": 0.0,
                 "off": {**{f"<={b:g}": 0 for b in OFF_BINS}, f">{OFF_BINS[-1]:g}": 0, "none": 0}}  # fmt: skip
    for points, family in main:
        if key(points, family) in same:
            out["identical"] += 1
            continue
        line = sampled(points, 0.25)
        near = set()
        if tree is not None:
            for ks in tree.query_ball_point(line[::8], 10.0):
                near.update(int(owner[k]) for k in ks)
        best = min(
            (farthest(line, other[c][0]) for c in near if other[c][1] == family),
            default=np.inf,
        )
        if best <= radius:
            continue
        out["uncovered"] += 1
        out["uncovered_length"] += (
            float(bs.dense(np.asarray(points, np.float64))[1][-1])
            if len(points) > 1
            else 0.0
        )
        if not np.isfinite(best) or best > 10.0:
            label = "none" if not np.isfinite(best) else f">{OFF_BINS[-1]:g}"
        else:
            label = next(f"<={b:g}" for b in OFF_BINS if best <= b)
        out["off"][label] += 1
    out["uncovered_length"] = round(out["uncovered_length"], 1)
    return out


def digest(traces) -> str:
    """One hash of a list of written fibers, families and points in order."""
    h = hashlib.sha256()
    for t in traces:
        h.update(str(int(t["family"])).encode())
        h.update(np.ascontiguousarray(t["points"], np.float64).tobytes())
    return h.hexdigest()


def stitch_checked(blocks, checked, reach_low_xyz, reach_high_xyz, black):
    """`cli.generate` at the outcome-checked head (c8c642293): each block stitched as main does once it is fitted,
    then trim_zone on every block's splines as fitted. Returns the fibers main writes there, the fibers written, and
    how the check went (whether the trims stood, the fibers that failed each round, and its seconds)."""
    from vesuvius.afv_spline_generator.cleanup import clean

    def writes(zone):
        return clean(
            zone.stitched(), bs.MAX_JOIN_ANGLE, bs.MIN_LENGTH, black, bs.BLACK_DISTANCE
        )

    failed_by_round: list[int] = []
    own = checked._uncovered

    def counted(fibers, written, radius):
        failed = own(fibers, written, radius)
        failed_by_round.append(len(failed))
        return failed

    held = []
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="afv-stitch-") as scratch:
        st = checked.Stitcher(scratch)
        try:
            for i, (low, high, origin, size, ct_block, field) in enumerate(blocks):
                block = (f"block-{i}", low.tolist(), (high - low).tolist(),
                         xd.fit_block(i, low, high, ct_block, field, black),
                         (np.asarray(origin), np.asarray(origin) + np.asarray(size)))  # fmt: skip
                st.add_block(*block)
                held.append(block)
            main = writes(st)
            stitched = time.perf_counter()
            checked._uncovered = counted
            try:
                trimmed = checked.trim_zone(
                    Path(scratch) / "trim",
                    held,
                    (reach_low_xyz, reach_high_xyz),
                    writes,
                    main,
                )
            finally:
                checked._uncovered = own
            zoned = time.perf_counter()
            if trimmed is not None:
                st.close()
                st = trimmed
            written = writes(st)
        finally:
            st.close()
    check = {"kept": trimmed is not None, "rounds": len(failed_by_round), "failed_by_round": failed_by_round,
             "seconds": {"fit_stitch_and_write": round(stitched - start, 1), "trim_zone": round(zoned - stitched, 1),
                         "total": round(time.perf_counter() - start, 1)}}  # fmt: skip
    return main, written, check


def load_checked(args):
    """Gate the #2434 package and both trims' files, put the package on the path, and load the two stitch.py."""
    problems = package_problems(args.pr1934, args.pr)
    for path, want, what in ((args.repaired, REPAIRED_HEAD_SHA256, "8a7f76803's"),
                             (args.checked, CHECKED_STITCH_SHA256, f"{CHECKED_COMMIT}'s")):  # fmt: skip
        if sha(path) != want:
            problems.append(f"{path.name} sha256 {sha(path)[:16]}, not {what}")
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.repaired)
    sc.scrollgt_on_path()
    if not joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    return module(args.repaired, "stitch_repaired"), module(
        args.checked, "stitch_checked"
    )


def three_arms(blocks, repaired, checked, reach_low, reach_high, row_of, label: str):
    """main, #2711's repaired trim and the outcome-checked trim on one set of blocks, each written and scored."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    written, seconds = {}, {}
    start = time.perf_counter()
    written["main"] = xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                       ExteriorBlack(reach_low, reach_high), Catalog)  # fmt: skip
    seconds["main"] = round(time.perf_counter() - start, 1)
    start = time.perf_counter()
    written["repaired"] = stitch_repaired(blocks, repaired.trim_cut_ends, reach_low, reach_high,
                                          ExteriorBlack(reach_low, reach_high))  # fmt: skip
    seconds["repaired"] = round(time.perf_counter() - start, 1)
    inner_main, written["checked"], check = stitch_checked(blocks, checked, reach_low, reach_high,
                                                           ExteriorBlack(reach_low, reach_high))  # fmt: skip
    seconds["checked"] = check["seconds"]["total"]
    check["main_identical"] = digest(inner_main) == digest(written["main"])
    pairs = {
        arm: [(np.asarray(t["points"], np.float64), int(t["family"])) for t in w]
        for arm, w in written.items()
    }
    rows = {
        arm: row_of([p for p, _f in v], [f for _p, f in v]) for arm, v in pairs.items()
    }
    uncovered = {
        arm: uncovered_main(pairs["main"], pairs[arm])
        for arm in ("repaired", "checked")
    }
    for arm in rows:
        lost = f" uncovered {uncovered[arm]['uncovered']}" if arm in uncovered else ""
        print(
            f"{label} {arm:8s} written {len(pairs[arm]):5d} {seconds[arm]:7.1f}s{lost}",
            flush=True,
        )
    print(f"{label} check kept {check['kept']} rounds {check['failed_by_round']} main identical "
          f"{check['main_identical']}", flush=True)  # fmt: skip
    return rows, uncovered, check, seconds


def checked_cube(args) -> None:
    """Addendum 3 on one cube: main, the repaired trim and the outcome-checked trim, all with #2434."""
    cubes, _key = SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_dir = args.out / args.set / args.cube
    if (out_dir / "result.json").exists():
        raise SystemExit(f"{out_dir / 'result.json'} exists: each cube runs once")
    recorded = json.loads(args.a2.read_text())["cubes"][args.set][args.cube]["rows"]
    fields = args.fields / args.cube
    repaired, checked = load_checked(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    n = ct.shape[0]
    shape = np.asarray(ct.shape[::-1])
    blocks = sc.blocks_of(
        cli, "real", ct, lambda arm, i, sl: np.load(fields / f"prob_real_{i}.npy")
    )
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    ref = np.load(fields / "one_main_fibers.npz")
    reference = ([ref["points"][a:b] for a, b in zip(ref["offsets"][:-1], ref["offsets"][1:], strict=True)],
                 [int(f) for f in ref["family"]])  # fmt: skip
    zero = np.zeros(3, int)
    rows, uncovered, check, seconds = three_arms(
        blocks, repaired, checked, zero, shape,
        lambda fibers, families: score(fibers, families, skel, reference, n), args.cube)  # fmt: skip
    problems = [f"{arm} does not reproduce addendum 2's row" for arm in ("main", "repaired")
                if json.loads(json.dumps(rows[arm])) != recorded[arm]]  # fmt: skip
    if not check["main_identical"]:
        problems.append("the checked arm's own main stitch differs from main")
    out = {"finding": 140, "addendum": 3, "set": args.set, "cube": args.cube, "size": n, "block": n // 2,
           "rows": rows, "uncovered": uncovered, "check": check, "seconds": seconds, "reproduced": not problems,
           "problems": problems, "sha256": {"repaired_stitch": sha(args.repaired),
                                            "checked_stitch": sha(args.checked), **PACKAGE_2434_SHA256}}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def zone_checked(args) -> None:
    """Addendum 3 on finding 107's 1024³ zone: the three arms, main and repaired gated on addendum 2's rows."""
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    a2_zone = json.loads(args.a2.read_text())["zone"]
    repaired, checked = load_checked(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append((low, high, origin, size, np.asarray(ct[sl]),
                       (lambda i=i: np.load(work / f"prob_block_{i}.npy"))))  # fmt: skip
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    rows, uncovered, check, seconds = three_arms(
        blocks, repaired, checked, reach_low, reach_high,
        lambda fibers, families: zone_row(fibers, families, skel, dz), "zone")  # fmt: skip
    problems = [f"{arm} does not reproduce addendum 2's zone row" for arm in ("main", "repaired")
                if json.loads(json.dumps(rows[arm])) != a2_zone[arm]]  # fmt: skip
    if not check["main_identical"]:
        problems.append("the checked arm's own main stitch differs from main")
    out = {"finding": 140, "addendum": 3, "cube": dz.CUBE, "zone": dz.ZONE, "block": dz.BLOCK, "rows": rows,
           "uncovered": uncovered, "check": check, "seconds": seconds, "reproduced": not problems,
           "problems": problems, "sha256": {"repaired_stitch": sha(args.repaired), "checked_stitch": sha(args.checked),
                                            "context": recorded["context_sha256"], **PACKAGE_2434_SHA256}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def summary_checked(results: dict) -> dict:
    """The checked trim over main, with the repaired trim beside it, over one set's cubes."""
    arms = ("main", "repaired", "checked")
    g = {c: gain(r["rows"]["checked"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: gain(r["rows"]["checked"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    g_rep = {
        c: gain(r["rows"]["repaired"], r["rows"]["main"]) for c, r in results.items()
    }

    def cov(arm):
        return round(statistics.median(r["rows"][arm]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
                                       for r in results.values()), 4)  # fmt: skip

    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "repaired_median_gain_tol4": round(statistics.median(g_rep.values()), 4),
        "merges_tol2": {a: sum(r["rows"][a]["tol2"]["merges"] for r in results.values()) for a in arms},
        "duplicated_share_median": {a: round(statistics.median(r["rows"][a]["duplicated_share"]
                                                               for r in results.values()), 4) for a in arms},
        "lost_crossings": {a: sum(r["rows"][a]["crossings"]["lost"] for r in results.values()) for a in arms},
        "coverage_tol4_median_change": {a: cov(a) for a in ("repaired", "checked")},
        "uncovered_main_fibers": {a: sum(r["uncovered"][a]["uncovered"] for r in results.values())
                                  for a in ("repaired", "checked")},
        "cubes_with_uncovered": {a: sum(r["uncovered"][a]["uncovered"] > 0 for r in results.values())
                                 for a in ("repaired", "checked")},
        "trims_kept_on": sum(r["check"]["kept"] for r in results.values()),
        "rounds": sorted(r["check"]["rounds"] for r in results.values()),
        "checked_over_main_seconds_median": round(statistics.median(r["seconds"]["checked"] / r["seconds"]["main"]
                                                                    for r in results.values()), 2),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
    }  # fmt: skip


def verdict_checked(s3: dict, uncovered_anywhere: int) -> str:
    if uncovered_anywhere:
        return "CHECK_DOES_NOT_HOLD"
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= UP_LINE
        and s3["median_gain_tol4"] >= KEEP_MEDIAN
        and lost["checked"] <= lost["main"] + LOST_MARGIN
    ):
        return "CHECKED_KEEPS_THE_GAIN"
    if s3["median_gain_tol4"] < LOSE_MEDIAN or s3["up_tol4"] <= 5:
        return "CHECKED_LOSES_THE_GAIN"
    return "CHECKED_PARTLY"


def record_checked(args) -> None:
    """Addendum 3's record, written once: the verdict on Scroll 3, Scrolls 1 and 5, and the zone, described."""
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in SETS}  # fmt: skip
    zone_file = args.out / "zone" / "result.json"
    zone = json.loads(zone_file.read_text()) if zone_file.exists() else None
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    missing += [] if zone else ["zone"]
    problems = [
        f"{s}/{c}: {p}"
        for s, rs in results.items()
        for c, r in rs.items()
        for p in r["problems"]
    ]
    problems += [f"zone: {p}" for p in zone["problems"]] if zone else []
    s3 = (
        summary_checked(results["scroll3"])
        if len(results["scroll3"]) == len(SETS["scroll3"][0])
        else None
    )
    anywhere = sum(
        r["uncovered"]["checked"]["uncovered"]
        for rs in results.values()
        for r in rs.values()
    )
    anywhere += zone["uncovered"]["checked"]["uncovered"] if zone else 0
    record = {
        "finding": 140,
        "addendum": 3,
        "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict_checked(s3, anywhere),
        "problems": problems,
        "missing": missing,
        "uncovered_with_checked_anywhere": anywhere,
        "scroll3": s3,
        "confirm": summary_checked(results["confirm"]) if results["confirm"] else None,
        "zone": {k: zone[k] for k in ("rows", "uncovered", "check", "seconds")} if zone else None,
        "lines": {"up": UP_LINE, "keep_median": KEEP_MEDIAN, "lose_median": LOSE_MEDIAN, "lost_margin": LOST_MARGIN,
                  "cover_radius": COVER_RADIUS},
        "sha256": {"checked_stitch": CHECKED_STITCH_SHA256, "repaired_stitch": REPAIRED_HEAD_SHA256,
                   "patch_2434": PATCH_2434_SHA256, **PACKAGE_2434_SHA256},
        "cubes": results,
    }  # fmt: skip
    args.record.write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: record[k] for k in ("verdict", "problems", "missing", "uncovered_with_checked_anywhere",
                                             "scroll3", "confirm")}, indent=1))  # fmt: skip


# Addendum 4: the joins-only trim, the owner's villa branch fiber-trim-outcome-check at a18fa07c1 (on c8c642293; not
# pushed). Its trim_zone compares the fibers finally written, and a written fiber may cover two of main's only when
# each reaches APART voxels past the other along it (a join, not one fiber absorbed into another).
JOINS_COMMIT = "a18fa07c1"
JOINS_STITCH_SHA256 = "2b184716ae6490d26cea94c8ce454b7955ac7d66ced010e5114da88400669fe1"
APART = 16.0  # trim_zone's own (stitch.CUT_END)
A3_RECORD = ROOT / "reports" / "afv_generator_seam_outcome_check.json"


def span_on(line: np.ndarray, points) -> tuple[float, float, float]:
    """The largest distance from a point of `line` to the polyline `points` (exact, to its segments), and the first
    and last arc-length position along `points` of the nearest points."""
    points = np.asarray(points, np.float64)
    if len(points) < 2:
        d = np.linalg.norm(line - points[0], axis=1)
        return float(d.max()), 0.0, 0.0
    a, b = points[:-1], points[1:]
    ab = b - a
    lengths = np.linalg.norm(ab, axis=1)
    starts = np.concatenate([[0.0], np.cumsum(lengths)])[:-1]
    norm = np.maximum(lengths**2, 1e-12)
    worst, lo, hi = 0.0, np.inf, -np.inf
    for chunk in np.array_split(line, max(1, len(line) // 256)):
        rel = chunk[:, None, :] - a[None]
        t = np.clip(np.einsum("pij,ij->pi", rel, ab) / norm, 0.0, 1.0)
        d = np.linalg.norm(rel - t[..., None] * ab[None], axis=2)
        k = d.argmin(axis=1)
        rows = np.arange(len(chunk))
        worst = max(worst, float(d[rows, k].max()))
        s = starts[k] + t[rows, k] * lengths[k]
        lo, hi = min(lo, float(s.min())), max(hi, float(s.max()))
    return worst, lo, hi


def kept_main(
    main,
    other,
    radius: float = COVER_RADIUS,
    apart: float = APART,
    copies: bool = False,
) -> dict:
    """How the fibers `main` writes fare in `other` (each a list of (points, family)), apart from trim_zone's check.

    A main fiber is lost when no fiber of `other` of its family lies within `radius` voxels of every point of it (its
    segments sampled every 0.25 voxels; exact distance to the other fiber's segments). Each kept main fiber belongs to
    its closest cover; two belonging to the same fiber are absorbed when neither reaches `apart` voxels past the
    other along it. With `copies` (addendum 6), such a pair is instead a copy folded when the fiber inside the other's
    span lies within `radius` voxels of that other main fiber at every point; the inner one is counted under
    `copies`, and only pairs that are not copies are absorbed.
    """
    from scipy.spatial import cKDTree

    dense = [sampled(p, 0.5) for p, _f in other]
    owner = np.repeat(np.arange(len(other)), [len(d) for d in dense])
    tree = cKDTree(np.concatenate(dense)) if other else None
    lost, spans = [], {}
    for n, (points, family) in enumerate(main):
        line = sampled(points, 0.25)
        near = set()
        if tree is not None:
            for ks in tree.query_ball_point(line[::8], 10.0):
                near.update(int(owner[k]) for k in ks)
        covers = sorted(
            (*span_on(line, other[c][0]), c) for c in near if other[c][1] == family
        )
        covers = [c for c in covers if c[0] <= radius]
        if not covers:
            lost.append(n)
            continue
        _d, s0, s1, c = covers[0]
        spans.setdefault(c, []).append((n, s0, s1))

    def copy_of(inner: int, outer: int) -> bool:
        return span_on(sampled(main[inner][0], 0.25), main[outer][0])[0] <= radius

    absorbed, folded = set(), set()
    for rows in spans.values():
        for k, (a, a0, a1) in enumerate(rows):
            for b, b0, b1 in rows[k + 1 :]:
                b_inside = a0 <= b0 + apart and a1 >= b1 - apart
                a_inside = b0 <= a0 + apart and b1 >= a1 - apart
                if not (b_inside or a_inside):
                    continue
                if copies and b_inside and copy_of(b, a):
                    folded.add(b)
                elif copies and a_inside and copy_of(a, b):
                    folded.add(a)
                else:
                    absorbed.update((a, b))
    out = {"fibers": len(main), "lost": len(lost), "absorbed": len(absorbed),
           "not_kept": len(set(lost) | absorbed)}  # fmt: skip
    if copies:
        out["copies"] = len(folded - absorbed)
    return out


class _DeferredTrim:
    """Expose the fitted input for verification only when a refit is needed."""

    def __init__(self, run, held, reach, black):
        self.run = run
        self.held = held
        self.reach = reach
        self.black = black

    def __call__(self):
        return self.run()

    def fit_digest(self) -> str:
        # Cleanup may have removed traces that trim_zone will still use.
        h = hashlib.sha256()

        def add_array(name, values):
            data = np.ascontiguousarray(values)
            h.update(json.dumps([name, data.shape, data.dtype.str]).encode())
            h.update(data)

        # ExteriorBlack.near uses both cell grids and their XYZ origin.
        # The trim closure already holds this mask for the next cleanup.
        add_array("low", self.black.low)
        add_array("any_zero", self.black.any_zero)
        add_array("all_zero", self.black.all_zero)
        h.update(json.dumps([v.tolist() for v in self.reach]).encode())
        for name, low, size, traces, core in self.held:
            box = [name, low, size, [v.tolist() for v in core], len(traces)]
            h.update(json.dumps(box).encode())
            for family, points in traces:
                add_array(family, points)
        return h.hexdigest()


def _fit_digest(trim):
    # Plain callbacks used to simulate schedules have no fitted blocks.
    return trim.fit_digest() if isinstance(trim, _DeferredTrim) else None


def prepare_joins(blocks, joins, reach_low_xyz, reach_high_xyz, black):
    """Return cleaned untrimmed paths and a deferred trim of the same fitted blocks.

    Keep the paths and this job's black mask unchanged until the decision.
    Drop the callable to release a skipped fit. Run trims serially because
    counting failures temporarily replaces the stitcher's module hook.
    """
    from vesuvius.afv_spline_generator.cleanup import clean

    def finish(zone):
        return clean(
            zone.stitched(), bs.MAX_JOIN_ANGLE, bs.MIN_LENGTH, black, bs.BLACK_DISTANCE
        )

    held = []
    with tempfile.TemporaryDirectory(prefix="afv-stitch-") as scratch:
        st = joins.Stitcher(scratch)
        try:
            for i, (low, high, origin, size, ct_block, field) in enumerate(blocks):
                block = (f"block-{i}", low.tolist(), (high - low).tolist(),
                         xd.fit_block(i, low, high, ct_block, field, black),
                         (np.array(origin), np.asarray(origin) + np.asarray(size)))  # fmt: skip
                st.add_block(*block)
                held.append(block)
            main = finish(st)
        finally:
            st.close()

    reach = np.array(reach_low_xyz), np.array(reach_high_xyz)

    def trim():
        failed_by_round: list[int] = []
        own = joins._uncovered

        def counted(fibers, written, radius, *rest, **named):
            failed = own(fibers, written, radius, *rest, **named)
            failed_by_round.append(len(failed))
            return failed

        with tempfile.TemporaryDirectory(prefix="afv-trim-") as scratch:
            joins._uncovered = counted
            try:
                trimmed = joins.trim_zone(
                    Path(scratch) / "trim", held, reach, finish, main
                )
            finally:
                joins._uncovered = own
        return main if trimmed is None else trimmed, {
            "kept": trimmed is not None,
            "rounds": len(failed_by_round),
            "failed_by_round": failed_by_round,
        }

    return main, _DeferredTrim(trim, held, reach, black)


def _refit_join(job, prepare, original, expected_fit, ranked_digest):
    """Rebuild one discarded winner and release its fit before the next job."""
    # prepare may reuse a coordinate buffer. Comparing two views after
    # the call alone would then compare the new values to themselves.
    if digest(original) != ranked_digest:
        raise ValueError(f"changed untrimmed paths on refit of {job!r}")
    paths, trim = prepare(job)
    if _fit_digest(trim) != expected_fit:
        raise ValueError(
            f"changed fitted splines, geometry or exterior mask on refit of {job!r}"
        )
    if (
        digest(original) != ranked_digest
        or len(paths) != len(original)
        or any(
            a["family"] != b["family"] or not np.array_equal(a["points"], b["points"])
            for a, b in zip(paths, original, strict=True)
        )
    ):
        raise ValueError(f"changed untrimmed paths on refit of {job!r}")
    final, checks = trim()
    return original, final if checks["kept"] else original, checks


def _check_ranked_paths(job, paths, expected):
    if digest(paths) != expected:
        raise ValueError(f"changed ranked paths for {job!r}")


def ranked_joins(order, prepare, *, count: int, fit_slots: int | None = None):
    """Trim the highest duplicate shares, breaking ties by lower job ID.

    For each distinct, sortable job ID, prepare(job) must return the
    prepare_joins pair for an independent zone. Return the per-job
    (untrimmed, final, checks) records and scores. Skips have no checks.
    By default at most min(count, n - count) fits wait between jobs.
    fit_slots caps pending fits, excluding the active job and saved paths.
    Under a tighter cap, prepare may run twice for selected jobs. Use
    identical inputs, fresh masks and deterministic fits on each call.
    Keep path buffers independent. When the cap permits refits, check
    the original scored paths before trim and again at batch return.
    """
    if fit_slots is not None and (type(fit_slots) is not int or fit_slots < 0):
        raise ValueError("fit_slots must be a nonnegative integer or None")
    order = tuple(order)
    n = len(order)
    if type(count) is not int or not 0 <= count <= n or len(set(order)) != n:
        raise ValueError(
            "expected distinct jobs and a trim count from zero to batch size"
        )

    may_refit = fit_slots is not None and fit_slots < min(count, n - count)
    ranked_digests = {}
    ranked = []
    pending = {}
    evicted = {}
    refits = []
    outputs = {}
    scores = {}
    for seen, job in enumerate(order, 1):
        paths, pending[job] = prepare(job)
        outputs[job] = (paths, paths, None)
        scores[job] = bs.duplicated_share(
            [np.asarray(p["points"], float) for p in paths],
            [p["family"] for p in paths],
        )
        # A later job can reuse the path buffer even before eviction.
        # Bind the reference to the paths scored here, not a later view.
        if may_refit:
            ranked_digests[job] = digest(paths)
        insort(ranked, (-scores[job], job))

        # Among the first 'seen' jobs, at least seen - count must lose
        # and at least seen - (n - count) must win. Each bound grows by
        # one per arrival. Release the loser before starting a trim.
        if seen > count:
            _, loser = ranked.pop()
            pending.pop(loser, None)
            evicted.pop(loser, None)
        if seen > n - count:
            _, winner = ranked.pop(0)
            if winner in pending:
                if may_refit:
                    _check_ranked_paths(
                        winner, outputs[winner][0], ranked_digests[winner]
                    )
                outputs[winner] = (outputs[winner][0], *pending.pop(winner)())
            else:
                refits.append(winner)

        # Only the new arrival can put us over the limit. Keep the score
        # of an evicted job in the ranking until its outcome is certain.
        if fit_slots is not None and len(pending) > fit_slots:
            evict = next(j for _, j in reversed(ranked) if j in pending)
            evicted[evict] = _fit_digest(pending.pop(evict))

    for winner in refits:
        outputs[winner] = _refit_join(
            winner, prepare, outputs[winner][0], evicted[winner], ranked_digests[winner]
        )
    # Later prepares or trims can overwrite even a skipped job or a
    # winner whose trim already ran. Check all original ranking inputs.
    for job, expected in ranked_digests.items():
        _check_ranked_paths(job, outputs[job][0], expected)
    return outputs, scores


def stitch_joins(blocks, joins, reach_low_xyz, reach_high_xyz, black):
    """`cli.generate` at the joins-only head (a18fa07c1), without --extend: each block stitched as main does once it
    is fitted, main's fibers written, then trim_zone on every block's splines as fitted, which returns the fibers
    written from the accepted trims or None. Returns main's fibers there, the fibers written, and how the check went."""
    start = time.perf_counter()
    main, trim = prepare_joins(blocks, joins, reach_low_xyz, reach_high_xyz, black)
    stitched = time.perf_counter()
    written, check = trim()
    end = time.perf_counter()
    check["seconds"] = {
        "fit_stitch_and_write": round(stitched - start, 1),
        "trim_zone": round(end - stitched, 1),
        "total": round(end - start, 1),
    }
    return main, written, check


def load_joins(args):
    """Gate the #2434 package and both checked trims' files, put the package on the path, and load the two."""
    problems = package_problems(args.pr1934, args.pr)
    for path, want, what in ((args.checked, CHECKED_STITCH_SHA256, f"{CHECKED_COMMIT}'s"),
                             (args.joins, JOINS_STITCH_SHA256, f"{JOINS_COMMIT}'s")):  # fmt: skip
        if sha(path) != want:
            problems.append(f"{path.name} sha256 {sha(path)[:16]}, not {what}")
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.checked)
    sc.scrollgt_on_path()
    if not joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    return module(args.checked, "stitch_checked"), module(args.joins, "stitch_joins")


def joins_arms(blocks, checked, joins, reach_low, reach_high, row_of, label: str):
    """main, the outcome-checked trim (c8c642293) and the joins-only trim (a18fa07c1), each written and scored."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    written, seconds, checks = {}, {}, {}
    start = time.perf_counter()
    written["main"] = xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                       ExteriorBlack(reach_low, reach_high), Catalog)  # fmt: skip
    seconds["main"] = round(time.perf_counter() - start, 1)
    for arm, (stitch, mod) in (
        ("checked", (stitch_checked, checked)),
        ("joins", (stitch_joins, joins)),
    ):
        inner_main, written[arm], checks[arm] = stitch(blocks, mod, reach_low, reach_high,
                                                       ExteriorBlack(reach_low, reach_high))  # fmt: skip
        seconds[arm] = checks[arm]["seconds"]["total"]
        checks[arm]["main_identical"] = digest(inner_main) == digest(written["main"])
    pairs = {
        arm: [(np.asarray(t["points"], np.float64), int(t["family"])) for t in w]
        for arm, w in written.items()
    }
    rows = {
        arm: row_of([p for p, _f in v], [f for _p, f in v]) for arm, v in pairs.items()
    }
    kept = {arm: kept_main(pairs["main"], pairs[arm]) for arm in ("checked", "joins")}
    for arm in rows:
        extra = (
            f" lost {kept[arm]['lost']} absorbed {kept[arm]['absorbed']}"
            if arm in kept
            else ""
        )
        print(
            f"{label} {arm:8s} written {len(pairs[arm]):5d} {seconds[arm]:7.1f}s{extra}",
            flush=True,
        )
    for arm, check in checks.items():
        print(f"{label} {arm} kept {check['kept']} rounds {check['failed_by_round']} main identical "
              f"{check['main_identical']}", flush=True)  # fmt: skip
    return rows, kept, checks, seconds


def joins_cube(args) -> None:
    """Addendum 4 on one cube: main, the outcome-checked trim and the joins-only trim, all with #2434."""
    cubes, _key = SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_dir = args.out / args.set / args.cube
    if (out_dir / "result.json").exists():
        raise SystemExit(f"{out_dir / 'result.json'} exists: each cube runs once")
    recorded = json.loads(args.a3.read_text())["cubes"][args.set][args.cube]["rows"]
    fields = args.fields / args.cube
    checked, joins = load_joins(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    n = ct.shape[0]
    shape = np.asarray(ct.shape[::-1])
    blocks = sc.blocks_of(
        cli, "real", ct, lambda arm, i, sl: np.load(fields / f"prob_real_{i}.npy")
    )
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    ref = np.load(fields / "one_main_fibers.npz")
    reference = ([ref["points"][a:b] for a, b in zip(ref["offsets"][:-1], ref["offsets"][1:], strict=True)],
                 [int(f) for f in ref["family"]])  # fmt: skip
    zero = np.zeros(3, int)
    rows, kept, checks, seconds = joins_arms(
        blocks, checked, joins, zero, shape,
        lambda fibers, families: score(fibers, families, skel, reference, n), args.cube)  # fmt: skip
    problems = [f"{arm} does not reproduce addendum 3's row" for arm in ("main", "checked")
                if json.loads(json.dumps(rows[arm])) != recorded[arm]]  # fmt: skip
    problems += [f"the {arm} arm's own main stitch differs from main" for arm, c in checks.items()
                 if not c["main_identical"]]  # fmt: skip
    out = {"finding": 140, "addendum": 4, "set": args.set, "cube": args.cube, "size": n, "block": n // 2,
           "rows": rows, "kept": kept, "check": checks, "seconds": seconds, "reproduced": not problems,
           "problems": problems, "sha256": {"checked_stitch": sha(args.checked), "joins_stitch": sha(args.joins),
                                            **PACKAGE_2434_SHA256}}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def zone_joins(args) -> None:
    """Addendum 4 on finding 107's 1024³ zone: the three arms, main and checked gated on addendum 3's rows."""
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    a3_zone = json.loads(args.a3.read_text())["zone"]["rows"]
    checked, joins = load_joins(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append((low, high, origin, size, np.asarray(ct[sl]),
                       (lambda i=i: np.load(work / f"prob_block_{i}.npy"))))  # fmt: skip
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    rows, kept, checks, seconds = joins_arms(
        blocks, checked, joins, reach_low, reach_high,
        lambda fibers, families: zone_row(fibers, families, skel, dz), "zone")  # fmt: skip
    problems = [f"{arm} does not reproduce addendum 3's zone row" for arm in ("main", "checked")
                if json.loads(json.dumps(rows[arm])) != a3_zone[arm]]  # fmt: skip
    problems += [f"the {arm} arm's own main stitch differs from main" for arm, c in checks.items()
                 if not c["main_identical"]]  # fmt: skip
    out = {"finding": 140, "addendum": 4, "cube": dz.CUBE, "zone": dz.ZONE, "block": dz.BLOCK, "rows": rows,
           "kept": kept, "check": checks, "seconds": seconds, "reproduced": not problems, "problems": problems,
           "sha256": {"checked_stitch": sha(args.checked), "joins_stitch": sha(args.joins),
                      "context": recorded["context_sha256"], **PACKAGE_2434_SHA256}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def summary_joins(results: dict) -> dict:
    """The joins-only trim over main, with the outcome-checked trim beside it, over one set's cubes."""
    arms = ("main", "checked", "joins")
    g = {c: gain(r["rows"]["joins"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: gain(r["rows"]["joins"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    g_checked = {
        c: gain(r["rows"]["checked"], r["rows"]["main"]) for c, r in results.items()
    }

    def cov(arm):
        return round(statistics.median(r["rows"][arm]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
                                       for r in results.values()), 4)  # fmt: skip

    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "checked_median_gain_tol4": round(statistics.median(g_checked.values()), 4),
        "merges_tol2": {a: sum(r["rows"][a]["tol2"]["merges"] for r in results.values()) for a in arms},
        "duplicated_share_median": {a: round(statistics.median(r["rows"][a]["duplicated_share"]
                                                               for r in results.values()), 4) for a in arms},
        "lost_crossings": {a: sum(r["rows"][a]["crossings"]["lost"] for r in results.values()) for a in arms},
        "coverage_tol4_median_change": {a: cov(a) for a in ("checked", "joins")},
        "not_kept": {a: {k: sum(r["kept"][a][k] for r in results.values()) for k in ("lost", "absorbed")}
                     for a in ("checked", "joins")},
        "cubes_with_absorbed": {a: sum(r["kept"][a]["absorbed"] > 0 for r in results.values())
                                for a in ("checked", "joins")},
        "trims_kept_on": sum(r["check"]["joins"]["kept"] for r in results.values()),
        "rounds": sorted(r["check"]["joins"]["rounds"] for r in results.values()),
        "joins_over_main_seconds_median": round(statistics.median(r["seconds"]["joins"] / r["seconds"]["main"]
                                                                  for r in results.values()), 2),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
    }  # fmt: skip


def verdict_joins(s3: dict, not_kept_anywhere: int) -> str:
    """Addendum 3's lines, for the joins-only trim."""
    if not_kept_anywhere:
        return "JOINS_CHECK_DOES_NOT_HOLD"
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= UP_LINE
        and s3["median_gain_tol4"] >= KEEP_MEDIAN
        and lost["joins"] <= lost["main"] + LOST_MARGIN
    ):
        return "JOINS_KEEPS_THE_GAIN"
    if s3["median_gain_tol4"] < LOSE_MEDIAN or s3["up_tol4"] <= 5:
        return "JOINS_LOSES_THE_GAIN"
    return "JOINS_PARTLY"


def record_joins(args) -> None:
    """Addendum 4's record, written once: the verdict on Scroll 3, Scrolls 1 and 5, and the zone, described."""
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in SETS}  # fmt: skip
    zone_file = args.out / "zone" / "result.json"
    zone = json.loads(zone_file.read_text()) if zone_file.exists() else None
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    missing += [] if zone else ["zone"]
    problems = [
        f"{s}/{c}: {p}"
        for s, rs in results.items()
        for c, r in rs.items()
        for p in r["problems"]
    ]
    problems += [f"zone: {p}" for p in zone["problems"]] if zone else []
    s3 = (
        summary_joins(results["scroll3"])
        if len(results["scroll3"]) == len(SETS["scroll3"][0])
        else None
    )
    anywhere = sum(
        r["kept"]["joins"]["not_kept"] for rs in results.values() for r in rs.values()
    )
    anywhere += zone["kept"]["joins"]["not_kept"] if zone else 0
    record = {
        "finding": 140,
        "addendum": 4,
        "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict_joins(s3, anywhere),
        "problems": problems,
        "missing": missing,
        "not_kept_with_joins_anywhere": anywhere,
        "scroll3": s3,
        "confirm": summary_joins(results["confirm"]) if results["confirm"] else None,
        "zone": {k: zone[k] for k in ("rows", "kept", "check", "seconds")} if zone else None,
        "lines": {"up": UP_LINE, "keep_median": KEEP_MEDIAN, "lose_median": LOSE_MEDIAN, "lost_margin": LOST_MARGIN,
                  "cover_radius": COVER_RADIUS, "apart": APART},
        "sha256": {"joins_stitch": JOINS_STITCH_SHA256, "checked_stitch": CHECKED_STITCH_SHA256,
                   "patch_2434": PATCH_2434_SHA256, **PACKAGE_2434_SHA256},
        "cubes": results,
    }  # fmt: skip
    args.record.write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: record[k] for k in ("verdict", "problems", "missing", "not_kept_with_joins_anywhere",
                                             "scroll3", "confirm")}, indent=1))  # fmt: skip


# Addendum 6: the fold-copies trim, the owner's villa branch fiber-trim-fold-copies at a82e0db02 (on 6be48f2ea; not
# pushed). As a18fa07c1, except that a written fiber may hold one of main's fibers inside another's span when the
# inner one lies within MATCH_RADIUS of the other along its whole length: a second copy of the fiber.
COPIES_COMMIT = "a82e0db02"
COPIES_STITCH_SHA256 = (
    "2ff4cb053e421e628eb69a0e2cfe4ec85e080ca7b429ea80f0987803147315e7"
)
A4_RECORD = ROOT / "reports" / "afv_generator_seam_joins.json"
COPIES_ARMS = ("main", "joins", "copies")


def load_copies(args):
    """Gate the #2434 package and both pinned files, put the package on the path, and load the two trims."""
    problems = package_problems(args.pr1934, args.pr)
    for path, want, what in ((args.joins, JOINS_STITCH_SHA256, f"{JOINS_COMMIT}'s"),
                             (args.copies, COPIES_STITCH_SHA256, f"{COPIES_COMMIT}'s")):  # fmt: skip
        if sha(path) != want:
            problems.append(f"{path.name} sha256 {sha(path)[:16]}, not {what}")
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.joins)
    sc.scrollgt_on_path()
    if not joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    return module(args.joins, "stitch_joins"), module(args.copies, "stitch_copies")


def copies_arms(blocks, joins, copies, reach_low, reach_high, row_of, label: str):
    """main, the joins-only trim (a18fa07c1) and the fold-copies trim (a82e0db02), each written and scored."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    written, seconds, checks = {}, {}, {}
    start = time.perf_counter()
    written["main"] = xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                       ExteriorBlack(reach_low, reach_high), Catalog)  # fmt: skip
    seconds["main"] = round(time.perf_counter() - start, 1)
    for arm, mod in (("joins", joins), ("copies", copies)):
        inner_main, written[arm], checks[arm] = stitch_joins(blocks, mod, reach_low, reach_high,
                                                             ExteriorBlack(reach_low, reach_high))  # fmt: skip
        seconds[arm] = checks[arm]["seconds"]["total"]
        checks[arm]["main_identical"] = digest(inner_main) == digest(written["main"])
    pairs = {
        arm: [(np.asarray(t["points"], np.float64), int(t["family"])) for t in w]
        for arm, w in written.items()
    }
    rows = {
        arm: row_of([p for p, _f in v], [f for _p, f in v]) for arm, v in pairs.items()
    }
    kept = {
        arm: kept_main(pairs["main"], pairs[arm], copies=True)
        for arm in ("joins", "copies")
    }
    for arm in rows:
        extra = (f" lost {kept[arm]['lost']} absorbed {kept[arm]['absorbed']} copies {kept[arm]['copies']}"
                 if arm in kept else "")  # fmt: skip
        print(
            f"{label} {arm:8s} written {len(pairs[arm]):5d} {seconds[arm]:7.1f}s{extra}",
            flush=True,
        )
    for arm, check in checks.items():
        print(f"{label} {arm} kept {check['kept']} rounds {check['failed_by_round']} main identical "
              f"{check['main_identical']}", flush=True)  # fmt: skip
    return rows, kept, checks, seconds


def copies_cube(args) -> None:
    """Addendum 6 on one cube: main, the joins-only trim and the fold-copies trim, all with #2434."""
    cubes, _key = SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_dir = args.out / args.set / args.cube
    if (out_dir / "result.json").exists():
        raise SystemExit(f"{out_dir / 'result.json'} exists: each cube runs once")
    recorded = json.loads(args.a4.read_text())["cubes"][args.set][args.cube]["rows"]
    fields = args.fields / args.cube
    joins, copies = load_copies(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    n = ct.shape[0]
    shape = np.asarray(ct.shape[::-1])
    blocks = sc.blocks_of(
        cli, "real", ct, lambda arm, i, sl: np.load(fields / f"prob_real_{i}.npy")
    )
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    ref = np.load(fields / "one_main_fibers.npz")
    reference = ([ref["points"][a:b] for a, b in zip(ref["offsets"][:-1], ref["offsets"][1:], strict=True)],
                 [int(f) for f in ref["family"]])  # fmt: skip
    zero = np.zeros(3, int)
    rows, kept, checks, seconds = copies_arms(
        blocks, joins, copies, zero, shape,
        lambda fibers, families: score(fibers, families, skel, reference, n), args.cube)  # fmt: skip
    problems = [f"{arm} does not reproduce addendum 4's row" for arm in ("main", "joins")
                if json.loads(json.dumps(rows[arm])) != recorded[arm]]  # fmt: skip
    problems += [f"the {arm} arm's own main stitch differs from main" for arm, c in checks.items()
                 if not c["main_identical"]]  # fmt: skip
    out = {"finding": 140, "addendum": 6, "set": args.set, "cube": args.cube, "size": n, "block": n // 2,
           "rows": rows, "kept": kept, "check": checks, "seconds": seconds, "reproduced": not problems,
           "problems": problems, "sha256": {"joins_stitch": sha(args.joins), "copies_stitch": sha(args.copies),
                                            **PACKAGE_2434_SHA256}}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def zone_copies(args) -> None:
    """Addendum 6 on finding 107's 1024³ zone: the three arms, main and joins gated on addendum 4's rows."""
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    a4_zone = json.loads(args.a4.read_text())["zone"]["rows"]
    joins, copies = load_copies(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append((low, high, origin, size, np.asarray(ct[sl]),
                       (lambda i=i: np.load(work / f"prob_block_{i}.npy"))))  # fmt: skip
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    rows, kept, checks, seconds = copies_arms(
        blocks, joins, copies, reach_low, reach_high,
        lambda fibers, families: zone_row(fibers, families, skel, dz), "zone")  # fmt: skip
    problems = [f"{arm} does not reproduce addendum 4's zone row" for arm in ("main", "joins")
                if json.loads(json.dumps(rows[arm])) != a4_zone[arm]]  # fmt: skip
    problems += [f"the {arm} arm's own main stitch differs from main" for arm, c in checks.items()
                 if not c["main_identical"]]  # fmt: skip
    out = {"finding": 140, "addendum": 6, "cube": dz.CUBE, "zone": dz.ZONE, "block": dz.BLOCK, "rows": rows,
           "kept": kept, "check": checks, "seconds": seconds, "reproduced": not problems, "problems": problems,
           "sha256": {"joins_stitch": sha(args.joins), "copies_stitch": sha(args.copies),
                      "context": recorded["context_sha256"], **PACKAGE_2434_SHA256}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def summary_copies(results: dict, a4_cubes: dict) -> dict:
    """The fold-copies trim over main, with the joins-only trim beside it and addendum 4's checked trim, over one
    set's cubes. `recovered` is, per cube, the share of the checked trim's gain over the joins-only trim's that the
    fold-copies trim reaches: (copies - joins) / (checked - joins), where checked beats joins."""
    g = {c: gain(r["rows"]["copies"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: gain(r["rows"]["copies"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    g_joins = {
        c: gain(r["rows"]["joins"], r["rows"]["main"]) for c, r in results.items()
    }
    g_checked = {
        c: gain(a4_cubes[c]["rows"]["checked"], a4_cubes[c]["rows"]["main"])
        for c in results
    }
    recovered = {
        c: (g[c] - g_joins[c]) / (g_checked[c] - g_joins[c])
        for c in results
        if g_checked[c] > g_joins[c]
    }

    def cov(arm):
        return round(statistics.median(r["rows"][arm]["tol4"]["coverage"] / r["rows"]["main"]["tol4"]["coverage"] - 1
                                       for r in results.values()), 4)  # fmt: skip

    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "joins_median_gain_tol4": round(statistics.median(g_joins.values()), 4),
        "checked_median_gain_tol4": round(statistics.median(g_checked.values()), 4),
        "recovered_median": round(statistics.median(recovered.values()), 4) if recovered else None,
        "recovered_range": [round(min(recovered.values()), 4), round(max(recovered.values()), 4)] if recovered else None,
        "merges_tol2": {a: sum(r["rows"][a]["tol2"]["merges"] for r in results.values()) for a in COPIES_ARMS},
        "duplicated_share_median": {a: round(statistics.median(r["rows"][a]["duplicated_share"]
                                                               for r in results.values()), 4) for a in COPIES_ARMS},
        "lost_crossings": {a: sum(r["rows"][a]["crossings"]["lost"] for r in results.values()) for a in COPIES_ARMS},
        "coverage_tol4_median_change": {a: cov(a) for a in ("joins", "copies")},
        "kept": {a: {k: sum(r["kept"][a][k] for r in results.values()) for k in ("lost", "absorbed", "copies")}
                 for a in ("joins", "copies")},
        "cubes_with_copies": sum(r["kept"]["copies"]["copies"] > 0 for r in results.values()),
        "trims_kept_on": sum(r["check"]["copies"]["kept"] for r in results.values()),
        "rounds": sorted(r["check"]["copies"]["rounds"] for r in results.values()),
        "copies_over_main_seconds_median": round(statistics.median(r["seconds"]["copies"] / r["seconds"]["main"]
                                                                   for r in results.values()), 2),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
    }  # fmt: skip


def verdict_copies(s3: dict, not_kept_anywhere: int) -> str:
    """Addendum 3's lines, for the fold-copies trim; any fiber lost or a distinct one absorbed fails the check."""
    if not_kept_anywhere:
        return "COPIES_CHECK_DOES_NOT_HOLD"
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= UP_LINE
        and s3["median_gain_tol4"] >= KEEP_MEDIAN
        and lost["copies"] <= lost["main"] + LOST_MARGIN
    ):
        return "COPIES_KEEPS_THE_GAIN"
    if s3["median_gain_tol4"] < LOSE_MEDIAN or s3["up_tol4"] <= 5:
        return "COPIES_LOSES_THE_GAIN"
    return "COPIES_PARTLY"


def record_copies(args) -> None:
    """Addendum 6's record, written once: the verdict on Scroll 3, Scrolls 1 and 5, and the zone, described."""
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    a4 = json.loads(args.a4.read_text())
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in SETS}  # fmt: skip
    zone_file = args.out / "zone" / "result.json"
    zone = json.loads(zone_file.read_text()) if zone_file.exists() else None
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    missing += [] if zone else ["zone"]
    problems = [
        f"{s}/{c}: {p}"
        for s, rs in results.items()
        for c, r in rs.items()
        for p in r["problems"]
    ]
    problems += [f"zone: {p}" for p in zone["problems"]] if zone else []
    complete = len(results["scroll3"]) == len(SETS["scroll3"][0])
    s3 = (
        summary_copies(results["scroll3"], a4["cubes"]["scroll3"]) if complete else None
    )
    anywhere = sum(
        r["kept"]["copies"]["not_kept"] for rs in results.values() for r in rs.values()
    )
    anywhere += zone["kept"]["copies"]["not_kept"] if zone else 0
    record = {
        "finding": 140,
        "addendum": 6,
        "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict_copies(s3, anywhere),
        "problems": problems,
        "missing": missing,
        "not_kept_with_copies_anywhere": anywhere,
        "scroll3": s3,
        "confirm": summary_copies(results["confirm"], a4["cubes"]["confirm"]) if results["confirm"] else None,
        "zone": {k: zone[k] for k in ("rows", "kept", "check", "seconds")} if zone else None,
        "lines": {"up": UP_LINE, "keep_median": KEEP_MEDIAN, "lose_median": LOSE_MEDIAN, "lost_margin": LOST_MARGIN,
                  "cover_radius": COVER_RADIUS, "apart": APART},
        "sha256": {"copies_stitch": COPIES_STITCH_SHA256, "joins_stitch": JOINS_STITCH_SHA256,
                   "patch_2434": PATCH_2434_SHA256, **PACKAGE_2434_SHA256},
        "cubes": results,
    }  # fmt: skip
    args.record.write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: record[k] for k in ("verdict", "problems", "missing", "not_kept_with_copies_anywhere",
                                             "scroll3", "confirm")}, indent=1))  # fmt: skip


GUARD_COMMIT = "cfd5ae0cf"
GUARD_STITCH_SHA256 = "7911b45246e9022d8fb929343db2064c7933f0c92ec9accccbe736f1dd94b167"
A6_RECORD = ROOT / "reports" / "afv_generator_seam_copies.json"
GUARD_ARMS = ("main", "guard")
GUARD_MARGIN = 0.005  # addendum 8: the joins-only trim's median gain on Scroll 3, less half a point


def load_guard(args):
    """Gate the #2434 package and the pinned guard file, put the package on the path, and load the guard."""
    problems = package_problems(args.pr1934, args.pr)
    if sha(args.guard) != GUARD_STITCH_SHA256:
        problems.append(
            f"{args.guard.name} sha256 {sha(args.guard)[:16]}, not {GUARD_COMMIT}'s"
        )
    if problems:
        raise SystemExit("gate failed: " + "; ".join(problems))
    bs.load(args.pr, args.guard)
    sc.scrollgt_on_path()
    if not joins_a_shared_end():
        raise SystemExit(
            "gate failed: the loaded stitcher does not join at a shared end point"
        )
    return module(args.guard, "stitch_guard")


def guard_arms(blocks, guard, reach_low, reach_high, row_of, label: str):
    """main and the join-distance guard (cfd5ae0cf), each written and scored; how many trimmed splines the guard
    restored each time it stitched the zone."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend.catalog import Catalog

    written, seconds = {}, {}
    start = time.perf_counter()
    written["main"] = xd.stitch_blocks(blocks, sc.untrimmed, reach_low, reach_high,
                                       ExteriorBlack(reach_low, reach_high), Catalog)  # fmt: skip
    seconds["main"] = round(time.perf_counter() - start, 1)
    restored: list[int] = []
    own = guard._distant_joins

    def counted(*args, **named):
        found = own(*args, **named)
        restored.append(len(found))
        return found

    guard._distant_joins = counted
    try:
        inner_main, written["guard"], check = stitch_joins(blocks, guard, reach_low, reach_high,
                                                           ExteriorBlack(reach_low, reach_high))  # fmt: skip
    finally:
        guard._distant_joins = own
    seconds["guard"] = check["seconds"]["total"]
    check["main_identical"] = digest(inner_main) == digest(written["main"])
    check["restored_by_stitch"] = restored
    pairs = {
        arm: [(np.asarray(t["points"], np.float64), int(t["family"])) for t in w]
        for arm, w in written.items()
    }
    rows = {
        arm: row_of([p for p, _f in v], [f for _p, f in v]) for arm, v in pairs.items()
    }
    kept = {"guard": kept_main(pairs["main"], pairs["guard"], copies=True)}
    k = kept["guard"]
    print(f"{label} guard written {len(pairs['guard']):5d} {seconds['guard']:7.1f}s lost {k['lost']} absorbed "
          f"{k['absorbed']} copies {k['copies']} rounds {check['failed_by_round']} restored {restored} main identical "
          f"{check['main_identical']}", flush=True)  # fmt: skip
    return rows, kept, check, seconds


def guard_cube(args) -> None:
    """Addendum 8 on one cube: main and the join-distance guard, with #2434; main gated on addendum 6's row."""
    cubes, _key = SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_dir = args.out / args.set / args.cube
    if (out_dir / "result.json").exists():
        raise SystemExit(f"{out_dir / 'result.json'} exists: each cube runs once")
    recorded = json.loads(args.a6.read_text())["cubes"][args.set][args.cube]["rows"]
    fields = args.fields / args.cube
    guard = load_guard(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{args.cube}")
    else:
        ct, skel = sc.cube_image(args.cube), sc.ground_truth(args.cube)
    n = ct.shape[0]
    shape = np.asarray(ct.shape[::-1])
    blocks = sc.blocks_of(
        cli, "real", ct, lambda arm, i, sl: np.load(fields / f"prob_real_{i}.npy")
    )
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    ref = np.load(fields / "one_main_fibers.npz")
    reference = ([ref["points"][a:b] for a, b in zip(ref["offsets"][:-1], ref["offsets"][1:], strict=True)],
                 [int(f) for f in ref["family"]])  # fmt: skip
    rows, kept, check, seconds = guard_arms(
        blocks, guard, np.zeros(3, int), shape,
        lambda fibers, families: score(fibers, families, skel, reference, n), args.cube)  # fmt: skip
    problems = (
        ["main does not reproduce addendum 6's row"]
        if json.loads(json.dumps(rows["main"])) != recorded["main"]
        else []
    )
    problems += (
        []
        if check["main_identical"]
        else ["the guard arm's own main stitch differs from main"]
    )
    out = {"finding": 140, "addendum": 8, "set": args.set, "cube": args.cube, "size": n, "block": n // 2,
           "rows": rows, "kept": kept, "check": check, "seconds": seconds, "reproduced": not problems,
           "problems": problems, "sha256": {"guard_stitch": sha(args.guard), **PACKAGE_2434_SHA256}}  # fmt: skip
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(out, indent=1))
    print(f"{args.cube}: {problems or 'reproduced'}", flush=True)


def zone_guard(args) -> None:
    """Addendum 8 on finding 107's 1024³ zone: main (gated on addendum 6's row) and the join-distance guard."""
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded['identity_problems']}"
        )
    a6_zone = json.loads(args.a6.read_text())["zone"]["rows"]
    guard = load_guard(args)
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli

    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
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
                (lambda i=i: np.load(work / f"prob_block_{i}.npy")),
            )
        )
    skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{dz.CUBE}")
    rows, kept, check, seconds = guard_arms(
        blocks, guard, reach_low, reach_high,
        lambda fibers, families: zone_row(fibers, families, skel, dz), "zone")  # fmt: skip
    problems = (
        ["main does not reproduce addendum 6's zone row"]
        if json.loads(json.dumps(rows["main"])) != a6_zone["main"]
        else []
    )
    problems += (
        []
        if check["main_identical"]
        else ["the guard arm's own main stitch differs from main"]
    )
    out = {"finding": 140, "addendum": 8, "cube": dz.CUBE, "zone": dz.ZONE, "block": dz.BLOCK, "rows": rows,
           "kept": kept, "check": check, "seconds": seconds, "reproduced": not problems, "problems": problems,
           "sha256": {"guard_stitch": sha(args.guard), "context": recorded["context_sha256"], **PACKAGE_2434_SHA256}}  # fmt: skip
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1))
    print(f"zone: {problems or 'reproduced'}", flush=True)


def summary_guard(results: dict, a6_cubes: dict) -> dict:
    """The join-distance guard over main, with addendum 6's joins-only trim beside it, over one set's cubes."""
    joins = {c: a6_cubes[c]["rows"]["joins"] for c in results}
    g = {c: gain(r["rows"]["guard"], r["rows"]["main"]) for c, r in results.items()}
    g2 = {
        c: gain(r["rows"]["guard"], r["rows"]["main"], "tol2")
        for c, r in results.items()
    }
    g_joins = {c: gain(joins[c], r["rows"]["main"]) for c, r in results.items()}
    restored = {c: sum(r["check"]["restored_by_stitch"]) for c, r in results.items()}

    def arm_rows(arm):
        return {
            c: (joins[c] if arm == "joins" else r["rows"][arm])
            for c, r in results.items()
        }

    arms = {a: arm_rows(a) for a in ("main", "joins", "guard")}
    return {
        "cubes": len(results),
        "up_tol4": sum(v > 0 for v in g.values()),
        "median_gain_tol4": round(statistics.median(g.values()), 4),
        "gain_tol4_range": [round(min(g.values()), 4), round(max(g.values()), 4)],
        "median_gain_tol2": round(statistics.median(g2.values()), 4),
        "joins_median_gain_tol4": round(statistics.median(g_joins.values()), 4),
        "same_as_joins": sum(json.loads(json.dumps(r["rows"]["guard"])) == joins[c] for c, r in results.items()),
        "merges_tol2": {a: sum(x["tol2"]["merges"] for x in rs.values()) for a, rs in arms.items()},
        "duplicated_share_median": {a: round(statistics.median(x["duplicated_share"] for x in rs.values()), 4)
                                    for a, rs in arms.items()},
        "lost_crossings": {a: sum(x["crossings"]["lost"] for x in rs.values()) for a, rs in arms.items()},
        "kept": {k: sum(r["kept"]["guard"][k] for r in results.values()) for k in ("lost", "absorbed", "copies")},
        "trims_kept_on": sum(r["check"]["kept"] for r in results.values()),
        "rounds": sorted(r["check"]["rounds"] for r in results.values()),
        "restored": sum(restored.values()),
        "cubes_with_restored": sum(v > 0 for v in restored.values()),
        "guard_over_main_seconds_median": round(statistics.median(r["seconds"]["guard"] / r["seconds"]["main"]
                                                                  for r in results.values()), 2),
        "by_cube_gain_tol4": {c: round(v, 4) for c, v in g.items()},
        "by_cube_joins_gain_tol4": {c: round(v, 4) for c, v in g_joins.items()},
    }  # fmt: skip


def verdict_guard(s3: dict, not_kept_anywhere: int) -> str:
    """Addendum 8: the guard keeps the joins-only trim's gain if it is up on 7 of 8, within half a point of the
    joins-only trim's median gain, and within addendum 3's line on lost crossings; any fiber lost or absorbed fails."""
    if not_kept_anywhere:
        return "GUARD_CHECK_DOES_NOT_HOLD"
    lost = s3["lost_crossings"]
    if (
        s3["up_tol4"] >= UP_LINE
        and s3["median_gain_tol4"] >= s3["joins_median_gain_tol4"] - GUARD_MARGIN
        and lost["guard"] <= lost["main"] + LOST_MARGIN
    ):
        return "GUARD_KEEPS_THE_GAIN"
    return "GUARD_COSTS_THE_GAIN"


def record_guard(args) -> None:
    """Addendum 8's record, written once: the verdict on Scroll 3, Scrolls 1 and 5, and the zone, described."""
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    a6 = json.loads(args.a6.read_text())
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((args.out / s).glob("*/result.json"))}
               for s in SETS}  # fmt: skip
    zone_file = args.out / "zone" / "result.json"
    zone = json.loads(zone_file.read_text()) if zone_file.exists() else None
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    missing += [] if zone else ["zone"]
    problems = [
        f"{s}/{c}: {p}"
        for s, rs in results.items()
        for c, r in rs.items()
        for p in r["problems"]
    ]
    problems += [f"zone: {p}" for p in zone["problems"]] if zone else []
    complete = len(results["scroll3"]) == len(SETS["scroll3"][0])
    s3 = summary_guard(results["scroll3"], a6["cubes"]["scroll3"]) if complete else None
    anywhere = sum(
        r["kept"]["guard"]["not_kept"] for rs in results.values() for r in rs.values()
    )
    anywhere += zone["kept"]["guard"]["not_kept"] if zone else 0
    record = {
        "finding": 140,
        "addendum": 8,
        "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict_guard(s3, anywhere),
        "problems": problems,
        "missing": missing,
        "not_kept_with_guard_anywhere": anywhere,
        "scroll3": s3,
        "confirm": summary_guard(results["confirm"], a6["cubes"]["confirm"]) if results["confirm"] else None,
        "zone": {k: zone[k] for k in ("rows", "kept", "check", "seconds")} if zone else None,
        "lines": {"up": UP_LINE, "guard_margin": GUARD_MARGIN, "lost_margin": LOST_MARGIN, "cover_radius": COVER_RADIUS,
                  "apart": APART},
        "sha256": {"guard_stitch": GUARD_STITCH_SHA256, "patch_2434": PATCH_2434_SHA256, **PACKAGE_2434_SHA256},
        "cubes": results,
    }  # fmt: skip
    args.record.write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: record[k] for k in ("verdict", "problems", "missing", "not_kept_with_guard_anywhere",
                                             "scroll3", "confirm")}, indent=1))  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("set", choices=sorted(SETS))
    r.add_argument("cube")
    for name in (
        "--fields",
        "--out",
        "--pr",
        "--old-first",
        "--old-zone",
        "--repaired",
    ):
        r.add_argument(name, type=Path, required=True)
    z = sub.add_parser("zone")
    for name in ("--work", "--out", "--pr", "--old-zone", "--repaired"):
        z.add_argument(name, type=Path, required=True)
    v = sub.add_parser("verdict")
    v.add_argument("--out", type=Path, required=True)
    v.add_argument("--record", type=Path, required=True)
    gated = ("--out", "--pr", "--pr1934", "--repaired", "--gate", "--f140")
    a2 = sub.add_parser("after2434")
    a2.add_argument("set", choices=sorted(SETS))
    a2.add_argument("cube")
    for name in ("--fields", *gated):
        a2.add_argument(name, type=Path, required=True)
    z2 = sub.add_parser("zone2434")
    for name in ("--work", *gated):
        z2.add_argument(name, type=Path, required=True)
    r2 = sub.add_parser("record2434")
    for name in ("--out", "--gate", "--f140", "--record"):
        r2.add_argument(name, type=Path, required=True)
    checked_args = ("--out", "--pr", "--pr1934", "--repaired", "--checked", "--a2")
    a3 = sub.add_parser("checked")
    a3.add_argument("set", choices=sorted(SETS))
    a3.add_argument("cube")
    for name in ("--fields", *checked_args):
        a3.add_argument(name, type=Path, required=True)
    z3 = sub.add_parser("zonechecked")
    for name in ("--work", *checked_args):
        z3.add_argument(name, type=Path, required=True)
    r3 = sub.add_parser("recordchecked")
    for name in ("--out", "--a2", "--record"):
        r3.add_argument(name, type=Path, required=True)
    joins_args = ("--out", "--pr", "--pr1934", "--checked", "--joins", "--a3")
    a4 = sub.add_parser("joins")
    a4.add_argument("set", choices=sorted(SETS))
    a4.add_argument("cube")
    for name in ("--fields", *joins_args):
        a4.add_argument(name, type=Path, required=True)
    z4 = sub.add_parser("zonejoins")
    for name in ("--work", *joins_args):
        z4.add_argument(name, type=Path, required=True)
    r4 = sub.add_parser("recordjoins")
    for name in ("--out", "--record"):
        r4.add_argument(name, type=Path, required=True)
    copies_args = ("--out", "--pr", "--pr1934", "--joins", "--copies", "--a4")
    a6 = sub.add_parser("copies")
    a6.add_argument("set", choices=sorted(SETS))
    a6.add_argument("cube")
    for name in ("--fields", *copies_args):
        a6.add_argument(name, type=Path, required=True)
    z6 = sub.add_parser("zonecopies")
    for name in ("--work", *copies_args):
        z6.add_argument(name, type=Path, required=True)
    r6 = sub.add_parser("recordcopies")
    for name in ("--out", "--a4", "--record"):
        r6.add_argument(name, type=Path, required=True)
    guard_args = ("--out", "--pr", "--pr1934", "--guard", "--a6")
    a8 = sub.add_parser("guard")
    a8.add_argument("set", choices=sorted(SETS))
    a8.add_argument("cube")
    for name in ("--fields", *guard_args):
        a8.add_argument(name, type=Path, required=True)
    z8 = sub.add_parser("zoneguard")
    for name in ("--work", *guard_args):
        z8.add_argument(name, type=Path, required=True)
    r8 = sub.add_parser("recordguard")
    for name in ("--out", "--a6", "--record"):
        r8.add_argument(name, type=Path, required=True)
    a = ap.parse_args()
    if a.cmd in ("guard", "zoneguard", "recordguard"):
        {"guard": guard_cube, "zoneguard": zone_guard, "recordguard": record_guard}[
            a.cmd
        ](a)
        return
    if a.cmd in ("copies", "zonecopies", "recordcopies"):
        {
            "copies": copies_cube,
            "zonecopies": zone_copies,
            "recordcopies": record_copies,
        }[a.cmd](a)
        return
    if a.cmd in ("joins", "zonejoins", "recordjoins"):
        {"joins": joins_cube, "zonejoins": zone_joins, "recordjoins": record_joins}[
            a.cmd
        ](a)
        return
    if a.cmd in ("checked", "zonechecked", "recordchecked"):
        {
            "checked": checked_cube,
            "zonechecked": zone_checked,
            "recordchecked": record_checked,
        }[a.cmd](a)
        return
    if a.cmd == "run":
        run(a)
        return
    if a.cmd == "zone":
        zone(a)
        return
    if a.cmd in ("after2434", "zone2434", "record2434"):
        {"after2434": after2434, "zone2434": zone2434, "record2434": record2434}[a.cmd](
            a
        )
        return
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((a.out / s).glob("*/result.json"))}
               for s in SETS}  # fmt: skip
    problems = [
        f"{s}/{c}: {p}"
        for s, rs in results.items()
        for c, r in rs.items()
        for p in r["problems"]
    ]
    missing = [
        f"{s}/{c}"
        for s, (cubes, _k) in SETS.items()
        for c in cubes
        if c not in results[s]
    ]
    s3 = (
        summary(results["scroll3"])
        if len(results["scroll3"]) == len(SETS["scroll3"][0])
        else None
    )
    record = {
        "finding": 140,
        "verdict": "DOES_NOT_RUN" if problems or missing or s3 is None else verdict(s3),
        "problems": problems,
        "missing": missing,
        "scroll3": s3,
        "confirm": summary(results["confirm"]) if results["confirm"] else None,
        "lines": {
            "up": UP_LINE,
            "keep_median": KEEP_MEDIAN,
            "lose_median": LOSE_MEDIAN,
            "lost": LOST_LINE,
        },
        "cubes": results,
    }
    if a.record.exists():
        raise SystemExit(f"{a.record} exists: the record is written once")
    a.record.write_text(json.dumps(record, indent=1) + "\n")
    print(
        json.dumps(
            {
                k: record[k]
                for k in ("verdict", "problems", "missing", "scroll3", "confirm")
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
