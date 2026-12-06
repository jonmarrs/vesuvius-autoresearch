"""The finding-142 report states the numbers in its records, numbers only, and claims nothing about the axis."""

import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = (ROOT / "reports/first_letters_0257_studio_band.md").read_text()
FLAT = " ".join(REPORT.split())
RECORD = json.loads((ROOT / "reports/first_letters_0257_studio_band.json").read_text())
DESCRIBED = json.loads((ROOT / "reports/first_letters_0257_described.json").read_text())
NEAR = json.loads((ROOT / "reports/first_letters_0257_near_axis.json").read_text())
F139 = json.loads((ROOT / "reports/first_letters_0125_studio_band.json").read_text())
F139_D = json.loads((ROOT / "reports/first_letters_0125_described.json").read_text())
F133 = json.loads((ROOT / "reports/first_letters_0800_studio_band.json").read_text())
F133_D = json.loads((ROOT / "reports/first_letters_0800_described.json").read_text())
F129 = json.loads((ROOT / "reports/first_letters_0813_studio_band.json").read_text())
REG = " ".join((ROOT / RECORD["registration"]).read_text().split())
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
N = 104


def _spread(s: dict) -> str:
    return f"median {s['median']} ({s['min']} to {s['max']})"


def _hms(seconds: int) -> str:
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h} h {m} min {s} s"
    return f"{m} min {s} s" if m else f"{s} s"


def _names(names: list[str]) -> str:
    return ", ".join(names[:-1]) + " and " + names[-1]


def test_every_step_exited_zero_and_no_verdict_or_image():
    assert RECORD["finding"] == 142 and RECORD["registration_commit"] == "de8988be"
    assert RECORD["arm"] == "fulldense" and RECORD["quality_arm"] == "full"
    assert all(g["exit"] == 0 for g in RECORD["chain"]["steps"].values())
    assert len(RECORD["chain"]["steps"]) == 10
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


def test_the_registration_its_amendment_and_the_axis_are_named():
    assert "commit `de8988be`" in FLAT and "(commit `2435073e`)" in FLAT
    assert "## Amendment, 2026-12-04, made before the run" in REG
    assert "at least 155 GiB free" in REG and "with 171 GiB free" in FLAT
    sha = "0d181aed803505fe30425482bc9ad4a0075db981e1e5536a995f264eb610f372"
    assert sha in REG and f"`{sha[:8]}…`" in REPORT
    assert "z 10250 to 11750" in REG and "z 10250 to 11750" in FLAT


def test_the_report_claims_nothing_about_the_axis_or_the_direction():
    assert "**Nothing here measures the axis.**" in REPORT
    assert "Nothing here measures it: PHerc. 0257 has no hand-placed axis" in REG
    assert "**The axis's accuracy.** Nothing here measures it." in REPORT
    assert "the score cannot see whether a winding stays on one sheet" in FLAT
    assert "Nor does it see the direction (finding 116)" in FLAT


def test_the_near_axis_record_is_the_pages_and_its_mark_is_quoted():
    assert NEAR["threshold_voxels"] == 1000.0 and "1,000 voxels" in REG
    assert set(NEAR["windings"]) == set(RECORD["by_winding"])
    near = sorted(w for w, v in NEAR["windings"].items() if v["near"])
    assert all(v["distance_voxels"] is not None for v in NEAR["windings"].values())
    assert near == [w for w in sorted(RECORD["by_winding"]) if int(w[1:]) <= 54]
    assert (
        f"**The {len(near)} windings nearer than 1,000 voxels, {near[0]} to {near[-1]}, are marked"
        in FLAT
    )
    assert f"({len(near)} of {N} read)" in FLAT
    first = RECORD["inspection_order_first_ten"]
    marked = sum(NEAR["windings"][w]["near"] for w in first)
    assert (
        f"Of the inspection order's first ten windings (below), {marked} are marked"
        in FLAT
    )
    lf = DESCRIBED["look_first"]
    assert lf["windows"] == 620 and f"the {lf['windows']} windows" in FLAT
    assert [x["near_axis"] for x in lf["first"]] == [
        NEAR["windings"][x["winding"]]["near"] for x in lf["first"]
    ]
    lf_marked = [x["winding"] for x in lf["first"] if x["near_axis"]]
    assert (
        lf_marked == ["w049"]
        and "of the look-first page's first ten windows, 1 (w049)" in FLAT
    )


