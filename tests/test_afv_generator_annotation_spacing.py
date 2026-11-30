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
