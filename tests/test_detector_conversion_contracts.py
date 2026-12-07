"""Failure and integrity checks for the CPU-only detector preparation boundary."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from vesuvius_autoresearch.core import fragment_conversion as conversion

REPO = Path(__file__).resolve().parents[1]


def source(tmp_path, *, dtype=np.uint16, shape=(5, 7), fragment_id="fragment"):
    root = tmp_path / "src" / fragment_id
    (root / "surface_volume").mkdir(parents=True)
    for index in range(2):
        Image.fromarray(np.full(shape, 200, dtype)).save(
            root / "surface_volume" / f"{index:02d}.tif"
        )
    for name in ("inklabels.png", "mask.png"):
        Image.fromarray(np.full(shape, 255, np.uint8)).save(root / name)
    return root


def run_conversion(tmp_path, *, fragment_id="fragment", **kwargs):
    return conversion.convert_fragment(
        fragment_id, tmp_path / "src", tmp_path / "dst", 0, 2, **kwargs
    )


@pytest.mark.parametrize("name", ["surface_volume/00.tif", "inklabels.png", "mask.png"])
@pytest.mark.parametrize("orientation", [3, 6])
def test_oriented_source_does_not_replace_a_previous_conversion(
    tmp_path, name, orientation
):
    src = source(tmp_path)
    run_conversion(tmp_path)
    previous = tree(tmp_path / "dst")
    path = src / name
    with Image.open(path) as image:
        values = np.array(image)
    exif = Image.Exif()
    exif[274] = orientation
    Image.fromarray(values).save(path, exif=exif)
    with pytest.raises(ValueError, match="identity orientation"):
        run_conversion(tmp_path)
    assert tree(tmp_path / "dst") == previous


@pytest.mark.parametrize("legacy", [False, True])
def test_oriented_converted_labels_are_not_ready_even_with_matching_hashes(
    tmp_path, legacy
):
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    path = output / "fragment_inklabels.png"
    with Image.open(path) as image:
        values = np.array(image)
    exif = Image.Exif()
    exif[274] = 3
    Image.fromarray(values).save(path, exif=exif)
    manifest_path = output / conversion.MANIFEST
    if legacy:
        manifest_path.unlink()
    else:
        manifest = json.loads(manifest_path.read_text())
        data = path.read_bytes()
        manifest["outputs"][path.name] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        manifest_path.write_text(json.dumps(manifest))
    ready, reason = status(tmp_path)
    assert not ready and "identity orientation" in reason


def tree(root):
    return {
        str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }


def status(tmp_path, *, fragment_id="fragment"):
    return conversion.conversion_status(tmp_path / "dst", fragment_id, 0, 2)


def test_completion_binds_exact_input_and_output_bytes(tmp_path):
    source(tmp_path)
    stats = run_conversion(tmp_path)
    root = tmp_path / "dst" / "fragment"
    manifest = json.loads((root / conversion.MANIFEST).read_text())
    assert manifest["z_range"] == [0, 2] and manifest["shape_yx"] == [5, 7]
    assert stats["0"]["u8_max"] == 0  # preserve the declared global high-byte scale
    for record in manifest["sources"]:
        data = Path(record["path"]).read_bytes()
        assert record["sha256"] == hashlib.sha256(data).hexdigest()
        assert record["bytes"] == len(data)
    for path, record in manifest["outputs"].items():
        data = (root / path).read_bytes()
        assert record == {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
    assert status(tmp_path) == (True, "verified output hashes")


@pytest.mark.parametrize("dtype", [np.uint8, np.int16, np.float32])
def test_wrong_source_dtype_never_publishes_black_or_wrapped_layers(tmp_path, dtype):
    source(tmp_path, dtype=dtype)
    with pytest.raises(ValueError, match="uint16"):
        run_conversion(tmp_path)
    assert not (tmp_path / "dst" / "fragment").exists()


@pytest.mark.parametrize(
    "array",
    [
        np.ones((2, 3), np.uint8),
        np.ones((2, 3), np.float32),
        np.ones((2, 3, 1), np.uint16),
    ],
)
def test_array_conversion_rejects_ambiguous_input(array):
    with pytest.raises(ValueError, match="2D uint16"):
        conversion.convert_layer_u16_to_u8(array)


def test_big_endian_uint16_uses_same_high_byte_scale():
    array = np.array([[0, 255, 256, 65535]], dtype=">u2")
    assert conversion.convert_layer_u16_to_u8(array).tolist() == [[0, 0, 1, 255]]


@pytest.mark.parametrize("file", ["surface_volume/01.tif", "inklabels.png", "mask.png"])
def test_late_source_failure_keeps_previous_generation_byte_identical(tmp_path, file):
    src = source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst" / "fragment"
    before = tree(output)
    Image.fromarray(np.full((5, 7), 65535, np.uint16)).save(
        src / "surface_volume/00.tif"
    )
    (src / file).unlink()
    with pytest.raises(FileNotFoundError):
        run_conversion(tmp_path)
    assert tree(output) == before
    assert status(tmp_path)[0]
    assert list((tmp_path / "dst").iterdir()) == [output]


@pytest.mark.parametrize("file", ["surface_volume/01.tif", "inklabels.png", "mask.png"])
def test_every_image_must_have_same_geometry(tmp_path, file):
    src = source(tmp_path)
    dtype = np.uint16 if file.endswith(".tif") else np.uint8
    Image.fromarray(np.zeros((6, 7), dtype)).save(src / file)
    with pytest.raises(ValueError, match="shape mismatch"):
        run_conversion(tmp_path)
    assert not (tmp_path / "dst" / "fragment").exists()


@pytest.mark.parametrize("kind", ["rgb", "stack", "oversize"])
def test_non_scalar_or_over_budget_sources_fail_before_decode(tmp_path, kind):
    src = source(tmp_path)
    path = src / "surface_volume/00.tif"
    if kind == "rgb":
        Image.fromarray(np.zeros((5, 7, 3), np.uint8)).save(path)
    elif kind == "stack":
        image = Image.fromarray(np.zeros((5, 7), np.uint16))
        image.save(path, save_all=True, append_images=[image])
    with pytest.raises(ValueError, match="pixel budget"):
        run_conversion(tmp_path, **({"max_pixels": 34} if kind == "oversize" else {}))


@pytest.mark.parametrize("start,end", [(2, 2), (-1, 2), (0, 513), (True, 2), (0.5, 2)])
def test_invalid_ranges_do_not_create_directories(tmp_path, start, end):
    with pytest.raises(ValueError, match="z_start"):
        conversion.convert_fragment(
            "fragment", tmp_path / "src", tmp_path / "dst", start, end
        )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "name", ["..", ".", "", "../escape", "/absolute", "nested/name", "nested\\name"]
)
def test_fragment_ids_cannot_escape_roots(tmp_path, name):
    with pytest.raises(ValueError, match="single directory"):
        conversion.convert_fragment(name, tmp_path / "src", tmp_path / "dst", 0, 2)
    assert list(tmp_path.iterdir()) == []


def test_source_destination_alias_is_rejected_before_writes(tmp_path):
    src = source(tmp_path)
    before = tree(src)
    with pytest.raises(ValueError, match="overlap"):
        conversion.convert_fragment(
            "fragment", tmp_path / "src", tmp_path / "src", 0, 2
        )
    assert tree(src) == before


def test_output_symlink_is_rejected(tmp_path):
    src = source(tmp_path)
    (tmp_path / "dst").mkdir()
    (tmp_path / "dst/fragment").symlink_to(src, target_is_directory=True)
    with pytest.raises(ValueError, match="overlap|nonsymlink"):
        run_conversion(tmp_path)


@pytest.mark.parametrize("replace_succeeds", [False, True])
@pytest.mark.parametrize(
    "fragment_id",
    ["fragment", "f" * 241, "f" + "\U0001f9ea" * 60],
    ids=["short", "ascii-limit", "multibyte-limit"],
)
def test_publication_rollback_or_success_is_one_complete_generation(
    tmp_path, monkeypatch, replace_succeeds, fragment_id
):
    src = source(tmp_path, fragment_id=fragment_id)
    run_conversion(tmp_path, fragment_id=fragment_id)
    output = tmp_path / "dst" / fragment_id
    before = tree(output)
    Image.fromarray(np.full((5, 7), 65535, np.uint16)).save(
        src / "surface_volume/00.tif"
    )
    real = Path.rename

    def rename(path, target):
        if (
            Path(target) == output
            and not path.name.endswith("-previous")
            and not replace_succeeds
        ):
            raise OSError("injected publish error")
        return real(path, target)

    monkeypatch.setattr(Path, "rename", rename)
    if replace_succeeds:
        run_conversion(tmp_path, fragment_id=fragment_id)
        assert tree(output) != before
    else:
        with pytest.raises(OSError, match="injected publish"):
            run_conversion(tmp_path, fragment_id=fragment_id)
        assert tree(output) == before
    assert status(tmp_path, fragment_id=fragment_id)[0]
    assert list((tmp_path / "dst").iterdir()) == [output]


@pytest.mark.parametrize(
    "fragment_id",
    ["fragment", "f" + "\U0001f9ea" * 60],
    ids=["short", "multibyte-limit"],
)
def test_rollback_failure_retains_recoverable_previous_generation(
    tmp_path, monkeypatch, fragment_id
):
    source(tmp_path, fragment_id=fragment_id)
    run_conversion(tmp_path, fragment_id=fragment_id)
    output = tmp_path / "dst" / fragment_id
    before = tree(output)
    real = Path.rename

    def rename(path, target):
        if Path(target) == output:
            raise OSError("injected rename error")
        return real(path, target)

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(RuntimeError, match="recover previous") as error:
        run_conversion(tmp_path, fragment_id=fragment_id)
    (backup,) = (tmp_path / "dst").iterdir()
    assert backup.name.endswith("-previous")
    assert str(backup) in str(error.value)
    assert tree(backup) == before


def test_exception_after_rename_keeps_backup_when_destination_blocks_rollback(
    tmp_path, monkeypatch
):
    src = source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    before = tree(output)
    Image.fromarray(np.full((5, 7), 65535, np.uint16)).save(
        src / "surface_volume/00.tif"
    )
    real = Path.rename

    def rename(path, target):
        result = real(path, target)
        if Path(target) == output:
            raise OSError("injected exception after completed rename")
        return result

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(RuntimeError, match="recover previous"):
        run_conversion(tmp_path)
    retained = list((tmp_path / "dst").glob(".fragment-*-previous"))
    assert len(retained) == 1 and tree(retained[0]) == before
    assert status(tmp_path)[0]


def test_zstd_tiff_sources_decode_from_the_hashed_capture(tmp_path):
    src = source(tmp_path)
    for index in range(2):
        path = src / "surface_volume" / f"{index:02d}.tif"
        try:
            Image.fromarray(np.full((5, 7), 50000, np.uint16)).save(
                path, compression="zstd"
            )
        except OSError as exc:
            pytest.skip(f"Pillow's libtiff lacks ZSTD support: {exc}")
        with Image.open(path) as image:
            assert image.tag_v2[259] == 50000
    stats = run_conversion(tmp_path)
    assert stats["0"]["u8_max"] == 195 and status(tmp_path)[0]


@pytest.mark.parametrize("target", ["source", "staged", "manifest"])
def test_changed_input_or_staged_output_blocks_publication(
    tmp_path, monkeypatch, target
):
    src = source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    before = tree(output)
    real = conversion._verify_sources

    def verify(records, limit):
        if target == "source":
            (src / "mask.png").write_bytes(b"changed")
        else:
            workspace = next((tmp_path / "dst").glob(".fragment-*"))
            path = "layers/00.tif" if target == "staged" else conversion.MANIFEST
            (workspace / path).write_bytes(b"changed")
        return real(records, limit)

    monkeypatch.setattr(conversion, "_verify_sources", verify)
    with pytest.raises(ValueError, match="changed"):
        run_conversion(tmp_path)
    assert tree(output) == before


@pytest.mark.parametrize("target", ["layer", "label", "mask", "manifest"])
def test_existing_but_corrupt_outputs_are_not_reusable(tmp_path, target):
    source(tmp_path)
    run_conversion(tmp_path)
    path = {
        "layer": "layers/00.tif",
        "label": "fragment_inklabels.png",
        "mask": "fragment_mask.png",
        "manifest": conversion.MANIFEST,
    }[target]
    (tmp_path / "dst/fragment" / path).write_bytes(b"corrupt")
    assert not status(tmp_path)[0]


def test_changed_valid_image_is_detected_by_manifest_and_legacy_is_explicit(tmp_path):
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    Image.fromarray(np.full((5, 7), 7, np.uint8)).save(output / "layers/00.tif")
    assert not status(tmp_path)[0]
    (output / conversion.MANIFEST).unlink()
    assert status(tmp_path) == (True, "legacy image checks; no source provenance")


def test_existing_fragment_permissions_are_preserved(tmp_path):
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    output.chmod(0o700)
    (output / "layers").chmod(0o700)
    (output / "layers/00.tif").chmod(0o600)
    (output / conversion.MANIFEST).chmod(0o640)
    run_conversion(tmp_path)
    assert output.stat().st_mode & 0o777 == 0o700
    assert (output / "layers").stat().st_mode & 0o777 == 0o700
    assert (output / "layers/00.tif").stat().st_mode & 0o777 == 0o600
    assert (output / conversion.MANIFEST).stat().st_mode & 0o777 == 0o640


@pytest.mark.parametrize(
    "root_mode,layers_mode", [(0o555, 0o755), (0o755, 0o555), (0o500, 0o500)]
)
def test_readonly_generation_is_replaced_without_cleanup_failure(
    tmp_path, root_mode, layers_mode
):
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    output.chmod(root_mode)
    (output / "layers").chmod(layers_mode)
    try:
        run_conversion(tmp_path)
        assert status(tmp_path)[0]
        assert output.stat().st_mode & 0o777 == root_mode
        assert (output / "layers").stat().st_mode & 0o777 == layers_mode
        assert list((tmp_path / "dst").iterdir()) == [output]
    finally:
        # Make pytest's own temporary-directory cleanup possible on failure too.
        for directory, _, _ in os.walk(tmp_path):
            Path(directory).chmod(0o700)


@pytest.mark.parametrize(
    "extra", ["annotations.nml", "layers/notes.txt", "custom_inklabels.tiff"]
)
def test_repairs_do_not_delete_unmanaged_user_files(tmp_path, extra):
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    (output / extra).write_bytes(b"user work")
    before = tree(output)
    with pytest.raises(ValueError, match="unmanaged"):
        run_conversion(tmp_path)
    assert tree(output) == before


def test_cli_check_is_no_write_no_source_read_and_no_training_import(tmp_path):
    # Import guard is in a fresh interpreter, not a fake replacement for Torch.
    code = """