def test_the_near_axis_prediction_holds_by_area_and_the_correction_is_stated():
    assert (
        "the median excess of the raw windings within 1,000 voxels of the estimated axis below that"
        in REG
    )
    split = DESCRIBED["raw_windings_by_axis_distance"]
    assert "area-weighted" in split["measure"] and split["threshold_voxels"] == 1000.0
    near, far = split["near"], split["far"]
    assert (
        split["near_excess_median_below_far"] is True
        and near["excess_median"] < far["excess_median"]
    )
    assert (
        "**The registered prediction that the marked windings follow the sheets worse holds**, narrowly"
        in REPORT
    )
    assert (
        f"| within 1,000 voxels of the estimated axis ({near['first']} to {near['last']}) | {near['windings']} "
        f"| {near['excess_median']} | {near['positive_share']} |" in REPORT
    )
    assert (
        f"| farther out ({far['first']} to {far['last']}) | {far['windings']} | {far['excess_median']} "
        f"| {far['positive_share']} |" in REPORT
    )
    rows = split["windings"]
    assert len(rows) == near["windings"] + far["windings"] == 120
    assert all(
        r["near"] == (r["area_weighted_median_r"] < 1000.0) for r in rows.values()
    )
    assert near["excess_median"] == round(
        statistics.median(r["excess"] for r in rows.values() if r["near"]), 4
    )
    # the line falls where the page's does: the read windings near by area are the page's marked ones
    page = sorted(w for w, v in NEAR["windings"].items() if v["near"])
    assert sorted(w for w, r in rows.items() if r["near"] and r["read"]) == page
    assert {w for w, r in rows.items() if r["read"]} == set(NEAR["windings"])
    diff = [
        NEAR["windings"][w]["distance_voxels"] - rows[w]["area_weighted_median_r"]
        for w in NEAR["windings"]
    ]
    d = split["final_node_median_minus_raw_area_weighted"]
    assert (d["median"], d["min"], d["max"]) == (
        round(statistics.median(diff), 1),
        round(min(diff), 1),
        round(max(diff), 1),
    )
    assert (
        f"lie a median {d['median']} voxels ({d['min']} to {d['max']}) from the raw fit's"
        in FLAT
    )
    outer = RECORD["fit"]["full_by_index"][2]
    assert (outer["first"], outer["last"]) == (90, 129)
    assert f"w090 to w129 have a median excess of {outer['excess_median']}" in FLAT
    inner = sorted(w for w, r in rows.items() if r["area_weighted_median_r"] < 500)
    i500 = split["within_500"]
    assert (i500["windings"], i500["first"], i500["last"]) == (
        len(inner),
        inner[0],
        inner[-1],
    )
    assert (
        f"the {i500['windings']} raw windings {i500['first']} to {i500['last']} have a median excess of "
        f"{i500['excess_median']}" in FLAT
    )


def test_the_correction_names_what_the_first_version_said_and_why():
    assert (
        "### Correction, 2026-12-05: the first version split the raw windings by counting nodes"
        in REPORT
    )
    old = DESCRIBED["raw_windings_by_axis_distance"]["superseded_node_median_split"]
    assert old["near_excess_median_below_far"] is False and "#849" in old["note"]
    n, f = old["near"], old["far"]
    assert (
        f"{n['windings']} raw windings ({n['first']} to {n['last']}) within 1,000 voxels at a median excess of "
        f"{n['excess_median']}, against {f['windings']} farther out at {f['excess_median']}"
        in FLAT
    )
    w050 = DESCRIBED["raw_windings_by_axis_distance"]["stages_example"]["w050"]
    r = [w050[s]["area_weighted_median_r"] for s in ("raw", "snapped", "final")]
    assert max(r) - min(r) < 5
    assert f"{r[0]} voxels raw, {r[1]} snapped and {r[2]} flattened" in FLAT
    areas = [round(w050[s]["area_vx2"] / 1e6, 1) for s in ("raw", "snapped", "final")]
    assert (
        f"its area {areas[0]}, {areas[1]} and {areas[2]} million square voxels" in FLAT
    )
    meta = w050["raw"]["meta_area_vx2"]
    assert f"The {meta / 1e6:.1f} million came from the raw fit's `meta.json`" in FLAT
    # the fit's meta.json area is its valid cells times 20 x 20 voxels, for every winding
    assert all(
        r["meta_area_vx2"] % 400 == 0 and r["meta_area_vx2"] < r["area_vx2"]
        for r in DESCRIBED["raw_windings_by_axis_distance"]["windings"].values()
    )
    # the node median sits nearer the axis than the area-weighted one on every raw winding
    assert all(
        r["node_median_r"] <= r["area_weighted_median_r"]
        for r in DESCRIBED["raw_windings_by_axis_distance"]["windings"].values()
    )
    assert "The page's mark and every other number here are unchanged." in FLAT


