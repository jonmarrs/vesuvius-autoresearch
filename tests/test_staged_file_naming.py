"""Staging siblings keep a recognizable prefix within the filesystem name limit.

#579 renamed every staged file ``.staged-*``. The leftover checks that look for ``.{stem}-*`` beside an output
then matched nothing, and 20 tests in five files stopped checking cleanup. A full-length stem, the name before
#579, can break a valid long artifact name. The recognizable part now uses at most 64 filesystem bytes.
"""

import pytest

from vesuvius_autoresearch.core import new_artifacts


def test_a_failed_publication_leaves_nothing_beside_the_output(tmp_path):
    output = tmp_path / "export.pt"
    with pytest.raises(RuntimeError, match="interrupted"):
        with new_artifacts.staged_file(output, suffix=".pt") as staging:
            assert staging.parent == tmp_path
            assert staging.name.startswith(".export-") and staging.suffix == ".pt"
            staging.write_bytes(b"partial checkpoint")
            raise RuntimeError("interrupted")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("stem", "prefix"),
    [("r" * 250, "r" * 64), ("r" + "🧪" * 62, "r" + "🧪" * 15)],
    ids=["ascii", "utf8"],
)
def test_the_longest_valid_name_still_stages(tmp_path, stem, prefix):
    output = tmp_path / (stem + ".json")
    with new_artifacts.staged_file(output, suffix=".json") as staging:
        assert staging.name.startswith(f".{prefix}-")
        assert len(staging.name.encode()) < 255
        staging.write_text("{}")
    assert [p.name for p in tmp_path.iterdir()] == [output.name]
    assert output.read_text() == "{}"


def test_long_directory_name_stages_and_publishes(tmp_path):
    output = tmp_path / ("r" * 250 + ".zarr")
    with new_artifacts.publish_new(output) as staging:
        assert staging.parent.parent == tmp_path
        assert staging.parent.name.startswith("." + "r" * 64 + "-")
        (staging / "payload").write_bytes(b"new")

    assert list(tmp_path.iterdir()) == [output]
    assert (output / "payload").read_bytes() == b"new"


def test_long_suffix_is_preserved_during_new_file_staging(tmp_path):
    output = tmp_path / ("a." + "s" * 253)
    with pytest.raises(RuntimeError, match="interrupted"):
        with new_artifacts.publish_new_file(output) as staging:
            assert staging.suffix == output.suffix
            assert staging.is_file()
            staging.write_bytes(b"partial report")
            raise RuntimeError("interrupted")
    assert not list(tmp_path.iterdir())
