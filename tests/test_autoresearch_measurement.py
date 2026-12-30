"""What a loop cycle measures and what a promotion compares.

Before 2026-10-12: training read the patch catalogue in raster order from index 0,
so every cycle fine-tuned on the same strip at the top of the fragment; the
validation that decides promotion read the first 100 *batches*, so its patches
depended on batch_size; the step-based LR schedule assumed 0.2 s/step and ended
every production cycle inside warmup; and an unreadable best_model.pt let any
candidate replace it. See docs/DESIGN_ARCHITECTURE_REVIEW_2026-10-12_AUTORESEARCH_LOOP.md.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import pickle
import signal
import subprocess
import sys
import threading
import time
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "training"))

import train  # noqa: E402

from scripts.training import promotion  # noqa: E402
from scripts.training.config import ExperimentConfig  # noqa: E402


class Catalogue(torch.utils.data.Dataset):
    """Patch i is ink-free when i % 3 == 0; ``fail`` lists unreadable patches."""

    def __init__(self, size, fail=()):
        self.size, self.fail, self.reads = size, set(fail), []

    def __len__(self):
        return self.size

    def __getitem__(self, i):
        self.reads.append(i)
        if i in self.fail:
            raise RuntimeError(f"failed to read labeled patch {i}")
        x = torch.full((1, 12, 4, 4), float(i % 7) / 7)
        label = torch.zeros(4, 4) if i % 3 == 0 else (x[0, 0] > 0.4).float()
        label[0, 0] = 0.0 if i % 3 == 0 else 1.0
        return x, label, torch.zeros(1, 1, 4, 4)


class MeanInk(torch.nn.Module):
    def forward(self, x):
        return (x[:, :1].mean(2) - 0.4) * 8, None


def test_validation_scores_only_full_depth_windows_at_the_protocol_offset():
    target = torch.ones(4, 4)
    fiber = torch.zeros(1, 1, 4, 4)
    reads = [
        (torch.full((1, 11, 4, 4), 29.0), target, fiber),
        (torch.arange(12.0)[None, :, None, None].expand(1, 12, 4, 4), target, fiber),
    ]
    seen = []

    def probabilities(model, batch):
        seen.append(batch.clone())
        return torch.zeros(1, 1, 4, 4)

    _, _, diag = train.collect_validation_predictions(
        MeanInk(),
        reads,
        8,
        torch.device("cpu"),
        batch_size=1,
        probabilities=probabilities,
    )
    assert diag["batch_errors"] == 1
    assert diag["scored_patches"] == 1 and not diag["complete"]
    assert len(seen) == 1
    torch.testing.assert_close(seen[0][0, 0, :, 0, 0], torch.arange(4.0, 12.0))


def test_validation_rejects_an_invalid_model_depth_before_scoring():
    with pytest.raises(ValueError, match="num_layers must be a positive integer"):
        train.collect_validation_predictions(
            MeanInk(), Catalogue(4), -8, torch.device("cpu")
        )


@pytest.mark.parametrize("batch_size", [0, -1, True, 1.5])
def test_validation_refuses_an_invalid_batch_size_before_reading(batch_size):
    data = Catalogue(4)
    with pytest.raises(
        ValueError, match="validation batch size must be a positive integer"
    ):
        train.collect_validation_predictions(
            MeanInk(), data, 8, torch.device("cpu"), batch_size=batch_size
        )
    assert data.reads == []


# --- validation sample --------------------------------------------------------


def test_validation_sample_is_fixed_and_spread_over_the_catalogue():
    first = promotion.validation_indices(6466)
    assert np.array_equal(first, promotion.validation_indices(6466))
    assert len(first) == promotion.VALIDATION_SAMPLE_PATCHES == len(set(first))
    # v1 used the first 400 entries (raster order: the top of the fragment).
    assert first.max() > 0.9 * 6466 and first.min() < 0.1 * 6466
    assert np.array_equal(promotion.validation_indices(17), np.arange(17))
    with pytest.raises(ValueError, match="empty"):
        promotion.validation_indices(0)


def test_batch_size_does_not_change_what_validation_scores():
    results = []
    for batch_size in (1, 4, 8, 16, 24):
        data = Catalogue(1000)
        probs, targets, diag = train.collect_validation_predictions(
            MeanInk(), data, 8, torch.device("cpu"), batch_size=batch_size
        )
        metrics = train.pooled_segmentation_metrics(probs, targets)
        results.append((sorted(data.reads), diag["usable_patches"], metrics["val_f1"]))
        assert diag["complete"] and diag["requested_patches"] == 400
        # Ink-free patches are counted one by one, not with their batch.
        assert diag["usable_patches"] + diag["empty_target_patches"] == 400
    assert all(result == results[0] for result in results)


def _collect(data, protocol=promotion.VALIDATION_PROTOCOL):
    return train.collect_validation_predictions(
        MeanInk(), data, 8, torch.device("cpu"), batch_size=4, protocol=protocol
    )


def test_the_protocol_scores_every_patch_of_the_draw():
    # Finding 88: on its ink-containing patches alone, F1 could not tell the
    # project's detector from calling every pixel ink.
    probs, targets, diag = _collect(Catalogue(1000))
    ink = sum(float(t.sum()) >= 1.0 for t in targets)
    assert len(probs) == len(targets) == diag["scored_patches"] == 400
    assert diag["usable_patches"] == ink
    assert diag["empty_target_patches"] == 400 - ink > 0


def test_protocol_v2_scored_only_the_ink_containing_patches():
    v2 = promotion.validation_protocol(None, base=promotion.INK_ONLY_PROTOCOL)
    assert v2 == "seeded-sample-400-v2"
    probs, targets, diag = _collect(Catalogue(1000), protocol=v2)
    assert len(probs) == diag["usable_patches"] == diag["scored_patches"]
    assert diag["usable_patches"] + diag["empty_target_patches"] == 400
    assert all(float(t.sum()) >= 1.0 for t in targets)
    kept, kept_targets = train.ink_containing(*_collect(Catalogue(1000))[:2])
    assert all(torch.equal(a, b) for a, b in zip(kept, probs, strict=True))
    assert all(torch.equal(a, b) for a, b in zip(kept_targets, targets, strict=True))


def test_a_sample_under_an_unknown_protocol_is_refused():
    with pytest.raises(ValueError, match="unknown validation protocol"):
        _collect(Catalogue(1000), protocol="seeded-sample-400-v9")


def test_a_failed_read_makes_the_sample_incomplete():
    sample = promotion.validation_indices(1000)
    data = Catalogue(1000, fail={int(sample[5])})
    _, _, diag = train.collect_validation_predictions(
        MeanInk(), data, 8, torch.device("cpu"), batch_size=4
    )
    assert diag["batch_errors"] == 1 and not diag["complete"]


@pytest.mark.parametrize("magnitude", [12.0, float("inf")])
def test_only_finite_validation_logits_can_support_promotion(tmp_path, magnitude):
    data = Catalogue(4)
    labels = torch.stack([data[i][1] for i in range(len(data))]).unsqueeze(1)

    class PerfectInk(torch.nn.Module):
        def forward(self, x):
            return torch.where(labels > 0.5, magnitude, -magnitude), None

    probs, targets, diag = train.collect_validation_predictions(
        PerfectInk(), data, 8, torch.device("cpu"), batch_size=4
    )
    metrics = train.pooled_segmentation_metrics(probs, targets)
    promote, _, reason = _decide(
        tmp_path / "absent.pt",
        val_f1=metrics.get("val_f1", float("nan")),
        lift=metrics.get("ap_prevalence_lift", float("nan")),
        complete=diag["complete"],
    )
    if np.isfinite(magnitude):
        assert promote and diag["complete"] and metrics["val_f1"] == 1.0
    else:
        assert not promote, (diag, metrics)
        assert reason and "incomplete" in reason
        assert diag["batch_errors"] == 1 and not probs and not targets


@pytest.mark.parametrize(
    "predictions",
    [
        torch.zeros(3, 1, 4, 4),
        torch.zeros(4, 1, 2, 8),
        torch.zeros(4, 1, 4, 4, dtype=torch.int32),
        torch.full((4, 1, 4, 4), 1.01),
        torch.full((4, 1, 4, 4), float("nan")),
    ],
)
def test_validation_refuses_malformed_callback_probabilities(predictions):
    probs, targets, diag = train.collect_validation_predictions(
        MeanInk(),
        Catalogue(4),
        8,
        torch.device("cpu"),
        batch_size=4,
        probabilities=lambda *args: predictions,
    )
    assert diag["batch_errors"] == 1 and not diag["complete"]
    assert not probs and not targets


@pytest.mark.parametrize("target", [torch.ones(2, 8), torch.full((4, 4), -1.0)])
def test_validation_refuses_malformed_targets(target):
    sample = (torch.zeros(1, 12, 4, 4), target, torch.zeros(1, 1, 4, 4))
    probs, targets, diag = _collect([sample])
    assert diag["batch_errors"] == 1 and not diag["complete"]
    assert not probs and not targets


@pytest.mark.parametrize(
    "magnitude,sample_size,auc,diagnostic",
    [
        (12.0, 1, "1.0000", None),
        (float("inf"), 1, "nan", "ink logits"),
        (12.0, -1, "nan", "eval_sample_patches must be a positive integer"),
    ],
)
def test_periodic_auc_checks_predictions_and_sample_size(
    tmp_path, capsys, magnitude, sample_size, auc, diagnostic
):
    class SignedInk(torch.nn.Module):
        def forward(self, x):
            return torch.where(x[:, :, 0] > 0.5, magnitude, -magnitude)

    target = torch.eye(4)
    ct = target.expand(1, 12, 4, 4)
    config = ExperimentConfig(
        num_layers=8,
        checkpoint_out=str(tmp_path / "model.pt"),
        eval_sample_patches=sample_size,
    )
    model = SignedInk()
    dataset = [(ct, target, torch.zeros(1, 1, 4, 4))] * 2
    train.periodic_pixel_auc_eval(model, dataset, config, "cpu", 3, 1.5)
    rows = (tmp_path / "model.pt.curve.csv").read_text().splitlines()
    assert rows[-1] == f"3,1.5,{auc}"
    if diagnostic:
        assert diagnostic in capsys.readouterr().out
    assert model.training and (tmp_path / "model.pt.step3.pt").is_file()


def _fragment(root, labels=b"ink"):
    frag = root / "frag"
    (frag / "surface_volume.zarr").mkdir(parents=True)
    (frag / "inklabels.png").write_bytes(labels)
    (frag / "mask.png").write_bytes(b"mask")
    return frag


def test_the_inputs_fingerprint_names_what_the_sample_is_drawn_from(
    tmp_path, monkeypatch
):
    """The protocol string names the draw; the fingerprint catches what it does
    not: another label file, mask, catalogue or fragment."""
    frag = _fragment(tmp_path)
    monkeypatch.chdir(tmp_path)
    uri = "frag/surface_volume.zarr"
    fingerprint = promotion.validation_inputs_fingerprint
    base = fingerprint(uri)
    assert len(base) == 64
    assert fingerprint(str(tmp_path / uri)) == base  # named, not resolved
    assert fingerprint(uri + "/") == base
    (frag / "notes.txt").write_text("unrelated")
    assert fingerprint(uri) == base
    assert fingerprint(uri, [1, 27]) != base
    (frag / "inklabels.png").write_bytes(b"ink, relabeled")
    relabeled = fingerprint(uri)
    assert relabeled != base
    # A hand-placed refined label beside inklabels.png: validation prefers it.
    # (refine_labels_villa.py --in-place wrote one until #312.)
    (frag / "inklabels_refined.png").write_bytes(b"ink, relabeled")
    assert promotion.validation_label_path(uri).endswith("inklabels_refined.png")
    assert fingerprint(uri) not in (base, relabeled)
    refined = fingerprint(uri)
    (frag / "patches.json").write_text("{}")
    assert fingerprint(uri) != refined
    (frag / "patches.json").unlink()
    (frag / "mask.png").write_bytes(b"other mask")
    assert fingerprint(uri) != refined


def test_a_volume_rebuilt_in_place_changes_the_fingerprint(tmp_path, monkeypatch):
    frag = _fragment(tmp_path)
    monkeypatch.chdir(tmp_path)
    (frag / "surface_volume.zarr" / "0").mkdir()
    (frag / "surface_volume.zarr" / "0" / ".zarray").write_text('{"shape": [33]}')
    base = promotion.validation_inputs_fingerprint("frag/surface_volume.zarr")
    (frag / "surface_volume.zarr" / "0" / ".zarray").write_text('{"shape": [65]}')
    assert promotion.validation_inputs_fingerprint("frag/surface_volume.zarr") != base


@pytest.mark.parametrize("filename", ["inklabels.png", "mask.png"])
def test_validation_fingerprint_refuses_an_oversized_image(
    tmp_path, monkeypatch, filename
):
    frag = _fragment(tmp_path)
    (frag / filename).write_bytes(b"123456789")
    monkeypatch.setattr(promotion, "MAX_VALIDATION_IMAGE_BYTES", 8, raising=False)
    with pytest.raises(ValueError, match="input exceeds 8 bytes") as error:
        promotion.validation_inputs_fingerprint(str(frag / "surface_volume.zarr"))
    assert filename in str(error.value)


def test_inputs_changed_while_the_dataset_reads_them_are_refused(tmp_path, monkeypatch):
    frag = _fragment(tmp_path)
    monkeypatch.chdir(tmp_path)

    def dataset(*args, **kwargs):
        (frag / "inklabels_refined.png").write_bytes(b"written meanwhile")
        return Catalogue(10)

    monkeypatch.setattr(train, "VesuviusLabeledDataset", dataset)
    config = ExperimentConfig(val_uri="frag/surface_volume.zarr")
    with pytest.raises(RuntimeError, match="changed while they were read"):
        train.build_validation_dataset(config)


def test_validation_rejects_a_catalog_rewrite_reverted_after_parsing(
    tmp_path, monkeypatch
):
    import zarr
    from PIL import Image

    from vesuvius_autoresearch.core import vesuvius_loader

    frag = _fragment(tmp_path)
    uri = str(frag / "surface_volume.zarr")
    zarr.open(uri, mode="w", shape=(32, 32, 32), chunks=(8, 16, 16), dtype="u1")[:] = 17
    Image.fromarray(np.full((32, 32), 255, dtype=np.uint8)).save(frag / "inklabels.png")
    Image.fromarray(np.full((32, 32), 255, dtype=np.uint8)).save(frag / "mask.png")
    catalog = frag / "patches.json"
    raw = b'{"patches":[{"y":0,"x":0}]}'
    catalog.write_bytes(raw)
    config = ExperimentConfig(val_uri=uri, num_layers=16, patch_size=16)

    original_fingerprint = promotion.validation_inputs_fingerprint(uri)
    stable = train.build_validation_dataset(config)
    assert stable.validation_inputs == original_fingerprint
    assert stable.valid_coords.tolist() == [[0, 0]]
    read_catalog = vesuvius_loader.read_patch_catalog

    def read_replacement(path, *args):
        catalog.write_bytes(b'{"patches":[{"y":16,"x":0}]}')
        try:
            coords, digest = read_catalog(path, *args)
            assert coords == [(16, 0)]
            return coords, digest
        finally:
            catalog.write_bytes(raw)

    monkeypatch.setattr(vesuvius_loader, "read_patch_catalog", read_replacement)
    with pytest.raises(RuntimeError, match="patch catalog changed"):
        train.build_validation_dataset(config)
    assert promotion.validation_inputs_fingerprint(uri) == original_fingerprint


@pytest.mark.parametrize("filename", ["inklabels.png", "mask.png"])
def test_validation_rejects_an_image_rewrite_reverted_after_decoding(
    tmp_path, monkeypatch, filename
):
    import zarr
    from PIL import Image

    frag = _fragment(tmp_path)
    uri = str(frag / "surface_volume.zarr")
    zarr.open(uri, mode="w", shape=(32, 32, 32), chunks=(8, 16, 16), dtype="u1")[:] = 17
    original = np.full((32, 32), 255, dtype=np.uint8)
    Image.fromarray(original).save(frag / "inklabels.png")
    Image.fromarray(original).save(frag / "mask.png")
    path = frag / filename
    original_bytes = path.read_bytes()
    config = ExperimentConfig(
        val_uri=uri, num_layers=16, patch_size=16, cache_dir=str(tmp_path / "cache")
    )

    baseline = promotion.validation_inputs_fingerprint(uri)
    stable = train.build_validation_dataset(config)
    assert stable.validation_inputs == baseline
    assert np.all(stable.labels == 1)
    assert np.all(stable.mask == 1)

    build_dataset = train.VesuviusLabeledDataset

    def changed_dataset(*args, **kwargs):
        replacement = original.copy()
        replacement[:16] = 0
        Image.fromarray(replacement).save(path)
        try:
            dataset = build_dataset(*args, **kwargs)
            decoded = dataset.labels if filename == "inklabels.png" else dataset.mask
            np.testing.assert_array_equal(decoded, replacement / 255)
            return dataset
        finally:
            path.write_bytes(original_bytes)

    monkeypatch.setattr(train, "VesuviusLabeledDataset", changed_dataset)
    with pytest.raises(
        RuntimeError, match=f"validation .* changed while read: .*{filename}"
    ):
        train.build_validation_dataset(config)
    assert promotion.validation_inputs_fingerprint(uri) == baseline


def test_validation_decodes_the_bytes_that_passed_its_image_check(
    tmp_path, monkeypatch
):
    import io

    import zarr
    from PIL import Image

    from vesuvius_autoresearch.core import vesuvius_loader

    frag = _fragment(tmp_path)
    uri = str(frag / "surface_volume.zarr")
    zarr.open(uri, mode="w", shape=(32, 32, 32), chunks=(8, 16, 16), dtype="u1")[:] = 17
    path = frag / "inklabels.png"
    Image.fromarray(np.full((32, 32), 255, dtype=np.uint8)).save(path)
    (frag / "mask.png").unlink()
    (frag / "patches.json").write_text('{"patches":[{"y":0,"x":0}]}')
    original = path.read_bytes()
    config = ExperimentConfig(val_uri=uri, num_layers=16, patch_size=16)
    expected_fingerprint = promotion.validation_inputs_fingerprint(uri)
    capture_bytes = vesuvius_loader.capture_bytes
    pillow_open = Image.open

    def replace_after_capture(source, limit):
        captured = capture_bytes(source, limit)
        Image.fromarray(np.zeros((32, 32), dtype=np.uint8)).save(path)
        return captured

    def open_image(source, *args, **kwargs):
        assert path.read_bytes() != original
        assert isinstance(source, io.BytesIO)
        path.write_bytes(original)
        return pillow_open(source, *args, **kwargs)

    monkeypatch.setattr(vesuvius_loader, "capture_bytes", replace_after_capture)
    monkeypatch.setattr(vesuvius_loader.Image, "open", open_image)
    data = train.build_validation_dataset(config)
    assert data.validation_inputs == expected_fingerprint
    assert np.all(data.labels == 1)
    assert data.mask is None


def test_training_stops_before_its_budget_on_other_inputs(tmp_path):
    diag = {"protocol": promotion.VALIDATION_PROTOCOL, "inputs_sha256": "a" * 64}
    path = _checkpoint(tmp_path / "best_model.pt", validation_diag=diag)
    data = Catalogue(10)
    data.validation_inputs = "a" * 64
    train.check_validation_inputs(data, promotion.VALIDATION_PROTOCOL, str(path))
    data.validation_inputs = "b" * 64
    with pytest.raises(RuntimeError, match="re-score"):
        train.check_validation_inputs(data, promotion.VALIDATION_PROTOCOL, str(path))
    # Nothing to compare: no incumbent, or one scored before fingerprints.
    train.check_validation_inputs(data, promotion.VALIDATION_PROTOCOL, "absent.pt")
    older = _checkpoint(tmp_path / "older.pt")
    train.check_validation_inputs(data, promotion.VALIDATION_PROTOCOL, str(older))


def test_every_score_records_the_inputs_it_was_drawn_from(tmp_path, monkeypatch):
    frag = _fragment(tmp_path)
    monkeypatch.chdir(tmp_path)
    built = {}

    def dataset(uri, labels, mask, *args, **kwargs):
        built.update(labels=labels, mask=mask)
        return Catalogue(1000)

    monkeypatch.setattr(train, "VesuviusLabeledDataset", dataset)
    (frag / "inklabels_refined.png").write_bytes(b"refined")
    config = ExperimentConfig(
        val_uri="frag/surface_volume.zarr", num_layers=16, depth_band=[1, 27]
    )
    data = train.build_validation_dataset(config)
    assert built["labels"].endswith("inklabels_refined.png")
    expected = promotion.validation_inputs_fingerprint(config.val_uri, [1, 27])
    assert data.validation_inputs == expected
    _, _, diag = train.collect_validation_predictions(
        MeanInk(), data, 8, torch.device("cpu")
    )
    assert diag["inputs_sha256"] == expected


# --- training sample ----------------------------------------------------------


def _indices(loader, steps):
    seen = []
    for batch in itertools.islice(loader, steps):
        seen.extend(int(i) for i in batch)
    return seen


def test_a_cycle_trains_on_patches_from_the_whole_catalogue():
    """7,345 is the production catalogue; ~250 day-shift steps at batch 4."""
    catalogue = list(range(7345))
    seen = _indices(train.shuffled_loader(catalogue, 4, seed=11), 250)
    assert len(set(seen)) == 1000
    assert max(seen) > 0.9 * 7345 and min(seen) < 0.1 * 7345  # was 0..999
    other = _indices(train.shuffled_loader(catalogue, 4, seed=12), 250)
    assert len(set(seen) & set(other)) < 300  # successive cycles differ
    assert seen == _indices(train.shuffled_loader(catalogue, 4, seed=11), 250)


def test_each_pass_over_the_catalogue_is_a_fresh_permutation():
    loader = train.shuffled_loader(list(range(50)), 5, seed=3)
    first, second = _indices(loader, 10), _indices(loader, 10)
    assert sorted(first) == sorted(second) == list(range(50))
    assert first != second


# --- learning-rate schedule ---------------------------------------------------


def test_lr_schedule_follows_the_time_budget_not_a_step_estimate():
    factor = train.budget_lr_factor
    assert factor(0.0) == 0.0
    assert factor(train.WARMUP_FRACTION / 2) == pytest.approx(0.5)
    assert factor(train.WARMUP_FRACTION) == pytest.approx(1.0)
    assert factor((1 + train.WARMUP_FRACTION) / 2) == pytest.approx(0.5)
    assert factor(1.0) == pytest.approx(0.0, abs=1e-12)
    assert factor(1.7) == pytest.approx(0.0, abs=1e-12)
    # A 900 s cycle at 3.6 s/step (~250 steps) now peaks and anneals; the old
    # step schedule ended at 250/562 of warmup.
    peaks = [factor(step * 3.6 / 900) for step in range(250)]
    assert max(peaks) > 0.99 and peaks[-1] < 0.01


# --- incumbent and promotion --------------------------------------------------


def _checkpoint(path, **fields):
    payload = {
        "model_state_dict": {"w": torch.zeros(300, 300)},
        "val_f1": 0.47,
        "val_protocol": promotion.VALIDATION_PROTOCOL,
    }
    payload.update(fields)
    torch.save(payload, path)
    return path


def _decide(path, val_f1=0.6, lift=1.5, submittable=True, complete=True, inputs=None):
    return train.promotion_decision(
        val_f1,
        lift,
        submittable=submittable,
        enforce_prize_gates=True,
        validation_complete=complete,
        protocol=promotion.VALIDATION_PROTOCOL,
        incumbent_path=str(path),
        inputs=inputs,
    )


def test_an_incumbent_scored_on_other_inputs_blocks_promotion(tmp_path):
    diag = {"protocol": promotion.VALIDATION_PROTOCOL, "inputs_sha256": "a" * 64}
    path = _checkpoint(tmp_path / "best_model.pt", validation_diag=diag)
    assert _decide(path, inputs="a" * 64) == (True, 0.47, None)
    promote, incumbent, reason = _decide(path, inputs="b" * 64)
    assert not promote and incumbent == 0.47
    assert "differ" in reason and "reevaluate_best_model.py" in reason
    promote, _, reason = _decide(path, inputs=None)
    assert not promote and "no validation-input fingerprint" in reason
    # Before fingerprints, the incumbent is compared on its protocol alone.
    older = _checkpoint(tmp_path / "older.pt")
    assert _decide(older, inputs="b" * 64) == (True, 0.47, None)
    # A fingerprint stored with another protocol's diagnostic does not describe
    # this score: refused, not ignored.
    stale = _checkpoint(
        tmp_path / "stale.pt", validation_diag={**diag, "protocol": "older"}
    )
    promote, _, reason = _decide(stale, inputs="a" * 64)
    assert not promote and "do not belong" in reason
    assert promotion.read_incumbent(str(path), promotion.VALIDATION_PROTOCOL) == (
        0.47,
        "a" * 64,
    )


def test_a_truncated_incumbent_blocks_promotion_instead_of_being_replaced(tmp_path):
    path = _checkpoint(tmp_path / "best_model.pt")
    path.write_bytes(path.read_bytes()[:50_000])
    promote, incumbent, reason = _decide(path, val_f1=0.20)
    assert not promote and np.isnan(incumbent)
    assert "cannot be read" in reason


def test_an_incumbent_that_is_not_a_checkpoint_blocks_promotion(tmp_path):
    """torch loads it, but it holds no val_f1 to compare: refused, not taken as
    no incumbent."""
    path = tmp_path / "best_model.pt"
    torch.save(torch.zeros(3), path)  # a bare tensor, not a checkpoint
    promote, incumbent, reason = _decide(path, val_f1=0.20)
    assert not promote and np.isnan(incumbent)
    assert "is not a checkpoint dictionary" in reason


@pytest.mark.parametrize(
    "fields,message",
    [
        ({"val_protocol": None}, "v1 (unrecorded)"),
        ({"val_protocol": "older"}, "older"),
        ({"val_f1": float("nan")}, "no finite val_f1"),
        ({"val_f1": None}, "no finite val_f1"),
        ({"val_f1": True}, "no finite val_f1"),  # a bool is not a score of 1.0
    ],
)
def test_an_incomparable_incumbent_blocks_promotion(tmp_path, fields, message):
    path = _checkpoint(tmp_path / "best_model.pt", **fields)
    promote, _, reason = _decide(path)
    assert not promote
    assert message in reason and "reevaluate_best_model.py" in reason


def test_promotion_compares_like_with_like(tmp_path):
    path = _checkpoint(tmp_path / "best_model.pt")
    assert _decide(path, val_f1=0.47 + 2 * train.F1_NOISE_TOLERANCE) == (
        True,
        0.47,
        None,
    )
    assert _decide(path, val_f1=0.48) == (False, 0.47, None)
    assert _decide(path, submittable=False) == (False, 0.47, None)
    promote, _, reason = _decide(path, complete=False)
    assert not promote and "incomplete" in reason
    assert _decide(tmp_path / "absent.pt", val_f1=0.2)[:2] == (True, float("-inf"))


def test_an_interrupted_save_leaves_the_previous_checkpoint(tmp_path, monkeypatch):
    path = _checkpoint(tmp_path / "best_model.pt")
    before = path.read_bytes()
    real_save = torch.save

    def dies_midway(payload, handle):
        real_save({"partial": True}, handle)
        raise KeyboardInterrupt("SIGTERM during save")

    monkeypatch.setattr(torch, "save", dies_midway)
    with pytest.raises(KeyboardInterrupt):
        promotion.save_checkpoint_atomic({"val_f1": 0.9}, str(path))
    assert path.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["best_model.pt"]
    monkeypatch.setattr(torch, "save", real_save)
    promotion.save_checkpoint_atomic({"val_f1": 0.9}, str(path))
    assert torch.load(path)["val_f1"] == 0.9


def test_a_saved_checkpoint_keeps_normal_file_permissions(tmp_path):
    """The temporary file mkstemp creates is 0600, and it was renamed as it was:
    every promoted best_model.pt and last_model.pt was readable by its owner
    alone. A replaced file keeps its mode; a new one gets the umask's."""
    import stat

    path = _checkpoint(tmp_path / "best_model.pt")
    os.chmod(path, 0o640)
    promotion.save_checkpoint_atomic({"val_f1": 0.9}, str(path))
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o640

    umask = os.umask(0o022)
    try:
        fresh = tmp_path / "last_model.pt"
        promotion.save_checkpoint_atomic({"val_f1": 0.9}, str(fresh))
        assert stat.S_IMODE(os.stat(fresh).st_mode) == 0o644
    finally:
        os.umask(umask)


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("a" * 252 + ".pt", id="ascii-limit"),
        pytest.param("é" * 126 + ".pt", id="multibyte-limit"),
    ],
)
def test_experiment_saves_checkpoints_with_long_basenames(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    destination = Path("experiments") / name
    checkpoint_out = str(destination)

    for score in (0.5, 0.6):
        written = train.save_cycle_checkpoints({"val_f1": score}, checkpoint_out, True)
        assert written == [checkpoint_out]
        assert torch.load(destination, weights_only=True) == {"val_f1": score}
        assert list(destination.parent.iterdir()) == [destination]
    assert list(tmp_path.iterdir()) == [tmp_path / "experiments"]


@pytest.mark.parametrize(
    "checkpoint_out, promoted, written",
    [
        (None, False, ["last_model.pt"]),
        (None, True, ["last_model.pt", "best_model.pt"]),
        ("experiments/run.pt", True, ["experiments/run.pt"]),
    ],
)
def test_every_cycle_saves_its_candidate_and_a_promotion_the_incumbent(
    tmp_path, monkeypatch, checkpoint_out, promoted, written
):
    """last_model.pt is the cycle's candidate (scripts/snapshot_loop_candidates.sh
    copies it); a promoted cycle used to write only best_model.pt, so promoted
    candidates were missing from the snapshots. best_model.pt is written last,
    so a run stopped between the two leaves the incumbent the loop records."""
    monkeypatch.chdir(tmp_path)
    saved = []
    monkeypatch.setattr(
        train,
        "save_checkpoint_atomic",
        lambda record, path, **kwargs: saved.append((path, record)),
    )
    record = {"val_f1": 0.5}
    assert train.save_cycle_checkpoints(record, checkpoint_out, promoted) == written
    assert saved == [(path, record) for path in written]
    if checkpoint_out:
        assert (tmp_path / "experiments").is_dir()


def test_train_saves_one_record_through_save_cycle_checkpoints():
    """The three hand-copied payloads had drifted apart (last_model.pt lacked
    avg_mean_ap, checkpoint_out prize_gate_failures). train() now builds one
    record and saves it only through save_cycle_checkpoints."""
    import ast
    import inspect
    import textwrap

    tree = ast.parse(textwrap.dedent(inspect.getsource(train.train)))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    names = [getattr(c.func, "id", None) for c in calls]
    assert names.count("save_checkpoint_atomic") == 0
    (save,) = [
        c for c in calls if getattr(c.func, "id", None) == "save_cycle_checkpoints"
    ]
    assert [ast.unparse(a) for a in save.args] == [
        "checkpoint",
        "ckpt_out",
        "is_improvement",
    ]
    (record,) = [
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Assign)
        and [ast.unparse(t) for t in n.targets] == ["checkpoint"]
        and isinstance(n.value, ast.Dict)
    ]
    keys = {k.value for k in record.keys}
    assert {"model_state_dict", "avg_mean_ap", "prize_gate_failures", "config"} <= keys


