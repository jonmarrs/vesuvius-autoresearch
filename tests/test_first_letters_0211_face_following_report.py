"""Finding 157's report says what its record holds, keeps the registered rule, and carries the outcome back to finding 156."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/face_follow"))

import compare_0211 as c57  # noqa: E402


def words(path: str) -> str:
    return " ".join((ROOT / path).read_text().split()).replace("−", "-")


RECORD = json.loads(
    (ROOT / "reports/first_letters_0211_face_following.json").read_text()
)
FIRST = json.loads(
    (ROOT / "reports/first_letters_0358_face_following.json").read_text()
)
REPORT = words("reports/first_letters_0211_face_following.md")
REGISTRATION = words(RECORD["registration"])
R = RECORD["registered"]
WINDINGS = ("w033", "w034", "w035", "w036")


def test_the_verdict_is_the_registered_rule_s():
    assert (
        c57.verdict(
            R["Z"], R["ours_Z"], R["gain_bootstrap_95"], list(R["controls"].values())
        )
        == RECORD["verdict"]
        == "FOLLOWING_HURTS"
    )
    assert all(RECORD["checks"].values()) and len(RECORD["checks"]) == 5
    assert (
        "**Verdict: `FOLLOWING_HURTS`.** I had given that about 15%." in REPORT
        and "`FOLLOWING_HURTS` about 15%" in REGISTRATION
    )
    assert f"(commit `{RECORD['registration_commit']}`" in REPORT
    assert (
        c57.GAIN == 0.05
        and "gain at most -0.05 and the interval below 0" in REGISTRATION
    )


def test_the_lines_were_fixed_before_and_did_not_move():
    b = RECORD["before"]
    for label, value in (("our own four windings", b["ours"]["Z"]), ("the winner's own surface, our render, Studio", b["winners_surface_Z"]), ("halfway", b["halfway"])):  # fmt: skip
        assert f"| {label} | {value} |" in REGISTRATION
    assert (R["ours_Z"], R["winners_surface_Z"], R["halfway"]) == (
        b["ours"]["Z"],
        b["winners_surface_Z"],
        b["halfway"],
    )
    for w in WINDINGS:
        assert f"| `{w}` | `{RECORD['surfaces_sha256'][w]}` |" in REGISTRATION
    cuts = RECORD["cuts"]
    assert f"it gives **{cuts['air']} and {cuts['papyrus']}**" in REGISTRATION
    assert all(
        (s["air"], s["papyrus"]) == (cuts["air"], cuts["papyrus"])
        for s in RECORD["surfaces"].values()
    )
    assert f"a median {RECORD['offset']['median']} voxels further out" in REGISTRATION


def test_the_scores_are_the_record_s():
    i = R["gain_bootstrap_95"]
    assert (
        f"| our four windings | {R['ours_Z']} | | **the same four windings, moved onto the edge** | **{R['Z']}** |"
        in REPORT
    )
    assert (
        f"The change is {R['gain']} (95% interval {i['low']} to {i['high']:.4f})"
        in REPORT
    )
    assert (
        f"{R['controls']['slid']} (slid by 64 pixels) and {R['controls']['reversed_planes']} (reversed planes)"
        in REPORT
    )


def test_the_marks_and_the_predictions_are_those_registered():
    assert (
        f"| the winner's surface, our render | {R['winners_surface_Z']} | | halfway | {R['halfway']} |"
        in REPORT
    )
    assert "`FOLLOWING_NOT_SHOWN`, about 60%.**" in REGISTRATION and "1. `FOLLOWING_NOT_SHOWN`, about 60%: wrong." in REPORT  # fmt: skip
    assert "The gain is above 0: about 60%." in REGISTRATION and "2. A gain above 0, about 60%: wrong." in REPORT  # fmt: skip
    a, b = RECORD["described"]["ours"]["reached"], RECORD["described"]["new"]["reached"]
    assert "(83.1%): about 55%." in REGISTRATION and f"3. That the new surfaces would reach more of the text, about 55%: wrong, {100 * b:.1f}% against {100 * a:.1f}%." in REPORT  # fmt: skip
    assert max(abs(v) for v in R["controls"].values()) < 0.2
    assert "Each control is below 0.2 in size: about 90%." in REGISTRATION and "4. Each control below 0.2 in size, about 90%: held." in REPORT  # fmt: skip
    assert "to within 0.0031" in REGISTRATION and "differ by at most 0.0031." in REPORT


def test_what_is_described_is_the_record_s():
    d = RECORD["described"]
    a, b = d["ours"], d["new"]
    for label, key in (("share of the text reached", "reached"), ("share within 2 voxels", "within_2"), ("r where it reaches", "r_where_it_reaches")):  # fmt: skip
        assert f"| {label} | {a[key]:.4f} | {b[key]:.4f} |" in REPORT
    both = d["both_reach"]
    assert (
        f"| r on the {100 * both['share']:.0f}% that both reach | {both['ours_r']} | {both['new_r']} |"
        in REPORT
    )
    assert (
        f"{100 * d['only_ours']['share']:.1f}% of the text is reached only by our surfaces, and {100 * d['only_new']['share']:.1f}% only by the new ones"
        in REPORT
    )
    s = RECORD["geometry"]["surfaces"]
    for w in WINDINGS:  # "every winding gets worse"
        assert s[f"new_{w}"]["within_2"] < s[f"final_{w}"]["within_2"]
        assert b["by_winding"][w]["r"] < a["by_winding"][w]["r"]
    v = {
        k: f"{s[k]['within_2']:.4f}"
        for k in (
            "new_w035",
            "final_w035",
            "control_outer",
            "control_plus8",
            "control_minus8",
        )
    }
    assert (
        f"within 2 voxels is {v['new_w035']}, against {v['control_outer']} when"
        in REPORT
    )
    assert (
        f"and {v['control_plus8']} and {v['control_minus8']} from starts" in REPORT
        and f"closer, at {v['final_w035']}." in REPORT
    )


def test_the_reason_given_is_what_was_measured():
    p = RECORD["posthoc"]["PHerc0211"]["windings"]
    for w in WINDINGS:
        a, b = p[w]["ours"], p[w]["new"]
        two = [x["within_after_its_offset"]["2"] for x in (a, b)]
        assert (
            f"| {w} | {a['offset']:.2f} | {b['offset']:.2f} | {a['spread']:.2f} | {b['spread']:.2f} | {two[0]:.4f} | {two[1]:.4f} |"
            in REPORT
        )
    further = [p[w]["ours"]["offset"] - p[w]["new"]["offset"] for w in WINDINGS]
    assert (
        f"{min(further):.1f} to {max(further):.1f} voxels further in than ours"
        in REPORT
    )
    first = RECORD["posthoc"]["PHerc0358"]["windings"]["w053"]
    a, b = first["ours"], first["new"]
    assert f"cut w053's scatter from {a['spread']} to {b['spread']} voxels" in REPORT
    constant = (a["within_after_its_offset"]["2"] - a["within"]["2"]) / (
        b["within"]["2"] - a["within"]["2"]
    )
    assert (
        0.2 < constant < 0.3
        and "only about a quarter of what it gained within 2 voxels was a constant offset"
        in REPORT
    )


def test_the_outcome_is_at_the_top_of_finding_156_and_in_the_strategy():
    top = words("reports/first_letters_0358_face_following.md")[:900]
    assert "**It did not hold at a second place, and the method is not used.**" in top
    assert f"Z {R['Z']} against {R['ours_Z']} (`FOLLOWING_HURTS`)" in top
    i, strategy = R["gain_bootstrap_95"], words("docs/RESEARCH_STRATEGY.md")
    assert (
        f"PHerc. 211: Z {R['Z']} against {R['ours_Z']} (`FOLLOWING_HURTS`, interval of the change {i['low']} to {i['high']:.4f};"
        in strategy
    )
    assert "no eligible band is read again because of it" in strategy
    assert (
        FIRST["settings"]["STEP_MAX"] == 4
    )  # the frozen constants are those of the script, checked with finding 156


def test_the_times_add_up():
    s = {k: v["seconds"] for k, v in RECORD["steps"].items()}
    assert all(v["exit"] == 0 for v in RECORD["steps"].values())
    read = ("check", "flatten", "orient", "render", "planes", "infer", "compare")
    assert f"About {sum(s[k] for k in read) / 60:.0f} minutes for the read" in REPORT
    for k, name in (
        ("flatten", "flattening"),
        ("render", "rendering"),
        ("infer", "Studio"),
    ):
        assert f"{name} {s[k] // 60} min {s[k] % 60} s" in REPORT
    cut = [s[f"follow_{w}"] for w in WINDINGS]
    assert f"a cut took {min(cut)} to {max(cut)} seconds a winding" in REPORT
