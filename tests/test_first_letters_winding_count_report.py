"""The finding-147 report states its record's numbers, and the record's verdict follows the registered rule."""

import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "reports/first_letters_winding_count.json").read_text())
FLAT = " ".join((ROOT / "reports/first_letters_winding_count.md").read_text().split())
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
REGISTRATION = (ROOT / RECORD["registration"]).read_text()
SCROLLS = RECORD["scrolls"]
ELIGIBLE = [
    "PHerc0125",
    "PHerc0191",
    "PHerc0211",
    "PHerc0257",
    "PHerc0800",
    "PHerc0813",
    "PHerc0826",
]


def _num(x: float) -> str:
    return (str(int(x)) if float(x).is_integer() else str(x)).replace("-", "−")


def test_the_record_is_finding_147s_and_names_no_home_path():
    assert RECORD["finding"] == 147 and RECORD["registration_commit"] == "2382082a"
    assert "/home/" not in json.dumps(RECORD)
    assert set(SCROLLS) == {*ELIGIBLE, "PHerc0343"}
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    # outer_sheets.py is the one the registration pinned, unchanged
    assert (
        RECORD["scripts_sha256"]["repro/first_letters/eligible_band/outer_sheets.py"]
        in REGISTRATION
    )


def test_each_scroll_ran_on_its_registered_slice_and_axis():
    for scroll, s in SCROLLS.items():
        name = f"| PHerc. {'343 (control)' if scroll == 'PHerc0343' else scroll[5:]} |"
        (row,) = [line for line in REGISTRATION.splitlines() if line.startswith(name)]
        cells = [c.strip() for c in row.split("|")[1:-1]]
        assert cells[2] == str(int(s["z_working"])), (scroll, cells)
        assert cells[4] == f"`{s['axis_sha256']}`", (scroll, cells)


def test_estimate_and_reference_follow_from_the_windings():
    for scroll, s in SCROLLS.items():
        ws = {int(k[1:]): v for k, v in s["windings"].items() if v}
        top = [
            k + v["sheet_runs_beyond_median"]
            for k, v in ws.items()
            if v["sheet_runs_beyond_median"] >= 1
        ]
        assert s["reference_outermost_sheet_index_median"] == float(np.median(top)), (
            scroll
        )
        assert s["reference_windings_used"] == len(top), scroll
        assert s["estimate_minus_reference"] == s[
            "estimate_runs_from_axis_median"
        ] - float(np.median(top)), scroll
        assert s["within_margin"] == (abs(s["estimate_minus_reference"]) <= 10), scroll


def test_the_verdict_follows_the_registered_rule():
    k = sum(SCROLLS[s]["within_margin"] for s in ELIGIBLE)
    assert RECORD["eligible_within_margin"] == k
    assert RECORD["verdict"] == (
        "ESTIMATE_WITHIN_MARGIN"
        if k >= 6
        else "ESTIMATE_PARTLY"
        if k >= 4
        else "ESTIMATE_FAILS"
    )
    assert (
        RECORD["control_PHerc0343_within_margin"]
        == SCROLLS["PHerc0343"]["within_margin"]
    )
    assert RECORD["prediction_held"] == (RECORD["verdict"] == "ESTIMATE_PARTLY")
    assert RECORD["reproduction_check"]["result"] == "REPRODUCED"


def test_the_post_hoc_numbers_are_leave_one_out():
    loo = RECORD["post_hoc_not_registered"]["leave_one_out"]
    for scroll, v in loo.items():
        others = [SCROLLS[m]["reference_outermost_sheet_index_median"] / SCROLLS[m]["estimate_runs_from_axis_median"]
                  for m in SCROLLS if m != scroll]  # fmt: skip
        assert v["ratio_from_the_other_7"] == round(float(np.median(others)), 4), scroll
    assert RECORD["post_hoc_not_registered"]["within_10"] == sum(
        abs(v["off"]) <= 10 for v in loo.values()
    )


