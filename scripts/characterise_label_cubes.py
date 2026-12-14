"""Population statistics over every instance-label mask, before spending on CT.

See reports/scan_quality_reachability.md. Masks are 0.84 MB against 34 MB with
CT, so the whole 80-cube population costs less than two cubes of volume. A
12-cube sample put the contact-fraction maximum at 1.10%; the population maximum
is 3.166%.

Spread here is spread in GEOMETRY, not scan quality. The CT-level outcome that
was the actual target was reported at ~0.999 in every cube by a superseded
calculation; that report's correction note says it awaits a corrected rerun.
"""

import argparse
import json
import stat
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

DEFAULT_DATA = Path("/home/jon/openclaw-workspace/Neo-VM/data/scroll1_cubes")
MASK_SUFFIX = "_mask.nrrd"


def mask_stats(path: Path) -> dict:
    import nrrd

    try:
        m, _ = nrrd.read(str(path))
    except (
        nrrd.NRRDError,
        KeyError,
        StopIteration,
        zlib.error,
        EOFError,
        ValueError,
    ) as exc:
        raise ValueError(f"malformed NRRD {path}: {type(exc).__name__} {exc}") from exc
    if m.ndim != 3 or not m.size:
        raise ValueError(f"{path} must contain a nonempty 3D mask")
    ids = np.unique(m)
    ids = ids[ids > 0]
    L = m > 0
    bnd = np.zeros_like(L)
    surf = np.zeros_like(L)
    for ax in (0, 1, 2):
        a = np.take(m, range(0, m.shape[ax] - 1), axis=ax)
        b = np.take(m, range(1, m.shape[ax]), axis=ax)
        d = (a != b) & (a > 0) & (b > 0)
        sl = [slice(None)] * 3
        sl[ax] = slice(0, m.shape[ax] - 1)
        bnd[tuple(sl)] |= d
        la = np.take(L, range(0, L.shape[ax] - 1), axis=ax)
        lb = np.take(L, range(1, L.shape[ax]), axis=ax)
        surf[tuple(sl)] |= la ^ lb
    return {
        "cube": path.name.removesuffix(MASK_SUFFIX),
        "sheets": int(len(ids)),
        "lab_pct": float(100 * L.mean()),
        "contact_pct": float(100 * bnd.sum() / max(L.sum(), 1)),
        "thickness": float(L.sum() / max(surf.sum(), 1)),
    }


def write_report(output: Path, rows: list[dict]) -> None:
    # Keep the previous report intact until the new one is complete.
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / output.name
        staged.write_text(json.dumps(rows, allow_nan=False), encoding="utf-8")
        try:
            mode = output.lstat().st_mode
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISREG(mode):
                raise ValueError(f"expected a regular file at {output}")
            staged.chmod(stat.S_IMODE(mode))
        staged.replace(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="Root containing masks/ and receiving mask_stats.json (default: %(default)s)",
    )
    root = parser.parse_args(argv).data
    masks = root / "masks"
    output = root / "mask_stats.json"
    try:
        # An interrupted fetch may leave *_mask.nrrd.part alongside complete files.
        paths = sorted(p for p in masks.iterdir() if p.name.endswith(MASK_SUFFIX))
        if not paths:
            parser.error(f"no *{MASK_SUFFIX} files in {masks}")
        rows = []
        for i, path in enumerate(paths, 1):
            rows.append(mask_stats(path))
            if i % 20 == 0:
                print(f"  {i}/{len(paths)}", flush=True)

        write_report(output, rows)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
