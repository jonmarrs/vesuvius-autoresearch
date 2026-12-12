"""Apply the per-arm winding-identity gate to every ablated arm, mechanically.

`docs/preregistration/2026-09-12_anchor_ablation.md` requires each ablated arm to
be checked against `curbase_s1`, and any arm whose winding numbering shifted to be
**excluded and reported as excluded**. Done by hand that is three commands whose
results have to be remembered, and the failure mode is not an error -- it is an
arm quietly analysed as if it had passed.

The gate records the fit decisions independently of scoring. It prints the
analysis command only when all three ablated arms pass and both endpoint
files are available for every arm. An excluded arm blocks the analysis.

Registered rule, not reinterpretable here:
  * every winding in the strip must match at offset 0;
  * the winner must beat the runner-up in at least 9 of 10 windings.
Missing comparisons leave the gate incomplete. Neither a failure nor an
incomplete result permits analysis.
"""

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

REF_ARM = "curbase_s1"
ABLATED = ("anchor10cov_pilot", "anchor10cov_s2", "anchor10cov_s3")
STRIP = "120-129"
MIN_POSITIVE_MARGINS = 9


def mesh_root(spiral_out: Path, tag: str) -> Path | None:
    hits = [
        p for p in spiral_out.glob(f"*patch_{tag}/meshes/fitted_{tag}") if p.is_dir()
    ]
    if len(hits) > 1:
        raise ValueError(
            f"{tag}: found {len(hits)} fitted mesh directories under {spiral_out}"
        )
    return hits[0] if hits else None


def metrics_for(spiral_out: Path, tag: str) -> tuple[Path | None, Path | None]:
    arm = spiral_out / f"outer_{tag}"
    ink = arm / "ink_metric" / "metrics.json"
    satisfaction = arm / "satisfaction_metrics_fitted.json"
    if not satisfaction.is_file():
        # Count fit directories before looking for files. An incomplete rerun
        # can have a score while the fit that supplied the meshes has none.
        fits = [p for p in spiral_out.glob(f"*patch_{tag}") if p.is_dir()]
        if len(fits) > 1:
            raise ValueError(
                f"{tag}: ambiguous satisfaction score across {len(fits)} fits"
            )
        if fits:
            satisfaction = fits[0] / satisfaction.name
    return (
        ink if ink.is_file() else None,
        satisfaction if satisfaction.is_file() else None,
    )


