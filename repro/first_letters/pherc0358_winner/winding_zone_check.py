"""Finding 155's check before a refit: does villa's winding model count sheets correctly through the damage at the letters?

The winners' sheet is one winding, so its winding number should be one number over their letter zone. Our fit gives it
several. If the model's count is right, then the winding number read k sheets away, less k, is the same everywhere even
where the fit is wrong on the sheet itself.

    rays   RAYS.npz    a ray through every 8th node each way of the winners' surface in their zone, along its normal, outward
    psi    PSI.npz     our fit's continuous winding number at every crossing of every ray (run in the fit's own environment)
    score  OUT.json    S(k): the share of rays whose estimate lies within half a winding of the best single value
    record OUT.json    the score, villa's own rays run again, and a fairer comparison made after the score was seen

The winners' surface is the answer: nothing made here enters a fit.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EVERY = 8  # nodes: 32 voxels
LEVELS = 12
Z_BEGIN, Z_END = 8872, 10372
MIDDLE = 191.5


def zone_rays(xyz: np.ndarray, normals: np.ndarray, usable: np.ndarray, centre_yx, every: int = EVERY) -> dict:  # fmt: skip
    """Middles, unit steps (z y x, away from the scroll's axis) and grid places of the rays."""
    at = np.zeros(usable.shape, bool)
    at[::every, ::every] = True
    rows, cols = np.nonzero(at & usable)
    mid = xyz[rows, cols][:, ::-1]
    step = normals[rows, cols][:, ::-1].copy()
    outward = ((mid[:, 1:] - centre_yx(mid[:, 0])) * step[:, 1:]).sum(1)
    step[outward < 0] *= -1
    return {"mid_zyx": mid, "step_zyx": step, "row": rows, "col": cols}


def rays_cmd(a: argparse.Namespace) -> int:
    sys.path[:0] = [str(HERE), str(HERE.parent / "pherc343/mesh_step")]
    import mesh_step_analysis as analysis
    import winner_coverage as wc

    xyz, valid = analysis.load_tifxyz(a.winner)
    zone = wc.zone_mask(valid, json.loads(a.zone.read_text())["zone"]["vertices_yx"])
    normals, has = analysis.grid_normals(xyz, valid)
    in_band = (xyz[..., 2] >= Z_BEGIN) & (xyz[..., 2] < Z_END)
    rays = zone_rays(xyz, normals, zone & has & in_band, axis_of(a.umbilicus))
    np.savez(a.out, **rays)
    print(json.dumps({"zone_nodes": int(zone.sum()), "with_a_normal_in_the_band": int((zone & has & in_band).sum()),
                      "rays": len(rays["row"])}))  # fmt: skip
    return 0


def axis_of(path: Path):
    """The scroll's axis (y, x) at given z, linear between the published points."""
    d = json.loads(path.read_text())
    pts = d.get("control_points", d) if isinstance(d, dict) else d
    p = np.array([[q["z"], q["y"], q["x"]] for q in pts], np.float64)
    p = p[np.argsort(p[:, 0])]
    return lambda z: np.stack([np.interp(z, p[:, 0], p[:, i]) for i in (1, 2)], -1)


def points_on(rays, t: np.ndarray, ray: np.ndarray) -> np.ndarray:
    """The point at sample t of each ray (its middle is sample 191.5)."""
    return rays["mid_zyx"][ray] + (t - MIDDLE)[:, None] * rays["step_zyx"][ray]


def psi_cmd(a: argparse.Namespace) -> int:
    """The fitted transform, built as villa's `infer_winding_volume.build_seed_rays` builds it (24 integration steps)."""
    import torch

    sys.path.insert(0, str(a.spiral))
    from sample_spiral import get_theta_and_radii
    from transforms import SpiralAndTransform
    from umbilicus import json_umbilicus_z_to_yx

    # As data only: tensors, plain values and the one numpy array the fitter stores, its random state (uint32).
    arrays = [np._core.multiarray._reconstruct, np.ndarray, np.dtype, np.dtypes.UInt32DType]  # fmt: skip
    with torch.serialization.safe_globals(arrays):
        ck = torch.load(a.fit, map_location="cpu", weights_only=True)
    cfg = dict(ck["cfg"])
    z0, z1 = int(ck["z_begin"]), int(ck["z_end"])
    z = np.arange(z0, z1)
    axis = json_umbilicus_z_to_yx(str(a.umbilicus), coordinate_scale=1.0)(z)
    device = torch.device(a.device)
    r, m = int(cfg["model_flow_bounds_radius"]), int(cfg["model_flow_bounds_z_margin"])
    model = SpiralAndTransform(
        flow_integration_steps=max(24, int(cfg["model_num_flow_integration_steps"])),
        flow_integration_solver=str(cfg["model_flow_integration_solver"]),
        flow_min_corner_zyx=torch.tensor([z0 - m, -r, -r], dtype=torch.int64, device=device),
        flow_max_corner_zyx=torch.tensor([z1 + m, r, r], dtype=torch.int64, device=device),
        umbilicus_zyx=torch.from_numpy(np.concatenate([z[:, None], axis], -1).astype(np.float32)).to(device),
        config=cfg, spiral_outward_sense=str(ck.get("spiral_outward_sense") or "CW"),
    ).to(device)  # fmt: skip
    model.load_state_dict(ck["spiral_and_transform"])
    model.eval()
    rays, found = np.load(a.rays), np.load(a.crossings)
    n = len(rays["row"])
    ray = np.repeat(np.arange(n), np.diff(found["offsets"]))
    points = np.concatenate([rays["mid_zyx"], points_on(rays, found["t"].astype(np.float64), ray)])  # fmt: skip
    theta, radius = [], []
    with torch.inference_mode():
        transform, dr = model.get_slice_to_spiral_transform(), model.get_dr_per_winding()  # fmt: skip
        for i in range(0, len(points), 100_000):
            s = transform(torch.from_numpy(points[i : i + 100_000].astype(np.float32)).to(device))  # fmt: skip
            th, rad, _ = get_theta_and_radii(s[..., 1:], dr)
            theta.append(th.cpu().numpy())
            radius.append((rad / dr).cpu().numpy())
    th, rad = np.concatenate(theta).astype(np.float64), np.concatenate(radius).astype(np.float64)  # fmt: skip
    np.savez(a.out, on_sheet_theta=th[:n], on_sheet_radius=rad[:n], theta=th[n:], radius=rad[n:], ray=ray,
             level=found["level"], z=points[n:, 0], band=[z0, z1])  # fmt: skip
    return 0


def winding_number(theta: np.ndarray, radius: np.ndarray, about: float) -> np.ndarray:
    """Radius in windings less the angle's share of a turn, the angle measured from `about` so that a zone across the
    spiral's zero angle does not break in two."""
    turn = (theta - about + np.pi) % (2 * np.pi) - np.pi
    return radius - turn / (2 * np.pi)


def best_share(
    values: np.ndarray, total: int, half: float = 0.5
) -> tuple[float, float | None]:
    """The largest share of `total` that lies within `half` of one value, and that value."""
    v = np.sort(values[np.isfinite(values)])
    if not len(v):
        return 0.0, None
    ends = np.searchsorted(v, v + 2 * half, side="right")
    n = ends - np.arange(len(v))
    i = int(n.argmax())
    return float(n[i] / total), float(v[i] + half)


def shares(psi, total: int) -> dict:
    about = float(np.angle(np.exp(1j * psi["on_sheet_theta"]).mean()))
    on = winding_number(psi["on_sheet_theta"], psi["on_sheet_radius"], about)
    out = {}
    s, at = best_share(on, total)
    out["0"] = {"share": round(s, 4), "winding": round(at, 2) if at is not None else None, "rays": len(on),
                "p10_p90": [round(float(q), 2) for q in np.quantile(on, (0.1, 0.9))]}  # fmt: skip
    w = winding_number(psi["theta"], psi["radius"], about) - psi["level"]
    inside = (psi["z"] >= psi["band"][0]) & (psi["z"] < psi["band"][1])
    for k in [*range(-LEVELS, 0), *range(1, LEVELS + 1)]:
        v = w[(psi["level"] == k) & inside]
        s, at = best_share(v, total)
        out[str(k)] = {"share": round(s, 4), "winding": round(at, 2) if at is not None else None, "rays": len(v),
                       "p10_p90": [round(float(q), 2) for q in np.quantile(v, (0.1, 0.9))] if len(v) else None}  # fmt: skip
    return out


def decide(s: dict) -> str:
    """PLAN_zone_check.md's rule, written before the model was run on this scroll."""
    zero = s["0"]["share"]
    far = [s[str(sign * k)]["share"] for sign in (-1, 1) for k in range(6, LEVELS + 1)]
    every = [v["share"] for k, v in s.items() if k != "0"]
    if max(far) >= 0.50 and max(far) >= zero + 0.20:
        return "GO"
    return "NO_GO" if max(every) < zero + 0.10 else "BETWEEN"


def by_level(psi) -> tuple[np.ndarray, np.ndarray]:
    """The estimates W(k), rays x levels -12..12 with the sheet itself in the middle, as run and with each ray turned so
    that our fit's winding number grows along it (levels change sign when a ray is turned)."""
    n = len(psi["on_sheet_theta"])
    about = float(np.angle(np.exp(1j * psi["on_sheet_theta"]).mean()))
    m = (np.abs(psi["level"]) <= LEVELS) & (psi["z"] >= psi["band"][0]) & (psi["z"] < psi["band"][1])  # fmt: skip
    p = np.full((n, 2 * LEVELS + 1), np.nan)
    p[psi["ray"][m], psi["level"][m].astype(int) + LEVELS] = winding_number(psi["theta"][m], psi["radius"][m], about)  # fmt: skip
    p[:, LEVELS] = winding_number(psi["on_sheet_theta"], psi["on_sheet_radius"], about)
    near = p[:, LEVELS - 3 : LEVELS + 4]
    has = np.isfinite(near)
    side = np.where(has, near, 0.0)
    counts = np.maximum(has[:, :3].sum(1), 1), np.maximum(has[:, 4:].sum(1), 1)
    falls = (side[:, 4:].sum(1) / counts[1] < side[:, :3].sum(1) / counts[0]) & has[:, :3].any(1) & has[:, 4:].any(1)  # fmt: skip
    turned = p.copy()
    turned[falls] = turned[falls][:, ::-1]
    k = np.arange(-LEVELS, LEVELS + 1)
    return p - k, turned - k


def paired(w: np.ndarray, half: float = 0.5) -> dict:
    """At each level, on the rays that have it: S there against S on the sheet itself; and, about the zone's best value,
    how many of the rays our fit has wrong the count puts right, and how many it has right stay right."""
    on = w[:, LEVELS]
    centre = best_share(on, len(on))[1]
    good = np.abs(on - centre) <= half
    out = {}
    for k in [*range(-LEVELS, 0), *range(1, LEVELS + 1)]:
        v = w[:, LEVELS + k]
        g = np.isfinite(v)
        if g.sum() < 100:
            continue
        hit = np.abs(v - centre) <= half
        out[str(k)] = {"rays": int(g.sum()), "on_the_sheet": round(best_share(on[g], int(g.sum()))[0], 4),
                       "from_this_level": round(best_share(v[g], int(g.sum()))[0], 4),
                       "wrong_put_right": round(float(hit[g & ~good].mean()), 4) if (g & ~good).any() else None,
                       "right_kept": round(float(hit[g & good].mean()), 4) if (g & good).any() else None}  # fmt: skip
    return out


def record_cmd(a: argparse.Namespace) -> int:
    psi = np.load(a.psi)
    score = json.loads(a.score.read_text())
    if shares(psi, len(psi["on_sheet_theta"])) != score["S"]:
        raise SystemExit("the score does not follow from these winding numbers")
    as_run, turned = by_level(psi)
    on = as_run[:, LEVELS]
    off = np.abs(on - best_share(on, len(on))[1])
    doc = {**score, "plan": a.plan.read_text(), "known_answer": json.loads(a.known.read_text()),
           "not_registered": {
               "rays_turned": int((as_run[:, LEVELS + 1] != turned[:, LEVELS + 1])[np.isfinite(as_run[:, LEVELS + 1])].sum()),
               "our_fit_on_the_sheet": {"within_a_quarter": round(float((off <= 0.25).mean()), 4),
                                        "within_a_half": round(float((off <= 0.5).mean()), 4),
                                        "over_one": round(float((off > 1).mean()), 4)},
               "largest_share_of_rays_with_a_level_6_to_12_away": round(max(score["S"][str(s * k)]["rays"] for s in (-1, 1)
                                                                            for k in range(6, LEVELS + 1)) / score["rays"], 4),
               "same_rays_as_run": paired(as_run), "same_rays_turned_by_our_fit": paired(turned)}}  # fmt: skip
    a.out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    return 0


def score_cmd(a: argparse.Namespace) -> int:
    psi = np.load(a.psi)
    s = shares(psi, len(psi["on_sheet_theta"]))
    doc = {"finding": 155, "step": "zone check", "rays": len(psi["on_sheet_theta"]), "decision": decide(s), "S": s}  # fmt: skip
    a.out.write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps(doc["decision"]), *(f"{k:>4} {v['share']:.3f} w {v['winding']} n {v['rays']} {v['p10_p90']}" for k, v in s.items()), sep="\n")  # fmt: skip
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    sub = ap.add_subparsers(dest="what", required=True)
    r = sub.add_parser("rays")
    r.add_argument("out", type=Path)
    for name in ("--winner", "--zone", "--umbilicus"):
        r.add_argument(name, type=Path, required=True)
    p = sub.add_parser("psi")
    p.add_argument("out", type=Path)
    for name in ("--rays", "--crossings", "--fit", "--umbilicus", "--spiral"):
        p.add_argument(name, type=Path, required=True)
    p.add_argument("--device", default="cuda")
    s = sub.add_parser("score")
    s.add_argument("out", type=Path)
    s.add_argument("--psi", type=Path, required=True)
    c = sub.add_parser("record")
    c.add_argument("out", type=Path)
    for name in ("--psi", "--score", "--plan", "--known"):
        c.add_argument(name, type=Path, required=True)
    a = ap.parse_args()
    return {"rays": rays_cmd, "psi": psi_cmd, "score": score_cmd, "record": record_cmd}[
        a.what
    ](a)


if __name__ == "__main__":
    raise SystemExit(main())
