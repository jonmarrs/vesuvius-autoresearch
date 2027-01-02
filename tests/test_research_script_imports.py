"""Inspecting research scripts must not run a study or overwrite a report."""

import importlib
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.mark.parametrize(
    "name",
    [
        "audit_corpus_integrity",
        "analyse_control_sensitivity",
        "check_villa_copy_tree",
        "samewinding_extension_posthoc",
        "seed_as_shared_nuisance",
        "afv_generator_default_zone_smoke",
        "run_afv_generator_seam_diag",
    ],
)
def test_import_needs_no_study_and_does_not_consume_argv(name, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["unrelated", "result"])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    before = sys.path.copy()
    monkeypatch.setitem(sys.modules, "inkdelta", None)
    monkeypatch.setitem(sys.modules, "zarr", None)
    script = importlib.import_module("scripts." + name)
    assert callable(script.main)
    assert sys.path == before
    assert not list(tmp_path.iterdir())


def test_empty_corpus_cannot_replace_a_report(tmp_path, monkeypatch):
    from scripts import audit_corpus_integrity as audit

    dest = tmp_path / "report.json"
    dest.write_text("previous")
    monkeypatch.setattr(
        sys, "argv", ["audit", str(dest), "--spiral-out", str(tmp_path)]
    )
    with pytest.raises(SystemExit, match="no scored runs"):
        audit.main()
    assert dest.read_text() == "previous"


@pytest.mark.parametrize("bad", [None, "ct", "field", "channels", "grid"])
def test_zone_smoke_builds_requested_context_and_field(tmp_path, monkeypatch, bad):
    import zarr

    from scripts import afv_generator_default_zone_smoke as smoke

    monkeypatch.setattr(sys, "path", sys.path.copy())
    from scripts import afv_generator_default_zone as zone

    monkeypatch.setitem(sys.modules, "afv_generator_default_zone", zone)
    for name, value in {"CUBE": "fixture", "SIDE": 4, "PAD": 1, "SIZE": 2}.items():
        monkeypatch.setattr(zone, name, value)
    monkeypatch.setattr(
        zone, "block_crops", lambda cli, shape: [(None, None, np.zeros(3, int), shape)]
    )

    root = tmp_path / "study [1]"
    work = tmp_path / "work"
    monkeypatch.setattr(sys, "argv", ["smoke", str(work), "--afv-root", str(root)])
    source = np.arange(8, dtype=np.uint8).reshape(2, 2, 2)
    field = np.arange(24, dtype=np.uint8).reshape(2, 2, 2, 3)
    if bad == "ct":
        source = np.full(source.shape, 256, np.uint16)
    elif bad == "field":
        field = np.full(field.shape, 257, np.uint16)
    elif bad == "channels":
        field = field[..., :2]
    elif bad == "grid":
        source = source[:1]
    zarr.array(source, store=str(root / "zarr/fixture.zarr"))
    cache = root / "block_seams/fixture"
    cache.mkdir(parents=True)
    np.save(cache / "prob_one.npy", field)
    if bad:
        with pytest.raises(SystemExit, match="CT cube|invalid zone cache field"):
            smoke.main()
        assert not list(work.iterdir())
        return
    smoke.main()
    assert (work / "zone-smoke.txt").read_text() == "ready\n"
    with pytest.raises(SystemExit, match="empty directory"):
        smoke.main()
    expected = np.ones((4, 4, 4), np.uint8)
    expected[1:3, 1:3, 1:3] = source
    np.testing.assert_array_equal(np.load(work / "context.npy"), expected)
    expected_field = np.zeros((4, 4, 4, 3), np.uint8)
    expected_field[1:3, 1:3, 1:3] = field
    np.testing.assert_array_equal(np.load(work / "prob_block_0.npy"), expected_field)


def test_corpus_audit_reads_selected_folder_and_prefers_render_log(
    tmp_path, monkeypatch
):
    import json

    from scripts import audit_corpus_integrity as audit

    root = tmp_path / "run[1]"
    arm = root / "sample"
    (arm / "ink_metric").mkdir(parents=True)
    (arm / "ink_metric/metrics.json").write_text("{}")
    log = root / "sample.render.log"
    log.touch()
    (root / "sample_render.log").touch()

    def load_run(folder, source):
        assert folder == arm and source == log
        return SimpleNamespace(
            total_fg_pixels=17, findings=[SimpleNamespace(code="example", level="WARN")]
        )

    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setitem(
        sys.modules, "inkdelta.runs", SimpleNamespace(load_run=load_run)
    )
    dest = tmp_path / "report.json"
    monkeypatch.setattr(sys, "argv", ["audit", str(dest), "--spiral-out", str(root)])
    audit.main()
    assert json.loads(dest.read_text()) == [
        {"arm": "sample", "fg": 17, "log": str(log), "fail": [], "warn": ["example"]}
    ]


