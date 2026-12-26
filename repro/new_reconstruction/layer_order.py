"""Do the layers of each training surface run the way Reader V5 reads them? Finding 161's check before its six runs.

Reader V5 as released reads a few crops with ink of every surface, with the layers as they are stored and turned round,
and each reading is scored against the surface's labels. The right order scores higher. Only papyrus of the tuning is read.

    layer_order.py DATA OUT.json [--arm old] [--crops 24] [--size 384]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from tune_v5 import DEPTH, Papyrus, released, training_surfaces

SURE = 0.03  # a difference in AUC below this decides nothing


def auc_of(score: np.ndarray, ink: np.ndarray) -> float:
    """The chance that an ink pixel scores above a blank one; ties count half."""
    values, at = np.unique(score, return_inverse=True)
    pos = np.bincount(at[ink], minlength=len(values)).astype(float)
    neg = np.bincount(at[~ink], minlength=len(values)).astype(float)
    if pos.sum() == 0 or neg.sum() == 0:
        return float("nan")
    return float((pos * (np.cumsum(neg) - neg / 2)).sum() / (pos.sum() * neg.sum()))


def order(stored: float, turned: float) -> str:
    if not np.isfinite(stored - turned) or abs(stored - turned) < SURE:
        return "unsure"
    return "as_stored" if stored > turned else "turned_round"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--arm", choices=["old", "new"], default="old")
    ap.add_argument("--crops", type=int, default=24)
    ap.add_argument("--size", type=int, default=384)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists")
        return 2
    import torch

    network, infer, weights = released(args.data)
    model = network.load_reader(weights, "cuda").eval()
    names = training_surfaces(args.data)
    papyrus = Papyrus(args.data, args.arm, args.size, names)
    rng, rows = np.random.default_rng(161), []
    for k, name in enumerate(names):
        with_ink = papyrus.inked[papyrus.inked[:, 0] == k]
        pool = with_ink if len(with_ink) else papyrus.every[papyrus.every[:, 0] == k]
        if len(pool) == 0:
            rows.append({"segment": name, "crops": 0, "order": "unsure"})
            continue
        drawn = pool[rng.choice(len(pool), min(args.crops, len(pool)), replace=False)]
        drawn = np.column_stack([drawn, np.zeros((len(drawn), 3), np.int64)])
        maps: dict[bool, list[np.ndarray]] = {False: [], True: []}
        inks, sures = [], []
        for start in range(0, len(drawn), 2):
            x, y, w = papyrus.batch(drawn[start : start + 2], lambda a: a)
            inks.append(y >= 128)
            sures.append(w)
            for back in (False, True):
                raw = x[:, 0, ::-1] if back else x[:, 0]
                ready = np.stack([infer.normalise(np.ascontiguousarray(r.astype(np.uint8))) for r in raw])[:, None]  # fmt: skip
                with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
                    logit, _ = model(torch.from_numpy(ready).cuda())
                maps[back].append(logit.float()[:, 0].cpu().numpy())
        ink, sure = np.concatenate(inks), np.concatenate(sures)
        stored, turned = (auc_of(np.concatenate(maps[b])[sure], ink[sure]) for b in (False, True))  # fmt: skip
        rows.append({"segment": name, "crops": len(drawn), "stored": round(stored, 4), "turned": round(turned, 4), "order": order(stored, turned)})  # fmt: skip
        print(json.dumps(rows[-1]), flush=True)
    said = [r["order"] for r in rows]
    result = {"arm": args.arm, "layers": DEPTH, "size": args.size, "sure": SURE, "count": {o: said.count(o) for o in sorted(set(said))}, "surfaces": rows}  # fmt: skip
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result["count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
