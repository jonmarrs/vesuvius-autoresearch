"""The finding-150 report states its record's numbers, and the record's verdicts follow the registered rules."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads(
    (ROOT / "reports/first_letters_0358_v3_vs_winners.json").read_text()
)
FLAT = " ".join(
    (ROOT / "reports/first_letters_0358_v3_vs_winners.md").read_text().split()
)
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
REGISTRATION = (ROOT / RECORD["registration"]).read_text()


def test_the_record_is_finding_150s_ran_the_registered_scripts_and_names_no_home_path():
    assert RECORD["finding"] == 150 and RECORD["registration_commit"] == "4ce55b07"
    assert "/home/" not in json.dumps(RECORD)
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        if not name.endswith("posthoc_v3_top.py"):
            assert digest in REGISTRATION, name
    assert (
        RECORD["place_matches_finding_149"]
        and RECORD["place"]["reproduction"]["passed"]
    )
    assert RECORD["run"]["exit"] == 0 and all(
        m["rc"] == 0 for m in RECORD["run"]["v3_maps"]
    )
    assert len(RECORD["run"]["v3_maps"]) == 18


def test_the_order_follows_the_registered_rule():
    order = RECORD["order"]
    r = order["r_with_studio"]
    expected = (
        "reverse" if abs(r["reverse"] - r["forward"]) < 0.02 else max(r, key=r.get)
    )
    assert (
        order["order"] == expected == "reverse"
        and sum(order["cells_by_winding"].values()) >= 1000
    )


def test_question_1_follows_the_registered_table():
    q1 = RECORD["question_1"]
    reg = q1["registered"]
    assert (
        q1["chart"]["passed"] and q1["same_cells_as_studio"] and q1["studio_reproduces"]
    )
    assert q1["cells"] == 135041 and reg["studio_r_same_cells"] == 0.5478
    controls = [
        reg["control_slid"]["largest_absolute"],
        reg["control_reversed_depth"],
        reg["control_other_order"],
    ]
    clear = all(reg["r"] >= 2 * abs(c) for c in controls)
    if clear and reg["r"] >= reg["studio_r_same_cells"] + 0.10:
        expected = "V3_CLOSER"
    elif reg["r"] <= reg["studio_r_same_cells"] - 0.10:
        expected = "V3_FARTHER"
    else:
        expected = "V3_LIKE_STUDIO" if clear else "V3_NOT_CLEAR"
    assert q1["verdict"] == expected == "V3_CLOSER"
    assert reg["difference"] == round(reg["r"] - reg["studio_r_same_cells"], 4)


def test_question_2_follows_the_registered_rule():
    q2 = RECORD["question_2"]
    assert [w["rank"] for w in q2["windows"]] == [19, 29, 32]
    count = sum(1 for w in q2["windows"] if w["v3"]["ratio"] >= 2.0)
    assert q2["v3_windows_at_or_above"] == count == 1
    assert q2["verdict"] == (
        "V3_PLACE_STANDS_OUT" if count >= 2 else "V3_PLACE_DOES_NOT_STAND_OUT"
    )
    for w in q2["windows"]:
        assert abs(w["v3"]["brightest_share_selected"] - 0.05) < 0.005


def num(x: float) -> str:
    """A number as the report prints it, with a true minus sign."""
    return str(x).replace("-", "\u2212")


def test_the_report_states_the_records_numbers():
    q1, q2 = RECORD["question_1"], RECORD["question_2"]
    reg, d = q1["registered"], q1["described"]
    assert (
        f"| **r, V3's carried map against the winners' map** | **{reg['r']}** |" in FLAT
    )
    assert f"| Studio on the same cells | {reg['studio_r_same_cells']} |" in FLAT
    assert f"| difference | +{reg['difference']} (line: +0.10) |" in FLAT
    assert (
        f"| control: the winners' reversed-depth map | {num(reg['control_reversed_depth'])} |"
        in FLAT
    )
    assert (
        f"| control: our other layer order | {num(reg['control_other_order'])} |"
        in FLAT
    )
    for row, cells in (("row2", "19,540"), ("row3", "12,705"), ("row4", "8,923")):
        v = d["by_sign_row"][row]
        assert f"{cells} cells | {v['v3']} | {v['studio']} |" in FLAT, row
    assert (
        f"all sign boxes, 41,168 cells | {d['sign_boxes']['v3']} | {d['sign_boxes']['studio']} |"
        in FLAT
    )
    for w in ("w053", "w054", "w055", "w052", "w056"):
        v = d["by_winding"][w]
        assert f"| {w}, {v['cells']:,} cells | {v['v3']} | {v['studio']} |" in FLAT, w
    for w in q2["windows"]:
        assert (
            f"| {w['rank']} | {w['winding']}, {w['x0']} | {w['v3']['place_share_of_surface']} |"
            in FLAT
        )
        assert f"| {w['v3']['ratio']} | {w['studio']['ratio']} |" in FLAT
    g = RECORD["glyph_described"]
    assert (
        g["v3"]["best_place_rank"] == 7
        and g["studio"]["best_place_rank"] == 5
        and "ranks 7th" in FLAT
    )
    for w in RECORD["posthoc"]["by_top"]["0.005"]:
        assert str(w["v3_ratio"]) in FLAT and str(w["studio_ratio"]) in FLAT
    assert (
        "`V3_CLOSER` and `V3_PLACE_DOES_NOT_STAND_OUT`" in FLAT
        and "commit `4ce55b07`" in FLAT
    )


def test_the_strategy_records_the_finding():
    assert (
        "[report](../reports/first_letters_0358_v3_vs_winners.md), finding 150"
        in STRATEGY
    )
    assert "r 0.72" in STRATEGY and "no band is re-read with V3" in STRATEGY
