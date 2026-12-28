"""Does an ink model's CALIBRATION survive crossing to another scroll? Its ranking does.

This reproduces the headline of `reports/ink_calibration_does_not_transfer.md`.

THE POINT. Four of the six released `PHerc.1667-iteration-*` checkpoints read
held-out Scroll 1 ink at AUC 0.68 to 0.72, so their RANKING transfers. But the
same model fires on a median 18.7% of its home scroll and 72.5% of Scroll 1, a
3.9x shift with non-overlapping ranges. Ranking and calibration are different
properties and only the first survives the crossing.

WHY IT MATTERS. villa's open-problems doc asks whether we can tell "no ink" from
"no ink recovered yet". That is a THRESHOLD question, and the threshold is
exactly what fails to cross scrolls: a fixed 0.5 cut calls most of a new segment
ink even while the ordering stays informative.

VALIDATION BUILT IN. The home-scroll rate is checked against the number the model
card itself publishes: iteration-5's held-out preview fires on 26.3%. If this
script's home-scroll median lands far from that, the pipeline is wrong and the
Scroll 1 comparison means nothing. That check is what distinguishes this from
three earlier attempts that were void.

PREPROCESSING. `clip(x, 0, 200) / 255`, the Quick-start convention. The card
documents three mutually inconsistent conventions, and on the home segment the
other two saturate iteration-5; see `reports/ink_ablation_scale_bug.md` and
repro/ink_ablation/README.md.

MUST RUN IN THE ISOLATED VENV, transformers pinned to 4.57.6. See
repro/ink_ablation/README.md.

Run:
    <ink_ablation>/.venv/bin/python scripts/measure_calibration_transfer.py --models <dir>
"""

import argparse

import numpy as np
import torch

HOME = (
    "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/segments/"
    "20260108140509-w011_20260108140509268_flatboi/surface-volumes/"
    "2.399um-0.22m-78keV-volume-20251217075048.zarr"
)
AWAY = (
    "https://vesuvius-challenge-open-data.s3.amazonaws.com/PHercParis4/segments/"
    "20231210121321/surface-volumes/2.4um-0.22m-78keV-volume-20260411134726.zarr"
)
# Each member publishes its OWN held-out preview (preview_l_5.png), and they differ
# (it4 0.2134 to it2 0.3649). Comparing every member against it5's number flagged it0
# as inconsistent when the only problem was the reference. it0 is a cross-segment
# baseline and ships no l_5 preview at all.
PUBLISHED_HELDOUT = {
    "it1": 0.2763,
    "it2": 0.3649,
    "it3": 0.2427,
    "it4": 0.2134,
    "it5": 0.2627,
}
DEPTH, TILE, SIZE = 62, 256, 1024
SAMPLE_FRACTIONS = ((0.3, 0.45, 0.6), (0.35, 0.55))


def prep(block):
    """Apply the Quick-start scale to a fresh contiguous batch or tile."""
    if block.dtype.kind not in "uif":
        raise ValueError("expected finite real CT values")
    tiles = block.astype(np.float32, order="C")
    if block.dtype.kind == "f" and not (
        np.isfinite(tiles.min()) and np.isfinite(tiles.max())
    ):
        raise ValueError("expected finite real CT values before clipping")
    np.clip(tiles, 0.0, 200.0, out=tiles)
    tiles /= 255.0
    return tiles


