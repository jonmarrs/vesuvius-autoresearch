"""Run the pinned seam diagnostic in an isolated interpreter with this checkout's helper."""

from __future__ import annotations

import hashlib
import runpy
import subprocess
import sys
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
    runpy.run_path(str(DIAGNOSTIC), run_name="__main__")


if __name__ == "__main__":
    if sys.flags.isolated:
        _run_isolated()
    else:
        raise SystemExit(main())
