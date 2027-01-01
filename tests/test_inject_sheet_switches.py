"""Patch reconstruction for the two sheet-switch injection diagnostics."""

import importlib
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pytest

if TYPE_CHECKING:
    import torch
else:
    torch = pytest.importorskip("torch")


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.setattr(sys, "path", sys.path.copy())
    return importlib.import_module("scripts.inject_sheet_switches")


@pytest.fixture
def patch_type(monkeypatch):
    # Load the checkout's Patch and its sibling without importing the fitter.
    root = Path(__file__).resolve().parents[1] / "villa" / "spiral-fitting"
    if not (root / "tifxyz.py").exists():
        pytest.skip("Villa submodule required for the Patch integration check")
    for name in ("surface_orientation", "tifxyz"):
        spec = importlib.util.spec_from_file_location(name, root / f"{name}.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
    return module.Patch


class Identity:
    def __call__(self, points):
        return points

    def inv(self, points):
        return points


def move(probe, patch, space):
    if space == "scan":
        return probe.displace_half(patch, lambda z: np.zeros((len(z), 2)), 2, 1, torch)
    return probe.displace_half_spiral(patch, Identity(), 2, 1, torch)


@pytest.mark.parametrize("space", ["scan", "spiral"])
def test_cached_patch_moves_only_valid_vertices_past_anchor(probe, patch_type, space):
    zyx = torch.tensor([7.0, 3.0, 4.0]).repeat(2, 6, 1)
    zyx[..., 0] = torch.arange(12).reshape(2, 6)
    zyx[0, 5] = -1
    patch = patch_type(zyx.clone(), torch.ones(2), ["other"], "single", uuid="sample")
    cached = patch.valid_zyxs
    indices = patch.valid_vertex_indices
    quads = patch.valid_quad_indices
    result = move(probe, patch, space)

    # The upper median valid column is 3. A radius of 5 becomes 7.
    expected = zyx.clone()
    expected[:, 4, 1:] = expected[1, 5, 1:] = torch.tensor([4.2, 5.6])
    torch.testing.assert_close(result.zyxs, expected)
    torch.testing.assert_close(result.valid_zyxs, expected[patch.valid_vertex_mask])
    assert torch.equal(result.valid_vertex_mask, patch.valid_vertex_mask)
    assert torch.equal(result.valid_quad_mask, patch.valid_quad_mask)
    assert torch.equal(result.valid_vertex_indices, indices)
    assert torch.equal(result.valid_quad_indices, quads)
    assert result.area == patch.area and result.uuid == "sample"
    assert result.overlapping_ids == ["other"] and result.winding == "single"
    assert torch.equal(patch.zyxs, zyx)
    assert patch.valid_zyxs is cached
    assert torch.equal(cached, zyx[patch.valid_vertex_mask])


def test_radial_move_cannot_erase_the_only_quad(probe, patch_type):
    z = torch.full((2, 6, 3), -1.0)
    z[:, [0, 2, 4, 5], 2] = 1
    patch = patch_type(z, torch.ones(2), None, None)
    assert len(patch.valid_quad_indices) == 1 and len(patch.valid_zyxs) == 8
    # Column 5 would land on (-1, -1, -1), Villa's invalid vertex marker.
    with pytest.raises(ValueError, match="invalid vertex"):
        probe.displace_half(
            patch, lambda t: np.tile([-1.0, 2.0], (len(t), 1)), 2, 1, torch
        )
    assert patch.valid_quad_mask.sum() == 1 and patch.valid_vertex_mask.sum() == 8


@dataclass
class CheckedPatch:
    zyxs: torch.Tensor

    def __post_init__(self):
        if self.zyxs[..., 2].max() > 4:
            raise RuntimeError("failed geometry refresh")


@pytest.mark.parametrize("space", ["scan", "spiral"])
def test_failed_geometry_refresh_propagates(probe, space):
    patch = CheckedPatch(torch.tensor([7.0, 3.0, 4.0]).repeat(2, 6, 1))
    with pytest.raises(RuntimeError, match="failed geometry refresh"):
        move(probe, patch, space)
    assert patch.zyxs[..., 2].max() == 4


@pytest.mark.parametrize("space", ["scan", "spiral"])
def test_nonfinite_displacement_is_refused(probe, space):
    patch = CheckedPatch(torch.ones(2, 6, 3))
    with pytest.raises(ValueError, match="finite"):
        if space == "scan":
            probe.displace_half(
                patch, lambda z: np.zeros((len(z), 2)), np.nan, 1, torch
            )
        else:
            probe.displace_half_spiral(patch, Identity(), np.nan, 1, torch)
