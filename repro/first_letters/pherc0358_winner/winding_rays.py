"""Run villa's winding model (scrollprize/winding_model_9um) along given rays and keep each ray's centre-line phase.

    winding_rays.py run RAYS.npz OUT.npz --volume 0358|paris4 --ct CACHE --villa VILLA --model CKPT [--batch N]
    winding_rays.py known-answer STORE OUT.json ...   villa's own published rays on PHerc. Paris 4, run again here

RAYS.npz: `mid_zyx` (n, 3), the point at the middle of the ray, and `step_zyx` (n, 3), the unit direction.
This is villa's `infer_winding_volume.py --spiral-supervision-only` for a list of rays: the same 128 x 128 x 384 slab around
each ray (trilinear, spacing 1), the same model and bfloat16 autocast, and villa's `decode_center_ray` for the crossings.
villa's script needs its compiled reader and a fit checkpoint; this needs neither. The phase counts sheets along the
ray, so a crossing's level is a winding number relative to the ray's middle.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from atlas_grow import (
    Chunks,  # noqa: E402  (finding 154's reader of the public CT, kept on disk)
)

BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com"
VOLUMES = {
    "0358": (f"{BUCKET}/PHerc0358/volumes/20250821151737-9.362um-1.2m-113keV-masked.zarr/0", (14744, 7783, 7783)),
    "paris4": (f"{BUCKET}/PHercParis4/volumes/20260411134726-2.400um-0.2m-78keV-masked.zarr/2", (18946, 8174, 8174)),
}  # fmt: skip
LENGTH, ACROSS = 384, 128
CENTRE = 64  # the transverse sample whose line villa decodes and stores (its slab is centred half a voxel beside it)
NEEDS_GIB = 8.0


def frame(mid_zyx: np.ndarray, step_zyx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """villa's slab frame (`VolumeSlabExtractor.slab_frame`) placed so that the decoded line passes through `mid_zyx`:
    the slab's first voxel and its three axes, in z y x."""
    d = np.asarray(step_zyx, np.float64)[::-1]
    d = d / np.linalg.norm(d)
    ref = np.zeros(3)
    ref[int(np.argmin(np.abs(d)))] = 1.0
    a = np.cross(ref, d)
    a /= np.linalg.norm(a)
    b = np.cross(d, a)
    start = np.asarray(mid_zyx, np.float64)[::-1] - 0.5 * (LENGTH - 1) * d - CENTRE * (a + b)  # fmt: skip
    return start[::-1].copy(), np.stack([a, b, d])[:, ::-1].copy()


def box(origin: np.ndarray, axes: np.ndarray, shape: tuple[int, ...]) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The voxels a slab reads, clipped to the volume; empty if the slab lies outside."""
    far = np.array([[i, j, k] for i in (0, ACROSS - 1) for j in (0, ACROSS - 1) for k in (0, LENGTH - 1)])  # fmt: skip
    p = origin + far @ axes
    lo = np.clip(np.floor(p.min(0)).astype(int), 0, None)
    hi = np.minimum(np.floor(p.max(0)).astype(int) + 2, shape)
    return lo, np.maximum(hi, lo)


def slab(torch, ct: np.ndarray, lo: np.ndarray, origin: np.ndarray, axes: np.ndarray, shape, device):  # fmt: skip
    """The CT on the slab (trilinear, zero outside) and which of its points lie inside the volume."""
    o = torch.tensor(origin, dtype=torch.float32, device=device)
    e = torch.tensor(axes, dtype=torch.float32, device=device)
    n = torch.arange(ACROSS, dtype=torch.float32, device=device)
    t = torch.arange(LENGTH, dtype=torch.float32, device=device)
    p = o + n[:, None, None, None] * e[0] + n[None, :, None, None] * e[1] + t[None, None, :, None] * e[2]  # fmt: skip
    inside = ((p >= 0) & (p < torch.tensor(shape, dtype=torch.float32, device=device))).all(-1)  # fmt: skip
    if min(ct.shape) < 2:
        return torch.zeros(p.shape[:3], device=device), inside
    size = torch.tensor(ct.shape, dtype=torch.float32, device=device)
    g = (p - torch.tensor(lo, dtype=torch.float32, device=device)) / (size - 1) * 2 - 1
    v = torch.from_numpy(ct).to(device)[None, None].float()
    image = torch.nn.functional.grid_sample(v, g.flip(-1)[None], mode="bilinear", padding_mode="zeros",
                                            align_corners=True)[0, 0]  # fmt: skip
    return image, inside


def load(villa: Path, ckpt: Path, device: str):
    """villa's model and its decoder. The checkpoint is read as data only (weights_only)."""
    import torch

    sys.modules.setdefault("vc_reader", types.ModuleType("vc_reader"))
    sys.path.insert(0, str(villa / "vesuvius/src"))
    from vesuvius.neural_tracing.winding_models.legacy.winding_model_9um.export_spiral_supervision import (
        center_ray_layout,
        decode_center_ray,
    )
    from vesuvius.neural_tracing.winding_models.legacy.winding_model_9um.winding_model import (
        WindingModel,  # fmt: skip
    )

    state = torch.load(ckpt, map_location="cpu", weights_only=True)
    cfg = state["config"]
    assert (cfg["ray_length"], cfg["transverse_size"], cfg["spacing"], cfg["column_stride"], cfg["sampling"]) == (
        LENGTH, ACROSS, 1.0, 1, "trilinear")  # fmt: skip
    model = WindingModel(cfg["model"])
    model.load_state_dict(state["model"])
    return torch, model.to(device).eval(), center_ray_layout, decode_center_ray


