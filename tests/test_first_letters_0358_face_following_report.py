"""Finding 156's report says what its record holds, and says plainly that it is exploratory."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/face_follow"))

import compare_0358 as c56  # noqa: E402
import face_follow as ff  # noqa: E402

RECORD = json.loads(
    (ROOT / "reports/first_letters_0358_face_following.json").read_text()
)
REPORT = " ".join(
    (ROOT / "reports/first_letters_0358_face_following.md").read_text().split()
)
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())


def test_the_scores_and_intervals_are_the_record_s():
    t, one = RECORD["reads"]["together"], RECORD["reads"]["one_surface"]
    assert (
        f"nearest first | {t['ours_Z']} | **{t['new_Z']}** | {t['gain_95']['low']} to {t['gain_95']['high']} |"
        in REPORT
    )
    same, best = one["same_winding"], one["our_best"]
    assert (
        f"alone, w053 | {same['ours_Z']} | {same['new_Z']} | {same['gain_95']['low']} to {same['gain_95']['high']} |"
        in REPORT
    )
    assert (
        best["winding"] == "w054"
        and f"new w053 | {best['ours_Z']} | {best['new_Z']} | −{-best['gain_95']['low']} to {best['gain_95']['high']} |"
        in REPORT
    )
    second = RECORD["second_read_flattened"]
    assert (
        second["all_together"]["Z"] == t["new_Z"]
        and second["our_windings_Z"] == t["ours_Z"]
        and second["Z"] == same["new_Z"]
    )
    assert (
        f"surface scores {second['x5c_Z']}, and halfway to it is {second['halfway']}. The new surfaces do not reach halfway."
        in REPORT
    )
    assert t["new_Z"] < second["halfway"]
    r = t["reached"]
    assert (
        f"{100 * r['new']:.0f}% against {100 * r['ours']:.0f}%. On the {100 * t['only_new']['share']:.0f}% of the zone that only they reach, r is {t['only_new']['r']}"
        in REPORT
    )
    both = second["all_together"]["on_cells_both_reach"]
    assert (
        f"r {both['trace']} against {both['our_windings']}, as finding 152's scorer"
        in REPORT
    )
    k = t["controls"]
    assert (
        f"{k['slid']} slid by 64 pixels, {k['reversed_depth']} against" in REPORT
        and f"−{-k['other_order']} with our pages'" in REPORT
    )


def test_the_poor_first_read_and_the_older_rule_are_told():
    first, second = RECORD["first_read_not_flattened"], RECORD["second_read_flattened"]
    assert (
        f"worse than ours: {first['all_together']['Z']} for all surfaces together, and {first['Z']} for w053"
        in REPORT
    )
    assert first["all_together"]["Z"] < first["our_windings_Z"]
    assert (
        second["verdict_of_finding_152_s_rule"] == "TRACE_DOES_NOT_HELP"
        and second["Z"] < second["our_windings_Z"]
    )
    assert (
        "rule still says `TRACE_DOES_NOT_HELP`" in REPORT
        and f"{second['Z']} against {second['our_windings_Z']}." in REPORT
    )
    assert "**Not a registered test.**" in REPORT and RECORD["registered"] is False
    plan = RECORD["plan_as_written"]
    assert (
        "11 to 51 voxels apart" in plan
        and "11 to 51 apart" in REPORT
        and "This is a second look" in plan
    )
    assert (
        "43-51% torn (largest reach 4.7%)" in plan
        and "torn over 43% to 51%" in REPORT
        and "was 4.7% of the zone" in REPORT
    )
    assert round(100 * RECORD["torn_first_try_reach"], 1) == 4.7


def test_the_surface_table_is_the_record_s():
    s = RECORD["geometry"]["surfaces"]
    for label, name in (("our fit, as fitted", "our_raw_w053"), ("our final surface", "our_final_w053"), ("control: the other face of the sheet", "ctl_other_side"),
                        ("control: started 8 voxels further out", "ctl_plus8"), ("control: started 8 voxels further in", "ctl_minus8")):  # fmt: skip
        assert (
            f"| {label} | {s[name]['within_2']:.4f} | {s[name]['within_4']:.4f} | {s[name]['patch_4']:.4f} |"
            in REPORT
        )
    n = s["w053"]
    assert (
        f"| **following the edge** | **{n['within_2']:.4f}** | **{n['within_4']:.4f}** | **{n['patch_4']:.4f}** |"
        in REPORT
    )
    assert f"({RECORD['geometry']['nodes']:,} nodes)" in REPORT


def test_the_method_is_the_one_in_the_script():
    s = RECORD["settings"]
    assert s == {k: getattr(ff, k) for k in s}
    assert (
        f"rises through {s['PAPYRUS']}, with less than {s['AIR']} two voxels before"
        in REPORT
        and f"by at most {s['REACH']} voxels" in REPORT
    )
    assert (
        f"(at most {s['CAP']:.0f}), and {s['PULL']} for each voxel" in REPORT
        and f"at most {s['STEP_MAX']} voxels, and each voxel of difference costs {s['SMOOTH']}"
        in REPORT
    )
    levels = RECORD["air_level_by_otsu"]["each"].values()
    assert (
        f"({min(levels)} to {max(levels)} in all six windings)" in REPORT
        and len(levels) == 6
    )
    seconds = [v["seconds"] for k, v in RECORD["cut"].items() if k.startswith("w")]
    assert (
        f"It took {min(seconds) / 60:.1f} to {max(seconds) / 60:.1f} minutes a winding"
        in REPORT
    )
    assert (
        f"({RECORD['cut']['w053']['on_an_edge']} against 0.714)" in REPORT
        and "0.795 against 0.714 at K 2" in RECORD["plan_as_written"]
    )
    same = RECORD["rewrite_gives_the_same_surface"]
    assert (
        {"w052", "w053"} <= set(same)
        and len(same) == 4
        and "two of the three controls again exactly" in REPORT
    )
    assert (
        f"w051 reaches {100 * RECORD['w051_reached']:.1f}% of it" in REPORT
        and len(RECORD["reads"]["read"]) == 5
    )


def test_the_strategy_lists_it_as_exploratory():
    t = RECORD["reads"]["together"]
    assert (
        "reports/first_letters_0358_face_following.md" in STRATEGY
        and f"{t['ours_Z']} to {t['new_Z']}" in STRATEGY
    )


def flat(x: float, rows=20, cols=20) -> tuple[np.ndarray, np.ndarray]:
    r, c = np.indices((rows, cols))
    return np.stack([np.full(r.shape, float(x)), 4.0 * c, 4.0 * r], -1), np.ones(
        r.shape, bool
    )


def nodes_at(x: float) -> dict:
    xyz, ok = flat(x)
    return {"xyz": xyz[ok], "normal": np.tile([1.0, 0, 0], (ok.sum(), 1)), "grid": ok}


@pytest.mark.parametrize(
    "away,two,four", [(1.5, 1.0, 1.0), (-3.0, 0.0, 1.0), (9.0, 0.0, 0.0)]
)
def test_shares_count_the_distance_along_the_sheet_s_normal(away, two, four):
    xyz, ok = flat(100 + away, 24, 24)
    s = c56.shares(nodes_at(100), c56.off(nodes_at(100), xyz - [0, 8, 8], ok))
    assert (s["within_2"], s["within_4"], s["patch_4"]) == (two, four, four)


def test_the_connected_piece_is_the_largest_and_a_crossing_surface_does_not_count():
    n = nodes_at(100)
    on = np.zeros((20, 20), bool)
    on[:5], on[10:18] = True, True
    assert c56.patch(n, on[n["grid"]]) == pytest.approx(8 / 20)
    r, c = np.indices((24, 24))
    crossing = np.stack(
        [60 + 4.0 * r, 4.0 * c - 8, np.full(r.shape, 40.0)], -1
    )  # at right angles to the sheet
    assert not np.isfinite(c56.off(n, crossing, np.ones(r.shape, bool))).any()
