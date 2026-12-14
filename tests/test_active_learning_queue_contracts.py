"""Human-review suggestions must be finite, identify scored patches and preserve inputs."""

import json
import math
import os
import subprocess
import sys
import weakref
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest
import torch

from scripts import active_learning_sampler as active


class Patches(torch.utils.data.Dataset):
    def __init__(self, coords=None):
        self.valid_coords = np.array(
            coords if coords is not None else [(0, 0), (0, 4), (0, 10), (0, 40)],
            dtype=np.int64,
        )
        self.shape = (2, 128, 128)
        self.jitter = False

    def __len__(self):
        return len(self.valid_coords)

    def __getitem__(self, index):
        return (
            torch.full((1, 2, 4, 4), index / 10),
            torch.zeros(4, 4),
            torch.zeros(4, 4),
        )


class Model(torch.nn.Module):
    def forward(self, x):
        return x[:, :, 0]


@pytest.mark.parametrize(
    "dtype", [torch.float16, torch.bfloat16, torch.float32, torch.float64]
)
def test_entropy_handles_exact_endpoints_in_every_float_dtype(dtype):
    values = active.calculate_entropy(torch.tensor([0, 0.5, 1], dtype=dtype))
    assert torch.isfinite(values).all()
    assert (values >= 0).all()
    assert values[0] == values[2] == 0
    assert values[1].item() == pytest.approx(math.log(2), abs=1e-6)


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_entropy_reuses_complement_and_preserves_probabilities(monkeypatch, dtype):
    probabilities = torch.linspace(0, 1, 99, dtype=dtype).reshape(9, 11).T
    original = probabilities.clone()
    xlogy = torch.xlogy
    expected = -xlogy(probabilities, probabilities) - xlogy(
        1 - probabilities, 1 - probabilities
    )
    reused = []

    def observe_xlogy(left, right):
        reused.append(left is right)
        return xlogy(left, right)

    monkeypatch.setattr(torch, "xlogy", observe_xlogy)
    actual = active.calculate_entropy(probabilities)

    assert reused == [True, True]
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(probabilities, original, rtol=0, atol=0)


def test_entropy_preserves_gradients_inside_probability_range():
    probabilities = torch.linspace(
        0.01, 0.99, 127, dtype=torch.float64
    ).requires_grad_()
    expected = -torch.xlogy(probabilities, probabilities) - torch.xlogy(
        1 - probabilities, 1 - probabilities
    )
    expected_gradient = torch.autograd.grad(expected.sum(), probabilities)[0]

    actual = active.calculate_entropy(probabilities)
    gradient = torch.autograd.grad(actual.sum(), probabilities)[0]

    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(gradient, expected_gradient, rtol=1e-12, atol=1e-12)


@pytest.fixture
def command(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    checkpoint = tmp_path / "model.pt"
    checkpoint.write_bytes(b"checkpoint must survive")
    volume = tmp_path / "fragment" / "surface_volume.zarr"
    volume.mkdir(parents=True)
    labels = volume.parent / "inklabels.png"
    labels.write_bytes(b"labels must survive")
    patches = tmp_path / "patches.json"
    patches.write_text('{"patches": []}')
    calls = []
    datasets = []

    def load(*args):
        calls.append(args)
        return (
            Model(),
            {
                "num_layers": 2,
                "patch_size": 4,
                "use_ridges": False,
                "ridge_sigma": 2.0,
            },
            {"config": {}},
        )

    def dataset(*args, **kwargs):
        result = Patches()
        datasets.append(result)
        return result

    monkeypatch.setattr(active, "load_tool_checkpoint", load)
    monkeypatch.setattr(active, "VesuviusLabeledDataset", dataset)
    monkeypatch.setattr(active, "depth_band_for", lambda *args: None)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)

    def run(*extra):
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "active",
                "--checkpoint",
                str(checkpoint),
                "--volume",
                str(volume),
                "--n_samples",
                "3",
                *extra,
            ],
        )
        return active.main()

    return tmp_path, checkpoint, volume, labels, patches, calls, datasets, run