def phases(mid: np.ndarray, step: np.ndarray, ct: Chunks, loaded, *, batch: int, device: str,
           log=print) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Each ray's phase along its centre line and its validity, (n, 384)."""
    torch, model, layout, _ = loaded
    out, ok = np.zeros((len(mid), LENGTH), np.float32), np.zeros((len(mid), LENGTH), bool)  # fmt: skip
    column, valid_column, centre, _ = layout(ACROSS, 1, ACROSS, LENGTH)
    assert centre == CENTRE

    def read(i: int):
        origin, axes = frame(mid[i], step[i])
        lo, hi = box(origin, axes, ct.shape)
        return i, origin, axes, lo, ct[tuple(slice(a, b) for a, b in zip(lo, hi, strict=True))]  # fmt: skip

    t0 = time.time()
    with ThreadPoolExecutor(3) as pool, torch.inference_mode():
        for at in range(0, len(mid), batch * 8):
            waiting = list(pool.map(read, range(at, min(at + batch * 8, len(mid)))))
            for b in range(0, len(waiting), batch):
                part = waiting[b : b + batch]
                pairs = [slab(torch, c, lo, o, e, ct.shape, device) for _, o, e, lo, c in part]  # fmt: skip
                images, inside = (torch.stack([p[k] for p in pairs]) for k in (0, 1))
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    phase = model(images, inside)["phase"]
                for n, (i, *_) in enumerate(part):
                    out[i] = phase[n, column, column].float().cpu().numpy()
                    ok[i] = inside[n, valid_column, valid_column].cpu().numpy()
            done = min(at + batch * 8, len(mid))
            log(f"{done}/{len(mid)} rays {done / (time.time() - t0):.2f}/s peak {torch.cuda.max_memory_reserved() / 2**30:.1f} GiB "
                f"fetched {ct.fetched}", flush=True)  # fmt: skip
    return out, ok


def crossings(phase: np.ndarray, valid: np.ndarray, decode) -> list[tuple[np.ndarray, np.ndarray]]:  # fmt: skip
    anchor = int(round((LENGTH - 1) / 2.0))
    return [decode(p, v, anchor=anchor) for p, v in zip(phase, valid, strict=True)]


def known_answer(store: Path, picks: np.ndarray, found: list) -> dict:
    """Our crossings against villa's published ones on the same rays: matched by level, how far apart along the ray."""
    t = np.load(store / "crossing_t.npy", allow_pickle=False)
    level = np.load(store / "crossing_level.npy", allow_pickle=False)
    at = np.load(store / "crossing_offsets.npy", allow_pickle=False)
    apart, theirs, matched, same_count = [], 0, 0, 0
    for i, (pos, lev) in zip(picks, found, strict=True):
        s = slice(at[i], at[i + 1])
        mine = dict(zip(lev.tolist(), pos.tolist(), strict=True))
        theirs += s.stop - s.start
        same_count += len(lev) == s.stop - s.start
        for lv, tt in zip(level[s].tolist(), t[s].tolist(), strict=True):
            if lv in mine:
                matched += 1
                apart.append(abs(mine[lv] - tt))
    d = np.asarray(apart)
    return {"rays": len(picks), "their_crossings": int(theirs), "matched_by_level": round(matched / theirs, 4),
            "rays_with_the_same_number": int(same_count),
            "apart_vx": {"median": round(float(np.median(d)), 4), "p95": round(float(np.quantile(d, 0.95)), 4),
                         "max": round(float(d.max()), 4)}, "within_1_vx": round(float((d <= 1).mean()), 4)}  # fmt: skip


