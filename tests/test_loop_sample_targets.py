"""Historical loop comparisons must check raw targets before selecting patches."""

from types import SimpleNamespace

import numpy as np
import pytest
import torch
from conftest import restore_cuda_env

from scripts import (
    detector_on_full_v2_sample as full,
    loop_candidate_spread as spread,
    loop_model_depth_offset as depth,
)
from scripts.detector_on_loop_sample import card

restore_cuda_env()


@pytest.fixture
def sample(monkeypatch):
    targets = torch.tensor(
        [[[1.0, 0.0], [0.0, 0.0]], [[0.5, 0.5], [0.0, 0.0]], [[0.0, 0.0], [0.0, 0.0]]],
        dtype=torch.float64,
    )
    logits = torch.tensor([[[2.0, -2.0], [-2.0, -2.0]]]).repeat(3, 1, 1)
    items = [
        (x.expand(1, spread.DEPTH_MARGIN + 1, 2, 2), t, torch.zeros_like(t))
        for x, t in zip(logits, targets, strict=True)
    ]
    settings = {"num_layers": 1, "patch_size": 2, "use_ridges": False}
    model = torch.nn.Flatten(1, 2)
    for module in (spread, full):
        monkeypatch.setattr(
            module, "load_tool_checkpoint", lambda *_: (model, settings, {})
        )
    monkeypatch.setattr(spread, "patches", lambda *_: (items, 1))
    return targets, logits.unsqueeze(1).sigmoid(), items


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.1, 1.0 + 1e-9])
@pytest.mark.parametrize("path", ["depth", "spread"])
def test_corrupt_patch_cannot_be_hidden_by_threshold_or_ink_filter(sample, bad, path):
    targets, probs, _ = sample
    targets[2, 0, 1] = bad
    with pytest.raises(ValueError, match="targets must be finite"):
        if path == "depth":
            depth.cards(probs, targets.unsqueeze(1))
        else:
            spread.score("candidate.pt", {})


def test_same_size_misaligned_targets_are_refused(sample):
    targets, probs, items = sample
    with pytest.raises(ValueError, match="aligned"):
        depth.cards(probs, targets.reshape(3, 1, 1, 4))
    items[:] = [(x, t.reshape(1, 4), fiber) for x, t, fiber in items]
    with pytest.raises(ValueError, match="aligned"):
        spread.score("candidate.pt", {})


def test_full_sample_checks_its_second_read_before_selecting_ink(
    sample, monkeypatch, tmp_path
):
    targets, _, items = sample
    targets[0, 0, 1] = float("nan")
    config = SimpleNamespace(num_layers=1)
    monkeypatch.setattr(full.ExperimentConfig, "load", lambda *_: config)
    monkeypatch.setattr(full, "loop_incumbent", lambda _: (items, [], None, {}, {}))
    monkeypatch.setattr(full, "validation_indices", range)
    monkeypatch.setattr(
        full, "patch_origin", lambda *_: pytest.fail("unchecked target")
    )
    with pytest.raises(ValueError, match="targets must be finite"):
        full.main(tmp_path / "out.json", "detector.ckpt")


def test_valid_cards_keep_raw_sum_gate_and_strict_pixel_threshold(sample):
    targets, probs, _ = sample
    # Two half-valued pixels qualify a patch but neither counts as a positive.
    labels = (targets.numpy() > 0.5).astype(np.uint8)
    ink = card(probs[:2].numpy().ravel(), labels[:2].ravel())
    all_patches = card(probs.numpy().ravel(), labels.ravel())
    assert ink != all_patches
    assert depth.cards(probs, targets) == (
        {"all": all_patches, "ink": ink},
        2,
    )
    assert spread.score("candidate.pt", {}) == ({"A": ink, "C": all_patches}, {}, 2)
