"""Both spiralcheck studies must evaluate the selected fit's scored windings."""

import json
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


@pytest.mark.parametrize("study", [validation, pinned])
@pytest.mark.parametrize(
    "metrics",
    [
        {"summary": {"total_fg_pixels": True}},
        {"summary": {"total_pixels": 2, "total_fg_pixels": 3}},
        {
            "summary": {"total_pixels": 2, "total_fg_pixels": 1},
            "strips": [{"total_pixels": 2, "fg_pixels": 0}],
        },
    ],
)
def test_bad_last_count_stops_collection_before_scoring(
    tmp_path, monkeypatch, study, metrics
):
    monkeypatch.setattr(study, "SPIRAL_OUT", tmp_path)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout=study.SPIRALCHECK_COMMIT),
    )
    monkeypatch.setattr(
        study, "_run_intrinsic", lambda *a: pytest.fail("started scoring")
    )
    for tag, config in study.ARMS.items():
        (tmp_path / f"run-patch_{tag}").mkdir()
        arm = config[1] if study is validation else f"outer_{tag}"
        path = tmp_path / arm / "ink_metric" / "metrics.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"summary":{"total_fg_pixels":0}}')
    path.write_text(json.dumps(metrics))
    work = tmp_path / "work"
    with pytest.raises(ValueError, match=arm):
        study.collect(work)
    assert not work.exists()


@pytest.mark.parametrize(
    "record",
    [
        '{"summary":{"satisfied_area_fraction":true}}',
        '{"summary":{"satisfied_area_fraction":1.01}}',
        '{"summary":{}}',
        '{"summary":null}',
        "{}",
        "{",
    ],
)
def test_bad_last_satisfaction_stops_collection_before_scoring(
    tmp_path, monkeypatch, record
):
    monkeypatch.setattr(validation, "SPIRAL_OUT", tmp_path)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout=validation.SPIRALCHECK_COMMIT),
    )
    monkeypatch.setattr(validation, "collect_ink", lambda work: 1)
    monkeypatch.setattr(
        validation, "_run_intrinsic", lambda *a: pytest.fail("started scoring")
    )
    for tag in validation.ARMS:
        fit = tmp_path / f"run-patch_{tag}"
        fit.mkdir()
        path = fit / "satisfaction_metrics_fitted.json"
        path.write_text('{"summary":{"satisfied_area_fraction":0.5}}')
    path.write_text(record)
    work = tmp_path / "work"
    with pytest.raises(ValueError, match=rf"{tag}.*satisfied_area_fraction"):
        validation.collect(work)
    assert not work.exists()


def raw_metrics():
    return {
        "violated_bin_fraction": 0,
        "collapsed_bin_fraction": 1,
        "n_inflated": 1,
        "n_bins_checked": 50,
        "median_pitch": 18,
    }


@pytest.mark.parametrize(
    "scope,ids",
    [
        ("scored", None),
        ("scored", list(range(120, 129))),
        ("scored", list(range(119, 130))),
        ("scored", [120.0, *range(121, 130)]),
        ("scored", [[120], *range(121, 130)]),
        ("scored", list(range(129, 119, -1))),
        ("all", list(range(120))),
        ("all", [11, *range(11, 130)]),
        ("all", [True, *range(11, 130)]),
    ],
)
def test_rejects_invalid_raw_winding_ids(tmp_path, monkeypatch, scope, ids):
    raw = raw_metrics()
    if ids is not None:
        raw["winding_ids"] = ids
    report = {
        "intrinsic": raw,
        "meta": {"n_windings": validation.WINDING_COUNTS[scope]},
    }
    (tmp_path / "report.json").write_text(json.dumps(report))
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: None)
    with pytest.raises(ValueError, match=r"report\.json.*intrinsic\.winding_ids"):
        validation._run_intrinsic(tmp_path, tmp_path, scope)


