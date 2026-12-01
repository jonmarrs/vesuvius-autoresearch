from argparse import Namespace
from pathlib import Path
from stat import S_IMODE

import numpy as np
import pytest
import torch
import zarr

from scripts.inference.predict import (
    save_vc3d_zarr,
    write_prediction_metadata,
)


def test_save_vc3d_zarr_writes_ome_scale_metadata(tmp_path):
    out = tmp_path / "fiber.zarr"
    arr = np.full((8, 8), 127, dtype=np.uint8)

    save_vc3d_zarr(
        out,
        arr,
        name="Fiber Prediction",
        voxel_size_um=7.91,
        source_uri="local.zarr",
        origin_xyz=[1, 2, 3],
    )

    zattrs = __import__("json").loads((out / ".zattrs").read_text())
    transform = zattrs["multiscales"][0]["datasets"][0]["coordinateTransformations"][0]
    translation = zattrs["multiscales"][0]["datasets"][0]["coordinateTransformations"][
        1
    ]
    assert transform == {"type": "scale", "scale": [7.91, 7.91, 7.91]}
    assert translation["type"] == "translation"
    assert translation["translation"] == pytest.approx([3 * 7.91, 2 * 7.91, 1 * 7.91])
    assert (out / "meta.json").exists()
    assert (out / "0" / ".zarray").exists()
    assert zarr.open_group(str(out), mode="r")["0"].shape == (1, 8, 8)


def test_replacing_vc3d_level_zero_preserves_other_entries_and_modes(tmp_path):
    out = tmp_path / ("prediction-" + "x" * 233 + ".zarr")
    save_vc3d_zarr(out, np.full((3, 4), 17, dtype=np.uint8))
    group = zarr.open_group(str(out), mode="a")
    group.create_dataset("1", shape=(1, 2, 2), dtype="u1")[:] = 42
    zarr.consolidate_metadata(str(out))
    notes = out / "notes.txt"
    notes.write_text("keep alongside the generated level")
    out.chmod(0o750)
    (out / ".zattrs").chmod(0o644)
    (out / ".zmetadata").chmod(0o640)
    (out / "meta.json").chmod(0o640)

    save_vc3d_zarr(out, np.full((5, 6), 19, dtype=np.uint8))

    group = zarr.open_consolidated(str(out), mode="r")
    assert group["0"].shape == (1, 5, 6)
    np.testing.assert_array_equal(group["0"][0], 19)
    np.testing.assert_array_equal(group["1"][0], 42)
    assert notes.read_text() == "keep alongside the generated level"
    assert S_IMODE(out.stat().st_mode) == 0o750
    assert S_IMODE((out / ".zattrs").stat().st_mode) == 0o644
    assert S_IMODE((out / ".zmetadata").stat().st_mode) == 0o640
    assert S_IMODE((out / "meta.json").stat().st_mode) == 0o640
    assert list(tmp_path.iterdir()) == [out]


def test_write_prediction_metadata_records_fiber_vc3d_artifacts(tmp_path):
    args = Namespace(
        uri="local_data/scroll/0",
        x=10,
        y=20,
        z=30,
        width=64,
        height=64,
        patch_size=64,
        voxel_size_um=7.91,
    )
    path = tmp_path / "meta.json"

    write_prediction_metadata(
        path,
        args,
        {"patch_size": 64, "scroll_id": "Scroll 2"},
        "ink.zarr",
        "prediction.png",
        {"mean": 0.1, "std": 0.2, "max": 0.3},
        fiber_zarr_path="fiber.zarr",
        fiber_stats={"mean": 0.4, "std": 0.5, "max": 0.6},
    )

    metadata = __import__("json").loads(path.read_text())
    assert metadata["vc3d_zarr_path"] == str(Path("ink.zarr").resolve())
    assert metadata["fiber_vc3d_zarr_path"] == str(Path("fiber.zarr").resolve())
    assert metadata["scale_bar_cm"] is False
    assert metadata["fiber_stats"]["max"] == 0.6


