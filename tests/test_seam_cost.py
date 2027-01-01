"""The filing must compare cost and crossing changes on the same cubes."""

from collections import Counter
from decimal import Decimal
from fractions import Fraction
from itertools import combinations, permutations, product

import pytest

from repro.fibers import seam_cost
from repro.fibers.seam_switch_budget import switch_share_change
from repro.fibers.seam_trim_omission import trim_omissions


def cube(extra, gain, switches=0):
    def row(whole, count):
        return {"crossings": {"whole": whole, "lost": 10 - whole}, "switches": count}

    return {
        "seconds": {"main": Decimal("1.0"), "line": Decimal("1.0") + extra},
        "rows": {"main": row(3, 1), "line": row(3 + gain, 1 + switches)},
    }


def staged(extra, gain, fit, trim):
    case = cube(extra, gain)
    case["checks"] = {
        "line": {
            "seconds": {
                "fit_stitch_and_write": Decimal(fit),
                "trim_zone": Decimal(trim),
                "total": case["seconds"]["line"],
            }
        }
    }
    return case


def test_same_paired_cost_can_have_different_trim_costs():
    faster = staged(1, 1, "0.8", "1.2")
    slower = staged(1, 1, "1.2", "0.8")
    assert seam_cost.summary([faster]) == seam_cost.summary([slower])
    assert seam_cost.stage_summary([faster]) == (
        "1.0 | 0.8 | 1.2 | 1.0 | +0.2 ± 0.15 | 1 / 0 / 0 | 1.20"
    )
    assert seam_cost.stage_summary([slower]) == (
        "1.0 | 1.2 | 0.8 | 1.0 | -0.2 ± 0.15 | 0 / 0 / 1 | 0.80"
    )


def test_use_recorded_totals_and_keep_unresolved_gaps_and_losses():
    cases = [staged(1, 3, "0.8", "1.1"), staged(1, -1, "1.1", "0.9")]
    assert seam_cost.stage_summary(cases) == (
        "2.0 | 1.9 | 2.0 | 2.0 | +0.0 ± 0.30 | 0 / 2 / 0 | 1.00"
    )
    assert seam_cost.stage_summary(cases[1:]).endswith(" | undefined")


@pytest.mark.parametrize(
    ("fit", "trim", "total"),
    [
        ("0", "2.0", "2.0"),
        ("2.0", "0", "2.0"),
        ("1.0", "1.1", "2.1"),
        ("1.0", "1.2", "2.0"),
    ],
)
def test_inconsistent_stage_timing_is_refused(fit, trim, total):
    case = staged(1, 1, fit, trim)
    case["checks"]["line"]["seconds"]["total"] = Decimal(total)
    with pytest.raises(ValueError, match="stage"):
        seam_cost.stage_summary([case])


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
    assert seam_cost.stage_table() in text
    assert seam_cost.priority_table() in text
    assert seam_cost.scroll3_trim_table() in text
    assert seam_cost.budget_erl_table() in text
    assert seam_cost.refit_table() in text
    assert seam_cost.retention_table() in text
    assert seam_cost.discard_table() in text
    assert seam_cost.repeat_table() in text
    assert seam_cost.cutoff_table() in text
    assert seam_cost.merge_budget_table() in text
    assert seam_cost.table(losses=True) in text
    assert seam_cost.transition_table() in text
    assert seam_cost.coverage_table() in text
    assert seam_cost.split_table() in text
    assert seam_cost.voxel_table() in text
    assert seam_cost.turnover_table() in text
    assert seam_cost.penalty_table() in text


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
    assert (
        "| 3, 512³ | 79 / 54 | 9 / 8 | +2 / +0 | 79 / 54 | 191.4 / 185.2 | 185.7 / 170.8 |"
        in seam_cost.priority_table()
    )
    assert (
        "| 3, 512³ | 4 | line | 54% to 55% | 45% to 46% | 2 / 0 / 2 | 3 / 0 / 2 |"
        in seam_cost.budget_erl_table()
    )
    assert (
        "| 3, 512³ | 2 | line | 67% to 69% | 31% to 33% | 4 / 0 / 0 | 5 / 0 / 0 |"
        in seam_cost.budget_erl_table()
    )
    assert "only two kept half the penalized ERL gain" in entry
    assert "kept 79 of 133 net additional" in entry
    assert "used 191.4 of 376.6 trim seconds" in entry
    assert "580.3 + 473.9 = 1,054.2 seconds" in entry
    refits = seam_cost.refit_table()
    assert (
        "| 3, 512³ | High | 473.9 | 1054.2 | +116.80 to +118.00 | 751.6 | -185.60 to -184.80 |"
        in refits
    )
    assert "| 3, 512³ | 4 | line | 256 | 13 | 0 / 0 | +27.25 to +28.55 |" in refits
    assert "fell from 30,903 to 28,927" in entry
    assert "Only five of the eight cubes had fewer splits" in entry
    assert (
        "| 3, 512³ | 4 | 1,026,961 | +1,558 | +1,168 to +1,361 | +197 to +390 |"
        in seam_cost.voxel_table()
    )
    assert (
        "| 3, 512³ | 4 | line | +3.50 to +3.53 | +1.59 to +1.62 | 45% to 46% |"
        in seam_cost.penalty_table()
    )
    assert "45% to 46% of the raw gain" in entry
    assert "net 1,558 occupied voxels" in entry
    assert "197 to 390 beyond four voxels" in entry
    assert (
        "| 3, 512³ | line | +1,558 | 152 | 421 | 1,979 | 4/8 |"
        in seam_cost.turnover_table()
    )
    assert (
        "at least 421 locations lost predictions and at least 1,979 gained them"
        in entry
    )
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