@pytest.mark.parametrize(
    "target",
    [
        "checkpoint",
        "labels",
        "patches",
        "existing",
        "symlink",
        "hardlink",
        "inside_volume",
    ],
)
def test_queue_output_is_preflighted_before_loading_model(command, target):
    root, checkpoint, volume, labels, patches, calls, _, run = command
    output = root / "queue.json"
    if target == "checkpoint":
        output = checkpoint
    elif target == "labels":
        output = labels
    elif target == "patches":
        output = patches
    elif target == "existing":
        output.write_text("previous queue")
    elif target == "symlink":
        output.symlink_to(checkpoint)
    elif target == "hardlink":
        os.link(checkpoint, output)
    else:
        output = volume / "new-queue.json"
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    with pytest.raises(ValueError, match="output|overlap"):
        run("--patches_json", str(patches), "--output", str(output))
    assert not calls
    for path, contents in before.items():
        assert path.read_bytes() == contents
    if target == "inside_volume":
        assert not output.exists()


@pytest.mark.parametrize("mode", ["file_uri", "local_colon_name"])
def test_local_volume_spellings_are_protected(command, mode):
    root, checkpoint, volume, _, _, calls, _, _ = command
    if mode == "file_uri":
        uri = volume.as_uri()
    else:
        uri = "scan:local.zarr"
        volume = root / uri
        volume.mkdir()
    output = volume / "new-queue.json"
    with pytest.raises(ValueError, match="overlap"):
        active.main(
            ["--checkpoint", str(checkpoint), "--volume", uri, "--output", str(output)]
        )
    assert not calls
    assert not output.exists()


def test_spacing_selects_greedily_in_score_order_and_accepts_exact_boundary():
    loader = torch.utils.data.DataLoader(Patches(), batch_size=3)
    coords, scores = active.ActiveLearningSampler(
        Model(), "cpu"
    ).sample_uncertain_regions(loader, n_samples=4, min_distance=10)
    np.testing.assert_array_equal(coords, [[0, 0], [0, 10], [0, 40]])
    assert np.all(np.diff(scores) < 0)


def test_previous_logits_are_released_before_next_forward():
    class TrackLogits(Model):
        previous = None

        def forward(self, x):
            assert self.previous is None or self.previous() is None
            logits = x[:, :, 0].clone()
            self.previous = weakref.ref(logits)
            return logits

    loader = torch.utils.data.DataLoader(Patches(), batch_size=2)
    sampler = active.ActiveLearningSampler(TrackLogits(), "cpu")
    coords, scores = sampler.sample_uncertain_regions(loader, n_samples=10)
    np.testing.assert_array_equal(coords, loader.dataset.valid_coords)
    assert len(scores) == len(coords)


def test_tied_scores_keep_evaluated_catalog_order():
    class Ties(Model):
        def forward(self, x):
            return torch.zeros_like(x[:, :, 0])

    loader = torch.utils.data.DataLoader(Patches(), batch_size=3)
    coords, _ = active.ActiveLearningSampler(Ties(), "cpu").sample_uncertain_regions(
        loader, 3
    )
    np.testing.assert_array_equal(coords, loader.dataset.valid_coords[:3])


class TailUncertain(Model):
    def forward(self, x):
        # The final catalog patch is the most uncertain; dropping it changes
        # the best review suggestion rather than merely shortening the queue.
        return (0.3 - x[:, :, 0]) * 100


@pytest.mark.parametrize("mode", ["drop_last", "batch_sampler", "short_iterator"])
def test_incomplete_catalog_scoring_is_rejected(mode):
    dataset = Patches()
    if mode == "batch_sampler":
        batches = torch.utils.data.BatchSampler(
            torch.utils.data.SequentialSampler(dataset), batch_size=3, drop_last=True
        )
        loader = torch.utils.data.DataLoader(dataset, batch_sampler=batches)
    else:
        loader = torch.utils.data.DataLoader(
            dataset, batch_size=3, drop_last=mode == "drop_last"
        )
        if mode == "short_iterator":

            class ShortIterator:
                def __init__(self, original):
                    self.dataset = original.dataset
                    self.original = original

                def __iter__(self):
                    yield next(iter(self.original))

            loader = ShortIterator(loader)
    with pytest.raises(ValueError, match="scored 3 of 4.*catalog"):
        active.ActiveLearningSampler(TailUncertain(), "cpu").sample_uncertain_regions(
            loader, n_samples=1
        )