def test_the_report_states_the_numbers():
    assert (
        f"**Verdict `{RECORD['verdict']}`**, against the prediction `ESTIMATE_PARTLY`:"
        in FLAT
    )
    assert "2382082a" in FLAT and RECORD["registration"] in FLAT
    for scroll, s in SCROLLS.items():
        name = f"PHerc. {scroll[5:] if scroll != 'PHerc0343' else '343'}"
        row = next(
            line for line in FLAT.split("| " + name)[1:] if "(" in line.split("|")[3]
        )
        cells = [c.strip() for c in row.split("|")[1:6]]
        assert cells[2].startswith(_num(s["estimate_runs_from_axis_median"]) + " ("), (
            scroll,
            cells,
        )
        assert cells[3] == f"{_num(s['reference_outermost_sheet_index_median'])} ({s['reference_windings_used']})", (scroll, cells)  # fmt: skip
        assert cells[4] == _num(s["estimate_minus_reference"]), (scroll, cells)
    post = RECORD["post_hoc_not_registered"]
    assert f"{post['within_10']} of 8 within 10 windings" in FLAT
    assert "first_letters_winding_count.md" in STRATEGY and "finding 147" in STRATEGY
    assert f"within 10 on {post['within_10']} of 8" in STRATEGY


def test_the_full_resolution_check_is_stated_as_recorded():
    full = RECORD["post_hoc_not_registered"]["full_resolution_check"]
    mid, first = full["by_slice"]
    assert (mid["z_working"], first["z_working"]) == (8400, 7800)
    for s in (mid, first):
        # every chunk the rays cross is on disk or shows no sheet at level 1, and the slice's layer is complete
        assert s["ray_chunks_not_on_disk_with_level1_sheet"] == 0, s["z_working"]
        assert s["level0_layer"] == s["z_working"] // 192, s["z_working"]
        assert s["level1_sheet_with_full_resolution_sheet_in_its_block"] == 1.0
        assert s["full_resolution_sheet_outside_level1_sheet_on_level1_nodata"] > 0.5
    fetched = sum(s["level0_layer_chunks_fetched_for_this_check"] for s in (mid, first))
    assert f"first completed from the server ({fetched} chunks)" in FLAT

    def runs(s: dict, key: str) -> int:
        return int(s[f"runs_{key}_median"])

    def ref(s: dict) -> str:
        r = int(s["reference_outermost_sheet_index_median"])
        return f"{r} ({s['reference_windings_used']} windings; D = {_num(s['estimate_minus_reference'])})"

    lo, hi = (int(x) for x in mid["runs_full_resolution_p10_p90"])
    assert (
        f"At the band's middle slice, z {mid['z_working']}, the same 360 rays cross {runs(mid, 'full_resolution')} "
        f"sheet runs at full resolution (p10 to p90: {lo} to {hi}) and {runs(mid, 'level1')} on the level-1 "
        f"distance field, against the default fit's outermost index of {ref(mid)}"
    ) in FLAT
    assert (
        f"At z {first['z_working']}, the slice first checked, they cross {runs(first, 'full_resolution')} and "
        f"{runs(first, 'level1')}, against {ref(first)}"
    ) in FLAT
    assert (
        "Counted only where the distance field has data, the full-resolution rays cross "
        f"{runs(mid, 'full_resolution_where_level1_has_data')} and "
        f"{runs(first, 'full_resolution_where_level1_has_data')}."
    ) in FLAT
    added = max(
        runs(s, k) - runs(s, "level1")
        for s in (mid, first)
        for k in ("full_resolution", "full_resolution_where_level1_has_data")
    )
    short = sorted(-int(s["estimate_minus_reference"]) for s in (mid, first))
    assert added == 1
    assert f"adds at most one run of the {short[0]} to {short[-1]} missing" in FLAT
    assert "counting at full resolution adds at most one run on the one band" in FLAT
