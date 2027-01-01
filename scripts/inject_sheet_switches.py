"""Plant sheet switches of known location and magnitude, and see if the detector finds them.

PRE-REGISTERED in `docs/preregistration/2026-08-29_sheet_switch_detector.md`.
The detector was frozen before this ran; nothing here may change it.

WHAT IS INJECTED. A sheet switch is a PARTIAL displacement: part of a traced
surface jumps to a neighbouring wrap while the rest stays. So for a selected
patch, the valid vertices in a contiguous half (columns >= W/2) are moved
radially about the umbilicus by `k * dr`, and the other half is left alone. That
manufactures an internal discontinuity at a known place with a known magnitude.

A WHOLE-patch displacement is deliberately NOT injected: it is invisible to the
satisfaction metric by design, which @pmh47 established on villa#1621, and
nothing here disputes that.

ELIGIBILITY. Only patches the detector does NOT flag at baseline are injected, so
recall is measured on clean patches rather than on ones already firing.

ARMS. `k = 0` is the null control: injecting nothing must leave the flag set
unchanged, or the injection path itself perturbs geometry and the run is void.
`k in {0.5, 1.5}` are half-winding controls, which are grosser errors and must be
caught at least as often as the whole-winding arms, or the detector is
miscalibrated.

COST. Patch loading is ~130 s and dominates, so every arm is scored inside one
process: load once, re-score per arm at ~8 s.

Run (in the SPIRAL-FITTING venv; the extractor's environment note applies):
    FIT_SPIRAL_PATCH_LOAD_WORKERS=1 CUDA_VISIBLE_DEVICES=0 \
    uv run python <repo>/scripts/inject_sheet_switches.py \
        --run <baseline_run_dir> --dataset <spiral_s1> --flags <flags.json> \
        --out <results.json> [--n-inject 200] [--seeds 3]
"""

import argparse
import json
import os
import sys
from dataclasses import replace

import numpy as np

SPIRAL = os.environ.get(
    "SPIRAL_SRC", "/home/jon/openclaw-workspace/Neo-VM/villa-spiral/spiral-fitting"
)
sys.path.insert(0, SPIRAL)
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"
    ),
)

K_ARMS = [0.0, 0.5, 1.0, 1.5, 2.0]  # frozen in the pre-registration


def _displaced_patch(patch, selected, moved, torch):
    """Rebuild Villa's masks, area and lazy caches from the displaced vertices."""
    if not bool(torch.isfinite(moved).all()):
        raise ValueError("displaced coordinates must be finite")
    if bool((moved == -1).all(dim=-1).any()):
        raise ValueError("displacement would create an invalid vertex")
    zyxs = patch.zyxs.clone()
    zyxs[selected] = moved
    return replace(patch, zyxs=zyxs)


