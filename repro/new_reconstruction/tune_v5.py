"""Tune Reader V5 on one of the two volumes, and read papyrus with the result.

The two arms differ in the CT alone: for one seed the crops, their order, the turns and the labels are the same, and
both start from Reader V5 as released (DomRusso2/reader-v5 6b9b3d21; weights CC BY-NC 4.0, so whatever is tuned from
them stays under that licence). The labels are villa's ink maps of finer scans of the same papyrus.

    tune_v5.py train OUT --data DATA --arm old|new --seed N --steps N [--rate R] [--size 384] [--batch 2]
    tune_v5.py read  OUT.npy --data DATA --weights W.pt (--layers L.npy | --surface SEGMENT --arm old|new)
    tune_v5.py mean  OUT.pt --weights A.pt B.pt ...        the plain mean of several readers' weights
    tune_v5.py speed --data DATA --arm old                 a few steps at several sizes: seconds and memory

OUT gets `reader.pt` in the released format, so that the author's own program opens it, and `record.json`.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from train_equal import CELL, INK_SHARE, PATCH, Layers, turned

DEPTH = 21
JITTER = 2
FIRST_SURFACES = ("PHerc0009B", "PHerc0343P")  # finding 158's, 31 layers
SURE_INK, SURE_BLANK = 128, 64  # the fine map between the two is left out of the loss


class Stack(Layers):
    """A packed stack of layers, any crop of it."""

    def cut(self, row: int, col: int, first: int, size: int) -> np.ndarray:
        out = np.zeros((DEPTH, size, size), np.uint8)
        for i in range(row // PATCH, (row + size - 1) // PATCH + 1):
            for j in range(col // PATCH, (col + size - 1) // PATCH + 1):
                data = self.chunk(i, j)
                if data is None:
                    continue
                r0, r1 = max(row, i * PATCH), min(row + size, (i + 1) * PATCH)
                c0, c1 = max(col, j * PATCH), min(col + size, (j + 1) * PATCH)
                out[:, r0 - row : r1 - row, c0 - col : c1 - col] = data[first : first + DEPTH, r0 - i * PATCH : r1 - i * PATCH, c0 - j * PATCH : c1 - j * PATCH]  # fmt: skip
        return out

    def whole(self) -> np.ndarray:
        """The 21 layers around the middle one, as Reader V5 takes them, over the whole canvas."""
        d, h, w = self.shape
        out, first = np.zeros((DEPTH, h, w), np.uint8), d // 2 - DEPTH // 2
        for i in range(-(-h // PATCH)):
            for j in range(-(-w // PATCH)):
                data = self.chunk(i, j)
                if data is not None:
                    here = out[:, i * PATCH : (i + 1) * PATCH, j * PATCH : (j + 1) * PATCH]  # fmt: skip
                    here[:] = data[first : first + DEPTH, : here.shape[1], : here.shape[2]]  # fmt: skip
        return out


def crops_on(
    use: np.ndarray, size: int, step: int = 8, least: float = 0.5
) -> np.ndarray:
    """Top-left cells, every `step`, of the crops with at least this share of usable cells: (n, 2)."""
    k = size // CELL
    if min(use.shape) < k:
        return np.zeros((0, 2), np.int64)
    total = np.pad(use.astype(np.int64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    share = (total[k:, k:] - total[:-k, k:] - total[k:, :-k] + total[:-k, :-k]) / k**2
    return np.argwhere(share[::step, ::step] >= least) * step


def ink_share(ink: np.ndarray, at: np.ndarray, size: int) -> np.ndarray:
    h, w = ink.shape[0] // CELL, ink.shape[1] // CELL
    cells = (ink[: h * CELL, : w * CELL] >= SURE_INK).reshape(h, CELL, w, CELL).mean((1, 3))  # fmt: skip
    total = np.pad(cells, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    k, (r, c) = size // CELL, at.T
    return (total[r + k, c + k] - total[r, c + k] - total[r + k, c] + total[r, c]) / k**2  # fmt: skip


def training_surfaces(data: Path) -> list[str]:
    """Finding 158's 26 and more_surfaces.py's own, less the ones held out."""
    from more_surfaces import listed

    first = [f.name for s in FIRST_SURFACES for f in sorted((data / "published" / s / "segments").iterdir())]  # fmt: skip
    return first + [r["segment"] for r in listed(data) if r["role"] == "train"]


def stack_of(data: Path, name: str, arm: str, hold: int = 256) -> Stack:
    return Stack(data / ("old_layers" if arm == "old" else "layers") / f"{name}.zarr", hold)  # fmt: skip


class Papyrus:
    """The training surfaces in one arm, and where a crop may be cut."""

    def __init__(self, data: Path, arm: str, size: int, names: list[str]) -> None:
        self.size, self.stacks, self.ink, self.use = size, [], [], []
        every, inked = [], []
        for k, name in enumerate(names):
            with np.load(data / "labels" / f"{name}.npz") as f:
                ink, use = f["ink"], f["use"]
            self.stacks.append(stack_of(data, name, arm, hold=64))
            self.ink.append(ink)
            self.use.append(use)
            at = crops_on(use, size)
            if len(at) == 0:
                continue
            rows = np.column_stack([np.full(len(at), k), at * CELL])
            every.append(rows)
            inked.append(rows[ink_share(ink, at, size) >= INK_SHARE])
        self.every, self.inked = np.concatenate(every), np.concatenate(inked)

    def draw(self, rng: np.random.Generator, count: int) -> np.ndarray:
        """`count` crops (surface, row, col, depth shift, turn, mirror), half of them with ink."""
        half = count // 2
        rows = np.concatenate([self.every[rng.integers(0, len(self.every), count - half)], self.inked[rng.integers(0, len(self.inked), half)]])  # fmt: skip
        return np.column_stack([rows, rng.integers(-JITTER, JITTER + 1, count), rng.integers(0, 4, count), rng.integers(0, 2, count)])  # fmt: skip

    def batch(
        self, drawn: np.ndarray, normalise
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:  # type: ignore[no-untyped-def]
        n, s = len(drawn), self.size
        x, y, w = np.empty((n, 1, DEPTH, s, s), np.float32), np.empty((n, s, s), np.uint8), np.empty((n, s, s), bool)  # fmt: skip
        for m, (k, r, c, shift, turn, mirror) in enumerate(drawn.tolist()):
            stack = self.stacks[k]
            cut = stack.cut(r, c, stack.shape[0] // 2 - DEPTH // 2 + shift, s)
            ink = self.ink[k][r : r + s, c : c + s]
            use = np.repeat(np.repeat(self.use[k][r // CELL : (r + s) // CELL, c // CELL : (c + s) // CELL], CELL, 0), CELL, 1)  # fmt: skip
            sure = use & ((ink >= SURE_INK) | (ink <= SURE_BLANK))
            x[m, 0] = normalise(np.ascontiguousarray(turned(cut, turn, mirror)))
            y[m], w[m] = turned(ink, turn, mirror), turned(sure, turn, mirror)
        return x, y, w


def loss_of(logit, ink, sure):  # type: ignore[no-untyped-def]
    """Reader V5's kind of loss, BCE and Dice in equal parts, where the fine map is sure."""
    import torch

    want, sure = (ink >= SURE_INK).float(), sure.float()
    bce = torch.nn.functional.binary_cross_entropy_with_logits(logit, want, reduction="none")  # fmt: skip
    p = torch.sigmoid(logit) * sure
    dice = 1 - (2 * (p * want).sum() + 1) / (p.sum() + (want * sure).sum() + 1)
    return (bce * sure).sum() / sure.sum().clamp(min=1) + dice


