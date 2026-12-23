"""The finding-153 report states its record's numbers, and the record is of the frozen trace and the registered scripts."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "reports/first_letters_0358_corrected_trace.json").read_text())  # fmt: skip
LOG = json.loads((ROOT / "reports/first_letters_0358_corrected_trace_A_log.json").read_text())  # fmt: skip
FLAT = " ".join((ROOT / "reports/first_letters_0358_corrected_trace.md").read_text().split())  # fmt: skip
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
REGISTRATION = (ROOT / RECORD["registration"]).read_text()
STUDY = ROOT / "repro/first_letters/pherc0358_winner"
OURS, TWIN, POST = RECORD["corrected"], RECORD["uncorrected_twin"], RECORD["posthoc"]
GRADES = POST["corrections_against_the_winners_surface"]
AFTER = {"section_numbers.py", "offset_map.py", "posthoc_corrected_trace.py"}


def num(x: float) -> str:
    return str(x).replace("-", "−")


def test_the_scripts_are_the_registered_ones_and_the_trace_is_the_frozen_one():
    assert RECORD["finding"] == 153 and "/home/" not in json.dumps(RECORD)
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((STUDY / name).read_bytes()).hexdigest() == digest, name
        assert (digest in REGISTRATION) == (name not in AFTER), name
    for digest in RECORD["trace_A"]["sha256"].values():
        assert digest in REGISTRATION
    assert LOG[-1]["step"] == "freeze" and LOG[-1]["sha256"] == RECORD["trace_A"]["sha256"]  # fmt: skip
    for commit in ("registration_commit", "freeze_commit"):
        assert f"`{RECORD[commit]}`" in FLAT


def test_the_verdict_follows_the_registered_rule():
    r = OURS["registered"]
    assert all(RECORD["checks"].values())
    assert RECORD["verdict"] == "TRACE_DOES_NOT_HELP" and r["gain"] <= 0.05
    assert r["Z"] >= 2 * max(abs(v) for v in r["controls"].values())
    assert f"**{r['Z']}**" in FLAT and f"| {TWIN['registered']['Z']} |" in FLAT
    for v in (r["our_windings_Z"], r["x5c_Z"], r["halfway"]):
        assert f"| {v} |" in FLAT
    b = r["gain_bootstrap_95"]
    assert f"is {num(r['gain'])} (95% interval {num(b['low'])} to {num(b['high'])})" in FLAT  # fmt: skip
    assert f"largest control is {max(abs(v) for v in r['controls'].values())}" in FLAT


def test_the_twin_table():
    a, b = OURS["reach"]["reached"], TWIN["reach"]["reached"]
    assert f"| {100 * a:.1f}% | {100 * b:.1f}% |" in FLAT
    assert f"| {OURS['r_where_it_reaches']} | {TWIN['r_where_it_reaches']} |" in FLAT
    s = POST["cells_both_reach"]
    assert f"the {s['cells']:,} cells both reach** | **{s['corrected']}** | **{s['twins']}** |" in FLAT  # fmt: skip
    assert s["twins"] > s["corrected"]
    x, y = OURS["reach"]["sheet"]["on_over_beside"], TWIN["reach"]["sheet"]["on_over_beside"]  # fmt: skip
    assert f"it did, {100 * x:.0f}% against {100 * y:.0f}%" in FLAT


def test_the_grades():
    rows = {"s002": "2", "s004": "3", "s007": "5", "s010": "6, second pass", "s012": "7, first pass", "s016": "8, last pass"}  # fmt: skip
    for surface, name in rows.items():
        g = GRADES[surface]
        assert f"| {name} | {g['closer']} | {g['same']} | {g['further']} | {g['median_before']} → {g['median_after']} |" in FLAT  # fmt: skip
    total = {k: sum(g[k] for g in GRADES.values()) for k in ("closer", "same", "further")}  # fmt: skip
    other = {k: sum(g[k] for s, g in GRADES.items() if s not in rows) for k in total}
    assert f"| the other three passes | {other['closer']} | {other['same']} | {other['further']} |" in FLAT  # fmt: skip
    assert f"| **{total['closer']}** | **{total['same']}** | **{total['further']}** |" in FLAT  # fmt: skip
    graded = sum(g["graded"] for g in GRADES.values())
    assert f"{graded} of {RECORD['trace_A']['places']} places" in FLAT


def test_the_left_edge_was_right_and_the_crease_wrong():
    left = [p for s in ("s007", "s010", "s012") for p in GRADES[s]["each"] if p["at"][1] <= 20]  # fmt: skip
    assert len(left) == 17 and all(p["grade"] == "closer" for p in left)
    assert "all 17 graded places along the left edge" in FLAT
    crease = GRADES["s002"]["each"][1:6] + GRADES["s004"]["each"][:4]
    assert len(crease) == 9 and all(p["grade"] == "further" for p in crease)
    assert max(p["before"] for p in crease) < 7
    assert (round(min(p["after"] for p in crease)), round(max(p["after"] for p in crease))) == (10, 21)  # fmt: skip


def test_where_the_zone_lies():
    z = POST["zone_about_the_trace"]
    away, kept = z["not_beside_the_trace"], z["beside_the_kept_part"]
    assert f"**{100 * away['share']:.0f}% of the zone does not lie beside" in FLAT
    assert f"{100 * away['of_it_nearest_the_left_edge']:.0f}% of that is nearest" in FLAT  # fmt: skip
    assert f"{100 * kept['within_4']:.0f}% within 4 voxels, median {kept['median_offset']}" in FLAT  # fmt: skip


def test_what_it_took():
    t = RECORD["trace_A"]
    assert f"{t['rounds']} rounds, {t['passes']} passes, {t['places']} places, {t['points']} points and {t['looks']} looks" in FLAT  # fmt: skip
    minutes = (datetime.fromisoformat(t["frozen"]) - datetime.fromisoformat(t["began"])).total_seconds() / 60  # fmt: skip
    assert round(minutes) == 62 and "1 hour 2 minutes" in FLAT
    assert f"Of {t['nodes']:,} nodes grown, {t['kept']:,} were kept" in FLAT


def test_the_strategy_states_the_outcome():
    assert "first_letters_0358_corrected_trace.md), finding 153" in STRATEGY
    assert "TRACE_DOES_NOT_HELP" in STRATEGY and "0.8012" in STRATEGY
