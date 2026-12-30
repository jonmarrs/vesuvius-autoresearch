"""The manual promotion of a kept loop candidate (scripts/promote_loop_candidate.py) on a synthetic loop checkout."""

import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import pytest
import torch

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


P = _load("promote_loop_candidate")
PROTOCOL = "seeded-sample-400-v3+z1-27"
FILES = (
    "best_model.pt",
    "config.json",
    "autoresearch_history.json",
    "results.tsv",
    "prize_readiness.tsv",
)


def _ckpt(config, val_f1, lift=1.2, inputs="abc", protocol=PROTOCOL, weights=None):
    return {
        "model_state_dict": {"w": torch.zeros(2, 3) if weights is None else weights},
        "val_bpb": 0.367, "avg_skel_dist": 1.5, "avg_centerline_dice": 0.4, "avg_cc_diff": 2.0, "avg_mean_ap": 0.3,
        "val_f1": val_f1, "val_f1_threshold": 0.5, "val_protocol": protocol, "ap_prevalence_lift": lift,
        "roc_auc": 0.58, "submittable": True, "window_ok": True, "window_mm": 0.512, "villa_metrics_ok": True,
        "prize_gate_failures": [],
        "validation_diag": {"complete": True, "requested_patches": 400, "scored_patches": 400, "batch_errors": 0,
                            "protocol": protocol, "inputs_sha256": inputs},
        "config": dict(config),
    }  # fmt: skip


def _git(loop, *args):
    return subprocess.run(
        ["git", "-C", str(loop), *args], capture_output=True, text=True, check=True
    ).stdout


def _loop(tmp_path, **cand):
    """A loop checkout: config.json, an incumbent, a candidate with aug_mode tweaked, the logs; stopped."""
    loop = tmp_path / "loop"
    loop.mkdir()
    config = asdict(P.ExperimentConfig())
    config.update(aug_mode="albumentations", depth_band=[1, 27], num_layers=16)
    (loop / "config.json").write_text(json.dumps(config, indent=4))
    torch.save(_ckpt(config, 0.2658), loop / "best_model.pt")
    tweaked = {**config, "aug_mode": "batchgeneratorsv2"}
    candidate = tmp_path / "candidate.pt"
    spec = {"config": tweaked, "val_f1": 0.2710, **cand}
    torch.save(_ckpt(spec.pop("config"), spec.pop("val_f1"), **spec), candidate)
    (loop / "autoresearch_history.json").write_text(
        json.dumps({"features": 2.5, "optimizer": 1.0}, indent=4)
    )
    row = ["2026-10-26 18:49:30", "0.367000", "1.500000", "0.400000", "2.000", "3.000", "0.3000", "0.500000",
           "0.75", "10.227", "9087.7", json.dumps(tweaked)]  # fmt: skip
    other = [*row[:11], json.dumps(config)]
    (loop / "history.tsv").write_text("\t".join(P.HISTORY_COLUMNS) + "\n" + "\t".join(other) + "\n" + "\t".join(row) + "\n")  # fmt: skip
    (loop / "results.tsv").write_text("\t".join(P.RESULTS_COLUMNS) + "\n")
    (loop / "prize_readiness.tsv").write_text(
        "\t".join(P.PRIZE_READINESS_COLUMNS) + "\n"
    )
    (loop / ".loop_paused").write_text("")
    _git(loop, "init", "-q")
    _git(loop, "config", "user.email", "t@example.com")
    _git(loop, "config", "user.name", "t")
    _git(loop, "add", "config.json", "best_model.pt", "autoresearch_history.json")
    _git(loop, "commit", "-q", "-m", "start")
    return loop, candidate


def _run(loop, candidate, *extra, monkeypatch):
    monkeypatch.chdir(loop)
    monkeypatch.setattr(P, "validation_inputs_fingerprint", lambda uri, band: "abc")
    return P.main(["--candidate", str(candidate), "--tweak", "aug_mode=batchgeneratorsv2", "--family", "features",
                   "--reason", "the owner's decision", *extra])  # fmt: skip


def _hashes(loop):
    return {f: hashlib.sha256((loop / f).read_bytes()).hexdigest() for f in FILES}


def test_a_dry_run_checks_everything_and_changes_nothing(tmp_path, monkeypatch, capsys):
    loop, candidate = _loop(tmp_path)
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    assert _run(loop, candidate, monkeypatch=monkeypatch) == 0
    out = capsys.readouterr().out
    assert "all checks pass" in out and "dry run: nothing changed" in out
    assert _hashes(loop) == before and _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize(
    "cand, failed",
    [
        ({"val_f1": 0.2650}, "beats the incumbent"),
        ({"val_f1": True}, "beats the incumbent"),  # a bool is not a score of 1.0
        ({"lift": 1.01}, "AP lift"),
        ({"inputs": "xyz"}, "validation inputs"),
        ({"protocol": "seeded-sample-400-v2"}, "protocol"),
        ({"weights": torch.zeros(3, 3)}, "architecture"),
    ],
)
def test_a_candidate_failing_a_gate_is_refused(tmp_path, monkeypatch, cand, failed):
    loop, candidate = _loop(tmp_path, **cand)
    before = _hashes(loop)
    with pytest.raises(SystemExit, match=failed):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before


def test_a_candidate_whose_config_differs_elsewhere_is_refused(tmp_path, monkeypatch):
    config = {
        **asdict(P.ExperimentConfig()),
        "aug_mode": "batchgeneratorsv2",
        "depth_band": [1, 27],
        "num_layers": 16,
        "lr": 0.123,
    }
    loop, candidate = _loop(tmp_path, config=config)
    with pytest.raises(SystemExit, match="config"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)


