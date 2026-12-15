"""Incremental inference + stitching + scoring for the full-band merged-1667 render.

The band (y=[100,1950) x 30097) is rendered in overlapping chunks by
merged_fullband_render.py. This module:
  1. runs arm C + legacy inference on each COMPLETED chunk fragment (incremental —
     safe to invoke while the render is still going; per-chunk maps are cached),
  2. once all chunks are inferred, stitches them into one (1850, 30097) map with
     seams in the middle of each overlap (per-chunk inference edge artifacts are
     trimmed away),
  3. scores the stitched maps via `scrollgt score-columns --origin 100 0` — the full
     n=18v17 column-baseline measurement.

Run `--incremental` from a poll loop during the render; run without flags at the end.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

sys.path.insert(0, os.path.abspath("."))
from repro.sota_data.fragment import detector_input_paths, has_detector_inputs
from repro.sota_data.merged_fullband_render import (
    CHUNK_W,
    OUT_ROOT,
    OVERLAP,
    W_TOTAL,
    Y0,
    H,
    chunk_specs,
)

SCROLLGT = os.path.abspath("../scrollgt")
TARGET = os.path.join(SCROLLGT, "data/pherc1667_merged_columns")
MODELS = {
    "arm_C": "models/detector_xscroll_c/detector_epoch=11.ckpt",
    "legacy": "models/detector/detector_epoch=7.ckpt",
}
CACHE = "local_data/fullband_preds"
OUT = "reports/detector"
CACHE_VERSION = "fullband-v1"


def chunk_trims(specs, overlap):
    """Per-chunk (x0, left_trim, right_trim) placing seams mid-overlap."""
    half = overlap // 2
    out = []
    for i, (x0, w) in enumerate(specs):
        lt = half if i > 0 else 0
        rt = half if i < len(specs) - 1 else 0
        out.append((x0, lt, rt))
    return out


def stitch(preds, specs, overlap, total_w):
    """Assemble per-chunk maps {x0: (H,w) array} into one (H, total_w) map."""
    missing = [x0 for x0, _ in specs if x0 not in preds]
    if missing:
        raise ValueError(f"missing chunks at x0={missing}")
    H = next(iter(preds.values())).shape[0]
    for x0, w in specs:
        if preds[x0].shape != (H, w):
            raise ValueError(
                f"chunk x0={x0} has shape {preds[x0].shape}, expected {(H, w)}"
            )
    full = np.empty((H, total_w), np.float32)
    full[:] = np.nan
    for (x0, w), (_, lt, rt) in zip(specs, chunk_trims(specs, overlap), strict=False):
        full[:, x0 + lt : x0 + w - rt] = preds[x0][:, lt : w - rt]
    if not np.isfinite(full).all():
        raise ValueError("stitched map has uncovered pixels")
    return full


def _chunk_done(fid):
    return has_detector_inputs(OUT_ROOT, fid)


def _sha256(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _render_hashes(fid):
    return [_sha256(path) for path in detector_input_paths(OUT_ROOT, fid)]


def _cache_entry(name, x0, checkpoint_hash, render_hashes):
    # Bump the version when the label-free inference recipe changes.
    path = Path(CACHE) / f"{name}_x{x0:05d}.npz"
    inputs = [CACHE_VERSION, f"merged_band_x{x0:05d}", checkpoint_hash, *render_hashes]
    return path, inputs


def _valid_prediction(prob, width):
    return (
        isinstance(prob, np.ndarray)
        and prob.shape == (H, width)
        and prob.dtype == np.float32
        and prob.min() >= 0
        and prob.max() <= 1
    )


def _cached_prediction(path, inputs, width):
    try:
        with np.load(path, allow_pickle=False) as record:
            if not np.array_equal(record["inputs"], inputs):
                return None
            prob = record["prob"]
    except (FileNotFoundError, BadZipFile, EOFError, KeyError, TypeError, ValueError):
        return None
    return prob if _valid_prediction(prob, width) else None


def _infer_chunk(name, ckpt, x0, width, cache, inputs):
    fid = f"merged_band_x{x0:05d}"
    from repro.sota_data.scroll3_render import infer_no_label

    print(f"inferring {name} on {fid} ...", flush=True)
    prob = infer_no_label(OUT_ROOT, fid, checkpoint=ckpt).astype(np.float32)
    if not _valid_prediction(prob, width):
        raise ValueError(f"invalid prediction for {name} on {fid}")
    _, current = _cache_entry(name, x0, _sha256(ckpt), _render_hashes(fid))
    if current != inputs:
        raise ValueError(f"inputs changed during inference for {name} on {fid}")
    # Publish the prediction and its provenance together.
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        staged = Path(tmp) / cache.name
        np.savez(staged, inputs=inputs, prob=prob)
        os.replace(staged, cache)


def infer_available():
    """Infer completed chunks and return (n_done, n_total) per model."""
    os.makedirs(CACHE, exist_ok=True)
    specs = chunk_specs()
    done = dict.fromkeys(MODELS, 0)
    checkpoint_hashes = {}
    for x0, width in specs:
        fid = f"merged_band_x{x0:05d}"
        if not _chunk_done(fid):
            continue
        render_hashes = _render_hashes(fid)
        for name, ckpt in MODELS.items():
            if name not in checkpoint_hashes:
                checkpoint_hashes[name] = _sha256(ckpt)
            cache, inputs = _cache_entry(
                name, x0, checkpoint_hashes[name], render_hashes
            )
            if _cached_prediction(cache, inputs, width) is None:
                _infer_chunk(name, ckpt, x0, width, cache, inputs)
            done[name] += 1
    for name, count in done.items():
        print(f"{name}: {count}/{len(specs)} chunks inferred", flush=True)
    return {name: (count, len(specs)) for name, count in done.items()}


def _score_and_publish(name, full, checkpoint_hash, chunks):
    """Keep the last completed run intact until a fresh scorecard is ready."""
    import cv2

    from vesuvius_autoresearch.core.file_modes import replacement_mode

    out = Path(OUT)
    out.mkdir(parents=True, exist_ok=True)
    # CACHE and OUT may be on different filesystems. Stage beside each destination.
    with (
        tempfile.TemporaryDirectory(dir=CACHE) as maps,
        tempfile.TemporaryDirectory(dir=out) as reports,
    ):
        pred = Path(maps) / f"{name}_fullband.npy"
        preview = Path(reports) / f"columns_fullband_{name}_pred.png"
        card = Path(reports) / f"columns_fullband_{name}.json"
        np.save(pred, full)
        if not cv2.imwrite(str(preview), (full[::6, ::6] * 255).astype(np.uint8)):
            raise OSError(f"failed to write {preview.name}")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "scrollgt.cli",
                "score-columns",
                str(pred),
                TARGET,
                "--origin",
                str(Y0),
                "0",
                "--json-out",
                str(card),
            ],
            check=True,
            env={**os.environ, "PYTHONPATH": os.path.join(SCROLLGT, "src")},
        )
        report = json.loads(card.read_text())
        if (
            not isinstance(report, dict)
            or not isinstance(report.get("metrics"), dict)
            or not report["metrics"]
        ):
            raise ValueError(f"missing or invalid metrics in {card.name}")
        if report.get("prediction", pred.name) != pred.name:
            raise ValueError(f"wrong prediction in {card.name}")
        report["fullband_provenance"] = {
            "cache_version": CACHE_VERSION,
            "checkpoint_sha256": checkpoint_hash,
            "chunks": chunks,
            "origin": [Y0, 0],
            "prediction_sha256": _sha256(pred),
            "preview_sha256": _sha256(preview),
        }
        card.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

        outputs = [
            (pred, Path(CACHE) / pred.name),
            (preview, out / preview.name),
            (card, out / card.name),
        ]
        for staged, destination in outputs:
            if destination.is_symlink() or (
                destination.exists() and not destination.is_file()
            ):
                raise ValueError(f"unsafe output path: {destination}")
            staged.chmod(replacement_mode(destination))
        # A partial replacement must never carry the previous run's metrics.
        (out / card.name).unlink(missing_ok=True)
        for staged, destination in outputs:
            os.replace(staged, destination)
        return report["metrics"]


def stitch_and_score():
    specs = chunk_specs()
    results = {}
    for name, ckpt in MODELS.items():
        checkpoint_hash = _sha256(ckpt)
        preds = {}
        chunks = []
        for x0, width in specs:
            fid = f"merged_band_x{x0:05d}"
            hashes = _render_hashes(fid)
            cache, inputs = _cache_entry(name, x0, checkpoint_hash, hashes)
            prob = _cached_prediction(cache, inputs, width)
            if prob is None:
                raise ValueError(
                    f"missing, invalid or stale prediction for {name} on {fid}"
                )
            preds[x0] = prob
            chunks.append(
                {
                    "x0": x0,
                    "width": width,
                    "mask_sha256": hashes[0],
                    "layers_17_42_sha256": hashes[1:],
                }
            )
        full = stitch(preds, specs, OVERLAP, W_TOTAL)
        results[name] = _score_and_publish(name, full, checkpoint_hash, chunks)
    print(json.dumps(results, indent=1, default=float))
    return results


def main():
    status = infer_available()
    if "--incremental" in sys.argv:
        return 0
    if any(done < total for done, total in status.values()):
        raise SystemExit(
            "not all chunks rendered/inferred yet — "
            "use --incremental while the render runs"
        )
    stitch_and_score()
    return 0


if __name__ == "__main__":
    sys.exit(main())
