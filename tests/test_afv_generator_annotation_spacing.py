"""Addendum 5's spacing measure on fibers whose answer is known by construction, and its reading of a record."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afv_generator_annotation_spacing as sp  # noqa: E402

pytest.importorskip("scipy")


def line(start, end, nodes: int = 11):
    """A fiber as the annotation stores it: (z, y, x) nodes and a chain of edges."""
    c = np.linspace(np.asarray(start, float), np.asarray(end, float), nodes)
    return c, np.stack([np.arange(nodes - 1), np.arange(1, nodes)], axis=1)


def test_the_reviews_case_two_traces_2_83_voxels_apart_over_107_voxels_are_close_at_3():
    # villa's review: x=512 z=60 and x=510 z=62, y 430-537; here shifted into a 256 cube
    a = line((60, 30, 112), (60, 137, 112))
    b = line((62, 30, 110), (62, 137, 110))
    row = sp.cube_figures([a, b], 256)
    for r in ("r3", "r6"):
        assert row[r]["close_pairs"] == 1
        (p,) = row[r]["pairs"]
        assert p["alongside"] == pytest.approx([107.0, 107.0], abs=0.6)
        assert p["near_total"]
        assert row[r]["alongside_share"] == pytest.approx(1.0, abs=0.01)
        assert row[r]["alongside_length_without_near_total"] == 0.0


def test_four_voxels_apart_is_close_at_6_and_not_at_3():
    a = line((50, 20, 50), (50, 120, 50))
    b = line((50, 20, 54), (50, 120, 54))
    row = sp.cube_figures([a, b], 256)
    assert row["r3"]["close_pairs"] == 0 and row["r3"]["alongside_share"] == 0.0
    assert row["r6"]["close_pairs"] == 1


def test_a_crossing_is_not_alongside():
    a = line((50, 20, 70), (50, 120, 70))
    b = line((50, 70, 20), (50, 70, 120))  # perpendicular, through a's middle
    res = sp.alongside([a, b], 256, 3.0)
    assert res["pairs"] == {}
    assert sp.cube_figures([a, b], 256)["r6"]["close_pairs"] == 0


def test_directions_within_30_degrees_count_either_sense_and_wider_do_not():
    a = line((50, 20, 70), (50, 120, 70))
    reversed_b = line((51, 120, 70), (51, 20, 70))
    assert sp.cube_figures([a, reversed_b], 256)["r3"]["close_pairs"] == 1
    # 40 degrees to a, crossing it at y=70: alongside nowhere
    t = np.radians(40)
    c = line(
        (50, 70 - 50 * np.cos(t), 70 - 50 * np.sin(t)),
        (50, 70 + 50 * np.cos(t), 70 + 50 * np.sin(t)),
    )
    assert sp.alongside([a, c], 256, 3.0)["pairs"] == {}


def test_an_overlap_shorter_than_16_voxels_is_not_close():
    a = line((50, 20, 50), (50, 120, 50))
    b = line((50, 110, 52), (50, 160, 52))  # 10 voxels beside a, then on its own
    row = sp.cube_figures([a, b], 256)
    assert row["r3"]["close_pairs"] == 0
    pairs = sp.alongside([a, b], 256, 3.0)["pairs"]
    assert (
        9.0 < pairs[(0, 1)] < 14.0
    )  # a's length within 3 voxels of b, the ends' reach included


def test_a_sample_counts_once_however_many_of_the_other_fibers_samples_are_near():
    a = line((50, 20, 50), (50, 120, 50), nodes=201)
    b = line((50, 20, 51), (50, 120, 51), nodes=201)
    pairs = sp.alongside([a, b], 256, 3.0)["pairs"]
    assert pairs[(0, 1)] == pytest.approx(100.0, abs=0.01)
    assert pairs[(1, 0)] == pytest.approx(100.0, abs=0.01)


def test_annotation_outside_the_cube_is_dropped():
    a = line((50, -50, 50), (50, 50, 50))
    b = line((50, -50, 52), (50, 50, 52))
    res = sp.alongside([a, b], 128, 3.0)
    assert res["length"] == pytest.approx([50.0, 50.0], abs=0.01)
    assert res["pairs"][(0, 1)] == pytest.approx(50.0, abs=0.01)


def test_one_fibers_length_beside_two_partners_counts_once_in_the_share():
    a = line((50, 20, 50), (50, 120, 50))
    b = line((50, 20, 52), (50, 120, 52))
    c = line((50, 20, 48), (50, 120, 48))
    row = sp.cube_figures([a, b, c], 256)
    r3 = row["r3"]
    # a beside b and c; b and c are 4 apart, so not close at 3
    assert r3["close_pairs"] == 2
    assert r3["alongside_length"] == pytest.approx(300.0, abs=0.01)
    assert r3["alongside_share"] == pytest.approx(1.0, abs=1e-4)
    assert r3["fibers_with_close_partner"] == 3


def test_a_partial_neighbour_is_close_but_not_near_total():
    a = line((50, 20, 50), (50, 220, 50), nodes=21)
    b = line(
        (50, 100, 52), (50, 130, 52)
    )  # 30 of b's 30 beside a, but b swerves away below
    b = (np.concatenate([b[0], [[50, 160, 90]]]), np.concatenate([b[1], [[10, 11]]]))
    row = sp.cube_figures([a, b], 256)
    (p,) = row["r3"]["pairs"]
    assert not p["near_total"]
    assert (
        row["r3"]["alongside_length_without_near_total"]
        == row["r3"]["alongside_length"]
        > 0
    )


@pytest.mark.parametrize(("share", "verdict"), [
    (0.0, "ANNOTATED_FIBERS_NEVER_THAT_CLOSE"),
    (0.00999, "ANNOTATED_FIBERS_NEVER_THAT_CLOSE"),
    (0.01, "ANNOTATED_FIBERS_SOMETIMES_THAT_CLOSE"),
    (0.04999, "ANNOTATED_FIBERS_SOMETIMES_THAT_CLOSE"),
    (0.05, "ANNOTATED_FIBERS_OFTEN_THAT_CLOSE"),
])  # fmt: skip
def test_the_verdict_lines(share, verdict):
    assert sp.verdict(share) == verdict


def row(pred_length, precision, coverage, gt_length=1000.0):
    return {
        "pred_length": pred_length,
        "precision": precision,
        "coverage": coverage,
        "gt_length": gt_length,
    }


def test_the_fold_reading_is_the_records_arithmetic():
    def arms(j, c):
        return {"joins": {"tol2": j, "tol4": j}, "checked": {"tol2": c, "tol4": c}}

    record = {
        "cubes": {
            "scroll3": {
                "a": {"rows": arms(row(1000.0, 0.7, 0.30), row(900.0, 0.7, 0.29))}
            },
            "confirm": {
                "b": {"rows": arms(row(500.0, 0.5, 0.40), row(500.0, 0.5, 0.40))}
            },
        },
        "zone": {
            "rows": {
                a: {"cube": r}
                for a, r in arms(row(10.0, 1.0, 0.5), row(5.0, 1.0, 0.5)).items()
            }
        },
    }
    out = sp.fold_reading(record)
    s3 = out["scroll3"]["tol2"]
    assert s3["removed"] == 100.0
    assert s3["on_annotation"] == pytest.approx(70.0)
    assert s3["alone"] == pytest.approx(10.0)
    assert s3["alone_share"] == pytest.approx(10.0 / 70.0, abs=1e-4)
    assert s3["on_annotation_bound"] == pytest.approx(0.00005 * 1900, abs=0.05)
    assert s3["alone_bound"] == pytest.approx(0.1)
    assert out["confirm"]["tol4"]["removed"] == 0.0
    assert out["zone_cube"]["tol2"]["removed"] == 5.0


# The report's addendum 5 section, derived from its record and addendum 4's.

import json  # noqa: E402

SPACING = ROOT / "reports" / "afv_generator_annotation_spacing.json"
REPORT = ROOT / "reports" / "afv_generator_seam_repair.md"


def a5_text() -> str:
    return " ".join(REPORT.read_text().split("## Addendum 5:", 1)[1].split())


def spacing() -> dict:
    return json.loads(SPACING.read_text())


def share(x: float, places: int = 2) -> str:
    return f"{100 * x:.{places}f}%"


def whole(x: float) -> str:
    return f"{100 * x:.0f}%"


def test_addendum_5s_record_is_its_registered_measure():
    d = spacing()
    assert d["finding"] == 140 and d["addendum"] == 5
    assert d["parameters"] == {"step": 0.5, "angle_degrees": 30.0, "radii": [3.0, 6.0], "close": 16.0,
                               "near_total": 0.8, "deciding_radius": 3.0, "never": 0.01, "often": 0.05}  # fmt: skip
    a4 = json.loads(sp.RECORD.read_text())
    for s in ("scroll3", "confirm"):
        assert list(d["cubes"][s]) == list(a4["cubes"][s])
        assert sum(c["fibers"] for c in d["cubes"][s].values()) == sum(
            c["rows"]["main"]["tol2"]["n_gt_fibers"] for c in a4["cubes"][s].values()
        )
    assert d["summary"] == sp.summarise(d["cubes"])
    assert d["fold_reading"] == sp.fold_reading(a4)


def test_addendum_5s_decision_is_the_registered_rule_applied_to_its_record():
    d = spacing()
    r3 = d["summary"]["scroll3"]["r3"]
    assert (
        d["summary"]["verdict"]
        == sp.verdict(r3["alongside_share"])
        == "ANNOTATED_FIBERS_NEVER_THAT_CLOSE"
    )
    t = a5_text()
    assert (
        f"**Decision `{d['summary']['verdict']}`.** On Scroll 3's eight cubes, {share(r3['alongside_share'])} of"
        in t
    )
    cubes = d["cubes"]["scroll3"]
    top = max(cubes, key=lambda c: cubes[c]["r3"]["alongside_share"])
    none = [c for c in cubes if cubes[c]["r3"]["close_pairs"] == 0]
    assert r3["cubes_over_never_line"] == 0
    assert (
        f"the largest is {share(cubes[top]['r3']['alongside_share'])} (`{top}`), and `{none[0]}` has none"
        in t
    )
    assert len(none) == 1


def test_addendum_5s_table_is_the_record():
    d, t = spacing(), a5_text()
    names = {"scroll3": "Scroll 3", "confirm": "Scrolls 1 and 5"}
    for s, name in names.items():
        for r in ("r3", "r6"):
            x = d["summary"][s][r]
            assert (f"| {name}, r = {r[1:]} | {x['length']:,.0f} | {x['alongside_length']:,.0f} | "
                    f"{share(x['alongside_share'])} | {share(x['alongside_share_without_near_total'])} | "
                    f"{x['close_pairs']} ({x['near_total_pairs']}) | {x['fibers_with_close_partner']} of "
                    f"{x['fibers']:,} |") in t  # fmt: skip


def test_addendum_5s_predictions_table_is_the_registration_applied_to_the_record():
    d, t = spacing(), a5_text()
    s3 = d["summary"]["scroll3"]
    assert (
        f"| `ANNOTATED_FIBERS_NEVER_THAT_CLOSE` | {share(s3['r3']['alongside_share'])} | yes |"
        in t
    )
    assert s3["r6"]["alongside_share"] < 0.05
    assert (
        f"| on Scroll 3, the share at r = 6 is under 5% | {share(s3['r6']['alongside_share'])} | yes |"
        in t
    )
    assert max(s3["r3"]["near_total_pairs"], s3["r6"]["near_total_pairs"]) < 20
    assert (f"| fewer than 20 near-total pairs on Scroll 3 | {s3['r3']['near_total_pairs']} at r = 3, "
            f"{s3['r6']['near_total_pairs']} at r = 6 | yes |") in t  # fmt: skip


def test_addendum_5s_what_it_shows_is_the_records():
    d, t = spacing(), a5_text()
    s3, cf = d["summary"]["scroll3"], d["summary"]["confirm"]
    assert (f"for 16 voxels or more along {share(s3['r3']['alongside_share'])} of Scroll 3's annotated length and "
            f"{share(cf['r3']['alongside_share'])} of Scrolls 1 and 5's") in t  # fmt: skip

    def approach(s):
        ps = [p for c in d["cubes"][s].values() for p in c["r3"]["pairs"]]
        assert not any(p["near_total"] for p in ps)
        return max(max(p["alongside"]) / min(p["lengths"]) for p in ps), max(
            max(p["alongside"]) for p in ps
        )

    (r3s, l3s), (r3c, l3c) = approach("scroll3"), approach("confirm")
    assert (f"the longest approach covers {whole(r3s)} of the shorter fiber on Scroll 3 ({l3s:.0f} voxels) and "
            f"{whole(r3c)} on Scrolls 1 and 5 ({l3c:.0f} voxels)") in t  # fmt: skip
    f = d["fold_reading"]

    def lo_hi(x):
        return f"{whole(max(x['alone_share'], 0.0))} ({whole(x['alone_share_range'][0])} to {whole(x['alone_share_range'][1])})"

    assert (
        f"{lo_hi(f['scroll3']['tol4'])} on Scroll 3 and {lo_hi(f['confirm']['tol4'])} on Scrolls 1 and 5"
        in t
    )
    assert (
        lo_hi(f["scroll3"]["tol4"]) == "0% (0% to 4%)"
        and lo_hi(f["confirm"]["tol4"]) == "0% (0% to 3%)"
    )
    assert (
        f"At 2 voxels the figures are {lo_hi(f['scroll3']['tol2'])} and {lo_hi(f['confirm']['tol2'])}"
        in t
    )
    assert (f"That is {100 * s3['r6']['alongside_share']:.1f}% of Scroll 3's annotated length, on "
            f"{s3['r6']['fibers_with_close_partner']} of its {s3['r6']['fibers']:,} fibers") in t  # fmt: skip


def test_the_registration_states_the_record_reading_it_was_written_with():
    f = spacing()["fold_reading"]
    a4 = json.loads(sp.RECORD.read_text())
    rows = [c["rows"] for c in a4["cubes"]["scroll3"].values()]
    # the bounds unrounded, as the registration was written from them (the record keeps one decimal)
    on_bound = sum(
        0.00005
        * (r["joins"]["tol2"]["pred_length"] + r["checked"]["tol2"]["pred_length"])
        for r in rows
    )
    alone_bound = sum(2 * 0.00005 * r["joins"]["tol2"]["gt_length"] for r in rows)
    text = (
        ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md"
    ).read_text()
    t = " ".join(text.split("## Addendum 5", 1)[1].split())
    s3 = f["scroll3"]
    assert (f"`checked` writes {s3['tol2']['removed']:,.0f} scored voxels fewer than `joins` on Scroll 3, "
            f"{s3['tol2']['on_annotation']:,.0f} ± {on_bound:.0f} of them within 2 voxels") in t  # fmt: skip
    assert (
        f"Only {s3['tol2']['alone']:.0f} ± {alone_bound:.0f} voxels of annotation" in t
    )
    assert (
        f"At 4 voxels the figure is {s3['tol4']['alone']:.0f} ± {alone_bound:.0f}".replace(
            "-", "−"
        )
        in t
    )


def test_the_scroll_3_annotation_is_complete_as_point_4_says():
    import afv_generator_block_seams as bs

    if not (bs.SG / "data").exists():
        pytest.skip("ScrollGT's targets are not on this machine")
    for cube in spacing()["cubes"]["scroll3"]:
        meta = json.loads((bs.SG / "data" / f"fibers_{cube}" / "meta.json").read_text())
        assert (
            "every papyrus fiber in the cube hand-traced"
            in meta["ground_truth"]["origin"]
        )


def test_the_strategy_paragraph_states_addendum_5():
    d = spacing()
    s3 = d["summary"]["scroll3"]
    text = (ROOT / "docs/RESEARCH_STRATEGY.md").read_text()
    t = " ".join(text.split("[Finding 140]", 1)[1].split("- [Finding", 1)[0].split())
    assert (f"for 16 voxels or more, along {share(s3['r3']['alongside_share'])} of Scroll 3's annotated length "
            f"(`{d['summary']['verdict']}`)") in t  # fmt: skip
    assert (
        f"Within 6 voxels {100 * s3['r6']['alongside_share']:.1f}% of the length runs alongside"
        in t
    )
    assert d["fold_reading"]["scroll3"]["tol4"]["alone_share_range"][0] == 0.0