def rate(step: int, steps: int, top: float, warm: int = 200) -> float:
    if step < warm:
        return top * (step + 1) / warm
    return top * 0.5 * (1 + math.cos(math.pi * (step - warm) / max(steps - warm, 1)))


def released(data: Path):  # type: ignore[no-untyped-def]
    """The author's package, checked, and where its weights are."""
    import read_v5

    code, weights = next((data / "reader_v5" / "code").glob("*/src")), data / "reader_v5" / "weights" / "reader-v5.pt"  # fmt: skip
    for name, path in (("weights", weights), ("infer.py", code / "reader_v5" / "infer.py"), ("network.py", code / "reader_v5" / "network.py")):  # fmt: skip
        if read_v5.sha256(path) != read_v5.SHA[name]:
            raise SystemExit(f"{path} is not the file that was checked")
    sys.path.insert(0, str(code))
    import reader_v5.infer
    import reader_v5.network

    return reader_v5.network, reader_v5.infer, weights


def train(papyrus: Papyrus, model, normalise, args: argparse.Namespace, steps: int):  # type: ignore[no-untyped-def]
    import torch

    slow = copy.deepcopy(
        model
    ).eval()  # the running mean of the weights: this is what is kept
    optimiser = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.rate, weight_decay=1e-2)  # fmt: skip
    losses, running = [], 0.0

    def make(step: int):  # type: ignore[no-untyped-def]
        return papyrus.batch(papyrus.draw(np.random.default_rng([args.seed, step]), args.batch), normalise)  # fmt: skip

    model.train()
    with ThreadPoolExecutor(4) as pool:
        ahead = [pool.submit(make, s) for s in range(min(8, steps))]
        for step in range(steps):
            x, y, w = (torch.from_numpy(a).cuda(non_blocking=True) for a in ahead.pop(0).result())  # fmt: skip
            if step + 8 < steps:
                ahead.append(pool.submit(make, step + 8))
            for group in optimiser.param_groups:
                group["lr"] = rate(step, steps, args.rate)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                logit, _ = model(x)
            loss = loss_of(logit.float()[:, 0], y, w)
            optimiser.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step()
            keep = min(0.999, (step + 1) / (step + 10))
            with torch.no_grad():
                for a, b in zip(slow.parameters(), model.parameters(), strict=True):
                    a.lerp_(b, 1 - keep)
            running += float(loss.detach())
            if (step + 1) % args.report == 0:
                losses.append(round(running / args.report, 5))
                running = 0.0
                print(f"step {step + 1} loss {losses[-1]}", flush=True)
    return slow, losses


