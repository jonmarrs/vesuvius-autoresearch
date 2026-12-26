"""How often does Reader V5's own layer-order finder choose the wrong way round?

`--direction auto`, the default of Reader V5's command line, reads a page in one order alone when the finder's two
scores differ by 0.12. Finding 160 met one page (PHerc. 1447, w058) where it is sure and wrong. Here it judges every
page whose right order the ink labels have settled: the 55 training surfaces of finding 161 (`layer_order.py`), winding
w035 of PHerc. 0139, and finding 160's two windings. All of them are stored the right way round, so "turn it" is wrong.

    order_finder.py judge DATA OUT.json [--arm old new] [--device cpu]   the author's `find_direction`, unchanged (at
                                      most 9 tiles a page), and the same score as a mean over every tile of the page
    order_finder.py ways DATA OUT.json [--arm old] [--device cuda]       the same 9 tiles read both ways, and what can
                                      be seen in the two maps without labels: the share of ink, and how spread they are

Winding w047 is not here: finding 161 reads it once, after its six runs.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np
from tune_v5 import DEPTH, released, stack_of, training_surfaces

SURE = 0.12  # the author's margin (cli.py)
TILE = 384
FILLED = (
    0.25  # as the author's: the least share of a tile's middle layer that holds papyrus
)
ALSO = "20260317000000"  # w035 of PHerc. 0139, which finding 161 chose its settings on
WINDINGS = ("w058", "w060")
Score = Callable[[np.ndarray], np.ndarray]  # tiles (n, layers, h, w) to one number each


def said(forward: float, reverse: float) -> str:
    """What the author's command does with a page that is stored the right way round."""
    if abs(forward - reverse) < SURE:
        return "saves_both"
    return "wrong" if reverse > forward else "right"


def count(rows: list[dict], name: str) -> dict[str, int]:
    all_said = [r[name] for r in rows]
    return {s: all_said.count(s) for s in ("right", "saves_both", "wrong")}


def tiles_at(shape: tuple[int, int], every: bool) -> list[tuple[int, int]]:
    """The author's 3 by 3 places, or places side by side over the whole page."""
    h, w = (max(n, TILE) for n in shape)
    if not every:
        return [(int(y), int(x)) for y in np.linspace(0, h - TILE, 3).astype(int) for x in np.linspace(0, w - TILE, 3).astype(int)]  # fmt: skip
    rows, cols = ([*range(0, n - TILE + 1, TILE)] for n in (h, w))
    return [(y, x) for y in rows for x in cols]


def cut(stack: np.ndarray, at: list[tuple[int, int]]) -> list[np.ndarray]:
    pad = [(0, 0)] + [(0, max(0, TILE - n)) for n in stack.shape[1:]]
    if pad[1][1] or pad[2][1]:
        stack = np.pad(stack, pad, mode="reflect")
    found = (stack[:, y : y + TILE, x : x + TILE] for y, x in at)
    return [t for t in found if (t[DEPTH // 2] > 0).mean() >= FILLED]


def both_ways(tiles: list[np.ndarray], normalise, score: Score, batch: int) -> tuple[np.ndarray, np.ndarray]:  # type: ignore[no-untyped-def]  # fmt: skip
    out = []
    for flip in (1, -1):
        parts = [score(np.stack([normalise(t[::flip]) for t in tiles[k : k + batch]])[:, None]) for k in range(0, len(tiles), batch)]  # fmt: skip
        out.append(np.concatenate(parts))
    return out[0], out[1]


def pages(data: Path, arms: list[str]) -> Iterator[tuple[str, str, np.ndarray]]:
    """(page, arm, its 21 layers)"""
    for arm in arms:
        for name in [*training_surfaces(data), ALSO]:
            yield name, arm, stack_of(data, name, arm).whole()
        for w in WINDINGS:
            layers = np.load(data / "p1447" / "layers" / arm / f"{w}.npy", mmap_mode="r")  # fmt: skip
            first = layers.shape[0] // 2 - DEPTH // 2
            yield w, arm, np.asarray(layers[first : first + DEPTH])


def judge(data: Path, arms: list[str], device: str) -> Iterator[dict]:
    import torch

    network, infer, weights = released(data)
    model = network.load_reader(weights, device)

    def side(x: np.ndarray) -> np.ndarray:
        with torch.inference_mode(), infer._amp(device):
            return torch.sigmoid(model.side(torch.from_numpy(x).to(device))).float().cpu().numpy()  # fmt: skip

    for name, arm, stack in pages(data, arms):
        _, forward, reverse = infer.find_direction(model, stack, device=device)
        tiles = cut(stack, tiles_at(stack.shape[1:], every=True))
        f, r = both_ways(tiles, infer.normalise, side, 4)
        yield {"page": name, "arm": arm, "tiles": len(tiles), "nine": [round(forward, 3), round(reverse, 3)], "nine_said": said(forward, reverse),
               "whole": [round(float(f.mean()), 3), round(float(r.mean()), 3)], "whole_said": said(float(f.mean()), float(r.mean())),
               "share_of_tiles_right": round(float((f > r).mean()), 3)}  # fmt: skip


def ways(data: Path, arms: list[str], device: str) -> Iterator[dict]:
    import torch

    network, infer, weights = released(data)
    model = network.load_reader(weights, device)

    def ink(x: np.ndarray) -> np.ndarray:
        with torch.inference_mode(), infer._amp(device):
            p = torch.sigmoid(model(torch.from_numpy(x).to(device))[0].float())[:, 0]
        return p.cpu().numpy().reshape(len(x), -1)

    def measures(p: np.ndarray) -> np.ndarray:
        return np.stack([(p > 0.5).mean(1), p.std(1)], 1)

    for name, arm, stack in pages(data, arms):
        tiles = cut(stack, tiles_at(stack.shape[1:], every=False))
        f, r = both_ways(tiles, infer.normalise, lambda x: measures(ink(x)), 2)
        f, r = f.mean(0), r.mean(0)
        yield {"page": name, "arm": arm, "tiles": len(tiles), "ink_share": np.round([f[0], r[0]], 4).tolist(), "spread": np.round([f[1], r[1]], 4).tolist(),
               "ink_share_right": bool(f[0] > r[0]), "spread_right": bool(f[1] > r[1])}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("what", choices=["judge", "ways"])
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--arm", choices=["old", "new"], nargs="+", default=["old"])
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists")
        return 2
    rows = []
    for row in (judge if args.what == "judge" else ways)(args.data, args.arm, args.device):  # fmt: skip
        rows.append(row)
        print(json.dumps(row), flush=True)
    summary: dict = {}
    for arm in args.arm:
        here = [r for r in rows if r["arm"] == arm]
        if args.what == "judge":
            summary[arm] = {"nine": count(here, "nine_said"), "whole": count(here, "whole_said")}  # fmt: skip
        else:
            summary[arm] = {k: sum(r[k] for r in here) for k in ("ink_share_right", "spread_right")}  # fmt: skip
        summary[arm]["pages"] = len(here)
    args.out.write_text(json.dumps({"margin": SURE, "count": summary, "pages": rows}, indent=1) + "\n")  # fmt: skip
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
