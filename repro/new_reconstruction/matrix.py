"""One plain matrix for each piece, new volume to old, in the layout and schema of the open-data bucket's transforms.

align.py's cubic is what finding 158 used. A matrix is what other tools take, and what campbelltron1 published for ten other
volumes (villa issue #3139); this is the same thing for PHerc. 0343P and 0009B. It is fitted to the matched places themselves:
tiles of villa's published surfaces, found in the new volume by phase correlation. p_old = M @ [p_new, 1], level-0 voxels.

    matrix.py SCROLL --data DATA --out DIR
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from align import SCROLLS, believed, mapping_of, measure, old_tile, places
from ct_store import OPEN_DATA, Volume
from surface import Surface


def apply(m: np.ndarray, p: np.ndarray) -> np.ndarray:
    return p @ m[:, :3].T + m[:, 3]


def fit(new: np.ndarray, old: np.ndarray) -> np.ndarray:
    """Least squares with the worst places down-weighted (Huber, half a voxel), as align.py does. 3 x 4, zyx."""
    middle = new.mean(0)
    x, weight = np.hstack([(new - middle) / 1000.0, np.ones((len(new), 1))]), np.ones(len(new))  # fmt: skip
    k = np.zeros((4, 3))
    for _ in range(50):
        w = np.sqrt(weight)[:, None]
        k = np.linalg.lstsq(x * w, (old - new) * w, rcond=None)[0]
        weight = np.minimum(1.0, 0.5 / np.maximum(np.linalg.norm(old - new - x @ k, axis=1), 1e-9))  # fmt: skip
    slope = k[:3].T / 1000.0
    return np.hstack([np.eye(3) + slope, (k[3] - slope @ middle)[:, None]])


def xyz(m: np.ndarray) -> list[list[float]]:
    """The same matrix for points written x, y, z."""
    return m[::-1][:, [2, 1, 0, 3]].tolist()


def errors(miss: np.ndarray) -> dict:
    return {"points": len(miss), "median": round(float(np.median(miss)), 3), "p95": round(float(np.percentile(miss, 95)), 3),
            "max": round(float(miss.max()), 3), "rms": round(float(np.sqrt((miss**2).mean())), 4)}  # fmt: skip


def held_out(new: np.ndarray, old: np.ndarray, group: np.ndarray) -> dict:
    """Errors in old voxels when every surface is scored by a matrix fitted on the other half of the surfaces."""
    miss = np.zeros(len(new))
    odd = np.isin(group, np.unique(group)[1::2])
    for part in (odd, ~odd):
        miss[part] = np.linalg.norm(apply(fit(new[~part], old[~part]), new[part]) - old[part], axis=1)  # fmt: skip
    return errors(miss)


def matched(
    scroll: str, data: Path, tiles: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """align.py's own tiles: where each lies in the new volume, in the old one, and its surface's number."""
    names = SCROLLS[scroll]
    volume = Volume(f"{OPEN_DATA}/{scroll}/volumes/{names['new']}", 0, data / "cache" / scroll / "new")  # fmt: skip
    cubic = mapping_of(json.loads((data / "align" / f"{scroll}.json").read_text())["coefficients"])  # fmt: skip
    folders = sorted((data / "published" / scroll / "segments").glob("*/mesh/*-8.64um.tifxyz"))  # fmt: skip
    rng = np.random.default_rng(158)
    new, old, group = [], [], []
    for number, folder in enumerate(folders):
        surface, name = Surface(folder), folder.parts[-3]
        base = f"{OPEN_DATA}/{scroll}/segments/{name}/surface-volumes/{names['old_layers']}"  # fmt: skip
        rows = []
        for t in places(surface, tiles, rng):
            layers = old_tile(base, *t, data / "cache" / scroll / "old_layers" / name)
            got = measure(surface, t, layers, volume, cubic) if layers is not None else None  # fmt: skip
            if got is not None:
                rows.append(got)
        for r in believed(rows):
            at = np.array(r["at"])
            old.append(at)
            new.append(cubic(at) + r["zyx"])
            group.append(number)
        print(scroll, name, len(rows), flush=True)
    return np.array(new), np.array(old), np.array(group)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("scroll", choices=sorted(SCROLLS))
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tiles", type=int, default=24)
    args = ap.parse_args(argv)
    new, old, group = matched(args.scroll, args.data, args.tiles)
    new, old = np.round(new, 3), np.round(old, 3)
    names, m = SCROLLS[args.scroll], fit(new, old)
    miss = errors(np.linalg.norm(apply(m, new) - old, axis=1))
    other = held_out(new, old, group)
    record = {
        "schema_version": "1.1.0",
        "fixed_volume": names["old"],
        "transformation_matrix": xyz(m),
        "fixed_landmarks": old[:, ::-1].tolist(),
        "moving_landmarks": new[:, ::-1].tolist(),
        "fit": {
            "method": "affine-least-squares-huber",
            "model": "affine",
            "parameters": 12,
            "selection": "forced",
            "landmark_pairs": len(new),
            "in_sample_rms": miss["rms"],
            "held_out_rms": other["rms"],
            "held_out_voxels": other,
            "no_transform_voxels": errors(np.linalg.norm(new - old, axis=1)),
            "surfaces": len(np.unique(group)),
            "range_zyx": [old.min(0).tolist(), old.max(0).tolist()],
            "source": "phase correlation of 31 x 128 x 128 tiles of villa's published surfaces, old volume's layers against the new volume "
            "drawn on the same surface; held-out = each surface scored by a matrix fitted on the other half of the surfaces; the matrix "
            f"uses all of them. Moving volume {names['new']}",
        },
    }  # fmt: skip
    pair = "-to-".join(names[k].split("-")[0] for k in ("new", "old"))
    target = args.out / args.scroll / f"{pair}-r1" / "fit" / "transform.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record) + "\n")
    print(json.dumps(record["fit"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
