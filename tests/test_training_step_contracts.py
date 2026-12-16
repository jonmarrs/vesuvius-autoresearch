"""What one training step optimises and what validation reports.

Before 2026-10-12: UA-MT's student and teacher saw independently augmented
views, so its pixel-wise consistency compared misaligned images; the
connected-component and critical-component metrics raised on every 2D patch and
the wrappers reported 0 (a perfect score); mAP was read under a key villa does
not return; and aug_mode="batchgeneratorsv2" fell back to Albumentations without
a word when unavailable and, when available, skipped the configured scroll
augmentations. See docs/DESIGN_ARCHITECTURE_REVIEW_2026-10-12_TRAINING_STEP.md.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "training"))

import train  # noqa: E402

from scripts.training.config import ExperimentConfig  # noqa: E402

H = W = 32


def _bar_batch(batch=6, channels=2, depth=8):
    yy, xx = torch.meshgrid(torch.arange(H), torch.arange(W), indexing="ij")
    bar = ((xx < 8) & (yy < 20)).float()  # asymmetric under flips and rotations
    return bar.expand(batch, channels, depth, H, W).clone()


# --- UA-MT --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("unlabeled_depth", "compress", "offset"),
    [(24, False, 7), (21, False, 5), (21, True, 5), (16, False, 0)],
)
def test_training_windows_keep_a_full_depth_at_the_shared_offset(
    monkeypatch, unlabeled_depth, compress, offset
):
    config = ExperimentConfig(
        num_layers=16, patch_size=4, disable_augmentation=not compress
    )
    labeled = torch.arange(24.0)[None, None, :, None, None].expand(1, 1, 24, 4, 4)
    unlabeled = labeled[:, :, :unlabeled_depth] + 100

    def highest_offset(low, high):
        assert low == 0 and high == offset + 1
        return high - 1

    monkeypatch.setattr(train.np.random, "randint", highest_offset)
    monkeypatch.setattr(train.np.random, "rand", lambda: 0.9)
    actual, actual_unlabeled = train._training_windows(labeled, unlabeled, config)
    length = 12 if compress else config.num_layers
    expected = labeled[:, :, offset : offset + length]
    if compress:
        expected = torch.nn.functional.interpolate(
            expected, (16, 4, 4), mode="trilinear", align_corners=False
        )
    assert actual.shape == actual_unlabeled.shape == (1, 1, 16, 4, 4)
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(actual_unlabeled - 100, expected)


def test_uamt_student_and_teacher_see_the_same_view():
    config = ExperimentConfig(aug_mode="albumentations", aug_scroll_squeeze_p=1.0)
    x = _bar_batch()
    np.random.seed(0)
    torch.manual_seed(0)
    student, teacher = train.uamt_views(x, 1, config)
    assert torch.equal(student, teacher)
    assert not torch.equal(student, x)  # still an augmented view


# --- per-patch metrics --------------------------------------------------------


def _strokes():
    gt = np.zeros((H, W), bool)
    gt[4:8, 4:28] = True
    gt[20:24, 4:28] = True
    blob = np.zeros((H, W), bool)
    blob[2:30, 2:30] = True
    return gt, blob


def test_connected_component_difference_is_measured_on_2d_patches():
    gt, blob = _strokes()
    assert train.compute_cc_diff(gt, gt) == 0
    assert train.compute_cc_diff(gt, blob) == 1  # was 0: the error was swallowed


def test_a_failing_component_metric_raises_instead_of_scoring_perfect(monkeypatch):
    if not hasattr(train, "compute_cc_official"):
        pytest.skip("villa connected_components metric not importable")

    def broken(*args, **kwargs):
        raise ValueError("Label array must have shape [H, W, D] or [N, H, W, D].")

    monkeypatch.setattr(train, "compute_cc_official", broken)
    gt, blob = _strokes()
    with pytest.raises(ValueError):
        train.compute_cc_diff(gt, blob)


def test_critical_components_report_villa_positive_plus_negative():
    if not hasattr(train, "compute_crit_official"):
        with pytest.raises(RuntimeError, match="unavailable"):
            train.compute_crit_comps(*_strokes())
        return
    gt, blob = _strokes()
    assert train.compute_crit_comps(gt, gt) == 0
    assert train.compute_crit_comps(gt, blob) > 0  # was always 0 ("_total" key)


def test_mean_ap_key_matches_villa():
    gt, _ = _strokes()
    prob = gt.astype(np.float32) * 0.9 + 0.05
    try:
        result = train.compute_mean_ap(gt.astype(np.uint8), prob, ignore_index=0)
    except RuntimeError as exc:
        assert "unavailable" in str(exc)
        return
    assert result["mean_ap"] == pytest.approx(1.0)


# --- augmentation modes -------------------------------------------------------


@pytest.mark.parametrize(
    "field,value",
    [("architecture", "typo"), ("aug_mode", "typo"), ("num_layers", -8)],
)
def test_mutated_training_choices_fail_before_gpu_setup(monkeypatch, field, value):
    config = ExperimentConfig()
    setattr(config, field, value)
    monkeypatch.setattr(
        train.torch,
        "set_float32_matmul_precision",
        lambda *args: pytest.fail("GPU setup before rejecting an unknown recipe"),
    )
    with pytest.raises(ValueError, match=field):
        train.train(config)


@pytest.mark.parametrize("depth", [-8, 0, True, 2.5])
def test_config_refuses_invalid_model_depth(depth):
    with pytest.raises(ValueError, match="num_layers must be a positive integer"):
        ExperimentConfig(num_layers=depth)


def test_model_builder_cannot_silently_construct_gated_unet_for_an_unknown_name(
    monkeypatch,
):
    config = ExperimentConfig()
    settings = train.build_vconfig(config)
    settings.architecture = "resenc_unett"
    monkeypatch.setattr(
        train,
        "InkDetectorOptimized",
        lambda *args: pytest.fail("constructed Gated UNet for another architecture"),
    )
    with pytest.raises(ValueError, match="architecture"):
        train.build_model(config, settings, "cpu")


def test_an_unknown_augmentation_mode_cannot_fall_through_to_albumentations(
    monkeypatch,
):
    config = ExperimentConfig()
    config.aug_mode = "batchgeneratorv2"
    monkeypatch.setattr(
        train,
        "_get_villa_aug",
        lambda *args: pytest.fail("used Albumentations for an unknown mode"),
    )
    with pytest.raises(ValueError, match="aug_mode"):
        train.apply_augmentations(
            _bar_batch(),
            torch.zeros(6, 1, H, W),
            torch.zeros(6, 1, 1, H, W),
            0,
            None,
            config,
        )


@pytest.mark.parametrize("setting", train._VILLA_SCROLL_AUGMENTATIONS)
def test_batchgenerators_cache_tracks_each_pipeline_probability(monkeypatch, setting):
    """Two in-process runs with equal shapes must use their own configured recipe."""
    built = []

    class Pipeline:
        def __init__(self, transforms=()):
            self.offset = sum(getattr(t, "offset", 0) for t in transforms)

        def __call__(self, **sample):
            return {**sample, "image": sample["image"] + self.offset}

    def build(shape):
        built.append(shape)
        return Pipeline()

    def transform(*args, **kwargs):
        return object()

    prefix = "vesuvius.models.augmentation.transforms."
    modules: dict[str, dict[str, object]] = {
        "noise.extranoisetransforms": {
            "BlankRectangleTransform": transform,
            "RicianNoiseTransform": transform,
        },
        "spatial.sheet_compression": {"SheetCompressionTransform": transform},
        "spatial.thick_slice": {"SimulateThickSliceTransform": transform},
        "utils.compose": {"ComposeTransforms": Pipeline},
        "utils.random": {
            "RandomTransform": lambda t, apply_probability: SimpleNamespace(
                offset=apply_probability
            ),
        },
    }
    for name, attributes in modules.items():
        module = ModuleType(prefix + name)
        module.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, prefix + name, module)
    monkeypatch.setattr(train, "create_training_transforms", build)
    monkeypatch.setattr(train, "_bg2_aug_cache", {})
    monkeypatch.setattr(
        train,
        "apply_scroll_specific_3d_augmentations",
        lambda x, ink, fiber, c: (x, ink, fiber),
    )
    config = ExperimentConfig(aug_mode="batchgeneratorsv2")
    x = _bar_batch(batch=2, channels=1)
    for probability in (0.0, 0.25, 0.75, 0.75):
        setattr(config, setting, probability)
        actual, _, _ = train.apply_augmentations(
            x,
            torch.zeros(2, 1, H, W),
            torch.zeros(2, 1, 1, H, W),
            0,
            None,
            config,
        )
        torch.testing.assert_close(actual, x + probability)
    assert len(built) == 3  # the final identical configuration reuses its pipeline


def test_an_unavailable_batchgeneratorsv2_mode_fails_preflight(monkeypatch):
    monkeypatch.setattr(train, "create_training_transforms", None)
    monkeypatch.setattr(train, "TRAINING_TRANSFORMS_IMPORT_ERROR", "No module 'x'")
    config = ExperimentConfig(
        aug_mode="batchgeneratorsv2",
        architecture="gated_unet",
        base_feat=8,
        num_layers=8,
        patch_size=16,
    )
    with pytest.raises(RuntimeError, match="batchgeneratorsv2.*No module 'x'"):
        train.preflight_smoke(config)
    config.aug_mode = "albumentations"
    train.preflight_smoke(config)


class _Identity:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, 0

    def __call__(self, **sample):
        self.calls += 1
        if self.fail:
            raise RuntimeError("Padding size should be less than the input dimension")
        return sample


def _bg2(monkeypatch, transform, **probs):
    x = _bar_batch(batch=2, channels=1, depth=8)
    monkeypatch.setattr(train, "create_training_transforms", lambda shape: transform)
    recipe_key = (
        tuple(x.shape[2:]),
        *(probs.get(name, 0.0) for name in train._VILLA_SCROLL_AUGMENTATIONS),
    )
    monkeypatch.setitem(train._bg2_aug_cache, recipe_key, transform)
    seen = []

    def record(x, ink, fiber, config):
        seen.append(config)
        return x, ink, fiber

    monkeypatch.setattr(train, "apply_scroll_specific_3d_augmentations", record)
    config = ExperimentConfig(aug_mode="batchgeneratorsv2", **probs)
    out = train.apply_augmentations(
        x, torch.zeros(2, 1, H, W), torch.zeros(2, 1, 1, H, W), 1, None, config
    )
    return out, seen


def test_batchgeneratorsv2_still_applies_the_configured_scroll_augmentations(
    monkeypatch,
):
    probs = {
        "aug_scroll_squeeze_p": 0.25,
        "aug_scroll_intensity_drift_p": 0.25,
        "aug_scroll_thick_slice_p": 0.25,  # villa's pipeline applies this one
    }
    (x, ink, fiber), seen = _bg2(monkeypatch, _Identity(), **probs)
    assert len(seen) == 1
    assert seen[0].aug_scroll_squeeze_p == 0.25
    assert seen[0].aug_scroll_intensity_drift_p == 0.25
    assert seen[0].aug_scroll_thick_slice_p == 0.0  # not applied twice
    assert ink.shape == (2, 1, H, W) and fiber.shape == (2, 1, 1, H, W)


def test_batchgeneratorsv2_fallbacks_are_counted(monkeypatch):
    monkeypatch.setitem(train.AUGMENTATION_FALLBACKS, "batchgeneratorsv2", 0)
    transform = _Identity(fail=True)
    _bg2(monkeypatch, transform)
    assert transform.calls == 1
    assert train.AUGMENTATION_FALLBACKS["batchgeneratorsv2"] == 1


# --- TSV logs -----------------------------------------------------------------

REPO = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "dangling", "old_header"])
def test_trainer_log_refuses_links_before_append_or_rotation(tmp_path, kind):
    log = tmp_path / "results.tsv"
    target = tmp_path / "other.tsv"
    original = b"old\n" if kind == "old_header" else b"step\n1\n"
    if kind != "dangling":
        target.write_bytes(original)
    if kind == "hardlink":
        log.hardlink_to(target)
    else:
        log.symlink_to(target)

    with pytest.raises((ValueError, OSError)):
        train.append_tsv_row(str(log), ("step",), [2])
    if kind == "dangling":
        assert not target.exists() and log.is_symlink()
    else:
        assert target.read_bytes() == original and log.samefile(target)
    assert not list(tmp_path.glob("*.until-*.tsv"))


@pytest.mark.parametrize("tail", [b"", b"\npartial row"])
def test_trainer_log_refuses_unterminated_lines(tmp_path, tail):
    log = tmp_path / "prize_readiness.tsv"
    original = b"step" + tail
    log.write_bytes(original)
    with pytest.raises(ValueError, match="line break"):
        train.append_tsv_row(str(log), ("step",), [2])
    assert log.read_bytes() == original
    assert not list(tmp_path.glob("*.until-*.tsv"))


def test_trainer_log_rotation_preserves_an_earlier_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(train.time, "strftime", lambda fmt: "20261216-100000")
    log = tmp_path / "history.tsv"
    log.write_text("first\n1\n")
    train.append_tsv_row(str(log), ("second",), [2])
    train.append_tsv_row(str(log), ("third",), [3])
    assert log.read_text() == "third\n3\n"
    assert {p.read_text() for p in tmp_path.glob("history.until-*.tsv")} == {
        "first\n1\n",
        "second\n2\n",
    }


def test_trainer_log_refuses_replacement_after_rotation(tmp_path, monkeypatch):
    log = tmp_path / "history.tsv"
    log.write_text("old\n1\n")
    target = tmp_path / "other.tsv"
    target.write_text("step\n")
    replace = os.replace

    def replace_and_link(src, dst):
        replace(src, dst)
        log.symlink_to(target)

    monkeypatch.setattr(os, "replace", replace_and_link)
    with pytest.raises(FileExistsError):
        train.append_tsv_row(str(log), ("step",), [2])
    assert target.read_text() == "step\n"
    (archive,) = tmp_path.glob("history.until-*.tsv")
    assert archive.read_text() == "old\n1\n"


def test_a_log_whose_header_differs_is_moved_aside_not_appended_to(tmp_path):
    log = tmp_path / "history.tsv"
    log.write_text("timestamp\tval_bpb\n2026-01-01\t0.5\n")
    train.append_tsv_row(str(log), ("timestamp", "val_bpb", "avg_mean_ap"), [1, 2, 3])
    assert log.read_text() == "timestamp\tval_bpb\tavg_mean_ap\n1\t2\t3\n"
    (aside,) = tmp_path.glob("history.until-*.tsv")
    assert aside.read_text() == "timestamp\tval_bpb\n2026-01-01\t0.5\n"
    train.append_tsv_row(str(log), ("timestamp", "val_bpb", "avg_mean_ap"), [4, 5, 6])
    assert log.read_text().splitlines()[-1] == "4\t5\t6"
    with pytest.raises(ValueError, match="2 values for 3 columns"):
        train.append_tsv_row(str(log), ("timestamp", "val_bpb", "avg_mean_ap"), [7, 8])


@pytest.mark.parametrize(
    "name,columns",
    [
        ("history.tsv", train.HISTORY_COLUMNS),
        ("prize_readiness.tsv", train.PRIZE_READINESS_COLUMNS),
    ],
)
def test_tracked_logs_match_the_columns_train_writes(name, columns):
    path = REPO / name
    if not path.exists():
        pytest.skip(f"{name} not present")
    rows = [line.split("\t") for line in path.read_text().splitlines()]
    assert tuple(rows[0]) == columns
    assert {len(row) for row in rows} == {len(columns)}


class _Catalogue:
    def __init__(self, size, failing=()):
        self.size, self.failing, self.reads = size, set(failing), []

    def __len__(self):
        return self.size

    def __getitem__(self, index):
        self.reads.append(index)
        if index in self.failing:
            raise OSError("chunk unreadable")
        return index


def test_the_probe_reads_only_the_first_protocol_patch():
    from scripts.training.promotion import validation_indices

    catalogue = _Catalogue(1000)
    train.probe_validation_read(catalogue)
    assert catalogue.reads == [int(validation_indices(1000)[0])]


def test_an_unreadable_first_protocol_patch_fails_the_probe():
    from scripts.training.promotion import validation_indices

    first = int(validation_indices(1000)[0])
    with pytest.raises(RuntimeError, match=f"validation patch {first} cannot be read"):
        train.probe_validation_read(_Catalogue(1000, failing=[first]))


def test_train_stops_at_an_unreadable_validation_patch_before_loading_anything(
    monkeypatch,
):
    monkeypatch.setattr(
        train, "build_validation_dataset", lambda config: _Catalogue(10, range(10))
    )

    def too_early(*args, **kwargs):
        pytest.fail("training data or the model was built before the probe")

    for name in ("VesuviusLabeledDataset", "VesuviusS3Dataset", "build_model"):
        monkeypatch.setattr(train, name, too_early)
    # Label files are checked first (file checks only); none exist here.
    monkeypatch.setattr(train, "training_label_path", lambda *args: "labels.png")
    with pytest.raises(RuntimeError, match="cannot be read"):
        train.train(ExperimentConfig())


def _tiny_step_setup(amp=False):
    model = torch.nn.Linear(3, 1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.0)
    scaler = torch.amp.GradScaler(device="cpu", enabled=amp)
    _backward(model, scaler)
    return model, optimizer, scaler


def _backward(model, scaler):
    scaler.scale(model(torch.ones(2, 3)).sum()).backward()


@pytest.mark.parametrize("amp", [False, True])
def test_a_finite_gradient_is_applied_at_the_scheduled_lr(amp):
    model, optimizer, scaler = _tiny_step_setup(amp)
    before = model.weight.detach().clone()
    assert train.guarded_update(model, optimizer, scaler, lr=0.1)
    assert optimizer.param_groups[0]["lr"] == 0.1
    assert not torch.equal(model.weight, before)


@pytest.mark.parametrize("amp", [False, True])
@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_a_non_finite_gradient_is_skipped_not_applied(value, amp, capsys):
    """With AMP off, GradScaler does not skip such a step, and AdamW made every
    weight and moment NaN for the rest of the cycle."""
    model, optimizer, scaler = _tiny_step_setup(amp)
    model.weight.grad[0, 1] = value
    before = {k: v.clone() for k, v in model.state_dict().items()}
    assert not train.guarded_update(model, optimizer, scaler, lr=0.1, step=7)
    for key, tensor in model.state_dict().items():
        torch.testing.assert_close(tensor, before[key])
    assert all(not state for state in optimizer.state.values())
    assert all(p.grad is None for p in model.parameters())
    # Named before clipping, which would have spread a NaN to the clean bias.
    assert "at step 7 in 1 tensors (weight)" in capsys.readouterr().out
    # The next finite step still works.
    _backward(model, scaler)
    assert train.guarded_update(model, optimizer, scaler, lr=0.1)
    assert all(torch.isfinite(p).all() for p in model.parameters())


def test_an_overflowing_norm_of_finite_gradients_is_named_as_such(capsys):
    model, optimizer, scaler = _tiny_step_setup()
    model.weight.grad.fill_(1e30)
    model.bias.grad.fill_(1e30)
    assert not train.guarded_update(model, optimizer, scaler, lr=0.1)
    assert "overflowed although every tensor is finite" in capsys.readouterr().out


def test_no_gradient_leaves_an_enabled_scaler_usable():
    model, optimizer, scaler = _tiny_step_setup(amp=True)
    optimizer.zero_grad(set_to_none=True)
    assert not train.guarded_update(model, optimizer, scaler, lr=0.1)
    _backward(model, scaler)
    assert train.guarded_update(model, optimizer, scaler, lr=0.1)


def test_both_labeled_datasets_read_inside_the_depth_band(tmp_path, monkeypatch):
    """Training and validation read from the band widened by the context."""
    for fragment in ("train", "val"):
        (tmp_path / fragment).mkdir()
        (tmp_path / fragment / "inklabels.png").write_bytes(b"")
    config = ExperimentConfig(
        num_layers=16,
        depth_band=[17, 43],
        uris=[str(tmp_path / "train" / "surface_volume.zarr")],
        val_uri=str(tmp_path / "val" / "surface_volume.zarr"),
    )
    seen = {}

    class Stop(Exception):
        pass

    def dataset(uri, *args, **kwargs):
        seen[os.path.basename(os.path.dirname(uri))] = (
            kwargs.get("depth_band"),
            kwargs.get("depth_margin"),
        )
        if uri == config.uris[0]:
            raise Stop
        return _Catalogue(10)

    monkeypatch.setattr(train, "VesuviusLabeledDataset", dataset)
    # train() builds its model (on CUDA) before the training loaders.
    monkeypatch.setattr(
        train,
        "build_model",
        lambda *args: train.GenericMultiTaskWrapper(torch.nn.Conv3d(1, 1, 1)),
    )
    with pytest.raises(Stop):
        train.train(config)
    assert seen == {"val": ([17, 43], 4), "train": ([17, 43], 4)}
