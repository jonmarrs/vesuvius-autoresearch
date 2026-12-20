"""Exercise shell entry points with tiny local stand-ins, without GPU/data access."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "repro/spiral_render"
VALID_METRICS = {
    "summary": {"total_pixels": 100, "total_fg_pixels": 0},
    "strips": [{"total_pixels": 100, "fg_pixels": 0}],
}


def executable(path, body):
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(0o755)
    return path


def run(script, *args, cwd=None, **env):
    return subprocess.run(
        ["bash", str(script), *map(str, args)],
        cwd=cwd,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=10,
    )


@pytest.mark.parametrize("kind", ["no_args", "missing_arm", "missing_strips"])
def test_score_rejects_missing_inputs(tmp_path, kind):
    arm = tmp_path / "arm"
    if kind == "missing_strips":
        arm.mkdir()
    args = [] if kind == "no_args" else [arm]
    result = run(SCRIPTS / "score_arms.sh", *args)
    assert result.returncode != 0, result.stdout


def test_score_uses_the_preflight_interpreter(tmp_path):
    arm = tmp_path / "arm"
    (arm / "meshes/ink").mkdir(parents=True)
    (arm / "meshes/ink/strip.jpg").touch()
    (arm / "spiral-fitting").mkdir()
    scorer = executable(
        tmp_path / "scorer",
        'mkdir -p "$5"\ncat > "$5/metrics.json" <<\'JSON\'\n'
        + json.dumps(VALID_METRICS)
        + "\nJSON\n",
    )
    result = run(
        SCRIPTS / "score_arms.sh",
        arm,
        cwd=tmp_path,
        SCORE_VENV=scorer.name,
        VENV="/bin/false",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (arm / "ink_metric/metrics.json").exists()


def test_render_resolves_relative_workdir_and_interpreter(tmp_path):
    arm = tmp_path / "arm"
    (arm / "spiral-fitting").mkdir(parents=True)
    probe = executable(tmp_path / "renderer", 'test "$3" = "$EXPECTED_MESHES"\n')
    result = run(
        SCRIPTS / "run_render.sh",
        "arm",
        cwd=tmp_path,
        RENDER_VENV=probe.name,
        VENV="/bin/false",
        EXPECTED_MESHES=str(arm / "meshes"),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def outer_fixture(tmp_path, render_rc=0, score_rc=0):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(SCRIPTS / "run_outer_arms.sh", scripts)
    shutil.copy(SCRIPTS / "artifacts.py", scripts)
    executable(
        scripts / "run_render.sh",
        f"if [ {render_rc} -ne 0 ]; then exit {render_rc}; fi\n"
        'mkdir -p "$1/meshes/concat/w120_flat/ink"\n'
        'echo slice > "$1/meshes/concat/w120_flat/ink/00.tif"\n'
        'echo strip > "$1/meshes/ink/strip.jpg"\n',
    )
    executable(
        scripts / "score_arms.sh", f'touch "$3/scorer_called"\nexit {score_rc}\n'
    )
    root = tmp_path / "output"
    arm = root / "outer_test"
    mesh = arm / "meshes/w120_spliced_test"
    mesh.mkdir(parents=True)
    for axis in "xyz":
        (mesh / f"{axis}.tif").write_text(axis)
    (arm / "meshes/ink").mkdir()
    if render_rc:
        (arm / "meshes/ink/old.jpg").touch()
    return scripts / "run_outer_arms.sh", root, arm


def scored_fixture(tmp_path, score_change=""):
    driver, root, arm = outer_fixture(tmp_path)
    source = root / "some_patch_test/meshes/fitted_test"
    shutil.copytree(arm / "meshes/w120_spliced_test", source / "w120_spliced_test")
    executable(
        driver.parent / "score_arms.sh",
        'shift 2\nmkdir -p "$1/ink_metric"\ncat > "$1/ink_metric/metrics.json" <<\'JSON\'\n'
        + json.dumps(VALID_METRICS)
        + "\nJSON\n"
        + score_change,
    )
    return driver, root, arm, source


@pytest.mark.parametrize(
    "state", ["complete", "scoring", "rendering", "malformed", "dangling"]
)
def test_standalone_score_preserves_recorded_arm(tmp_path, state):
    driver, root, arm, source = scored_fixture(tmp_path)
    assert run(driver, root, 120, 120, f"test={source}").returncode == 0
    record = arm / "outer_score.json"
    if state == "dangling":
        record.unlink()
        record.symlink_to("missing")
    elif state == "malformed":
        record.write_text("{")
    elif state != "complete":
        data = json.loads(record.read_bytes())
        data["stage"] = state
        del data["metrics_sha256"]
        if state == "rendering":
            del data["render_sha256"]
        record.write_text(json.dumps(data))

    (arm / "spiral-fitting").mkdir()
    (arm / "meshes/ink_metric").mkdir()
    marker = arm / "meshes/ink_metric/keep"
    marker.write_text("preserve")
    metrics = arm / "ink_metric/metrics.json"
    prior = metrics.read_bytes()
    scorer = executable(tmp_path / "scorer", 'touch "$PWD/called"\nexit 1\n')
    result = run(SCRIPTS / "score_arms.sh", arm, SCORE_VENV=str(scorer))
    assert result.returncode != 0
    assert metrics.read_bytes() == prior
    assert marker.read_text() == "preserve"
    assert not (arm / "spiral-fitting/called").exists()
    assert "outer_score.json" in result.stderr

    if state == "complete":
        # Even a matching digest must never authorize a completed record.
        digest = hashlib.sha256(record.read_bytes()).hexdigest()
        result = run(
            SCRIPTS / "score_arms.sh",
            "--outer-score",
            digest,
            arm,
            SCORE_VENV=str(scorer),
        )
        assert result.returncode != 0
        assert metrics.read_bytes() == prior
        assert not (arm / "spiral-fitting/called").exists()


@pytest.mark.parametrize("change", ["none", "changed", "missing"])
def test_outer_driver_hands_pending_record_to_real_score_wrapper(tmp_path, change):
    driver, root, arm = outer_fixture(tmp_path)
    (arm / "spiral-fitting").mkdir()
    (arm / "ink_metric").mkdir()
    prior = arm / "ink_metric/previous"
    prior.write_text("keep until checked")
    wrapper = driver.parent / "score_arms.sh"
    shutil.copy(SCRIPTS / "score_arms.sh", wrapper)
    if change != "none":
        # Interpose between publication and cleanup without racing the driver.
        wrapper.rename(driver.parent / "real_score.sh")
        mutation = (
            'echo >> "$3/outer_score.json"'
            if change == "changed"
            else 'mv "$3/outer_score.json" "$3/held"'
        )
        executable(wrapper, mutation + '\nexec "$(dirname "$0")/real_score.sh" "$@"\n')
    scorer = executable(
        tmp_path / "scorer",
        'touch "$PWD/called"\nmkdir -p "$5"\ncat > "$5/metrics.json" <<\'JSON\'\n'
        + json.dumps(VALID_METRICS)
        + "\nJSON\n",
    )
    result = run(
        driver, root, 120, 120, f"test={arm / 'meshes'}", SCORE_VENV=str(scorer)
    )
    if change == "none":
        assert result.returncode == 0, result.stdout + result.stderr
        assert (arm / "spiral-fitting/called").exists()
        assert (
            json.loads((arm / "outer_score.json").read_bytes())["stage"] == "complete"
        )
    else:
        assert result.returncode != 0
        assert "outer_score.json" in (root / "outer_test_render.log").read_text()
        assert prior.read_text() == "keep until checked"
        assert not (arm / "spiral-fitting/called").exists()


@pytest.mark.parametrize("change", ["both_meshes", "slice", "strip", "metrics"])
def test_outer_score_rejects_changed_evidence(tmp_path, change):
    driver, root, arm, source = scored_fixture(tmp_path)
    args = (driver, root, "120", "120", f"test={source}")
    result = run(*args)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "already scored" in run(*args).stdout
    if change == "both_meshes":
        for directory in (source, arm / "meshes"):
            (directory / "w120_spliced_test/z.tif").write_text("Z")
    elif change == "slice":
        (arm / "meshes/concat/w120_flat/ink/00.tif").write_text("other")
    elif change == "strip":
        (arm / "meshes/ink/strip.jpg").unlink()
    else:
        # Still valid as a standalone score.
        (arm / "ink_metric/metrics.json").write_text(
            json.dumps(VALID_METRICS, indent=2)
        )
    result = run(*args)
    assert result.returncode != 0, result.stdout
    assert "[skip]" not in result.stdout and "[render]" not in result.stdout


@pytest.mark.parametrize("change", ["flat", "mask", "overlay", "extra_mask"])
def test_outer_score_checks_placement_files_on_resume(tmp_path, change):
    driver, root, arm, source = scored_fixture(
        tmp_path,
        'mkdir -p "$1/ink_metric/predictions"\n'
        'echo mask > "$1/ink_metric/predictions/ink_mask.000.png"\n'
        'echo overlay > "$1/ink_metric/predictions/w120_flat_overlay.000.jpg"\n',
    )
    flat = arm / "meshes/concat/w120_flat/x.tif"
    flat.parent.mkdir(parents=True)
    flat.write_text("flattened")
    args = (driver, root, 120, 120, f"test={source}")
    assert run(*args).returncode == 0
    assert "already scored" in run(*args).stdout
    predictions = arm / "ink_metric/predictions"
    if change == "flat":
        flat.unlink()
    elif change == "mask":
        (predictions / "ink_mask.000.png").write_text("changed")
    elif change == "overlay":
        (predictions / "w120_flat_overlay.000.jpg").unlink()
    else:
        (predictions / "ink_mask.001.png").write_text("extra")
    result = run(*args)
    assert result.returncode != 0
    assert "[skip]" not in result.stdout and "[render]" not in result.stdout


def test_outer_score_rechecks_placement_during_scoring(tmp_path):
    driver, root, arm, source = scored_fixture(
        tmp_path, 'echo changed > "$1/meshes/concat/w120_flat/y.tif"\n'
    )
    flat = arm / "meshes/concat/w120_flat/y.tif"
    flat.parent.mkdir(parents=True)
    flat.write_text("original")
    args = (driver, root, 120, 120, f"test={source}")
    assert run(*args).returncode != 0
    assert json.loads((arm / "outer_score.json").read_bytes())["stage"] == "scoring"
    assert run(*args).returncode != 0


def test_outer_score_placement_record_cannot_silently_lose_fields(tmp_path):
    driver, root, arm, source = scored_fixture(tmp_path)
    args = (driver, root, 120, 120, f"test={source}")
    assert run(*args).returncode == 0
    record = arm / "outer_score.json"
    data = json.loads(record.read_bytes())
    assert data["version"] == 2 and data["prediction_sha256"] == {}
    for field in ("version", "prediction_sha256"):
        record.write_text(json.dumps({k: v for k, v in data.items() if k != field}))
        assert run(*args).returncode != 0
    record.write_text(json.dumps(dict(data, version=3)))
    assert run(*args).returncode != 0

    # A pre-versioning score covered neither flat coordinates nor predictions.
    del data["version"], data["prediction_sha256"]
    record.write_text(json.dumps(data))
    prior = record.read_bytes()
    (arm / "meshes/concat/w120_flat/x.tif").write_text("historical")
    assert "already scored" in run(*args).stdout
    assert record.read_bytes() == prior
    (arm / "meshes/ink/strip.jpg").write_text("changed")
    assert run(*args).returncode != 0


def test_outer_score_detects_strip_change_during_scoring(tmp_path):
    driver, root, arm, source = scored_fixture(
        tmp_path, 'echo changed > "$1/meshes/ink/strip.jpg"\n'
    )
    args = (driver, root, "120", "120", f"test={source}")
    assert run(*args).returncode != 0
    assert (arm / "ink_metric/metrics.json").exists()
    assert run(*args).returncode != 0


def test_outer_score_checked_by_retry_and_sequence(tmp_path):
    driver, root, arm, source = scored_fixture(tmp_path)
    assert run(driver, root, 120, 120, f"test={source}").returncode == 0
    for name in ("run_with_retry.sh", "run_arm_sequence.sh"):
        shutil.copy(SCRIPTS / name, driver.parent)
    executable(driver.parent / "run_snapshot.sh", "exit 1\n")
    (tmp_path / "villa/.git").mkdir(parents=True)
    for rc in (0, 1):
        retry = run(
            driver.parent / "run_with_retry.sh",
            1,
            root,
            120,
            120,
            f"test={source}",
            RETRY_WAIT_FIRST="0",
        )
        sequence = run(
            driver.parent / "run_arm_sequence.sh",
            root,
            120,
            120,
            "test",
            VILLA=str(tmp_path / "villa"),
        )
        assert retry.returncode == sequence.returncode == rc
        if rc == 0:
            (arm / "meshes/ink/extra.jpg").write_bytes(b"extra")


def test_outer_score_detects_both_meshes_changing_during_render(tmp_path):
    driver, root, arm, source = scored_fixture(tmp_path)
    renderer = driver.parent / "run_render.sh"
    executable(
        renderer,
        renderer.read_text()
        + 'echo new | tee "$1/meshes/w120_spliced_test/x.tif" > "$FIT/w120_spliced_test/x.tif"\n',
    )
    result = run(driver, root, 120, 120, f"test={source}", FIT=str(source))
    assert result.returncode != 0 and "changed during rendering" in result.stderr
    assert not (arm / "ink_metric").exists()


def test_failed_render_never_scores_leftover_strips(tmp_path):
    driver, root, arm = outer_fixture(tmp_path, render_rc=3)
    result = run(driver, root, "120", "120", f"test={arm / 'meshes'}")
    assert not (arm / "scorer_called").exists(), "failed render consumed stale JPEGs"
    assert result.returncode != 0


def test_outer_driver_reports_scoring_failure(tmp_path):
    driver, root, arm = outer_fixture(tmp_path, score_rc=1)
    result = run(driver, root, "120", "120", f"test={arm / 'meshes'}")
    assert (arm / "scorer_called").exists()
    assert result.returncode != 0, result.stdout


def test_outer_driver_reports_missing_meshes(tmp_path):
    driver, root, _ = outer_fixture(tmp_path)
    result = run(driver, root, "120", "120", f"missing={tmp_path / 'absent'}")
    assert result.returncode != 0, result.stdout


@pytest.mark.parametrize("content", ["{}", "null", '{"summary":'])
def test_outer_driver_rejects_invalid_completion_artifact(tmp_path, content):
    driver, root, arm = outer_fixture(tmp_path, render_rc=1)
    (arm / "ink_metric").mkdir()
    (arm / "ink_metric/metrics.json").write_text(content)
    result = run(driver, root, "120", "120", f"test={arm / 'meshes'}")
    assert result.returncode != 0, result.stdout
    assert "already scored" not in result.stdout


def test_outer_driver_rejects_wrong_windings_with_correct_count(tmp_path):
    driver, root, arm = outer_fixture(tmp_path)
    (arm / "meshes/w120_spliced_test").rename(arm / "meshes/w121_spliced_test")
    result = run(driver, root, "120", "120", f"test={arm / 'meshes'}")
    assert result.returncode != 0
    assert not (arm / "scorer_called").exists()


def test_outer_driver_does_not_resume_scores_from_another_winding_range(tmp_path):
    driver, root, arm = outer_fixture(tmp_path)
    (arm / "meshes/w120_spliced_test").rename(arm / "meshes/w121_spliced_test")
    (arm / "ink_metric").mkdir()
    (arm / "ink_metric/metrics.json").write_text(json.dumps(VALID_METRICS))
    result = run(driver, root, "120", "120", f"test={arm / 'meshes'}")
    assert result.returncode != 0, result.stdout
    assert "already scored" not in result.stdout


@pytest.mark.parametrize("stage", ["render", "resume", "retry", "sequence"])
def test_stale_outer_mesh_never_reused(tmp_path, stage):
    driver, root, arm = outer_fixture(tmp_path)
    source = root / "some_patch_test/meshes/fitted_test"
    shutil.copytree(arm / "meshes/w120_spliced_test", source / "w120_spliced_test")
    (source / "w120_spliced_test/z.tif").write_text("Z")
    if stage != "render":
        (arm / "ink_metric").mkdir()
        (arm / "ink_metric/metrics.json").write_text(json.dumps(VALID_METRICS))

    if stage == "retry":
        shutil.copy(SCRIPTS / "run_with_retry.sh", driver.parent)
        executable(driver.parent / "run_snapshot.sh", "exit 1\n")
        result = run(
            driver.parent / "run_with_retry.sh",
            "1",
            root,
            "120",
            "120",
            f"test={source}",
            RETRY_WAIT_FIRST="0",
        )
    elif stage == "sequence":
        shutil.copy(SCRIPTS / "run_arm_sequence.sh", driver.parent)
        (tmp_path / "villa/.git").mkdir(parents=True)
        result = run(
            driver.parent / "run_arm_sequence.sh",
            root,
            "120",
            "120",
            "test",
            VILLA=str(tmp_path / "villa"),
        )
    else:
        result = run(driver, root, "120", "120", f"test={source}")
        assert "z.tif" in result.stderr, result.stdout + result.stderr
    assert result.returncode != 0, result.stdout
    assert "already scored" not in result.stdout
    assert not (root / "outer_test_render.log").exists()
    assert not (arm / "scorer_called").exists()
    assert (arm / "meshes/w120_spliced_test/z.tif").read_text() == "z"


@pytest.mark.parametrize("problem", ["missing", "empty", "renamed", "duplicate"])
def test_outer_driver_requires_verifiable_source_for_existing_score(tmp_path, problem):
    driver, root, arm = outer_fixture(tmp_path)
    (arm / "ink_metric").mkdir()
    metrics = arm / "ink_metric/metrics.json"
    metrics.write_text(json.dumps(VALID_METRICS))
    source = tmp_path / "fit"
    mesh = source / "w120_spliced_test"
    shutil.copytree(arm / "meshes/w120_spliced_test", mesh)
    if problem == "missing":
        (mesh / "x.tif").unlink()
    elif problem == "empty":
        (mesh / "x.tif").write_bytes(b"")
        (arm / "meshes/w120_spliced_test/x.tif").write_bytes(b"")
    elif problem == "renamed":
        mesh.rename(source / "w120_spliced_other")
    else:
        (source / "w120_spliced_other").mkdir()

    result = run(driver, root, "120", "120", f"test={source}")
    assert result.returncode != 0, result.stdout
    assert not (root / "outer_test_render.log").exists()
    assert metrics.read_text() == json.dumps(VALID_METRICS)


def test_outer_driver_rechecks_fit_before_scoring(tmp_path):
    driver, root, arm = outer_fixture(tmp_path)
    source = tmp_path / "fit"
    shutil.copytree(arm / "meshes/w120_spliced_test", source / "w120_spliced_test")
    executable(
        driver.parent / "run_render.sh",
        'echo strip > "$1/meshes/ink/strip.jpg"\n'
        'echo changed > "$1/meshes/w120_spliced_test/y.tif"\n',
    )
    result = run(driver, root, "120", "120", f"test={source}")
    assert result.returncode != 0
    assert "y.tif" in result.stderr
    assert not (arm / "scorer_called").exists()


def test_outer_driver_skips_coherent_completed_arm(tmp_path):
    driver, root, arm = outer_fixture(tmp_path, render_rc=1)
    (arm / "ink_metric").mkdir()
    (arm / "ink_metric/metrics.json").write_text(json.dumps(VALID_METRICS))
    source = tmp_path / "other fit"
    shutil.copytree(arm / "meshes/w120_spliced_test", source / "w120_spliced_test")
    (source / "w119_spliced_test").mkdir()
    result = run(driver, root, "120", "120", f"test={source}")
    assert result.returncode == 0, result.stdout
    assert "already scored" in result.stdout


def sequence_fixture(tmp_path, fit_body=None, retry_body="exit 1\n"):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(SCRIPTS / "run_arm_sequence.sh", scripts)
    shutil.copy(SCRIPTS / "artifacts.py", scripts)
    executable(scripts / "run_with_retry.sh", retry_body)
    root = tmp_path / "output"
    root.mkdir()
    if fit_body is not None:
        executable(root / "fit_test.sh", fit_body)
    villa = tmp_path / "villa"
    (villa / ".git").mkdir(parents=True)
    return scripts / "run_arm_sequence.sh", root, villa


def test_sequence_reports_missing_fit_script(tmp_path):
    driver, root, villa = sequence_fixture(tmp_path)
    result = run(driver, root, "120", "120", "test", VILLA=str(villa))
    assert result.returncode != 0, result.stdout


def test_sequence_failed_fit_does_not_wait_for_meshes(tmp_path):
    driver, root, villa = sequence_fixture(tmp_path, fit_body="exit 7\n")
    # A synchronous failed fit used to enter the one-hour mesh wait.
    result = run(driver, root, "120", "120", "test", VILLA=str(villa))
    assert result.returncode != 0, result.stdout
    assert "rc=7" in result.stdout


def test_sequence_reports_render_failure(tmp_path):
    driver, root, villa = sequence_fixture(tmp_path)
    (root / "some_patch_test/meshes/fitted_test/w120_spliced_test").mkdir(parents=True)
    result = run(driver, root, "120", "120", "test", VILLA=str(villa))
    assert result.returncode != 0, result.stdout


def test_sequence_requires_requested_windings_not_just_count(tmp_path):
    driver, root, villa = sequence_fixture(
        tmp_path, retry_body='touch "$2/retry_called"\n'
    )
    (root / "some_patch_test/meshes/fitted_test/w121_spliced_test").mkdir(parents=True)
    result = run(driver, root, "120", "120", "test", VILLA=str(villa))
    assert result.returncode != 0
    assert not (root / "retry_called").exists()


def test_sequence_success_after_fitting_and_scoring(tmp_path):
    driver, root, villa = sequence_fixture(
        tmp_path,
        fit_body='mesh="$(dirname "$0")/some_patch_test/meshes/fitted_test/w120_spliced_test"\n'
        'mkdir -p "$mesh"\nfor axis in x y z; do echo "$axis" > "$mesh/$axis.tif"; done\n',
        retry_body='mkdir -p "$2/outer_test/ink_metric"\n'
        'cp -r "$2/some_patch_test/meshes/fitted_test" "$2/outer_test/meshes"\ncat > "$2/outer_test/ink_metric/metrics.json" <<\'JSON\'\n'
        + json.dumps(VALID_METRICS)
        + "\nJSON\n",
    )
    result = run(driver, root, "120", "120", "test", VILLA=str(villa))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[ok] test scored" in result.stdout


def test_sequence_rejects_ambiguous_fit_directories(tmp_path):
    driver, root, villa = sequence_fixture(tmp_path)
    for prefix in ("a", "b"):
        (root / f"{prefix}_patch_test/meshes/fitted_test/w120_spliced_test").mkdir(
            parents=True
        )
    result = run(driver, root, "120", "120", "test", VILLA=str(villa))
    assert result.returncode != 0
    assert "ambiguous" in result.stderr


def test_successful_fit_with_missing_meshes_times_out_as_failure(tmp_path):
    driver, root, villa = sequence_fixture(tmp_path, fit_body="exit 0\n")
    result = run(
        driver, root, "120", "120", "test", VILLA=str(villa), FIT_MESH_WAIT_SECONDS="0"
    )
    assert result.returncode != 0
    assert "meshes never appeared" in result.stdout


@pytest.mark.parametrize("snapshot_rc", [0, 7])
def test_retry_requires_successful_exit_and_valid_metrics(tmp_path, snapshot_rc):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    for name in ("run_with_retry.sh", "artifacts.py"):
        shutil.copy(SCRIPTS / name, scripts)
    root = tmp_path / "output"
    mesh = root / "fit/w120_spliced_test"
    mesh.mkdir(parents=True)
    for axis in "xyz":
        (mesh / f"{axis}.tif").write_text(axis)
    executable(
        scripts / "run_snapshot.sh",
        'mkdir -p "$1/outer_test/ink_metric"\n'
        'cp -r "$1/fit" "$1/outer_test/meshes"\ncat > "$1/outer_test/ink_metric/metrics.json" <<\'JSON\'\n'
        + json.dumps(VALID_METRICS)
        + f"\nJSON\nexit {snapshot_rc}\n",
    )
    result = run(
        scripts / "run_with_retry.sh",
        "1",
        root,
        "120",
        "120",
        f"test={root / 'fit'}",
        RETRY_WAIT_FIRST="0",
    )
    assert result.returncode == (0 if snapshot_rc == 0 else 1), result.stdout


def test_score_rejects_success_exit_with_invalid_metrics(tmp_path):
    arm = tmp_path / "arm"
    (arm / "meshes/ink").mkdir(parents=True)
    (arm / "meshes/ink/strip.jpg").touch()
    (arm / "spiral-fitting").mkdir()
    scorer = executable(
        tmp_path / "scorer", 'mkdir -p "$5"\necho \'{}\' > "$5/metrics.json"\n'
    )
    result = run(SCRIPTS / "score_arms.sh", arm, SCORE_VENV=str(scorer))
    assert result.returncode != 0, result.stdout
    assert not (arm / "ink_metric/metrics.json").exists()


def test_snapshot_preserves_default_villa_location(tmp_path):
    # A frozen driver is outside the repository: ../../villa no longer refers to
    # the checkout. The snapshot launcher must pass the original location through.
    source = tmp_path / "repo/repro/spiral_render"
    source.mkdir(parents=True)
    villa = tmp_path / "repo/villa"
    villa.mkdir()
    shutil.copy(SCRIPTS / "run_snapshot.sh", source)
    executable(
        source / "probe.sh",
        'test "$VILLA" = "$EXPECTED_VILLA" && test "$REPO" = "$EXPECTED_REPO"\n',
    )
    root = tmp_path / "snapshots"
    root.mkdir()
    result = run(
        source / "run_snapshot.sh",
        root,
        "probe.sh",
        VILLA="",
        REPO="",
        EXPECTED_VILLA=str(villa),
        EXPECTED_REPO=str(tmp_path / "repo"),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_preflight_checks_pinned_tree_not_moving_main(tmp_path):
    villa = tmp_path / "villa"
    villa.mkdir()

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-C",
                str(villa),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                *args,
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()

    git("init")
    for name in (
        "spiral-fitting/get_ink_metrics.py",
        "lasagna/fit.py",
        "vesuvius/src/init.py",
    ):
        path = villa / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# SERIAL_FOLDS\n")
    git("add", ".")
    git("commit", "-m", "working pin")
    pin = git("rev-parse", "HEAD")
    shutil.rmtree(villa / "lasagna")
    git("add", "-A")
    git("commit", "-m", "moving tree lacks required path")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    executable(fakebin / "docker", "exit 0\n")
    env = {
        "VILLA": str(villa),
        "VILLA_REF": pin,
        "RENDER_VENV": "/bin/true",
        "SCORE_VENV": "/bin/true",
        "PATH": f"{fakebin}:{os.environ['PATH']}",
        "MIN_FREE_GB": "0",
        "ARMS_PER_STUDY": "1",
    }
    result = run(SCRIPTS / "preflight.sh", **env)
    assert result.returncode == 0, result.stdout + result.stderr
    env["VILLA_REF"] = "origin/main"
    result = run(SCRIPTS / "preflight.sh", **env)
    assert result.returncode != 0
    assert "origin/main missing lasagna" in result.stdout


def test_preflight_rejects_failed_import_probe(tmp_path):
    # A killed/crashed interpreter can emit no module names; silence is not PASS.
    # A stub docker, as above: the real one starts a container (4-10 s here), past run()'s 10 s under load.
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    executable(fakebin / "docker", "exit 0\n")
    result = run(
        SCRIPTS / "preflight.sh",
        SCORE_VENV="/bin/false",
        RENDER_VENV="/bin/true",
        PATH=f"{fakebin}:{os.environ['PATH']}",
    )
    assert result.returncode != 0
    assert "SCORE_VENV import probe failed" in result.stdout


def run_process_scan(tmp_path, driver, *, renderer=False, scorer=False):
    # Replace the two absolute roots only in the test copy of the driver.
    source = (SCRIPTS / driver).read_text()
    root = "/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    assert root in source and "/proc/[0-9]*" in source
    # Give the soft-count launcher's own PID a stable entry in the fixture.
    source = source.replace("/proc/$$", "/proc/104")
    script = tmp_path / driver
    script.write_text(source.replace(root, "data").replace("/proc/", "proc/"))

    proc = tmp_path / "proc"
    for pid in ("100", "101", "102", "103"):
        (proc / pid).mkdir(parents=True)
    # Empty, vanished and near-match entries precede the job under test.
    (proc / "100/comm").touch()
    (proc / "100/cmdline").touch()
    (proc / "102/comm").write_text("vc_render_tifx\n")
    (proc / "102/cmdline").write_bytes(b"python\0other.py\0")
    if not scorer:
        (proc / "103/comm").write_text("vc_render_tifxy\n" if renderer else "python\n")
    (proc / "103/cmdline").write_bytes(
        b"python\0-u\0/path with spaces/get_ink_metrics.py\0" if scorer else b"python\0"
    )

    if driver == "run_soft_count_chain.sh":
        (proc / "104").mkdir()
        (proc / "104/comm").write_text("bash\n")
        (proc / "104/cmdline").write_bytes(b"bash\0get_ink_metrics.py\0")

    # The idle soft-count path still greps the scorer source after the scan.
    for tool in ("cat", "tr", "grep"):
        executable(
            tmp_path / tool,
            f'if [[ "$2" != INK_METRIC_KEEP_PROB ]]; then echo {tool} >> calls; fi\n'
            f'exec /usr/bin/{tool} "$@"\n',
        )
    return run(script, cwd=tmp_path, PATH=f"{tmp_path}:{os.environ['PATH']}")


@pytest.mark.parametrize(
    "driver,output",
    [
        ("run_band_vs_labels.sh", "band_study"),
        ("run_metric_band_vs_labels.sh", "route_study"),
        ("run_interp_vs_labels.sh", "gt_interp/study"),
        ("run_scorer_vs_labels.sh", "gt_interp/scorer_study"),
        ("run_scorer_vs_labels_coarse.sh", "gt_interp/scorer_study_coarse"),
        ("run_step2_surfaces.sh", "step2_s4"),
        ("run_sampler_from_source_rerun.sh", None),
    ],
)
@pytest.mark.parametrize("renderer", [False, True])
def test_render_process_scan(tmp_path, driver, output, renderer):
    if output:
        (tmp_path / "data" / output).mkdir(parents=True)
    result = run_process_scan(tmp_path, driver, renderer=renderer)
    if renderer:
        assert result.returncode == 3 and "a render is" in result.stdout
    elif output:
        assert result.returncode == 5 and "exists" in result.stdout
    else:
        assert result.returncode == 3 and "smp_pub has no result" in result.stdout
    assert result.stderr == ""
    assert not (tmp_path / "calls").exists()


@pytest.mark.parametrize("job", ["idle", "renderer", "scorer"])
def test_soft_count_process_scan(tmp_path, job):
    tree = tmp_path / "data/gt_interp/scorer_tree/spiral-fitting"
    tree.mkdir(parents=True)
    (tree / "get_ink_metrics.py").touch()
    result = run_process_scan(
        tmp_path,
        "run_soft_count_chain.sh",
        renderer=job == "renderer",
        scorer=job == "scorer",
    )
    assert result.returncode == 3
    if job == "idle":
        assert "scorer tree lacks keep-prob" in result.stdout
    else:
        assert "a render or scorer is already running" in result.stdout
    assert not (tmp_path / "calls").exists()
    assert result.stderr == ""


@pytest.fixture(params=["fitter", "render_path"])
def upstream_chain(tmp_path, request):
    """Run the installed layout through mesh selection, stopping at setup."""
    source = SCRIPTS / f"run_upstream_{request.param}_chain.sh"
    scripts = tmp_path / "spiral_render"
    scripts.mkdir()
    driver = scripts / source.name
    driver.write_text(
        source.read_text().replace("/home/jon/openclaw-workspace/Neo-VM", "$ROOT")
    )
    shutil.copy(SCRIPTS / "artifacts.py", scripts)
    fits = tmp_path / "spiral_fits"
    fits.mkdir()
    executable(
        fits / "fit_upfit.sh",
        'touch "$ROOT/fit_called"\nmv "$ROOT/staged/"* "$ROOT/spiral_out/"\n',
    )
    executable(scripts / "git", "exit 0\n")
    executable(
        scripts / "setup_workdir.sh", 'printf "%s\\n" "$@" > "$ROOT/setup"\nexit 7\n'
    )
    output = tmp_path / "spiral_out"
    output.mkdir()
    staged = tmp_path / "staged"
    staged.mkdir()

    def launch():
        return run(driver, ROOT=str(tmp_path), PATH=f"{scripts}:{os.environ['PATH']}")

    return launch, staged if request.param == "fitter" else output


def upstream_fit(root, prefix):
    meshes = root / f"{prefix}-patch_upfit_s1/meshes/fitted_upfit_s1"
    for w in range(10, 130):
        (meshes / f"w{w:03d}_spliced_upfit_s1").mkdir(parents=True)
    return meshes


@pytest.mark.parametrize("partial", [True, False])
def test_upstream_rejects_ambiguous_runs(upstream_chain, tmp_path, partial):
    launch, root = upstream_chain
    upstream_fit(root, "first")
    if partial:
        (root / "partial-patch_upfit_s1").mkdir()
    else:
        upstream_fit(root, "second")
    result = launch()
    assert result.returncode != 0
    assert not (tmp_path / "setup").exists(), result.stdout
    assert "upfit_s1" in result.stderr and "found 2" in result.stderr


def test_upstream_selects_one_fit_and_the_registered_windings(upstream_chain, tmp_path):
    launch, root = upstream_chain
    meshes = upstream_fit(root, "study [1]")
    (root / "file-patch_upfit_s1").touch()
    (root / "other-patch_upfit_s10").mkdir()
    result = launch()
    assert "SETUP_FAILED" in result.stdout, result.stderr
    args = (tmp_path / "setup").read_text().splitlines()
    expected = tmp_path / "spiral_out" / meshes.relative_to(root)
    assert args[1:] == [str(expected), *map(str, range(120, 130))]


@pytest.mark.parametrize("upstream_chain", ["fitter"], indirect=True)
def test_upstream_refuses_preexisting_fit_before_launch(upstream_chain, tmp_path):
    launch, _ = upstream_chain
    (tmp_path / "spiral_out/old-patch_upfit_s1").mkdir()
    result = launch()
    assert result.returncode != 0
    assert not (tmp_path / "fit_called").exists()
    assert not (tmp_path / "setup").exists()


@pytest.mark.parametrize("extra", [True, False])
def test_upstream_selects_only_meshes_from_its_tag(upstream_chain, tmp_path, extra):
    launch, root = upstream_chain
    meshes = upstream_fit(root, "run")
    if not extra:
        (meshes / "w129_spliced_upfit_s1").rename(meshes / "w130_spliced_upfit_s1")
    (meshes / "w129_spliced_other").mkdir()
    result = launch()
    assert result.returncode != 0
    assert not (tmp_path / "setup").exists(), result.stdout
    assert "129" in result.stderr


def test_upstream_rejects_missing_run(upstream_chain, tmp_path):
    launch, root = upstream_chain
    (root / "other-patch_upfit_s10").mkdir()
    result = launch()
    assert result.returncode != 0
    assert "upfit_s1" in result.stderr and "found 0" in result.stderr
    assert not (tmp_path / "setup").exists()


@pytest.mark.parametrize("upstream_chain", ["fitter"], indirect=True)
def test_upstream_fitter_still_requires_all_120_directories(upstream_chain, tmp_path):
    launch, root = upstream_chain
    meshes = upstream_fit(root, "run")
    other = meshes / "w010_spliced_upfit_s1"
    other.rmdir()
    other.touch()
    result = launch()
    assert result.returncode != 0
    assert "FIT_WINDINGS_WRONG" in result.stdout
    assert not (tmp_path / "setup").exists()


@pytest.mark.parametrize("upstream_chain", ["fitter"], indirect=True)
@pytest.mark.parametrize("mode", ["stale", "noisy", "failed", "missing_log", "timeout"])
def test_upstream_shim_guard_is_per_render(upstream_chain, tmp_path, mode):
    # Exercise the real loop with an append-only chain log and fast stand-ins.
    scripts = tmp_path / "spiral_render"
    tree = tmp_path / "villa-spiral-upstream"
    tree.mkdir()
    (tree / "VILLA_SHA").write_text("75c79ac5f\n")
    executable(
        tmp_path / "spiral_fits/fit_upfit.sh",
        'tag=upfit_s$1\nmkdir -p "$ROOT/spiral_out/run-patch_$tag/meshes/fitted_$tag"/w{010..129}_spliced_"$tag"\n',
    )
    executable(scripts / "setup_workdir.sh", 'mkdir "$1"\n')
    executable(scripts / "sleep", "exec /bin/sleep 0.01\n")
    executable(
        scripts / "run_render.sh",
        """
