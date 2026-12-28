"""Local contracts for the isolated PHerc.1667 checkpoint runner."""

import sys
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from scripts import run_ink_ablation as runner


@pytest.fixture
def run(tmp_path, monkeypatch):
    source = np.broadcast_to(np.uint8(255), (62, 512, 512))
    monkeypatch.setattr(runner.fsspec, "get_mapper", lambda url: url)
    monkeypatch.setattr(runner.zarr, "open", lambda *a, **kw: {"0": source})
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    loads = []

    class Model(torch.nn.Module):
        def forward(self, batch):
            return batch[:, :, 0, ::4, ::4]

    def load(path, **kwargs):
        loads.append(path)
        return Model()

    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(AutoModel=SimpleNamespace(from_pretrained=load)),
    )
    output = tmp_path / "out.npz"

    def invoke(**options):
        args = {
            "url": "local",
            "models": "models",
            "out": output,
            "x0": 0,
            "y0": 0,
            "size": 256,
            "batch": 1,
        }
        args.update(options)
        argv = ["run_ink_ablation"]
        for key, value in args.items():
            argv.extend([f"--{key}", str(value)])
        monkeypatch.setattr(sys, "argv", argv)
        runner.main()

    return invoke, output, loads, Model


@pytest.mark.parametrize(
    "options",
    [
        {"batch": -1},
        {"batch": 0},
        {"size": 257},
        {"size": 0},
        {"x0": -1},
        {"y0": -1},
        {"x0": 257},
        {"y0": 257},
    ],
)
def test_rejects_invalid_request_before_loading_models(run, options):
    invoke, output, loads, _ = run
    with pytest.raises(SystemExit) as error:
        invoke(**options)
    assert error.value.code == 2
    assert not output.exists()
    assert not loads


@pytest.mark.parametrize("shape", [(61, 512, 512), (512, 512)])
def test_requires_full_depth(run, monkeypatch, shape):
    invoke, output, loads, _ = run
    source = np.broadcast_to(np.uint8(0), shape)
    monkeypatch.setattr(runner.zarr, "open", lambda *a, **kw: {"0": source})
    with pytest.raises(SystemExit):
        invoke()
    assert not loads and not output.exists()


def test_six_members_and_clipping(run):
    invoke, output, loads, _ = run
    invoke(size=512, batch=3)
    assert len(loads) == 6
    with np.load(output) as result:
        assert set(result.files) == {f"it{i}" for i in range(6)}
        for values in result.values():
            assert values.shape == (128, 128)
            np.testing.assert_allclose(values, 1 / (1 + np.exp(-200 / 255)), rtol=1e-6)


@pytest.mark.parametrize(
    "bad_logits", [torch.zeros(1, 1, 1, 1), torch.full((1, 1, 64, 64), float("nan"))]
)
def test_invalid_logits_cannot_publish(run, monkeypatch, bad_logits):
    invoke, output, _, model = run
    monkeypatch.setattr(model, "forward", lambda self, batch: bad_logits)
    with pytest.raises(ValueError, match="logits"):
        invoke()
    assert not output.exists()


def test_batching_preserves_column_order_and_short_final_batch():
    strip = np.broadcast_to(
        np.repeat([0, 50, 100], 256).astype(np.uint8), (62, 256, 768)
    )
    outputs = {"member": np.zeros((128, 192), np.float32)}
    sizes = []

    def model(batch):
        sizes.append(len(batch))
        return SimpleNamespace(logits=batch[:, :, 0, ::4, ::4])

    runner.predict_row(strip, {"member": model}, outputs, 1, 2, "cpu")
    assert sizes == [2, 1]
    assert not outputs["member"][:64].any()
    for i, value in enumerate([0, 50, 100]):
        tile = outputs["member"][64:, i * 64 : (i + 1) * 64]
        np.testing.assert_allclose(tile, 1 / (1 + np.exp(-value / 255)), rtol=1e-6)


def test_truncated_read_cannot_publish(run, monkeypatch):
    invoke, output, _, _ = run

    class ShortRead:
        shape = (62, 256, 256)

        def __getitem__(self, key):
            return np.zeros((62, 256, 255), dtype=np.uint8)

    monkeypatch.setattr(runner.zarr, "open", lambda *a, **kw: {"0": ShortRead()})
    with pytest.raises(ValueError, match="incomplete row"):
        invoke()
    assert not output.exists()


@pytest.mark.parametrize(
    "script",
    [
        "measure_third_scroll",
        "measure_segment_vintage",
        "measure_fourth_reconstruction",
    ],
)
def test_importing_measurements_does_not_load_weights(script, monkeypatch):
    import importlib

    monkeypatch.setitem(sys.modules, "transformers", None)
    module = importlib.import_module("scripts." + script)
    assert callable(module.main)