def pick_known(store: Path, count: int, groups: int, seed: int = 0) -> np.ndarray:
    """Rays of the published shard in a few tight groups, so that few CT chunks are read: random centres, nearest rays."""
    o = np.load(store / "ray_origin_zyx.npy", allow_pickle=False) + 191.5 * np.load(store / "ray_step_zyx.npy", allow_pickle=False)  # fmt: skip
    rng = np.random.default_rng(seed)
    out: list[int] = []
    for c in rng.choice(len(o), groups, replace=False):
        near = np.argsort(((o - o[c]) ** 2).sum(1))
        out += [int(i) for i in near if i not in out][: count // groups]
    return np.asarray(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    ap.add_argument("what", choices=("run", "known-answer"))
    ap.add_argument("source", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--volume", choices=sorted(VOLUMES), default="0358")
    ap.add_argument("--ct", type=Path, required=True)
    ap.add_argument("--villa", type=Path, required=True)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--count", type=int, default=48)
    ap.add_argument("--groups", type=int, default=4)
    ap.add_argument("--allow-gib", type=float, default=NEEDS_GIB)
    a = ap.parse_args()
    if a.out.exists():
        print(f"{a.out} exists", file=sys.stderr)
        return 2
    loaded = load(a.villa, a.model, "cpu")
    torch = loaded[0]
    free = torch.cuda.mem_get_info()[0] / 2**30
    if free < a.allow_gib:
        print(
            f"{free:.1f} GiB of GPU memory free, {a.allow_gib} needed", file=sys.stderr
        )
        return 3
    # Never take what the training loop needs: a run that grew past its share has crashed it (finding 154).
    torch.cuda.set_per_process_memory_fraction(a.allow_gib * 2**30 / torch.cuda.get_device_properties(0).total_memory)  # fmt: skip
    loaded = (torch, loaded[1].to("cuda"), *loaded[2:])
    volume = "paris4" if a.what == "known-answer" else a.volume
    url, shape = VOLUMES[volume]
    ct = Chunks(a.ct, shape, url)
    digest = hashlib.sha256(a.model.read_bytes()).hexdigest()
    if a.what == "known-answer":
        picks = pick_known(a.source, a.count, a.groups)
        step = np.load(a.source / "ray_step_zyx.npy", allow_pickle=False)[picks].astype(np.float64)  # fmt: skip
        mid = np.load(a.source / "ray_origin_zyx.npy", allow_pickle=False)[picks] + 0.5 * (LENGTH - 1) * step  # fmt: skip
        phase, ok = phases(mid, step, ct, loaded, batch=a.batch, device="cuda")
        doc = {"model_sha256": digest, "volume": url, **known_answer(a.source, picks, crossings(phase, ok, loaded[3]))}  # fmt: skip
        a.out.write_text(json.dumps(doc, indent=1) + "\n")
        print(json.dumps(doc, indent=1))
        return 0
    rays = np.load(a.source, allow_pickle=False)
    phase, ok = phases(rays["mid_zyx"].astype(np.float64), rays["step_zyx"].astype(np.float64), ct, loaded,
                       batch=a.batch, device="cuda")  # fmt: skip
    found = crossings(phase, ok, loaded[3])
    counts = np.array([len(t) for t, _ in found])
    part = a.out.with_name(a.out.name + ".part.npz")
    np.savez(part, phase=phase, valid=ok, offsets=np.concatenate([[0], np.cumsum(counts)]),
             t=np.concatenate([t for t, _ in found]), level=np.concatenate([lv for _, lv in found]),
             model_sha256=digest)  # fmt: skip
    part.replace(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
