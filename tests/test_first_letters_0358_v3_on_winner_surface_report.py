"""The finding-151 report states its record's numbers, and the record's verdict follows the registered rules."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads(
    (ROOT / "reports/first_letters_0358_v3_on_winner_surface.json").read_text()
)
FLAT = " ".join(
    (ROOT / "reports/first_letters_0358_v3_on_winner_surface.md").read_text().split()
)
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
REGISTRATION = (ROOT / RECORD["registration"]).read_text()
REG, DESCRIBED, POST = RECORD["registered"], RECORD["described"], RECORD["posthoc"]
X5C = "x5c_at_the_transfers_offsets"


def num(x: float) -> str:
    """A number as the report prints it, with a true minus sign."""
    return str(x).replace("-", "−")


def test_the_record_is_finding_151s_and_ran_the_registered_scripts():
    assert RECORD["finding"] == 151 and RECORD["registration_commit"] == "7db336a3"
    assert "/home/" not in json.dumps(RECORD)
    assert len(RECORD["scripts_sha256"]) == 17
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        assert digest in REGISTRATION, name
    for name, digest in POST["scripts_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        assert digest not in REGISTRATION
    run = RECORD["run"]
    assert run["exit"] == run["render_exit"] == run["v3_exit"] == 0
    assert [m["depth"] for m in run["v3_maps"]] == list(range(-4, 4))
    f150 = json.loads(
        (ROOT / "reports/first_letters_0358_v3_vs_winners.json").read_text()
    )
    assert (
        RECORD["inputs_sha256"]["v3_maps_of_our_surface"]
        == f150["inputs_sha256"]["v3_maps"]
    )


def test_the_before_numbers_are_the_registrations():
    before = RECORD["before"]
    for depth, r in before["their_maps_against_their_mean"][
        "single_pass_by_depth"
    ].items():
        assert str(r) in REGISTRATION, depth
    for k in ("their_mean_read_at_the_transfers_offsets", "single_passes_at_our_depth_and_offsets",
              "turned_90_single_pass"):  # fmt: skip
        assert str(before["their_maps_against_their_mean"][k]) in REGISTRATION, k
    assert (
        before["render_flip"]["flip"] is False and f"{before['cells']:,}" in REGISTRATION
    )  # fmt: skip


def test_the_verdict_follows_the_registered_table():
    controls = [REG["control_slid"]["largest_absolute"], REG["control_reversed_depth"], REG["control_other_order"]]  # fmt: skip
    assert all(REG["r"] >= 2 * abs(c) for c in controls)
    assert REG["difference"] == round(REG["r"] - REG["our_surface_r_same_cells"], 4)
    assert REG["difference"] >= 0.10 and REG["difference_bootstrap_95"]["low"] > 0
    assert all(RECORD["checks"].values()) and len(RECORD["checks"]) == 7
    assert RECORD["cells"] >= 0.99 * RECORD["cells_of_finding_150"]
    assert RECORD["verdict"] == "OUR_SURFACE_COSTS"


def test_the_report_states_the_registered_numbers():
    boot = REG["difference_bootstrap_95"]
    for text in (
        f"| **r, V3 on X5c through our renderer, against the winners' map** | **{REG['r']}** |",
        f"| V3 on our surface, same cells | {REG['our_surface_r_same_cells']} |",
        f"| **difference** | **+{REG['difference']}** (line: +0.10) |",
        f"| its 95% interval over {boot['blocks']} blocks | {boot['low']} to {boot['high']} |",
        f"largest absolute of four | {REG['control_slid']['largest_absolute']} |",
        f"| control: the winners' reversed-depth map | {num(REG['control_reversed_depth'])} |",
        f"| control: our other layer order | {num(REG['control_other_order'])} |",
        f"{RECORD['cells']:,} of those cells kept",
        "**Verdict: `OUR_SURFACE_COSTS`,**",
        "commit `7db336a3`",
    ):
        assert text in FLAT, text


def test_the_report_states_the_described_numbers():
    angle, distance = (DESCRIBED[k] for k in ("by_angle_between_the_surfaces_deg", "by_distance_along_the_normal"))  # fmt: skip
    rows = {
        "sign boxes, row 2 (the line they read)": DESCRIBED["by_sign_row"]["row2"],
        "sign boxes, row 3": DESCRIBED["by_sign_row"]["row3"],
        "sign boxes, row 4": DESCRIBED["by_sign_row"]["row4"],
        "all sign boxes": DESCRIBED["sign_boxes"],
        "outside the sign boxes": DESCRIBED["outside_sign_boxes"],
        "our surface 0 to 5° from X5c": angle["0_to_5"],
        "5 to 10°": angle["5_to_10"],
        "10 to 20°": angle["10_to_20"],
        "20° and more": angle["20_to_91"],
        "our surface 0 to 1 voxel from X5c along the normal": distance["0_to_1"],
        "1 to 2 voxels": distance["1_to_2"],
        "2 to 3 voxels": distance["2_to_3"],
        "3 voxels and more": distance["3_to_5"],
    }
    for label, v in rows.items():
        row = f"| {label}, {v['cells']:,} cells | {v['our_surface']} | {v[X5C]} |"
        assert row in FLAT, row
    at_depth = DESCRIBED["all_cells"]["x5c_at_our_depth_and_offsets"]
    assert f"gives {at_depth}, a fall of {round(REG['r'] - at_depth, 4)}" in FLAT
    assert f"at {DESCRIBED['x5c_direct_against_their_single_pass']}. Their own single pass agrees with their mean at {DESCRIBED['their_single_pass_against_their_mean']}" in FLAT  # fmt: skip
    assert f"eight depths gives {DESCRIBED['all_cells']['x5c_mean_of_eight_depths_direct']}" in FLAT  # fmt: skip
    whole = DESCRIBED["x5c_direct_over_the_whole_zone"]
    assert f"{whole['cells']:,} cells, it is {whole['r']}" in FLAT


def test_the_report_states_the_post_hoc_numbers_and_the_mirrored_pages():
    pages = POST["x5c_laid_out_as_ours"]
    near, far = pages["mean_layout"], pages["most_turned_winding"]
    lay = POST["layout_of_our_render_against_x5cs_chart"]
    assert lay["mirrored"] and all(w["mirrored_share"] > 0.95 for w in lay["by_winding"].values())  # fmt: skip
    turns = [180 - abs(w["columns_turned_deg"]) for w in lay["by_winding"].values()]
    assert (round(min(turns)), round(max(turns))) == (2, 23)
    assert "turned by a further 2° to 23°" in FLAT
    key = "x5c_laid_out_as_ours"
    for label, got in (("turned 3° (the mean layout of our cells)", near),
                       ("turned 23° (the most turned winding)", far)):  # fmt: skip
        r = got["against_the_winners_map"]
        assert f"| X5c mirrored, {label} | {r[key]} |" in FLAT
        assert r["x5c"] == REG["r"] and r["our_surface"] == 0.7159
        cost = got["bootstrap_95_x5c_minus_laid_out_as_ours"]
        assert str(round(r["x5c"] - r[key], 4)) in FLAT
        assert f"{num(cost['low'])} to {num(cost['high'])}" in FLAT
    low = min((near, far), key=lambda g: g["against_the_winners_map"][key])
    left = round(low["against_the_winners_map"][key] - 0.7159, 4)
    span = low["bootstrap_95_laid_out_as_ours_minus_our_surface"]
    assert f"at least {left} (95% interval {span['low']} to {span['high']})" in FLAT
    assert left >= 0.10 and span["low"] > 0
    around = POST["surroundings"]["by_surroundings"]["260_voxels"]
    for part in ("0.0_to_0.25", "0.25_to_0.5", "0.5_to_0.75"):
        assert (
            str(around[part]["our_surface"]) in FLAT and str(around[part]["x5c"]) in FLAT
        )  # fmt: skip
    assert "That was wrong" in FLAT and RECORD["deviations"]


def test_the_bands_whose_pages_reached_the_reader_mirrored():
    bands = POST["how_each_bands_pages_reached_the_reader"]
    mirrored = {n for n, b in bands.items() if b["mirrored"] == b["windings"]}
    down = {n for n, b in bands.items() if b["upside_down"] == b["windings"]}
    assert mirrored == {"PHerc. 0358", "PHerc. 0826"}
    assert len(down) == 5 and mirrored | down == set(bands)
    assert f"all {bands['PHerc. 0358']['windings']} of PHerc. 0358's pages" in FLAT
    n = bands["PHerc. 0826"]["windings"]
    assert f"only PHerc. 0826's did ({n} of {n})" in FLAT


def test_the_strategy_records_the_finding():
    assert "[report](../reports/first_letters_0358_v3_on_winner_surface.md), finding 151" in STRATEGY  # fmt: skip
    assert "`OUR_SURFACE_COSTS`" in STRATEGY and "r 0.95" in STRATEGY
