"""Inspecting research scripts must not run a study or overwrite a report."""

import importlib
import sys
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


def test_zone_smoke_builds_requested_context_and_field(tmp_path, monkeypatch):
    from scripts import afv_generator_default_zone_smoke as smoke

    source = np.full((2, 2, 2), 17, dtype=np.uint8)
    field = np.full((2, 2, 2, 3), 9, dtype=np.uint8)
    work = tmp_path / "work"
    monkeypatch.setattr(sys, "argv", ["smoke", str(work)])
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setitem(
        sys.modules, "zarr", SimpleNamespace(open=lambda *a, **kw: source)
    )
    zone = SimpleNamespace(
        bs=SimpleNamespace(CT=tmp_path),
        CUBE="fixture",
        SIDE=4,
        PAD=1,
        SIZE=2,
        block_crops=lambda cli, shape: [(None, None, np.zeros(3, int), shape)],
    )
    monkeypatch.setitem(sys.modules, "afv_generator_default_zone", zone)
    with monkeypatch.context() as patch:
        patch.setattr(np, "load", lambda *a, **kw: field)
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
    from pathlib import Path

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
    from pathlib import Path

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