def displace_half_spiral(patch, transform, dr, k, torch, device=None):
    """Move one contiguous half by k windings, IN SPIRAL SPACE.

    The scan-space version below is retained but invalid: a rigid radial shift in
    scan coordinates is not a winding shift, because the scan-to-spiral mapping is
    a learned deformation. Measured consequence (2026-08-29): injected patches lost
    more than half their satisfied quads while their winding count stayed flat, so
    the displaced region became UNSATISFIED instead of satisfied on a neighbouring
    wrap. See `reports/sheet_switch_injection_pilot_void.md`.

    This uses the metric's own construction, so the displaced region lands on
    winding w+k in the frame the metric scores in:

        spiral = transform(scan);  r = hypot(sy, sx);  th = atan2(sy, sx)
        r' = r + k*dr;  spiral' = (z, sin(th)*r', cos(th)*r');  scan' = transform.inv(spiral')

    which mirrors satisfaction_metrics' target build (y = sin(theta)*r, x = cos(theta)*r).
    """
    z = patch.zyxs
    valid = torch.any(z != -1, dim=-1)
    # The displaced region must NOT contain the metric's anchor column, or the
    # injection moves the reference frame instead of creating a discontinuity.
    # satisfaction_metrics derives its per-patch target from `center_col`, the
    # MEDIAN VALID COLUMN (satisfaction_metrics.py:440). Displacing a half that
    # includes it made the displaced side "correct" on its new winding and the
    # untouched side wrong, so satisfied quads halved, the winding count stayed
    # at 1 and the minority fraction was exactly 0. Measured 2026-08-30.
    cols_with_valid = torch.where(valid.any(dim=0))[0]
    if len(cols_with_valid) < 4:
        return None
    center_col = int(cols_with_valid[len(cols_with_valid) // 2].item())
    half = torch.zeros_like(valid)
    half[:, center_col + 1 :] = True
    sel = valid & half
    if not bool(sel.any()):
        return None
    # The transform's internals live on the fit device while patch zyxs are on the
    # host; calling it with CPU tensors raises a device mismatch inside interp1d.
    pts = z[sel].to(dtype=torch.float32)
    if device is not None:
        pts = pts.to(device)
    spiral = transform(pts)
    r = torch.hypot(spiral[:, 1], spiral[:, 2])
    th = torch.atan2(spiral[:, 1], spiral[:, 2])
    r2 = r + k * dr
    spiral2 = torch.stack(
        [spiral[:, 0], torch.sin(th) * r2, torch.cos(th) * r2], dim=-1
    )
    back = transform.inv(spiral2).to(dtype=z.dtype, device=z.device)
    return _displaced_patch(patch, sel, back, torch)


def displace_half(patch, umb_zyx_to_yx, dr, k, torch):
    """Move the valid vertices of one contiguous half radially by k*dr."""
    z = patch.zyxs
    valid = torch.any(z != -1, dim=-1)
    # The displaced region must NOT contain the metric's anchor column, or the
    # injection moves the reference frame instead of creating a discontinuity.
    # satisfaction_metrics derives its per-patch target from `center_col`, the
    # MEDIAN VALID COLUMN (satisfaction_metrics.py:440). Displacing a half that
    # includes it made the displaced side "correct" on its new winding and the
    # untouched side wrong, so satisfied quads halved, the winding count stayed
    # at 1 and the minority fraction was exactly 0. Measured 2026-08-30.
    cols_with_valid = torch.where(valid.any(dim=0))[0]
    if len(cols_with_valid) < 4:
        return None
    center_col = int(cols_with_valid[len(cols_with_valid) // 2].item())
    half = torch.zeros_like(valid)
    half[:, center_col + 1 :] = True
    sel = valid & half
    if not bool(sel.any()):
        return None
    pts = z[sel]  # (n, 3) zyx
    cy, cx = umb_zyx_to_yx(pts[:, 0].cpu().numpy().astype(np.float64)).T
    dy = pts[:, 1].cpu().numpy().astype(np.float64) - cy
    dx = pts[:, 2].cpu().numpy().astype(np.float64) - cx
    r = np.hypot(dy, dx)
    r[r == 0] = 1.0
    scale = (r + k * dr) / r
    out = pts.clone()
    out[:, 1] = torch.tensor(cy + dy * scale, dtype=out.dtype)
    out[:, 2] = torch.tensor(cx + dx * scale, dtype=out.dtype)
    return _displaced_patch(patch, sel, out, torch)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument(
        "--flags", required=True, help="baseline flags json, to pick clean patches"
    )
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-inject", type=int, default=200)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument(
        "--space",
        choices=("spiral", "scan"),
        default="spiral",
        help="spiral: displace in the frame the metric scores in (correct). "
        "scan: the original radial shift, retained only to reproduce the "
        "void pilot of 2026-08-29.",
    )
    ap.add_argument("--z-begin", type=int, default=13056)
    ap.add_argument("--z-end", type=int, default=18432)
    args = ap.parse_args()

    import fit_spiral as fs
    import torch
    from checkpoint_io import load_checkpoint_cpu
    from detect_sheet_switches import flag_patches
    from find_inconsistent_windings import build_fit_inputs, build_transform
    from fit_session import conventional_input_paths, load_scroll_spec
    from satisfaction_metrics import get_patch_satisfied_areas

    ckpt = load_checkpoint_cpu(os.path.join(args.run, "checkpoint_fitted.ckpt"))
    cfg, _s, _p, mz0, mz1 = build_fit_inputs(
        ckpt,
        os.path.join(args.dataset, "verified_patches"),
        (),
        args.z_begin,
        args.z_end,
        os.path.join(args.dataset, "umbilicus.json"),
        None,
    )
    spec = load_scroll_spec(args.dataset)
    context = fs.FitContext(
        cfg, scroll=spec, paths=conventional_input_paths(args.dataset, spec)
    )
    context.load_host_inputs()
    patches = context.verified_patches
    ids = list(patches)
    transform, dr_t = build_transform(ckpt, cfg, context, mz0, mz1)
    dr = float(dr_t.detach())
    umb = context.umbilicus_z_to_yx()
    # Resolve the device from a tensor the TRANSFORM owns. dr_t is not a reliable
    # proxy, and a CPU/CUDA mismatch inside interp1d is how the last two pilots died.
    dev = None
    for cand in (getattr(transform, "_z", None), getattr(transform, "_yx", None), dr_t):
        if hasattr(cand, "device"):
            dev = cand.device
            break
    print(f"transform device: {dev}", flush=True)
    print(f"patches {len(ids)}  dr {dr:.3f}", flush=True)

    baseline_flagged = set(json.load(open(args.flags))["flagged"])
    clean = [p for p in ids if p not in baseline_flagged]
    print(f"clean (unflagged at baseline) patches eligible: {len(clean)}", flush=True)

    def score(patch_list):
        out = get_patch_satisfied_areas(
            transform, dr_t, patch_list, args.z_begin, args.z_end
        )
        cache = {
            "patches": [
                (p, (a.numpy() if hasattr(a, "numpy") else a))
                for p, a in zip(ids, out[5], strict=False)
            ],
            "satisfied": [
                (p, (m.numpy() if hasattr(m, "numpy") else m))
                for p, m in zip(ids, out[3], strict=False)
            ],
        }
        return set(flag_patches(cache)[0])

    results = []
    for seed in range(args.seeds):
        rng = np.random.default_rng(20260829 + seed)
        chosen = set(
            rng.choice(clean, min(args.n_inject, len(clean)), replace=False).tolist()
        )
        for k in K_ARMS:
            plist, injected = [], []
            for p in ids:
                pt = patches[p]
                if p in chosen and k > 0:
                    new = (
                        displace_half_spiral(pt, transform, dr, k, torch, dev)
                        if args.space == "spiral"
                        else displace_half(pt, umb, dr, k, torch)
                    )
                    if new is not None:
                        plist.append(new)
                        injected.append(p)
                        continue
                plist.append(pt)
            flagged = score(plist)
            inj = set(injected)
            recall = len(flagged & inj) / max(len(inj), 1)
            other = flagged - inj
            results.append(
                {
                    "seed": seed,
                    "k": k,
                    "n_injected": len(inj),
                    "recall": recall,
                    "flags_elsewhere": len(other),
                }
            )
            print(
                f"seed {seed}  k={k:<4}  injected {len(inj):4d}  "
                f"recall {recall:6.1%}  flags elsewhere {len(other)}",
                flush=True,
            )

    with open(args.out, "w") as fh:
        json.dump({"dr": dr, "arms": results, "n_inject": args.n_inject}, fh, indent=2)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