def run_gate(repo: Path, spiral_out: Path, tag: str, ref_root: Path) -> dict:
    alt_root = mesh_root(spiral_out, tag)
    if alt_root is None:
        return {"arm": tag, "state": "NOT FITTED"}
    out = subprocess.run(
        [
            sys.executable,
            str(repo / "scripts/measure_winding_identity.py"),
            "--ref-meshes",
            str(ref_root),
            "--ref-tag",
            REF_ARM,
            "--alt-meshes",
            str(alt_root),
            "--alt-tag",
            tag,
            "--strip",
            STRIP,
            "--json",
            "/dev/stdout",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if out.returncode != 0:
        return {"arm": tag, "state": "GATE ERROR", "stderr": out.stderr[-400:]}
    # the tool writes json to the path given; parse the object out of stdout
    start = out.stdout.find("{")
    data = (
        json.loads(out.stdout[start : out.stdout.rfind("}") + 1]) if start >= 0 else {}
    )
    rows = data.get("rows", [])
    # The nine-margin allowance does not relax the ten-reference requirement.
    lo, hi = map(int, STRIP.split("-"))
    expected = range(lo, hi + 1)
    refs = sorted(r["ref"] for r in rows)
    offsets_ok = bool(rows) and all(r["offset"] == 0 for r in rows)
    positive = sum(
        r["runner_up_dist"] is not None and r["runner_up_dist"] > r["dist"]
        for r in rows
    )
    if refs != list(expected):
        state = "INCOMPLETE"
    elif offsets_ok and positive >= MIN_POSITIVE_MARGINS:
        state = "PASS"
    else:
        state = "FAIL"
    return {
        "arm": tag,
        "state": state,
        "missing_windings": sorted(set(expected) - set(refs)),
        "n_windings": len(rows),
        "offsets_all_zero": offsets_ok,
        "positive_margins": positive,
        "rows": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    repo = Path(__file__).resolve().parent.parent
    spiral_out = Path(args.spiral_out)
    try:
        ref_root = mesh_root(spiral_out, REF_ARM)
        if ref_root is None:
            raise SystemExit(
                f"reference arm {REF_ARM} has no meshes under {spiral_out}"
            )
        results = [run_gate(repo, spiral_out, t, ref_root) for t in ABLATED]
    except ValueError as exc:
        ap.error(str(exc))

    print(f"per-arm winding-identity gate, reference {REF_ARM}, strip {STRIP}")
    print(f"{'arm':<22}{'state':<12}{'offsets 0':>11}{'margins>0':>11}")
    for r in results:
        if r["state"] in ("PASS", "FAIL"):
            print(
                f"{r['arm']:<22}{r['state']:<12}"
                f"{str(r['offsets_all_zero']):>11}{r['positive_margins']:>8}/"
                f"{r['n_windings']}"
            )
        elif r["state"] == "INCOMPLETE":
            print(
                f"{r['arm']:<22}INCOMPLETE  missing comparisons: {r['missing_windings']}"
            )
        else:
            print(f"{r['arm']:<22}{r['state']:<12}")

    excluded = [r["arm"] for r in results if r["state"] == "FAIL"]
    unfitted = [r["arm"] for r in results if r["state"] == "NOT FITTED"]
    passed = [r["arm"] for r in results if r["state"] == "PASS"]

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "reference": REF_ARM,
                    "strip": STRIP,
                    "results": results,
                    "excluded": excluded,
                    "passed": passed,
                },
                indent=1,
                allow_nan=False,
            )
            + "\n"
        )
        print(f"\nwrote {args.json}")

    if unfitted:
        print(
            f"\nnot yet fitted: {', '.join(unfitted)} -- gate incomplete, do not analyse"
        )
        return 0
    if excluded:
        print(f"\nEXCLUDED by the gate: {', '.join(excluded)}")
        print(
            "  These arms failed the numbering or margin requirement. They are reported, not dropped."
        )
    if len(passed) < 3:
        print(
            f"\nonly {len(passed)} of 3 ablated arms passed; the registered rule refuses a "
            "partial sample. The study does not report a verdict."
        )
        return 0

    needed = passed + ["curbase_s1", "curbase_s2", "curbase_s3"]
    try:
        found = {tag: metrics_for(spiral_out, tag) for tag in needed}
    except ValueError as exc:
        ap.error(str(exc))

    unscored = [tag for tag, (ink, _) in found.items() if ink is None]
    missing_sat = [tag for tag, (_, sat) in found.items() if sat is None]
    if unscored:
        print(f"Arms not scored yet: {', '.join(unscored)}")
    if missing_sat:
        print(f"Missing satisfaction scores for {', '.join(missing_sat)}")
    if unscored or missing_sat:
        print("The fit gate passed. Analysis must wait for both scores for every arm.")
        return 0

    # The analysis parser splits each arm at its first comma, even after
    # shell quoting. Refuse paths that cannot be represented in that format.
    parts = []
    for tag, (ink, sat) in found.items():
        if "," in str(ink):
            ap.error(f"{tag}: ink metrics path contains a comma: {ink}")
        parts.append(shlex.quote(f"{tag}={ink},{sat}"))
    print("\nall three ablated arms passed. Analysis invocation:")
    print(
        "\n  python scripts/analyse_anchor_ablation.py \\\n    "
        + " \\\n    ".join(parts)
        + " \\\n    --out reports/anchor_ablation_verdict.json"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