# --- review of #579: a record is never published over a link ------------------------------------------------------


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
def test_a_record_is_not_published_over_a_linked_destination(tmp_path, kind):
    """The record is written beside its destination and renamed into place. A destination that is a link is refused
    before that rename, so the file it shares is left as it was and no staged copy is left behind."""
    import os

    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_text("not a record")
    path = tmp_path / "meta.json"
    if kind == "symlink":
        path.symlink_to(elsewhere)
    else:
        os.link(elsewhere, path)
    args = Namespace(
        uri="local_data/scroll/0",
        x=10,
        y=20,
        z=30,
        width=64,
        height=64,
        patch_size=64,
        voxel_size_um=7.91,
    )
    with pytest.raises(ValueError, match="nonsymlink regular file without hard links"):
        write_prediction_metadata(
            path,
            args,
            {"patch_size": 64},
            "ink.zarr",
            "prediction.png",
            {"mean": 0.1, "std": 0.2, "max": 0.3},
        )
    assert path.is_symlink() == (kind == "symlink")
    assert path.read_text() == elsewhere.read_text() == "not a record"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["elsewhere.json", "meta.json"]


# --- review of #581: a regional array is never written as a pickle --------------------------------------------------


@pytest.mark.parametrize("kind", ["ink", "weight"])
def test_a_regional_array_is_never_written_as_a_pickle(tmp_path, kind):
    """Each regional NPY is staged beside its destination and saved without pickling. An object array is refused
    while it is staged, so the previous array is left as it was and no staged copy is left behind."""
    from types import SimpleNamespace

    from scripts.inference.predict import stage_regional_outputs

    destination = tmp_path / f"region_{kind}.npy"
    np.save(destination, np.zeros((2, 3), dtype=np.float32))
    before = destination.read_bytes()
    objects = np.array([{"not": "numeric"}], dtype=object)
    with pytest.raises(ValueError, match="allow_pickle=False"):
        with stage_regional_outputs(
            SimpleNamespace(directory=tmp_path, stem="region"),
            {"ink": (objects, "Ink")} if kind == "ink" else {},
            {},
            blend_weights=objects if kind == "weight" else None,
            voxel_size_um=7.91,
            source_uri="local.zarr",
            origin_xyz=[0, 0, 0],
        ):
            pytest.fail("an object array was staged")
    assert destination.read_bytes() == before
    assert [path.name for path in tmp_path.iterdir()] == [destination.name]


# --- review of #583: the previous VC3D store, checked before staging and again before it is replaced -------------


def _previous_store(tmp_path):
    out = tmp_path / "ink.zarr"
    save_vc3d_zarr(out, np.full((3, 4), 17, dtype=np.uint8))
    return out


def _level_zero(out):
    return zarr.open_group(str(out), mode="r")["0"][0]


@pytest.mark.parametrize("when", ["before staging", "while staging"])
def test_a_link_in_the_previous_store_is_refused_before_it_is_replaced(tmp_path, when):
    """The previous store is checked for links before its other entries are copied, and again before it is replaced.
    A link there when staging begins is refused before anything is staged, and one made while the replacement is
    staged is refused before the rename. Either way the store, the link and its target are left as they were."""
    from scripts.inference.predict import stage_vc3d_zarr

    out = _previous_store(tmp_path)
    elsewhere = tmp_path / "elsewhere.txt"
    elsewhere.write_text("not an output")
    link = out / "notes.txt"
    if when == "before staging":
        link.symlink_to(elsewhere)
    with pytest.raises(ValueError, match="nonsymlink regular file"):
        with stage_vc3d_zarr(out, np.full((5, 6), 19, dtype=np.uint8)):
            if when == "before staging":
                pytest.fail("a store holding a link was staged")
            link.symlink_to(elsewhere)
    assert link.is_symlink() and elsewhere.read_text() == "not an output"
    np.testing.assert_array_equal(_level_zero(out), np.full((3, 4), 17))
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "elsewhere.txt",
        "ink.zarr",
    ]


