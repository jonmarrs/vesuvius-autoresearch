"""The finding-152 pilot report states its record's numbers."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "reports/first_letters_0358_local_trace_pilot.json").read_text())  # fmt: skip
FLAT = " ".join((ROOT / "reports/first_letters_0358_local_trace_pilot.md").read_text().split())  # fmt: skip
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
STUDY = ROOT / "repro/first_letters/pherc0358_winner"
MARK = 2.5


def largest(rounds: dict, key: str = "area") -> list[float]:
    return [max(s[key] for s in v["surfaces"].values()) for k, v in rounds.items() if k.startswith("round_")]  # fmt: skip


def worst(pairs: dict) -> dict:
    return max(pairs.values(), key=lambda c: c["beyond_10"] if c["alongside"] >= 0.1 else 0)  # fmt: skip


def test_the_record_is_the_pilots_and_its_scripts_are_these():
    assert RECORD["finding"] == 152 and RECORD["registered_run"] is None
    assert "/home/" not in json.dumps(RECORD)
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((STUDY / name).read_bytes()).hexdigest() == digest, name


def test_the_run_was_not_made():
    runner = (STUDY / "run_local_trace.sh").read_text()
    assert "NOT REGISTERED AND NOT RUN" in runner and "The run was not made." in FLAT
    assert not list((ROOT / "docs/preregistration").glob("*0358_local_trace*"))


def test_the_last_design_misses_its_mark_by_either_area():
    last = RECORD["filtered_11_generations"]
    assert largest(last) == [1.18, 1.54, 1.79, 1.79]
    assert "grew 1.18, 1.54, 1.79, 1.79 over" in FLAT
    assert max(largest(last)) < MARK and max(largest(last, "tool_area")) < MARK
    assert largest(last, "tool_area")[-1] == 2.27 and "ends at 2.27" in FLAT
    pairs = [c for k, v in last.items() if k.startswith("round_") for c in v["pairs"].values()]  # fmt: skip
    assert pairs and not any(c["kind"] == "both" for c in pairs)
    assert largest(RECORD["filtered_20_generations"]) == [0.53]


def test_the_unfiltered_surfaces_jump_and_stricter_agreement_does_not_help():
    first = RECORD["unfiltered"]
    assert largest(first)[-1] == 4.24 and "| 4.24 |" in FLAT
    w = worst(first["round_3"]["pairs"])
    assert (w["within_2"], w["beyond_10"], w["kind"]) == (0.69, 0.28, "both")
    assert "coincides on 69% of its shared area" in FLAT and "apart on 28%" in FLAT
    for pairs in RECORD["stricter_agreement"].values():
        assert worst(pairs)["beyond_10"] == 0.28


def test_the_long_traces():
    long = RECORD["long_traces"]
    assert set(long["nodes"].values()) == {39204} and "39,204 nodes each" in FLAT
    assert round(100 * long["two_on_w029"]["within_2"]) == 18


def test_the_halves():
    f, u = (RECORD[k]["count"] for k in ("halves_filtered", "halves_unfiltered"))
    assert (f, u) == ({"one sheet": 17, "both": 0, "other": 14}, {"one sheet": 3, "both": 39, "other": 6})  # fmt: skip
    for row in ("| on one sheet all along | 17 | 3 |", "| **0** | **39** |", "| 14 | 6 |"):  # fmt: skip
        assert row in FLAT


def test_the_patch_counts():
    p = RECORD["patches_20_generations"]
    whole, cut = p["rings"]["19"], p["rings"]["10"]
    assert (p["patches"], whole["patches_in_a_conflict"], whole["kept"]) == (310, 303, 107)  # fmt: skip
    assert "Of 310, 303 are in" in FLAT and "keeps 107 of the 310" in FLAT
    assert (whole["conflict_share"], whole["area_kept_share"]) == (0.36, 0.35)
    assert (cut["conflict_share"], cut["area_kept_share"]) == (0.17, 0.77)
    assert "(17% of pairs, against 36%) and keep 77%" in FLAT


def test_the_crowding_table():
    for window, c in RECORD["crowding"].items():
        place = "pilot" if window == "w029:1300" else "letters"
        share = round(100 * c["share_with_a_gap_of_3_or_less"])
        assert f"| `{window}` ({place}) | {c['gap_p10_p25_p50_p75'][2]:.0f} | {share}% |" in FLAT  # fmt: skip


def test_the_known_answer():
    k = RECORD["known_answer"]
    assert (k["Z"], k["x5c_Z"], k["our_windings_Z"], k["halfway"]) == (0.9, 0.9502, 0.4639, 0.707)  # fmt: skip
    for n in ("scores 0.90 over", "scores 0.9502", "score 0.4639", "halfway is 0.707"):
        assert n in FLAT


def test_the_strategy_states_the_outcome():
    assert "first_letters_0358_local_trace_pilot.md), finding 152" in STRATEGY
    assert "1.79 million square voxels" in STRATEGY and "was not registered" in STRATEGY
