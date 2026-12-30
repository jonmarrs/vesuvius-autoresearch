"""The replicate rule in the live loop (scripts/training/replicate_rule.py, run_autoresearch_loop.py)."""

import ast
import hashlib
import json
import subprocess
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

from scripts.training import replicate_rule as RL
from scripts.training.config import ExperimentConfig
from scripts.training.promotion import (
    validation_inputs_fingerprint,
    validation_protocol,
)

ROOT = Path(__file__).resolve().parents[1]
INC = 0.265762


def _record(
    start, tweak, f1, auc, epoch="e1", inc=INC, status="REVERTED", budget=900, **result
):
    return {
        "started": start, "tweak": tweak, "commit": epoch, "code_changes": [], "status": status, "budget_s": budget,
        "code_sha256": "c" * 64,
        "baseline_config": {"lr": 0.001, "time_budget": budget},
        "baseline_config_sha256": hashlib.sha256(json.dumps({"lr": 0.001, "time_budget": budget}, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "config": {"lr": 0.001, "time_budget": budget},
        "incumbent_sha256": "a" * 64,
        "result": {"val_f1": f1, "roc_auc": auc, "incumbent_val_f1": inc, "promotion_blocked": None,
                   "val_protocol": validation_protocol(),
                   "validation_diag": {"complete": True, "protocol": validation_protocol(),
                                       "inputs_sha256": "shared-inputs", "requested_patches": 400,
                                       "scored_patches": 400, "batch_errors": 0}, **result},
    }  # fmt: skip


def test_replaying_the_window_fires_where_the_registered_test_did():
    """The confirmation's window (audited rows, #254), one cycle at a time as the loop would see it."""
    window = json.loads(
        (ROOT / "reports/loop_tweak_confirmation_corrected_2026-10-27.json").read_text()
    )
    registered = json.loads(
        (
            ROOT / "reports/loop_replicate_rule_window_corrected_2026-10-27.json"
        ).read_text()
    )
    rows = sorted(window["rows"], key=lambda r: r["start"])
    records = [
        _record(r["start"], r["tweak"], r["val_f1"], r["roc_auc"], epoch=r["epoch"])
        for r in rows
    ]
    fired = [
        j for j in range(len(records)) if RL.decide(records[:j], records[j])["fires"]
    ]
    first = registered["first_promotion"]
    assert (
        records[fired[0]]["started"] == first["start"]
        and records[fired[0]]["tweak"] == first["tweak"]
    )
    got = RL.decide(records[: fired[0]], records[fired[0]])
    # The registered test scored it without the SD floor (2026-10-31 amendment), which lowers it from 7.17 to 4.82.
    floor = json.loads((ROOT / "reports/loop_replicate_rule_sd_floor_2026-10-31.json").read_text())  # fmt: skip
    assert (
        got["unfloored_score"] == first["score"]
        and got["score"] == floor["windows"]["confirmation"]["floored"]["first_promotion"]["score"]
        and got["sd_floor"] is True
        and got["tweak_cycles"] == first["tweak_cycles_so_far"]
    )  # fmt: skip
    assert {records[j]["tweak"] for j in fired} == {"aug_mode_batchgeneratorsv2"}


def test_replaying_the_cycles_lr_1e_05_was_promoted_on_promotes_nothing():
    """The 161 cycles the live rule read when it promoted lr 1e-5 on 2026-10-29 at t 5.57 on +0.0002 val_f1."""
    floor = json.loads((ROOT / "reports/loop_replicate_rule_sd_floor_2026-10-31.json").read_text())  # fmt: skip
    rows = floor["rows"]["lr_1e-05_promotion"]
    records = [
        _record(r["start"], r["tweak"], r["val_f1"], r["roc_auc"], epoch=r["epoch"])
        for r in rows
    ]
    decisions = [RL.decide(records[:j], records[j]) for j in range(len(records))]
    assert not any(d["fires"] for d in decisions)
    last = decisions[-1]
    assert last["tweak"] == "lr_1e-05" and last["unfloored_score"] == 5.5696
    assert last["score"] < 1 and last["tweak_cycles"] == 6


def test_only_scored_cycles_against_the_same_incumbent_at_the_same_budget_are_read():
    keep = [
        _record(f"2026-11-01T{h:02d}:00:00", f"t{h % 3}", 0.27, 0.58) for h in range(6)
    ]
    drop = [
        _record(
            "2026-11-01T07:00:00", "t0", 0.27, 0.58, inc=0.2710
        ),  # another incumbent
        _record("2026-11-01T08:00:00", "t0", 0.27, 0.58, budget=3600),
        _record("2026-11-01T09:00:00", "t0", 0.27, 0.58, status="CRASHED"),
        _record(
            "2026-11-01T10:00:00", "t0", 0.27, 0.58, promotion_blocked="inputs differ"
        ),
        {**_record("2026-11-01T11:00:00", "t0", 0.27, 0.58), "result": None},
        _record("2026-11-01T11:30:00", "t0", True, 0.58),  # a bool score is not scored
    ]
    current = _record("2026-11-01T12:00:00", "t1", 0.27, 0.58)
    rows = RL.rows([*keep, *drop], current)
    assert [r["start"] for r in rows] == [r["started"] for r in [*keep, current]]
    assert len({r["epoch"] for r in rows}) == 1


@pytest.mark.parametrize(
    "change", ["checkpoint", "inputs", "protocol", "incomplete", "missing identity"]
)
def test_matching_f1_does_not_make_other_validation_or_checkpoint_records_comparable(
    change,
):
    prior = _record("2026-11-01T07:00:00", "t0", 0.27, 0.58)
    current = _record("2026-11-01T08:00:00", "t1", 0.27, 0.58)
    if change == "checkpoint":
        prior["incumbent_sha256"] = "b" * 64
    elif change == "missing identity":
        del prior["incumbent_sha256"]
    elif change == "inputs":
        prior["result"]["validation_diag"]["inputs_sha256"] = "another-input"
    elif change == "protocol":
        prior["result"]["val_protocol"] = "another protocol"
        prior["result"]["validation_diag"]["protocol"] = "another protocol"
    else:
        prior["result"]["validation_diag"]["complete"] = False
    assert RL.rows([prior], current) == RL.rows([], current)


def test_dirty_code_versions_with_the_same_git_status_have_different_epochs():
    first = _record("one", "lr_0.002", 0.27, 0.58)
    second = _record("two", "lr_0.002", 0.27, 0.58)
    first["code_changes"] = second["code_changes"] = [" M scripts/training/train.py"]
    second["code_sha256"] = "d" * 64
    assert RL.epoch(first) != RL.epoch(second)


def test_a_changed_baseline_is_not_pooled_under_the_same_checkpoint():
    first = _record("one", "lr_0.002", 0.27, 0.58)
    current = _record("two", "control_unchanged", 0.27, 0.58)
    first["baseline_config"]["lr"] = 0.0001
    first["baseline_config_sha256"] = hashlib.sha256(json.dumps(first["baseline_config"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()  # fmt: skip
    assert RL.rows([first], current) == RL.rows([], current)


@pytest.mark.parametrize("missing", ["commit", "code_changes", "code_sha256", "baseline_config", "baseline_config_sha256", "config"])  # fmt: skip
def test_unidentified_code_or_configs_cannot_support_the_rule(missing):
    old = _record("one", "lr_0.002", 0.27, 0.58)
    current = _record("two", "control_unchanged", 0.27, 0.58)
    del old[missing]
    assert RL.rows([old], current) == RL.rows([], current)


def test_a_baseline_snapshot_must_match_its_recorded_hash():
    old = _record("one", "lr_0.002", 0.27, 0.58)
    current = _record("two", "control_unchanged", 0.27, 0.58)
    old["baseline_config"]["lr"] = 0.002
    assert RL.rows([old], current) == RL.rows([], current)


@pytest.mark.parametrize("contents", ['{"partial":', "null\n"])
def test_a_corrupt_cycle_journal_is_refused_instead_of_selectively_dropping_observations(
    tmp_path, contents
):
    import run_autoresearch_loop as loop

    journal = tmp_path / "cycles.jsonl"
    journal.write_text(
        json.dumps(_record("2026-11-01T07:00:00", "t0", 0.27, 0.58)) + "\n" + contents
    )
    with pytest.raises(ValueError, match="cycle journal"):
        loop.read_cycle_records(journal)


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"promotion_blocked": "the inputs differ"}, "blocked"),
        ({"validation_diag": {"complete": False}}, "incomplete"),
        ({"submittable": False}, "prize gates"),
        ({"ap_prevalence_lift": 1.02}, "AP lift"),
        ({"val_f1": INC}, "does not beat"),
        ({"val_f1": True}, "does not beat"),  # a bool is not a score of 1.0
        ({"incumbent_val_f1": False}, "does not beat"),  # nor is False a score of 0.0
    ],
)
def test_a_firing_promotes_only_a_candidate_that_passes_every_other_gate(
    change, reason
):
    ok = {"val_f1": 0.2712, "incumbent_val_f1": INC, "ap_prevalence_lift": 1.24, "submittable": True,
          "promotion_blocked": None, "validation_diag": {"complete": True}}  # fmt: skip
    assert RL.eligible(ok, enforce_prize_gates=True) is None
    assert reason in RL.eligible({**ok, **change}, enforce_prize_gates=True)
    if "submittable" in change:
        assert RL.eligible({**ok, **change}, enforce_prize_gates=False) is None


def test_the_gate_constant_is_train_pys():
    tree = ast.parse((ROOT / "scripts/training/train.py").read_text())
    margin = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and getattr(n.targets[0], "id", None) == "LIFT_MARGIN"
    )
    assert margin == RL.LIFT_MARGIN


