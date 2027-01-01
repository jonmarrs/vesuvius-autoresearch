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
