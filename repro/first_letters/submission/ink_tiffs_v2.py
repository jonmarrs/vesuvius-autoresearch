"""Convert a band read and its control together into a dedicated maps directory."""

from __future__ import annotations

import argparse
import json
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory


def ink_tiffs(
    reading: Path, control: Path, render_hw: tuple[int, int], out_dir: Path, stem: str
) -> dict:
    """Publish both TIFFs in one rename. On POSIX an empty output directory is replaced."""
    if not stem or Path(stem).name != stem or stem == "..":
        raise SystemExit("--stem must be a single filename")
    if out_dir.is_symlink() or (
        out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir()))
    ):
        raise SystemExit(
            f"{out_dir} exists, expected an absent or empty maps directory"
        )

    # Load the registered converter by path so the CLI also works under python -I.
    convert = runpy.run_path(str(Path(__file__).with_name("submission_inputs.py")))[
        "ink_tiffs"
    ]
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out_dir.parent, prefix=".ink-") as tmp:
        staged = Path(tmp) / "maps"
        staged.mkdir(mode=0o700)
        result: dict = convert(reading, control, render_hw, staged, stem)
        # A nonempty directory created by a competing writer also stops this rename.
        staged.rename(out_dir)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reading", type=Path)
    parser.add_argument("control", type=Path)
    parser.add_argument(
        "--render-hw", type=int, nargs=2, required=True, metavar=("H", "W")
    )
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--stem", required=True)
    args = parser.parse_args()
    result = ink_tiffs(
        args.reading, args.control, tuple(args.render_hw), args.out_dir, args.stem
    )
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
