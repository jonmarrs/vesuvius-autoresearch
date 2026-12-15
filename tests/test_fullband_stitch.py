"""Render readiness and chunk stitching for the merged-1667 column baselines."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from repro.sota_data import (
    columns_baseline as columns,
    merged_fullband_render as render,
    merged_fullband_score as score,
)
from repro.sota_data.merged_fullband_score import chunk_trims, stitch
from repro.sota_data.render_surface import write_render_fragment


def _fragment(root, fid):
    return Path(
        write_render_fragment(
            np.ones((26, 4, 4), np.uint8), np.ones((4, 4), bool), root, fid, {}
        )
    )


def test_fullband_resume_uses_only_requested_root(tmp_path, monkeypatch):
    root = tmp_path / "run[1]"
    fid = "merged_band_x00000"
    _fragment(tmp_path / "run1", fid)
    monkeypatch.setattr(render, "OUT_ROOT", root)
    monkeypatch.setattr(render, "ensure_local_mesh", lambda: None)
    monkeypatch.setattr(render, "premask_z_overrun", lambda: None)
    monkeypatch.setattr(render, "chunk_specs", lambda: [(0, 4)])

    def publish(*args, out_root, frag_id, **kwargs):
        return _fragment(out_root, frag_id), {"valid_frac": 1, "clamped_frac": 0}

    monkeypatch.setattr(render, "render_region_tifxyz", publish)
    assert render.main() == 0
    assert (root / fid / "layers/30.tif").is_file()
    (tmp_path / "run1").rename(tmp_path / "other")
    # Repeating the render must skip the existing chunk.
    assert render.main() == 0


@pytest.mark.parametrize("invalid", ["empty", "directory"])
def test_fullband_resume_preserves_incomplete_render(tmp_path, monkeypatch, invalid):
    fid = "merged_band_x00000"
    layer = _fragment(tmp_path, fid) / "layers/30.tif"
    layer.unlink()
    if invalid == "empty":
        layer.touch()
    else:
        layer.mkdir()
    monkeypatch.setattr(render, "OUT_ROOT", tmp_path)
    monkeypatch.setattr(render, "ensure_local_mesh", lambda: None)
    monkeypatch.setattr(render, "premask_z_overrun", lambda: None)
    monkeypatch.setattr(
        render,
        "render_region_tifxyz",
        lambda *a, **kw: pytest.fail("started rendering"),
    )
    with pytest.raises(FileExistsError, match=f"incomplete render.*{fid}"):
        render.main()
    assert layer.exists()


def test_fullband_scoring_uses_only_requested_root(tmp_path, monkeypatch):
    root = tmp_path / "run[1]"
    sibling = tmp_path / "run1"
    fid = "merged_band_x00000"
    _fragment(sibling, fid)
    monkeypatch.setattr(score, "OUT_ROOT", root)
    assert not score._chunk_done(fid)
    sibling.rename(root)
    assert score._chunk_done(fid)


@pytest.mark.parametrize("missing", ["layers/30.tif", "merged_cols17to19_mask.png"])
def test_column_readers_require_every_detector_input(tmp_path, monkeypatch, missing):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(columns, "FRAG_ROOT", tmp_path)
    monkeypatch.setattr(score, "OUT_ROOT", tmp_path)
    frag = _fragment(tmp_path, columns.FRAG_ID)
    (frag / missing).unlink()
    if missing.endswith(".tif"):
        # A count of 26 TIFFs does not guarantee the detector's 17-42 window.
        (frag / "layers/43.tif").write_bytes(b"extra")
    with pytest.raises(SystemExit, match="fragment"):
        columns.main()
    assert not score._chunk_done(columns.FRAG_ID)


def test_chunk_trims_cover_width_contiguously():
    specs = [(0, 3800), (3544, 3800), (7088, 3800), (10632, 3800)]
    total_w = 10632 + 3800
    trims = chunk_trims(specs, overlap=256)
    # each entry: (x0, left_trim, right_trim); assembled spans must tile exactly
    spans = [
        (x0 + lt, x0 + w - rt)
        for (x0, w), (x0b, lt, rt) in zip(specs, trims, strict=False)
    ]
    assert spans[0][0] == 0 and spans[-1][1] == total_w
    for (a0, a1), (b0, b1) in zip(spans, spans[1:], strict=False):
        assert a1 == b0  # contiguous, no gap, no double-cover


def test_stitch_assembles_known_values_with_seams_in_overlap_middles():
    specs = [(0, 40), (32, 40), (64, 30)]  # overlap 8, total width 94
    H = 6
    preds = {}
    for i, (x0, w) in enumerate(specs):
        preds[x0] = np.full((H, w), float(i), np.float32)
    full = stitch(preds, specs, overlap=8, total_w=94)
    assert full.shape == (6, 94)
    # seams at x0+overlap/2 of each junction: 32+4=36, 64+4=68
    assert (full[:, :36] == 0).all()
    assert (full[:, 36:68] == 1).all()
    assert (full[:, 68:] == 2).all()
    assert np.isfinite(full).all()


def test_stitch_refuses_missing_chunk():
    specs = [(0, 40), (32, 40)]
    with pytest.raises(ValueError, match="missing"):
        stitch({0: np.zeros((4, 40), np.float32)}, specs, overlap=8, total_w=72)


def test_stitch_refuses_wrong_chunk_shape():
    specs = [(0, 40), (32, 40)]
    preds = {0: np.zeros((4, 40), np.float32), 32: np.zeros((4, 39), np.float32)}
    with pytest.raises(ValueError, match="shape"):
        stitch(preds, specs, overlap=8, total_w=72)


def _mock_scorer(monkeypatch, score_columns):
    def run(cmd, **kwargs):
        score_columns(cmd, **kwargs)
        Path(cmd[2]).write_text('{"python": "test"}')

    monkeypatch.setattr(subprocess, "run", run)


@pytest.fixture
def scorer_checkout(tmp_path, monkeypatch):
    checkout = tmp_path / "scorer"
    package = checkout / "src" / "scrollgt"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "cli.py").write_text(
        "import sys, pathlib\n"
        'pathlib.Path(sys.argv[-1]).write_text(\'{"metrics":{"value":1}}\')\n'
    )
    monkeypatch.setattr(score, "SCROLLGT", str(checkout))
    monkeypatch.setattr(columns, "SCROLLGT", str(checkout))
    return checkout


@pytest.fixture
def column_target(tmp_path, monkeypatch, scorer_checkout):
    target = tmp_path / "target"
    target.mkdir()
    (target / "meta.json").write_text('{"target_id":"merged"}')
    (target / "columns.json").write_text('{"columns":[]}')
    monkeypatch.setattr(score, "TARGET", str(target))
    monkeypatch.setattr(columns, "TARGET", str(target))
    return target


@pytest.fixture
def prediction_run(tmp_path, monkeypatch, column_target):
    from repro.sota_data import scroll3_render

    model = tmp_path / "model.ckpt"
    model.write_bytes(b"first")
    monkeypatch.setattr(score, "MODELS", {"demo": str(model)})
    monkeypatch.setattr(score, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(score, "OUT_ROOT", tmp_path / "renders")
    monkeypatch.setattr(score, "OUT", tmp_path)
    monkeypatch.setattr(score, "H", 4, raising=False)
    monkeypatch.setattr(score, "W_TOTAL", 4)
    monkeypatch.setattr(score, "chunk_specs", lambda: [(0, 4)])
    fragment = _fragment(score.OUT_ROOT, "merged_band_x00000")
    calls = []

    def infer(root, fid, *, checkpoint=None):
        calls.append(Path(checkpoint or scroll3_render.ARM_C).read_bytes())
        return np.full((4, 4), 0.25)

    monkeypatch.setattr(scroll3_render, "infer_no_label", infer)
    return model, fragment, calls


@pytest.mark.parametrize("source", ["checkpoint", "mask", "layer"])
def test_prediction_cache_tracks_input_bytes(prediction_run, source):
    model, fragment, calls = prediction_run
    assert score.infer_available() == {"demo": (1, 1)}
    assert score.infer_available() == {"demo": (1, 1)}
    assert calls == [b"first"]
    if source == "checkpoint":
        model.write_bytes(b"other")
    elif source == "mask":
        import cv2

        assert cv2.imwrite(
            str(fragment / f"{fragment.name}_mask.png"), np.eye(4, dtype=np.uint8)
        )
    else:
        import tifffile

        tifffile.imwrite(fragment / "layers/30.tif", np.zeros((4, 4), np.uint8))
    assert score.infer_available() == {"demo": (1, 1)}
    assert calls == [b"first", model.read_bytes()]
    fragment.rename(fragment.with_name("archived"))
    assert score.infer_available() == {"demo": (0, 1)}


def test_unverified_or_damaged_predictions_are_recomputed(prediction_run):
    _, _, calls = prediction_run
    score.CACHE.mkdir()
    legacy = score.CACHE / "demo_x00000.npy"
    np.save(legacy, np.ones((4, 4), np.float32))
    score.infer_available()
    assert calls == [b"first"]
    assert np.load(legacy).min() == 1
    cache = score.CACHE / "demo_x00000.npz"
    cache.write_bytes(cache.read_bytes()[:64])
    score.infer_available()
    assert calls == [b"first", b"first"]


def test_changed_checkpoint_during_inference_prevents_publication(
    prediction_run, monkeypatch
):
    from repro.sota_data import scroll3_render

    model, _, _ = prediction_run

    def infer(*args, **kwargs):
        model.write_bytes(b"other")
        return np.ones((4, 4))

    monkeypatch.setattr(scroll3_render, "infer_no_label", infer)
    with pytest.raises(ValueError, match="changed"):
        score.infer_available()
    assert not list(score.CACHE.iterdir())


def test_stitch_rechecks_prediction_inputs(prediction_run, monkeypatch):
    model, _, _ = prediction_run
    score.infer_available()
    model.write_bytes(b"other")
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: pytest.fail("scored stale prediction")
    )
    with pytest.raises(ValueError, match="demo.*merged_band_x00000"):
        score.stitch_and_score()
    assert not (score.CACHE / "demo_fullband.npy").exists()


def test_stitch_uses_verified_predictions_for_each_model(prediction_run, monkeypatch):
    from repro.sota_data import scroll3_render

    model, _, calls = prediction_run
    second = model.with_name("second.ckpt")
    second.write_bytes(b"second")
    monkeypatch.setitem(score.MODELS, "other", str(second))
    default = scroll3_render.ARM_C
    score.infer_available()
    assert calls == [b"first", b"second"]
    assert default == scroll3_render.ARM_C

    def score_columns(cmd, **kwargs):
        np.testing.assert_array_equal(
            np.load(cmd[4]), np.full((4, 4), 0.25, np.float32)
        )
        Path(cmd[-1]).write_text('{"metrics": {"ok": true}}')

    _mock_scorer(monkeypatch, score_columns)
    assert score.stitch_and_score() == {"demo": {"ok": True}, "other": {"ok": True}}


@pytest.mark.parametrize(
    "failure",
    ["no_card", "scorer", "bad_metrics", "preview", "wrong_prediction", "nonfinite"],
)
def test_failed_scoring_preserves_prior_outputs(prediction_run, monkeypatch, failure):
    import cv2

    score.infer_available()
    previous = {
        score.CACHE / "demo_fullband.npy": b"prior prediction",
        score.OUT / "columns_fullband_demo_pred.png": b"prior preview",
        score.OUT / "columns_fullband_demo.json": b'{"metrics": {"old": true}}',
    }
    for path, content in previous.items():
        path.write_bytes(content)

    def score_columns(cmd, **kwargs):
        if failure == "no_card":
            return
        if failure == "preview":
            pytest.fail("scored despite failed preview")
        if failure == "wrong_prediction":
            Path(cmd[-1]).write_text('{"metrics":{"x":1},"prediction":"other.npy"}')
            return
        if failure == "nonfinite":
            Path(cmd[-1]).write_text('{"metrics":{"x":NaN}}')
            return
        Path(cmd[-1]).write_text('{"metrics": null}')
        if failure == "scorer":
            raise subprocess.CalledProcessError(1, cmd)

    _mock_scorer(monkeypatch, score_columns)
    if failure == "preview":
        monkeypatch.setattr(cv2, "imwrite", lambda *args: False)
    with pytest.raises((OSError, ValueError, subprocess.CalledProcessError)):
        score.stitch_and_score()
    for path, content in previous.items():
        assert path.read_bytes() == content, path.name


def test_fullband_card_identifies_scored_files_and_inputs(
    prediction_run, monkeypatch, column_target
):
    model, fragment, _ = prediction_run
    score.infer_available()

    def score_columns(cmd, **kwargs):
        assert Path(cmd[4]).name == "demo_fullband.npy"
        Path(cmd[-1]).write_text('{"metrics": {"ok": true}, "per_column": [1]}')

    _mock_scorer(monkeypatch, score_columns)
    assert score.stitch_and_score() == {"demo": {"ok": True}}
    card = json.loads((score.OUT / "columns_fullband_demo.json").read_text())
    assert card["per_column"] == [1]
    source = card["fullband_provenance"]

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    scorer = card["scrollgt_scorer"]
    assert scorer["git_head"] is None
    assert scorer["runtime"] == {"python": "test"}
    assert scorer["source_sha256"]["cli.py"] == digest(
        Path(score.SCROLLGT) / "src/scrollgt/cli.py"
    )
    assert card["target_sha256"] == {
        "meta.json": digest(column_target / "meta.json"),
        "columns.json": digest(column_target / "columns.json"),
        "valid_mask.png": None,
    }
    assert source["prediction_sha256"] == digest(score.CACHE / "demo_fullband.npy")
    assert source["preview_sha256"] == digest(
        score.OUT / "columns_fullband_demo_pred.png"
    )
    assert source["checkpoint_sha256"] == digest(model)
    assert source["origin"] == [score.Y0, 0]
    assert source["chunks"] == [
        {
            "x0": 0,
            "width": 4,
            "mask_sha256": digest(fragment / f"{fragment.name}_mask.png"),
            "layers_17_42_sha256": [
                digest(fragment / f"layers/{i}.tif") for i in range(17, 43)
            ],
        }
    ]


def test_interrupted_fullband_publication_removes_obsolete_card(
    prediction_run, monkeypatch
):
    score.infer_available()
    card = score.OUT / "columns_fullband_demo.json"
    card.write_text('{"metrics": {"old": true}}')

    def score_columns(cmd, **kwargs):
        Path(cmd[-1]).write_text('{"metrics": {"new": true}}')

    replace = score.os.replace

    def interrupt(src, dst):
        if Path(dst).suffix == ".png":
            raise OSError("preview replacement failed")
        replace(src, dst)

    _mock_scorer(monkeypatch, score_columns)
    monkeypatch.setattr(score.os, "replace", interrupt)
    with pytest.raises(OSError, match="preview replacement failed"):
        score.stitch_and_score()
    assert (score.CACHE / "demo_fullband.npy").exists()
    assert not card.exists()


@pytest.fixture
def partial_run(tmp_path, monkeypatch, column_target):
    from repro.sota_data import scroll3_render

    _fragment(tmp_path, columns.FRAG_ID)
    model = tmp_path / "arm.ckpt"
    model.write_bytes(b"arm")
    monkeypatch.setattr(columns, "FRAG_ROOT", tmp_path)
    monkeypatch.setattr(columns, "OUT", tmp_path)
    monkeypatch.setattr(columns, "ARM_C", model)
    monkeypatch.setattr(columns, "LEGACY", tmp_path / "legacy.ckpt")
    monkeypatch.setattr(scroll3_render, "ARM_C", "default.ckpt")
    calls = []

    def infer(root, fid, *, checkpoint=None):
        calls.append(checkpoint)
        return np.full((4, 4), 0.5, np.float32)

    monkeypatch.setattr(columns, "infer_no_label", infer)
    return calls


@pytest.mark.parametrize("failure", ["missing", "scorer", "preview", "invalid"])
def test_partial_failure_preserves_outputs(partial_run, monkeypatch, failure):
    import cv2

    preview = columns.OUT / "columns_baseline_arm_C_pred.png"
    card = columns.OUT / "columns_baseline_arm_C.json"
    preview.write_bytes(b"old preview")
    card.write_text('{"metrics": {"old": true}}')

    def score_columns(cmd, **kwargs):
        if failure == "preview":
            pytest.fail("preview failed but scoring started")
        if failure == "missing":
            return
        Path(cmd[-1]).write_text('{"metrics": null}')
        if failure == "scorer":
            raise subprocess.CalledProcessError(1, cmd)

    _mock_scorer(monkeypatch, score_columns)
    if failure == "preview":
        monkeypatch.setattr(cv2, "imwrite", lambda *args: False)
    with pytest.raises((OSError, ValueError, subprocess.CalledProcessError)):
        columns.main()
    assert preview.read_bytes() == b"old preview"
    assert json.loads(card.read_text()) == {"metrics": {"old": True}}
    assert not list(columns.OUT.rglob("*.npy"))


def test_partial_run_preserves_existing_maps_and_default_model(
    partial_run, monkeypatch
):
    import cv2

    from repro.sota_data import scroll3_render

    default = scroll3_render.ARM_C
    columns.LEGACY.write_bytes(b"legacy")
    existing = columns.OUT / "columns_baseline_arm_C_pred.npy"
    existing.write_bytes(b"other research")

    def score_columns(cmd, **kwargs):
        assert cmd[6:9] == ["--origin", "100", "20800"]
        pred = Path(cmd[4])
        np.testing.assert_array_equal(np.load(pred), np.full((4, 4), 0.5))
        Path(cmd[-1]).write_text(
            json.dumps({"prediction": pred.name, "metrics": {"ok": True}})
        )

    _mock_scorer(monkeypatch, score_columns)
    assert columns.main() == 0
    assert existing.read_bytes() == b"other research"
    assert list(columns.OUT.rglob("*.npy")) == [existing]
    assert partial_run == [columns.ARM_C, columns.LEGACY]
    assert default == scroll3_render.ARM_C
    for name in ("arm_C", "legacy"):
        stem = f"columns_baseline_{name}"
        preview = cv2.imread(
            str(columns.OUT / f"{stem}_pred.png"), cv2.IMREAD_GRAYSCALE
        )
        np.testing.assert_array_equal(preview, np.full((2, 2), 127, np.uint8))
        report = json.loads((columns.OUT / f"{stem}.json").read_text())
        assert report["prediction"] == f"{stem}_pred.npy"


def test_partial_card_identifies_scored_inputs_and_temporary_map(
    partial_run, monkeypatch
):
    import tifffile

    fragment = columns.FRAG_ROOT / columns.FRAG_ID
    # Distinguish the layers so an ordering error changes the expected hashes.
    for i in range(17, 43):
        tifffile.imwrite(fragment / f"layers/{i}.tif", np.full((4, 4), i, np.uint8))

    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    scored = {}

    def score_columns(cmd, **kwargs):
        pred = Path(cmd[4])
        scored[pred.name] = digest(pred)
        Path(cmd[-1]).write_text('{"metrics": {"auc": 0.5}, "per_column": [17]}')

    _mock_scorer(monkeypatch, score_columns)
    columns.LEGACY.write_bytes(b"legacy")
    assert columns.main() == 0
    assert not list(columns.OUT.rglob("*.npy"))
    for name, model in (("arm_C", columns.ARM_C), ("legacy", columns.LEGACY)):
        stem = f"columns_baseline_{name}"
        report = json.loads((columns.OUT / f"{stem}.json").read_text())
        assert report["metrics"] == {"auc": 0.5}
        assert report["per_column"] == [17]
        source = report["partial_provenance"]
        assert source["fragment_id"] == columns.FRAG_ID
        assert source["origin"] == [100, 20800]
        assert source["checkpoint_sha256"] == digest(model)
        assert source["mask_sha256"] == digest(fragment / f"{columns.FRAG_ID}_mask.png")
        assert source["layers_17_42_sha256"] == [
            digest(fragment / f"layers/{i}.tif") for i in range(17, 43)
        ]
        assert source["prediction_sha256"] == scored[f"{stem}_pred.npy"]
        assert source["preview_sha256"] == digest(columns.OUT / f"{stem}_pred.png")


@pytest.mark.parametrize("changed", ["checkpoint", "mask", "layer"])
def test_partial_input_change_during_inference_preserves_card(
    partial_run, monkeypatch, changed
):
    fragment = columns.FRAG_ROOT / columns.FRAG_ID
    path = {
        "checkpoint": columns.ARM_C,
        "mask": fragment / f"{columns.FRAG_ID}_mask.png",
        "layer": fragment / "layers/42.tif",
    }[changed]
    card = columns.OUT / "columns_baseline_arm_C.json"
    card.write_text('{"metrics": {"old": true}}')

    def infer(*args, **kwargs):
        path.write_bytes(b"changed")
        return np.zeros((4, 4), np.float32)

    monkeypatch.setattr(columns, "infer_no_label", infer)
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: pytest.fail("scored changed inputs")
    )
    with pytest.raises(ValueError, match="inputs changed"):
        columns.main()
    assert json.loads(card.read_text()) == {"metrics": {"old": True}}
    assert not (columns.OUT / "columns_baseline_arm_C_pred.png").exists()


def test_partial_card_tracks_target_bytes_at_same_path(
    partial_run, column_target, monkeypatch
):
    def score_columns(cmd, **kwargs):
        Path(cmd[-1]).write_text('{"target":"merged","metrics":{"auc":0.5}}')

    _mock_scorer(monkeypatch, score_columns)
    mask = column_target / "valid_mask.png"
    for content in (b"first", b"other"):
        mask.write_bytes(content)
        assert columns.main() == 0
        card = json.loads((columns.OUT / "columns_baseline_arm_C.json").read_text())
        assert card["target_sha256"] == {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in column_target.iterdir()
        }


@pytest.mark.parametrize(
    "change", ["meta.json", "columns.json", "valid_mask.png", "wrong_id"]
)
def test_partial_rejects_changed_or_mismatched_target(
    partial_run, column_target, monkeypatch, change
):
    card = columns.OUT / "columns_baseline_arm_C.json"
    card.write_text('{"metrics":{"old":true}}')

    def score_columns(cmd, **kwargs):
        if change == "wrong_id":
            target_id = "unrelated"
        else:
            target_id = "merged"
            (column_target / change).write_bytes(b"{}")
        Path(cmd[-1]).write_text(
            json.dumps({"target": target_id, "metrics": {"auc": 0.5}})
        )

    _mock_scorer(monkeypatch, score_columns)
    with pytest.raises(ValueError, match="target"):
        columns.main()
    assert json.loads(card.read_text()) == {"metrics": {"old": True}}
    assert not (columns.OUT / "columns_baseline_arm_C_pred.png").exists()


def test_partial_scorer_records_git_head_and_local_edits(
    partial_run, scorer_checkout, monkeypatch
):
    import os
    import py_compile

    # Hook variables must not redirect fixture writes into the caller's repository.
    monkeypatch.setenv("GIT_DIR", str(scorer_checkout.parent / "unrelated.git"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=scorer_checkout, text=True, env=env
        ).strip()

    git("init", "-q")
    git("add", "src")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "scorer",
    )
    head = git("rev-parse", "HEAD")
    assert not (scorer_checkout.parent / "unrelated.git").exists()
    cli = scorer_checkout / "src/scrollgt/cli.py"
    original = cli.read_text()
    timestamp = cli.stat().st_mtime_ns
    py_compile.compile(
        str(cli),
        doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
    )
    for value in (1, 2):
        cli.write_text(original.replace(":1", f":{value}"))
        # A same-size change within a timestamp tick can leave valid-looking bytecode.
        os.utime(cli, ns=(timestamp, timestamp))
        assert columns.main() == 0
        card = json.loads((columns.OUT / "columns_baseline_arm_C.json").read_text())
        assert card["metrics"]["value"] == value
        source = card["scrollgt_scorer"]
        assert source["git_head"] == head
        assert (
            source["source_sha256"]["cli.py"]
            == hashlib.sha256(cli.read_bytes()).hexdigest()
        )


def test_partial_scorer_ignores_shadow_package_in_cwd(
    partial_run, tmp_path, monkeypatch
):
    shadow = tmp_path / "scrollgt"
    shadow.mkdir()
    (shadow / "__init__.py").touch()
    (shadow / "cli.py").write_text('raise RuntimeError("wrong scorer")')
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PYTHONSAFEPATH", raising=False)
    assert columns.main() == 0
    card = json.loads((columns.OUT / "columns_baseline_arm_C.json").read_text())
    assert card["metrics"]["value"] == 1


def test_partial_missing_scorer_does_not_fall_back(
    partial_run, scorer_checkout, monkeypatch
):
    (scorer_checkout / "src/scrollgt/cli.py").unlink()
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: pytest.fail("unidentified scorer")
    )
    with pytest.raises(FileNotFoundError, match="ScrollGT"):
        columns.main()
    assert not (columns.OUT / "columns_baseline_arm_C.json").exists()


def test_partial_scorer_tracks_child_runtime(partial_run, scorer_checkout, monkeypatch):
    import platform

    cli = scorer_checkout / "src/scrollgt/cli.py"
    cli.write_text(
        "import os, sys, types\n"
        "sys.modules['numpy'] = types.SimpleNamespace(__version__=os.environ['TEST_NUMPY'])\n"
        + cli.read_text()
        + "sys.exit(0)\n"
    )
    cards = []
    for version in ("1.26.4", "2.2.0"):
        monkeypatch.setenv("TEST_NUMPY", version)
        assert columns.main() == 0
        cards.append(
            json.loads((columns.OUT / "columns_baseline_arm_C.json").read_text())
        )

    assert cards[0]["metrics"] == cards[1]["metrics"]
    first, second = (card["scrollgt_scorer"] for card in cards)
    assert first["source_sha256"] == second["source_sha256"]
    assert first["runtime"] == {
        "python": platform.python_version(),
        "numpy": "1.26.4",
        "scipy": None,
        "scikit-learn": None,
        "pillow": None,
    }
    assert second["runtime"]["numpy"] == "2.2.0"


def test_partial_scorer_propagates_exit_after_writing_card(
    partial_run, scorer_checkout
):
    cli = scorer_checkout / "src/scrollgt/cli.py"
    cli.write_text(cli.read_text() + "sys.exit(7)\n")
    with pytest.raises(subprocess.CalledProcessError) as error:
        columns.main()
    assert error.value.returncode == 7
    assert not (columns.OUT / "columns_baseline_arm_C.json").exists()