# One cycle of the real loop, with training replaced by what train.py writes.

PRIOR = 5  # earlier cycles of the tweak the loop runs; the cycle run is its 6th


def _history(tweak_f1, other_f1, inc=INC, tweak="lr_0.002"):
    out, t = [], 0
    for k in range(30):
        tw = (
            tweak
            if k % 6 == 0 and sum(r["tweak"] == tweak for r in out) < PRIOR
            else f"other_{k % 4}"
        )
        f1 = (
            tweak_f1 + 0.0004 * (k % 3)
            if tw == tweak
            else other_f1 + 0.0004 * (k % 5 - 2)
        )
        auc = 0.590 + 0.001 * (k % 3) if tw == tweak else 0.578 + 0.001 * (k % 5 - 2)
        out.append(
            _record(
                f"2026-11-01T{t // 60:02d}:{t % 60:02d}:00",
                tw,
                f1,
                auc,
                epoch="fixture-commit",
                inc=inc,
            )
        )
        t += 17
    return out


def test_prior_replicates_cannot_promote_after_a_baseline_edit():
    history = _history(0.2714, 0.2672)
    current = _record("last", "lr_0.002", 0.2716, 0.5905, epoch="fixture-commit")
    assert RL.decide(history, current)["fires"]
    current["baseline_config"]["lr"] = 0.0001
    current["baseline_config_sha256"] = hashlib.sha256(json.dumps(current["baseline_config"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()  # fmt: skip
    decision = RL.decide(history, current)
    assert not decision["fires"] and decision["cycles"] == decision["tweak_cycles"] == 1


def _cycle(
    tmp_path,
    monkeypatch,
    history,
    f1=0.2716,
    inc=INC,
    rule_on=True,
    broken=False,
    bad_candidate=False,
    invalid_header=None,
    templates=({"family": "lr", "attr": "lr", "vals": [0.002]},),
):
    import run_autoresearch_loop as loop

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(loop, "__file__", str(tmp_path / "run_autoresearch_loop.py"))
    monkeypatch.setattr(loop.signal, "signal", lambda *args: None)
    monkeypatch.setattr(loop.time, "sleep", lambda *args: None)
    hours = iter([12, 12, 20])  # one day cycle, then end the shift
    monkeypatch.setattr(
        loop.time, "localtime", lambda: SimpleNamespace(tm_hour=next(hours))
    )
    monkeypatch.setattr(loop, "tweak_templates", list(templates))
    monkeypatch.setattr(loop, "REPLICATE_RULE", rule_on)
    monkeypatch.setattr(loop, "code_state", lambda: ("fixture-commit", []))
    monkeypatch.setattr(loop, "code_fingerprint", lambda *a: "c" * 64)
    if broken:
        monkeypatch.setattr(RL, "decide", lambda records, current: 1 / 0)
    base = ExperimentConfig()
    base.save(tmp_path / "config.json")
    protocol = validation_protocol(base.depth_band)
    inputs = validation_inputs_fingerprint(base.val_uri, base.depth_band)
    weights = {"w": torch.zeros(2, 3)}
    common: dict = {"val_protocol": protocol, "val_bpb": 0.36, "avg_skel_dist": 28.9, "avg_centerline_dice": 0.22,
              "avg_cc_diff": 1.392, "submittable": True, "window_ok": True, "window_mm": 0.512,
              "villa_metrics_ok": True, "roc_auc": 0.5905, "ap_prevalence_lift": 1.24,
              "validation_diag": {"complete": True, "inputs_sha256": inputs,
                                  "protocol": protocol, "requested_patches": 400,
                                  "scored_patches": 400, "batch_errors": 0}}  # fmt: skip
    torch.save({"model_state_dict": weights, "val_f1": inc, **common, "config": asdict(base)}, tmp_path / "best_model.pt")  # fmt: skip
    digest = hashlib.sha256((tmp_path / "best_model.pt").read_bytes()).hexdigest()
    for record in history:
        record["baseline_config"] = asdict(base)
        record["baseline_config"]["time_budget"] = 900
        record["baseline_config_sha256"] = loop.configuration_fingerprint(
            record["baseline_config"]
        )
        record["incumbent_sha256"] = digest
        record["result"]["val_protocol"] = protocol
        record["result"]["validation_diag"] = dict(common["validation_diag"])
    (tmp_path / "cycles.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in history)
    )
    if invalid_header:
        (tmp_path / invalid_header).write_text("invalid header\n")
    commits = []

    class FakeSupervisor:
        def run(self, command, **kwargs):
            if "--smoke" in command:
                return subprocess.CompletedProcess(command, 0)
            cfg = json.loads((tmp_path / "config_temp.json").read_text())
            saved = {"model_state_dict": weights, "val_f1": f1, **common, "config": cfg}
            if bad_candidate:
                saved["ap_prevalence_lift"] = 0.0
            torch.save(saved, tmp_path / "last_model.pt")
            row = ["2026-11-01 09:00:00", "0.360000", "28.900000", "0.220000", "1.392", "1.072", "0.3000",
                   "0.500000", "0.75", "10.227", "9087.7", json.dumps(cfg)]  # fmt: skip
            with open(tmp_path / "history.tsv", "a") as h:
                if h.tell() == 0:
                    h.write("\t".join(RL.HISTORY_COLUMNS) + "\n")
                h.write("\t".join(row) + "\n")
            result = {"is_success": False, "val_f1": f1, "roc_auc": 0.5905, "incumbent_val_f1": inc,
                      "ap_prevalence_lift": 1.24, "submittable": True, "promotion_blocked": None,
                      "val_protocol": protocol, "validation_diag": dict(common["validation_diag"])}  # fmt: skip
            cycle_id = command[command.index("--cycle_id") + 1]
            (tmp_path / "run_result.json").write_text(
                json.dumps({**result, "cycle_id": cycle_id})
            )
            return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(loop, "supervisor", FakeSupervisor())

    def commit(message):
        commits.append(message)
        return True

    monkeypatch.setattr(loop, "commit_promotion", commit)
    loop.main()
    record = json.loads((tmp_path / loop.CYCLES_FILE).read_text().splitlines()[-1])
    log = next((tmp_path / "sprint_logs").glob("*.md")).read_text()
    return record, log, commits


def test_the_loop_promotes_a_tweaks_cycle_when_the_rule_fires(tmp_path, monkeypatch):
    record, log, commits = _cycle(tmp_path, monkeypatch, _history(0.2714, 0.2672))
    assert record["status"] == "SUCCESS" and record["replicate_rule"]["fires"]
    assert record["replicate_rule"]["tweak_cycles"] == PRIOR + 1
    assert (tmp_path / "best_model.pt").read_bytes() == (
        tmp_path / "last_model.pt"
    ).read_bytes()
    assert ExperimentConfig.load(tmp_path / "config.json").lr == 0.002
    (message,) = commits
    assert "replicate rule" in message and "lr_0.002" in message
    assert "## Cycle 1: lr_0.002 (SUCCESS)" in log and "replicate rule" in log
    assert len((tmp_path / "results.tsv").read_text().splitlines()) == 2
    assert next((tmp_path / "local_data/loop_promotions").iterdir()).is_dir()


def test_the_rule_never_promotes_the_no_change_control(tmp_path, monkeypatch):
    """The control (#259) changes no setting, so the rule's evidence, that a change replicates, says nothing for it:
    its firing would promote one cycle's retrain of config.json without train.py's margin."""
    import run_autoresearch_loop as loop

    (control,) = [t for t in loop.tweak_templates if t.get("control")]
    lr = {"family": "lr", "attr": "lr", "vals": [0.002]}
    # the control alone is no sprint; the sampler draws it
    monkeypatch.setattr(loop.random, "choices", lambda *a, **k: [control])
    history = _history(0.2714, 0.2672, tweak=loop.CONTROL_TWEAK)
    record, log, commits = _cycle(
        tmp_path, monkeypatch, history, templates=(lr, control)
    )
    assert record["tweak"] == loop.CONTROL_TWEAK and record["replicate_rule"]["fires"]
    assert (
        record["replicate_rule"]["refused"]
        == "the no-change control changes no setting"
    )
    assert record["status"] == "REVERTED" and not commits
    assert torch.load(tmp_path / "best_model.pt", weights_only=False)["val_f1"] == INC
    assert json.loads((tmp_path / loop.HISTORY_FILE).read_text())["control"] == 1.0


def test_a_tweak_no_better_than_the_others_is_not_promoted(tmp_path, monkeypatch):
    record, log, commits = _cycle(
        tmp_path, monkeypatch, _history(0.2672, 0.2672), f1=0.2675
    )
    assert (
        record["status"] == "REVERTED"
        and not record["replicate_rule"]["fires"]
        and not commits
    )
    assert ExperimentConfig.load(tmp_path / "config.json").lr != 0.002


def test_the_checkpoint_must_match_the_result_that_made_the_rule_fire(
    tmp_path, monkeypatch
):
    record, log, commits = _cycle(
        tmp_path, monkeypatch, _history(0.2714, 0.2672), bad_candidate=True
    )
    assert record["status"] == "REVERTED" and not commits
    assert "candidate" in record["replicate_rule"]["error"]
    assert torch.load(tmp_path / "best_model.pt", weights_only=False)["val_f1"] == INC


@pytest.mark.parametrize("header", ["results.tsv", "prize_readiness.tsv"])
def test_log_header_refusals_do_not_exit_the_loop(tmp_path, monkeypatch, header):
    record, log, commits = _cycle(
        tmp_path, monkeypatch, _history(0.2714, 0.2672), invalid_header=header
    )
    assert record["status"] == "REVERTED" and not commits
    assert "header" in record["replicate_rule"]["error"]
    assert torch.load(tmp_path / "best_model.pt", weights_only=False)["val_f1"] == INC
    assert (tmp_path / header).read_text() == "invalid header\n"


def test_the_live_rule_installs_the_bytes_checked_before_the_path_changes(
    tmp_path, monkeypatch
):
    from scripts import promote_loop_candidate as P

    original_history = P.history_row
    checked = {}

    def replaced_after_checks(repo, candidate):
        row = original_history(repo, candidate)
        path = repo / "last_model.pt"
        checked["raw"] = path.read_bytes()
        path.write_bytes(b"changed after checks")
        return row

    monkeypatch.setattr(P, "history_row", replaced_after_checks)
    record, log, commits = _cycle(tmp_path, monkeypatch, _history(0.2714, 0.2672))
    assert record["status"] == "SUCCESS" and commits
    assert (tmp_path / "best_model.pt").read_bytes() == checked["raw"]
    kept = Path(record["replicate_rule"]["kept"])
    assert (
        record["incumbent_sha256"]
        == hashlib.sha256((kept / "best_model.pt").read_bytes()).hexdigest()
    )


def test_a_failed_live_append_restores_the_model_and_removes_new_logs(
    tmp_path, monkeypatch
):
    from scripts import promote_loop_candidate as P

    original_append = P._append

    def failed_append(path, columns, values, new_log=None):
        if path.name == "prize_readiness.tsv":
            raise OSError("simulated live append failure")
        original_append(path, columns, values, new_log)

    monkeypatch.setattr(P, "_append", failed_append)
    record, log, commits = _cycle(tmp_path, monkeypatch, _history(0.2714, 0.2672))
    assert record["status"] == "REVERTED" and not commits
    assert "simulated live append failure" in record["replicate_rule"]["error"]
    assert torch.load(tmp_path / "best_model.pt", weights_only=False)["val_f1"] == INC
    assert not (tmp_path / "results.tsv").exists()
    assert not (tmp_path / "prize_readiness.tsv").exists()


def test_a_firing_whose_candidate_does_not_beat_the_incumbent_is_not_promoted(
    tmp_path, monkeypatch
):
    """The rule compares the tweak with the other tweaks; the incumbent here scored above all of them."""
    record, log, commits = _cycle(
        tmp_path, monkeypatch, _history(0.2714, 0.2672, inc=0.2750), inc=0.2750
    )
    assert record["replicate_rule"]["fires"]
    assert record["status"] == "REVERTED" and not commits
    assert "does not beat" in record["replicate_rule"]["refused"]


def test_the_rule_can_be_turned_off_and_never_stops_the_loop(
    tmp_path, monkeypatch, capsys
):
    (tmp_path / "off").mkdir()
    record, log, commits = _cycle(
        tmp_path / "off", monkeypatch, _history(0.2714, 0.2672), rule_on=False
    )
    assert (
        record["status"] == "REVERTED"
        and record.get("replicate_rule") is None
        and not commits
    )
    (tmp_path / "broken").mkdir()
    record, log, commits = _cycle(
        tmp_path / "broken", monkeypatch, _history(0.2714, 0.2672), broken=True
    )
    assert (
        record["status"] == "REVERTED"
        and "ZeroDivisionError" in record["replicate_rule"]["error"]
    )
    assert "the replicate rule failed" in capsys.readouterr().out
