"""Finding 163's report says what its record holds."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "reports/band_reads_v5.json").read_text())
REPORT = " ".join((ROOT / "reports/band_reads_v5.md").read_text().split())
SCROLLS = RECORD["scrolls"]


def test_every_scroll_was_placed_and_read_whole():
    windings = {"PHerc0125": 98, "PHerc0257": 104, "PHerc0813": 110, "PHerc0191": 115}  # the registration's  # fmt: skip
    assert {k: v["windings"] for k, v in SCROLLS.items()} == windings
    assert all(v["state"] == "READ" for v in SCROLLS.values())
    assert all(v["place"]["matched"] == v["place"]["measured"] for v in SCROLLS.values())  # fmt: skip
    misses = [v["place"]["miss_median"] for v in SCROLLS.values()]
    assert f"median miss of {min(misses)} to {max(misses)} voxels" in REPORT


def test_the_table():
    for k, v in SCROLLS.items():
        g, ink = v["glyph"], v["share_at_half_or_more"]
        row = (
            f"| PHerc. {k[5:]} | {v['windings']} | {v['windows']['reading']} | {v['windows_above_every_reversed_one']} "
            f"| {g['reading']['largest']:.3f} / {g['reversed']['largest']:.3f} "
            f"| {ink['reading']['median']:.1%} / {ink['reversed']['median']:.1%} "
            f"| {v['map_r_with_studio_old_volume']['median']:.3f} |"
        )
        assert row in REPORT, row


def test_the_totals_and_the_registration():
    finder = sum(v["its_own_finder_prefers_the_reading_order"] for v in SCROLLS.values())  # fmt: skip
    assert f"on {finder} of {sum(v['windings'] for v in SCROLLS.values())} windings" in REPORT  # fmt: skip
    assert f"commit `{RECORD['registration_commit']}`" in REPORT
    assert (ROOT / RECORD["registration"]).exists()


def test_a_record_without_places():
    """No tile, window or winding of an eligible scroll is named in what is published."""
    text = json.dumps(RECORD)
    assert '"rows"' not in text and '"x0"' not in text and '"w0' not in text
