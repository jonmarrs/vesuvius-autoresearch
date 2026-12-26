"""The filing must compare cost and crossing changes on the same cubes."""

from decimal import Decimal

import pytest

from repro.fibers import seam_cost


def cube(extra, gain, switches=0):
    def row(whole, count):
        return {"crossings": {"whole": whole, "lost": 10 - whole}, "switches": count}

    return {
        "seconds": {"main": Decimal("1.0"), "line": Decimal("1.0") + extra},
        "rows": {"main": row(3, 1), "line": row(3 + gain, 1 + switches)},
    }


def test_pooled_cost_keeps_losses_and_switches():
    # Drop the first cube and the net gain disappears. Keep its extra switch.
    cubes = [cube(3, 4, 1), cube(2, 1), cube(1, -1)]
    assert seam_cost.summary(cubes) == (
        "3.0 → 9.0 | 9 → 13 | 21 → 17 | 3 → 4 | 2/3 | 1/3 | 1.50 | 1.00–1.33 | 1"
    )


@pytest.mark.parametrize("gain", [0, -1])
def test_no_net_gain_has_no_price(gain):
    assert seam_cost.summary([cube(1, gain), cube(2, 0)]).endswith(
        "| undefined | — | 2"
    )


def test_loss_cost_keeps_ties_and_regressions():
    # All three gain a whole window. Losses fall by two, tie, then rise by one.
    cubes = [cube(3, 1), cube(2, 1), cube(1, 1)]
    for case, lost in zip(cubes, [1, 3, 4], strict=True):
        case["rows"]["main"]["crossings"].update(lost=3, broken=4)
        case["rows"]["line"]["crossings"].update(lost=lost, broken=6 - lost)
    assert seam_cost.loss_summary(cubes) == (
        "30 | 12 → 10 | 1 | 1 / 1 / 1 | 6.00 | 2.50–4.00 | 1"
    )
    assert seam_cost.loss_summary(cubes[1:]).endswith("| undefined | — | 2")


def test_bounds_do_not_move_windows_between_cubes():
    first, second = cube(1, 1), cube(1, 1)
    # All ten go from broken to whole in one cube, whole to lost in the other.
    # Pooling first would incorrectly allow zero broken-to-whole transitions.
    for case, start, end in ((first, "broken", "whole"), (second, "whole", "lost")):
        for arm, kind in (("main", start), ("line", end)):
            row = dict.fromkeys(("whole", "broken", "lost"), 0)
            row[kind] = 10
            case["rows"][arm]["crossings"] = row
    assert seam_cost.transition_bounds([first, second]) == "0–0 | 10–10 | 10–10 | 10–10"


def test_bounds_allow_both_retention_and_a_swap():
    case = cube(0, 0)
    for arm in ("main", "line"):
        case["rows"][arm]["crossings"] = {"whole": 1, "broken": 0, "lost": 1}
    assert seam_cost.transition_bounds([case]) == "0–1 | 0–0 | 0–1 | 0–1"


def test_frozen_table_matches_report():
    report = seam_cost.SOURCE.with_name("afv_generator_seam_cost.md")
    text = report.read_text(encoding="utf-8")
    assert seam_cost.table() in text
    assert seam_cost.table(losses=True) in text
    assert seam_cost.transition_table() in text
    assert seam_cost.coverage_table() in text
    assert seam_cost.split_table() in text


@pytest.mark.parametrize("name", ["SOURCE", "GATE"])
def test_changed_source_is_refused(tmp_path, monkeypatch, name):
    record = tmp_path / "changed.json"
    record.write_bytes(getattr(seam_cost, name).read_bytes() + b"\n")
    monkeypatch.setattr(seam_cost, name, record)
    with pytest.raises(ValueError, match="registered"):
        seam_cost.table()


def coverage_cube(length, coverage, extra=0):
    case = cube(extra, 0)
    for arm, fraction in (("main", "0.5"), ("gate", "0.6"), ("line", coverage)):
        case["rows"].setdefault(arm, {})["tol4"] = {
            "scoring_version": 3,
            "tolerance": 4,
            "n_gt_fibers": 10,
            "gt_length": Decimal(length),
            "coverage": Decimal(fraction),
        }
    return case