def train_cmd(args: argparse.Namespace) -> dict:
    import torch

    if (args.out / "record.json").exists():
        return {"already": str(args.out)}
    network, infer, weights = released(args.data)
    torch.manual_seed(args.seed)
    started, names = time.time(), training_surfaces(args.data)
    papyrus = Papyrus(args.data, args.arm, args.size, names)
    model = network.load_reader(weights, "cuda")
    print(f"surfaces {len(names)}, crops {len(papyrus.every)}, with ink {len(papyrus.inked)}", flush=True)  # fmt: skip
    tuned, losses = train(papyrus, model, infer.normalise, args, args.steps)
    args.out.mkdir(parents=True, exist_ok=True)
    state = {k: v.detach().cpu() for k, v in tuned.state_dict().items()}
    first = torch.load(
        weights, map_location="cpu", weights_only=True
    )  # its author, version and licence stay with it
    note = f"tuned from {first.get('version')} on the {args.arm} volumes of PHerc. 0009B, 0343P, 0139 and 0814"
    torch.save({**first, "tuned": note, "state_dict": state}, args.out / "reader.pt")
    record = {"arm": args.arm, "seed": args.seed, "steps": args.steps, "rate": args.rate, "size": args.size, "batch": args.batch,
              "surfaces": len(names), "crops": len(papyrus.every), "crops_with_ink": len(papyrus.inked), "losses": losses, "losses_every": args.report,
              "seconds": round(time.time() - started), "gpu_gib": round(torch.cuda.max_memory_allocated() / 2**30, 2)}  # fmt: skip
    (args.out / "record.json").write_text(json.dumps(record, indent=1) + "\n")
    return {k: v for k, v in record.items() if k != "losses"}


