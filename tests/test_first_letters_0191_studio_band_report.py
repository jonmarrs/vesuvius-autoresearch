"""The finding-144 report states the numbers in its records, numbers only, and claims nothing about the axis."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = (ROOT / "reports/first_letters_0191_studio_band.md").read_text()
FLAT = " ".join(REPORT.split())
RECORD = json.loads((ROOT / "reports/first_letters_0191_studio_band.json").read_text())
DESCRIBED = json.loads((ROOT / "reports/first_letters_0191_described.json").read_text())
NEAR = json.loads((ROOT / "reports/first_letters_0191_near_axis.json").read_text())
REG = " ".join((ROOT / RECORD["registration"]).read_text().split())
N = 115


def _hms(seconds: int) -> str:
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h} h {m} min {s} s"
    return f"{m} min {s} s" if m else f"{s} s"


def test_every_step_exited_zero_and_no_verdict_or_image():
    assert RECORD["finding"] == 144 and RECORD["registration_commit"] == "4c6a2ec2"
    assert RECORD["arm"] == "fulldense" and RECORD["quality_arm"] == "full"
    assert len(RECORD["chain"]["steps"]) == 10
    assert all(g["exit"] == 0 for g in RECORD["chain"]["steps"].values())
    assert all(RECORD["steps"][s]["exit"] == 0 for s in ("snap", "orient", "summarise"))
    for name in ("flatten", "render", "studio"):
        s = RECORD["steps"][name]
        assert s["attempted"] == s["exited_zero"] == N and s["failed"] == []
    assert RECORD["windings"] == RECORD["read"] == N
    assert RECORD["windings_with_no_tile_scored"] == []
    assert f"{N} of {N} (none failed)" in REPORT
    assert (
        "verdict" not in RECORD and "**The read has no automatic verdict.**" in REPORT
    )
    assert "I have not looked at them" in FLAT and not re.search(r"!\[|\.png\)", REPORT)
    for record in (RECORD, DESCRIBED, NEAR):
        assert "/home/" not in json.dumps(record)


def test_the_registration_and_the_axis_are_named():
    assert (
        RECORD["registration"]
        == "docs/preregistration/2026-12-07_first_letters_0191_band_read.md"
    )
    assert "(commit `4c6a2ec2`)" in FLAT
    sha = "98270e624d035ebfdfe3f5d96b72b39fc6fb85733444419b07ef76ebca100b5f"
    assert sha in REG and f"`{sha[:8]}…`" in REPORT
    assert "z 10250 to 11750" in REG and "z 10250 to 11750" in FLAT
    assert "at least 186 GiB free" in REG and "with 200 GiB free" in FLAT


def test_the_report_claims_nothing_about_the_axis_or_the_direction():
    assert "**Nothing here measures the axis.**" in REPORT
    assert "Nothing here measures it: PHerc. 0191 has no hand-placed axis" in REG
    assert "**The axis's accuracy.** Nothing here measures it." in REPORT
    assert "the score cannot see whether a winding stays on one sheet" in FLAT
    assert "Nor does it see the direction (finding 116)" in FLAT


def test_the_fit_table_and_its_verdict():
    fit = RECORD["fit"]
    assert (
        fit["verdict"] == "PARTLY_ON_SHEETS"
        and fit["p1"] is False
        and fit["p2"] is True
    )
    full, smoke = fit["full"], fit["smoke"]
    assert (
        f"| {full['excess_median']} (p10 {full['excess_p10']}, p90 {full['excess_p90']}) |"
        in REPORT
    )
    assert f"| {full['share_of_windings_with_positive_excess']} |" in REPORT
    assert f"| {smoke['excess_median']} |" in REPORT and smoke["excess_median"] <= 0.03
    assert round(0.07 - full["excess_median"], 4) == 0.0006 and "0.0006 short" in FLAT
    for row in fit["full_by_index"]:
        line = (f"| w{row['first']:03d} to w{row['last']:03d} | {row['excess_median']} | {row['positive']} | "
                f"{row['on_sheet_median']} |")  # fmt: skip
        assert line in REPORT
    assert (
        "**The registered prediction (`PARTLY_ON_SHEETS` or better, low confidence) holds"
        in FLAT
    )


def test_the_windings_left_out_are_those_not_read():
    read = set(RECORD["by_winding"])
    left = [f"w{i:03d}" for i in range(10, 130) if f"w{i:03d}" not in read]
    assert left == ["w017", "w021", "w026", "w028", "w127"]
    assert "Not selected: w017, w021, w026, w028 and w127." in FLAT


def test_the_near_axis_mark_and_the_described_split():
    assert NEAR["threshold_voxels"] == 1000.0 and set(NEAR["windings"]) == set(
        RECORD["by_winding"]
    )
    near = sorted(w for w, v in NEAR["windings"].items() if v["near"])
    assert (len(near), near[0], near[-1]) == (42, "w010", "w055")
    assert (
        "**The 42 windings nearer than 1,000 voxels, w010 to w055, are marked" in FLAT
    )
    split = DESCRIBED["raw_windings_by_axis_distance"]
    assert split["script"] == "repro/first_letters/eligible_band/axis_split.py"
    n, f = split["near"], split["far"]
    assert f"| within 1,000 voxels of the estimated axis (w010 to w055) | {n['windings']} | {n['excess_median']} | " \
           f"{n['positive_share']} |" in REPORT  # fmt: skip
    assert f"| farther out ({f['first']} to {f['last']}) | {f['windings']} | {f['excess_median']} | " \
           f"{f['positive_share']} |" in REPORT  # fmt: skip
    assert split["near_excess_median_below_far"] is True
    w5 = split["within_500"]
    assert (w5["windings"], w5["first"], w5["last"], w5["excess_median"]) == (
        18,
        "w010",
        "w027",
        0.0394,
    )
    assert "the 18 raw windings w010 to w027 have a median excess of 0.0394" in FLAT
    ten = RECORD["inspection_order_first_ten"]
    assert [w for w in ten if w in near] == ["w040"] and ", ".join(ten) in FLAT
    assert not [x for x in DESCRIBED["look_first"]["first_ten"] if x["winding"] in near]


def test_the_read_numbers():
    r = RECORD
    s = r["render_orientation"]["share_of_normals_pointing_inward"]
    assert (
        r["render_orientation"]["flip"] == 0
        and len(r["render_orientation"]["keep"]) == N
    )
    assert f"| median {s['median']} ({s['min']} to {s['max']}) |" in REPORT
    assert r["reading_orientation"]["both"] == N
    for key in ("ink_share", "largest_tile_ink_share"):
        v = r[key]
        assert f"median {v['median']} ({v['min']} to {v['max']})" in REPORT
    assert (
        f"| {r['tiles_scored']:,} |" in REPORT
        and f"| {r['rendered_pixels']:,} |" in REPORT
    )


def test_the_geometry_described():
    g = RECORD["geometry"]
    assert f"median {g['inward_against_band_centre_median']} inward" in FLAT
    st = RECORD["stacked"]
    assert len(st["pairs"]) == 109 and st["stacked"] == ["w011-w012", "w013-w014", "w014-w015", "w015-w016",
                                                          "w019-w020", "w024-w025"]  # fmt: skip
    assert "Of the 109 pairs" in FLAT and ", 6 have more than 30%" in FLAT
    assert (
        "(w011 and w012, w013 to w016, w019 and w020, w024 and w025)" in FLAT
    )  # st["stacked"], written out
    p, o = g["predicted_sheet_within_2_median"], g["predicted_sheet_on_sheet_median"]
    assert (
        f"| {p['snapped']} | {p['final']} |" in REPORT
        and f"| {o['snapped']} | {o['final']} |" in REPORT
    )
    for value in g["final_within_2_by_radius_tercile_median"] + [
        g["on_snapped_triangles_median"]
    ]:
        assert f"| {value} |" in REPORT
    trusted = [w["geometry"]["trusted"] for w in RECORD["by_winding"].values()]
    assert (
        min(trusted) >= 0.4
        and f"median {g['trusted_median']} ({min(trusted)} to {max(trusted)})" in FLAT
    )


def test_the_middle_slice_tables():
    outer = DESCRIBED["outer_sheets"]
    assert outer["z_working"] == 11000.0
    for name, w in outer["windings"].items():
        lo, hi = (round(x, 1) for x in w["sheet_runs_beyond_p10_p90"])
        runs = f"{w['sheet_runs_beyond_median']:g} ({lo:g} to {hi:g})"
        assert (
            f"| {name} | {runs} | {w['outermost_sheet_minus_winding_radius_working_median']} |"
            in REPORT
        )
    angles = [w["angles"] for w in outer["windings"].values()]
    assert f"({min(angles)} to {max(angles)} of them)" in FLAT
    cov = DESCRIBED["sheet_coverage"]["sets"]
    assert f"of {cov['raw_all']['runs_counted']:,} predicted-sheet runs" in FLAT
    assert f"the raw fit covers {cov['raw_all']['covered_share']}" in FLAT
    assert f"the {N} read raw windings {cov['raw_read']['covered_share']}" in FLAT
    assert f"the 5 left out {cov['raw_dropped']['covered_share']}" in FLAT
    fr = cov["final_read"]
    assert (
        f"cover {fr['covered_share']}, with {fr['covered_by_two_or_more_share']} covered by two or more"
        in FLAT
    )
    lost = round(cov["raw_all"]["covered_share"] - cov["raw_read"]["covered_share"], 4)
    assert f"Leaving the 5 out lost {lost} of the runs" in FLAT


def test_the_costs():
    steps = RECORD["chain"]["steps"]
    for name, label in (("fetch_volumes", "fetch the volumes"), ("fetch_tracks", "fetch the tracks"),
                        ("sdt", "distance field"), ("fit_smoke", "fit, 300 steps"),
                        ("fit_full", "fit, 30,000 steps"), ("quality", "quality"), ("select", "select"),
                        ("densify", "densify"), ("read", f"read, {N} windings")):  # fmt: skip
        assert f"| {label} | {_hms(steps[name]['seconds'])} |" in REPORT
    assert f"**{_hms(RECORD['chain']['seconds'])}**" in REPORT
    rs = RECORD["steps"]
    assert f"| snap, three passes | {_hms(rs['snap']['seconds'])} |" in REPORT
    for name in ("flatten", "render", "studio"):
        s = rs[name]
        label = "Studio" if name == "studio" else name
        assert (f"| {label}, {N} windings | {_hms(s['seconds_total'])} (median {s['seconds_median']} s, at most "
                f"{s['seconds_max']} s) |") in REPORT  # fmt: skip
    overlap = round(RECORD["chain"]["steps"]["read"]["seconds"] / sum(
        rs[k]["seconds"] if "seconds" in rs[k] else rs[k]["seconds_total"] for k in rs), 2)  # fmt: skip
    assert f"took {overlap} of its steps' time" in FLAT
    fit = RECORD["fit"]["steps"]
    assert f"{fit['full/fit']['gpu_peak_mib_all_processes']:,} MiB" in FLAT
    assert (
        f"(the 300-step fit at {fit['smoke/fit']['gpu_peak_mib_all_processes']:,})"
        in FLAT
    )
    mp = DESCRIBED["memory_pressure"]
    assert (
        f"on {mp['samples_over_50']} samples" in FLAT
        and f"at most {mp['user_psi10_max']}%" in FLAT
    )
    assert f"from {mp['over_50_from']} to {mp['over_50_to']}" in FLAT
    b = RECORD["bytes_on_disk"]
    assert (
        f"renders take {b['renders'] / 1e9:.1f} GB and Studio's maps {b['studio_maps'] / 1e9:.1f} GB"
        in FLAT
    )
    c = RECORD["chain"]["bytes_on_disk"]
    assert (
        f"inputs take {c['inputs'] / 1e9:.1f} GB and the tracks {c['tracks'] / 1e9:.1f} GB"
        in FLAT
    )
