"""Both spiralcheck studies must evaluate the selected fit's scored windings."""

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyse_spiralcheck_pinned_replication as pinned  # noqa: E402
import analyse_spiralcheck_validation as validation  # noqa: E402


def make_meshes(fitted, tag):
    for w in range(120, 130):
        (fitted / f"w{w}_spliced_{tag}").mkdir(parents=True)


@pytest.mark.parametrize("study", [validation, pinned])
@pytest.mark.parametrize("count", [0, 2])
def test_collect_requires_one_fit_per_tag_before_scoring(
    tmp_path, monkeypatch, study, count
):
    root = tmp_path / "study[1]"
    first, second = list(study.ARMS)[:2]
    monkeypatch.setattr(study, "ARMS", {t: study.ARMS[t] for t in (first, second)})
    monkeypatch.setattr(study, "SPIRAL_OUT", root)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout=study.SPIRALCHECK_COMMIT),
    )
    monkeypatch.setattr(
        study, "_run_intrinsic", lambda *a: pytest.fail("scored before checking fits")
    )
    make_meshes(root / f"a-patch_{first}" / "meshes" / f"fitted_{first}", first)
    (root / f"file-patch_{second}").touch()
    if count:
        make_meshes(root / f"a-patch_{second}" / "meshes" / f"fitted_{second}", second)
        (root / f"partial-patch_{second}").mkdir()

    with pytest.raises(ValueError, match=rf"{second}.*found {count}"):
        study.collect(tmp_path / "work")


def test_scored_links_can_only_be_reused_for_the_same_fit(tmp_path):
    old, new, dest = tmp_path / "old", tmp_path / "new", tmp_path / "scored_in"
    for fitted in (old, new):
        make_meshes(fitted, "test")
    validation._scored_subset(old, "test", dest)
    validation._scored_subset(old, "test", dest)
    assert len(list(dest.iterdir())) == 10
    with pytest.raises(ValueError, match="--work"):
        validation._scored_subset(new, "test", dest)
    assert all(link.samefile(old / link.name) for link in dest.iterdir())


@pytest.mark.parametrize("kind", ["extra", "dangling", "directory", "redirected"])
def test_unsafe_subset_is_left_intact(tmp_path, kind):
    fitted, dest = tmp_path / "fit", tmp_path / "scored_in"
    make_meshes(fitted, "test")
    if kind == "redirected":
        dest.symlink_to(fitted)
    else:
        dest.mkdir()
        link = dest / "w129_spliced_test"
        if kind == "extra":
            (dest / "w130_spliced_test").mkdir()
        elif kind == "dangling":
            link.symlink_to(tmp_path / "missing")
        else:
            link.mkdir()
    before = list(dest.iterdir())
    with pytest.raises(ValueError, match="--work"):
        validation._scored_subset(fitted, "test", dest)
    assert list(dest.iterdir()) == before


def test_missing_source_does_not_leave_partial_links(tmp_path):
    fitted, dest = tmp_path / "fit", tmp_path / "scored_in"
    make_meshes(fitted, "test")
    (fitted / "w129_spliced_test").rmdir()
    with pytest.raises(FileNotFoundError, match="w129_spliced_test"):
        validation._scored_subset(fitted, "test", dest)
    assert not dest.exists()


def test_literal_fit_and_partial_subset_with_relative_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root, dest = Path("study[1]"), Path("scored_in")
    tag = "test[2]"
    fitted = root / f"one-patch_{tag}"
    make_meshes(fitted, tag)
    (root / "other-patch_test2").mkdir()
    (root / f"file-patch_{tag}").touch()
    assert validation.resolve_fit_dirs(root, [tag]) == {tag: fitted}
    dest.mkdir()
    name = f"w120_spliced_{tag}"
    (dest / name).symlink_to(Path("..") / fitted / name)
    validation._scored_subset(fitted, tag, dest)
    assert len(list(dest.iterdir())) == 10
    assert all(link.samefile(fitted / link.name) for link in dest.iterdir())
