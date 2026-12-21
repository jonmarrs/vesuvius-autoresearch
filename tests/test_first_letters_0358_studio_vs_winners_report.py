"""The finding-149 report states its record's numbers, and the record's verdicts follow the registered rules."""

import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads(
    (ROOT / "reports/first_letters_0358_studio_vs_winners.json").read_text()
)
REPORT = (ROOT / "reports/first_letters_0358_studio_vs_winners.md").read_text()
FLAT = " ".join(REPORT.split())
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
REGISTRATION = (ROOT / RECORD["registration"]).read_text()
PINNED = (  # the scripts the registration pinned by hash
    "repro/first_letters/pherc0358_winner/studio_vs_winners.py",
    "repro/first_letters/pherc0358_winner/winner_coverage.py",
    "repro/first_letters/pherc0358_winner/posthoc_rows.py",
    "repro/first_letters/pherc343/mesh_step/mesh_step_analysis.py",
    "repro/first_letters/pherc0211_control/band_triage.py",
    "repro/first_letters/pherc0211_control/studio_e2e.py",
    "repro/first_letters/pherc0211_control/compare_readers.py",
    "repro/first_letters/pherc0211_control/compare.py",
    "repro/first_letters/pherc0211_control/end_to_end.py",
    "repro/first_letters/triage/glyph.py",
)


def test_the_record_is_finding_149s_ran_the_registered_scripts_and_names_no_home_path():
    assert RECORD["finding"] == 149 and RECORD["registration_commit"] == "2c46827a"
    assert "/home/" not in json.dumps(RECORD)
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    for name in PINNED:
        assert RECORD["scripts_sha256"][name] in REGISTRATION, name
    inputs = RECORD["inputs"]
    for key in ("winners_maps_sha256", "studio_maps_set_sha256", "near_renders_set_sha256",
                "read_windings_set_sha256"):  # fmt: skip
        assert inputs[key] in REGISTRATION, key
    for key in ("glyph_sha256", "look_first_sha256", "orient_sha256"):
        assert inputs[key][:16] in REGISTRATION, key
    assert all(RECORD["reach_matches_run"].values()) and RECORD["deviations"] == []


def test_question_1_follows_the_registered_table():
    q1 = RECORD["question_1"]
    reg = q1["registered"]
    lines = RECORD["lines"]["q1"]
    assert (lines["agrees"], lines["partly"], lines["ratio"], lines["min_cells"]) == (
        0.30,
        0.15,
        2.0,
        1000,
    )
    slid = reg["control_slid"]
    assert slid["largest_absolute"] == max(
        abs(slid[k]) for k in ("down", "up", "right", "left")
    )
    clear = all(
        reg["r"] >= 2 * abs(c)
        for c in (slid["largest_absolute"], reg["control_reversed_depth"])
    )
    expected = (
        "STUDIO_AGREES" if clear and reg["r"] >= 0.30
        else "STUDIO_PARTLY" if clear and reg["r"] >= 0.15
        else "STUDIO_DISAGREES"
    )  # fmt: skip
    assert q1["chart"]["passed"] and q1["cells"] >= 1000
    assert q1["verdict"] == expected == "STUDIO_AGREES"
    assert RECORD["place"]["reproduction"]["passed"]


def test_question_2_follows_finding_138s_table():
    q2 = RECORD["question_2"]
    reg = q2["registered"]
    high = max(10, math.ceil(0.05 * reg["windows"]))
    assert reg["lines"] == {"first": 10, "high": high} and high == 45
    rank = reg["best_place_rank"]
    expected = (
        "TRIAGE_FINDS_THE_TEXT"
        if rank <= 10
        else "TRIAGE_RANKS_THE_TEXT_HIGH"
        if rank <= high
        else "TRIAGE_MISSES_THE_TEXT"
    )
    assert q2["verdict"] == expected == "TRIAGE_RANKS_THE_TEXT_HIGH"
    places = q2["described"]["place_windows"]
    assert len(places) == reg["place_windows"] == reg["place_windows_scored"] == 16
    assert min(p["rank"] for p in places) == rank == 19
    assert q2["described"]["look_first_order_is_the_glyph_order"] is True


def test_the_predictions_are_scored_as_stated():
    p = {x["n"]: x for x in RECORD["predictions"]}
    assert p[1]["held"] is False and p[1]["observed"] == RECORD["question_1"]["verdict"]
    assert p[2]["held"] is False and p[2]["observed"] == RECORD["question_2"]["verdict"]
    d = RECORD["question_1"]["described"]
    assert (
        p[3]["held"]
        is (d["sign_boxes"]["r"] >= d["outside_sign_boxes"]["r"] + 0.05)
        is True
    )


def test_the_report_states_the_records_numbers():
    q1, q2 = RECORD["question_1"], RECORD["question_2"]
    reg, d = q1["registered"], q1["described"]
    for number in (reg["r"], reg["control_slid"]["largest_absolute"], reg["control_reversed_depth"],
                   d["overlap"], d["r_with_background"], d["sign_boxes"]["r"], d["outside_sign_boxes"]["r"],
                   d["by_sign_row"]["row2"]["r"], d["by_sign_row"]["row3"]["r"], d["by_sign_row"]["row4"]["r"]):  # fmt: skip
        assert str(number) in FLAT, number
    assert f"{q1['cells']:,}" in FLAT
    assert (
        f"| **r, Studio's carried map against the winners' map** | **{reg['r']}** |"
        in FLAT
    )
    assert (
        f"| control: the winners' reversed-depth map (`cons_rv3tta_FORWARD`) against ours | {reg['control_reversed_depth']} |"
        in FLAT
    )
    for w, v in d["by_winding"].items():
        if v["r"] is not None:
            assert f"| {w} | {v['cells']:,} | {v['r']} |" in FLAT, w
    assert (
        f"rank {q2['registered']['best_place_rank']} of {q2['registered']['windows']}"
        in FLAT
    )
    assert f"{q2['described']['best_place_rank_by_rows']} of 886" in FLAT
    assert "`STUDIO_AGREES` and `TRIAGE_RANKS_THE_TEXT_HIGH`" in FLAT
    assert "commit `2c46827a`" in FLAT


def test_the_strategy_records_the_finding():
    assert (
        "[report](../reports/first_letters_0358_studio_vs_winners.md), finding 149"
        in STRATEGY
    )
    assert "19th of 886" in STRATEGY and "r 0.55" in STRATEGY


def test_the_report_states_the_post_hoc_look_page_numbers():
    look = RECORD["posthoc"]["look_page"]
    assert look["first_5pct"] == 45 and [w["rank"] for w in look["windows_shown"]] == [
        19,
        29,
        32,
    ]
    for w in look["windows_shown"]:
        assert abs(w["image_follows_studio_spearman"]) == 1.0
        row = (
            f"| {w['rank']} | {w['winding']}, {w['x0']} | {w['place_cells_in_window']:,} | "
            f"{w['place_share_of_surface']:.4f} | {w['place_share_of_brightest_5pct']:.4f} | "
            f"{w['text_line_angle_degrees']}° | {w['pixels_per_voxel_along_lines']:.2f} |"
        )
        assert row in FLAT, row