def test_control_sensitivity_help_without_inkdelta(tmp_path):
    import subprocess

    script = (
        Path(__file__).resolve().parents[1] / "scripts/analyse_control_sensitivity.py"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-S", str(script), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert "--spiral-out" in result.stdout
    assert not list(tmp_path.iterdir())


def test_control_sensitivity_reuses_each_arm_only_within_one_report(
    tmp_path, monkeypatch
):
    import json

    from scripts import analyse_control_sensitivity as analysis

    reports = Path(__file__).resolve().parents[1] / "reports"
    scores = {
        row["arm"]: row["fg"]
        for row in json.loads((reports / "corpus_integrity_audit.json").read_text())
    }
    saved = json.loads((reports / "control_sensitivity.json").read_text())
    controls = [f"outer_curbase_s{i}" for i in range(1, 10)]
    treatments = [
        ["outer_nosamecur_s1", "outer_nosamecur_s2", "outer_nosamecur_s3"],
        ["outer_anchor10cov_pilot", "outer_anchor10cov_s2", "outer_anchor10cov_s3"],
    ]
    loaded = []
    pairs = []

    def load_run(folder, log):
        assert log is None
        loaded.append(folder)
        return SimpleNamespace(
            path=folder, total_fg_pixels=scores[folder.name], ok=True
        )

    def compare(a, b, build_a, build_b):
        assert (build_a, build_b) == ("edge", "edge")
        pairs.append(([r.path.name for r in a], [r.path.name for r in b]))
        return SimpleNamespace(
            verdict="fixture", interval={"rel": 0.0, "lo": -1.0, "hi": 1.0, "df": 2.0}
        )

    monkeypatch.setitem(
        sys.modules, "inkdelta.runs", SimpleNamespace(load_run=load_run)
    )
    monkeypatch.setitem(
        sys.modules, "inkdelta.compare", SimpleNamespace(compare=compare)
    )
    before = sys.path.copy()
    for root in (tmp_path / "first", tmp_path / "second"):
        loaded.clear()
        pairs.clear()
        dest = tmp_path / "result.json"
        monkeypatch.setattr(
            sys, "argv", ["analysis", "--spiral-out", str(root), "--json", str(dest)]
        )
        assert analysis.main() == 0
        assert sys.path == before
        assert loaded == [
            root / tag for tag in controls + treatments[0] + treatments[1]
        ]
        assert pairs == [
            (c, t) for t in treatments for c in (controls[:3], controls[3:], controls)
        ]
        result = json.loads(dest.read_text())
        assert result["control_cv"] == saved["control_cv"]
        assert list(result["effects"]) == list(saved["effects"])
        for study in result["effects"].values():
            assert list(study) == list(saved["control_cv"])


@pytest.mark.parametrize(
    ("ok", "fg"), [(False, None), (False, 42), (True, float("nan"))]
)
def test_control_sensitivity_stops_on_invalid_run(
    tmp_path, monkeypatch, capsys, ok, fg
):
    from scripts import analyse_control_sensitivity as analysis

    dest = tmp_path / "result.json"
    dest.write_text("previous")
    monkeypatch.setattr(
        sys, "argv", ["analysis", "--spiral-out", str(tmp_path), "--json", str(dest)]
    )
    failed = SimpleNamespace(total_fg_pixels=fg, ok=ok)
    monkeypatch.setitem(
        sys.modules, "inkdelta.runs", SimpleNamespace(load_run=lambda *_: failed)
    )
    monkeypatch.setitem(sys.modules, "inkdelta.compare", SimpleNamespace(compare=None))
    with pytest.raises(SystemExit):
        analysis.main()
    assert "outer_curbase_s1" in capsys.readouterr().err
    assert dest.read_text() == "previous"


def test_seam_diagnostic_help_and_errors_from_another_directory(
    tmp_path, monkeypatch, capfd
):
    from scripts import run_afv_generator_seam_diag as launcher

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    (tmp_path / "afv_generator_block_seams.py").write_text(
        "raise RuntimeError('shadow')\n"
    )
    before = sys.path.copy()
    assert launcher.main(["--help"]) == 0
    assert "--patched-stitch" in capfd.readouterr().out
    assert launcher.main(["cube", "unknown"]) == 2
    assert "invalid choice" in capfd.readouterr().err
    assert sys.path == before
    assert not (tmp_path / "cache").exists()


def test_seam_diagnostic_uses_local_helper_in_isolated_process(tmp_path):
    from scripts import run_afv_generator_seam_diag as launcher

    folder = tmp_path / "checkout with spaces"
    folder.mkdir()
    script = shutil.copy(launcher.__file__, folder)
    shutil.copy(launcher.DIAGNOSTIC, folder)
    (folder / "afv_generator_block_seams.py").write_text(
        "import sys\n"
        "CT = None\n"
        "def load(pr, patched):\n"
        "    assert sys.flags.isolated\n"
        "    assert str(pr) == 'source tree' and str(patched) == 'patch.py'\n"
        "    raise SystemExit(17)\n"
    )
    args = [
        sys.executable,
        script,
        "cube",
        "same",
        "--work",
        "work",
        "--pr",
        "source tree",
        "--patched-stitch",
        "patch.py",
        "--out",
        "result",
    ]
    assert subprocess.run(args, cwd=tmp_path, check=False).returncode == 17
    (folder / launcher.DIAGNOSTIC.name).write_text("raise SystemExit(0)\n")
    changed = subprocess.run(
        args, cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert changed.returncode != 0 and "SHA-256" in changed.stderr
    assert not (tmp_path / "result").exists()


def _diagnostic_stage():
    return Path(
        next(s.removeprefix("--out=") for s in sys.argv if s.startswith("--out="))
    )


def test_seam_diagnostic_stages_cache_and_publishes_once(tmp_path, monkeypatch):
    from scripts import run_afv_generator_seam_diag as launcher

    monkeypatch.chdir(tmp_path)
    out = tmp_path / "study results"
    cache = out / "cache" / "cube_2" / "same_0.npz"
    cache.parent.mkdir(parents=True)
    cache.write_bytes(b"old traces")
    previous = out / "cube_2_real.json"
    previous.write_text("other arm")
    report = out / "cube_2_same.json"
    argv = [
        "launcher",
        "cube_2",
        "same",
        "--work",
        "fields",
        "--pr",
        "source tree",
        "--patched-stitch",
        "patch.py",
        "--ct",
        "ct",
        "--out=study results",
    ]
    monkeypatch.setattr(sys, "argv", argv)

    def diagnose(path, run_name):
        assert path == str(launcher.DIAGNOSTIC) and run_name == "__main__"
        assert "--ct=ct" in sys.argv and "--pr=source tree" in sys.argv
        stage = _diagnostic_stage()
        assert not (stage / "cache").exists()
        (stage / "cache").mkdir()
        (stage / report.name).write_text("new")
        assert not report.exists()

    monkeypatch.setattr(launcher.runpy, "run_path", diagnose)
    launcher._run_with_fresh_cache()
    assert sys.argv is argv
    assert report.read_text() == "new"
    assert previous.read_text() == "other arm"
    assert cache.read_bytes() == b"old traces"
    assert set(out.iterdir()) == {report, previous, out / "cache"}

    with pytest.raises(SystemExit) as failure:
        launcher._run_with_fresh_cache()
    assert failure.value.code == 2


@pytest.mark.parametrize("failure_mode", ["interrupted", "race", "no_links"])
def test_seam_diagnostic_cleans_up_without_overwriting(
    tmp_path, monkeypatch, failure_mode
):
    from scripts import run_afv_generator_seam_diag as launcher

    report = tmp_path / "cube_2_real.json"
    argv = [
        "launcher",
        "--work=w",
        "--pr=p",
        "--patched-stitch=s",
        "--out",
        str(tmp_path),
        "--",
        "cube_2",
        "real",
    ]
    monkeypatch.setattr(sys, "argv", argv)

    def diagnose(path, run_name):
        stage = _diagnostic_stage()
        (stage / report.name).write_text("partial")
        if failure_mode == "race":
            report.write_text("winner")
        if failure_mode == "interrupted":
            raise SystemExit(17)

    def unsupported(*args):
        raise OSError("unsupported")

    if failure_mode == "no_links":
        monkeypatch.setattr(launcher.os, "link", unsupported)

    monkeypatch.setattr(launcher.runpy, "run_path", diagnose)
    with pytest.raises(SystemExit) as failure:
        launcher._run_with_fresh_cache()
    race = failure_mode == "race"
    if failure_mode == "no_links":
        assert "hard link: unsupported" in str(failure.value)
    else:
        assert failure.value.code == (2 if race else 17)
    assert sys.argv is argv
    assert list(tmp_path.iterdir()) == ([report] if race else [])
    if race:
        assert report.read_text() == "winner"


@pytest.mark.parametrize("cube", ["../cube_2", "/cube_2", "..", "sub/cube_2"])
def test_seam_diagnostic_rejects_cube_paths(tmp_path, monkeypatch, cube):
    from scripts import run_afv_generator_seam_diag as launcher

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "launcher",
            cube,
            "real",
            "--work=w",
            "--pr=p",
            "--patched-stitch=s",
            "--out=out",
        ],
    )
    with pytest.raises(SystemExit) as failure:
        launcher._run_with_fresh_cache()
    assert failure.value.code == 2
    assert not list(tmp_path.iterdir())