@pytest.mark.parametrize("study", [validation, pinned])
@pytest.mark.parametrize(
    "bad_run,field",
    [
        ("run1", "n_inflated"),
        ("run2", "n_inflated"),
        ("run1", "n_windings"),
        ("run2", "n_windings"),
        ("run1", "winding_ids"),
        ("run2", "winding_ids"),
        (None, None),
    ],
)
def test_collect_validates_both_reports_before_comparing(
    tmp_path, monkeypatch, capsys, study, bad_run, field
):
    tag = next(iter(study.ARMS))
    monkeypatch.setattr(study, "ARMS", {tag: study.ARMS[tag]})
    monkeypatch.setattr(study, "SPIRAL_OUT", tmp_path)
    monkeypatch.setattr(study, "collect_ink", lambda work: 1)
    monkeypatch.setattr(validation, "collect_satisfaction", lambda fit: 0.5)
    monkeypatch.setattr(pinned, "meshes_match", lambda *a: True)
    fit = tmp_path / f"run-patch_{tag}"
    make_meshes(fit / "meshes" / f"fitted_{tag}", tag)

    def run(cmd, **kwargs):
        if cmd[0] == "git":
            return SimpleNamespace(stdout=study.SPIRALCHECK_COMMIT)
        out = Path(cmd[cmd.index("--out") + 1])
        raw = raw_metrics()
        count = 120 if out.name.startswith("all_") else 10
        # The full family need not have consecutive IDs outside the scored subset.
        raw["winding_ids"] = (
            [1, *range(11, 130)] if count == 120 else list(range(120, 130))
        )
        if bad_run and out.name.endswith(bad_run):
            if field == "n_windings":
                count -= 1
            elif field == "winding_ids":
                if count == 10:
                    raw["winding_ids"] = list(range(119, 129))
            else:
                # True compares equal to 1 even when the repeat is corrupt.
                raw["n_inflated"] = True
        elif not bad_run and out.name.endswith("run2"):
            # Same fraction, different raw counts must still fail repeatability.
            raw.update(n_inflated=2, n_bins_checked=100)
        report = {"intrinsic": raw, "meta": {"n_windings": count}}
        (out / "report.json").write_text(json.dumps(report))

    monkeypatch.setattr(subprocess, "run", run)
    dest = tmp_path / "collection.json"
    dest.write_text("prior collection")
    monkeypatch.setattr(
        sys,
        "argv",
        ["study", "collect", "--work", str(tmp_path / "work"), "--json", str(dest)],
    )
    if bad_run:
        with pytest.raises(SystemExit) as exc:
            study.main()
        assert exc.value.code == 2
        err = capsys.readouterr().err
        assert tag in err and bad_run in err and field in err
        assert dest.read_text() == "prior collection"
    else:
        assert study.main() == 0
        collection = json.loads(dest.read_text())
        row = collection["fits"][tag]
        assert row["scored_winding_ids"] == list(range(120, 130))
        if study is validation:
            assert row["all_winding_ids"] == [1, *range(11, 130)]
        assert collection["collection_version"] == 2
        assert row["scored_n_windings"] == 10
        assert row["scored"]["inflated_bin_fraction"] == 0.02
        expected = {"all": False, "scored": False} if study is validation else False
        assert row["deterministic"] == expected


@pytest.mark.parametrize(
    "study,folder,field",
    [
        (validation, "spiralcheck_validation", "total_fg_pixels"),
        (pinned, "spiralcheck_pinned", "total_fg_pixels"),
        (validation, "spiralcheck_validation", "satisfied_area_fraction"),
    ],
)
@pytest.mark.parametrize(
    "value", [True, False, -1, 1.5, "2", "0.5", None, float("nan"), float("inf")]
)
def test_invalid_saved_measurement_preserves_verdict(
    tmp_path, monkeypatch, capsys, study, folder, field, value
):
    assert_replay_refused(tmp_path, monkeypatch, capsys, study, folder, field, value)


MISSING = object()


