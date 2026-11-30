"""The finding-141 report states its record's numbers and the verdicts its registered rules give."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "repro" / "first_letters" / "pherc0211_control"
sys.path.insert(0, str(CONTROL))

import axis_tolerance as at  # noqa: E402
import wrong_hand as f137  # noqa: E402

REPORT = (ROOT / "reports/first_letters_0211_axis_tolerance.md").read_text()
FLAT = " ".join(REPORT.split())
RECORD = json.loads(
    (ROOT / "reports/first_letters_0211_axis_tolerance.json").read_text()
)
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
ARMS = RECORD["arms"]
NAMES = ("long", "cross")


def _signed(x: float) -> str:
    return f"+{x}" if x > 0 else str(x).replace("-", "−")


def _reg(arm):
    return ARMS[arm]["compare"]["registered"]


def test_the_record_is_finding_141s_and_names_no_home_path():
    assert RECORD["finding"] == 141 and RECORD["registration_commit"] == "54f8ac8f"
    assert (ROOT / RECORD["registration"]).exists()
    assert "/home/" not in json.dumps(RECORD)
    assert all(g["exit"] == 0 for g in RECORD["steps"]["top"].values())
    for arm, shift in zip(NAMES, ([104, 509], [333, -68]), strict=True):
        a = ARMS[arm]
        assert a["shift_dy_dx"] == shift
        assert all(g["exit"] == 0 for g in a["gates"].values()), arm
        assert a["fit"]["exit"] == 0 and a["fit"]["steps"] == 30000
        assert a["fit"]["seconds"] == a["gates"]["fit"]["seconds"]
        assert a["compare"]["f124_reproduced"] is True
        assert a["compare"]["arms"]["wrong"]["windings"] == a["choose"]["chosen"]
        assert a["compare"]["arms"]["right"]["windings"] == [
            "w033",
            "w034",
            "w035",
            "w036",
        ]


def test_the_verdicts_follow_the_registered_rules():
    verdicts = {}
    for arm in NAMES:
        c = ARMS[arm]["compare"]
        v = at.arm_verdict(
            f137.verdict(
                c["registered"]["right"], c["registered"]["wrong"], c["f124_reproduced"]
            )
        )
        assert v == c["verdict"] == RECORD["summary"]["arms"][arm]["verdict"]
        verdicts[arm] = v
        g = ARMS[arm]["geometry"]
        line = at.outer_verdict(g["published_axis_fit"], g["shifted_fit"])
        assert (
            line
            == g["outer_verdict"]
            == RECORD["summary"]["arms"][arm]["outer_verdict"]
            == "OUTER_WINDINGS_HOLD"
        )
        a = c["arms"]["wrong"]
        assert f137.sampled_along_the_winner(
            a["normal_cosine_median"], a["flipped"]
        ) and all(a["flipped"])
    assert verdicts == {"long": "AXIS_READS_ALIKE", "cross": "AXIS_READS_PARTLY"}
    v = at.summary(verdicts["long"], verdicts["cross"])
    assert (
        v
        == RECORD["verdict"]
        == RECORD["summary"]["verdict"]
        == "TOLERATES_15_SHEETS_PARTLY"
    )
    assert (
        f"**Verdict `{v}`**, by the registered table, as predicted (low confidence)"
        in FLAT
    )
    cos = [
        x
        for arm in NAMES
        for x in ARMS[arm]["compare"]["arms"]["wrong"]["normal_cosine_median"]
    ]
    cos += ARMS["long"]["compare"]["arms"]["right"]["normal_cosine_median"]
    assert f"median cosines {_signed(max(cos))} to {_signed(min(cos))}" in FLAT


def test_the_registered_tables_are_the_records():
    own = {
        arm: ARMS[arm]["compare"]["described"]["each_arm_on_its_own_cells"]
        for arm in NAMES
    }
    assert f"of {ARMS['long']['compare']['mask_cells']:,}" in FLAT
    r = _reg("long")["right"]
    assert _reg("cross")["right"] == r
    row = (
        f"| right (finding 121's) | w033, w034, w035, w036 | {own['long']['right']['cells']:,} | {r['cell_share']} | "
        f"{r['r']} | {_signed(r['control_wrong_side'])} | {r['control_slid']['largest_absolute']} | |"
    )
    assert row in REPORT, row
    for arm, label in (("long", "long, 520 voxels"), ("cross", "cross, 340 voxels")):
        g = _reg(arm)["wrong"]
        wind = ", ".join(ARMS[arm]["choose"]["chosen"])
        row = (
            f"| {label} | {wind} | {own[arm]['wrong']['cells']:,} | {g['cell_share']} | {g['r']} | "
            f"{_signed(g['control_wrong_side'])} | {g['control_slid']['largest_absolute']} | "
            f"`{ARMS[arm]['compare']['verdict']}` |"
        )
        assert row in REPORT, row
    need_r = round(r["r"] - f137.MARGIN, 4)
    need_share = round(f137.SHARE_ALIKE * r["cell_share"], 4)
    lw, cw = _reg("long")["wrong"], _reg("cross")["wrong"]
    assert (
        f"| alike: r at least the right arm's minus 0.05 | {need_r} | {lw['r']} | {cw['r']} |"
        in REPORT
    )
    assert (
        f"| alike: cell share at least 0.8 of the right arm's | {need_share} | {lw['cell_share']} | "
        f"**{cw['cell_share']}** |"
    ) in REPORT
    ratio = {
        arm: round(
            f137.RATIO
            * max(
                abs(_reg(arm)["wrong"]["control_wrong_side"]),
                _reg(arm)["wrong"]["control_slid"]["largest_absolute"],
            ),
            4,
        )
        for arm in NAMES
    }
    assert (
        f"| {ratio['long']} (long), {ratio['cross']} (cross) | {lw['r']} | {cw['r']} |"
        in REPORT
    )
    assert lw["cell_share"] >= need_share > cw["cell_share"]
    assert f"by {round(need_share - cw['cell_share'], 4)} of cell share" in FLAT


def test_the_geometric_table_and_bins_are_the_records():
    pub = ARMS["long"]["geometry"]["published_axis_fit"]
    assert ARMS["cross"]["geometry"]["published_axis_fit"] == pub
    assert (
        f"| published axis (finding 119) | {pub['outer_windings']} | {pub['outer_excess_median']} | |"
        in REPORT
    )
    for arm in NAMES:
        s = ARMS[arm]["geometry"]["shifted_fit"]
        assert (
            f"| {arm} | {s['outer_windings']} | {s['outer_excess_median']} | `OUTER_WINDINGS_HOLD` |"
            in REPORT
        )
    assert f"{round(pub['outer_excess_median'] - at.OUTER_MARGIN, 4)} or above" in FLAT
    labels = {
        "0-500": "0 to 500",
        "500-1000": "500 to 1,000",
        "1000-1500": "1,000 to 1,500",
        "1500-": "beyond 1,500",
    }
    for key, label in labels.items():
        cells = [pub["bins"][key]] + [
            ARMS[a]["geometry"]["shifted_fit"]["bins"][key] for a in NAMES
        ]
        excess = [
            "0" if c["excess_median"] == 0 else str(c["excess_median"]) for c in cells
        ]
        unit = " windings" if key == "0-500" else ""  # the first row names the unit
        row = (
            f"| {label} | {cells[0]['windings']}{unit}, {excess[0]} | {cells[1]['windings']}, {excess[1]} | "
            f"{cells[2]['windings']}, {excess[2]} |"
        )
        assert row in REPORT, row


def test_the_described_numbers_are_the_records():
    for arm in NAMES:
        b = ARMS[arm]["between"]
        sheets = [
            b["by_z"][z]["sheets"] for z in ("7700", "8000", "8400", "8800", "9100")
        ]
        assert (
            f"{arm} " + ", ".join(map(str, sheets)) in FLAT
            and b["sheets_median"] == 15.0
        )
    reach = {a: ARMS[a]["choose"]["described"] for a in NAMES}
    assert (
        f"long {reach['long']['winner_points_within_2_of_any_winding']} and "
        f"{reach['long']['winner_points_within_accept_of_any_winding']}, cross "
        f"{reach['cross']['winner_points_within_2_of_any_winding']} and "
        f"{reach['cross']['winner_points_within_accept_of_any_winding']}, against 0.2616 and 0.8189"
    ) in FLAT
    for arm in NAMES:
        pts = list(ARMS[arm]["choose"]["points_within_accept"].items())
        listed = (
            ", ".join(f"{p:,}" for _, p in pts[:3])
            + f" and {pts[3][1]:,} (the fifth, {pts[4][0]}, {pts[4][1]:,})"
        )
        assert listed in FLAT, arm
        d = ARMS[arm]["compare"]["described"]
        by = d["by_winding"]["wrong"]
        assert (
            sum(v["cells"] for v in by.values())
            == d["each_arm_on_its_own_cells"]["wrong"]["cells"]
        )
        for wnd, v in by.items():
            assert f"| {arm} | {wnd} | {v['cells']:,} | {v['r']} |" in REPORT
        for wnd, s in ARMS[arm]["snap_report"].items():
            row = (
                f"| {arm} | {wnd} | {s['median_abs_off']:.2f} | {s['p90_abs_off']:.2f} | "
                f"{s['frac_already_on']:.3f} | {s['frac_rejected']:.3f} |"
            )
            assert row in REPORT, row
    by = ARMS["cross"]["compare"]["described"]["by_winding"]["wrong"]
    top2 = sorted((v["cells"] for v in by.values()), reverse=True)[:2]
    assert round(sum(top2) / sum(v["cells"] for v in by.values()), 2) == 0.75
    lc = ARMS["long"]["compare"]["described"]["both_arms_on_their_common_cells"]
    cc = ARMS["cross"]["compare"]["described"]["both_arms_on_their_common_cells"]
    assert (
        f"Long and right share {lc['cells']:,} cells (share {lc['cell_share']}): r {lc['wrong']['r']} and "
        f"{lc['right']['r']}"
    ) in FLAT
    assert (
        f"Cross and right share {cc['cells']:,} ({cc['cell_share']}): r {cc['wrong']['r']} and "
        f"{cc['right']['r']}"
    ) in FLAT
    only = [
        ARMS[a]["compare"]["described"]["only_the_wrong_arm_reaches"] for a in NAMES
    ]
    assert f"reaches {only[0]} (long) and {only[1]} (cross) of the mask cells" in FLAT
    own = {
        a: ARMS[a]["compare"]["described"]["each_arm_on_its_own_cells"] for a in NAMES
    }
    assert (
        f"r is {own['long']['wrong']['r_with_background']} (long) and "
        f"{own['cross']['wrong']['r_with_background']} (cross), against {own['long']['right']['r_with_background']}"
        in FLAT
    )
    t = {a: ARMS[a]["compare"]["described"]["transfer_distance_voxels"] for a in NAMES}
    assert (
        f"long {t['long']['wrong']['p50']} and {t['long']['wrong']['p95']} voxels, cross "
        f"{t['cross']['wrong']['p50']} and {t['cross']['wrong']['p95']}, right {t['long']['right']['p50']} and "
        f"{t['long']['right']['p95']}"
    ) in FLAT


def test_the_costs_are_the_records():
    top = RECORD["steps"]["top"]
    assert RECORD["seconds"] == sum(ARMS[a]["seconds"] for a in NAMES) + sum(
        g["seconds"] for g in top.values()
    )
    for arm in NAMES:
        assert ARMS[arm]["seconds"] == sum(
            g["seconds"] for g in ARMS[arm]["gates"].values()
        )
    h, rest = divmod(RECORD["seconds"], 3600)
    m, s = divmod(rest, 60)
    assert f"{RECORD['seconds']:,} s in all: {h} h {m} min {s} s" in FLAT
    assert f"the summary ({sum(g['seconds'] for g in top.values())} s)" in FLAT
    lg, cg = ARMS["long"]["gates"], ARMS["cross"]["gates"]
    shift_between = [
        lg["shift"]["seconds"] + lg["between"]["seconds"],
        cg["shift"]["seconds"] + cg["between"]["seconds"],
    ]
    assert f"| shift, between | {shift_between[0]} s | {shift_between[1]} s |" in REPORT
    for step in (
        "fit",
        "quality",
        "geometry",
        "choose",
        "snap",
        "flatten",
        "orient",
        "render",
        "planes",
        "infer",
        "compare",
    ):
        label = "fit (30,000 steps)" if step == "fit" else step
        row = f"| {label} | {lg[step]['seconds']:,} s | {cg[step]['seconds']:,} s |"
        assert row in REPORT, row
    fits = [ARMS[a]["fit"]["gpu_peak_mib_all_processes"] for a in NAMES]
    runs = [ARMS[a]["gpu_peak"]["gpu_peak_mib_all_processes"] for a in NAMES]
    assert f"The fits peaked at {fits[0]:,} and {fits[1]:,} MiB" in FLAT
    assert f"the arms at {runs[0]:,} and {runs[1]:,} MiB" in FLAT


def test_the_strategy_carries_the_finding():
    assert (
        "reports/first_letters_0211_axis_tolerance.md" in STRATEGY
        and "finding 141" in STRATEGY
    )
    lw, cw, r = _reg("long")["wrong"], _reg("cross")["wrong"], _reg("long")["right"]
    assert (
        f"at r {lw['r']} on {lw['cell_share']} of the mask cells along it and r {cw['r']} on {cw['cell_share']} "
        f"across it, against {r['r']} on {r['cell_share']}"
    ) in STRATEGY
    assert f"(`{RECORD['verdict']}`, as predicted;" in STRATEGY
