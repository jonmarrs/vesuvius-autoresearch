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


@pytest.mark.parametrize("name", ["SOURCE", "GATE"])
def test_changed_source_is_refused(tmp_path, monkeypatch, name):
    record = tmp_path / "changed.json"
    record.write_bytes(getattr(seam_cost, name).read_bytes() + b"\n")
    monkeypatch.setattr(seam_cost, name, record)
    with pytest.raises(ValueError, match="registered"):
        seam_cost.table()
