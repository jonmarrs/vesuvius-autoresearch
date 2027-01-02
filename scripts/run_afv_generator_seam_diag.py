"""Run the pinned seam diagnostic in an isolated interpreter with this checkout's helper."""

from __future__ import annotations

import argparse
import hashlib
import os
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

DIAGNOSTIC = Path(__file__).resolve().with_name("afv_generator_seam_diag.py")
SHA256 = "7294deeef4ae0a1d64e03e8329cd5c6a050073381478fe047f3995b571f4ec6d"


def main(argv: list[str] | None = None) -> int:
    """Keep the diagnostic's argument parsing and import side effects in the child."""
    args = sys.argv[1:] if argv is None else argv
    return subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve()), *args], check=False
    ).returncode


def _run_isolated() -> None:
    if hashlib.sha256(DIAGNOSTIC.read_bytes()).hexdigest() != SHA256:
        raise SystemExit(f"Unexpected seam diagnostic SHA-256 for {DIAGNOSTIC}")

    # The pinned script prepends a historical worktree to sys.path. Bind its
    # helper first so even a surviving copy there cannot supply the measurements.
    sys.path.insert(0, str(DIAGNOSTIC.parent))
    import afv_generator_block_seams as seams

    if Path(seams.__file__).resolve() != DIAGNOSTIC.with_name(
        "afv_generator_block_seams.py"
    ):
        raise SystemExit("Expected the block seam helper beside the diagnostic")
    _run_with_fresh_cache()


def _run_with_fresh_cache() -> None:
    # Mirror the pinned CLI so we can redirect --out without changing the
    # historical script or trusting cache files named only by cube/arm/block.
    parser = argparse.ArgumentParser()
    parser.add_argument("cube")
    parser.add_argument("arm", choices=("real", "same"))
    parser.add_argument("--work", required=True)
    parser.add_argument("--pr", required=True)
    parser.add_argument("--patched-stitch", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ct")
    args = parser.parse_args()
    if Path(args.cube).name != args.cube or args.cube in ("", ".", ".."):
        parser.error("cube must be a single directory name")

    if os.path.lexists(args.out) and not args.out.is_dir():
        parser.error(f"expected an output directory: {args.out}")
    report = args.out / f"{args.cube}_{args.arm}.json"
    if os.path.lexists(report):
        parser.error(f"report already exists: {report}")

    parent = args.out if args.out.is_dir() else args.out.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".seam-", dir=parent) as stage:
        argv = sys.argv
        try:
            sys.argv = [
                str(DIAGNOSTIC),
                f"--work={args.work}",
                f"--pr={args.pr}",
                f"--patched-stitch={args.patched_stitch}",
                f"--out={stage}",
                *([] if args.ct is None else [f"--ct={args.ct}"]),
                "--",
                args.cube,
                args.arm,
            ]
            runpy.run_path(str(DIAGNOSTIC), run_name="__main__")
        finally:
            sys.argv = argv

        args.out.mkdir(exist_ok=True)
        # Publish only a complete report, even if another run finished first.
        try:
            os.link(Path(stage) / report.name, report)
        except FileExistsError:
            parser.error(f"report already exists: {report}")
        except OSError as exc:
            raise SystemExit(f"Cannot publish {report} by hard link: {exc}") from exc


if __name__ == "__main__":
    if sys.flags.isolated:
        _run_isolated()
    else:
        raise SystemExit(main())
