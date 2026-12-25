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


def test_frozen_table_matches_report():
    report = seam_cost.SOURCE.with_name("afv_generator_seam_cost.md")
    assert seam_cost.table() in report.read_text(encoding="utf-8")


def test_changed_source_is_refused(tmp_path, monkeypatch):
    record = tmp_path / "changed.json"
    record.write_bytes(seam_cost.SOURCE.read_bytes() + b"\n")
    monkeypatch.setattr(seam_cost, "SOURCE", record)
    with pytest.raises(ValueError, match="registered"):
        seam_cost.table()
