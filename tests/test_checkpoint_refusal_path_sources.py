"""Path sources that name no file are refused by name, not by traceback.

An empty path used to resolve to the working directory in
``local_checkpoint_path`` (``os.path.abspath("")`` is the cwd), so the
Lightning loader was handed a directory and the audit died with
``IsADirectoryError``. A directory given directly did the same, escaping
``checkpoint_is_zip`` (which only answers for the gate's ``ValueError``
refusals). A bytes-returning ``os.PathLike`` -- which the PathLike
protocol allows -- crashed the URL check with a bytes/str ``TypeError``.
"""

import os

import pytest

from vesuvius_autoresearch.core import checkpoint_refusal as refusal


class _BytesPath(os.PathLike):
    def __init__(self, path):
        self._path = os.fsencode(path)

    def __fspath__(self):
        return self._path


def test_an_empty_checkpoint_path_is_missing_not_the_working_directory():
    with pytest.raises(ValueError, match="refusing a missing checkpoint"):
        refusal.local_checkpoint_path("")
    with pytest.raises(ValueError, match="refusing a missing checkpoint"):
        refusal.require_zip_checkpoint("")


def test_a_directory_is_refused_as_a_non_zip_checkpoint(tmp_path):
    with pytest.raises(ValueError, match="refusing a non-zip checkpoint"):
        refusal.require_zip_checkpoint(tmp_path)
    with pytest.raises(ValueError, match="refusing a non-zip checkpoint"):
        refusal.read_signature(str(tmp_path))


def test_a_path_through_a_file_is_missing(tmp_path):
    plain = tmp_path / "w.pt"
    plain.write_bytes(b"PK\x03\x04")
    with pytest.raises(ValueError, match="refusing a missing checkpoint"):
        refusal.require_zip_checkpoint(plain / "nested.pt")


def test_a_bytes_pathlike_names_the_same_file(tmp_path):
    checkpoint = tmp_path / "w.pt"
    checkpoint.write_bytes(b"PK\x03\x04rest")
    assert refusal.read_signature(_BytesPath(checkpoint)) == b"PK\x03\x04"
    refusal.require_zip_checkpoint(_BytesPath(checkpoint))
    assert refusal.local_checkpoint_path(_BytesPath(checkpoint)) == str(checkpoint)