@pytest.mark.parametrize("scope,expected", [("all", 120), ("scored", 10)])
def test_validation_requires_registered_winding_counts(
    tmp_path, monkeypatch, capsys, scope, expected
):
    for value in (
        MISSING,
        None,
        True,
        float(expected),
        str(expected),
        expected - 1,
        expected + 1,
    ):
        assert_replay_refused(
            tmp_path,
            monkeypatch,
            capsys,
            validation,
            "spiralcheck_validation",
            f"{scope}_n_windings",
            value,
        )


@pytest.mark.parametrize(
    "study,folder",
    [(validation, "spiralcheck_validation"), (pinned, "spiralcheck_pinned")],
)
def test_replay_requires_complete_winding_ids(
    tmp_path, monkeypatch, capsys, study, folder
):
    archive = (
        Path(__file__).resolve().parents[1] / "reports" / folder / "collected.json"
    )
    data = json.loads(archive.read_text())
    legacy = study.decide(data)
    data["collection_version"] = 2
    rows = data["fits"]
    for row in rows.values():
        row["scored_n_windings"] = 10
    # Losing every list in a new archive must not trigger the legacy fallback.
    assert "winding_ids" in replay_error(tmp_path, monkeypatch, capsys, study, data)
    for row in rows.values():
        row["scored_winding_ids"] = list(range(120, 130))
        if study is validation:
            row["all_winding_ids"] = [1, *range(11, 130)]
    assert study.decide(data) == legacy

    tag = next(reversed(rows))
    scopes = ("all", "scored") if study is validation else ("scored",)
    for scope in scopes:
        field = f"{scope}_winding_ids"
        valid = rows[tag][field]
        rows[tag][field] = list(range(120)) if scope == "all" else list(range(119, 129))
        error = replay_error(tmp_path, monkeypatch, capsys, study, data)
        assert tag in error and field in error
        del rows[tag][field]
        error = replay_error(tmp_path, monkeypatch, capsys, study, data)
        assert tag in error and field in error
        rows[tag][field] = valid

    # Dropping just the marker must not disable checks on surviving lists.
    del data["collection_version"]
    del rows[tag]["scored_winding_ids"]
    error = replay_error(tmp_path, monkeypatch, capsys, study, data)
    assert tag in error and "scored_winding_ids" in error


def test_pinned_legacy_exemption_is_limited_to_unversioned_data(
    tmp_path, monkeypatch, capsys
):
    archive = (
        Path(__file__).resolve().parents[1]
        / "reports/spiralcheck_pinned/collected.json"
    )
    data = json.loads(archive.read_text())
    for version in (None, True, 2.0, 3):
        data["collection_version"] = version
        assert "collection_version" in replay_error(
            tmp_path, monkeypatch, capsys, pinned, data
        )
    data["collection_version"] = 2
    assert "scored_n_windings" in replay_error(
        tmp_path, monkeypatch, capsys, pinned, data
    )


def test_pinned_replay_accepts_legacy_or_complete_counts(tmp_path, monkeypatch, capsys):
    archive = (
        Path(__file__).resolve().parents[1]
        / "reports/spiralcheck_pinned/collected.json"
    )
    data = json.loads(archive.read_text())
    legacy = pinned.decide(data)
    for row in data["fits"].values():
        row["scored_n_windings"] = 10
    assert pinned.decide(data) == legacy
    tag = "baseline01"
    for value in (9, 10.0, MISSING):
        if value is MISSING:
            del data["fits"][tag]["scored_n_windings"]
        else:
            data["fits"][tag]["scored_n_windings"] = value
        error = replay_error(tmp_path, monkeypatch, capsys, pinned, data)
        assert tag in error and "scored_n_windings" in error


@pytest.mark.parametrize(
    "flags",
    [
        MISSING,
        {},
        {"all": True},
        {"scored": True},
        {"all": True, "scored": True, "other": False},
        {"all": 1, "scored": True},
        {"all": True, "scored": "false"},
        {"all": False, "scored": None},
        True,
        None,
    ],
)
def test_invalid_scope_flags_preserve_verdict(tmp_path, monkeypatch, capsys, flags):
    assert_replay_refused(
        tmp_path,
        monkeypatch,
        capsys,
        validation,
        "spiralcheck_validation",
        "deterministic",
        flags,
    )