def test_coverage_cost_weights_each_change_by_its_own_target_length():
    # Equal and opposite percentage changes would average to zero. The
    # longer cube gains 1,000 units while the shorter one loses 100.
    cases = [coverage_cube(10000, "0.6", 5), coverage_cube(1000, "0.4", 4)]
    assert (
        seam_cost.coverage_summary(cases, 4) == "1 / 0 / 1 | 1/2 | 898–902 | 9.0 | 9–11"
    )
    assert seam_cost.coverage_summary(cases[::-1], 4) == seam_cost.coverage_summary(
        cases, 4
    )


@pytest.mark.parametrize("value", ["0.5", "0.5001", "0.4999"])
def test_rounded_coverage_can_hide_a_tie(value):
    summary = seam_cost.coverage_summary([coverage_cube(1000, value)], 4)
    assert summary.startswith("0 / 1 / 0 |")
    assert summary.endswith("undefined")


def test_coverage_change_clips_at_zero_and_one_and_keeps_the_sign():
    rows = coverage_cube(100, "0")["rows"]
    rows["main"]["tol4"]["coverage"] = Decimal(1)
    assert seam_cost._coverage_change(rows, 4) == (
        Decimal("-100.05"),
        Decimal("-99.940005"),
    )
    assert seam_cost.coverage_summary([coverage_cube(100, "0")], 4).endswith(
        "undefined"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("gt_length", 99),
        ("n_gt_fibers", 9),
        ("coverage", 2),
        ("scoring_version", 2),
        ("tolerance", 2),
    ],
)
def test_coverage_requires_the_same_target_and_protocol(field, value):
    case = coverage_cube(100, "0.6")
    case["rows"]["gate"]["tol4"][field] = value
    with pytest.raises(ValueError):
        seam_cost.coverage_summary([case], 4)


def test_filing_reports_the_scroll3_four_voxel_range():
    table = seam_cost.coverage_table()
    assert "| 3, 512³ | 4 | 8 / 0 / 0 | 8/8 | 3,782–4,195 | 356.5 | 84–95 |" in table
    draft = seam_cost.SOURCE.parents[1] / "docs/PRIZE_FILING_2026-12_DRAFT.md"
    entry = (
        draft.read_text(encoding="utf-8")
        .split("* [villa #2711]", 1)[1]
        .split("* [villa #2933]", 1)[0]
    )
    assert (
        "30,903 / 28,927 / 28,927 | 1,610 / 1,612 / 1,612 | 1,193 / 1,184 / 1,184 | 8 / 0 / 0 | 5 | 5 |"
        in seam_cost.split_table()
    )
    assert "fell from 30,903 to 28,927" in entry
    assert "Only five of the eight cubes had fewer splits" in entry
    assert "3,782 to 4,195 more voxel lengths" in entry
    assert "four-voxel tolerance (84 to 95 extra seconds per 1,000" in entry


def test_split_cost_keeps_adverse_cubes_and_counts_joint_conditions():
    cases = []
    for reduction, merges, switches in [
        (4, 1, 1),
        (3, 2, 0),
        (1, 1, 0),
        (0, 0, 0),
        (-3, 0, 0),
    ]:
        case = cube(1, 0, switches)
        rows = case["rows"]
        rows["main"]["tol4"] = {"splits": 5, "merges": 1, "merged_instances": 1}
        rows["line"]["tol4"] = {
            "splits": 5 - reduction,
            "merges": merges,
            "merged_instances": int(merges > 0),
        }
        rows["gate"] = {"tol4": {"splits": 4, "merges": 0, "merged_instances": 0}}
        cases.append(case)
    # Three improve, two without extra merges, just one without either warning.
    assert seam_cost.split_summary(cases, 4) == (
        "25 / 20 / 20 | 5 / 0 / 4 | 5 / 0 / 3 | 3 / 1 / 1 | 2 | 1 | 1.00 | 0.50–4.00 | 0"
    )
    assert seam_cost.split_summary(cases[-2:], 4).endswith("undefined | — | 2")
