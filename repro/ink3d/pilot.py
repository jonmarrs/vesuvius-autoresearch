"""Finding 143: the pilot's bookkeeping steps (see docs/preregistration/2026-12-06_ink3d_v3_student.md).

split     BOXES.json TRAIN.json HELDOUT.json          the first five boxes train, the sixth is held out
windings  BAND_WORK ARM BOXES.json OUT.txt            windings with a trusted node in any box
points    LABELS.parquet OUT.npy                      the labels' (N, 3) z, y, x, for the chunk plan
covered   LABELS.parquet PLAN.json --shape Z Y X      stos's own required_chunk_coords lie inside the plan (villa_py)
budget    OUT.json SMOKE_JSON...                       B and U from the smoke runs, by the registered rule
agree     CHECKPOINT HELDOUT.parquet CT_ZARR OUT.json  a model against the teacher on the held-out box (villa_py)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

GPU_TOTAL_MIB = 24564
HEADROOM_MIB = 1024
CROPS_PER_UPDATE = 16
HOURS = 30
MAX_UPDATES = 20_000
SMOKE_UPDATES = 20


def read_points(path: Path) -> tuple[np.ndarray, np.ndarray]:
    import pyarrow.parquet as pq

    t = pq.read_table(path, columns=["points_zyx", "ink"])
    col = t["points_zyx"].combine_chunks()
    zyx = (
        col.values.values.to_numpy(zero_copy_only=False)
        .reshape(-1, 3)
        .astype(np.float64)
    )
    return zyx, t["ink"].to_numpy(zero_copy_only=False).astype(np.float64)


def choose_budget(smokes: list[dict]) -> dict:
    """The largest micro-batch B in (8, 4, 2) whose smoke ran and peaked under what the other GPU processes left,
    less the headroom; U = its rate x HOURS, rounded down to a thousand, at most MAX_UPDATES."""
    by_b = {int(s["batch_size"]): s for s in smokes}
    for b in (8, 4, 2):
        s = by_b.get(b)
        if s is None or not s.get("completed"):
            continue
        limit = GPU_TOTAL_MIB - int(s["others_peak_mib"]) - HEADROOM_MIB
        if int(s["own_peak_mib"]) < limit:
            rate = float(s["updates_per_second"])
            updates = min(MAX_UPDATES, int(rate * HOURS * 3600) // 1000 * 1000)
            if updates < 1000:
                raise ValueError(
                    f"B {b}: {rate:.4f} updates/s gives under 1,000 updates in {HOURS} h"
                )
            return {
                "batch_size": b,
                "parts": CROPS_PER_UPDATE // b,
                "updates": updates,
                "limit_mib": limit,
                "smoke": s,
            }
    raise ValueError("no micro-batch fits the GPU memory the other processes leave")


def roc_auc(pos: np.ndarray, neg: np.ndarray) -> float:
    values = np.concatenate([pos, neg]).astype(np.float64)
    order = np.argsort(values, kind="mergesort")
    sv = values[order]
    starts = np.r_[0, np.flatnonzero(sv[1:] != sv[:-1]) + 1]
    ends = np.r_[starts[1:], len(values)]
    ranks = np.empty(len(values))
    ranks[order] = np.repeat((starts + ends + 1) / 2.0, ends - starts)
    return float(
        (ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2.0)
        / (len(pos) * len(neg))
    )


def agreement(pred: np.ndarray, teacher: np.ndarray) -> dict:
    ok = np.isfinite(pred) & np.isfinite(teacher)
    p, t = pred[ok], teacher[ok]
    ink = t >= 0.5
    return {
        "points": int(ok.sum()),
        "teacher_ink_share": round(float(ink.mean()), 4),
        "auc_vs_teacher": round(roc_auc(p[ink], p[~ink]), 4)
        if ink.any() and (~ink).any()
        else None,
        "pearson_r": round(float(np.corrcoef(p, t)[0, 1]), 4),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split")
    s.add_argument("boxes", type=Path)
    s.add_argument("train", type=Path)
    s.add_argument("heldout", type=Path)
    w = sub.add_parser("windings")
    w.add_argument("work", type=Path)
    w.add_argument("arm")
    w.add_argument("boxes", type=Path)
    w.add_argument("out", type=Path)
    pt = sub.add_parser("points")
    pt.add_argument("labels", type=Path)
    pt.add_argument("out", type=Path)
    c = sub.add_parser("covered")
    c.add_argument("labels", type=Path)
    c.add_argument("plan", type=Path)
    c.add_argument("--shape", type=int, nargs=3, required=True)
    b = sub.add_parser("budget")
    b.add_argument("out", type=Path)
    b.add_argument("smokes", type=Path, nargs="+")
    a = sub.add_parser("agree")
    a.add_argument("checkpoint", type=Path)
    a.add_argument("heldout", type=Path)
    a.add_argument("ct", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--batch-size", type=int, default=8)
    args = p.parse_args(argv)

    if args.cmd == "split":
        boxes = json.loads(args.boxes.read_text())
        if len(boxes) != 6:
            raise ValueError(f"{len(boxes)} boxes, the registration draws 6")
        args.train.write_text(json.dumps(boxes[:5], indent=1))
        args.heldout.write_text(json.dumps(boxes[5:], indent=1))
        return 0
    if args.cmd == "windings":
        import lift

        boxes = json.loads(args.boxes.read_text())
        keep = []
        for n in lift.winding_names(args.work, args.arm):
            xyz, valid, _ = lift.load_tifxyz(
                args.work / f"final_{args.arm}" / f"{n}.tifxyz"
            )
            mask = lift.trust_mask(args.work, args.arm, n)
            if mask is None or mask.shape != valid.shape:
                continue
            nodes = xyz[valid & (mask == lift.TRUSTED)][:, ::-1]
            if (lift.in_boxes(nodes, boxes) >= 0).any():
                keep.append(n)
        args.out.write_text("\n".join(keep) + "\n")
        print(len(keep), "windings")
        return 0
    if args.cmd == "points":
        zyx, _ = read_points(args.labels)
        np.save(args.out, zyx.astype(np.float32))
        print(len(zyx), "points")
        return 0
    if args.cmd == "covered":
        from vesuvius.ink_detection.stos.data import required_chunk_coords

        zyx, _ = read_points(args.labels)
        need = required_chunk_coords(zyx, tuple(args.shape), (128, 128, 128), 128)
        plan = {tuple(k) for k in json.loads(args.plan.read_text())}
        missing = [
            tuple(int(v) for v in k)
            for k in need
            if tuple(int(v) for v in k) not in plan
        ]
        print(len(need), "chunks stos needs,", len(missing), "outside the plan")
        return 1 if missing else 0
    if args.cmd == "budget":
        res = choose_budget([json.loads(f.read_text()) for f in args.smokes])
        args.out.write_text(json.dumps(res, indent=1))
        print(json.dumps({k: v for k, v in res.items() if k != "smoke"}))
        return 0

    import tempfile

    import torch
    from vc_reader import tifxyz
    from vesuvius.ink_detection.stos.data import try_open_raw_zarr
    from vesuvius.ink_detection.stos.infer import infer_surface
    from vesuvius.ink_detection.stos.model import load_checkpoint

    zyx, teacher = read_points(args.heldout)
    device = torch.device("cuda")
    model, _ = load_checkpoint(args.checkpoint, weights="teacher", device=device)
    model.eval()
    volume = try_open_raw_zarr(str(args.ct), 0)
    if volume is None:
        raise ValueError(f"{args.ct} is not a local raw zarr")
    with tempfile.TemporaryDirectory() as tmp:
        surf = Path(tmp) / "heldout.tifxyz"
        tifxyz.write(
            str(surf),
            tifxyz.Surface(zyx[:, ::-1].reshape(-1, 1, 3), scale=(1.0, 1.0)),
            overwrite=True,
            mask=False,
        )
        pred = infer_surface(
            model,
            volume,
            surf,
            scale=1.0,
            batch_size=args.batch_size,
            step=model.config.view_side // 2,
            device=device,
            use_autocast=True,
        ).reshape(-1)
    res = {"checkpoint": str(args.checkpoint), **agreement(pred, teacher)}
    args.out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