touch "$ROOT/launched"
if [[ $MODE == timeout ]]; then exec /bin/sleep 5; fi
if [[ $MODE == stale && $1 == */detfit_up2 ]]; then
    echo "[determinism-shim] FAILED to enable"
    exit 0
fi
echo "[determinism-shim] torch.use_deterministic_algorithms(True, warn_only=True)"
if [[ $MODE == noisy ]]; then printf '%210000s\\n' x; fi
if [[ $MODE == failed ]]; then exit 9; fi
""",
    )
    executable(scripts / "score_arms.sh", 'echo "${1##*/}" >> "$ROOT/scored"\n')
    log = tmp_path / "chain log"
    with log.open("a") as stream:
        result = subprocess.run(
            ["bash", str(scripts / "run_upstream_fitter_chain.sh")],
            env={
                **os.environ,
                "ROOT": str(tmp_path),
                "MODE": mode,
                "CHAIN_LOG": str(tmp_path / "absent" if mode == "missing_log" else log),
                "PATH": f"{scripts}:{os.environ['PATH']}",
            },
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=10,
        )
    output = log.read_text()
    scores = tmp_path / "scored"
    if mode in ("missing_log", "timeout"):
        assert result.returncode == 2, output
        assert "GUARD_FAILED upfit_s1" in output
        assert (tmp_path / "launched").exists() == (mode == "timeout")
        assert not scores.exists()
    elif mode == "stale":
        assert result.returncode == 2, output
        assert "GUARD_FAILED upfit_s2" in output
        assert "GUARD_OK upfit_s2" not in output
        assert scores.read_text().splitlines() == ["detfit_up1"]
    elif mode == "noisy":
        assert result.returncode == 0, output[-500:]
        assert output.count("GUARD_OK") == 3
        assert scores.read_text().splitlines() == [
            "detfit_up1",
            "detfit_up2",
            "detfit_up3",
        ]
    else:
        assert result.returncode == 1, output
        assert "RENDER_FAILED upfit_s1" in output
        assert not scores.exists()


@pytest.mark.parametrize("upstream_chain", ["fitter"], indirect=True)
@pytest.mark.parametrize(
    "case", ["missing", "empty", "wrong", "directory", "existing", "valid"]
)
def test_upstream_fit_tree_required_before_render(upstream_chain, tmp_path, case):
    launch, staged = upstream_chain
    upstream_fit(staged, "run")
    scripts = tmp_path / "spiral_render"
    source = tmp_path / "villa-spiral-upstream/VILLA_SHA"
    source.parent.mkdir()
    sha = "75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb3"
    if case != "missing":
        source.write_text(
            {"empty": "", "wrong": sha[:-1] + "0\n"}.get(case, sha + "\n")
        )
    setup = 'mkdir "$1"\n'
    if case == "directory":
        setup += 'mkdir "$1/FIT_TREE"\n'
    if case == "existing":
        setup += 'echo previous > "$1/FIT_TREE"\n'
    executable(scripts / "setup_workdir.sh", setup)
    (tmp_path / "spiral_out/upstream_fitter_chain.log").touch()
    executable(scripts / "run_render.sh", 'touch "$ROOT/launched"\nexit 9\n')
    executable(scripts / "sleep", "exec /bin/sleep 0.01\n")

    result = launch()
    recorded = tmp_path / "spiral_out/detfit_up1/FIT_TREE"
    assert result.returncode != 0
    if case == "valid":
        assert (tmp_path / "launched").exists()
        assert recorded.read_bytes() == source.read_bytes()
    else:
        assert not (tmp_path / "launched").exists(), result.stdout + result.stderr
        assert "FIT_TREE_FAILED upfit_s1" in result.stdout + result.stderr
        if case == "existing":
            assert recorded.read_text() == "previous\n"
        if case == "directory":
            assert not list(recorded.iterdir())


def test_upstream_fit_tree_short_write_cannot_publish_a_valid_prefix(tmp_path):
    pytest.importorskip("resource")
    source = tmp_path / "VILLA_SHA"
    source.write_text("75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb3\n")
    recorded = tmp_path / "FIT_TREE"
    # Limit only the child process. Nine bytes alone look like the registered ID.
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "import resource, runpy, sys; "
            "resource.setrlimit(resource.RLIMIT_FSIZE, (9, 9)); "
            "sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')",
            str(SCRIPTS / "artifacts.py"),
            "record-fit-tree",
            str(source),
            str(recorded),
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 1 and "[artifact]" in result.stderr, result.stderr
    assert not recorded.exists()
