"""Exercise the registered anchor gate with actual synthetic winding TIFFs."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

from scripts import measure_winding_identity as identity, run_anchor_gate as gate

REPO = Path(__file__).resolve().parents[1]
ALT = gate.ABLATED[0]


def _fit(root, tag, windings, *, prefix="first"):
    meshes = root / f"{prefix}-patch_{tag}" / "meshes" / f"fitted_{tag}"
    for w in windings:
        folder = meshes / f"w{w:03d}_{tag}"
        folder.mkdir(parents=True)
        for axis, value in zip("xyz", (w * 10, 30, 14000), strict=True):
            tifffile.imwrite(
                folder / f"{axis}.tif", np.array([[value]], dtype=np.float32)
            )
    return meshes


def test_nine_comparisons_cannot_pass_for_ten(tmp_path):
    ref = _fit(tmp_path, gate.REF_ARM, range(120, 129))
    _fit(tmp_path, ALT, range(120, 130))
    result = gate.run_gate(REPO, tmp_path, ALT, ref)
    assert result["positive_margins"] == 9
    assert result["state"] == "INCOMPLETE"
    assert result["missing_windings"] == [129]


@pytest.mark.parametrize(("ties", "expected"), [(1, "PASS"), (2, "FAIL")])
def test_complete_strip_margin_threshold(tmp_path, ties, expected):
    ref = _fit(tmp_path, gate.REF_ARM, range(120, 130))
    alt = _fit(tmp_path, ALT, range(120, 130 + ties))
    # Tied higher indices leave the original winners first, with zero margin.
    for i in range(ties):
        tifffile.imwrite(
            alt / f"w{130 + i}_{ALT}/x.tif",
            np.array([[(129 - i) * 10]], dtype=np.float32),
        )
    result = gate.run_gate(REPO, tmp_path, ALT, ref)
    assert result["offsets_all_zero"]
    assert result["positive_margins"] == 10 - ties
    assert result["state"] == expected


def test_missing_reference_does_not_claim_numbering_preserved(
    tmp_path, monkeypatch, capsys
):
    ref = _fit(tmp_path, gate.REF_ARM, [120])
    alt = _fit(tmp_path, ALT, [120, 121])
    out = tmp_path / "comparison.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "identity",
            "--ref-meshes",
            str(ref),
            "--ref-tag",
            gate.REF_ARM,
            "--alt-meshes",
            str(alt),
            "--alt-tag",
            ALT,
            "--strip",
            "120-121",
            "--json",
            str(out),
        ],
    )
    identity.main()
    assert json.loads(out.read_text())["verdict"] == "INCOMPLETE"
    assert "NUMBERING PRESERVED" not in capsys.readouterr().out


def test_single_candidate_cannot_supply_a_margin(tmp_path):
    ref = _fit(tmp_path, gate.REF_ARM, range(120, 130))
    _fit(tmp_path, ALT, [120])
    result = gate.run_gate(REPO, tmp_path, ALT, ref)
    assert result["positive_margins"] == 0
    assert result["rows"][0]["runner_up_dist"] is None
    json.dumps(result, allow_nan=False)


def test_multiple_fits_are_ambiguous(tmp_path):
    _fit(tmp_path, ALT, [120])
    _fit(tmp_path, ALT, [121], prefix="rerun")
    with pytest.raises(ValueError, match=ALT):
        gate.mesh_root(tmp_path, ALT)


def test_mesh_coordinates_are_literal(tmp_path, monkeypatch):
    ref = _fit(tmp_path / "run?", gate.REF_ARM, [120])
    _fit(tmp_path / "run1", gate.REF_ARM, [120])
    read = tifffile.imread

    def single_file(path):
        # Wildcard strings can cause tifffile to expand the input repeatedly.
        assert isinstance(path, Path)
        return read(path)

    monkeypatch.setattr(tifffile, "imread", single_file)
    points = identity.load_points(str(ref), gate.REF_ARM, 120, np.random.default_rng(0))
    np.testing.assert_array_equal(points, [[1200, 30, 14000]])


def test_incomplete_strip_blocks_scored_study(tmp_path, monkeypatch, capsys):
    _fit(tmp_path, gate.REF_ARM, range(120, 129))
    for tag in gate.ABLATED:
        _fit(tmp_path, tag, range(120, 130))
    for tag in (*gate.ABLATED, gate.REF_ARM, "curbase_s2", "curbase_s3"):
        arm = tmp_path / f"outer_{tag}"
        (arm / "ink_metric").mkdir(parents=True)
        (arm / "ink_metric/metrics.json").write_text("{}")
        (arm / "satisfaction_metrics_fitted.json").write_text("{}")
    out = tmp_path / "gate.json"
    monkeypatch.setattr(
        sys, "argv", ["gate", "--spiral-out", str(tmp_path), "--json", str(out)]
    )
    gate.main()
    report = capsys.readouterr().out
    assert "analyse_anchor_ablation.py" not in report
    assert "INCOMPLETE" in report and "129" in report
    data = json.loads(out.read_text())
    assert data["passed"] == []
    assert data["excluded"] == []
    assert all(r["missing_windings"] == [129] for r in data["results"])


def test_mismatched_coordinate_grids_are_rejected(tmp_path):
    ref = _fit(tmp_path, gate.REF_ARM, [120])
    tifffile.imwrite(
        ref / f"w120_{gate.REF_ARM}/z.tif", np.ones((1, 2), dtype=np.float32)
    )
    with pytest.raises(ValueError, match="w120"):
        identity.load_points(str(ref), gate.REF_ARM, 120, np.random.default_rng(0))