@pytest.mark.parametrize("batch_size,drop_last", [(3, False), (2, True)])
def test_complete_catalog_scoring_includes_most_uncertain_tail(batch_size, drop_last):
    loader = torch.utils.data.DataLoader(
        Patches(), batch_size=batch_size, drop_last=drop_last
    )
    coords, scores = active.ActiveLearningSampler(
        TailUncertain(), "cpu"
    ).sample_uncertain_regions(loader, n_samples=1)
    np.testing.assert_array_equal(coords, [[0, 40]])
    assert scores[0] == pytest.approx(math.log(2), abs=1e-6)


def test_incomplete_scoring_never_publishes_review_queue(command, monkeypatch):
    root, checkpoint, _, labels, _, _, _, run = command
    before = {p: p.read_bytes() for p in (checkpoint, labels)}
    constructor = active.DataLoader

    def shortened(dataset, **kwargs):
        return constructor(dataset, batch_size=3, shuffle=False, drop_last=True)

    monkeypatch.setattr(active, "DataLoader", shortened)
    with pytest.raises(ValueError, match="scored 3 of 4.*catalog"):
        run("--output", "queue.json")
    assert not (root / "queue.json").exists()
    assert not list(root.glob(".queue-*"))
    assert all(path.read_bytes() == content for path, content in before.items())


@pytest.mark.parametrize("distance", [-1, float("nan"), float("inf"), True])
def test_invalid_spacing_is_rejected(distance):
    loader = torch.utils.data.DataLoader(Patches(), batch_size=3)
    with pytest.raises(ValueError, match="min_distance"):
        active.ActiveLearningSampler(Model(), "cpu").sample_uncertain_regions(
            loader, min_distance=distance
        )


def test_a_repeated_catalog_coordinate_is_rejected():
    """With the default spacing of 0, a repeated patch was returned twice and counted twice."""
    loader = torch.utils.data.DataLoader(
        Patches([(0, 0), (0, 8), (0, 16), (0, 16), (0, 40)]), batch_size=3
    )
    with pytest.raises(ValueError, match="repeats"):
        active.ActiveLearningSampler(Model(), "cpu").sample_uncertain_regions(loader, 5)


def test_catalog_changes_during_scoring_are_rejected():
    dataset = Patches()

    class Mutating(Model):
        def forward(self, x):
            dataset.valid_coords[0] = [90, 90]
            return super().forward(x)

    loader = torch.utils.data.DataLoader(dataset, batch_size=4)
    with pytest.raises(ValueError, match="catalog.*changed"):
        active.ActiveLearningSampler(Mutating(), "cpu").sample_uncertain_regions(loader)


@pytest.mark.parametrize("mode", ["collate", "sampler_subclass", "unordered_workers"])
def test_loader_cannot_reorder_patch_identities(mode):
    dataset = Patches()
    kwargs = {}
    if mode == "collate":
        kwargs["collate_fn"] = lambda rows: torch.utils.data.default_collate(rows[::-1])
    elif mode == "sampler_subclass":

        class Reversed(torch.utils.data.SequentialSampler):
            def __iter__(self):
                return iter(range(len(self.data_source) - 1, -1, -1))

        kwargs["sampler"] = Reversed(dataset)
    loader = torch.utils.data.DataLoader(dataset, batch_size=4, **kwargs)
    if mode == "unordered_workers":
        # No worker processes are needed to check that unsupported ordering is rejected.
        loader.in_order = False
    with pytest.raises(ValueError, match="order|collat"):
        active.ActiveLearningSampler(Model(), "cpu").sample_uncertain_regions(loader)


def test_queue_records_spacing_budget_and_underfilled_selection(command):
    root, _, _, _, _, _, _, run = command
    run("--min-distance", "100", "--max-eval-patches", "3", "--output", "queue.json")
    report = json.loads((root / "queue.json").read_text())
    assert len(report["queue"]) == 1
    assert report["selection"]["requested_samples"] == 3
    assert report["selection"]["returned_samples"] == 1
    assert report["selection"]["catalog_patch_count"] == 4
    assert report["selection"]["evaluated_patch_count"] == 3
    assert report["selection"]["min_distance_pixels"] == 100
    assert report["selection"]["subsample_seed"] == 42
    assert report["timestamp"].endswith("+00:00")