def test_the_fit_is_finding_112s_table_and_the_selection_its_positive_windings():
    fit = RECORD["fit"]
    assert fit["verdict"] == "ON_SHEETS" and fit["p1"] and fit["p2"]
    full, smoke = fit["full"], fit["smoke"]
    assert full["windings_scored"] == smoke["windings_scored"] == 120
    assert f"the score starts at w010) | {full['windings_scored']} |" in REPORT
    assert (
        f"| {full['excess_median']} (p10 {full['excess_p10']}, p90 {full['excess_p90']}) |"
        in REPORT
    )
    assert f"| {full['share_of_windings_with_positive_excess']} |" in REPORT
    assert (
        f"| median excess of the 300-step fit (the floor; at most 0.03) | {smoke['excess_median']} |"
        in REPORT
    )
    assert "**`ON_SHEETS`** (lines P1 and P2 both met)" in REPORT
    assert "`PARTLY_ON_SHEETS` or better by finding 112's table, low confidence" in REG
    for part in fit["full_by_index"]:
        assert (
            f"| w{part['first']:03d} to w{part['last']:03d} | {part['excess_median']} | {part['positive']} "
            f"| {part['on_sheet_median']} |"
        ) in REPORT
    dropped = sorted({f"w{i:03d}" for i in range(10, 130)} - set(RECORD["by_winding"]))
    split = DESCRIBED["fit_windings_by_excess_sign"]
    assert dropped == split["not_positive_windings"] and len(dropped) == 16
    assert _names(dropped) in FLAT
    pos, neg = split["positive"], split["not_positive"]
    assert split["displace_voxels"] == 6.0
    assert (
        f"| positive ({pos['windings']}) | not positive ({neg['windings']}) |" in REPORT
    )
    assert (
        f"| nodes inside the predicted sheet | {pos['on_sheet_median']} | {neg['on_sheet_median']} |"
        in REPORT
    )
    assert (
        f"| the same, moved 6 voxels each way | {pos['displaced_median']} | {neg['displaced_median']} |"
        in REPORT
    )
    d = "abs_distance_median_voxels_median"
    assert f"| median distance to the sheet, voxels | {pos[d]} | {neg[d]} |" in REPORT
    assert f"they lie a median {neg[d]:g} voxels from it" in FLAT
    # at PHerc. 0125 and 0800 the left-out windings gained the sheet when moved; here barely
    for other in (F139_D, F133_D):
        o = other["fit_windings_by_excess_sign"]["not_positive"]
        assert o["displaced_median"] - o["on_sheet_median"] > 0.1
    assert 0 < neg["displaced_median"] - neg["on_sheet_median"] < 0.01


