"""The finding-148 report states its record's numbers, and the record's verdict follows the registered rule."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads(
    (ROOT / "reports/first_letters_0358_winner_coverage.json").read_text()
)
REPORT = (ROOT / "reports/first_letters_0358_winner_coverage.md").read_text()
FLAT = " ".join(REPORT.split())
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
REGISTRATION = (ROOT / RECORD["registration"]).read_text()


def test_the_record_is_finding_148s_and_names_no_home_path():
    assert RECORD["finding"] == 148 and RECORD["registration_commit"] == "3d2c2ee0"
    assert "/home/" not in json.dumps(RECORD)
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    for name in (
        "repro/first_letters/pherc0358_winner/winner_coverage.py",
        "repro/first_letters/pherc343/mesh_step/mesh_step_analysis.py",
    ):  # the two scripts the registration pinned, unchanged
        assert RECORD["scripts_sha256"][name] in REGISTRATION, name
    for path, digest in RECORD["inputs"]["winners_files_sha256"].items():
        assert digest in REGISTRATION or digest[:16] in REGISTRATION, path
    for digest in RECORD["inputs"]["ours_set_sha256"].values():
        assert digest in REGISTRATION


def test_the_verdict_follows_the_registered_lines():
    best = RECORD["read"]["best_seen"]
    lines = RECORD["lines"]
    assert (lines["reached"], lines["part"]) == (0.50, 0.25)
    assert (lines["slab_voxels"], lines["parallel_deg"], lines["band_z"]) == (
        8.0,
        30.0,
        [8872, 10372],
    )
    expected = (
        "READ_REACHED_THE_LETTERS"
        if best >= 0.50
        else "READ_REACHED_PART"
        if best >= 0.25
        else "READ_MISSED_THE_LETTERS"
    )
    assert RECORD["verdict"] == expected == "READ_REACHED_PART"
    assert RECORD["reproduction"]["passed"]
    assert RECORD["reproduction"]["x5c_valid_nodes"] == 562147
    # the best winding is the one with the largest seen share
    per = RECORD["read"]["per_winding_seen"]
    assert (
        len(per) == 111
        and max(per.values()) == best
        and per[RECORD["read"]["best"]] == best
    )


def test_the_predictions_are_scored_from_the_numbers():
    p = {x["n"]: x for x in RECORD["predictions"]}
    assert p[1]["held"] is (RECORD["verdict"] == "READ_MISSED_THE_LETTERS") is False
    union, best = RECORD["read"]["union_seen"], RECORD["read"]["best_seen"]
    assert p[2]["held"] is (union - best >= 0.10) is True
    shifted = {k: v["union_seen"] for k, v in RECORD["shifted_read"].items()}
    assert (
        p[3]["held"] is all(abs(union - v) <= 0.10 for v in shifted.values()) is False
    )
    assert [k for k, v in shifted.items() if abs(union - v) > 0.10] == ["-24"]
    assert p[4]["held"] is (abs(RECORD["fit"]["best_seen"] - best) <= 0.05) is True


def test_the_report_states_the_record():
    r, z = RECORD["read"], RECORD["zone"]
    assert REPORT.startswith(
        "Our PHerc. 0358 band read reached part of the face where the winners found letters: winding "
        f"{r['best']} alone holds {r['best_seen'] * 100:.1f}% of their letter zone inside Studio's slab"
    )
    assert (
        f"**Verdict `{RECORD['verdict']}`, not the `{RECORD['prediction']}` I predicted.**"
        in FLAT
    )
    assert (
        f"| zone nodes inside the band's z (8872 to 10372) | {z['share_inside_band_z']} "
        in FLAT
    )
    assert (
        f"| **best single read winding: {r['best']}, seen share** | **{r['best_seen']}** |"
        in FLAT
    )
    t = r["top5"][0]
    assert f"| {t['within_slab_any_angle']}; {t['on_sheet']} |" in FLAT
    assert f"| {t['median_covered']} voxels |" in FLAT
    nxt = ", ".join(f"{x['winding']} {x['seen']}" for x in r["top5"][1:])
    assert f"| next read windings by seen share | {nxt} |" in FLAT
    assert f"| {r['union_seen']}; {r['union_on_sheet']} |" in FLAT
    sb, fit = RECORD["read_sign_boxes"], RECORD["fit"]
    assert (
        f"({sb['nodes']:,} nodes): w053 seen; union seen | {sb['best_seen']}; {sb['union_seen']} |"
        in FLAT
    )
    assert (
        f"best {fit['best']} seen; union seen | {fit['best_seen']}; {fit['union_seen']} |"
        in FLAT
    )
    for shift, s in RECORD["shifted_read"].items():
        sign = shift.replace("-", "−")
        assert (
            f"| {sign} voxels | {s['best']} | {s['best_seen']} | {s['union_seen']} |"
            in FLAT
        ), shift
    assert f"Every share is of all {z['nodes']:,} zone nodes." in FLAT


def test_the_post_hoc_rows_are_stated_and_labelled():
    ph = RECORD["post_hoc_not_registered"]["windings"]
    assert "## Post hoc, not registered" in REPORT
    for w in ("w053", "w054"):
        rows = ph[w]["by_sign_row"]
        q = " / ".join(
            str(x).replace("-", "−")
            for x in ph[w]["signed_along_of_seen_q5_25_50_75_95"]
        )
        assert (
            f"| {w} | {rows['row2']['seen_share']} | {rows['row3']['seen_share']} | "
            f"{rows['row4']['seen_share']} | {q} voxels |"
        ) in FLAT, w
    w = ph["w053"]
    assert f"{w['seen_share_with_along_in_minus7_plus8']} for −7 to +8" in FLAT
    assert f"{w['seen_share_with_along_in_minus8_plus7']} for −8 to +7" in FLAT


def test_the_strategy_records_the_finding():
    assert (
        "**Our PHerc. 0358 read reached part of the face where the winners found letters (December 20).**"
        in STRATEGY
    )
    assert (
        "(`READ_REACHED_PART`; I predicted a miss;" in STRATEGY
        and "finding 148" in STRATEGY
    )
