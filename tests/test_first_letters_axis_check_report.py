"""The finding-145 report states its record's numbers, and the record's verdicts follow the registered rule."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/eligible_band"))
import axis_check as C  # noqa: E402

RECORD = json.loads((ROOT / "reports/first_letters_axis_check.json").read_text())
REPORT = (ROOT / "reports/first_letters_axis_check.md").read_text()
FLAT = " ".join(REPORT.split())
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
SHA = {
    "PHerc0813": "b7e48eb036a61ba097b58808533d25c5fa279b5a2c24d8ec68c54169ee4008c2",
    "PHerc0826": "042a589a2d32dcce2c68211dc8cd9d305dee07669bffb134806b4153d6542679",
}
SCROLLS = RECORD["scrolls"]


def _num(x: float) -> str:
    return str(x).replace("-", "−")


def test_the_record_is_finding_145s_and_names_no_home_path():
    assert RECORD["finding"] == 145 and RECORD["registration_commit"] == "73c4bda3"
    assert (ROOT / RECORD["registration"]).exists()
    assert "/home/" not in json.dumps(RECORD)
    assert set(SCROLLS) == set(SHA)
    assert RECORD["estimates_sha256_now"] == SHA


def test_each_fit_ran_30000_steps_on_the_registered_estimate():
    for scroll, s in SCROLLS.items():
        assert s["axis_sha256"] == SHA[scroll]
        assert (
            s["fit_axis_sha256_logged"] == SHA[scroll]
            and s["fit_axis_matches_registered"]
        )
        assert s["fit_gate"]["exit"] == 0 and s["fit_gate"]["steps"] == 30000
        last = {}
        for step in s["steps"]:  # the last run of each step counts; every one exited 0
            last[step["step"]] = step["exit"]
        assert set(last) >= {"fit", "quality"} and set(last.values()) == {0}, scroll
        assert s["quality_refit_summary"]["windings_scored"] == len(s["windings"])


def test_the_verdicts_follow_the_registered_rule():
    verdicts = []
    for s in SCROLLS.values():
        v = C.scroll_verdict(s["windings"], 500.0)
        assert v == {
            "within_voxels": 500.0,
            "inner": s["inner"],
            "verdict": s["verdict"],
        }
        verdicts.append(s["verdict"])
    assert C.overall(verdicts) == RECORD["verdict"]
    assert RECORD["prediction_held"] == (
        RECORD["verdict"] == RECORD["prediction"] == "CHECK_FLAGS_BOTH"
    )


def test_the_described_bins_hold_every_winding_with_a_distance_once():
    for s in SCROLLS.values():
        for key, bins in (
            ("r_own", "described_bins_from_own_axis"),
            ("r_hand", "described_bins_from_hand_axis"),
        ):
            placed = sum(1 for r in s["windings"].values() if r[key] is not None)
            assert sum(b["windings"] for b in s[bins].values()) == placed
        assert s["described_bins_from_own_axis"]["0-500"] == s["inner"]


def test_the_rerun_replaced_a_fit_that_never_took_a_step():
    d = RECORD["deviation"]
    k = d["killed_attempt"]
    assert k["progress_lines_past_iteration_0"] == 0
    assert k["last_progress_line"].startswith("PROGRESS Creating optimizer")
    assert k["fit_axis_sha256_logged"] == SHA["PHerc0826"]
    assert d["killed_attempt_folder_files_outside_dataset"] == []
    assert d["memory_pressure_killed_attempt_setup"]["samples_above_50"] > 0
    assert d["memory_pressure_resumed_run"]["samples_above_50"] == 0


def test_the_report_states_the_verdicts_numbers_and_the_rerun():
    assert f"`{RECORD['verdict']}`" in FLAT
    for scroll, s in SCROLLS.items():
        assert f"`{s['verdict']}`" in FLAT, scroll
        inner = s["inner"]
        assert _num(inner["excess_median"]) in FLAT, scroll
        assert f"{inner['windings']} windings" in FLAT, scroll
    assert "73c4bda3" in FLAT and RECORD["registration"] in FLAT
    assert "systemd-oomd" in FLAT and "rerun" in FLAT
    assert "first_letters_axis_check.md" in STRATEGY and "finding 145" in STRATEGY