def test_the_read_and_geometry_numbers_are_the_records():
    assert f"| {_spread(RECORD['ink_share'])} |" in REPORT
    assert f"| {_spread(RECORD['largest_tile_ink_share'])} |" in REPORT
    assert (
        f"| {RECORD['tiles_scored']:,} |" in REPORT
        and f"| {RECORD['rendered_pixels']:,} |" in REPORT
    )
    assert ", ".join(RECORD["inspection_order_first_ten"]) in FLAT
    ro = RECORD["render_orientation"]
    assert ro["flip"] == 0 and f"none; kept: {len(ro['keep'])} |" in REPORT
    assert (
        f"both (mirrored and upside down): {RECORD['reading_orientation']['both']} |"
        in REPORT
    )
    g = RECORD["geometry"]
    assert g["rendered_against_the_axis_rule"] == []
    assert f"| {_spread(g['inward_against_axis'])} |" in REPORT
    assert (
        f"still points outward on {round(1 - g['inward_against_axis']['max'], 4)} of its nodes"
        in FLAT
    )
    inward = {
        w: r["geometry"]["inward_against_axis"] for w, r in RECORD["by_winding"].items()
    }
    most = max(inward, key=inward.get)
    assert (
        f"The most inward, {most}, points inward on {inward[most]} of its nodes" in FLAT
    )
    assert f"gives a median {g['inward_against_band_centre_median']} inward" in FLAT
    w2, on = g["predicted_sheet_within_2_median"], g["predicted_sheet_on_sheet_median"]
    assert (
        f"| nodes within 2 voxels of the predicted sheet | {w2['snapped']} | {w2['final']} |"
        in REPORT
    )
    assert (
        f"| nodes inside the predicted sheet | {on['snapped']} | {on['final']} |"
        in REPORT
    )
    for label, value in zip(("inner third of radii", "middle third", "outer third"),
                            g["final_within_2_by_radius_tercile_median"], strict=True):  # fmt: skip
        assert f"| {label} | {value} |" in REPORT
    assert (
        f"| final nodes within 2 voxels of the snapped triangles | {g['on_snapped_triangles_median']} |"
        in REPORT
    )
    trusted = {w: r["geometry"]["trusted"] for w, r in RECORD["by_winding"].items()}
    assert g["trusted_median"] == round(float(statistics.median(trusted.values())), 4)
    assert (
        f"a median {g['trusted_median']} ({min(trusted.values())} to {max(trusted.values())})"
        in FLAT
    )
    low = sorted(w for w, v in trusted.items() if v < 0.4)
    assert low == sorted(w for w in RECORD["by_winding"] if int(w[1:]) >= 112)
    assert (
        f"{len(low)} windings are under 0.4: every winding read from {low[0]} to {low[-1]}"
        in FLAT
    )
    st = RECORD["stacked"]
    assert (
        f"Of the {len(st['pairs'])} pairs" in FLAT
        and f"{len(st['stacked'])} have more than 30%" in FLAT
    )
    assert (
        st["stacked"] == ["w031-w032", "w043-w044"]
        and "(w031 and w032, w043 and w044)" in FLAT
    )
    for name, rec in (("0125", F139), ("0800", F133), ("0813", F129)):
        assert (
            f"PHerc. {name}, {len(rec['stacked']['stacked'])} of {len(rec['stacked']['pairs'])}"
            in FLAT
        ), name


def test_the_described_checks_are_quoted_from_their_numbers():
    assert DESCRIBED["z_working"] == (10250 + 11750) / 2
    for w, row in DESCRIBED["windings"].items():
        lo, hi = row["sheet_runs_beyond_p10_p90"]
        cell = f"{row['sheet_runs_beyond_median']:g} ({lo:g} to {round(hi, 1):g})"
        assert (
            f"| {w} | {cell} | {row['outermost_sheet_minus_winding_radius_working_median']} |"
            in REPORT
        ), w
    angles = [row["angles"] for row in DESCRIBED["windings"].values()]
    assert f"({min(angles)} to {max(angles)} of them)" in FLAT
    edge = [
        w
        for w, r in DESCRIBED["windings"].items()
        if r["outermost_sheet_minus_winding_radius_working_median"] < 0
    ]
    assert edge[0] == "w105" and "the predicted papyrus ends near w100 to w105" in FLAT
    cov = DESCRIBED["sheet_coverage"]["sets"]
    assert [
        cov[k]["windings"] for k in ("raw_all", "raw_read", "raw_dropped", "final_read")
    ] == [120, N, 16, N]
    for key in ("raw_all", "raw_read", "raw_dropped", "final_read"):
        assert str(cov[key]["covered_share"]) in FLAT
    lost = round(cov["raw_all"]["covered_share"] - cov["raw_read"]["covered_share"], 4)
    assert f"Leaving the 16 out lost {lost} of the runs" in FLAT
    assert f"of {cov['raw_all']['runs_counted']:,} predicted-sheet runs" in FLAT
    assert (
        f"with {cov['final_read']['covered_by_two_or_more_share']} covered by two or more"
        in FLAT
    )
    assert (
        f"at PHerc. 0125 the read windings covered {F139_D['sheet_coverage']['sets']['final_read']['covered_share']}"
        in FLAT
    )
    assert (
        f"at PHerc. 0800 {F133_D['sheet_coverage']['pherc0800']['sets']['final_read']['covered_share']}"
        in FLAT
    )
    assert (
        f"at PHerc. 0813 {F133_D['sheet_coverage']['pherc0813']['sets']['final_read']['covered_share']}"
        in FLAT
    )
    sp = DESCRIBED["snap_passes"]
    keys = ("before_pass_1", "before_pass_2", "before_pass_3")
    shares = [sp[k]["already_on_median"] for k in keys]
    moves = [sp[k]["median_abs_off_median"] for k in keys]
    assert f"{shares[0]}, {shares[1]}, {shares[2]}" in FLAT
    assert f"median move {moves[0]}, {moves[1]} and {moves[2]} voxels" in FLAT
    f139 = [F139_D["snap_passes"][k]["already_on_median"] for k in keys]
    assert all(a < b for a, b in zip(shares, f139, strict=True))
    assert f"({f139[0]}, {f139[1]}, {f139[2]})" in FLAT
    mem = DESCRIBED["memory_pressure"]
    assert mem["samples_over_50"] == 4 and (mem["first_over"], mem["last_over"]) == (
        "23:51:40",
        "23:51:46",
    )
    assert (
        f"on {mem['samples_over_50']} samples" in FLAT
        and f"from {mem['first_over']} to {mem['last_over']}" in FLAT
    )
    assert f"at most {mem['user_psi10_max']}%" in FLAT
    fit_smoke = RECORD["chain"]["steps"]["fit_smoke"]
    assert fit_smoke["exit"] == 0 and "as the 300-step fit loaded" in FLAT