@pytest.mark.parametrize("depth", [3, 62, 66])
def test_calibration_preserves_depth_window_and_pixel_rates(monkeypatch, depth):
    from scripts import measure_calibration_transfer as calibration

    monkeypatch.setattr(calibration, "SIZE", 16)
    monkeypatch.setattr(calibration, "TILE", 8)
    volume = np.broadcast_to(
        np.arange(depth, dtype=np.uint8)[:, None, None], (depth, 32, 32)
    )
    lo = max(0, depth // 2 - 31)

    def model(batch):
        assert batch.shape == (1, 1, 62, 8, 8)
        assert batch[0, 0, 0, 0, 0].item() == pytest.approx(lo / 255)
        assert batch[0, 0, -1, 0, 0].item() == pytest.approx(
            min(lo + 61, depth - 1) / 255
        )
        return torch.tensor([[[[1.0, 0.0], [-1.0, -1.0]]]])

    if depth < 62:
        with pytest.raises(ValueError, match="shape"):
            calibration.sample_rates(model, volume, calibration.SAMPLE_FRACTIONS, "cpu")
    values = calibration.sample_rates(
        model, volume, calibration.SAMPLE_FRACTIONS, "cpu", pad_depth=depth < 62
    )
    assert values == [(9, 11, 0.25), (14, 11, 0.25)]


@pytest.mark.parametrize(
    "name,members,regions,pad",
    [
        ("measure_third_scroll", ["it3", "it5"], 4, False),
        ("measure_segment_vintage", ["it5"], 4, False),
        ("measure_fourth_reconstruction", ["it5"], 2, True),
    ],
)
def test_calibration_uses_selected_models_and_regions(
    monkeypatch, name, members, regions, pad
):
    import importlib

    from scripts import measure_calibration_transfer as calibration

    module = importlib.import_module("scripts." + name)
    monkeypatch.setattr(sys, "argv", [name, "--models", "new path"])
    loaded = []
    calls = []
    monkeypatch.setattr(calibration, "load_member", lambda *args: loaded.append(args))
    monkeypatch.setattr(
        calibration,
        "open_level_zero",
        lambda url: SimpleNamespace(shape=(62, 4096, 4096)),
    )
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: None)

    def samples(model, source, fracs, device, *, pad_depth=False):
        calls.append((fracs, device, pad_depth))
        return [(0, 0, 0.25)]

    monkeypatch.setattr(calibration, "sample_rates", samples)
    module.main()
    assert loaded == [("new path", member, "cuda") for member in members]
    assert calls == [(calibration.SAMPLE_FRACTIONS, "cuda", pad)] * regions


def test_calibration_cannot_count_nan_as_background(monkeypatch):
    from scripts import measure_calibration_transfer as calibration

    monkeypatch.setattr(calibration, "SIZE", 8)
    monkeypatch.setattr(calibration, "TILE", 8)
    source = np.zeros((62, 8, 8), dtype=np.uint8)
    with pytest.raises(ValueError, match="logits"):
        calibration.sample_rates(
            lambda x: torch.full((1, 1, 2, 2), float("nan")),
            source,
            ((0,), (0,)),
            "cpu",
        )


@pytest.mark.parametrize("member,home", [("it5", 0.001), ("it0", 0.0)])
def test_failed_calibration_does_not_report_success_or_a_ratio(
    monkeypatch, capsys, member, home
):
    from scripts import measure_calibration_transfer as calibration

    monkeypatch.setattr(
        sys, "argv", ["measure", "--models", "models", "--member", member]
    )
    monkeypatch.setattr(calibration, "load_member", lambda *args: None)
    monkeypatch.setattr(
        calibration,
        "rates",
        lambda model, url, *args: [(0, 0, home if url == calibration.HOME else 0.5)],
    )
    with pytest.raises(SystemExit) as exc:
        calibration.main()
    assert exc.value.code != 0
    assert "calibration shift home" not in capsys.readouterr().out


def test_nonfinite_ct_cannot_saturate_at_the_clip_ceiling():
    from scripts import measure_calibration_transfer as calibration

    for prep in (runner.prep, calibration.prep):
        with pytest.raises(ValueError, match="finite"):
            prep(np.array([0.0, np.inf]))


def test_ablations_cli_finds_preprocessing_in_isolated_mode(tmp_path):
    import subprocess
    from pathlib import Path

    result = subprocess.run(
        [sys.executable, "-I", str(Path(runner.__file__).resolve()), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "--batch" in result.stdout