import builtins, runpy, sys
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in {'torch', 'pytorch_lightning', 'wandb'} or '.detector' in name:
        raise RuntimeError('training import: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
sys.argv = [sys.argv[1], '--frag', 'fragment', '--z-start', '0', '--z-end', '2', '--src-root', '/no-such-source', '--dst-root', sys.argv[2], '--check']
runpy.run_path(sys.argv[0], run_name='__main__')
"""
    command = [
        sys.executable,
        "-c",
        code,
        str(REPO / "repro/gp_winner/convert_fragment.py"),
        str(tmp_path / "dst"),
    ]
    result = subprocess.run(
        command, cwd=tmp_path, text=True, capture_output=True, timeout=30
    )
    assert result.returncode == 2, result.stderr
    assert "NEEDS_CONVERSION" in result.stdout
    assert list(tmp_path.iterdir()) == []
    source(tmp_path)
    run_conversion(tmp_path)
    before = tree(tmp_path)
    result = subprocess.run(
        command, cwd=tmp_path, text=True, capture_output=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert "verified output hashes" in result.stdout
    assert tree(tmp_path) == before


def test_the_default_held_out_fragment_fits_the_pixel_budget(tmp_path):
    """PHercParis2Fr143, DetectorConfig's held-out fragment, is 14830 x 9506:
    140,973,980 pixels, above Pillow's warning level and the earlier 64 Mi cap."""
    shape = (14830, 9506)
    root = tmp_path / "src" / "fragment"
    (root / "surface_volume").mkdir(parents=True)
    Image.fromarray(np.full(shape, 200 * 256, np.uint16)).save(
        root / "surface_volume/00.tif", compression="tiff_lzw"
    )
    for name in ("inklabels.png", "mask.png"):
        Image.fromarray(np.zeros(shape, np.uint8)).save(root / name)
    conversion.convert_fragment("fragment", tmp_path / "src", tmp_path / "dst", 0, 1)
    assert conversion.conversion_status(tmp_path / "dst", "fragment", 0, 1) == (
        True,
        "verified output hashes",
    )


def _broken_png_chunk():
    """A PNG whose image data continues in a chunk of type NUL: Pillow raises
    SyntaxError, not OSError, while decoding it."""
    import io
    import struct
    import zlib

    buffer = io.BytesIO()
    Image.fromarray(np.full((5, 7), 255, np.uint8)).save(buffer, "PNG")
    data = buffer.getvalue()
    start = data.index(b"IDAT") - 4
    (length,) = struct.unpack(">I", data[start : start + 4])
    payload = data[start + 8 : start + 8 + length]

    def chunk(kind, body):
        crc = struct.pack(">I", zlib.crc32(kind + body))
        return struct.pack(">I", len(body)) + kind + body + crc

    half = len(payload) // 2
    return (
        data[:start]
        + chunk(b"IDAT", payload[:half])
        + chunk(b"\0\0\0\0", payload[half:])
        + data[start + 12 + length :]
    )


@pytest.mark.parametrize("kind", ["broken_png", "jpeg_label"])
def test_undecodable_outputs_read_as_needing_conversion(tmp_path, kind):
    """--check and reproduce rebuild such a fragment; they must not crash on it."""
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    if kind == "broken_png":
        (output / "fragment_mask.png").write_bytes(_broken_png_chunk())
        assert not status(tmp_path)[0]
    else:
        # A legacy layout's JPEG label has no n_frames; with no manifest it is usable.
        (output / "fragment_inklabels.png").unlink()
        (output / conversion.MANIFEST).unlink()
        Image.fromarray(np.full((5, 7), 255, np.uint8)).save(
            output / "fragment_inklabels.jpg"
        )
        assert status(tmp_path) == (True, "legacy image checks; no source provenance")


def test_an_interrupted_previous_conversion_is_rebuilt_not_refused(tmp_path):
    """The previous converter wrote each file through a hidden '.<name>.part'.
    Those are neither labels nor user files: a rebuild replaces them."""
    source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    (output / conversion.MANIFEST).unlink()
    (output / "layers/.01.tif.part").write_bytes(b"partial")
    (output / ".fragment_inklabels.png.part").write_bytes(b"partial")
    assert status(tmp_path) == (True, "legacy image checks; no source provenance")
    run_conversion(tmp_path)
    assert not list(output.rglob(".*.part"))
    assert status(tmp_path) == (True, "verified output hashes")


def test_an_interruption_between_the_renames_restores_the_previous_fragment(
    tmp_path, monkeypatch
):
    src = source(tmp_path)
    run_conversion(tmp_path)
    output = tmp_path / "dst/fragment"
    before = tree(output)
    Image.fromarray(np.full((5, 7), 65535, np.uint16)).save(
        src / "surface_volume/00.tif"
    )
    real = Path.rename

    def rename(path, target):
        result = real(path, target)
        if Path(target).name.endswith("-previous"):
            raise KeyboardInterrupt
        return result

    monkeypatch.setattr(Path, "rename", rename)
    with pytest.raises(KeyboardInterrupt):
        run_conversion(tmp_path)
    assert tree(output) == before
    assert list((tmp_path / "dst").iterdir()) == [output]