def mean_cmd(args: argparse.Namespace) -> dict:
    """Readers tuned from the same start can be averaged, with one another or with where they started."""
    import torch

    if args.out.exists():
        return {"already": str(args.out)}
    files = [torch.load(w, map_location="cpu", weights_only=True) for w in args.weights]
    state = {k: torch.stack([f["state_dict"][k].float() for f in files]).mean(0) for k in files[0]["state_dict"]}  # fmt: skip
    if any((f["w_volumetric"], f["w_plain"], len(f["state_dict"])) != (files[0]["w_volumetric"], files[0]["w_plain"], len(state)) for f in files):  # fmt: skip
        raise SystemExit("these are not readers of one kind")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({**files[-1], "state_dict": state}, args.out)
    return {"mean_of": [str(w) for w in args.weights], "tensors": len(state)}


def read_cmd(args: argparse.Namespace) -> dict:
    if args.out.exists():
        return {"already": str(args.out)}
    network, infer, _ = released(args.data)
    model = network.load_reader(args.weights, "cuda")
    layers = np.load(args.layers, mmap_mode="r") if args.layers else stack_of(args.data, args.surface, args.arm).whole()  # fmt: skip
    turned_round, forward, reverse = infer.find_direction(model, layers)
    ink, _ = infer.read_slab(model, layers)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    part = args.out.with_suffix(".part.npy")
    np.save(part, ink.astype(np.float32))
    part.rename(args.out)
    return {"read": args.out.name, "canvas": ink.shape, "layer_order": {"would_turn": bool(turned_round), "forward": round(forward, 3), "reverse": round(reverse, 3)}}  # fmt: skip


def speed_cmd(args: argparse.Namespace) -> dict:
    import torch

    network, infer, weights = released(args.data)
    names = [n for n in training_surfaces(args.data) if (args.data / "old_layers" / f"{n}.zarr").exists()][:6]  # fmt: skip
    out = {}
    for size, batch in ((256, 4), (256, 8), (384, 2), (384, 4)):
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        args.size, args.batch, args.seed, args.report = size, batch, 0, 1000
        model = network.load_reader(weights, "cuda")
        papyrus = Papyrus(args.data, args.arm, size, names)
        try:
            train(papyrus, model, infer.normalise, args, 10)
            started = time.time()
            train(papyrus, model, infer.normalise, args, 40)
            out[f"{size}x{batch}"] = {"seconds_a_step": round((time.time() - started) / 40, 3), "gib": round(torch.cuda.max_memory_allocated() / 2**30, 1)}  # fmt: skip
        except torch.cuda.OutOfMemoryError:
            out[f"{size}x{batch}"] = {"out_of_memory": True}
        del model
        print(out, flush=True)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    t, r, s, m = (sub.add_parser(c) for c in ("train", "read", "speed", "mean"))
    for p in (t, r, m):
        p.add_argument("out", type=Path)
    for p in (t, r, s):
        p.add_argument("--data", type=Path, required=True)
        p.add_argument("--arm", choices=["old", "new"])
        p.add_argument("--rate", type=float, default=3e-5)
    t.add_argument("--seed", type=int, required=True)
    t.add_argument("--steps", type=int, required=True)
    t.add_argument("--size", type=int, default=384)
    t.add_argument("--batch", type=int, default=2)
    t.add_argument("--report", type=int, default=250)
    r.add_argument("--weights", type=Path, required=True)
    where = r.add_mutually_exclusive_group(required=True)
    where.add_argument("--layers", type=Path)
    where.add_argument("--surface")
    m.add_argument("--weights", type=Path, nargs="+", required=True)
    args = ap.parse_args(argv)
    if (
        args.what != "mean"
        and args.arm is None
        and not (args.what == "read" and args.layers)
    ):
        ap.error("--arm")
    print(json.dumps({"train": train_cmd, "read": read_cmd, "speed": speed_cmd, "mean": mean_cmd}[args.what](args)))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
