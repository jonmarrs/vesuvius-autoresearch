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