def test_a_previous_level_zero_that_is_a_file_is_refused(tmp_path):
    """A previous store whose level 0 is a file, not an array directory, is refused before anything is staged."""
    import shutil

    from scripts.inference.predict import stage_vc3d_zarr

    out = _previous_store(tmp_path)
    shutil.rmtree(out / "0")
    (out / "0").write_bytes(b"not a level")
    with pytest.raises(ValueError, match="existing VC3D level 0 must be a directory"):
        with stage_vc3d_zarr(out, np.full((5, 6), 19, dtype=np.uint8)):
            pytest.fail("a store with a file for level 0 was staged")
    assert (out / "0").read_bytes() == b"not a level"
    assert [path.name for path in tmp_path.iterdir()] == ["ink.zarr"]


def test_a_retained_file_keeps_its_mode(tmp_path):
    """Entries beside the generated level are copied into the replacement with their modes. A retained script stays
    executable, which a plain copy, made with the default mode for new files, never is."""
    out = _previous_store(tmp_path)
    script = out / "view.sh"
    script.write_text("#!/bin/sh\n")
    script.chmod(0o750)
    save_vc3d_zarr(out, np.full((5, 6), 19, dtype=np.uint8))
    np.testing.assert_array_equal(_level_zero(out), np.full((5, 6), 19))
    assert script.read_text() == "#!/bin/sh\n"
    assert S_IMODE(script.stat().st_mode) == 0o750


@pytest.mark.parametrize("missing", [".zattrs", "meta.json"])
def test_a_previous_store_without_a_metadata_file_is_replaced(tmp_path, missing):
    """Only the metadata files the previous store has give their modes to the replacement. A store without one is
    still replaced, and the replacement has the file."""
    import json

    out = _previous_store(tmp_path)
    (out / missing).unlink()
    save_vc3d_zarr(out, np.full((5, 6), 19, dtype=np.uint8), voxel_size_um=2.0)
    meta = json.loads((out / "meta.json").read_text())
    assert (meta["width"], meta["height"], meta["voxelsize"]) == (6, 5, 2.0)
    zattrs = json.loads((out / ".zattrs").read_text())
    assert zattrs["multiscales"][0]["datasets"][0]["path"] == "0"
    np.testing.assert_array_equal(_level_zero(out), np.full((5, 6), 19))


# --- review of #588: invalidating two records, and refusing a linked one ------------------------------------------


def test_invalidating_both_records_leaves_neither_and_no_backup(tmp_path):
    """With both the canonical record and a custom one present, the first is moved aside while the second is removed.
    Once both are gone, the private folder that held the first is removed as well."""
    from scripts.inference.predict import invalidate_prediction_metadata

    custom = tmp_path / "custom.json"
    (tmp_path / "region_meta.json").write_text("canonical record")
    custom.write_text("custom record")
    assert invalidate_prediction_metadata(tmp_path, "region", str(custom)) == str(
        custom
    )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("linked", ["region_meta.json", "custom.json"])
def test_a_linked_record_is_refused_before_either_is_removed(tmp_path, linked):
    """Each existing record must be a regular file without other links before either is moved or removed. A record
    that is a symbolic link is refused, and both records, and the link's target, are left as they were."""
    from scripts.inference.predict import invalidate_prediction_metadata

    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_text("not a record")
    for name in ("region_meta.json", "custom.json"):
        if name == linked:
            (tmp_path / name).symlink_to(elsewhere)
        else:
            (tmp_path / name).write_text("a record")
    with pytest.raises(ValueError, match="nonsymlink regular file"):
        invalidate_prediction_metadata(
            tmp_path, "region", str(tmp_path / "custom.json")
        )
    assert (tmp_path / linked).is_symlink() and elsewhere.read_text() == "not a record"
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == ["custom.json", "elsewhere.json", "region_meta.json"]