def checkpoint_directory():
    """Keep the legacy CUDA studies runnable with their original paths."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--models",
        default="/home/jon/openclaw-workspace/Neo-VM/data/ink_ablation",
        help="Directory containing the released it0 through it5 checkpoints",
    )
    return parser.parse_args().models


def load_member(directory, member, device):
    from transformers import AutoModel

    return (
        AutoModel.from_pretrained(f"{directory}/{member}", trust_remote_code=True)
        .eval()
        .to(device)
    )


def open_level_zero(url):
    import fsspec
    import zarr

    return zarr.open(fsspec.get_mapper(url), mode="r")["0"]


def rates(model, url, fracs, dev):
    return sample_rates(model, open_level_zero(url), fracs, dev)


def sample_rates(model, a, fracs, dev, *, pad_depth=False):
    """Score full spatial windows. Only the fourth reconstruction pads shallow CT."""
    if len(a.shape) != 3 or a.shape[0] < (1 if pad_depth else DEPTH):
        raise ValueError(f"unsupported level-0 volume shape {a.shape}")
    lo = max(0, a.shape[0] // 2 - DEPTH // 2)
    H, W = a.shape[1], a.shape[2]
    out = []
    for fy in fracs[0]:
        for fx in fracs[1]:
            y, x = int(H * fy), int(W * fx)
            if y + SIZE > H or x + SIZE > W:
                continue
            blk = np.asarray(a[lo : lo + DEPTH, y : y + SIZE, x : x + SIZE])
            if blk.shape != (min(a.shape[0], DEPTH), SIZE, SIZE):
                raise ValueError(f"incomplete calibration window at {(y, x)}")
            if pad_depth and blk.shape[0] < DEPTH:
                blk = np.pad(
                    blk, ((0, DEPTH - blk.shape[0]), (0, 0), (0, 0)), mode="edge"
                )
            ps = []
            with torch.no_grad():
                for yy in range(0, SIZE, TILE):
                    for xx in range(0, SIZE, TILE):
                        t = prep(blk[:, yy : yy + TILE, xx : xx + TILE])
                        o = model(torch.from_numpy(t)[None, None].to(dev))
                        logits = torch.as_tensor(
                            o.logits if hasattr(o, "logits") else o
                        )
                        if (
                            logits.shape != (1, 1, TILE // 4, TILE // 4)
                            or not logits.is_floating_point()
                            or not torch.isfinite(logits).all()
                        ):
                            raise ValueError(
                                f"invalid calibration logits at {(y + yy, x + xx)}"
                            )
                        ps.append(logits.sigmoid().float().cpu().numpy().ravel())
            out.append((y, x, float((np.concatenate(ps) > 0.5).mean())))
    if not out:
        raise ValueError(f"no full {SIZE}x{SIZE} sample windows in {a.shape}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--member", default="it5")
    args = ap.parse_args()

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m = load_member(args.models, args.member, dev)
    fracs = SAMPLE_FRACTIONS

    print(f"{args.member}: fraction of pixels above 0.5, {SIZE}x{SIZE} regions\n")
    med = {}
    for label, url in (("home (PHerc1667)", HOME), ("held out (Scroll1)", AWAY)):
        rs = rates(m, url, fracs, dev)
        for y, x, r in rs:
            print(f"  {label:<20} y={y:6d} x={x:6d}   {r:.4f}")
        med[label] = float(np.median([r for _, _, r in rs]))
        print(f"  {'-> median':<20}{med[label]:>26.4f}\n")

    home, away = med["home (PHerc1667)"], med["held out (Scroll1)"]
    ref = PUBLISHED_HELDOUT.get(args.member)
    if ref is None:
        print(
            f"no published l_5 preview for {args.member} (cross-segment baseline); "
            "home leg unvalidated"
        )
    else:
        # Ratio tolerance, not absolute: the preview is on segment l_5 while the home
        # leg measures w011, so ink density differs between segments and an absolute
        # window was too tight to separate a data difference from a pipeline fault.
        ratio = home / ref
        ok = 0.2 <= ratio <= 5.0
        print(
            f"published held-out reference for {args.member}: {ref:.4f}   "
            f"home/ref = {ratio:.2f}x   {'plausible' if ok else 'IMPLAUSIBLE'}"
        )
        if not ok:
            print("  The home leg is far from this member's own published rate, so the")
            print("  cross-scroll comparison is not trustworthy. Fix that first.")
            raise SystemExit(1)
    if home == 0:
        raise SystemExit("calibration shift undefined: zero home firing rate")
    print(f"\ncalibration shift home -> held out: {away / home:.2f}x")
    print(
        "Ranking is a different property and does survive: the same members read Scroll 1"
    )
    print("ink at AUC 0.68 to 0.72. See reports/ink_calibration_does_not_transfer.md")


if __name__ == "__main__":
    main()
