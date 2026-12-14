import sys

import pytest
import torch
from torch import nn

from scripts import control_fulldata_probe, overfit_probe
from scripts.overfit_probe import brightness_control_target, overfit


def test_brightness_control_target_thresholds_zmean_vs_patch_mean():
    x = torch.zeros(1, 1, 2, 2, 2)
    x[0, 0, :, 0, 0] = 0.9
    x[0, 0, :, 0, 1] = 0.1
    x[0, 0, :, 1, 0] = 0.1
    x[0, 0, :, 1, 1] = 0.1
    t = brightness_control_target(x)
    assert t.shape == (1, 1, 2, 2)
    assert t[0, 0, 0, 0] == 1.0
    assert t[0, 0, 0, 1] == 0.0 and t[0, 0, 1, 0] == 0.0 and t[0, 0, 1, 1] == 0.0


class _TinyNet(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.conv = nn.Conv3d(c, 1, 1)

    def forward(self, x):  # [K,C,nl,H,W] -> [K,1,H,W]
        return self.conv(x).mean(dim=2)


def test_overfit_drives_separable_target_auc_high():
    torch.manual_seed(0)
    K, C, nl, H, W = 2, 1, 4, 8, 8
    x = torch.rand(K, C, nl, H, W)
    target = (x[:, 0].mean(dim=1, keepdim=True) > 0.5).float()  # [K,1,H,W], learnable
    model = _TinyNet(C)
    curve = overfit(model, x, target, steps=500, lr=3e-2, log_every=100)
    assert curve[-1][0] == 500
    assert curve[-1][1] > 0.9


@pytest.mark.parametrize("probe", [overfit_probe, control_fulldata_probe])
@pytest.mark.parametrize("steps", [0, 2])
def test_probe_writes_local_csv(tmp_path, monkeypatch, probe, steps, capsys):
    from vesuvius_autoresearch.core import model_wrappers, vesuvius_loader

    samples = [(torch.arange(32).reshape(1, 2, 4, 4).float(), torch.zeros(4, 4), 0)]
    monkeypatch.setattr(
        vesuvius_loader, "VesuviusLabeledDataset", lambda *a, **kw: samples
    )
    monkeypatch.setattr(
        model_wrappers, "build_inference_model", lambda **kw: _TinyNet(1)
    )
    updates = 0
    adam_step = torch.optim.Adam.step

    def count_step(optimizer, *args, **kwargs):
        nonlocal updates
        updates += 1
        return adam_step(optimizer, *args, **kwargs)

    monkeypatch.setattr(torch.optim.Adam, "step", count_step)
    monkeypatch.chdir(tmp_path)
    args = [
        "probe",
        "--num-layers",
        "2",
        "--steps",
        str(steps),
        "--device",
        "cpu",
        "--out-csv",
        "curve.csv",
    ]
    if probe is control_fulldata_probe:
        args.extend(["--batch", "1"])
    else:
        args.extend(["--target", "brightness"])
    monkeypatch.setattr(sys, "argv", args)
    probe.main()
    header, *rows = (tmp_path / "curve.csv").read_text().splitlines()
    assert header.startswith("step,")
    assert ("FINAL " in capsys.readouterr().out) == (steps > 0)
    recorded = [int(row.split(",")[0]) for row in rows]
    assert (updates, recorded) == (steps, [0, steps] if steps else [0])


@pytest.mark.parametrize(
    "probe,option,value",
    [
        (overfit_probe, "--steps", "-1"),
        (overfit_probe, "--k", "0"),
        (control_fulldata_probe, "--steps", "-1"),
        (control_fulldata_probe, "--eval-every", "0"),
        (control_fulldata_probe, "--batch", "0"),
    ],
)
def test_probe_rejects_invalid_counts(monkeypatch, capsys, probe, option, value):
    monkeypatch.setattr(sys, "argv", ["probe", option, value])
    with pytest.raises(SystemExit) as exc:
        probe.main()
    assert exc.value.code == 2
    assert option in capsys.readouterr().err