def test_the_costs_are_the_records():
    chain = RECORD["chain"]["steps"]
    labels = {
        "fetch_volumes": "fetch the volumes", "fetch_tracks": "fetch the tracks", "make_dataset": "make the dataset",
        "sdt": "distance field", "fit_smoke": "fit, 300 steps", "fit_full": "fit, 30,000 steps", "quality": "quality",
        "select": "select", "densify": "densify", "read": f"read, {N} windings",
    }  # fmt: skip
    for name, label in labels.items():
        assert f"| {label} | {_hms(chain[name]['seconds'])} |" in REPORT, name
    h, m = divmod(round(RECORD["chain"]["seconds"] / 60), 60)
    assert (
        f"| **all** | **{h} h {m} min** |" in REPORT and f"in {h} h {m} min" in STRATEGY
    )
    assert "finding 139 (PHerc. 0125, the same scan) took 8 h 21 min" in REG
    steps = RECORD["steps"]
    for name, label in (
        ("flatten", "flatten"),
        ("render", "render"),
        ("studio", "Studio"),
    ):
        s = steps[name]
        assert (
            f"| {label}, {N} windings | {_hms(s['seconds_total'])} (median {s['seconds_median']} s, "
            f"at most {s['seconds_max']} s) |" in REPORT
        ), name
    assert f"| snap, three passes | {steps['snap']['seconds']} s |" in REPORT
    for name in ("orient", "summarise"):
        assert f"| {name} | {_hms(steps[name]['seconds'])} |" in REPORT, name
    read = chain["read"]["seconds"]
    assert f"Per winding the read took {read / N / 60:.1f} minutes" in FLAT
    parts = sum(steps[k]["seconds"] for k in ("snap", "orient", "summarise"))
    parts += sum(steps[k]["seconds_total"] for k in ("flatten", "render", "studio"))
    assert f"read took {read / parts:.2f} of its steps' time" in FLAT
    c = RECORD["render_canvas_megapixels"]
    assert f"median {c['median']} million pixels ({c['min']} to {c['max']})" in FLAT
    disk = RECORD["bytes_on_disk"] | RECORD["chain"]["bytes_on_disk"]
    assert (
        f"the inputs take {disk['inputs'] / 1e9:.1f} GB and the tracks {disk['tracks'] / 1e9:.1f} GB"
        in FLAT
    )
    assert (
        f"The renders take {disk['renders'] / 1e9:.1f} GB and Studio's maps {disk['studio_maps'] / 1e9:.1f} GB"
        in FLAT
    )
    fit = RECORD["fit"]["steps"]
    assert (
        f"the fit peaked at {fit['full/fit']['gpu_peak_mib_all_processes']:,} MiB"
        in FLAT
    )
    assert (
        f"(the 300-step fit at {fit['smoke/fit']['gpu_peak_mib_all_processes']:,})"
        in FLAT
    )


def test_the_strategy_carries_the_finding_after_finding_141():
    at = STRATEGY.index("first_letters_0257_studio_band.md")
    assert (
        STRATEGY.index("first_letters_0211_axis_tolerance.md")
        < at
        < STRATEGY.index("**Kill criterion.**")
    )
    f = RECORD["fit"]["full"]
    assert (
        f"(median excess {f['excess_median']}, {f['share_of_windings_with_positive_excess']} of windings positive)"
        in STRATEGY
    )
    split = DESCRIBED["raw_windings_by_axis_distance"]
    assert (
        f"(median excess {split['near']['excess_median']} against {split['far']['excess_median']}, "
        "distances weighted by area; corrected on December 5" in STRATEGY
    )
    near = sum(v["near"] for v in NEAR["windings"].values())
    assert (
        f"The {near} read windings within 1,000 voxels of the estimated axis are marked unreliable"
        in STRATEGY
    )