@pytest.mark.parametrize("field", ["deterministic", "meshes_match"])
@pytest.mark.parametrize("value", [MISSING, 1, 0, "false", None])
def test_invalid_pinned_flags_preserve_verdict(
    tmp_path, monkeypatch, capsys, field, value
):
    assert_replay_refused(
        tmp_path, monkeypatch, capsys, pinned, "spiralcheck_pinned", field, value
    )


def assert_replay_refused(tmp_path, monkeypatch, capsys, study, folder, field, value):
    archive = (
        Path(__file__).resolve().parents[1] / "reports" / folder / "collected.json"
    )
    data = json.loads(archive.read_text())
    tag = next(iter(data["fits"]))
    if value is MISSING:
        del data["fits"][tag][field]
    else:
        data["fits"][tag][field] = value
    error = replay_error(tmp_path, monkeypatch, capsys, study, data)
    assert tag in error and field in error


@pytest.mark.parametrize(
    "study,folder",
    [(validation, "spiralcheck_validation"), (pinned, "spiralcheck_pinned")],
)
@pytest.mark.parametrize("revision", [MISSING, None, True, "0" * 40, "d1b50e29"])
def test_wrong_revision_preserves_verdict(
    tmp_path, monkeypatch, capsys, study, folder, revision
):
    archive = (
        Path(__file__).resolve().parents[1] / "reports" / folder / "collected.json"
    )
    data = json.loads(archive.read_text())
    assert data["spiralcheck_commit"] == study.SPIRALCHECK_COMMIT
    if revision is MISSING:
        del data["spiralcheck_commit"]
    else:
        data["spiralcheck_commit"] = revision
    error = replay_error(tmp_path, monkeypatch, capsys, study, data)
    assert "spiralcheck_commit" in error and study.SPIRALCHECK_COMMIT in error


@pytest.mark.parametrize(
    "study,folder,scope",
    [
        (validation, "spiralcheck_validation", "all"),
        (validation, "spiralcheck_validation", "scored"),
        (pinned, "spiralcheck_pinned", "scored"),
    ],
)
@pytest.mark.parametrize(
    "metric,value",
    [
        ("violated_bin_fraction", True),
        ("collapsed_bin_fraction", False),
        ("inflated_bin_fraction", "0.5"),
        ("collapsed_bin_fraction", -0.01),
        ("inflated_bin_fraction", 1.01),
        ("violated_bin_fraction", float("nan")),
        ("median_pitch", MISSING),
        ("median_pitch", True),
        ("median_pitch", float("inf")),
        ("median_pitch", 10**400),
    ],
)
def test_invalid_saved_geometry_preserves_verdict(
    tmp_path, monkeypatch, capsys, study, folder, scope, metric, value
):
    archive = (
        Path(__file__).resolve().parents[1] / "reports" / folder / "collected.json"
    )
    data = json.loads(archive.read_text())
    tag = next(iter(data["fits"]))
    metrics = data["fits"][tag][scope]
    if value is MISSING:
        del metrics[metric]
    else:
        metrics[metric] = value
    error = replay_error(tmp_path, monkeypatch, capsys, study, data)
    assert tag in error and scope in error and metric in error


def replay_error(tmp_path, monkeypatch, capsys, study, data):
    src, out = tmp_path / "study.json", tmp_path / "verdict.json"
    src.write_text(json.dumps(data))
    out.write_text("prior report")
    monkeypatch.setattr(
        sys, "argv", ["study", "analyse", "--json", str(src), "--out", str(out)]
    )
    with pytest.raises(SystemExit) as exc:
        study.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert not output.out and out.read_text() == "prior report"
    return output.err