@pytest.mark.parametrize("n", [0, 3, 20000, 40000])
def test_precision_bounds_match_exhaustive_scorer_rounding(n):
    # Include both endpoints and half steps where float rounding matters.
    values = [round(i / n, 4) if n else 0.0 for i in range(n + 1)]
    for p in (values[0], values[n // 2], values[-1]):
        hits = [i for i, value in enumerate(values) if value == p]
        assert seam_cost._near_bounds(
            {"pred_length": Decimal(n), "precision": Decimal(str(p))}
        ) == (n, min(hits), max(hits))


@pytest.mark.parametrize(
    "n,p", [(0, 1), (3, 0.5), (2.5, 0), (-1, 1), (True, 1), (5, False), (5, 2)]
)
def test_invalid_voxel_counts_and_impossible_precision_are_refused(n, p):
    with pytest.raises(ValueError):
        seam_cost._near_bounds({"pred_length": n, "precision": p})


def voxel_cube(n, precision):
    case = coverage_cube(100, "0.5")
    for arm, row in case["rows"].items():
        total, share = (100, "0.8") if arm == "main" else (n, precision)
        row["tol4"].update(pred_length=total, precision=Decimal(share))
        row["tol2"] = dict(row["tol4"], tolerance=2)
    return case


def test_higher_precision_can_hide_fewer_near_voxels():
    smaller, larger = voxel_cube(80, "0.9"), voxel_cube(100, "0.9")
    assert seam_cost.voxel_summary([smaller], 4) == (
        "100 | -20 | -8 to -8 | -12 to -12 | 1 / 0 / 0 | 1 | 1/1"
    )
    assert seam_cost.voxel_summary([smaller, larger], 4) == (
        "200 | -20 | +2 to +2 | -22 to -22 | 2 / 0 / 0 | 1 | 2/2"
    )


def test_gate_must_use_the_same_voxels_at_both_tolerances():
    case = voxel_cube(100, "0.9")
    case["rows"]["gate"]["tol2"]["pred_length"] = 90
    with pytest.raises(ValueError, match="changed with tolerance"):
        seam_cost.voxel_summary([case], 4)


def test_rounding_can_leave_both_net_changes_unresolved():
    case = voxel_cube(40000, "0.5")
    for key in ("tol2", "tol4"):
        case["rows"]["main"][key] = dict(case["rows"]["line"][key])
    # Both arms admit the same range. A recorded tie does not imply identical grids.
    values = [i for i in range(40001) if round(i / 40000, 4) == 0.5]
    width = max(values) - min(values)
    assert width > 0
    assert seam_cost.voxel_summary([case], 4) == (
        f"40,000 | +0 | -{width} to +{width} | -{width} to +{width} | 0 / 1 / 0 | 0 | 1/1"
    )


def test_unchanged_total_and_four_voxel_count_can_hide_removals():
    case = voxel_cube(100, "0.8")
    case["rows"]["line"]["tol2"]["precision"] = Decimal("0.7")
    assert seam_cost.voxel_summary([case], 4).startswith("100 | +0 | +0 to +0")
    assert seam_cost.turnover_summary([case], "line") == "+0 | 0 | 10 | 10 | 1/1"


def test_turnover_never_matches_locations_across_cubes():
    # Opposite changes in each band cancel if occupancy is pooled first.
    cases = [voxel_cube(90, "0.8"), voxel_cube(110, "0.8")]
    assert seam_cost.turnover_summary(cases, "line") == "+0 | 10 | 10 | 10 | 0/2"


def test_turnover_checks_nesting_even_for_the_control():
    case = voxel_cube(100, "0.8")
    case["rows"]["gate"]["tol2"]["precision"] = Decimal("0.81")
    with pytest.raises(ValueError, match="nested"):
        seam_cost.turnover_summary([case], "line")
    with pytest.raises(ValueError, match="nested"):
        seam_cost.voxel_summary([case], 4)


def test_rounded_counts_cannot_maximize_adjacent_bands_independently():
    # Both inner counts can be 19,998–20,002. The four-voxel ranges
    # 29,998–30,002 and 29,994–29,997 force one removal and one addition.
    # Separately the inner, middle and far bands can each appear unchanged
    # or grow, but the first two cannot both do so with one inner count.
    case = voxel_cube(40000, "0.7499")
    rows = case["rows"]
    rows["main"]["tol4"].update(pred_length=40000, precision=Decimal("0.75"))
    for row in rows.values():
        row["tol2"].update(pred_length=40000, precision=Decimal("0.5"))
    assert seam_cost.turnover_summary([case], "line") == "+0 | 0 | 1 | 1 | 1/1"


def test_three_bands_match_exhaustive_location_masks():
    # Two possible locations per band. Group masks by their count records,
    # then find the smallest losses and gains over all actual intersections.
    masks: dict[tuple[int, int, int], list[set[int]]] = {}
    for bits in range(64):
        cells = {i for i in range(6) if bits & (1 << i)}
        key = (len(cells), len(cells & {0, 1}), len(cells & {0, 1, 2, 3}))
        masks.setdefault(key, []).append(cells)

    def bounds(key):
        total, inner, near = key
        return (total, inner, inner), (total, near, near)

    for a, left in masks.items():
        for b, right in masks.items():
            overlap = max(len(x & y) for x in left for y in right)
            assert seam_cost._max_retained(bounds(a), bounds(b)) == overlap


def penalty_cube(length, raw, penalized):
    case = coverage_cube(length, "0.5")
    for arm, row in case["rows"].items():
        row["tol4"].update(erl=Decimal(20), erl_merge_penalized=Decimal(10))
        if arm == "line":
            row["tol4"]["erl"] += Decimal(raw)
            row["tol4"]["erl_merge_penalized"] += Decimal(penalized)
    return case


def test_penalty_pools_weighted_differences_and_keeps_reversals():
    # The penalized changes sum to zero unweighted. Weighted, they give
    # 900 / 1,100 voxels and 900 / 2,200 of the raw gain.
    cases = [penalty_cube(1000, 2, 1), penalty_cube(100, 2, -1)]
    expected = "+1.98 to +2.02 | +0.80 to +0.83 | 40% to 42% | 1 | 0"
    assert seam_cost.penalty_summary(cases, 4, "line") == expected
    assert seam_cost.penalty_summary(cases[::-1], 4, "line") == expected
    assert seam_cost.penalty_summary(cases, 4, "gate").endswith("undefined | 0 | 2")


@pytest.mark.parametrize("raw", ["-1", "0", "0.01"])
def test_no_ratio_without_definite_raw_gain(raw):
    case = penalty_cube(100, raw, "-0.01")
    assert seam_cost.penalty_summary([case], 4, "line").endswith("undefined | 0 | 1")


def test_penalty_can_reverse_the_sign_of_a_pooled_gain():
    case = penalty_cube(100, 1, -1)
    assert seam_cost.penalty_summary([case], 4, "line").endswith(
        "-103% to -97% | 1 | 0"
    )


def test_reject_impossible_penalized_score():
    case = penalty_cube(100, 0, 11)
    with pytest.raises(ValueError, match="merge penalty"):
        seam_cost.penalty_summary([case], 4, "line")


def test_report_names_each_cube_with_a_penalized_loss():
    report = seam_cost.SOURCE.with_name("afv_generator_seam_cost.md").read_text(
        encoding="utf-8"
    )
    section = report.split(
        "## How much of the run-length gain survived the merge penalty?", 1
    )[1].split("## Scope", 1)[0]
    losses = {
        cube["cube"]
        for _, cubes in seam_cost._checked_groups()
        for cube in cubes
        for key in ("tol2", "tol4")
        if cube["rows"]["line"][key]["erl_merge_penalized"]
        < cube["rows"]["main"][key]["erl_merge_penalized"]
    }
    assert len(losses) == 4
    for name in losses:
        assert f"`{name}`" in section


def priority_case(name, share, gain, trim, switches=0):
    case = staged(Decimal(trim), gain, "1.0", trim)
    case["cube"] = name
    case["rows"]["main"]["duplicated_share"] = Decimal(share)
    case["rows"]["line"]["switches"] += switches
    case["rows"]["gate"] = case["rows"]["main"]
    return case


def test_priority_uses_main_and_cube_id_even_when_other_choice_is_better():
    a = priority_case("a", "0.5", -1, "1.5", 1)
    b = priority_case("b", "0.5", 3, "1.0", -1)
    assert seam_cost.priority_summary([b, a]) == (
        "-1 / 3 | -1 / 3 | +1 / -1 | 0 / 0 | 1.5 / 1.0 | 1.5 / 1.0"
    )
    assert seam_cost.subset_summary([a, b]) == "2 | 1 / 0 / 1 | 1 / 0 / 1"


def test_half_budget_cancels_shared_timing_and_preserves_rounded_ties():
    a = priority_case("a", "0.4", 2, "1.0", 1)
    b = priority_case("b", "0.5", 2, "1.1")
    # The lower trim time can only tie at worst. Both extra times can reverse.
    assert seam_cost.subset_summary([a, b]) == "2 | 1 / 1 / 0 | 0 / 2 / 0"
    assert seam_cost.priority_summary([a, b]).endswith("1.1 / 1.0 | 1.1 / 1.0")


def test_fast_half_must_still_retain_half_the_gain():
    a = priority_case("a", "0.5", 1, "1.0")
    b = priority_case("b", "0.4", 2, "1.5")
    assert seam_cost.subset_summary([a, b]) == "2 | 0 / 0 / 0 | 0 / 0 / 0"


def test_half_budget_requires_positive_group_gain_and_cost():
    a = priority_case("a", "0.4", 1, "1.0")
    b = priority_case("b", "0.5", -1, "1.0")
    with pytest.raises(ValueError, match="positive"):
        seam_cost.subset_summary([a, b])
    b["rows"]["line"]["crossings"]["whole"] = 3
    b["seconds"]["main"] = Decimal("3.0")
    with pytest.raises(ValueError, match="positive"):
        seam_cost.subset_summary([a, b])
    with pytest.raises(ValueError, match="even"):
        seam_cost.priority_summary([a])


def budget_case(name, share, trim, length, change, switches=0):
    case = priority_case(name, share, 1, trim, switches)
    case["rows"]["gate"] = case["rows"]["main"].copy()
    for arm, row in penalty_cube(length, "2", change)["rows"].items():
        case["rows"][arm]["tol4"] = row["tol4"]
    return case


def test_budget_erl_weights_by_hand_length_and_keeps_the_same_jobs():
    # The fast, high-duplicate job passes the crossing test but delivers
    # less than half the ERL gain despite the larger per-cube increase.
    a = budget_case("a", "0.8", "1", 100, 2)
    b = budget_case("b", "0.4", "2", 1000, 1)
    assert seam_cost.budget_erl_summary([b, a], 4, "line") == (
        "16% to 17% | 83% to 84% | 0 / 0 / 1 | 0 / 0 / 1"
    )
    a["rows"]["line"]["switches"] += 1
    assert seam_cost.budget_erl_summary([b, a], 4, "line").endswith("— | —")


def test_budget_erl_separates_score_rounding_from_timer_rounding():
    a = budget_case("a", "0.5", "1.0", 100, 1)
    b = budget_case("b", "0.5", "1.1", 100, 1)
    assert seam_cost.budget_erl_summary([b, a], 4, "line") == (
        "49% to 51% | 49% to 51% | 0 / 1 / 0 | —"
    )


def test_budget_erl_shares_can_exceed_one_and_require_positive_total():
    a = budget_case("a", "0.5", "1", 100, 2)
    b = budget_case("b", "0.5", "2", 100, -1)
    assert seam_cost.budget_erl_summary([b, a], 4, "line") == (
        "196% to 204% | -104% to -96% | 1 / 0 / 0 | 1 / 0 / 0"
    )
    with pytest.raises(ValueError, match="positive"):
        seam_cost.budget_erl_summary([a, b], 4, "gate")


def test_gate_scores_the_jobs_screened_by_the_reviewed_line():
    a = budget_case("a", "0.8", "1", 100, 1)
    b = budget_case("b", "0.4", "2", 100, 2)
    # The earlier gate would exclude the fast job on switches alone.
    a["rows"]["gate"]["switches"] += 1
    a["rows"]["gate"]["tol4"]["erl_merge_penalized"] += 2
    b["rows"]["gate"]["tol4"]["erl_merge_penalized"] += 1
    assert seam_cost.budget_erl_summary([a, b], 4, "line").endswith(
        "0 / 0 / 1 | 0 / 0 / 1"
    )
    assert seam_cost.budget_erl_summary([a, b], 4, "gate").endswith(
        "1 / 0 / 0 | 1 / 0 / 0"
    )


def test_screen_cost_cancels_the_selected_line_timer():
    a = budget_case("a", "0.9", "1.0", 100, 2)
    b = budget_case("b", "0.4", "1.2", 100, 1)
    # Paying main on both, then rerunning a, saves 0.2 seconds.
    # The gap uses three rounded timers, not five. Reuse needs two.
    assert seam_cost.refit_summary([b, a]) == (
        "2.0 | 4.0 | -0.35 to -0.05 | 3.0 | -1.30 to -1.10"
    )
    assert seam_cost.refit_subset_summary([a, b], 4, "line") == (
        "4 | 2 | 1 / 0 | -0.35 to -0.05"
    )


def test_refit_keeps_indeterminate_score_and_time_separate_from_savings():
    a = budget_case("a", "0.9", "1.0", 100, 2)
    b = budget_case("b", "0.4", "1.1", 100, 1)
    assert seam_cost.refit_subset_summary([a, b], 4, "line") == (
        "4 | 2 | 0 / 1 | -0.25 to +0.05"
    )
    b["rows"]["line"]["tol4"]["erl_merge_penalized"] += 1
    # Both singletons now have uncertain ERL. The full set repeats both
    # initial fits, so it cannot save time.
    assert seam_cost.refit_subset_summary([a, b], 4, "line") == (
        "4 | 1 | 0 / 2 | +1.90 to +2.10"
    )


def test_refit_rejects_nonpositive_gain_and_excludes_more_switches():
    a = budget_case("a", "0.9", "1.0", 100, 2, switches=1)
    b = budget_case("b", "0.4", "2.0", 100, 1)
    assert seam_cost.refit_subset_summary([a, b], 4, "line") == "4 | 0 | 0 / 0 | —"
    with pytest.raises(ValueError, match="positive"):
        seam_cost.refit_subset_summary([a, b], 4, "gate")
    for c in (a, b):
        c["rows"]["line"]["crossings"]["whole"] = c["rows"]["main"]["crossings"][
            "whole"
        ]
    with pytest.raises(ValueError, match="positive"):
        seam_cost.refit_subset_summary([a, b], 4, "line")


def test_refit_requires_strict_saving_after_rounding():
    # Only a+b qualify. The three main timers and omitted line timer
    # can absorb the entire 0.2 s margin. The upper endpoint ties.
    jobs = [
        budget_case("a", "0.9", "1.0", 100, 1),
        budget_case("b", "0.7", "1.0", 100, 1),
        budget_case("c", "0.4", "2.2", 100, 1, switches=1),
    ]
    assert seam_cost.refit_subset_summary(jobs, 4, "line") == (
        "8 | 1 | 0 / 1 | -0.40 to +0.00"
    )


def test_transfer_median_and_selection_use_only_main_shares():
    def job(share):
        return {"rows": {"main": {"duplicated_share": Decimal(share)}}}

    train = [job(v) for v in ("0.1", "0.7", "0.4999", "0.5000")]
    cutoff = seam_cost.share_cutoff(train)
    assert cutoff == Decimal("0.49995")
    jobs = [job("0.4999"), job("0.5000"), job("0.5000")]
    assert seam_cost.trim_indices(jobs, cutoff) == (1, 2)
    assert seam_cost.trim_indices(jobs, Decimal("0.5")) == (1, 2)


def test_cutoff_sweep_never_splits_ties():
    a = budget_case("a", "0.8", "1.0", 100, 2)
    b = budget_case("b", "0.8", "1.2", 100, 1)
    # Selecting a alone would pass, but no cutoff can do it.
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (2, 0, 0)
    b["rows"]["main"]["duplicated_share"] = Decimal("0.7")
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (3, 1, 0)
    a["rows"]["line"]["switches"] += 1
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (3, 0, 0)


def test_cutoff_decisions_are_made_before_display_rounding():
    a = budget_case("a", "0.8", "1.0", 100, 2)
    b = budget_case("b", "0.7", "1.1", 100, 1)
    # Half the whole gain and a worst-case tie on trim time both pass.
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (3, 1, 0)
    b["rows"]["line"]["tol4"]["erl_merge_penalized"] += 1
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (3, 0, 1)
    with pytest.raises(ValueError, match="positive"):
        seam_cost.cutoff_sweep([a, b], 4, "gate")


def test_cutoff_claim_has_no_gap_between_three_and_four_jobs():
    groups = dict(seam_cost._checked_groups())
    cubes = groups["3, 512³"]
    ranked = seam_cost._ranked(cubes)
    assert all(seam_cost._batch([job]).whole > 0 for job in ranked)
    assert [
        (seam_cost._batch(ranked[:n]).whole, seam_cost._batch(ranked[:n]).trim)
        for n in (3, 4)
    ] == [(60, Decimal("138.2")), (79, Decimal("191.4"))]
    table = seam_cost.cutoff_table()
    assert "| 3, 512³ | 0.25120 | High | 2/8 | 91.5 / 376.6 | 40 / 133 | +1 |" in table
    assert "| 3, 512³ | 4 | line | 30% to 31% | pass fail fail fail |" in table
    assert seam_cost.cutoff_sweep(cubes, 4, "line") == (9, 0, 0)


def test_cutoff_time_tie_is_uncertain_even_with_clear_erl_gain():
    a = budget_case("a", "0.8", "1.0", 100, 2)
    b = budget_case("b", "0.7", "1.0", 100, 1)
    # Equal displayed timers can hide a budget overrun.
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (3, 0, 1)
    # Reversing the selection loses the ERL test even if time could pass.
    a["rows"]["main"]["duplicated_share"] = Decimal("0.6")
    assert seam_cost.cutoff_sweep([a, b], 4, "line") == (3, 0, 0)


def merge_job(name, trim, change, merges=0, switches=0):
    job = budget_case(name, "0.5", trim, 100, change, switches)
    for arm, row in job["rows"].items():
        row["tol4"]["merges"] = 1 + (merges if arm == "line" else 0)
    return job


@pytest.mark.parametrize("field", ["merges", "switches"])
def test_one_job_cannot_cancel_another_local_regression(field):
    jobs = [
        merge_job("a", "1", 2, **{field: 1}),
        merge_job("b", "1", 2, **{field: -1}),
        merge_job("c", "3", 1),
    ]
    # Only a+b can keep both gains inside half the trim time.
    # The original screen excludes a+c only when a adds a switch.
    original = 4 if field == "merges" else 3
    assert seam_cost.merge_budget_summary(jobs, 4, "line") == (
        f"{original} / 0, 1 / 0, 2.0 | 3 / 0, 1 / 0, 2.0 | 1 / 0, 0 / 0, 4.0"
    )


def test_merge_budget_keeps_ambiguous_choices_separate():
    jobs = [merge_job("a", "1", 2, merges=1), merge_job("b", "1", 1)]
    # Only a qualifies alone, but a timer tie is unresolved and a adds a merge.
    assert seam_cost.merge_budget_summary(jobs, 4, "line") == (
        "2 / 0, 0 / 1, 1.0 | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, —"
    )


def test_erl_uncertainty_survives_the_merge_screen():
    jobs = [merge_job("a", "1", 1), merge_job("b", "2", 1)]
    # Only a is within budget. Its ERL gain could be on either side of half.
    assert (
        seam_cost.merge_budget_summary(jobs, 4, "line").split(" | ")
        == ["1 / 2, 0 / 1, 3.0"] * 3
    )
    jobs[0]["rows"]["line"]["tol4"]["merges"] = -1
    with pytest.raises(ValueError, match="merge count"):
        seam_cost.merge_budget_summary(jobs, 4, "line")


def test_scroll3_local_merge_limit_and_pooled_exception():
    jobs = seam_cost._ranked(dict(seam_cost._checked_groups())["3, 512³"])
    merges = [seam_cost._merge_change(c, 4) for c in jobs]
    switches = [seam_cost._batch([c]).switches for c in jobs]
    safe = tuple(i for i in range(8) if merges[i] <= 0 and switches[i] <= 0)
    assert safe == (0, 2, 4, 5, 7)
    assert all(
        change > Decimal("0.01")
        for _, change in seam_cost._penalized_gains(jobs, 4, "line")
    )
    limit = seam_cost._cutoff_result(jobs, safe, 4, "line")
    assert (limit.selected.whole, limit.share) == (89, "47% to 49%")
    assert [merges[i] for i in (0, 4, 6)] == [0, -4, 2]
    pooled = seam_cost._cutoff_result(jobs, (0, 4, 6), 4, "line")
    assert pooled.tests == ("pass",) * 4
    assert (pooled.selected.trim, pooled.selected.whole, pooled.share) == (
        Decimal("164.2"),
        72,
        "50% to 52%",
    )
    assert seam_cost._cutoff_result(jobs, (0, 4, 6, 7), 4, "line").tests[0] == "?"
    assert seam_cost.merge_budget_summary(jobs, 4, "line") == (
        "13 / 0, 3 / 1, 164.2 | 9 / 0, 1 / 1, 164.2 | 0 / 0, 0 / 0, —"
    )


def test_retained_fits_match_explicit_decisions_on_each_prefix():
    # Compare the pending-list shortcut with counting all jobs ranked
    # above and below each candidate. An evicted fit cannot reappear.
    for order in permutations(range(6)):
        for slots in range(4):
            held, seen, winners, missed = set(), set(), set(), set()
            for job in order:
                held.add(job)
                seen.add(job)
                chosen = {i for i in seen if sum(j > i for j in seen) >= 3}
                rejected = {i for i in seen if sum(j < i for j in seen) >= 3}
                missed.update(chosen - winners - held)
                winners = chosen
                held = set(sorted(held - chosen - rejected)[:slots])
            assert winners == {0, 1, 2}
            assert seam_cost._refits(order, slots) == tuple(sorted(missed))


def test_retention_charges_only_discarded_fits_and_allows_immediate_selection():
    jobs = [priority_case("a", "0.5", 1, "1.5"), priority_case("b", "0.5", 1, "1.0")]
    assert seam_cost._refits((0, 1), 0) == (0,)
    assert seam_cost._refits((1, 0), 0) == ()
    # Refitting a gives a tie before rounding. Keeping it saves one second.
    counts = Counter({(0,): 1, (): 1})
    assert seam_cost._retention_summary(jobs, counts) == "1 / 1 | 1 | -0.15 to +0.15"
    assert (
        seam_cost._retention_summary(jobs[::-1], counts) == "2 / 0 | 1 | -0.65 to -0.35"
    )
    reuse = seam_cost._retention_summary(jobs, Counter({(): 2}))
    assert reuse == "2 / 0 | 0 | -1.10 to -0.90"
    assert seam_cost.refit_summary(jobs).endswith(reuse.split(" | ")[-1])


def test_scroll3_slot_limits_and_worst_orders():
    for slots in range(5):
        assert seam_cost._refits(tuple(range(8)), slots) == tuple(range(slots, 4))
        assert seam_cost._refits(tuple(reversed(range(8))), slots) == ()
    table = seam_cost.retention_table()
    assert "| 3, 512³ | High | 1 | 40320 | 39744 / 0 | 3 | +21.75 to +22.85 |" in table
    assert "| 3, 512³ | High | 2 | 40320 | 40320 / 0 | 2 | -41.80 to -40.80 |" in table


def test_discard_bound_keeps_the_expensive_fit_only_in_hindsight():
    jobs = [
        staged(3, 1, "1", "3"),
        staged(3, 1, "3", "1"),
        staged(1, 1, "1", "1"),
        staged(1, 1, "1", "1"),
    ]
    # Two skipped initial fits cost 2 against 4 for full lines.
    # Discarding rank 1 costs 3, while discarding rank 0 costs 1.
    best, rank = seam_cost._discard_bounds(jobs, 1, use_main=False)
    assert best == (Decimal("-1.25"), Decimal("-0.75"))
    assert rank == (Decimal("0.75"), Decimal("1.25"))
    assert seam_cost._discard_bounds(jobs, 1, use_main=True) == (best, best)
    for slots in (-1, 3):
        with pytest.raises(ValueError):
            seam_cost._discard_bounds(jobs, slots, use_main=True)


def _replay_delta(ranked, use_main, refits):
    half = len(ranked) // 2
    full = [job["seconds"]["line"] for job in ranked]
    run = sum(full[:half])
    for i, job in enumerate(ranked):
        if i >= half or i in refits:
            run += (
                job["seconds"]["main"] if use_main else seam_cost._stage_times(job)[0]
            )
    # The selected complete runs cancel against the same timers in full.
    radius = Decimal("0.05") * (2 * half + len(refits))
    return run - sum(full) - radius, run - sum(full) + radius


def test_worst_discard_bounds_against_all_orders_and_retained_subsets():
    for _, cubes in seam_cost._checked_groups():
        high = seam_cost._ranked(cubes)
        half = len(high) // 2
        for slots in range(half + 1):
            refits = {
                seam_cost._refits(p, slots) for p in permutations(range(len(high)))
            }
            for ranked in (high, high[::-1]):
                for use_main in (False, True):
                    best, rank = seam_cost._discard_bounds(
                        ranked, slots, use_main=use_main
                    )
                    gaps = [
                        _replay_delta(ranked, use_main, missed) for missed in refits
                    ]
                    assert rank == (
                        max(lo for lo, _ in gaps),
                        max(hi for _, hi in gaps),
                    )
                    assert best == min(
                        _replay_delta(ranked, use_main, missed)
                        for missed in combinations(range(half), half - slots)
                    )
                    if slots in (0, half):
                        assert best == rank
                    if (use_main and slots == 0) or (not use_main and slots == half):
                        batch = seam_cost.refit_summary(cubes, reverse=ranked != high)
                        assert (
                            seam_cost._interval(rank)
                            == batch.split(" | ")[2 if use_main else 4]
                        )


def test_selective_trim_can_reverse_the_mean_response():
    pairs = {"a": (4.0, 1.0), "b": (1.0, 2.0), "c": (7.0, 7.0)}
    response = seam_cost.trim_response(pairs, {"b", "c"})
    assert response.all_change == Fraction(-2, 3)
    assert response.selected_change == Fraction(1, 3)
    assert response.mean_absolute_gap == 1
    assert seam_cost.trim_response(pairs, set(pairs)) == (
        response.all_change,
        response.all_change,
        0,
    )


def test_omitted_changes_cannot_cancel_in_absolute_gap():
    pairs = {"a": (-2.0, 1.0), "b": (1.0, -2.0)}
    assert seam_cost.trim_response(pairs, set()) == (0, 0, 3)


def test_trim_response_rejects_missing_or_nonfinite_jobs_even_when_skipped():
    with pytest.raises(ValueError):
        seam_cost.trim_response({}, set())
    with pytest.raises(ValueError):
        seam_cost.trim_response({"a": (0.0, 1.0)}, {"missing"})
    for bad in (float("inf"), float("nan")):
        with pytest.raises(ValueError):
            seam_cost.trim_response({"a": (bad, 0.0)}, set())
        with pytest.raises(ValueError):
            seam_cost.trim_response({"a": (0.0, bad)}, set())


def test_trim_coverage_exposes_turnover_hidden_in_equal_net_changes():
    selected = {"a"}
    pairs = {"a": (10.0, 14.0), "b": (10.0, 10.0)}
    assert seam_cost.trim_response(pairs, selected) == (2, 2, 0)
    result = seam_cost.trim_coverage({"a": (4, 0), "b": (6, 6)}, selected)
    assert result.gain_share == Fraction(2, 5)
    assert result.avoided_loss_share == 1
    assert result.disagreement_share == Fraction(3, 4)


def test_trim_coverage_matches_direct_classification_on_weighted_locations():
    jobs = ["a", "a", "b", "b"]
    weights = [0.25, 1.5, 3.0, 2.0]
    for states in product(product([False, True], repeat=2), repeat=4):
        before = {i for i, (u, _) in enumerate(states) if u}
        after = {i for i, (_, v) in enumerate(states) if v}

        def length(indices):
            return sum(weights[i] for i in indices)

        changes = {}
        for job in set(jobs):
            locations = {i for i, name in enumerate(jobs) if name == job}
            changes[job] = (
                length((after - before) & locations),
                length((before - after) & locations),
            )
        for selected in [set(), {"a"}, {"b"}, {"a", "b"}]:
            actual = {
                i
                for i, job in enumerate(jobs)
                if i in (after if job in selected else before)
            }
            r = seam_cost.trim_coverage(changes, selected)
            assert r.full_gain == length(after - before)
            assert r.full_loss == length(before - after)
            assert r.kept_gain == length(actual - before)
            assert r.kept_loss == length(before - actual)
            assert r.foregone_gain == length(after - actual)
            assert r.avoided_loss == length(actual - after)
            assert r.disagreement == length(actual ^ after)
            assert (r.gain_share is None) == (after <= before)
            assert (r.avoided_loss_share is None) == (before <= after)
            assert (r.disagreement_share is None) == (before == after)


def test_trim_coverage_rejects_invalid_transitions_even_if_skipped():
    with pytest.raises(ValueError):
        seam_cost.trim_coverage({}, set())
    with pytest.raises(ValueError):
        seam_cost.trim_coverage({"a": (1, 0)}, {"b"})
    for bad in [-1.0, float("inf"), float("nan"), True]:
        for pair in [(bad, 0.0), (0.0, bad)]:
            with pytest.raises(ValueError):
                seam_cost.trim_coverage({"a": pair}, set())


def test_repeat_cost_enumerates_all_main_timer_choices():
    for _, cubes in seam_cost._checked_groups():
        high = seam_cost._ranked(cubes)
        for ranked in (high, high[::-1]):
            half = len(ranked) // 2
            earlier = [
                {**c, "seconds": {**c["seconds"], "main": c["previous_main_seconds"]}}
                for c in ranked
            ]
            for slots in range(half + 1):
                current, previous, either = seam_cost._repeat_bounds(ranked, slots)
                assert (
                    current
                    == seam_cost._discard_bounds(ranked, slots, use_main=True)[1]
                )
                assert (
                    previous
                    == seam_cost._discard_bounds(earlier, slots, use_main=True)[1]
                )
                # Winners arrive first. Retained winners use only their line totals.
                missed = seam_cost._refits(tuple(range(len(ranked))), slots)
                gaps = [
                    _replay_delta(choice, True, missed)
                    for choice in product(*zip(ranked, earlier, strict=True))
                ]
                assert either == (min(lo for lo, _ in gaps), max(hi for _, hi in gaps))


@pytest.mark.parametrize(
    "damage", ["set", "cube", "size", "block", "rows", "problems", "reproduced"]
)
def test_repeat_requires_matched_main(damage):
    job = dict(seam_cost._checked_groups())["3, 512³"][0]
    prior = {**job, damage: "changed"}
    if damage == "rows":
        prior["rows"] = {"main": {}}
    elif damage == "reproduced":
        prior["reproduced"] = False
    with pytest.raises(ValueError, match="changed main"):
        seam_cost._previous_main(job, prior)


@pytest.mark.parametrize(
    "seconds", [Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]
)
def test_repeat_requires_valid_timers(seconds):
    job = dict(seam_cost._checked_groups())["3, 512³"][0]
    bad = {**job, "seconds": {"main": seconds}}
    for current, previous in ((job, bad), (bad, job)):
        with pytest.raises(ValueError, match="invalid main timing"):
            seam_cost._previous_main(current, previous)


def test_two_slot_cost_in_filing_matches_six_charges():
    jobs = seam_cost._ranked(dict(seam_cost._checked_groups())["3, 512³"])
    assert seam_cost._seconds(jobs[2:], "main") == Decimal("438.7")
    assert sum(c["previous_main_seconds"] for c in jobs[2:]) == Decimal("463.3")
    assert seam_cost._seconds(jobs[4:], "line") == Decimal("462.9")
    _, previous, either = seam_cost._repeat_bounds(jobs, 2)
    _, _, three = seam_cost._repeat_bounds(jobs, 3)
    draft = seam_cost.SOURCE.parents[1] / "docs/PRIZE_FILING_2026-12_DRAFT.md"
    text = " ".join(draft.read_text(encoding="utf-8").split())
    assert previous[0] < 0 < previous[1] and either[0] < 0 < either[1]
    assert (
        f"{-previous[0]:.1f}-second saving and a {previous[1]:.1f}-second loss" in text
    )
    assert (
        f"{-either[0]:.2f}-second saving through a {either[1]:.2f}-second loss" in text
    )
    assert f"at least {-three[1]:.2f} seconds before ranking" in text


def test_direction_bounds_keep_each_trim_pair_together():
    # Both uniform directions give zero mean. Mixed directions do not.
    forward = {"a": (1.0, 3.0), "b": (4.0, 2.0)}
    reverse = {"b": (10.0, 13.0), "a": (14.0, 11.0)}
    for selected in (set(), {"a"}, {"b"}, set(forward)):
        observed = []
        for sources in product((forward, reverse), repeat=2):
            pairs = {
                job: source[job] for job, source in zip(forward, sources, strict=True)
            }
            observed.append(seam_cost.trim_response(pairs, selected))
        lo, hi = seam_cost.trim_response_bounds(forward, reverse, selected)
        assert lo == tuple(map(min, zip(*observed, strict=True)))
        assert hi == tuple(map(max, zip(*observed, strict=True)))
        assert (lo.all_change, hi.all_change) == (Fraction(-5, 2), Fraction(5, 2))
    # Zero is inside the signed interval, but neither direction is zero.
    lo, hi = seam_cost.trim_response_bounds(forward, reverse, {"a"})
    assert (lo.mean_absolute_gap, hi.mean_absolute_gap) == (1, Fraction(3, 2))


def test_direction_bounds_reject_unpaired_or_invalid_jobs():
    pair = {"a": (1.0, 2.0)}
    for x, y, selected in [
        ({}, {}, set()),
        (pair, {"b": (1.0, 2.0)}, set()),
        (pair, pair, {"b"}),
        (pair, {"a": (float("nan"), 1.0)}, set()),
        ({"a": (0.0, float("inf"))}, pair, set()),
    ]:
        with pytest.raises(ValueError):
            seam_cost.trim_response_bounds(x, y, selected)


# --- review of #1308: the reverse direction is checked as the forward one is ---


def test_direction_bounds_reject_a_nonfinite_reverse_change():
    pair = {"a": (1.0, 2.0)}
    for value in (float("inf"), float("-inf"), float("nan")):
        with pytest.raises(ValueError, match="finite"):
            seam_cost.trim_response_bounds(pair, {"a": (value, 1.0)}, set())


def test_eviction_uses_times_only_for_pending_fits_and_breaks_ties_by_rank():
    order = (0, 1, 2, 3)
    assert seam_cost._refits(order, 1, initial=[Decimal(1)] * 4) == (1,)
    # Evict the faster winner. A slow late loser cannot displace a settled job.
    times = list(map(Decimal, [1, 3, 9, 10]))
    assert seam_cost._refits(order, 1, initial=times) == (0,)


def _prefix_refits(order, times):
    half = len(order) // 2
    seen, held, selected, missed = set(), set(), set(), set()
    for j in order:
        seen.add(j)
        held.add(j)
        winners = {i for i in seen if sum(k > i for k in seen) >= half}
        losers = {i for i in seen if sum(k < i for k in seen) >= half}
        missed.update(winners - selected - held)
        selected = winners
        held = set(sorted(held - winners - losers, key=lambda i: (-times[i], i))[:2])
    assert selected == set(range(half))
    return tuple(sorted(missed))


def test_timed_eviction_matches_prefixes_and_all_timing_choices():
    for _, cubes in seam_cost._checked_groups():
        high = seam_cost._ranked(cubes)
        for jobs in (high, high[::-1]):
            times = [
                c["checks"]["line"]["seconds"]["fit_stitch_and_write"] for c in jobs
            ]
            pairs = set()
            for order in permutations(range(len(jobs))):
                timed = seam_cost._refits(order, 2, initial=times)
                assert timed == _prefix_refits(order, times)
                pairs.add((timed, seam_cost._refits(order, 2)))

            earlier = [
                {**c, "seconds": {**c["seconds"], "main": c["previous_main_seconds"]}}
                for c in jobs
            ]
            choices = list(product(*zip(jobs, earlier, strict=True)))
            for timed, rank in pairs:
                gaps = [_replay_delta(j, True, timed) for j in choices]
                assert seam_cost._reprice(jobs, timed)[2] == (
                    min(lo for lo, _ in gaps),
                    max(hi for _, hi in gaps),
                )
                deltas = [
                    sum(j[i]["seconds"]["main"] for i in timed)
                    - sum(j[i]["seconds"]["main"] for i in rank)
                    for j in choices
                ]
                radius = Decimal("0.05") * len(set(timed) ^ set(rank))
                assert seam_cost._paired_refit_bounds(jobs, timed, rank) == (
                    min(deltas) - radius,
                    max(deltas) + radius,
                )


def test_timed_eviction_can_keep_two_losers():
    # With two slots, both early winners can lose to slow preparations.
    order = (0, 1, 4, 5, 2, 3, 6, 7)
    times = list(map(Decimal, [1, 2, 3, 4, 8, 9, 5, 6]))
    assert seam_cost._refits(order, 2) == ()
    assert seam_cost._refits(order, 2, initial=times) == (0, 1)


# --- review of #1367: the eviction table's counts, and no credit for a tie ---
def _recount_eviction_rows(jobs):
    half = len(jobs) // 2
    times = [c["checks"]["line"]["seconds"]["fit_stitch_and_write"] for c in jobs]
    pairs = [
        (seam_cost._refits(p, 2), seam_cost._refits(p, 2, initial=times))
        for p in permutations(range(len(jobs)))
    ]
    rows = []
    for policy in (0, 1):
        missed = [pair[policy] for pair in pairs]
        prices = {m: seam_cost._reprice(jobs, m)[2] for m in set(missed)}
        gaps = [prices[m] for m in missed]
        counts = " / ".join(
            str(sum(len(m) == k for m in missed)) for k in range(half + 1)
        )
        saving = sum(hi < 0 for _, hi in gaps)
        worst = max(lo for lo, _ in gaps), max(hi for _, hi in gaps)
        rows.append(f"{counts} | {saving:,} | {seam_cost._interval(worst)}")
    changes = Counter()
    for rank, timed in pairs:
        lo, hi = seam_cost._paired_refit_bounds(jobs, timed, rank)
        kind = (
            "same" if rank == timed else "less" if hi < 0 else "more" if lo > 0 else "?"
        )
        changes[kind] += 1
    rows.append(" / ".join(f"{changes[k]:,}" for k in ("less", "same", "?", "more")))
    return rows


def test_eviction_table_recounts_every_order_for_both_rankings():
    expected = []
    for label, cubes in seam_cost._checked_groups():
        high = seam_cost._ranked(cubes)
        for side, jobs in (("High", high), ("Low", high[::-1])):
            rank, timed, changes = _recount_eviction_rows(jobs)
            expected.append(f"| {label} | {side} | Rank | {rank} | — |")
            expected.append(f"| {label} | {side} | Time | {timed} | {changes} |")
    assert seam_cost.eviction_table().splitlines()[2:] == expected


def test_eviction_rows_give_no_credit_for_a_tie(monkeypatch):
    jobs = seam_cost._ranked(list(seam_cost._checked_groups())[2][1])
    times = [c["checks"]["line"]["seconds"]["fit_stitch_and_write"] for c in jobs]
    orders = list(permutations(range(len(jobs))))
    same = sum(
        seam_cost._refits(p, 2) == seam_cost._refits(p, 2, initial=times)
        for p in orders
    )
    assert 0 < same < len(orders)
    # A change whose bounds touch zero is unresolved, in either direction.
    for bounds in ((Decimal(-1), Decimal(0)), (Decimal(0), Decimal(1))):
        monkeypatch.setattr(seam_cost, "_paired_refit_bounds", lambda *a, b=bounds: b)
        assert seam_cost._eviction_rows(jobs)[2] == (
            f"0 / {same:,} / {len(orders) - same:,} / 0"
        )
    # An order whose upper bound is exactly zero saves nothing for certain.
    tie = (Decimal(0), Decimal(0), (Decimal(-1), Decimal(0)))
    monkeypatch.setattr(seam_cost, "_reprice", lambda *a: tie)
    for row in seam_cost._eviction_rows(jobs)[:2]:
        assert row.split(" | ")[1] == "0"


def test_switch_budget_keeps_untrimmed_jobs_in_both_totals():
    a = merge_job("a", "1", 2)
    b = merge_job("b", "2", 1)
    for job in [a, b]:
        job["rows"]["main"]["written"] = 100
        job["rows"]["line"]["written"] = 50
    # Trimming a alone meets the count, crossing, ERL and time tests.
    assert seam_cost._cutoff_result([a, b], (0,), 4, "line").tests == ("pass",) * 4
    assert switch_share_change([a, b], ()) == 0
    assert switch_share_change([a, b], (0,)) == Fraction(2, 150) - Fraction(2, 200)
    assert switch_share_change([a, b], (0, 1)) == Fraction(2, 100) - Fraction(2, 200)
    # A lower count can still have a higher share. Use the entire batch.
    a["rows"]["line"].update(switches=0, written=1)
    b["rows"]["line"].update(switches=1, written=98)
    assert switch_share_change([a, b], (0,)) < 0
    assert switch_share_change([a, b], (0, 1)) == Fraction(1, 99) - Fraction(2, 200)
    b["rows"]["line"]["written"] = 99
    assert switch_share_change([a, b], (0, 1)) == 0


def test_switch_budget_rejects_bad_counts_and_selection():
    case: dict = {
        "rows": {
            "main": {"switches": 1, "written": 5},
            "line": {"switches": 0, "written": 0},
        }
    }
    assert switch_share_change([case], (0,)) is None
    for indices in [(0, 0), (-1,), (1,), (False,)]:
        with pytest.raises(ValueError, match="indices"):
            switch_share_change([case], indices)
    for n, d in [(1, 0), (0, -1), (-1, 5), (True, 5), (0, True), (1, 2.0)]:
        case["rows"]["line"].update(switches=n, written=d)
        with pytest.raises(ValueError, match="counts"):
            switch_share_change([case], (0,))


def test_switch_budget_compares_before_rounding_and_pools_empty_cubes():
    n = 2**60
    empty = {"switches": 0, "written": 0}
    case = {
        "rows": {
            "main": {"switches": 1, "written": n},
            "line": {"switches": 1, "written": n - 1},
        }
    }
    zero = {"rows": {"main": empty, "line": case["rows"]["line"]}}
    assert switch_share_change([zero], (0,)) is None
    assert switch_share_change([zero, case], (1,)) == Fraction(1, n * (n - 1))
    del case["rows"]["line"]["written"]
    with pytest.raises(ValueError, match="counts"):
        switch_share_change([case], (0,))


def omission_job(name, trim="1", gain=1, **changes):
    job = merge_job(name, trim, gain, **changes)
    for row in job["rows"].values():
        row["written"] = 100
    return job


def test_rejected_trim_keeps_sunk_time_and_both_references():
    jobs = [omission_job("a", "4"), omission_job("b"), omission_job("c")]
    cases = trim_omissions(jobs, (2, 0), 4, "line")
    assert set(cases) == {None, 0, 2}
    assert cases[None].verdict(half_time=False, limit_share=True) == "pass"
    assert cases[0].seconds == 5
    assert cases[0].time_test == "fail"
    assert cases[0].whole_gain == 1
    assert cases[0].whole_test == cases[0].erl_test == "fail"
    assert cases[0].verdict(half_time=False, limit_share=False) == "fail"
    assert trim_omissions(jobs, (), 4, "line") == {
        None: trim_omissions(jobs, (1,), 4, "line")[1]._replace(seconds=Decimal(0))
    }


@pytest.mark.parametrize("field", ["merges", "switches"])
def test_rejecting_a_trim_can_expose_a_pooled_regression(field):
    jobs = [
        omission_job("a", **{field: 1}),
        omission_job("b", **{field: -1}),
        omission_job("c"),
        omission_job("d", "5"),
    ]
    cases = trim_omissions(jobs, (0, 1, 2), 4, "line")
    assert cases[None].verdict(half_time=True, limit_share=False) == "pass"
    assert cases[1].whole_test == "pass"
    assert cases[1].erl_test == "?"
    assert cases[1].verdict(half_time=True, limit_share=False) == "fail"
    assert cases[0].verdict(half_time=True, limit_share=False) == "?"


def test_omission_can_raise_the_share_with_constant_switch_count():
    jobs = [omission_job("a"), omission_job("b"), omission_job("c")]
    jobs[0]["rows"]["line"]["written"] = 50
    jobs[1]["rows"]["line"]["written"] = 150
    cases = trim_omissions(jobs, (0, 1, 2), 4, "line")
    assert cases[None].switch_share_change == 0
    assert cases[1].switch_share_change == Fraction(3, 250) - Fraction(3, 300)
    assert cases[1].verdict(half_time=False, limit_share=False) == "pass"
    assert cases[1].verdict(half_time=False, limit_share=True) == "fail"
    assert cases[1].verdict(half_time=True, limit_share=False) == "fail"


def test_omission_requires_valid_schedule_and_outputs():
    job = omission_job("a")
    for indices in [(0, 0), (-1,), (True,), (None,)]:
        with pytest.raises(ValueError, match="indices"):
            trim_omissions([job], indices, 4, "line")
    for row in job["rows"].values():
        row.update(written=0, switches=0)
    with pytest.raises(ValueError, match="empty pooled output"):
        trim_omissions([job], (0,), 4, "line")
