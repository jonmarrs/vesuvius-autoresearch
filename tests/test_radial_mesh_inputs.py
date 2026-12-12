"""Synthetic tifxyz inputs for the two radial axis measurements."""

import numpy as np
import pytest
import tifffile

from scripts import (
    analyse_flatten_transmission as flatten,
    measure_radial_displacement as radial,
)


def _mesh(folder, x):
    folder.mkdir(parents=True)
    for coord, values in {"x": [x, 999], "y": [7, 999], "z": [1, 0]}.items():
        tifffile.imwrite(folder / f"{coord}.tif", np.array([values], dtype=np.float32))


def _fit(root, name="a-patch_seed02", winding="w120"):
    return root / name / "meshes" / "part" / f"{winding}_spliced_1"


def _reference(root):
    return root / flatten.MESH_SRC / "meshes" / "w120_spliced_1"


def test_shared_axis_uses_only_the_requested_study(tmp_path):
    _mesh(_fit(tmp_path / "run[1]"), 12)
    _mesh(_fit(tmp_path / "run1"), 97)
    assert radial.shared_axis(str(tmp_path / "run[1]"), ["seed02"]) == (12, 7)


def test_flatten_axis_uses_only_the_requested_study(tmp_path):
    _mesh(_reference(tmp_path / "run[1]"), 12)
    _mesh(_reference(tmp_path / "run1"), 97)
    assert flatten.mesh_axis(tmp_path / "run[1]") == (12, 7)


def test_missing_study_cannot_borrow_a_winding(tmp_path):
    _mesh(_fit(tmp_path / "run1"), 97)
    assert radial._points(str(tmp_path / "run?"), "seed02", "w120") is None


def test_tag_is_a_literal_suffix(tmp_path):
    _mesh(_fit(tmp_path, "a-patch_seed[2]"), 12)
    _mesh(_fit(tmp_path, "a-patch_seed2"), 97)
    assert radial.shared_axis(str(tmp_path), ["seed[2]"]) == (12, 7)


@pytest.mark.parametrize("second_winding", ["w120", "w121"])
def test_shared_axis_refuses_to_mix_reruns(tmp_path, second_winding):
    _mesh(_fit(tmp_path), 12)
    _mesh(_fit(tmp_path, "b-patch_seed02", second_winding), 97)
    with pytest.raises(ValueError, match="seed02.*2 fit"):
        radial.shared_axis(str(tmp_path), ["seed02"])


def test_duplicate_winding_within_one_fit_is_ambiguous(tmp_path):
    first = _fit(tmp_path)
    _mesh(first, 12)
    _mesh(first.with_name("w120_spliced_2"), 97)
    with pytest.raises(ValueError, match="seed02.*w120.*2 mesh"):
        radial.shared_axis(str(tmp_path), ["seed02"])


@pytest.mark.parametrize("empty", [True, False])
def test_axis_requires_valid_local_points(tmp_path, empty):
    root = tmp_path / "run[1]"
    for mesh in (_reference, _fit):
        _mesh(mesh(tmp_path / "run1"), 97)
        if not empty:
            _mesh(mesh(root), 12)
            tifffile.imwrite(mesh(root) / "z.tif", np.zeros((1, 2), dtype=np.float32))
    with pytest.raises(ValueError, match="no valid mesh points"):
        radial.shared_axis(str(root), ["seed02"])
    with pytest.raises(ValueError, match="no valid mesh points"):
        flatten.mesh_axis(root)


def test_shared_axis_keeps_distinct_windings_and_ignores_regular_files(tmp_path):
    first = _fit(tmp_path)
    _mesh(first, 12)
    _mesh(_fit(tmp_path, winding="w121"), 18)
    (tmp_path / "note-patch_seed02").touch()
    first.with_name("w120_spliced_notes").touch()
    assert radial.shared_axis(str(tmp_path), ["seed02", "missing"]) == (15, 7)