def test_serialization_failure_leaves_no_queue_or_temporary_file(command, monkeypatch):
    root, _, _, _, _, _, _, run = command

    def fail(*args, **kwargs):
        raise RuntimeError("injected serializer failure")

    monkeypatch.setattr(active.json, "dump", fail)
    with pytest.raises(RuntimeError, match="serializer"):
        run("--output", "queue.json")
    assert not (root / "queue.json").exists()
    assert not list(root.glob(".queue-*"))


@pytest.mark.parametrize(
    "args",
    [
        ["--max-eval-patches", "0"],
        ["--max-eval-patches", "5001"],
        ["--min-distance", "nan"],
        ["--min-distance", "inf"],
        ["--min-distance", "-1"],
    ],
)
def test_bad_cli_limits_fail_before_loading_model(command, args):
    root, _, _, _, _, calls, _, run = command
    with pytest.raises(ValueError):
        run(*args, "--output", "new/queue.json")
    assert not calls
    assert not (root / "new").exists()


def test_output_appearing_during_inference_is_preserved(command, monkeypatch):
    root, _, _, _, _, _, _, run = command
    original = active.ActiveLearningSampler.sample_uncertain_regions

    def reserve(*args, **kwargs):
        result = original(*args, **kwargs)
        (root / "queue.json").write_text("other writer")
        return result

    monkeypatch.setattr(
        active.ActiveLearningSampler, "sample_uncertain_regions", reserve
    )
    with pytest.raises(ValueError, match="output already exists"):
        run("--output", "queue.json")
    assert (root / "queue.json").read_text() == "other writer"


def test_default_outputs_are_separate_and_labels_handle_trailing_slash(
    command, monkeypatch
):
    root, checkpoint, volume, labels, _, _, _, _ = command
    args = [
        "--checkpoint",
        str(checkpoint),
        "--volume",
        str(volume) + "/",
        "--n-samples",
        "2",
    ]
    first, second = active.main(args), active.main(args)
    assert first != second
    assert first.parent == second.parent == root / "reports"
    for output in (first, second):
        report = json.loads(output.read_text())
        assert report["labels"] == str(labels)
        assert report["selection"]["subsample_seed"] is None


def test_native_cpu_queue_with_complete_weights_and_real_zarr(tmp_path, monkeypatch):
    import zarr

    from vesuvius_autoresearch.core import model_wrappers, vesuvius_loader

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(vesuvius_loader, "DEFAULT_CACHE_DIR", str(tmp_path / "cache"))
    settings = {
        "architecture": "gated_unet",
        "patch_size": 16,
        "num_layers": 16,
        "base_feat": 8,
        "use_ridges": False,
    }
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(11)
        model = model_wrappers.build_inference_model(**settings)
    checkpoint = tmp_path / "model.pt"
    torch.save({"config": settings, "model_state_dict": model.state_dict()}, checkpoint)
    checkpoint_bytes = checkpoint.read_bytes()
    volume = tmp_path / "surface_volume.zarr"
    array = zarr.open(
        str(volume), mode="w", shape=(16, 16, 64), chunks=(16, 16, 16), dtype="u1"
    )
    values = np.random.default_rng(11).integers(0, 256, array.shape, dtype=np.uint8)
    array[:] = values
    patches = tmp_path / "patches.json"
    patches.write_text(
        json.dumps({"patches": [{"y": 0, "x": x} for x in (0, 8, 16, 32, 48)]})
    )
    output = active.main(
        [
            "--checkpoint",
            str(checkpoint),
            "--volume",
            str(volume),
            "--patches-json",
            str(patches),
            "--n-samples",
            "5",
            "--min-distance",
            "16",
            "--max-eval-patches",
            "4",
            "--output",
            str(tmp_path / "queue.json"),
        ]
    )
    report = json.loads(output.read_text())
    assert report["selection"]["catalog_patch_count"] == 5
    assert report["selection"]["evaluated_patch_count"] == 4
    rows = report["queue"]
    assert 2 <= len(rows) <= 4
    assert report["selection"]["returned_samples"] == len(rows)
    assert all(0 <= row["uncertainty_score"] <= math.log(2) + 1e-6 for row in rows)
    assert [row["uncertainty_score"] for row in rows] == sorted(
        [row["uncertainty_score"] for row in rows], reverse=True
    )
    assert all(math.dist(a["y_x"], b["y_x"]) >= 16 for a, b in combinations(rows, 2))
    assert checkpoint.read_bytes() == checkpoint_bytes
    np.testing.assert_array_equal(array[:], values)