# --- loop ---------------------------------------------------------------------


def _drive_loop(
    tmp_path,
    monkeypatch,
    cycles,
    result=None,
    commands=None,
    on_cycle=None,
    run=None,
    preflight_returncode=0,
    commit=lambda message: True,
    signals=None,
    preflight=None,
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(loop, "__file__", str(tmp_path / "run_autoresearch_loop.py"))
    monkeypatch.setattr(
        loop.signal,
        "signal",
        (lambda sig, handler: signals.append(sig))
        if signals is not None
        else (lambda *args: None),
    )
    monkeypatch.setattr(loop.time, "sleep", lambda *args: None)
    hours = iter([12] * (cycles + 1) + [20])
    monkeypatch.setattr(
        loop.time, "localtime", lambda: SimpleNamespace(tm_hour=next(hours))
    )
    monkeypatch.setattr(
        loop,
        "tweak_templates",
        [{"family": "lr", "attr": "lr", "vals": [1e-3, 5e-4, 1e-4, 5e-5]}],
    )
    monkeypatch.setattr(loop, "commit_promotion", commit)
    launched = []

    class FakeSupervisor:
        def run(self, command, **kwargs):
            if commands is not None:
                commands.append(list(command))
            # The preflight and the every-5th-cycle benchmark are not training runs.
            if "--smoke" in command:
                if preflight is not None:
                    return preflight(command, kwargs)
                if preflight_returncode:
                    kwargs["stdout"].write("PREFLIGHT FAILED: model build error\n")
                return subprocess.CompletedProcess(command, preflight_returncode)
            if "scripts/inference/predict.py" in command:
                return subprocess.CompletedProcess(command, 0)
            launched.append(json.loads((tmp_path / "config_temp.json").read_text()))
            if on_cycle is not None:
                on_cycle(len(launched))
            if run is not None:
                return run(command, kwargs["stdout"])
            if result is None:
                return subprocess.CompletedProcess(command, 1)
            cycle_id = command[command.index("--cycle_id") + 1]
            (tmp_path / "run_result.json").write_text(
                json.dumps({**result, "cycle_id": cycle_id})
            )
            return subprocess.CompletedProcess(command, 0)

        def stop(self):
            pass

    monkeypatch.setattr(loop, "supervisor", FakeSupervisor())
    loop.main()
    return launched


def test_every_cycle_is_a_tweak_of_the_promoted_config(tmp_path, monkeypatch):
    """Cycle 10 used to inject a timesformer/patch-256 config that the VRAM gate
    always skipped and that, had it run, could have been promoted."""
    ExperimentConfig(architecture="resenc_unet", lr=2e-3).save(tmp_path / "config.json")
    launched = _drive_loop(tmp_path, monkeypatch, cycles=10)
    assert len(launched) == 10
    assert {c["architecture"] for c in launched} == {"resenc_unet"}
    assert {c["patch_size"] for c in launched} == {64}
    assert not any(c["pinned"] for c in launched)


def test_loop_will_not_start_over_an_incomparable_incumbent(
    tmp_path, monkeypatch, capsys
):
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt", val_protocol=None)
    launched = _drive_loop(tmp_path, monkeypatch, cycles=1)
    assert launched == []
    assert "Not starting" in capsys.readouterr().out
    assert not (tmp_path / "sprint_logs").exists()


def _fingerprinted_incumbent(tmp_path):
    frag = _fragment(tmp_path)
    uri = str(frag / "surface_volume.zarr")
    ExperimentConfig(val_uri=uri).save(tmp_path / "config.json")
    diag = {
        "protocol": promotion.VALIDATION_PROTOCOL,
        "inputs_sha256": promotion.validation_inputs_fingerprint(uri),
    }
    _checkpoint(tmp_path / "best_model.pt", validation_diag=diag)
    return frag


def test_the_loop_stops_before_a_cycle_once_the_validation_labels_change(
    tmp_path, monkeypatch, capsys
):
    """A refined label file placed mid-shift (once refine_labels_villa.py --in-place)
    would have every later cycle scored on other targets than the incumbent."""
    frag = _fingerprinted_incumbent(tmp_path)

    def refine(cycle):
        (frag / "inklabels_refined.png").write_bytes(b"refined")

    result = {"is_success": False, "val_f1": 0.5}
    launched = _drive_loop(tmp_path, monkeypatch, 3, result=result, on_cycle=refine)
    assert len(launched) == 1
    assert "Stopping before cycle 2" in capsys.readouterr().out
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "Stopped before cycle 2" in log and "re-score" in log


def test_the_loop_will_not_start_on_other_validation_inputs(
    tmp_path, monkeypatch, capsys
):
    frag = _fingerprinted_incumbent(tmp_path)
    (frag / "mask.png").write_bytes(b"another mask")
    assert _drive_loop(tmp_path, monkeypatch, cycles=1) == []
    out = capsys.readouterr().out
    assert "Not starting" in out and "best_model.pt is compared on" in out


def _legacy_incumbent(tmp_path):
    frag = _fragment(tmp_path)
    ExperimentConfig(val_uri=str(frag / "surface_volume.zarr")).save(
        tmp_path / "config.json"
    )
    _checkpoint(tmp_path / "best_model.pt")  # scored before fingerprints
    return frag


def test_an_older_incumbent_is_held_to_the_inputs_found_at_first_use(
    tmp_path, monkeypatch, capsys
):
    """Today's incumbent records no fingerprint, and may stay the incumbent for
    a long time: the loop records the inputs it finds and holds it to them."""
    frag = _legacy_incumbent(tmp_path)

    def refine(cycle):
        (frag / "inklabels_refined.png").write_bytes(b"refined")

    result = {"is_success": False, "val_f1": 0.5}
    launched = _drive_loop(tmp_path, monkeypatch, 3, result=result, on_cycle=refine)
    out = capsys.readouterr().out
    assert "no validation-input fingerprint" in out and "inputs.json" in out
    assert len(launched) == 1 and "Stopping before cycle 2" in out
    # train.py's promotion check reads the same record.
    record = promotion.first_use_record(str(tmp_path / "best_model.pt"))
    assert json.loads(Path(record).read_text())["protocol"] == (
        promotion.VALIDATION_PROTOCOL
    )
    promote, _, reason = _decide(tmp_path / "best_model.pt", inputs="b" * 64)
    assert not promote and "differ" in reason


def test_a_first_use_record_lapses_when_the_incumbent_is_replaced(tmp_path):
    frag = _legacy_incumbent(tmp_path)
    uri = str(frag / "surface_volume.zarr")
    path = str(tmp_path / "best_model.pt")
    assert promotion.check_incumbent(path, uri) == (0.47, "recorded now")
    assert promotion.check_incumbent(path, uri) == (0.47, "first use")
    _checkpoint(tmp_path / "best_model.pt", val_f1=0.5)  # another incumbent
    assert promotion.read_incumbent(path, promotion.VALIDATION_PROTOCOL) == (0.5, None)


def test_an_unwritable_first_use_record_stops_the_loop_cleanly(tmp_path):
    """The record is what holds an older incumbent to its inputs: if it cannot
    be written, the incumbent cannot be compared."""
    frag = _legacy_incumbent(tmp_path)
    path = str(tmp_path / "best_model.pt")
    os.mkdir(promotion.first_use_record(path))  # open(..., "w") fails on it
    with pytest.raises(
        promotion.IncumbentUnavailable, match="cannot record the validation inputs"
    ):
        promotion.check_incumbent(path, str(frag / "surface_volume.zarr"))


def test_unreadable_validation_inputs_stop_the_loop_cleanly(tmp_path):
    frag = _legacy_incumbent(tmp_path)
    path = str(tmp_path / "best_model.pt")
    with pytest.raises(promotion.IncumbentUnavailable, match="cannot be read"):
        promotion.check_incumbent(path, None)
    (frag / "mask.png").unlink()
    (frag / "mask.png").mkdir()  # isfile() is False: hashed as absent, not raised
    promotion.check_incumbent(path, str(frag / "surface_volume.zarr"))


def _history(tmp_path):
    return json.loads((tmp_path / "autoresearch_history.json").read_text())


def test_the_family_weight_decay_is_saved_after_a_reverted_cycle(tmp_path, monkeypatch):
    """Each cycle decays every active family by 5%. Only SUCCESS and CRASH
    saved the weights, so after REVERTED cycles (the usual outcome) the next
    restart put back the weights from before the decay."""
    ExperimentConfig().save(tmp_path / "config.json")
    (tmp_path / "autoresearch_history.json").write_text(json.dumps({"lr": 2.0}))
    seen = []
    result = {"is_success": False, "val_f1": 0.5}
    launched = _drive_loop(
        tmp_path,
        monkeypatch,
        cycles=3,
        result=result,
        on_cycle=lambda n: seen.append(_history(tmp_path)["lr"]),
    )
    assert len(launched) == 3
    # Each cycle's decay is on disk before the next cycle trains.
    assert seen == pytest.approx([2.0, 2.0 * 0.95, 2.0 * 0.95**2])
    assert _history(tmp_path)["lr"] == pytest.approx(2.0 * 0.95**3)


def test_a_promotion_saves_the_decay_and_the_reward(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    (tmp_path / "autoresearch_history.json").write_text(json.dumps({"lr": 2.0}))
    _drive_loop(tmp_path, monkeypatch, 1, run=_promoting_run(tmp_path))
    assert _history(tmp_path)["lr"] == pytest.approx(2.0 * 0.95 + 1)


def test_a_stop_while_recent_configs_are_saved_leaves_the_previous_file(
    tmp_path, monkeypatch
):
    """recent_configs.json was written in place: a stop mid-write left it cut
    short, and the next start read no recent configs at all."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    loop.save_recent_configs([{"lr": 1e-3}])
    before = (tmp_path / "recent_configs.json").read_text()
    dump = json.dump

    def stopped_mid_write(data, stream, **kwargs):
        stream.write('[{"lr": ')
        raise SystemExit(0)  # stop.sh: the loop's handler exits, mid-write

    monkeypatch.setattr(loop.json, "dump", stopped_mid_write)
    with pytest.raises(SystemExit):
        loop.save_recent_configs([{"lr": 1e-3}, {"lr": 5e-4}])
    monkeypatch.setattr(loop.json, "dump", dump)
    assert (tmp_path / "recent_configs.json").read_text() == before
    assert loop.load_recent_configs() == [{"lr": 1e-3}]
    assert not list(tmp_path.glob(".recent_configs.json.*"))  # no temporary


def test_the_atomic_json_writer_keeps_the_files_mode(tmp_path, monkeypatch):
    """mkstemp creates 0600: renamed over a tracked 0644 file, it narrowed who
    can read the loop's state."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    (tmp_path / "recent_configs.json").write_text("[]")
    os.chmod(tmp_path / "recent_configs.json", 0o644)
    loop.save_recent_configs([{"lr": 1e-3}])
    assert (tmp_path / "recent_configs.json").stat().st_mode & 0o777 == 0o644
    assert loop.load_recent_configs() == [{"lr": 1e-3}]


def test_the_atomic_json_writer_gives_a_new_file_the_umasks_mode(tmp_path, monkeypatch):
    """A first write (no file yet) kept mkstemp's 0600."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    umask = os.umask(0o022)
    try:
        loop.save_history({"lr": 1.0})
    finally:
        os.umask(umask)
    assert (tmp_path / "autoresearch_history.json").stat().st_mode & 0o777 == 0o644


def test_a_crashed_cycle_leaves_the_family_weights_alone(tmp_path, monkeypatch):
    """A crash ran no experiment: a broken environment must not wear the
    weights down to the floor, as the per-cycle decay used to."""
    ExperimentConfig().save(tmp_path / "config.json")
    (tmp_path / "autoresearch_history.json").write_text(json.dumps({"lr": 2.0}))
    launched = _drive_loop(tmp_path, monkeypatch, cycles=2)  # no result: crashes
    assert len(launched) == 2
    assert _history(tmp_path)["lr"] == 2.0


def test_an_unreadable_history_is_moved_aside_not_overwritten(
    tmp_path, monkeypatch, capsys
):
    ExperimentConfig().save(tmp_path / "config.json")
    (tmp_path / "autoresearch_history.json").write_text('{"lr": 7.')  # cut short
    _drive_loop(tmp_path, monkeypatch, 1, result={"is_success": False, "val_f1": 0.5})
    (aside,) = tmp_path.glob("autoresearch_history.json.unreadable-*")
    assert aside.read_text() == '{"lr": 7.'
    assert _history(tmp_path) == {"lr": 1.0}
    assert "unreadable" in capsys.readouterr().out
    assert not list(tmp_path.glob(".autoresearch_history.json.*"))  # no temporary


def _append_promotion(path, columns, config_json="{}"):
    values = ["2026-12-10 12:00:00", *(["0.9"] * (len(columns) - 2)), config_json]
    train.append_tsv_row(str(path), columns, values)


def _promoting_run(tmp_path, returncode=0, result=True, timeout=False):
    """A training run that promotes as train.py does (best_model.pt replaced by
    os.replace, then run_result.json), then exits or is killed at the timeout."""

    def run(command, log):
        _checkpoint(tmp_path / "candidate.pt", val_f1=0.9)
        os.replace(tmp_path / "candidate.pt", tmp_path / "best_model.pt")
        trial = train.load_run_config(command[command.index("--config") + 1])
        config_json = json.dumps(asdict(trial))
        _append_promotion(tmp_path / "results.tsv", train.RESULTS_COLUMNS, config_json)
        _append_promotion(
            tmp_path / "prize_readiness.tsv", train.PRIZE_READINESS_COLUMNS, config_json
        )
        if result:
            (tmp_path / "run_result.json").write_text(
                json.dumps(
                    {
                        "is_success": True,
                        "val_f1": 0.9,
                        "promoted_sha256": hashlib.sha256(
                            (tmp_path / "best_model.pt").read_bytes()
                        ).hexdigest(),
                        "cycle_id": command[command.index("--cycle_id") + 1],
                    }
                )
            )
        log.write("RuntimeError: teardown failed\n")
        if timeout:
            raise subprocess.TimeoutExpired(command, 1200)
        return subprocess.CompletedProcess(command, returncode)

    return run


@pytest.mark.parametrize("previous", ["missing", "existing", "rotated"])
@pytest.mark.parametrize("partial", [False, True])
def test_recovery_config_preserves_another_trial(
    tmp_path, monkeypatch, previous, partial
):
    """A row from another trial has the right timestamp format and field count."""
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    results = tmp_path / "results.tsv"
    if previous == "existing":
        _append_promotion(results, train.RESULTS_COLUMNS)
    elif previous == "rotated":
        results.write_bytes(b"previous schema\n")
    promote = _promoting_run(tmp_path, returncode=1)
    saved = None

    def run(command, log):
        nonlocal saved
        done = promote(command, log)
        trial = train.load_run_config(command[command.index("--config") + 1])
        trial.lr *= 2
        prefix, _ = results.read_bytes().rsplit(b"\t", 1)
        config = json.dumps(asdict(trial)).encode()
        saved = prefix + b"\t" + (config[:-3] if partial else config + b"\n")
        results.write_bytes(saved)
        return done

    _drive_loop(tmp_path, monkeypatch, 1, run=run)
    assert results.read_bytes() == saved
    assert not (tmp_path / "prize_readiness.tsv").exists()
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    if previous == "rotated":
        (archive,) = tmp_path.glob("results.until-*.tsv")
        assert archive.read_bytes() == b"previous schema\n"
    sprint = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "results.tsv changed otherwise" in sprint


@pytest.mark.parametrize(
    "returncode, result, timeout, failure",
    [
        (1, True, False, "exited with code 1 after writing run_result.json"),
        (-9, False, False, "was killed by SIGKILL"),
        (0, True, True, "killed at the 1200 s timeout after writing run_result.json"),
        (0, False, True, "killed at the 1200 s timeout"),
    ],
)
def test_a_run_that_fails_after_promoting_leaves_the_incumbent(
    tmp_path, monkeypatch, returncode, result, timeout, failure
):
    """A failed run promotes neither the config (2026-10-01) nor the model:
    train.py had already replaced best_model.pt, which the next cycle would
    have warm-started from and been compared with, with no config or commit
    recording it. Its model is kept aside; the incumbent is put back."""
    config = ExperimentConfig()
    config.save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")  # val_f1 0.47
    (tmp_path / "results.tsv").write_text("timestamp\tval_f1\nearlier\t0.47\n")
    run = _promoting_run(tmp_path, returncode, result, timeout)
    assert len(_drive_loop(tmp_path, monkeypatch, 1, run=run)) == 1
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    (aside,) = tmp_path.glob("best_model.pt.failed-run-*")
    assert torch.load(aside)["val_f1"] == 0.9
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")
    assert ExperimentConfig.load(tmp_path / "config.json") == config
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert f"Training crashed ({failure})" in log
    assert "the incumbent was restored" in log
    assert "- **Last log line**: `RuntimeError: teardown failed`" in log
    # The reports read no promotion the loop undid.
    assert "its rows were removed from results.tsv, prize_readiness.tsv" in log
    assert (
        tmp_path / "results.tsv"
    ).read_text() == "timestamp\tval_f1\nearlier\t0.47\n"
    assert not (tmp_path / "prize_readiness.tsv").exists()


def test_a_promotion_keeps_its_model_and_releases_the_hold(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    _drive_loop(tmp_path, monkeypatch, 1, run=_promoting_run(tmp_path))
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.9
    assert not list(tmp_path.glob("best_model.pt.failed-run-*"))
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")
    assert "(SUCCESS)" in next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    header, row = (tmp_path / "results.tsv").read_text().splitlines()
    assert header == "\t".join(train.RESULTS_COLUMNS)
    assert row.startswith("2026-12-10 12:00:00\t0.9\t")


def _fix_the_clock(monkeypatch):
    """Noon on one day for the loop's log names: _drive_loop sets the hour the
    shift is decided by, but the log is named by the real clock."""
    import datetime

    import run_autoresearch_loop as loop

    class Noon(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 15, 12, 0, 0)

    monkeypatch.setattr(
        loop, "datetime", SimpleNamespace(datetime=Noon, timedelta=datetime.timedelta)
    )


def test_a_restart_within_the_shift_goes_on_with_its_sprint_log(
    tmp_path, monkeypatch, capsys
):
    """The check looked for "day shift" in a name spelled "day_shift", so every
    restart within a shift (a crash, a stop and start) began another log: one
    day shift of 2026-07-06 left three."""
    _fix_the_clock(monkeypatch)
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    result = {"is_success": False, "val_f1": 0.5}
    _drive_loop(tmp_path, monkeypatch, 1, result=result)
    _drive_loop(tmp_path, monkeypatch, 1, result=result)
    logs = list((tmp_path / "sprint_logs").glob("*.md"))
    assert len(logs) == 1
    assert "Resuming existing shift log" in capsys.readouterr().out
    text = logs[0].read_text()
    assert text.count("# Day Shift Sprint") == 1  # one header
    first, second = text.split("## Resumed at")
    assert "## Cycle 1: " in first and "## Cycle 1: " in second  # both starts' cycles
    assert second.startswith(" ") and "cycles count from 1 again" in second


def test_restarts_that_run_no_cycle_mark_the_log_once(tmp_path, monkeypatch):
    """With no tweak under the VRAM cap the loop ends at once, and the watchdog
    starts it again every few minutes: each start added a "Resumed at" line."""
    import run_autoresearch_loop as loop

    _fix_the_clock(monkeypatch)
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    _drive_loop(tmp_path, monkeypatch, 1, result={"is_success": False, "val_f1": 0.5})
    monkeypatch.setattr(loop, "tweak_proposals", lambda *args, **kwargs: ([], []))
    for _ in range(3):
        assert _drive_loop(tmp_path, monkeypatch, 1) == []
    (log,) = (tmp_path / "sprint_logs").glob("*.md")
    assert log.read_text().count("## Resumed at") == 1


def test_a_night_shift_past_midnight_is_the_evening_s_shift(tmp_path, monkeypatch):
    """A night shift begins at 19:00 and ends at 07:00 the next day; a restart
    after midnight compared that day's date with the evening's log."""
    import datetime

    from run_autoresearch_loop import shift_log_to_resume

    monkeypatch.chdir(tmp_path)  # the loop's pointer names sprint_logs/<log>
    (tmp_path / "sprint_logs").mkdir()

    def log(name):
        path = f"sprint_logs/{name}"
        Path(path).write_text("# log\n")
        return path

    def resumed(path, shift, *when):
        return shift_log_to_resume(path, shift, datetime.datetime(2026, *when))

    evening = log("sprint_log_2026-10-14_19-05-08_night_shift.md")
    after_midnight = log("sprint_log_2026-10-15_01-30-00_night_shift.md")
    morning = log("sprint_log_2026-10-15_07-05-09_day_shift.md")
    assert resumed(evening, "night_shift", 10, 14, 23, 0) == evening
    assert resumed(evening, "night_shift", 10, 15, 3, 0) == evening
    assert resumed(after_midnight, "night_shift", 10, 15, 6, 59) == after_midnight
    assert resumed(morning, "day_shift", 10, 15, 18, 0) == morning
    # Another night, or the other shift.
    assert resumed(evening, "night_shift", 10, 15, 20, 0) is None
    assert resumed(after_midnight, "night_shift", 10, 15, 19, 30) is None
    assert resumed(morning, "night_shift", 10, 15, 20, 0) is None
    assert resumed(evening, "day_shift", 10, 15, 8, 0) is None
    # Begun as the night shift ended (07:00:00): not that evening's shift.
    stray = log("sprint_log_2026-10-15_07-00-00_night_shift.md")
    assert resumed(stray, "night_shift", 10, 15, 19, 30) is None
    # Not a log the loop wrote: missing, elsewhere, another name, a bad date.
    assert (
        resumed(
            "sprint_logs/sprint_log_2026-10-15_08-00-00_day_shift.md",
            "day_shift",
            10,
            15,
            9,
            0,
        )
        is None
    )
    elsewhere = tmp_path / "sprint_log_2026-10-15_08-00-00_day_shift.md"
    elsewhere.write_text("# log\n")
    assert resumed(str(elsewhere), "day_shift", 10, 15, 9, 0) is None
    assert resumed(log("notes.md"), "day_shift", 10, 15, 9, 0) is None
    impossible = log("sprint_log_2026-02-30_08-00-00_day_shift.md")
    assert resumed(impossible, "day_shift", 10, 15, 9, 0) is None
    assert resumed("", "day_shift", 10, 15, 9, 0) is None


def test_a_lejepa_checkpoint_maps_by_prefix_as_villa_maps_it():
    """train.py stripped "encoder." wherever it occurred and took nothing
    else: a DDP or compiled checkpoint ("module.encoder...") loaded nothing."""
    weights = {
        "module.encoder.a.weight": 1,
        "_orig_mod.module.encoder.b.encoder.c": 2,
        "shared_encoder.d": 3,
        "projector.e": 4,
        "decoder.f": 5,
    }
    assert train.foundation_encoder_state(weights) == {
        "a.weight": 1,
        "b.encoder.c": 2,
        "d": 3,
    }


def test_a_foundation_model_that_does_not_load_stops_the_run(tmp_path):
    """A missing path was skipped without a word and a failed load was a
    printed warning: either way the run trained from scratch under its name."""
    import torch.nn as nn

    class Primus(nn.Module):  # PrimusNetwork's shape: backbone.shared_encoder
        def __init__(self):
            super().__init__()
            self.backbone = nn.Module()
            self.backbone.shared_encoder = nn.Linear(3, 2)

    model = Primus()
    with pytest.raises(FileNotFoundError):
        train.load_foundation_model(model, str(tmp_path / "missing.pth"))
    path = tmp_path / "lejepa.pth"
    weight, bias = torch.full((2, 3), 0.5), torch.full((2,), 0.25)
    encoder = {"module.encoder.weight": weight, "module.encoder.bias": bias}
    torch.save({"model": {**encoder, "projector.w": 1}}, path)
    train.load_foundation_model(model, str(path))
    assert torch.equal(model.backbone.shared_encoder.weight, weight)
    assert torch.equal(model.backbone.shared_encoder.bias, bias)
    # An encoder of another size fits only part of shared_encoder.
    torch.save(
        {"model": {"encoder.weight": weight, "encoder.bias": torch.ones(5)}}, path
    )
    with pytest.raises(ValueError, match="only 1 of 2"):
        train.load_foundation_model(model, str(path))
    torch.save({"model": {"encoder.weight": torch.zeros(4, 4)}}, path)  # no fit
    with pytest.raises(ValueError, match="only 0 of 2"):
        train.load_foundation_model(model, str(path))
    path.write_bytes(b"not a checkpoint")
    with pytest.raises(ValueError, match="convert it offline to zip"):
        train.load_foundation_model(model, str(path))
    torch.save([weight], path)
    with pytest.raises(TypeError, match="not a state dict"):
        train.load_foundation_model(model, str(path))
    plain = nn.Linear(3, 2)  # any other model: by name
    torch.save({"state_dict": {"weight": weight}}, path)
    train.load_foundation_model(plain, str(path))
    assert torch.equal(plain.weight, weight)


def _stubbed_training(tmp_path, monkeypatch, foundation=None):
    """train() as far as it goes without data, for a config whose
    foundation_model_path is ``foundation``: the datasets, loaders and logging
    are stubbed, and the optimizer, built after the model and its warm start,
    ends the run."""
    config = ExperimentConfig(
        architecture="resenc_unet",
        patch_size=8,
        num_layers=4,
        base_feat=2,
        uris=["fake/ct.zarr"],
        val_uri="fake_val/ct.zarr",
        unlabeled_uris=[],
        use_uamt=False,
        checkpoint_out=str(tmp_path / "candidate.pt"),
        cache_dir=str(tmp_path / "cache"),
        foundation_model_path=str(foundation) if foundation else None,
    )
    built = []

    def build_validation_dataset(cfg):
        built.append("val")
        return object()

    model = train.build_model(config, train.build_vconfig(config), "cpu")
    monkeypatch.setattr(train, "training_label_path", lambda *a: "fake/labels.png")
    monkeypatch.setattr(train, "build_validation_dataset", build_validation_dataset)
    monkeypatch.setattr(train, "probe_validation_read", lambda dataset: None)
    monkeypatch.setattr(train, "check_validation_inputs", lambda *a: None)
    monkeypatch.setattr(train, "VesuviusLabeledDataset", lambda *a, **k: object())
    monkeypatch.setattr(train, "shuffled_loader", lambda *a, **k: [])
    monkeypatch.setattr(train, "build_model", lambda *a: model)
    monkeypatch.setattr(train.wandb_tracking, "init_run", lambda *a, **k: None)
    monkeypatch.setattr(train.wandb_tracking, "watch_model", lambda *a, **k: None)

    def optimizer(*args, **kwargs):
        raise RuntimeError("reached the optimizer")

    monkeypatch.setattr(torch.optim, "AdamW", optimizer)
    monkeypatch.chdir(tmp_path)
    return config, built


def test_train_stops_at_once_on_a_missing_foundation_model(tmp_path, monkeypatch):
    """Checked with the label files, before the validation catalogue is built
    (the --smoke preflight runs the same check)."""
    config, built = _stubbed_training(tmp_path, monkeypatch, tmp_path / "missing.pth")
    with pytest.raises(FileNotFoundError, match="foundation_model_path"):
        train.train(config)
    assert built == []


def test_train_stops_on_a_foundation_model_that_does_not_fit(tmp_path, monkeypatch):
    """The load at model build raises; it used to print a warning and go on."""
    path = tmp_path / "foundation.pth"
    torch.save({"state_dict": {"no.such.tensor": torch.zeros(1)}}, path)
    config, built = _stubbed_training(tmp_path, monkeypatch, path)
    with pytest.raises(ValueError, match="only 0 of"):
        train.train(config)
    assert built == ["val"]  # it got as far as the model


def test_the_smoke_preflight_stops_on_a_foundation_model_that_does_not_fit(tmp_path):
    """The loop's preflight builds the model, so it loads the foundation model
    too: a checkpoint that does not fit fails the cycle in seconds."""
    path = tmp_path / "foundation.pth"
    torch.save({"state_dict": {"no.such.tensor": torch.zeros(1)}}, path)
    config = ExperimentConfig(
        architecture="resenc_unet",
        patch_size=8,
        num_layers=4,
        base_feat=2,
        foundation_model_path=str(path),
    )
    with pytest.raises(ValueError, match="only 0 of"):
        train.preflight_smoke(config)
    config.foundation_model_path = None
    train.preflight_smoke(config)  # the same config passes without it


def _incumbent(path, model, experiment, **fields):
    payload = {"model_state_dict": model.state_dict(), "config": asdict(experiment)}
    payload.update(fields)
    torch.save(payload, path)
    return path


def _net(inputs=3, outputs=2):
    """A model with buffers as well as parameters, as the real ones have."""
    return torch.nn.Sequential(
        torch.nn.Linear(inputs, outputs), torch.nn.BatchNorm1d(outputs)
    )


def test_a_matching_incumbent_is_loaded_and_the_load_recorded(tmp_path):
    config = ExperimentConfig()
    source, model = _net(), _net()
    source[1].running_mean.fill_(0.5)
    path = _incumbent(tmp_path / "best_model.pt", source, config)
    record = train.warm_start(model, config, str(path))
    assert record == {"loaded": 7, "model_tensors": 7, "reason": None}
    assert torch.equal(model[0].weight, source[0].weight)
    assert torch.equal(model[1].running_mean, source[1].running_mean)
    # A model with a tensor the incumbent's does not fit starts partly.
    partial = train.warm_start(_net(inputs=4), config, str(path))
    assert partial == {"loaded": 6, "model_tensors": 7, "reason": None}
    strict = train.warm_start(_net(), config, str(path), strict=True)
    assert strict == {"loaded": 7, "model_tensors": 7, "reason": None}
    with pytest.raises(RuntimeError, match="size mismatch"):
        train.warm_start(_net(inputs=4), config, str(path), strict=True)


def test_a_run_that_starts_with_none_of_the_incumbent_records_why(tmp_path):
    """These start from the model as built, as before; the record says so."""
    config = ExperimentConfig()
    path = tmp_path / "best_model.pt"
    model = _net()

    def reason():
        record = train.warm_start(model, config, str(path))
        assert record["loaded"] == 0 and record["model_tensors"] == 7
        return record["reason"]

    assert reason() == f"no {path}"
    other = ExperimentConfig(use_ridges=not config.use_ridges)
    _incumbent(path, _net(), other)
    assert reason() == (
        f"another architecture, use_ridges: {other.use_ridges}->{config.use_ridges}"
    )
    recorded = asdict(config)
    del recorded["patch_size"]
    _incumbent(path, _net(), config, config=recorded)
    assert reason() == f"{path} records no patch_size"
    torch.save(_net().state_dict(), path)  # a bare state dict
    assert reason() == f"{path} records no architecture"


def _unusable(path, case, config):
    if case == "not a checkpoint":
        path.write_bytes(b"not a checkpoint")
    elif case == "a list":
        torch.save([torch.zeros(1)], path)
    elif case == "no config dict":
        torch.save({"config": None}, path)
    elif case == "no weights":
        torch.save({"config": asdict(config)}, path)
    elif case == "nothing fits":
        state = {"0.weight": torch.zeros(5, 5), "1.running_mean": torch.zeros(5)}
        torch.save({"model_state_dict": state, "config": asdict(config)}, path)
    elif case == "prefixed names":
        state = {f"module.{k}": v for k, v in _net().state_dict().items()}
        torch.save({"model_state_dict": state, "config": asdict(config)}, path)


@pytest.mark.parametrize(
    "case, error, message",
    [
        ("not a checkpoint", RuntimeError, "convert it offline to zip"),
        ("a list", ValueError, "not a checkpoint with a config; restore it"),
        ("no config dict", ValueError, "not a checkpoint with a config; restore it"),
        ("no weights", ValueError, "holds no model_state_dict; restore it"),
        ("nothing fits", ValueError, "records this architecture, but no tensor"),
        ("prefixed names", ValueError, "records this architecture, but no tensor"),
    ],
)
def test_an_incumbent_that_cannot_be_used_stops_the_run(tmp_path, case, error, message):
    """Each was a printed warning, "Could not load best model", or a fresh
    start, after which the run trained from the model as built and reverted
    like any other. One that records this architecture and shares no tensor
    with the model is a bug, as d3da171's was: a renamed module, a prefix."""
    config = ExperimentConfig()
    path = tmp_path / "best_model.pt"
    _unusable(path, case, config)
    with pytest.raises(error, match=message):
        train.warm_start(_net(), config, str(path))


def test_an_error_in_the_warm_start_is_not_swallowed(tmp_path, monkeypatch):
    """d3da171 listed in_channels, which ExperimentConfig does not have, among
    the fields compared: the AttributeError was printed as "Could not load
    best model", and every cycle for 11 days from 2026-05-06 trained from
    random weights."""
    config = ExperimentConfig()
    path = _incumbent(
        tmp_path / "best_model.pt",
        _net(),
        config,
        config={**asdict(config), "in_channels": 2},
    )
    monkeypatch.setattr(
        train, "WARM_START_FIELDS", (*train.WARM_START_FIELDS, "in_channels")
    )
    with pytest.raises(AttributeError, match="in_channels"):
        train.warm_start(_net(), config, str(path))


def test_the_warm_start_reads_the_incumbent_on_the_cpu(tmp_path, monkeypatch):
    """It was read onto the GPU, where the copy stayed until the run's end."""
    config = ExperimentConfig()
    path = _incumbent(tmp_path / "best_model.pt", _net(), config)
    load, places = torch.load, []

    def recording_load(*args, **kwargs):
        places.append(kwargs.get("map_location"))
        return load(*args, **kwargs)

    monkeypatch.setattr(train.torch, "load", recording_load)
    train.warm_start(_net(), config, str(path))
    assert places == ["cpu"]


def test_train_stops_on_an_incumbent_it_cannot_read(tmp_path, monkeypatch):
    """train() warm-starts from the best_model.pt in its working directory,
    before the loaders start; main printed a warning there and went on."""
    config, built = _stubbed_training(tmp_path, monkeypatch)
    loaders = []

    def shuffled_loader(*a, **k):
        loaders.append(a)
        return []

    monkeypatch.setattr(train, "shuffled_loader", shuffled_loader)
    (tmp_path / "best_model.pt").write_bytes(b"not a checkpoint")
    with pytest.raises(RuntimeError, match="best_model.pt cannot be read"):
        train.train(config)
    assert built == ["val"] and loaders == []
    (tmp_path / "best_model.pt").unlink()
    with pytest.raises(RuntimeError, match="reached the optimizer"):
        train.train(config)  # no incumbent: a fresh start, as before
    assert loaders


def test_train_writes_the_warm_start_it_made_into_run_result():
    """train() reaches run_result.json only with CUDA and data, so this reads
    its source: the record warm_start returns, for the strict path too, is
    the one the result carries."""
    import ast

    tree = ast.parse(Path(train.__file__).read_text())
    body = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "train"
    )
    assigned = {
        target.id: node.value
        for node in ast.walk(body)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    call = assigned["warm_started"]
    assert isinstance(call, ast.Call) and ast.unparse(call.func) == "warm_start"
    assert [(k.arg, ast.unparse(k.value)) for k in call.keywords] == [
        ("strict", "strict_warm_start")
    ]
    result = assigned["result_data"]
    assert isinstance(result, ast.Dict)
    entries = {
        key.value: ast.unparse(value)
        for key, value in zip(result.keys, result.values, strict=True)
        if isinstance(key, ast.Constant)
    }
    assert entries["warm_start"] == "warm_started"
    assert ast.unparse(assigned["read_policy"]) == "data_read_policy(config)"
    assert entries["data_read_policy"] == "read_policy"
    checkpoint = assigned["checkpoint"]
    assert isinstance(checkpoint, ast.Dict)
    checkpoint_entries = {
        key.value: ast.unparse(value)
        for key, value in zip(checkpoint.keys, checkpoint.values, strict=True)
        if isinstance(key, ast.Constant)
    }
    assert checkpoint_entries["data_read_policy"] == "read_policy"


def test_run_result_counts_the_steps_the_training_loop_took():
    """The step count was only in run.log ("Step N |" every tenth step), which the
    loop rotates at 10 MB; run_result.json, and so cycles.jsonl, now carries it."""
    import ast

    tree = ast.parse(Path(train.__file__).read_text())
    body = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "train"
    )
    result = next(
        node.value
        for node in ast.walk(body)
        if isinstance(node, ast.Assign)
        and [ast.unparse(t) for t in node.targets] == ["result_data"]
    )
    entries = {
        key.value: ast.unparse(value)
        for key, value in zip(result.keys, result.values, strict=True)
        if isinstance(key, ast.Constant)
    }
    assert entries["steps"] == "step"
    counted = [
        node
        for node in ast.walk(body)
        if isinstance(node, ast.AugAssign) and ast.unparse(node.target) == "step"
    ]
    assert [ast.unparse(n) for n in counted] == ["step += 1"]
    starts = [
        ast.unparse(node.value)
        for node in ast.walk(body)
        if isinstance(node, ast.Assign)
        and [ast.unparse(t) for t in node.targets] == ["step"]
    ]
    assert starts == ["0"]


def test_a_run_needs_a_config_that_exists(tmp_path):
    """A missing --config used to get ExperimentConfig's defaults written to it
    and run: a mistyped path trained, or passed --smoke on, gated_unet."""
    missing = tmp_path / "config_tmep.json"
    with pytest.raises(SystemExit, match="config_tmep.json does not exist"):
        train.load_run_config(str(missing))
    assert not missing.exists()
    ExperimentConfig(architecture="resenc_unet").save(tmp_path / "config.json")
    loaded = train.load_run_config(str(tmp_path / "config.json"))
    assert loaded.architecture == "resenc_unet"


@pytest.mark.parametrize("mode", [["--smoke"], []])
def test_the_command_line_refuses_a_missing_config(tmp_path, mode):
    """Both the loop's --smoke preflight and a full run. From another directory,
    so a regression to the defaults fails for want of their data instead of
    training on this checkout's."""
    repo = Path(__file__).resolve().parents[1]
    missing = tmp_path / "missing.json"
    run = subprocess.run(
        [sys.executable, str(repo / "scripts/training/train.py"), *mode]
        + ["--config", str(missing)],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": f"{repo}:{repo / 'src'}"},
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert run.returncode == 1, run.stdout + run.stderr
    assert "missing.json does not exist" in run.stderr
    assert "PREFLIGHT OK" not in run.stdout and not missing.exists()


def test_a_failed_preflight_is_named_in_the_sprint_log(tmp_path, monkeypatch):
    """Every failure used to read "Training crashed (Unknown error)": 264 runs
    killed at the timeout from 2026-06-29 to 2026-07-07 showed only in the
    spacing of their timestamps."""
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    launched = _drive_loop(tmp_path, monkeypatch, 1, preflight_returncode=2)
    assert launched == []
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "Training crashed (preflight exited with code 2)" in log
    # The preflight's own last line, not the loop's marker after it.
    assert "- **Last log line**: `PREFLIGHT FAILED: model build error`" in log
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")


def test_a_preflight_that_times_out_is_named_and_skips_training(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    (tmp_path / "autoresearch_history.json").write_text(json.dumps({"lr": 2.0}))

    def hangs(command, kwargs):
        assert kwargs["timeout"] == 300  # the 300 s the failure names
        kwargs["stdout"].write("building resenc_unet\n")
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    launched = _drive_loop(tmp_path, monkeypatch, 1, preflight=hangs)
    assert launched == []
    run_log = (tmp_path / "run.log").read_text()
    assert "PREFLIGHT TIMED OUT — skipping training." in run_log
    assert "PREFLIGHT FAILED — skipping training for this cycle." in run_log
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "(CRASHED)" in log
    assert "Training crashed (preflight timed out after 300 s)" in log
    # The preflight's own last line, not the loop's markers after it.
    assert "- **Last log line**: `building resenc_unet`" in log
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")
    assert _history(tmp_path)["lr"] == 2.0  # a crash decays no family


def test_a_run_that_cannot_be_started_is_named(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")

    def missing(command, kwargs):
        raise FileNotFoundError(2, "No such file or directory", "uv")

    assert _drive_loop(tmp_path, monkeypatch, 1, preflight=missing) == []
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert (
        "Training crashed (could not be run (FileNotFoundError: [Errno 2] No such "
        "file or directory: 'uv'))" in log
    )
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")


def test_an_unreadable_run_result_is_a_crash_that_restores_the_incumbent(
    tmp_path, monkeypatch
):
    """A clean exit whose run_result.json cannot be read is not a result: the
    model the run promoted is moved aside and its rows removed, as for any
    failed run."""
    config = ExperimentConfig()
    config.save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")  # val_f1 0.47
    (tmp_path / "results.tsv").write_text("timestamp\tval_f1\nearlier\t0.47\n")
    (tmp_path / "autoresearch_history.json").write_text(json.dumps({"lr": 2.0}))
    promote = _promoting_run(tmp_path, result=False)

    def cut_short(command, log):
        done = promote(command, log)
        (tmp_path / "run_result.json").write_text('{"is_success": tr')
        return done

    assert len(_drive_loop(tmp_path, monkeypatch, 1, run=cut_short)) == 1
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    (aside,) = tmp_path.glob("best_model.pt.failed-run-*")
    assert torch.load(aside)["val_f1"] == 0.9
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")
    assert ExperimentConfig.load(tmp_path / "config.json") == config
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "(CRASHED)" in log
    assert "Training crashed (run_result.json is unreadable (" in log
    assert "the incumbent was restored" in log
    assert (
        tmp_path / "results.tsv"
    ).read_text() == "timestamp\tval_f1\nearlier\t0.47\n"
    assert not (tmp_path / "prize_readiness.tsv").exists()
    assert _history(tmp_path)["lr"] == 2.0  # a crash decays no family


@pytest.fixture
def log_files():
    with ExitStack() as files:
        yield files


@pytest.mark.parametrize("kind", ["symlink", "dangling", "hardlink"])
def test_loop_log_snapshot_omits_unsafe_entries(
    tmp_path, monkeypatch, log_files, capsys, kind
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    other = Path("other")
    if kind != "dangling":
        other.write_bytes(b"header\n")
    if kind == "hardlink":
        log.hardlink_to(other)
    else:
        log.symlink_to(other)

    logs = loop._log_ends(log_files, {})
    assert list(logs) == ["prize_readiness.tsv"]
    assert logs["prize_readiness.tsv"].identity is None
    assert "could not read results.tsv" in capsys.readouterr().out


@pytest.mark.parametrize("hardlink", [False, True])
@pytest.mark.parametrize("old", [None, b"header\n"])
def test_loop_log_rollback_leaves_linked_replacements(
    tmp_path, monkeypatch, log_files, hardlink, old
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    if old is not None:
        log.write_bytes(old)
    before = loop._log_ends(log_files, {})
    log.unlink(missing_ok=True)
    other = Path("other")
    original = b"header\nunrelated\n"
    other.write_bytes(original)
    if hardlink:
        log.hardlink_to(other)
    else:
        log.symlink_to(other)
    _append_promotion(Path("prize_readiness.tsv"), train.PRIZE_READINESS_COLUMNS)

    result = loop._undo_promotion_rows(before)
    assert other.read_bytes() == original
    assert log.samefile(other)
    assert result == (["prize_readiness.tsv"], ["results.tsv"])
    assert not Path("prize_readiness.tsv").exists()


@pytest.mark.parametrize("hardlink", [False, True])
def test_loop_log_rollback_rejects_linked_archive(
    tmp_path, monkeypatch, log_files, hardlink
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    log.write_bytes(b"old\n")
    before = loop._log_ends(log_files, {})
    log.rename("other")
    archive = Path("results.until-x.tsv")
    if hardlink:
        archive.hardlink_to("other")
    else:
        archive.symlink_to("other")
    _append_promotion(log, train.RESULTS_COLUMNS)
    promoted = log.read_bytes()

    assert loop._undo_promotion_rows(before) == ([], ["results.tsv"])
    assert log.read_bytes() == promoted
    assert archive.samefile("other")


@pytest.mark.parametrize(
    "change", ["notes", "extra_row", "short_row", "wrong_header", "incomplete_log"]
)
def test_preserve_unrelated_existing_log_append(
    tmp_path, monkeypatch, log_files, change
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    _append_promotion(log, train.RESULTS_COLUMNS)
    original = log.read_bytes()
    row = original.split(b"\n", 1)[1]
    if change == "wrong_header":
        log.write_bytes(b"other header\n")
    elif change == "incomplete_log":
        log.write_bytes(original[:-1])
    before = loop._log_ends(log_files, {})
    with log.open("ab") as f:
        if change == "notes":
            f.write(b"operator notes\n")
        elif change == "extra_row":
            f.write(row + row)
        elif change == "short_row":
            f.write(b"2026-12-10 12:00:00\tother\n")
        else:
            f.write(row)
    saved = log.read_bytes()
    other = Path("prize_readiness.tsv")
    _append_promotion(other, train.PRIZE_READINESS_COLUMNS)
    assert loop._undo_promotion_rows(before) == ([other.name], [log.name])
    assert log.read_bytes() == saved
    assert not other.exists()


@pytest.mark.parametrize("change", ["partial", "short_complete", "late_edit"])
def test_recovery_config_across_blocks(tmp_path, monkeypatch, log_files, change):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("prize_readiness.tsv")
    trial = {"key": "a" * 70000}
    before = loop._log_ends(log_files, trial)
    _append_promotion(log, train.PRIZE_READINESS_COLUMNS, json.dumps(trial))
    prefix = log.read_bytes()[:-5]
    if change == "partial":
        log.write_bytes(prefix)
        assert loop._undo_promotion_rows(before) == ([log.name], [])
        assert not log.exists()
    else:
        saved = prefix + (b"\n" if change == "short_complete" else b"b")
        log.write_bytes(saved)
        assert loop._undo_promotion_rows(before) == ([], [log.name])
        assert log.read_bytes() == saved


@pytest.mark.parametrize("ending", [b"\n", b"\r\n", b"\r"])
@pytest.mark.parametrize("cut", [5, -6, None])
def test_undo_existing_log_append(tmp_path, monkeypatch, log_files, ending, cut):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("prize_readiness.tsv")
    _append_promotion(log, train.PRIZE_READINESS_COLUMNS)
    original = log.read_bytes().replace(b"\n", ending)
    log.write_bytes(original)
    before = loop._log_ends(log_files, {})
    _append_promotion(log, train.PRIZE_READINESS_COLUMNS)
    row = log.read_bytes()[len(original) :]
    log.write_bytes(original + row[:cut])
    assert loop._undo_promotion_rows(before) == ([log.name], [])
    assert log.read_bytes() == original


@pytest.mark.parametrize("edit_prefix", [False, True])
def test_existing_log_append_across_chunks(
    tmp_path, monkeypatch, log_files, edit_prefix
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    values = [
        "2026-12-10 12:00:00",
        *(["0.9"] * (len(train.RESULTS_COLUMNS) - 2)),
        json.dumps({"key": "a" * 70000}),
    ]
    train.append_tsv_row(log.name, train.RESULTS_COLUMNS, values)
    original = log.read_bytes()
    before = loop._log_ends(log_files, json.loads(values[-1]))
    train.append_tsv_row(log.name, train.RESULTS_COLUMNS, values)
    if edit_prefix:
        with log.open("r+b") as f:
            f.seek(68000)
            f.write(b"b")
        saved = log.read_bytes()
        assert loop._undo_promotion_rows(before) == ([], [log.name])
        assert log.read_bytes() == saved
    else:
        assert loop._undo_promotion_rows(before) == ([log.name], [])
        assert log.read_bytes() == original


@pytest.mark.parametrize("replace", [False, True])
def test_loop_log_rechecks_path_after_reading(
    tmp_path, monkeypatch, log_files, replace
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    _append_promotion(log, train.RESULTS_COLUMNS)
    before = loop._log_ends(log_files, {})
    _append_promotion(log, train.RESULTS_COLUMNS)
    saved = log.read_bytes()
    check = loop._check_promotion_row

    def intervene(path, stream, config_tail):
        check(path, stream, config_tail)
        if replace:
            log.rename("moved")
        with log.open("ab") as f:
            f.write(b"unrelated\n")

    monkeypatch.setattr(loop, "_check_promotion_row", intervene)
    assert loop._undo_promotion_rows(before) == ([], [log.name])
    if replace:
        assert log.read_bytes() == b"unrelated\n"
        assert Path("moved").read_bytes() == saved
    else:
        assert log.read_bytes() == saved + b"unrelated\n"


def test_loop_log_recovers_partial_row_and_skips_unsafe_archive(
    tmp_path, monkeypatch, log_files
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    other = Path("prize_readiness.tsv")
    log.write_bytes(b"old\n")
    _append_promotion(other, train.PRIZE_READINESS_COLUMNS)
    original = other.read_bytes()
    before = loop._log_ends(log_files, {})
    log.rename("results.until-a.tsv")
    link = Path("results.until-z.tsv")
    link.symlink_to("results.until-a.tsv")
    _append_promotion(log, train.RESULTS_COLUMNS)
    other.write_bytes(original + b"2026-12-10 12:00:00\t")

    assert loop._undo_promotion_rows(before) == (list(loop.PROMOTION_LOGS), [])
    assert log.read_bytes() == b"old\n"
    assert link.is_symlink()
    assert other.read_bytes() == original


@pytest.mark.parametrize("rotated", [False, True])
@pytest.mark.parametrize(
    "content", ["foreign", "wrong_schema", "malformed", "short_row", "extra_row"]
)
def test_preserve_unrelated_new_recovery_log(
    tmp_path, monkeypatch, log_files, rotated, content
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    archive = Path("results.until-x.tsv")
    if rotated:
        log.write_bytes(b"original\n")
    before = loop._log_ends(log_files, {})
    if rotated:
        log.rename(archive)
    if content == "foreign":
        log.write_bytes(b"operator notes\n")
    elif content == "wrong_schema":
        log.write_text("\t".join(train.PRIZE_READINESS_COLUMNS) + "\n")
    else:
        log.write_text("\t".join(train.RESULTS_COLUMNS) + "\n")
        if content == "extra_row":
            _append_promotion(log, train.RESULTS_COLUMNS)
        with log.open("ab") as f:
            if content == "short_row":
                f.write(b"2026-12-10 12:00:00\tother\n")
            else:
                f.write(b"operator notes\n")
    saved = log.read_bytes()
    assert loop._undo_promotion_rows(before) == ([], [log.name])
    assert log.read_bytes() == saved
    if rotated:
        assert archive.read_bytes() == b"original\n"


def test_new_recovery_log_changes_while_checking_archive(
    tmp_path, monkeypatch, log_files
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    log.write_bytes(b"original\n")
    before = loop._log_ends(log_files, {})
    archive = log.rename("results.until-x.tsv")
    _append_promotion(log, train.RESULTS_COLUMNS)
    read = loop._read_log

    def edit(path, stream):
        data = read(path, stream)
        if Path(path) == archive:
            log.write_bytes(b"other work\n")
        return data

    monkeypatch.setattr(loop, "_read_log", edit)
    assert loop._undo_promotion_rows(before) == ([], [log.name])
    assert log.read_bytes() == b"other work\n"
    assert archive.read_bytes() == b"original\n"


@pytest.mark.parametrize("cut", [0, 8, -6, None])
def test_undo_interrupted_new_recovery_log(tmp_path, monkeypatch, log_files, cut):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    before = loop._log_ends(log_files, {})
    log = Path("prize_readiness.tsv")
    _append_promotion(log, train.PRIZE_READINESS_COLUMNS)
    log.write_bytes(log.read_bytes()[:cut])
    assert loop._undo_promotion_rows(before) == ([log.name], [])
    assert not log.exists()


@pytest.mark.parametrize("original", [b"", b"header\nrow\n"])
def test_loop_log_preserves_replacement_with_same_prefix(
    tmp_path, monkeypatch, log_files, original
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    log.write_bytes(original)
    before = loop._log_ends(log_files, {})
    log.unlink()
    replacement = original + b"other work\n"
    log.write_bytes(replacement)

    outcome = loop._undo_promotion_rows(before)
    assert log.read_bytes() == replacement
    assert outcome == ([], ["results.tsv"])


@pytest.mark.parametrize("rotated", [True, False])
def test_loop_log_identifies_original_among_equal_archives(
    tmp_path, monkeypatch, log_files, rotated
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    log = Path("results.tsv")
    log.write_bytes(b"old\n")
    copy = Path("results.until-z.tsv")
    copy.write_bytes(log.read_bytes())
    before = loop._log_ends(log_files, {})
    if rotated:
        log.rename("results.until-a.tsv")
    else:
        log.unlink()
    _append_promotion(log, train.RESULTS_COLUMNS)
    promoted = log.read_bytes()

    outcome = loop._undo_promotion_rows(before)
    assert copy.read_bytes() == b"old\n"
    if rotated:
        assert outcome == (["results.tsv"], [])
        assert log.read_bytes() == b"old\n"
        assert not Path("results.until-a.tsv").exists()
    else:
        assert outcome == ([], ["results.tsv"])
        assert log.read_bytes() == promoted


def test_a_promotion_log_rotated_during_the_run_is_moved_back(
    tmp_path, monkeypatch, log_files
):
    """append_tsv_row moves a log whose header changed aside and starts a new
    one with the run's row; the old one is put back."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    (tmp_path / "results.tsv").write_text("old header\nrow\n")
    before = loop._log_ends(log_files, {})
    os.replace(tmp_path / "results.tsv", tmp_path / "results.until-x.tsv")
    _append_promotion(tmp_path / "results.tsv", train.RESULTS_COLUMNS)
    assert loop._undo_promotion_rows(before) == (["results.tsv"], [])
    assert (tmp_path / "results.tsv").read_text() == "old header\nrow\n"
    assert not (tmp_path / "results.until-x.tsv").exists()


@pytest.mark.parametrize("recreate", [False, True])
def test_a_promotion_log_rewritten_during_the_run_is_left(
    tmp_path, monkeypatch, log_files, recreate
):
    """A rewrite can also happen in place, so identity alone is insufficient."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    (tmp_path / "prize_readiness.tsv").write_text("ts\tsubmittable\n")
    before = loop._log_ends(log_files, {})
    if recreate:
        (tmp_path / "prize_readiness.tsv").unlink()
    (tmp_path / "prize_readiness.tsv").write_text(
        "ts\tsubmittable\twindow_ok\npulled\n"
    )
    with open(tmp_path / "prize_readiness.tsv", "a") as f:
        f.write("promoted\n")
    assert loop._undo_promotion_rows(before) == ([], ["prize_readiness.tsv"])
    assert (tmp_path / "prize_readiness.tsv").read_text().endswith("pulled\npromoted\n")


def test_a_stop_mid_cycle_settles_the_run(tmp_path, monkeypatch):
    """stop.sh sends SIGTERM, almost always mid-cycle. The handler settles the
    run, so what is done while the loop is stopped (a re-score) is not taken for
    that run's model at the next start."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    promote = _promoting_run(tmp_path, result=False)

    def stopped(command, log):
        promote(command, log)
        loop.signal_handler(15, None)

    with pytest.raises(SystemExit):
        _drive_loop(tmp_path, monkeypatch, 1, run=stopped)
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    (aside,) = tmp_path.glob("best_model.pt.failed-run-*")
    assert torch.load(aside)["val_f1"] == 0.9
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")
    assert not (tmp_path / "results.tsv").exists()  # the stopped run's rows
    assert not (tmp_path / "prize_readiness.tsv").exists()
    # Re-scored while stopped: the next start keeps it.
    _checkpoint(tmp_path / "rescored.pt", val_f1=0.48)
    os.replace(tmp_path / "rescored.pt", tmp_path / "best_model.pt")
    result = {"is_success": False, "val_f1": 0.5}
    assert len(_drive_loop(tmp_path, monkeypatch, 1, result=result)) == 1
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.48


def test_a_repeated_stop_does_not_cut_the_settle_short(tmp_path, monkeypatch):
    """Ctrl-C pressed again while the loop settles a stopped run: the second
    handler exited inside the first one's settle, leaving the stopped run's rows
    in results.tsv and prize_readiness.tsv. It now only kills the run."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    promote = _promoting_run(tmp_path, result=False)
    undo = loop._undo_promotion_rows

    def undo_while_stopped_again(before):
        loop.signal_handler(2, None)
        return undo(before)

    def stopped(command, log):
        promote(command, log)
        loop.signal_handler(15, None)

    monkeypatch.setattr(loop, "_undo_promotion_rows", undo_while_stopped_again)
    with pytest.raises(SystemExit):
        _drive_loop(tmp_path, monkeypatch, 1, run=stopped)
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    assert not (tmp_path / "results.tsv").exists()
    assert not (tmp_path / "prize_readiness.tsv").exists()
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")


_TRAINING = "import time\ntime.sleep(120)\n"


def _training_run(directory, command=None, own=False):
    """A process that looks to /proc like a training run working in directory;
    own: a session leader, as the loop's supervisor starts its runs."""
    script = directory / "scripts" / "training" / "train.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(_TRAINING)
    command = command or [
        sys.executable,
        "-u",
        "scripts/training/train.py",
        "--config",
        "config_temp.json",
    ]
    run = subprocess.Popen(command, cwd=directory, start_new_session=own)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            if b"train.py" in Path(f"/proc/{run.pid}/cmdline").read_bytes():
                break
        except FileNotFoundError:
            pass
        time.sleep(0.02)
    return run


def _end(*runs):
    for run in runs:
        run.kill()
        run.wait()


needs_proc = pytest.mark.skipif(
    not Path("/proc/self/cwd").exists(), reason="reads /proc"
)


@needs_proc
def test_the_loop_will_not_start_beside_a_training_run_it_does_not_supervise(
    tmp_path, monkeypatch, capsys
):
    """A loop killed without its handler (SIGKILL, a closed terminal) leaves its
    run going in a session of its own. The watchdog's restart then released the
    hold and started a cycle beside a run that could still replace
    best_model.pt and write run_result.json."""
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    os.link(tmp_path / "best_model.pt", tmp_path / ".best_model.pt.held")
    elsewhere = tmp_path / "other_checkout"
    elsewhere.mkdir()
    runs = []
    try:
        runs.append(_training_run(tmp_path))
        runs.append(_training_run(elsewhere))
        # Absolute path, same checkout: it writes the same files.
        absolute = tmp_path / "scripts" / "training" / "train.py"
        runs.append(_training_run(tmp_path, [sys.executable, str(absolute)]))
        assert _drive_loop(tmp_path, monkeypatch, cycles=1) == []
        out = capsys.readouterr().out
        assert "Not starting" in out
        assert f"PID {runs[0].pid} (started by hand" in out
        assert f"PID {runs[2].pid} (" in out
        assert f"PID {runs[1].pid} (" not in out
        assert "kill -TERM" in out and "watchdog tries again" in out
        # The hold waits for the operator or the run's end, untouched.
        assert os.path.samefile(
            tmp_path / "best_model.pt", tmp_path / ".best_model.pt.held"
        )
    finally:
        _end(*runs)
    # Once it has ended, the loop starts (and releases the unchanged hold).
    result = {"is_success": False, "val_f1": 0.5}
    assert len(_drive_loop(tmp_path, monkeypatch, 1, result=result)) == 1
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")


@needs_proc
def test_an_editor_on_the_training_script_is_not_a_run(tmp_path, monkeypatch):
    """`tail -f`, an editor or a pager open on train.py named it among its
    arguments, and kept the loop from starting for as long as it stayed open."""
    ExperimentConfig().save(tmp_path / "config.json")
    viewer = _training_run(tmp_path, ["tail", "-f", "scripts/training/train.py"])
    try:
        result = {"is_success": False, "val_f1": 0.5}
        assert len(_drive_loop(tmp_path, monkeypatch, 1, result=result)) == 1
    finally:
        _end(viewer)


@needs_proc
def test_a_loops_run_past_any_cycles_timeout_is_stopped(tmp_path, monkeypatch, capsys):
    """Its supervisor died with the loop, and with it the run's timeout: a run
    hung at its end (wandb.finish) kept every later start refused. A loop's own
    run (a session leader) past the longest cycle's timeout is stopped, as the
    supervisor would have; a run started by hand never is."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    monkeypatch.setattr(loop, "LONGEST_RUN_SECONDS", -1)  # every run is past it
    own = _training_run(tmp_path, own=True)
    by_hand = _training_run(tmp_path)
    try:
        assert _drive_loop(tmp_path, monkeypatch, cycles=1) == []
        out = capsys.readouterr().out
        assert f"PID {own.pid} (started by a loop or ablation" in out
        assert "stopped now" in out
        assert own.wait(timeout=10) == -signal.SIGTERM
        assert by_hand.poll() is None  # left to the operator
    finally:
        _end(own, by_hand)


@pytest.mark.parametrize("ignored", [False, True])
def test_a_closed_terminal_stops_the_loop_like_stop_sh(tmp_path, monkeypatch, ignored):
    """SIGHUP ended a loop run in a terminal at once, leaving its run going;
    under nohup (start.sh) it is ignored, and stays so."""
    ExperimentConfig().save(tmp_path / "config.json")
    real_signal = signal.signal
    previous = real_signal(signal.SIGHUP, signal.SIG_IGN if ignored else signal.SIG_DFL)
    registered: list = []
    try:
        result = {"is_success": False, "val_f1": 0.5}
        _drive_loop(tmp_path, monkeypatch, 1, result=result, signals=registered)
    finally:
        real_signal(signal.SIGHUP, signal.SIG_DFL if previous is None else previous)
    assert signal.SIGTERM in registered and signal.SIGINT in registered
    assert (signal.SIGHUP in registered) is not ignored


class _ClosedTerminal:
    """A terminal after a hangup: it is still one, and every write fails."""

    def isatty(self):
        return True

    def write(self, text):
        raise OSError(5, "Input/output error")

    def flush(self):
        raise OSError(5, "Input/output error")


@pytest.mark.parametrize("recording", [False, True])
def test_a_hangup_moves_the_loops_output_off_the_closed_terminal(
    tmp_path, monkeypatch, recording
):
    """The handler's first message to the closed terminal raised EIO before it
    stopped the run or settled the cycle; during a cycle's recording the error
    broke the recording itself. Its output now goes to autoresearch.out."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdout", _ClosedTerminal())
    monkeypatch.setattr(sys, "stderr", _ClosedTerminal())
    stopped = []
    monkeypatch.setattr(
        loop, "supervisor", SimpleNamespace(stop=lambda: stopped.append(1))
    )
    for key, value in {"active": recording, "signal": None, "stopping": False}.items():
        monkeypatch.setitem(loop.STOP_DEFERRED, key, value)
    if recording:
        loop.signal_handler(signal.SIGHUP, None)  # deferred: the cycle goes on
        print("- **Result**: recorded")  # the recording's own output
        assert loop.STOP_DEFERRED["signal"] == signal.SIGHUP and not stopped
    else:
        with pytest.raises(SystemExit) as exited:
            loop.signal_handler(signal.SIGHUP, None)
        assert exited.value.code == 0 and stopped == [1]
    sys.stdout.flush()
    output = (tmp_path / "autoresearch.out").read_text()
    assert f"Caught signal {int(signal.SIGHUP)}" in output
    if recording:
        assert "recorded" in output


def test_a_hold_left_by_a_killed_loop_is_the_operators_call(
    tmp_path, monkeypatch, capsys
):
    """Killed mid-cycle (no handler ran), the loop cannot tell whether that run
    or the operator changed best_model.pt since, so it does not start and says
    how to keep either; it changes nothing."""
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    os.link(tmp_path / "best_model.pt", tmp_path / ".best_model.pt.held")
    _checkpoint(tmp_path / "candidate.pt", val_f1=0.9)
    os.replace(tmp_path / "candidate.pt", tmp_path / "best_model.pt")
    assert _drive_loop(tmp_path, monkeypatch, 1) == []
    out = capsys.readouterr().out
    assert "Not starting: .best_model.pt.held remains" in out
    assert "rm .best_model.pt.held" in out and "mv .best_model.pt.held" in out
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.9
    assert os.path.lexists(tmp_path / ".best_model.pt.held")


@pytest.mark.parametrize(
    "kind", ["linked_best", "linked_hold", "dangling_hold", "fifo", "missing_best"]
)
def test_restart_preserves_ambiguous_hold(tmp_path, monkeypatch, kind):
    """A link to the only remaining checkpoint must not trigger its removal."""
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    best = tmp_path / "best_model.pt"
    held = tmp_path / ".best_model.pt.held"
    if kind in {"linked_best", "missing_best"}:
        _checkpoint(held)
        if kind == "linked_best":
            best.symlink_to(held.name)
    elif kind == "fifo":
        os.mkfifo(held)
        best.hardlink_to(held)
    else:
        _checkpoint(best)
        held.symlink_to(best.name if kind == "linked_hold" else "missing.pt")

    before = {path: path.lstat() for path in (best, held) if os.path.lexists(path)}
    reason = loop.leftover_hold()
    assert reason and ".best_model.pt.held" in reason
    assert "rm .best_model.pt.held" not in reason
    assert "mv .best_model.pt.held" not in reason
    if kind == "missing_best":
        assert not os.path.lexists(best)
    for path, original in before.items():
        assert os.path.samestat(path.lstat(), original)


@pytest.mark.parametrize("when", ["before_link", "at_link", "no_incumbent"])
@pytest.mark.parametrize("dangling", [False, True])
def test_late_hold_stops_cycle_before_launch(tmp_path, monkeypatch, when, dangling):
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    best = tmp_path / loop.INCUMBENT
    held = tmp_path / loop.INCUMBENT_HELD
    if when != "no_incumbent":
        _checkpoint(best)
    before = best.read_bytes() if best.exists() else None
    link = os.link
    hold = loop.hold_incumbent

    def intervene():
        if dangling:
            held.symlink_to("missing.pt")
        else:
            held.write_bytes(b"operator checkpoint")

    def before_link(trial_config):
        intervene()
        return hold(trial_config)

    def at_link(*args, **kwargs):
        intervene()
        return link(*args, **kwargs)

    if when == "at_link":
        monkeypatch.setattr(loop.os, "link", at_link)
    else:
        monkeypatch.setattr(loop, "hold_incumbent", before_link)
    commands = []
    _drive_loop(tmp_path, monkeypatch, 1, commands=commands)
    assert commands == []
    if dangling:
        assert held.readlink() == Path("missing.pt")
    else:
        assert held.read_bytes() == b"operator checkpoint"
    assert (best.read_bytes() if best.exists() else None) == before
    assert not loop.CYCLE_HOLD["active"]
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "Stopped before cycle" in log and held.name in log


@pytest.mark.parametrize("mode", ["no_incumbent", "link_failed", "hold_replaced"])
@pytest.mark.parametrize("failed", [False, True])
def test_settlement_preserves_unowned_hold(tmp_path, monkeypatch, mode, failed):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    best = tmp_path / loop.INCUMBENT
    held = tmp_path / loop.INCUMBENT_HELD
    if mode != "no_incumbent":
        best.write_bytes(b"incumbent")
    if mode == "link_failed":

        def no_link(*args):
            raise OSError("hard links not supported")

        monkeypatch.setattr(loop.os, "link", no_link)
    token = loop.hold_incumbent({})
    if mode == "hold_replaced":
        best.unlink()
        best.write_bytes(b"candidate")
        held.unlink()
    held.write_bytes(b"unrelated")
    note = loop.settle_incumbent(token, failed=failed)
    assert held.read_bytes() == b"unrelated"
    if mode == "hold_replaced":
        assert best.read_bytes() == b"candidate"
        assert note and held.name in note
        assert not list(tmp_path.glob("best_model.pt.failed-run-*"))


def test_late_hold_preserves_previous_result_before_trial(tmp_path, monkeypatch):
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / loop.INCUMBENT)
    result = tmp_path / loop.RUN_RESULT
    result.write_bytes(b"previous run")
    validate = loop.validate_training_checkpoint_writes

    def intervene(*args, **kwargs):
        validate(*args, **kwargs)
        (tmp_path / loop.INCUMBENT_HELD).write_bytes(b"other work")

    monkeypatch.setattr(loop, "validate_training_checkpoint_writes", intervene)
    assert not _drive_loop(tmp_path, monkeypatch, 1)
    assert result.read_bytes() == b"previous run"
    assert not (tmp_path / "recent_configs.json").exists()


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize(
    "change", ["same_size", "truncate", "read_error", "during_hash"]
)
def test_changed_held_bytes_preserved(tmp_path, monkeypatch, failed, change):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    best, held = Path(loop.INCUMBENT), Path(loop.INCUMBENT_HELD)
    best.write_bytes(b"a" * (2**20 + 1))
    token = loop.hold_incumbent({})
    best.unlink()
    best.write_bytes(b"candidate")
    rows = Path("results.tsv")
    rows.write_bytes(b"promotion")
    if change == "same_size":
        info = held.stat()
        with held.open("r+b") as stream:
            stream.seek(-1, os.SEEK_END)
            stream.write(b"b")
        os.utime(held, ns=(info.st_atime_ns, info.st_mtime_ns))
    elif change == "truncate":
        held.write_bytes(b"")
    else:
        read = hashlib.file_digest

        def intervene(stream, digest):
            if change == "read_error":
                raise OSError("unreadable")
            observed = read(stream, digest)
            held.write_bytes(b"changed during verification")
            return observed

        monkeypatch.setattr(hashlib, "file_digest", intervene)

    note = loop.settle_incumbent(token, failed=failed)
    assert note and held.name in note
    assert best.read_bytes() == b"candidate"
    assert held.exists() and rows.read_bytes() == b"promotion"
    assert not list(tmp_path.glob("best_model.pt.failed-run-*"))


def test_incumbent_changes_during_initial_digest(tmp_path, monkeypatch):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    best = Path(loop.INCUMBENT)
    best.write_bytes(b"original")
    read = hashlib.file_digest

    def intervene(stream, digest):
        observed = read(stream, digest)
        best.write_bytes(b"changed")
        return observed

    monkeypatch.setattr(hashlib, "file_digest", intervene)
    with pytest.raises(OSError, match="changed while hashing"):
        loop.hold_incumbent({})
    assert not Path(loop.INCUMBENT_HELD).exists()
    assert not loop.CYCLE_HOLD["active"]


def test_edit_through_shared_incumbent_keeps_hold(tmp_path, monkeypatch):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    best = Path(loop.INCUMBENT)
    best.write_bytes(b"original")
    token = loop.hold_incumbent({})
    best.write_bytes(b"edited")
    note = loop.settle_incumbent(token, failed=True, promotion_reported=True)
    assert loop.INCUMBENT_HELD in note
    assert best.samefile(loop.INCUMBENT_HELD)


def test_held_bytes_change_reported_after_failed_promotion(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    best = _checkpoint(tmp_path / "best_model.pt")
    digest = hashlib.sha256(best.read_bytes()).hexdigest()
    held = tmp_path / ".best_model.pt.held"
    promote = _promoting_run(tmp_path, returncode=1)

    def run(command, log):
        done = promote(command, log)
        held.write_bytes(b"changed in place")
        return done

    _drive_loop(tmp_path, monkeypatch, 1, run=run)
    assert torch.load(best)["val_f1"] == 0.9
    assert held.read_bytes() == b"changed in place"
    assert held.name in next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    record = json.loads((tmp_path / "cycles.jsonl").read_text())
    assert record["status"] == "CRASHED" and record["incumbent_sha256"] == digest


@pytest.mark.parametrize("in_place", [False, True])
def test_hold_replaced_while_moving_failed_checkpoint(tmp_path, monkeypatch, in_place):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    best = tmp_path / loop.INCUMBENT
    held = tmp_path / loop.INCUMBENT_HELD
    best.write_bytes(b"incumbent")
    token = loop.hold_incumbent({})
    best.unlink()
    best.write_bytes(b"candidate")
    replace = os.replace

    def intervene(src, dst):
        replace(src, dst)
        if src == loop.INCUMBENT:
            if not in_place:
                held.unlink()
            held.write_bytes(b"other work")

    monkeypatch.setattr(loop.os, "replace", intervene)
    note = loop.settle_incumbent(token, failed=True)
    assert not best.exists()
    assert held.read_bytes() == b"other work"
    (aside,) = tmp_path.glob("best_model.pt.failed-run-*")
    assert aside.read_bytes() == b"candidate"
    assert held.name in note and aside.name in note


def test_a_hold_of_an_unchanged_incumbent_is_released(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    os.link(tmp_path / "best_model.pt", tmp_path / ".best_model.pt.held")
    result = {"is_success": False, "val_f1": 0.5}
    assert len(_drive_loop(tmp_path, monkeypatch, 1, result=result)) == 1
    assert not os.path.lexists(tmp_path / ".best_model.pt.held")


def test_a_failed_run_that_wrote_the_first_incumbent_leaves_none(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    _drive_loop(tmp_path, monkeypatch, 1, run=_promoting_run(tmp_path, returncode=1))
    assert not (tmp_path / "best_model.pt").exists()
    (aside,) = tmp_path.glob("best_model.pt.failed-run-*")
    assert torch.load(aside)["val_f1"] == 0.9
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "there was none before it" in log
    assert not (tmp_path / "results.tsv").exists()


def test_without_a_hard_link_the_cycle_runs_unheld(tmp_path, monkeypatch, capsys):
    """Where the filesystem refuses a hard link, a failed run's model stays, as
    before the hold existed; the cycle still runs."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")

    def no_link(*args):
        raise OSError("hard links not supported")

    monkeypatch.setattr(loop.os, "link", no_link)
    _drive_loop(tmp_path, monkeypatch, 1, run=_promoting_run(tmp_path, returncode=1))
    assert "could not hold best_model.pt" in capsys.readouterr().out
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.9
    assert not list(tmp_path.glob("best_model.pt.failed-run-*"))


def test_a_tracking_error_at_the_end_of_a_run_is_not_a_failed_run(monkeypatch, capsys):
    from scripts import wandb_tracking

    def finish():
        raise RuntimeError("upload failed")

    monkeypatch.setitem(sys.modules, "wandb", SimpleNamespace(finish=finish))
    wandb_tracking.finish_run(object())
    assert (
        "wandb.finish failed (RuntimeError: upload failed)" in capsys.readouterr().out
    )


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


def _scratch_repo(tmp_path, monkeypatch):
    """A repository of its own: no locator variables inherited from a hook that
    may be running these tests, no global or system git config."""
    for name in (
        "GIT_DIR",
        "GIT_INDEX_FILE",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_PREFIX",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "loop@example.com")
    _git(tmp_path, "config", "user.name", "loop")
    names = ["config.json", "best_model.pt", "autoresearch_history.json", "work.py"]
    for name in names:
        (tmp_path / name).write_text("before\n")
    (tmp_path / "reports" / "figures").mkdir(parents=True)
    (tmp_path / "reports" / "figures" / "plot.svg").write_text("before\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "start")
    for name in names:
        (tmp_path / name).write_text("after\n")
    (tmp_path / "reports" / "figures" / "plot.svg").write_text("after\n")
    _git(tmp_path, "add", "work.py")  # the operator's staged work...
    (tmp_path / "work.py").write_text("after, and more\n")  # ...partly staged
    monkeypatch.chdir(tmp_path)


def test_a_promotion_commits_only_the_loops_files(tmp_path, monkeypatch):
    """`git add ... && git commit` committed the whole index: on 2026-04-25 a
    promotion commit carried a staged 248-line vesuvius_loader.py change, and
    35 of 50 carried reports/figures/, which the loop does not write."""
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    assert loop.commit_promotion("DAY SHIFT: lr_0.001 improved model") is True
    committed = _git(tmp_path, "show", "--name-only", "--format=%s", "HEAD").split()
    assert committed[-3:] == [
        "autoresearch_history.json",
        "best_model.pt",
        "config.json",
    ]
    assert "work.py" not in committed and "reports/figures/plot.svg" not in committed
    # The operator's work is as it was: staged part staged, the rest not.
    assert _git(tmp_path, "diff", "--cached", "--name-only").split() == ["work.py"]
    assert _git(tmp_path, "show", ":work.py") == "after\n"
    assert "work.py" in _git(tmp_path, "diff", "--name-only").split()


@pytest.mark.parametrize(
    "name", ["config.json", "best_model.pt", "autoresearch_history.json"]
)
@pytest.mark.parametrize("change", ["partial", "delete", "reject_hook"])
def test_loop_preserves_staged_promotion_paths(tmp_path, monkeypatch, name, change):
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    path = tmp_path / name
    if change == "delete":
        _git(tmp_path, "rm", "--cached", "--", name)
    else:
        path.write_text("operator's staged version\n")
        _git(tmp_path, "add", "--", name)
        path.write_text("after\n")
    if change == "reject_hook":
        hook = tmp_path / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\ntouch hook-ran\nexit 1\n")
        hook.chmod(0o755)

    index = _git(tmp_path, "write-tree")
    head = _git(tmp_path, "rev-parse", "HEAD")
    failure = loop.commit_promotion("improved model")
    assert _git(tmp_path, "write-tree") == index
    assert _git(tmp_path, "rev-parse", "HEAD") == head
    assert not (tmp_path / "hook-ran").exists()
    assert failure == f"staged changes to {name}"
    for filename in loop.PROMOTION_FILES:
        assert (tmp_path / filename).read_text() == "after\n"


@pytest.mark.parametrize(
    "code,reason", [(128, "fatal: bad index"), (None, "timed out after 30 s")]
)
def test_failed_promotion_index_check_stops_before_add(monkeypatch, code, reason):
    import run_autoresearch_loop as loop

    calls = []

    def fail(*args, **kwargs):
        calls.append(args[0])
        return code, reason

    monkeypatch.setattr(loop, "_run_git", fail)
    failure = loop.commit_promotion("improved model")
    assert calls == ["diff"]
    assert reason in failure


def test_promotion_index_check_logs_uncommitted_improvement(tmp_path, monkeypatch):
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    _git(tmp_path, "add", "config.json")
    index = _git(tmp_path, "write-tree")
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    (tmp_path / "autoresearch_history.json").write_text("{}")
    _drive_loop(
        tmp_path,
        monkeypatch,
        1,
        run=_promoting_run(tmp_path),
        commit=loop.commit_promotion,
    )
    assert _git(tmp_path, "write-tree") == index
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "failed (staged changes to config.json)" in log
    assert "promoted on disk but not committed" in log
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.9


def test_promotion_index_check_does_not_mask_add_failure(tmp_path, monkeypatch):
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    (tmp_path / ".git" / "index.lock").touch()
    assert loop.commit_promotion("message").startswith("git add exited 128: fatal:")


def test_a_failed_promotion_commit_names_the_cause_and_unstages(tmp_path, monkeypatch):
    """A failed commit leaves the index as it found it (or the operator's next
    commit would take in the loop's files), and the reason is git's own."""
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text(
        "#!/bin/sh\necho 'error: lint failed' >&2\necho 'cleanup done'\nexit 1\n"
    )
    hook.chmod(0o755)
    failure = loop.commit_promotion("DAY SHIFT: lr_0.001 improved model")
    assert failure.startswith("git commit exited 1: error: lint failed")
    assert _git(tmp_path, "diff", "--cached", "--name-only").split() == ["work.py"]
    assert _git(tmp_path, "log", "--format=%s").split("\n")[0] == "start"


def test_a_hung_git_is_stopped_without_leaving_its_lock(tmp_path, monkeypatch):
    """A SIGKILL at the timeout left .git/index.lock, and every later git
    command, the operator's included, failed until it was removed by hand."""
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nsleep 3\n")
    hook.chmod(0o755)
    code, reason = loop._run_git(
        "commit", "--only", "-m", "hangs", "--", "config.json", timeout=1
    )
    assert code is None and reason == "timed out after 1 s"
    assert not list((tmp_path / ".git").glob("*.lock"))


def _alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().split()[2] not in "ZX"
    except (
        FileNotFoundError,
        ProcessLookupError,
    ):  # gone before the open, or between open and read
        return False


def test_a_process_that_exits_while_its_stat_is_read_is_not_alive(monkeypatch):
    """/proc/PID/stat can open and then fail to read with ESRCH when the process is reaped in between; the
    suite on 2026-11-16 failed here once with ProcessLookupError, after the hook had been killed as intended."""

    def gone(self, *args, **kwargs):
        raise ProcessLookupError(3, "No such process")

    monkeypatch.setattr(Path, "read_text", gone)
    assert _alive(12345) is False


@pytest.mark.parametrize(("state", "alive"), [("S", True), ("Z", False), ("X", False)])
def test_a_zombie_or_dead_process_is_not_alive(monkeypatch, state, alive):
    """A killed hook can linger as a zombie until its parent reaps it; the hung-hook test's wait counts it as gone."""
    line = f"12345 (sleep) {state} 1 12345 12345 0 -1 4194560"
    monkeypatch.setattr(Path, "read_text", lambda self, *args, **kwargs: line)
    assert _alive(12345) is alive


def test_a_hung_hook_does_not_hold_up_the_loop(tmp_path, monkeypatch):
    """Signalling git alone left its hook running with the output pipes open,
    and the last wait for them had no end: the loop hung there, and a stop
    deferred behind it never came. git runs in a process group of its own."""
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\necho $$ > hook.pid\nexec sleep 600\n")
    hook.chmod(0o755)
    started = time.monotonic()
    code, reason = loop._run_git(
        "commit", "--only", "-m", "hangs", "--", "config.json", timeout=1
    )
    assert code is None and reason == "timed out after 1 s"
    assert time.monotonic() - started < 20
    pid = int((tmp_path / "hook.pid").read_text())
    deadline = time.monotonic() + 5
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not _alive(pid)
    assert not list((tmp_path / ".git").glob("*.lock"))


def test_a_stop_delivered_during_a_real_commit_waits_for_it(tmp_path, monkeypatch):
    """The real handler, a real SIGTERM, a real commit with a hook that prints
    and takes a second: the handler runs inside communicate(), which carries on
    (PEP 475), and the commit is made; the stop is kept for the cycle's end."""
    import run_autoresearch_loop as loop

    _scratch_repo(tmp_path, monkeypatch)
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\necho checking\nsleep 1\necho done\n")
    hook.chmod(0o755)
    previous = signal.signal(signal.SIGTERM, loop.signal_handler)
    loop.STOP_DEFERRED.update(active=True, signal=None)
    stop = threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGTERM))
    try:
        stop.start()
        assert loop.commit_promotion("DAY SHIFT: lr_0.001 improved model") is True
        stop.join()
        assert loop.STOP_DEFERRED["signal"] == signal.SIGTERM
    finally:
        stop.cancel()
        signal.signal(signal.SIGTERM, previous)
        loop.STOP_DEFERRED.update(active=False, signal=None)
    subject = _git(tmp_path, "log", "-1", "--format=%s").strip()
    assert subject == "DAY SHIFT: lr_0.001 improved model"


def test_a_failed_promotion_commit_is_recorded(tmp_path, monkeypatch):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)  # not a git repository
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert loop.commit_promotion("message").startswith(
        "cannot check promotion index: git diff exited"
    )
    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    messages = []

    def commit(message):
        messages.append(message)
        return "git commit exited 1: error: hook failed"

    _drive_loop(tmp_path, monkeypatch, 1, run=_promoting_run(tmp_path), commit=commit)
    (message,) = messages
    assert message.startswith("DAY SHIFT: lr_") and message.endswith(
        "improved model to val_f1 0.9"
    )
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert (
        "- **Commit**: failed (git commit exited 1: error: hook failed); "
        "config.json, best_model.pt and autoresearch_history.json are promoted on "
        "disk but not committed.\n- **Result**: Improvement detected" in log
    )


def test_a_stop_during_a_promotions_commit_waits_for_the_cycle_to_be_recorded(
    tmp_path, monkeypatch
):
    """stop.sh landing while a promotion was committed exited inside the
    commit: config.json and best_model.pt promoted, the commit possibly half
    done (the files staged), and no sprint-log entry for the cycle."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    tried, commits = [], []
    promote = _promoting_run(tmp_path)

    def run(command, log):
        tried.append(json.loads((tmp_path / "config_temp.json").read_text()))
        return promote(command, log)

    def commit(message):
        loop.signal_handler(15, None)  # stop.sh, mid-commit
        commits.append(message)
        return True

    with pytest.raises(SystemExit):
        _drive_loop(tmp_path, monkeypatch, 3, run=run, commit=commit)
    assert len(tried) == 1 and len(commits) == 1  # committed; no second cycle
    assert json.loads((tmp_path / "config.json").read_text()) == tried[0]
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.9
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "(SUCCESS)" in log and "Improvement detected" in log
    assert not loop.STOP_DEFERRED["active"]


def test_a_stop_just_after_a_clean_run_does_not_discard_it(tmp_path, monkeypatch):
    """A stop between the run's clean exit and its settle (reading its result,
    or the supervisor's clean-up) settled the run as failed: its model moved
    aside, its rows removed, no entry. The run had ended; it is recorded."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    load = json.load
    stops = []

    def load_and_stop(stream, *args, **kwargs):
        if os.path.basename(getattr(stream, "name", "")) == "run_result.json":
            stops.append(True)
            loop.signal_handler(15, None)
        return load(stream, *args, **kwargs)

    monkeypatch.setattr(loop.json, "load", load_and_stop)
    with pytest.raises(SystemExit):
        _drive_loop(tmp_path, monkeypatch, 3, run=_promoting_run(tmp_path))
    assert stops == [True]
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.9
    assert not list(tmp_path.glob("best_model.pt.failed-run-*"))
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert log.count("## Cycle") == 1 and "(SUCCESS)" in log


def test_a_stop_while_a_cycle_is_recorded_keeps_its_entry(tmp_path, monkeypatch):
    """The same for a cycle that is not promoted: its family decay and its
    entry are written, then the loop stops."""
    import run_autoresearch_loop as loop

    ExperimentConfig().save(tmp_path / "config.json")
    (tmp_path / "autoresearch_history.json").write_text(json.dumps({"lr": 2.0}))
    save_history = loop.save_history

    def stopped_while_saving(counts):
        loop.signal_handler(15, None)
        save_history(counts)

    monkeypatch.setattr(loop, "save_history", stopped_while_saving)
    result = {"is_success": False, "val_f1": 0.5}
    with pytest.raises(SystemExit):
        _drive_loop(tmp_path, monkeypatch, 3, result=result)
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert log.count("## Cycle") == 1 and "(REVERTED)" in log
    history = json.loads((tmp_path / "autoresearch_history.json").read_text())
    assert history["lr"] == pytest.approx(1.9)  # decayed once


def test_a_blocked_promotion_is_recorded_in_the_sprint_log(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    result = {"is_success": False, "val_f1": 0.5, "promotion_blocked": "why"}
    _drive_loop(tmp_path, monkeypatch, cycles=1, result=result)
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "REVERTED" in log and "Promotion blocked: why" in log


def test_a_baseline_with_no_tweak_under_the_vram_cap_ends_without_logging(
    tmp_path, monkeypatch, capsys
):
    """The watchdog restarts an ended loop every few minutes, so the reason goes to
    stdout (like "Not starting"), not into the sprint log once per restart."""
    ExperimentConfig(batch_size=24).save(tmp_path / "config.json")  # scores 3.0
    launched = _drive_loop(tmp_path, monkeypatch, cycles=1)
    assert launched == []
    assert (
        "No tweak differs from the baseline within VRAM cap" in capsys.readouterr().out
    )
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "VRAM cap" not in log


def test_the_benchmark_leaves_the_depth_to_predict(tmp_path, monkeypatch):
    """predict.py centres the checkpoint's window in its depth band on the
    checkpoint's own volumes (the benchmark volume is the validation fragment),
    else in the volume's depth, so the loop passes no --z."""
    ExperimentConfig().save(tmp_path / "config.json")
    commands: list = []
    _drive_loop(tmp_path, monkeypatch, cycles=5, commands=commands)
    benchmarks = [c for c in commands if "scripts/inference/predict.py" in c]
    assert len(benchmarks) == 1 and "--z" not in benchmarks[0]


@pytest.mark.parametrize(
    "warm_start, line",
    [
        (
            {"loaded": 0, "model_tensors": 288, "reason": "no best_model.pt"},
            "- **Warm start**: 0 of the model's 288 tensors from best_model.pt "
            "(no best_model.pt)\n",
        ),
        (
            {"loaded": 280, "model_tensors": 288, "reason": None},
            "- **Warm start**: 280 of the model's 288 tensors from best_model.pt\n",
        ),
        ({"loaded": 288, "model_tensors": 288, "reason": None}, None),
        (None, None),  # a run_result.json from before the record
        ("malformed", None),
        ({"loaded": "0", "model_tensors": 288}, None),
        ({"loaded": True, "model_tensors": 288}, None),
    ],
)
def test_a_run_that_did_not_start_wholly_from_the_incumbent_is_logged(
    tmp_path, monkeypatch, capsys, warm_start, line
):
    """Such a run reverts like any other, so its entry read as an ordinary
    non-improvement."""
    ExperimentConfig().save(tmp_path / "config.json")
    result = {"is_success": False, "val_f1": 0.5}
    if warm_start is not None:
        result["warm_start"] = warm_start
    _drive_loop(tmp_path, monkeypatch, cycles=1, result=result)
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "(REVERTED)" in log
    out = capsys.readouterr().out
    if line is None:
        assert "Warm start" not in log and "Warm start" not in out
    else:
        assert line in log
        assert "Warm start: " + line.split(": ", 1)[1].rstrip("\n") + "." in out


def test_skipped_updates_reach_the_sprint_log(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    result = {"is_success": False, "val_f1": 0.5, "skipped_updates": 3}
    _drive_loop(tmp_path, monkeypatch, cycles=1, result=result)
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "- **Skipped updates**: 3" in log


# --- depth band ---------------------------------------------------------------


@pytest.mark.parametrize(
    "band", [[17], [17, 17], [-1, 30], [17.0, 43], [30, 17], [True, 40], [17, 30]]
)
def test_a_malformed_or_too_narrow_depth_band_is_refused(band):
    # [17, 30] is narrower than the default num_layers (24).
    with pytest.raises(ValueError, match="depth_band"):
        ExperimentConfig(depth_band=band)


@pytest.mark.parametrize("band", [[0, 16], [3, 19]])
def test_a_band_whose_widened_read_cannot_hold_the_context_is_refused(band):
    """[0, 16] fits the 16-slice window but not the 24-slice read (clamped at 0),
    which the dataset would refuse on every cycle."""
    with pytest.raises(ValueError, match="context"):
        ExperimentConfig(num_layers=16, depth_band=band)
    ExperimentConfig(num_layers=16, depth_band=[4, 20])  # 0-24 holds it


def test_the_depth_band_round_trips_and_names_the_protocol(tmp_path):
    config = ExperimentConfig(num_layers=16, depth_band=(17, 43))
    config.save(tmp_path / "config.json")
    loaded = ExperimentConfig.load(tmp_path / "config.json")
    assert loaded.depth_band == [17, 43]
    assert promotion.validation_protocol(None) == "seeded-sample-400-v3"
    assert promotion.validation_protocol(loaded.depth_band) == (
        "seeded-sample-400-v3+z17-43"
    )


def test_an_incumbent_scored_on_the_ink_only_sample_must_be_rescored(tmp_path):
    band = [1, 27]
    v2 = promotion.validation_protocol(band, base=promotion.INK_ONLY_PROTOCOL)
    path = _checkpoint(tmp_path / "best_model.pt", val_protocol=v2)
    with pytest.raises(promotion.IncumbentUnavailable, match="--update-stored"):
        promotion.read_incumbent(str(path), promotion.validation_protocol(band))


def test_an_incumbent_scored_on_the_whole_depth_is_not_comparable(tmp_path):
    path = _checkpoint(tmp_path / "best_model.pt")  # the current protocol, whole depth
    banded = promotion.validation_protocol([17, 43])
    with pytest.raises(promotion.IncumbentUnavailable, match=r"\+z17-43"):
        promotion.read_incumbent(str(path), banded)[0]
    promote, _, reason = train.promotion_decision(
        0.9,
        2.0,
        submittable=True,
        enforce_prize_gates=True,
        validation_complete=True,
        incumbent_path=str(path),
        protocol=banded,
    )
    assert not promote and "re-score" in reason
    _checkpoint(path, val_protocol=banded)
    assert promotion.read_incumbent(str(path), banded)[0] == 0.47


def test_the_loop_will_not_start_until_the_incumbent_is_scored_in_the_band(
    tmp_path, monkeypatch, capsys
):
    ExperimentConfig(num_layers=16, depth_band=[17, 43]).save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    assert _drive_loop(tmp_path, monkeypatch, cycles=1) == []
    out = capsys.readouterr().out
    assert "Not starting" in out and "seeded-sample-400-v3+z17-43" in out


def test_an_invalid_config_band_is_a_clear_refusal_not_a_crash(
    tmp_path, monkeypatch, capsys
):
    config = ExperimentConfig().__dict__ | {"depth_band": [17, 30]}
    config["auxiliary_config"] = None
    (tmp_path / "config.json").write_text(json.dumps(config))
    assert _drive_loop(tmp_path, monkeypatch, cycles=1) == []
    assert "Not starting: depth_band [17, 30]" in capsys.readouterr().out


def _validation_png(tmp_path):
    import hashlib

    from PIL import Image

    path = tmp_path / "inklabels.png"
    Image.fromarray(np.full((4, 4), 255, dtype=np.uint8)).save(path)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_validation_image_is_decoded_only_with_its_recorded_digest(tmp_path):
    from vesuvius_autoresearch.core import vesuvius_loader

    path, digest = _validation_png(tmp_path)
    assert np.all(vesuvius_loader._read_validation_image(path, digest) == 1)
    with pytest.raises(RuntimeError, match="validation image changed while read"):
        vesuvius_loader._read_validation_image(path, "0" * 64)
    # An image absent when the inputs were fingerprinted, present when read.
    with pytest.raises(RuntimeError, match="validation image changed while read"):
        vesuvius_loader._read_validation_image(path, None)


def test_a_fingerprinted_validation_image_cannot_be_passed_over(tmp_path):
    from vesuvius_autoresearch.core import vesuvius_loader

    _, digest = _validation_png(tmp_path)
    assert vesuvius_loader._read_validation_image(None, None) is None
    with pytest.raises(RuntimeError, match="selected validation image is missing"):
        vesuvius_loader._read_validation_image(None, digest)


def test_a_validation_image_is_read_within_the_fingerprint_s_byte_cap(
    tmp_path, monkeypatch
):
    from vesuvius_autoresearch.core import vesuvius_loader

    path, digest = _validation_png(tmp_path)
    monkeypatch.setattr(vesuvius_loader, "MAX_VALIDATION_IMAGE_BYTES", 8)
    with pytest.raises(ValueError, match="exceeds 8 bytes"):
        vesuvius_loader._read_validation_image(path, digest)


# --- the validation scoring pair, on its own ---------------------------------------------------------------------


def test_the_scoring_pair_must_be_the_batchs_own_size():
    batch = torch.zeros(2, 1, 4, 8, 8)
    small = torch.full((2, 1, 4, 4), 0.5)
    with pytest.raises(ValueError, match=r"shape \(2, 1, 8, 8\)"):
        train._validation_scoring_tensors(batch, small, small.clone())


def test_a_saturated_half_precision_probability_is_scored_as_float32():
    # Under autocast the probabilities can come back float16, and a confident pixel's sigmoid rounds to exactly 1.
    batch = torch.zeros(2, 1, 4, 8, 8)
    probabilities = torch.ones(2, 1, 8, 8, dtype=torch.float16)
    probabilities[0, 0, 0, 0] = 0.0
    prob, target = train._validation_scoring_tensors(
        batch, probabilities, torch.ones(2, 8, 8)
    )
    assert prob.dtype == torch.float32 and prob.max() == 1.0 and prob.min() == 0.0
    assert tuple(target.shape) == (2, 1, 8, 8)


def test_an_incomplete_validation_sample_names_its_failed_batches(tmp_path):
    path = _checkpoint(tmp_path / "best_model.pt")
    assert _decide(path, complete=False) == (
        False,
        0.47,
        "the validation sample is incomplete (failed batches)",
    )


@pytest.mark.parametrize(
    "kind", ["foundation", "alias", "symlink", "dangling", "hardlink"]
)
def test_unsafe_stale_result_stops_before_cycle(tmp_path, monkeypatch, kind, capsys):
    result = tmp_path / "run_result.json"
    weights = tmp_path / "foundation.pt"
    config = ExperimentConfig()
    if kind in {"foundation", "alias"}:
        result.write_bytes(b"weights")
        if kind == "alias":
            weights.symlink_to(result)
        config.foundation_model_path = str(weights if kind == "alias" else result)
    else:
        if kind != "dangling":
            weights.write_bytes(b"weights")
        if kind == "hardlink":
            result.hardlink_to(weights)
        else:
            result.symlink_to(weights)
    config.save(tmp_path / "config.json")
    before = result.lstat()
    commands = []
    _drive_loop(tmp_path, monkeypatch, 1, commands=commands)

    assert result.lstat().st_ino == before.st_ino
    if kind != "dangling":
        assert result.read_bytes() == b"weights"
    assert not commands
    assert "run_result.json" in capsys.readouterr().out
    for name in ("config_temp.json", "recent_configs.json", "cycles.jsonl"):
        assert not (tmp_path / name).exists()


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
def test_linked_cycle_result_cannot_promote(tmp_path, monkeypatch, kind):
    config = ExperimentConfig()
    config.save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({"is_success": True, "val_f1": 0.9}))
    promote = _promoting_run(tmp_path, result=False)

    def link_result(command, log):
        done = promote(command, log)
        result = tmp_path / "run_result.json"
        if kind == "symlink":
            result.symlink_to(previous)
        else:
            result.hardlink_to(previous)
        return done

    commits = []
    _drive_loop(tmp_path, monkeypatch, 1, run=link_result, commit=commits.append)
    assert not commits
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    assert ExperimentConfig.load(tmp_path / "config.json") == config
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "run_result.json is unreadable" in log


def test_stale_success_is_cleared_before_smoke_and_not_credited(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    result = tmp_path / "run_result.json"
    result.write_text(json.dumps({"is_success": True, "val_f1": 0.9}))

    def smoke(command, kwargs):
        assert not result.exists()
        return subprocess.CompletedProcess(command, 0)

    def no_result(command, log):
        return subprocess.CompletedProcess(command, 0)

    commits = []
    launched = _drive_loop(
        tmp_path, monkeypatch, 1, preflight=smoke, run=no_result, commit=commits.append
    )
    assert len(launched) == 1 and not commits
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    assert "wrote no run_result.json" in log


@pytest.mark.parametrize("source", ["replay", "untagged", "ablation", "reverted"])
def test_unrelated_cycle_result_restores_incumbent(tmp_path, monkeypatch, source):
    """Replay an ordinary result after cleanup, even across a failed launch."""
    import run_autoresearch_loop as loop

    config = ExperimentConfig()
    config.save(tmp_path / "config.json")
    _checkpoint(tmp_path / "best_model.pt")
    promote = _promoting_run(tmp_path, result=False)
    commits = []
    launches = []

    def run(command, log):
        launches.append(command)
        done = promote(command, log)
        record = {"is_success": source != "reverted", "val_f1": 0.9}
        first = launches[0]
        if "--cycle_id" in first:
            record["cycle_id"] = first[first.index("--cycle_id") + 1]
        if source == "untagged":
            record.pop("cycle_id", None)
        elif source == "ablation":
            record["ablation_cell_id"] = record.pop("cycle_id", "other")
        Path("run_result.json").write_text(json.dumps(record))
        if len(launches) == 1:
            return subprocess.CompletedProcess(command, 1)
        return done

    def unexpected_rule(*args):
        pytest.fail("unrelated metrics reached replicate-rule promotion")

    monkeypatch.setattr(loop, "replicate_rule_promotion", unexpected_rule)
    _drive_loop(tmp_path, monkeypatch, 2, run=run, commit=commits.append)
    assert len(launches) == 2 and not commits
    first, second = map(json.loads, Path("cycles.jsonl").read_text().splitlines())
    assert second["status"] == "CRASHED" and second["result"] is None
    assert "cycle ID" in second["failure"]
    assert first["cycle_id"] != second["cycle_id"]
    assert torch.load(tmp_path / "best_model.pt")["val_f1"] == 0.47
    assert ExperimentConfig.load(tmp_path / "config.json") == config
    assert not Path("results.tsv").exists()
    assert not Path("prize_readiness.tsv").exists()


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "changed",
        "linked",
        "during_hash",
        "held_link",
        "hardlink",
        "no_digest",
        "flag",
        "contradiction",
    ],
)
def test_unverified_promotion_restores_incumbent(tmp_path, monkeypatch, change):
    """Matching cycle IDs alone do not tie a promotion to the installed model."""
    config = ExperimentConfig()
    config.save(tmp_path / "config.json")
    best = _checkpoint(tmp_path / "best_model.pt")
    before = best.read_bytes()
    promote = _promoting_run(tmp_path)
    commits = []

    def run(command, log):
        done = promote(command, log)
        path = tmp_path / "run_result.json"
        result = json.loads(path.read_text())
        if change == "missing":
            best.unlink()
        elif change == "changed":
            best.write_bytes(b"unrelated checkpoint")
        elif change == "linked":
            other = best.rename(tmp_path / "other.pt")
            best.symlink_to(other)
        elif change == "during_hash":
            read = hashlib.file_digest

            def change_after_read(stream, digest):
                observed = read(stream, digest)
                best.write_bytes(b"changed in place")
                return observed

            monkeypatch.setattr(hashlib, "file_digest", change_after_read)
        elif change == "held_link":
            best.unlink()
            best.symlink_to(tmp_path / ".best_model.pt.held")
        elif change == "hardlink":
            (tmp_path / "other.pt").hardlink_to(best)
        elif change == "contradiction":
            result["is_success"] = False
        elif change == "no_digest":
            result.pop("promoted_sha256", None)
        else:
            result["is_success"] = "false"
        path.write_text(json.dumps(result))
        return done

    _drive_loop(tmp_path, monkeypatch, 1, run=run, commit=commits.append)
    assert not commits
    assert not best.is_symlink() and best.read_bytes() == before
    assert ExperimentConfig.load(tmp_path / "config.json") == config
    assert not (tmp_path / "results.tsv").exists()
    assert not (tmp_path / "prize_readiness.tsv").exists()
    record = json.loads((tmp_path / "cycles.jsonl").read_text())
    assert record["status"] == "CRASHED" and record["result"] is None


def test_missing_first_checkpoint_does_not_leave_promotion_rows(tmp_path, monkeypatch):
    ExperimentConfig().save(tmp_path / "config.json")
    promote = _promoting_run(tmp_path)

    def run(command, log):
        done = promote(command, log)
        (tmp_path / "best_model.pt").unlink()
        return done

    commits = []
    _drive_loop(tmp_path, monkeypatch, 1, run=run, commit=commits.append)
    assert not commits and not (tmp_path / "best_model.pt").exists()
    assert not (tmp_path / "results.tsv").exists()
    assert not (tmp_path / "prize_readiness.tsv").exists()
