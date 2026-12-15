"""Model baselines for the ScrollGT column-level target (pherc1667_merged_columns).

Runs arm C (3-scroll distilled student; trained on NO PHerc-1667 data) and the legacy
detector over a rendered multi-column region of the merged full-reading geometry, then
scores both through `scrollgt score-columns` with the region's grid origin. The
PNG previews are saved next to the scorecards for visual review (see BASELINES).
The full-resolution NPY files exist only during scoring.

Region: cols 17-19 (text, single-strip, unflagged) — grid y0=100 x0=20800 h=1710 w=3990,
rendered by render_cli --tifxyz (fragment merged_cols17to19).
"""

import json
import os
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, os.path.abspath("."))
from repro.sota_data.column_scoring import (
    file_sha256,
    publish_scorecard,
    render_hashes,
    score_columns,
)
from repro.sota_data.fragment import has_detector_inputs
from repro.sota_data.scroll3_render import infer_no_label

FRAG_ROOT = "local_data/rendered_1667"
FRAG_ID = "merged_cols17to19"
ORIGIN = (100, 20800)
SCROLLGT = os.path.abspath("../scrollgt")
TARGET = os.path.join(SCROLLGT, "data/pherc1667_merged_columns")
ARM_C = "models/detector_xscroll_c/detector_epoch=11.ckpt"
LEGACY = "models/detector/detector_epoch=7.ckpt"
OUT = "reports/detector"


def main():
    frag = os.path.join(FRAG_ROOT, FRAG_ID)
    if not has_detector_inputs(FRAG_ROOT, FRAG_ID):
        raise SystemExit(
            f"rendered fragment missing or incomplete: {frag} — run the render first"
        )
    rows = {}
    for name, ckpt in (("arm_C", ARM_C), ("legacy", LEGACY)):
        if not os.path.exists(ckpt):
            print(f"{name}: checkpoint {ckpt} missing — skipped", flush=True)
            continue
        checkpoint_hash = file_sha256(ckpt)
        hashes = render_hashes(FRAG_ROOT, FRAG_ID)
        prob = infer_no_label(FRAG_ROOT, FRAG_ID, checkpoint=ckpt).astype(np.float32)
        if (
            file_sha256(ckpt) != checkpoint_hash
            or render_hashes(FRAG_ROOT, FRAG_ID) != hashes
        ):
            raise ValueError(f"inputs changed during inference for {name} on {FRAG_ID}")
        out = Path(OUT)
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            stem = f"columns_baseline_{name}"
            pred = Path(tmp) / f"{stem}_pred.npy"
            preview = Path(tmp) / f"{stem}_pred.png"
            card = Path(tmp) / f"{stem}.json"
            np.save(pred, prob)
            pixels = (np.clip(prob[::3, ::3], 0, 1) * 255).astype(np.uint8)
            if not cv2.imwrite(str(preview), pixels):
                raise OSError(f"failed to write {preview.name}")
            prediction_hash = file_sha256(pred)
            report = score_columns(
                pred, card, scrollgt=SCROLLGT, target=TARGET, origin=ORIGIN
            )
            report["partial_provenance"] = {
                "fragment_id": FRAG_ID,
                "origin": list(ORIGIN),
                "checkpoint_sha256": checkpoint_hash,
                "mask_sha256": hashes[0],
                "layers_17_42_sha256": hashes[1:],
                "prediction_sha256": prediction_hash,
                "preview_sha256": file_sha256(preview),
            }
            # Only the preview and card are retained for this partial baseline.
            publish_scorecard(report, card, out, [(preview, out / preview.name)])
            rows[name] = report["metrics"]
    print(json.dumps(rows, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