@pytest.mark.parametrize("mode", ["checkpoint_alias", "invalid_limit"])
def test_cli_errors_are_concise_and_preserve_inputs(command, mode):
    root, checkpoint, volume, _, _, _, _, _ = command
    repo = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(repo), str(repo / "src"), env.get("PYTHONPATH", "")]
    )
    env["CUDA_VISIBLE_DEVICES"] = ""
    args = [
        sys.executable,
        "-m",
        "scripts.active_learning_sampler",
        "--checkpoint",
        str(checkpoint),
        "--volume",
        str(volume),
    ]
    if mode == "checkpoint_alias":
        args.extend(["--output", str(checkpoint)])
    else:
        args.extend(["--max-eval-patches", "0"])
    result = subprocess.run(args, cwd=root, env=env, text=True, capture_output=True)
    assert result.returncode == 1
    assert "Active learning failed:" in result.stderr
    assert "Traceback" not in result.stderr
    assert checkpoint.read_bytes() == b"checkpoint must survive"


# --- review of #609: entropy frees its complement and reuses its output, and the mask frees it before conversion ---


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
def test_entropy_frees_its_complement_and_returns_its_own_output(monkeypatch, dtype):
    probabilities = torch.linspace(0, 1, 99, dtype=dtype).reshape(9, 11)
    expected = active.calculate_entropy(probabilities)
    xlogy = torch.xlogy
    complements = []
    outputs = []
    freed = []

    def observe_xlogy(left, right):
        if complements:
            freed.append(complements[0]() is None)
        else:
            complements.append(weakref.ref(left))
        output = xlogy(left, right)
        outputs.append(weakref.ref(output))
        return output

    monkeypatch.setattr(torch, "xlogy", observe_xlogy)
    actual = active.calculate_entropy(probabilities)

    # The complement is gone before the second term is allocated, and the
    # second term's own output is negated, reduced and returned in place.
    assert freed == [True]
    assert len(outputs) == 2 and outputs[1]() is actual
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)


@pytest.mark.parametrize("shape", [(5, 7), (3, 5, 7)])
def test_uncertainty_mask_frees_entropy_before_its_float_conversion(monkeypatch, shape):
    probabilities = torch.linspace(0, 1, math.prod(shape)).reshape(shape)
    expected = active.identify_uncertain_patches(probabilities)
    calculate_entropy = active.calculate_entropy
    threshold_entropy = active._threshold_entropy
    convert = torch.Tensor.to
    entropies = []
    masks = []
    freed = []

    def observe_entropy(values):
        entropy = calculate_entropy(values)
        entropies.append(weakref.ref(entropy))
        return entropy

    def observe_threshold(entropy, threshold):
        mask = threshold_entropy(entropy, threshold)
        masks.append(weakref.ref(mask))
        return mask

    def observe_conversion(self, *args, **kwargs):
        if masks and masks[-1]() is self:
            freed.append(entropies[-1]() is None)
        return convert(self, *args, **kwargs)

    monkeypatch.setattr(active, "calculate_entropy", observe_entropy)
    monkeypatch.setattr(active, "_threshold_entropy", observe_threshold)
    monkeypatch.setattr(torch.Tensor, "to", observe_conversion)
    actual = active.identify_uncertain_patches(probabilities)
    monkeypatch.undo()

    # Only the boolean mask is alive while its float32 copy is allocated.
    assert len(entropies) == len(masks) == 1
    assert freed == [True]
    assert actual.dtype == torch.float32
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