def test_apply_uses_the_checkpoint_bytes_that_passed_validation(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    validated = candidate.read_bytes()
    original_checks = P.checks

    def changed_after_validation(*args, **kwargs):
        result = original_checks(*args, **kwargs)
        candidate.write_bytes(b"replaced after validation")
        return result

    monkeypatch.setattr(P, "checks", changed_after_validation)
    assert _run(loop, candidate, "--apply", monkeypatch=monkeypatch) == 0
    assert (loop / "best_model.pt").read_bytes() == validated
    assert hashlib.sha256(validated).hexdigest() in _git(
        loop, "log", "-1", "--format=%B"
    )


@pytest.mark.parametrize("log", ["results.tsv", "prize_readiness.tsv"])
@pytest.mark.parametrize("link", ["symlink", "hardlink"])
def test_manual_promotion_refuses_linked_logs(tmp_path, monkeypatch, log, link):
    loop, candidate = _loop(tmp_path)
    target = tmp_path / "other.tsv"
    path = loop / log
    path.rename(target)
    if link == "symlink":
        path.symlink_to(target)
    else:
        path.hardlink_to(target)
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")

    with pytest.raises(SystemExit, match=log):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert path.samefile(target) and _hashes(loop) == before
    assert _git(loop, "rev-parse", "HEAD") == head
    assert not (loop / "local_data/loop_promotions").exists()


@pytest.mark.parametrize("change", ["symlink", "hardlink", "wrong_header"])
def test_changed_log_at_append_rolls_back_promotion(tmp_path, monkeypatch, change):
    loop, candidate = _loop(tmp_path)
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    log = loop / "prize_readiness.tsv"
    header = log.read_bytes()
    target = tmp_path / "other.tsv"
    target.write_bytes(header)

    def swap_before_append(path, mode="r", *args, **kwargs):
        if path == log and mode.startswith("a"):
            log.unlink()
            if change == "symlink":
                log.symlink_to(target)
            elif change == "hardlink":
                log.hardlink_to(target)
            else:
                log.write_text("unexpected header\n")
        return open(path, mode, *args, **kwargs)

    monkeypatch.setattr(P, "open", swap_before_append, raising=False)
    with pytest.raises(SystemExit, match=log.name):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert target.read_bytes() == header
    if change == "wrong_header":
        assert log.read_bytes() == b"unexpected header\n"
    else:
        assert log.samefile(target)
        assert log.is_symlink() == (change == "symlink")
    after = _hashes(loop)
    for name in FILES:
        if name != log.name:
            assert after[name] == before[name], name
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("replicate", [False, True])
@pytest.mark.parametrize("when", ["before", "after", "rollback"])
def test_promotion_preserves_swapped_existing_log(
    tmp_path, monkeypatch, replicate, when
):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    replacement = tmp_path / "replacement.tsv"
    contents = log.read_bytes() + b"other work\n"
    replacement.write_bytes(contents)
    before = _hashes(loop)
    append = P._append

    def swap(path, *args):
        if path == log and when == "before":
            replacement.replace(log)
        append(path, *args)
        if path.name == "prize_readiness.tsv" and when != "before":
            replacement.replace(log)
            if when == "rollback":
                raise OSError("second append failed")

    monkeypatch.setattr(P, "_append", swap)
    error = OSError if when == "rollback" else SystemExit
    message = "second append failed" if when == "rollback" else "results.tsv"
    with pytest.raises(error, match=message):
        if replicate:
            rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
            P.promote_files(
                loop, candidate.read_bytes(), rows, "stamp", missing_ok=True
            )
        else:
            _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert log.read_bytes() == contents
    after = _hashes(loop)
    for name in FILES:
        if name != log.name:
            assert after[name] == before[name], name


@pytest.mark.parametrize("replace", [True, False])
def test_existing_log_changed_during_restore_copy(tmp_path, monkeypatch, replace):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    prize = loop / "prize_readiness.tsv"
    model = loop / "best_model.pt"
    before = model.read_bytes(), prize.read_bytes()
    copy_backup = P._copy_backup
    append = P._append

    def replace_during_copy(backup, tmp):
        copy_backup(backup, tmp)
        if tmp.name == log.name:
            if replace:
                log.unlink()
            log.write_bytes(b"other work\n")

    def fail_after_append(path, *args):
        append(path, *args)
        if path == prize:
            raise OSError("second append failed")

    monkeypatch.setattr(P, "_copy_backup", replace_during_copy)
    monkeypatch.setattr(P, "_append", fail_after_append)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    with pytest.raises(OSError, match="second append failed"):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert log.read_bytes() == b"other work\n"
    assert (model.read_bytes(), prize.read_bytes()) == before


@pytest.mark.parametrize("tail", [b"", b"\npartial row"])
def test_manual_promotion_preserves_unterminated_log(tmp_path, monkeypatch, tail):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    log.write_bytes(log.read_bytes().rstrip(b"\n") + tail)
    before = _hashes(loop)

    with pytest.raises(SystemExit, match="results.tsv.*line break"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before
    assert not (loop / "local_data/loop_promotions").exists()


def test_replicate_promotion_refuses_dangling_log(tmp_path):
    loop, candidate = _loop(tmp_path)
    path = loop / "results.tsv"
    path.unlink()
    target = tmp_path / "missing.tsv"
    path.symlink_to(target)
    model = (loop / "best_model.pt").read_bytes()
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}

    with pytest.raises(SystemExit, match=path.name):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert path.is_symlink() and not target.exists()
    assert (loop / "best_model.pt").read_bytes() == model
    assert not (loop / "local_data/loop_promotions").exists()


@pytest.mark.parametrize("log", ["results.tsv", "prize_readiness.tsv"])
def test_invalid_log_headers_refuse_before_changing_promotion_files(
    tmp_path, monkeypatch, log
):
    loop, candidate = _loop(tmp_path)
    (loop / log).write_text("wrong header\n")
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    with pytest.raises(SystemExit, match="header"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("log", ["results.tsv", "prize_readiness.tsv"])
def test_manual_promotion_still_requires_its_existing_log_files(
    tmp_path, monkeypatch, log
):
    loop, candidate = _loop(tmp_path)
    (loop / log).unlink()
    before = {name: (loop / name).read_bytes() for name in FILES if name != log}
    head = _git(loop, "rev-parse", "HEAD")
    with pytest.raises(FileNotFoundError):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert not (loop / log).exists()
    assert {name: (loop / name).read_bytes() for name in before} == before
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize(
    "patch, failed",
    [
        ({"requested_patches": None, "scored_patches": None}, "validation complete"),
        ({"requested_patches": 0, "scored_patches": 0}, "validation complete"),
        ({"requested_patches": 399, "scored_patches": 399}, "validation complete"),
        ({"protocol": "another protocol"}, "protocol"),
    ],
)
def test_inconsistent_validation_diagnostics_are_refused(
    tmp_path, monkeypatch, patch, failed
):
    loop, candidate = _loop(tmp_path)
    saved = torch.load(candidate, weights_only=False)
    saved["validation_diag"].update(patch)
    torch.save(saved, candidate)
    before = _hashes(loop)
    with pytest.raises(SystemExit, match=failed):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before


def test_apply_holds_the_checkout_lock_during_file_replacement(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    original_replace = P._replace
    checked = []

    def require_lock(path, write, **kwargs):
        probe = subprocess.run(
            [
                sys.executable,
                "-c",
                "import fcntl, sys\n"
                "with open(sys.argv[1], 'a+') as stream:\n"
                "    try:\n"
                "        fcntl.lockf(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
                "    except BlockingIOError:\n"
                "        sys.exit(0)\n"
                "sys.exit(1)\n",
                str(loop / "autoresearch.lock"),
            ],
            check=False,
        )
        assert probe.returncode == 0, "the checkout was not locked during promotion"
        checked.append(path.name)
        original_replace(path, write, **kwargs)

    monkeypatch.setattr(P, "_replace", require_lock)
    assert _run(loop, candidate, "--apply", monkeypatch=monkeypatch) == 0
    assert len(checked) == len(P.PROMOTION_FILES)
    assert set(checked) == set(P.PROMOTION_FILES)


@pytest.mark.parametrize("changed", ["config.json", "best_model.pt"])
def test_apply_refuses_if_checked_files_change_before_the_lock(
    tmp_path, monkeypatch, changed
):
    loop, candidate = _loop(tmp_path)
    original_stopped = P.stopped
    after_change = {}

    def changed_while_stopping(repo, **kwargs):
        original_stopped(repo, **kwargs)
        if kwargs.get("check_lock", True):
            path = repo / changed
            path.write_bytes(path.read_bytes() + b" ")
            after_change.update(_hashes(repo))

    monkeypatch.setattr(P, "stopped", changed_while_stopping)
    head = _git(loop, "rev-parse", "HEAD")
    with pytest.raises(SystemExit, match="changed after validation"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == after_change
    assert _git(loop, "rev-parse", "HEAD") == head


def test_apply_refuses_if_validation_inputs_change_before_the_lock(
    tmp_path, monkeypatch
):
    loop, candidate = _loop(tmp_path)
    original_stopped = P.stopped

    def changed_while_stopping(repo, **kwargs):
        original_stopped(repo, **kwargs)
        monkeypatch.setattr(
            P, "validation_inputs_fingerprint", lambda uri, band: "changed"
        )

    monkeypatch.setattr(P, "stopped", changed_while_stopping)
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    with pytest.raises(SystemExit, match="validation inputs changed"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before
    assert _git(loop, "rev-parse", "HEAD") == head


def test_apply_refuses_unless_the_loop_is_stopped(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    (loop / ".loop_paused").unlink()
    with pytest.raises(SystemExit, match="loop_paused"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    (loop / ".loop_paused").write_text("")
    monkeypatch.setattr(P.loop_control, "running_pid", lambda repo: 4242)
    with pytest.raises(SystemExit, match="4242"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    monkeypatch.setattr(P.loop_control, "running_pid", lambda repo: None)
    (loop / ".best_model.pt.held").write_text("")
    with pytest.raises(SystemExit, match="held"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)


@pytest.mark.parametrize("during_lock", [False, True])
def test_apply_refuses_an_unresolved_hold(tmp_path, monkeypatch, during_lock):
    loop, candidate = _loop(tmp_path)
    hold = loop / ".best_model.pt.held"
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    if during_lock:
        acquire = P.loop_control.acquire_lock

        def acquire_with_hold(path):
            hold.symlink_to("missing.pt")
            return acquire(path)

        monkeypatch.setattr(P.loop_control, "acquire_lock", acquire_with_hold)
    else:
        hold.symlink_to("missing.pt")

    with pytest.raises(SystemExit, match="held incumbent"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert hold.readlink() == Path("missing.pt")
    assert _hashes(loop) == before
    assert _git(loop, "rev-parse", "HEAD") == head
    assert not (loop / "local_data/loop_promotions").exists()
    assert (loop / "autoresearch.lock").exists() == during_lock


@pytest.mark.parametrize("kind", ["file", "symlink", "hardlink"])
def test_promotion_staging_preserves_existing_entries(tmp_path, monkeypatch, kind):
    loop, candidate = _loop(tmp_path)
    old = loop / ".best_model.pt.promote.tmp"
    other = tmp_path / "unrelated.pt"
    other.write_bytes(b"unrelated")
    if kind == "symlink":
        old.symlink_to(other)
    elif kind == "hardlink":
        old.hardlink_to(other)
    else:
        old.write_bytes(b"prior temporary file")
    original = old.lstat()
    contents = old.read_bytes()
    model = loop / "best_model.pt"
    model.chmod(0o640)

    assert _run(loop, candidate, "--apply", monkeypatch=monkeypatch) == 0
    assert other.read_bytes() == b"unrelated"
    assert old.lstat().st_ino == original.st_ino
    assert old.read_bytes() == contents
    assert not model.is_symlink() and model.stat().st_nlink == 1
    assert model.stat().st_mode & 0o777 == 0o640
    assert model.read_bytes() == candidate.read_bytes()


def test_failed_staging_cleans_up_only_its_own_output(tmp_path):
    target = tmp_path / "config.json"
    target.write_text("original")

    def interrupted(path):
        path.write_text("partial")
        raise OSError("interrupted write")

    with pytest.raises(OSError, match="interrupted write"):
        P._replace(target, interrupted)
    assert target.read_text() == "original"
    assert list(tmp_path.iterdir()) == [target]


def test_apply_promotes_as_the_loop_does_and_keeps_the_old_files(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    old = {f: (loop / f).read_bytes() for f in FILES}
    (loop / "unrelated.txt").write_text("staged by the operator")
    _git(loop, "add", "unrelated.txt")
    assert (
        _run(
            loop,
            candidate,
            "--apply",
            "--stamp",
            "2026-10-27 10:00:00",
            monkeypatch=monkeypatch,
        )
        == 0
    )
    assert (loop / "best_model.pt").read_bytes() == candidate.read_bytes()
    config = json.loads((loop / "config.json").read_text())
    assert (
        config == torch.load(candidate, weights_only=False)["config"]
        and config["aug_mode"] == "batchgeneratorsv2"
    )
    assert json.loads((loop / "autoresearch_history.json").read_text()) == {
        "features": 3.5,
        "optimizer": 1.0,
    }
    results = (loop / "results.tsv").read_text().splitlines()
    history_row = (loop / "history.tsv").read_text().splitlines()[2].split("\t")
    assert results[1].split("\t") == [
        "2026-10-27 10:00:00",
        *history_row[1:6],
        *history_row[7:],
    ]
    prize = (loop / "prize_readiness.tsv").read_text().splitlines()[1].split("\t")
    assert prize == ["2026-10-27 10:00:00", "True", "True", "0.5120", "True", str(config["patch_size"]),
                     *history_row[1:6], history_row[11]]  # fmt: skip
    # the commit: exactly the loop's promotion files; the operator's staged file stays staged
    assert set(_git(loop, "show", "--name-only", "--format=", "HEAD").split()) == set(
        P.PROMOTION_FILES
    )
    assert "aug_mode_batchgeneratorsv2" in _git(loop, "log", "-1", "--format=%B")
    assert _git(loop, "diff", "--cached", "--name-only").split() == ["unrelated.txt"]
    kept = next((loop / "local_data/loop_promotions").iterdir())
    assert {f: (kept / f).read_bytes() for f in FILES} == old
    # again: the candidate is now the incumbent, so it no longer beats it
    with pytest.raises(SystemExit, match="beats the incumbent"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)


def test_the_row_schemas_are_train_pys():
    tree = ast.parse((ROOT / "scripts/training/train.py").read_text())
    got = {
        n.targets[0].id: n.value
        for n in tree.body
        if isinstance(n, ast.Assign)
        and getattr(n.targets[0], "id", None)
        in ("HISTORY_COLUMNS", "PRIZE_READINESS_COLUMNS")  # fmt: skip
    }
    history = ast.literal_eval(got["HISTORY_COLUMNS"])
    assert history == P.HISTORY_COLUMNS
    assert ast.literal_eval(got["PRIZE_READINESS_COLUMNS"]) == P.PRIZE_READINESS_COLUMNS
    gates = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and getattr(n.targets[0], "id", None)
        in ("LIFT_MARGIN", "F1_NOISE_TOLERANCE")  # fmt: skip
    }
    assert gates == {
        "LIFT_MARGIN": P.LIFT_MARGIN,
        "F1_NOISE_TOLERANCE": P.F1_NOISE_TOLERANCE,
    }
    assert tuple(c for c in history if c != "avg_mean_ap") == P.RESULTS_COLUMNS
    loop_src = (ROOT / "run_autoresearch_loop.py").read_text()
    assert "PROMOTION_FILES = (CONFIG_FILE, INCUMBENT, HISTORY_FILE)" in loop_src
    assert P.PROMOTION_FILES == (
        "config.json",
        "best_model.pt",
        "autoresearch_history.json",
    )


@pytest.mark.parametrize("replicate", [False, True])
def test_failed_first_append_preserves_untouched_destinations(
    tmp_path, monkeypatch, replicate
):
    loop, candidate = _loop(tmp_path)
    config = loop / "config.json"
    history = loop / "autoresearch_history.json"
    prize = loop / "prize_readiness.tsv"
    model = loop / "best_model.pt"
    results = loop / "results.tsv"
    before = model.read_bytes(), results.read_bytes()
    original_config = config.read_bytes()
    edited_prize = prize.read_bytes() + b"other work\n"
    append = P._append

    def fail_after_first_append(path, *args):
        assert path == results
        append(path, *args)
        config.write_bytes(b'{"changed": true}')
        history.unlink()
        prize.write_bytes(edited_prize)
        raise OSError("first append failed")

    monkeypatch.setattr(P, "_append", fail_after_first_append)
    with pytest.raises(OSError, match="first append failed"):
        if replicate:
            rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
            P.promote_files(
                loop, candidate.read_bytes(), rows, "stamp", missing_ok=True
            )
        else:
            _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert (model.read_bytes(), results.read_bytes()) == before
    assert config.read_bytes() == b'{"changed": true}'
    assert not history.exists()
    assert prize.read_bytes() == edited_prize
    kept = next((loop / "local_data/loop_promotions").iterdir())
    assert (kept / config.name).read_bytes() == original_config


@pytest.mark.parametrize(
    "name,replicate",
    [
        ("config.json", False),
        ("autoresearch_history.json", False),
        ("best_model.pt", False),
        ("best_model.pt", True),
    ],
)
@pytest.mark.parametrize("stage", ["backup", "staging", "published", "rollback"])
def test_promotion_preserves_concurrent_file_edits(
    tmp_path, monkeypatch, name, replicate, stage
):
    loop, candidate = _loop(tmp_path)
    target = loop / name
    before = _hashes(loop)
    head = _git(loop, "rev-parse", "HEAD")
    edit = b'{"other": 42}'
    backups = P._backups
    replace = P._replace
    changed = False

    def before_backup(*args, **kwargs):
        target.write_bytes(edit)
        return backups(*args, **kwargs)

    def interrupt(path, write, **kwargs):
        nonlocal changed
        if path != target or changed:
            return replace(path, write, **kwargs)
        changed = True
        if stage == "staging":

            def edit_while_staging(tmp):
                write(tmp)
                target.write_bytes(edit)

            return replace(path, edit_while_staging, **kwargs)
        replace(path, write, **kwargs)
        target.write_bytes(edit)
        if stage == "rollback":
            raise OSError("promotion interrupted")

    if stage == "backup":
        monkeypatch.setattr(P, "_backups", before_backup)
    else:
        monkeypatch.setattr(P, "_replace", interrupt)
    error = OSError if stage == "rollback" else SystemExit
    message = "promotion interrupted" if stage == "rollback" else name
    with pytest.raises(error, match=message):
        if replicate:
            rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
            P.promote_files(
                loop,
                candidate.read_bytes(),
                rows,
                "stamp",
                missing_ok=True,
                incumbent_raw=target.read_bytes(),
            )
        else:
            _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert target.read_bytes() == edit
    before[name] = hashlib.sha256(edit).hexdigest()
    assert _hashes(loop) == before
    assert _git(loop, "rev-parse", "HEAD") == head
    assert _git(loop, "diff", "--cached", "--name-only") == ""


@pytest.mark.parametrize("change", ["remove", "replace"])
@pytest.mark.parametrize("name", ["config.json", "best_model.pt"])
def test_file_changed_during_final_log_check(tmp_path, monkeypatch, change, name):
    loop, candidate = _loop(tmp_path)
    target = loop / name
    original = target.read_bytes()
    before = _hashes(loop)
    head = _git(loop, "rev-parse", "HEAD")
    matches = P._PromotionLog.matches
    published = None

    def check_log(log, path):
        nonlocal published
        result = matches(log, path)
        if (
            path.name == "prize_readiness.tsv"
            and log.appended
            and published is None
            and target.read_bytes() != original
        ):
            published = target.read_bytes()
            target.unlink()
            if change == "replace":
                target.write_bytes(published)
        return result

    monkeypatch.setattr(P._PromotionLog, "matches", check_log)
    with pytest.raises(SystemExit, match=f"{name} changed"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert published is not None
    if change == "remove":
        assert not target.exists()
    else:
        assert target.read_bytes() == published
    for name in FILES:
        if name != target.name:
            assert (
                hashlib.sha256((loop / name).read_bytes()).hexdigest() == before[name]
            )
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("tail", [b"", b"x"])
def test_rejects_damaged_staged_checkpoint(tmp_path, monkeypatch, tail):
    loop, _ = _loop(tmp_path)
    before = _hashes(loop)
    replace = P._replace
    raw = b"a" * (1024 * 1024 + 1)

    def damage(path, write, **kwargs):
        def damaged_write(tmp):
            write(tmp)
            tmp.write_bytes(raw[:-1] + tail)

        return replace(path, damaged_write, **kwargs)

    monkeypatch.setattr(P, "_replace", damage)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    model = loop / "best_model.pt"
    with model.open("rb") as original:
        with pytest.raises(SystemExit, match="staged best_model.pt"):
            P.promote_files(loop, raw, rows, "stamp")
        assert os.path.samefile(original.fileno(), model)
    assert _hashes(loop) == before


def test_config_failure_preserves_untouched_history(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    history = loop / "autoresearch_history.json"
    before = _hashes(loop)
    replace = P._replace

    def fail_config(path, write, **kwargs):
        replace(path, write, **kwargs)
        if path.name == "config.json" and history.exists():
            history.unlink()
            raise OSError("config replacement interrupted")

    monkeypatch.setattr(P, "_replace", fail_config)
    with pytest.raises(OSError, match="config replacement interrupted"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert not history.exists()
    for name in FILES:
        if name != history.name:
            assert (
                hashlib.sha256((loop / name).read_bytes()).hexdigest() == before[name]
            )


def test_failure_after_history_replacement_restores_all_files(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    before = _hashes(loop)
    replace = P._replace
    failed = False

    def fail_after_history(path, write, **kwargs):
        nonlocal failed
        replace(path, write, **kwargs)
        if path.name == "autoresearch_history.json" and not failed:
            failed = True
            raise OSError("history replacement interrupted")

    monkeypatch.setattr(P, "_replace", fail_after_history)
    with pytest.raises(OSError, match="history replacement interrupted"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before


def test_log_restore_failure_does_not_split_model_from_config(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    before = _hashes(loop)
    replace = P._replace
    restoring = False

    def interrupt(path, write, **kwargs):
        nonlocal restoring
        if restoring and path.name == "results.tsv":
            raise OSError("log restore failed")
        replace(path, write, **kwargs)
        if not restoring and path.name == "autoresearch_history.json":
            restoring = True
            raise OSError("promotion interrupted")

    monkeypatch.setattr(P, "_replace", interrupt)
    with pytest.raises(OSError, match="log restore failed"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    after = _hashes(loop)
    for name in P.PROMOTION_FILES:
        assert after[name] == before[name], name


@pytest.mark.parametrize("change", ["remove", "symlink", "replace"])
@pytest.mark.parametrize("fail_at", ["append", "history"])
def test_rollback_uses_original_checkpoint_after_backup_path_changes(
    tmp_path, monkeypatch, change, fail_at
):
    loop, candidate = _loop(tmp_path)
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    unrelated = tmp_path / "other.pt"
    unrelated.write_bytes(b"unrelated")
    replace = P._replace
    append = P._append
    damaged = []

    def fail():
        kept = next((loop / "local_data/loop_promotions").iterdir())
        backup = kept / "best_model.pt"
        backup.unlink()
        if change == "symlink":
            backup.symlink_to(unrelated)
        elif change == "replace":
            backup.write_bytes(b"replacement")
        damaged.append(backup)
        raise OSError("simulated failure")

    def fail_append(path, *args):
        if path.name == "prize_readiness.tsv":
            fail()
        return append(path, *args)

    def fail_history(path, write, **kwargs):
        if path.name == "autoresearch_history.json" and not damaged:
            fail()
        return replace(path, write, **kwargs)

    if fail_at == "append":
        monkeypatch.setattr(P, "_append", fail_append)
    else:
        monkeypatch.setattr(P, "_replace", fail_history)
    with pytest.raises(OSError, match="simulated failure"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert damaged and _hashes(loop) == before
    assert unrelated.read_bytes() == b"unrelated"
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("replicate", [False, True])
@pytest.mark.parametrize("truncate", [False, True])
def test_in_place_backup_edits_do_not_change_rollback(
    tmp_path, monkeypatch, replicate, truncate
):
    loop, candidate = _loop(tmp_path)
    # Exercise the disk-backed snapshot as well as small in-memory ones.
    with (loop / "results.tsv").open("ab") as log:
        log.write(b"row\n" * 300_000)
    before = _hashes(loop)
    head = _git(loop, "rev-parse", "HEAD")
    append = P._append

    def fail_after_append(path, *args):
        append(path, *args)
        if path.name == "prize_readiness.tsv":
            kept = next((loop / "local_data/loop_promotions").iterdir())
            for name in FILES:
                backup = kept / name
                backup.write_bytes(b"" if truncate else b"x" * backup.stat().st_size)
            raise OSError("simulated failure")

    monkeypatch.setattr(P, "_append", fail_after_append)
    with pytest.raises(OSError, match="simulated failure"):
        if replicate:
            rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
            P.promote_files(
                loop, candidate.read_bytes(), rows, "stamp", missing_ok=True
            )
        else:
            _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("suffix", [b"", b"X", b"ZX"])
def test_promotion_checks_entire_incumbent_before_reusing_bytes(tmp_path, suffix):
    loop, candidate = _loop(tmp_path)
    prefix = b"a" * (1024 * 1024)
    (loop / "best_model.pt").write_bytes(prefix + suffix)
    before = _hashes(loop)

    with pytest.raises(SystemExit, match="best_model.pt changed after validation"):
        P.promote_files(
            loop, candidate.read_bytes(), {}, "stamp", incumbent_raw=prefix + b"Z"
        )
    assert _hashes(loop) == before


@pytest.mark.parametrize(
    "replicate,change",
    [
        (False, "replace"),
        (False, "edit"),
        (False, "during_copy"),
        (True, "replace"),
        (True, "edit"),
        (True, "remove"),
        (True, "create"),
    ],
)
def test_refuse_log_changed_since_preflight(tmp_path, monkeypatch, replicate, change):
    loop, candidate = _loop(tmp_path)
    log = loop / "prize_readiness.tsv"
    original = log.read_bytes() + b"old\n"
    edited = original[:-4] + b"new\n"
    log.write_bytes(original)
    os.utime(log, (1, 1))
    if change == "create":
        log.unlink()
    model = loop / "best_model.pt"
    head = _git(loop, "rev-parse", "HEAD")
    others = {name: (loop / name).read_bytes() for name in FILES if name != log.name}
    backups, snapshot = P._backups, P._rollback_snapshot

    def before_backup(*args, **kwargs):
        if change == "remove":
            log.unlink()
        elif change == "replace":
            other = tmp_path / "other.tsv"
            other.write_bytes(original)
            other.replace(log)
        elif change in ("edit", "create"):
            log.write_bytes(edited)
        return backups(*args, **kwargs)

    def during_copy(source, *args, **kwargs):
        if Path(source.name) == log:
            log.write_bytes(edited)
        return snapshot(source, *args, **kwargs)

    if change == "during_copy":
        monkeypatch.setattr(P, "_rollback_snapshot", during_copy)
    else:
        monkeypatch.setattr(P, "_backups", before_backup)
    with model.open("rb") as incumbent:
        with pytest.raises(SystemExit, match=log.name):
            if replicate:
                rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
                P.promote_files(
                    loop, candidate.read_bytes(), rows, "stamp", missing_ok=True
                )
            else:
                _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
        assert os.path.samefile(incumbent.fileno(), model)
    if change == "remove":
        assert not log.exists()
    else:
        assert log.read_bytes() == (original if change == "replace" else edited)
    assert {name: (loop / name).read_bytes() for name in others} == others
    assert _git(loop, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("replicate", [False, True])
@pytest.mark.parametrize("after_copy", [False, True])
def test_refuse_log_edit_with_coarse_timestamps(
    tmp_path, monkeypatch, replicate, after_copy
):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    with log.open("ab") as f:
        f.write(b"row\n" * 300_000)
    original = log.read_bytes()
    edited = original[:-4] + b"new\n"
    before = log.stat()
    lstat, fstat = Path.lstat, os.fstat

    # Simulate both timestamps staying in the same tick on this inode.
    def coarse(info):
        if os.path.samestat(info, before) and info.st_size == before.st_size:
            return before
        return info

    monkeypatch.setattr(Path, "lstat", lambda path: coarse(lstat(path)))
    monkeypatch.setattr(os, "fstat", lambda fd: coarse(fstat(fd)))
    backups = P._backups

    def intervene(*args, **kwargs):
        if not after_copy:
            log.write_bytes(edited)
        result = backups(*args, **kwargs)
        if after_copy:
            log.write_bytes(edited)
        return result

    monkeypatch.setattr(P, "_backups", intervene)
    model = loop / "best_model.pt"
    with model.open("rb") as incumbent:
        with pytest.raises(SystemExit, match="results.tsv changed"):
            if replicate:
                rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
                P.promote_files(
                    loop, candidate.read_bytes(), rows, "stamp", missing_ok=True
                )
            else:
                _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
        # A rollback after publishing the candidate would replace the inode.
        assert os.path.samefile(incumbent.fileno(), model)
    assert log.read_bytes() == edited
    (backup,) = (loop / "local_data/loop_promotions").glob("*/results.tsv")
    assert backup.read_bytes() == original


@pytest.mark.parametrize("fail_early", [False, True])
def test_replicate_promotion_preserves_late_live_log(tmp_path, monkeypatch, fail_early):
    loop, candidate = _loop(tmp_path)
    log = loop / "prize_readiness.tsv"
    contents = log.read_bytes() + b"other work\n"
    log.unlink()
    model = loop / "best_model.pt"
    results = loop / "results.tsv"
    before = model.read_bytes(), results.read_bytes()
    replace = P._replace

    def create_after_backup(path, write, **kwargs):
        replace(path, write, **kwargs)
        if path == model and not log.exists():
            log.write_bytes(contents)
            if fail_early:
                raise OSError("failure before append")

    monkeypatch.setattr(P, "_replace", create_after_backup)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    with pytest.raises(
        (OSError, SystemExit), match="failure before append|prize_readiness.tsv"
    ):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert log.read_bytes() == contents
    assert (model.read_bytes(), results.read_bytes()) == before


@pytest.mark.parametrize("replacement", ["regular", "symlink", "hardlink", "missing"])
@pytest.mark.parametrize("fail_append", [False, True])
def test_replicate_rollback_preserves_replaced_new_log(
    tmp_path, monkeypatch, replacement, fail_append
):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    log.unlink()
    other = tmp_path / "unrelated.tsv"
    other.write_bytes(b"other work\n")
    model = loop / "best_model.pt"
    prize = loop / "prize_readiness.tsv"
    before = model.read_bytes(), prize.read_bytes()
    append = P._append

    def replace_during_second_append(path, *args):
        if path == prize:
            log.unlink()
            if replacement == "symlink":
                log.symlink_to(other)
            elif replacement == "hardlink":
                log.hardlink_to(other)
            elif replacement == "regular":
                log.write_bytes(other.read_bytes())
            if fail_append:
                raise OSError("second append failed")
        append(path, *args)

    monkeypatch.setattr(P, "_append", replace_during_second_append)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    error = OSError if fail_append else SystemExit
    message = "second append failed" if fail_append else "results.tsv changed"
    with pytest.raises(error, match=message):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert other.read_bytes() == b"other work\n"
    if replacement == "missing":
        assert not log.exists()
    else:
        assert log.read_bytes() == other.read_bytes()
        assert log.is_symlink() == (replacement == "symlink")
        assert log.samefile(other) == (replacement != "regular")
    assert (model.read_bytes(), prize.read_bytes()) == before


@pytest.mark.parametrize("edit", ["append", "overwrite", "truncate"])
@pytest.mark.parametrize("fail_append", [False, True])
@pytest.mark.parametrize("existing", [True, False])
def test_replicate_preserves_edited_log(
    tmp_path, monkeypatch, edit, fail_append, existing
):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    if existing:
        with log.open("ab") as f:
            f.write(b"previous row\n")
    else:
        log.unlink()
    model = loop / "best_model.pt"
    prize = loop / "prize_readiness.tsv"
    before = model.read_bytes(), prize.read_bytes()
    append = P._append
    changed = None

    def edit_during_second_append(path, *args):
        nonlocal changed
        if path == prize:
            original = log.read_bytes()
            changed = {
                "append": original + b"other work\n",
                "overwrite": original[:-4] + b"new\n",
                "truncate": original[:-4],
            }[edit]
            log.write_bytes(changed)
            if fail_append:
                raise OSError("second append failed")
        append(path, *args)

    monkeypatch.setattr(P, "_append", edit_during_second_append)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    error = OSError if fail_append else SystemExit
    message = "second append failed" if fail_append else "results.tsv changed"
    with pytest.raises(error, match=message):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert log.read_bytes() == changed
    assert (model.read_bytes(), prize.read_bytes()) == before


@pytest.mark.parametrize("replicate", [False, True])
@pytest.mark.parametrize("before_append", [False, True])
def test_rejects_edited_existing_log_beyond_first_chunk(
    tmp_path, monkeypatch, replicate, before_append
):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    with log.open("ab") as f:
        f.write(b"row\n" * 300_000)
    model = loop / "best_model.pt"
    prize = loop / "prize_readiness.tsv"
    before = model.read_bytes(), prize.read_bytes()
    offset = log.stat().st_size - 4
    append = P._append
    edited = None

    def edit_in_place(path, *args):
        nonlocal edited
        if path == (log if before_append else prize):
            with log.open("r+b") as f:
                f.seek(offset)
                f.write(b"new")
            edited = log.read_bytes()
        append(path, *args)

    monkeypatch.setattr(P, "_append", edit_in_place)
    with pytest.raises(SystemExit, match="results.tsv changed"):
        if replicate:
            rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
            P.promote_files(
                loop, candidate.read_bytes(), rows, "stamp", missing_ok=True
            )
        else:
            _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert log.read_bytes() == edited
    assert (model.read_bytes(), prize.read_bytes()) == before


def test_replicate_refuses_new_log_populated_before_append(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    log.unlink()
    append = P._append

    def populate(path, *args):
        if path == log:
            log.write_bytes(b"other work\n")
        append(path, *args)

    monkeypatch.setattr(P, "_append", populate)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    with pytest.raises(SystemExit, match="results.tsv changed"):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert log.read_bytes() == b"other work\n"


def test_existing_log_edited_during_comparison(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    original = log.read_bytes() + b"old\n"
    log.write_bytes(original)
    os.utime(log, (1, 1))
    pread = os.pread
    changed = original[:-4] + b"new\n"

    def edit_after_read(fd, size, offset):
        data = pread(fd, size, offset)
        if data == original:
            log.write_bytes(changed)
        return data

    monkeypatch.setattr(os, "pread", edit_after_read)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    with pytest.raises(SystemExit, match="results.tsv changed"):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert log.read_bytes() == changed


@pytest.mark.parametrize("ending", [b"\n", b"\r\n", b"\r"])
def test_existing_log_line_endings(tmp_path, ending):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    header = log.read_bytes().rstrip(b"\n") + ending
    log.write_bytes(header)
    rows = {"results.tsv": ["π", 42], "prize_readiness.tsv": ["row"]}
    P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert log.read_bytes() == header + "π\t42\n".encode()


@pytest.mark.parametrize("other_writer", [False, True])
@pytest.mark.parametrize("existing", [False, True])
def test_replicate_short_write_removes_only_its_own_bytes(
    tmp_path, monkeypatch, other_writer, existing
):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    header = log.read_bytes()
    if not existing:
        log.unlink()
    model = loop / "best_model.pt"
    original = model.read_bytes()
    write_log = P._PromotionLog.write

    def interrupt_write(self, path, stream, data):
        write = stream.write

        def short_write(data):
            if other_writer:
                log.write_bytes(b"other work\n")
            return write(data[:3])

        monkeypatch.setattr(stream, "write", short_write)
        write_log(self, path, stream, data)

    monkeypatch.setattr(P._PromotionLog, "write", interrupt_write)
    with pytest.raises(OSError, match="short write"):
        P.promote_files(
            loop,
            candidate.read_bytes(),
            {"results.tsv": ["row"]},
            "stamp",
            missing_ok=True,
        )
    if other_writer:
        assert log.read_bytes() == b"other work\n" + (
            b"row" if existing else header[:3]
        )
    elif existing:
        assert log.read_bytes() == header
    else:
        assert not log.exists()
    assert model.read_bytes() == original


def test_replicate_rollback_ignores_late_backup_path(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    log = loop / "results.tsv"
    log.unlink()
    model = (loop / "best_model.pt").read_bytes()
    kept = loop / "local_data/loop_promotions/stamp"
    append = P._append

    def fail_second_append(path, *args):
        if path.name == "prize_readiness.tsv":
            assert log.exists()
            (kept / log.name).write_bytes(b"unrelated")
            raise OSError("simulated failure")
        append(path, *args)

    monkeypatch.setattr(P, "_append", fail_second_append)
    rows = {"results.tsv": ["row"], "prize_readiness.tsv": ["row"]}
    with pytest.raises(OSError, match="simulated failure"):
        P.promote_files(loop, candidate.read_bytes(), rows, "stamp", missing_ok=True)
    assert not log.exists()
    assert (kept / log.name).read_bytes() == b"unrelated"
    assert (loop / "best_model.pt").read_bytes() == model


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
def test_backup_refuses_linked_original_before_promotion(tmp_path, monkeypatch, kind):
    loop, candidate = _loop(tmp_path)
    model = loop / "best_model.pt"
    other = tmp_path / "other.pt"
    model.rename(other)
    if kind == "symlink":
        model.symlink_to(other)
    else:
        model.hardlink_to(other)
    before = _hashes(loop)
    with pytest.raises((ValueError, OSError), match=model.name):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert model.samefile(other) and _hashes(loop) == before


def test_a_promotion_that_fails_partway_puts_the_old_files_back(tmp_path, monkeypatch):
    """A real append failure after checkpoint replacement restores the original bytes."""
    loop, candidate = _loop(tmp_path)
    # Rollback also rewrites the logs through the staging helper.
    unrelated = tmp_path / "other.tsv"
    unrelated.write_text("unrelated")
    old = loop / ".results.tsv.promote.tmp"
    old.symlink_to(unrelated)
    original_append = P._append

    def failed_append(path, columns, values, new_log=None):
        if path.name == "prize_readiness.tsv":
            raise OSError("simulated append failure")
        original_append(path, columns, values, new_log)

    monkeypatch.setattr(P, "_append", failed_append)
    before = _hashes(loop)
    with pytest.raises(OSError, match="simulated append failure"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert unrelated.read_text() == "unrelated"
    assert old.readlink() == unrelated
    assert _hashes(loop) == before


@pytest.mark.parametrize("name", ["config.json", "autoresearch_history.json"])
def test_a_failed_config_or_history_write_puts_the_old_files_back(
    tmp_path, monkeypatch, name
):
    """They are written after the checkpoint and the logs: a failure there left the new checkpoint beside the old
    config.json, which a restart would train from."""
    loop, candidate = _loop(tmp_path)
    original_replace, failed = P._replace, []

    def replace(path, write, **kwargs):
        if path.name == name and not failed:
            failed.append(path)
            raise OSError("simulated write failure")
        original_replace(path, write, **kwargs)

    monkeypatch.setattr(P, "_replace", replace)
    before, status = _hashes(loop), _git(loop, "status", "--porcelain", "--", *FILES)
    with pytest.raises(OSError, match="simulated write failure"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert failed and _hashes(loop) == before
    assert _git(loop, "status", "--porcelain", "--", *FILES) == status


@pytest.mark.parametrize("name", P.PROMOTION_FILES)
@pytest.mark.parametrize("late", [False, True])
def test_apply_preserves_staged_promotion_edits(tmp_path, monkeypatch, name, late):
    loop, candidate = _loop(tmp_path)
    before, head = _hashes(loop), _git(loop, "rev-parse", "HEAD")
    # The staged content exists only in the index, never in the working tree.
    other = tmp_path / "operator"
    other.write_bytes(b"operator's staged work")
    blob = _git(loop, "hash-object", "-w", str(other)).strip()
    replace = P._replace

    def stage():
        _git(loop, "update-index", "--cacheinfo", f"100644,{blob},{name}")

    def stage_after_last_write(path, write, **kwargs):
        replace(path, write, **kwargs)
        if path.name == "autoresearch_history.json" and "original" not in kwargs:
            stage()

    if late:
        monkeypatch.setattr(P, "_replace", stage_after_last_write)
    else:
        stage()
    with pytest.raises(SystemExit, match=f"staged.*{name}"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _git(loop, "rev-parse", f":{name}").strip() == blob
    assert _git(loop, "rev-parse", "HEAD") == head
    assert _hashes(loop) == before
    if not late:
        assert not (loop / "local_data/loop_promotions").exists()


@pytest.mark.parametrize("fail_on", [1, 2])
def test_failed_index_check_preserves_originals(tmp_path, monkeypatch, fail_on):
    loop, candidate = _loop(tmp_path)
    before = _hashes(loop)
    real = subprocess.run
    checks = 0

    def fail_diff(cmd, *args, **kwargs):
        nonlocal checks
        if cmd[:1] == ["git"] and cmd[3:4] == ["diff"]:
            checks += 1
            if checks == fail_on:
                return subprocess.CompletedProcess(cmd, 128)
        return real(cmd, *args, **kwargs)

    monkeypatch.setattr(P.subprocess, "run", fail_diff)
    with pytest.raises(SystemExit, match="cannot check.*index"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before
    if fail_on == 1:
        assert not (loop / "local_data/loop_promotions").exists()


@pytest.mark.parametrize("failure", ["add", "add_with_deletion", "commit"])
def test_failed_git_add_or_commit_preserves_operator_index(
    tmp_path, monkeypatch, failure
):
    loop, candidate = _loop(tmp_path)
    (loop / "unrelated.txt").write_text("other work")
    _git(loop, "add", "unrelated.txt")
    head = _git(loop, "rev-parse", "HEAD")
    real = subprocess.run

    def run(cmd, *args, **kwargs):
        step = "commit" if failure == "commit" else "add"
        if cmd[:1] == ["git"] and cmd[3:4] == [step]:
            if failure == "add_with_deletion":
                # Another Git process staged a deletion before our add failed.
                _git(loop, "update-index", "--force-remove", "config.json")
            return subprocess.CompletedProcess(cmd, 128)
        return real(cmd, *args, **kwargs)

    monkeypatch.setattr(P.subprocess, "run", run)
    with pytest.raises(SystemExit, match="not committed; the old files are in"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert (loop / "best_model.pt").read_bytes() == candidate.read_bytes()
    assert _git(loop, "rev-parse", "HEAD") == head
    expected = ["A\tunrelated.txt"]
    if failure == "add_with_deletion":
        expected.insert(0, "D\tconfig.json")
    assert _git(loop, "diff", "--cached", "--name-status").splitlines() == expected


# --- review of #1334: a boolean incumbent score is not a score of 0.0 ---
def test_a_candidate_cannot_beat_a_boolean_incumbent_score(tmp_path, monkeypatch):
    loop, candidate = _loop(tmp_path)
    config = json.loads((loop / "config.json").read_text())
    torch.save(_ckpt(config, False), loop / "best_model.pt")
    _git(loop, "commit", "-q", "-am", "an incumbent scored False")
    before = _hashes(loop)
    with pytest.raises(SystemExit, match="beats the incumbent"):
        _run(loop, candidate, "--apply", monkeypatch=monkeypatch)
    assert _hashes(loop) == before
