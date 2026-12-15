"""Render readiness and chunk stitching for the merged-1667 column baselines."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repro.sota_data import (
    columns_baseline as columns,
    merged_fullband_render as render,
    merged_fullband_score as score,
)
from repro.sota_data.merged_fullband_score import chunk_trims, stitch
from repro.sota_data.render_surface import write_render_fragment


def _fragment(root, fid):
    return Path(
        write_render_fragment(
            np.ones((26, 4, 4), np.uint8), np.ones((4, 4), bool), root, fid, {}
        )
    )


def test_fullband_resume_uses_only_requested_root(tmp_path, monkeypatch):
    root = tmp_path / "run[1]"
    fid = "merged_band_x00000"
    _fragment(tmp_path / "run1", fid)
    monkeypatch.setattr(render, "OUT_ROOT", root)
    monkeypatch.setattr(render, "ensure_local_mesh", lambda: None)
    monkeypatch.setattr(render, "premask_z_overrun", lambda: None)
    monkeypatch.setattr(render, "chunk_specs", lambda: [(0, 4)])

    def publish(*args, out_root, frag_id, **kwargs):
        return _fragment(out_root, frag_id), {"valid_frac": 1, "clamped_frac": 0}

    monkeypatch.setattr(render, "render_region_tifxyz", publish)
    assert render.main() == 0
    assert (root / fid / "layers/30.tif").is_file()
    (tmp_path / "run1").rename(tmp_path / "other")
    # Repeating the render must skip the existing chunk.
    assert render.main() == 0


@pytest.mark.parametrize("invalid", ["empty", "directory"])
def test_fullband_resume_preserves_incomplete_render(tmp_path, monkeypatch, invalid):
    fid = "merged_band_x00000"
    layer = _fragment(tmp_path, fid) / "layers/30.tif"
    layer.unlink()
    if invalid == "empty":
        layer.touch()
    else:
        layer.mkdir()
    monkeypatch.setattr(render, "OUT_ROOT", tmp_path)
    monkeypatch.setattr(render, "ensure_local_mesh", lambda: None)
    monkeypatch.setattr(render, "premask_z_overrun", lambda: None)
    monkeypatch.setattr(
        render,
        "render_region_tifxyz",
        lambda *a, **kw: pytest.fail("started rendering"),
    )
    with pytest.raises(FileExistsError, match=f"incomplete render.*{fid}"):
        render.main()
    assert layer.exists()


def test_fullband_scoring_uses_only_requested_root(tmp_path, monkeypatch):
    root = tmp_path / "run[1]"
    sibling = tmp_path / "run1"
    fid = "merged_band_x00000"
    _fragment(sibling, fid)
    monkeypatch.setattr(score, "OUT_ROOT", root)
    assert not score._chunk_done(fid)
    sibling.rename(root)
    assert score._chunk_done(fid)


@pytest.mark.parametrize("missing", ["layers/30.tif", "merged_cols17to19_mask.png"])
def test_column_readers_require_every_detector_input(tmp_path, monkeypatch, missing):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(columns, "FRAG_ROOT", tmp_path)
    monkeypatch.setattr(score, "OUT_ROOT", tmp_path)
    frag = _fragment(tmp_path, columns.FRAG_ID)
    (frag / missing).unlink()
    if missing.endswith(".tif"):
        # A count of 26 TIFFs does not guarantee the detector's 17-42 window.
        (frag / "layers/43.tif").write_bytes(b"extra")
    with pytest.raises(SystemExit, match="fragment"):
        columns.main()
    assert not score._chunk_done(columns.FRAG_ID)


def test_chunk_trims_cover_width_contiguously():
    specs = [(0, 3800), (3544, 3800), (7088, 3800), (10632, 3800)]
    total_w = 10632 + 3800
    trims = chunk_trims(specs, overlap=256)
    # each entry: (x0, left_trim, right_trim); assembled spans must tile exactly
    spans = [
        (x0 + lt, x0 + w - rt)
        for (x0, w), (x0b, lt, rt) in zip(specs, trims, strict=False)
    ]
    assert spans[0][0] == 0 and spans[-1][1] == total_w
    for (a0, a1), (b0, b1) in zip(spans, spans[1:], strict=False):
        assert a1 == b0  # contiguous, no gap, no double-cover


def test_stitch_assembles_known_values_with_seams_in_overlap_middles():
    specs = [(0, 40), (32, 40), (64, 30)]  # overlap 8, total width 94
    H = 6
    preds = {}
    for i, (x0, w) in enumerate(specs):
        preds[x0] = np.full((H, w), float(i), np.float32)
    full = stitch(preds, specs, overlap=8, total_w=94)
    assert full.shape == (6, 94)
    # seams at x0+overlap/2 of each junction: 32+4=36, 64+4=68
    assert (full[:, :36] == 0).all()
    assert (full[:, 36:68] == 1).all()
    assert (full[:, 68:] == 2).all()
    assert np.isfinite(full).all()


def test_stitch_refuses_missing_chunk():
    specs = [(0, 40), (32, 40)]
    with pytest.raises(ValueError, match="missing"):
        stitch({0: np.zeros((4, 40), np.float32)}, specs, overlap=8, total_w=72)


def test_stitch_refuses_wrong_chunk_shape():
    specs = [(0, 40), (32, 40)]
    preds = {0: np.zeros((4, 40), np.float32), 32: np.zeros((4, 39), np.float32)}
    with pytest.raises(ValueError, match="shape"):
        stitch(preds, specs, overlap=8, total_w=72)
