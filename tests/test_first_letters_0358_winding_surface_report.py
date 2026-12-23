"""The finding-154 report states its records' numbers, and the record is of the frozen surfaces and the registered scripts."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "repro/first_letters/pherc0358_winner"
STEM = "reports/first_letters_0358_winding_surface"
RECORD = json.loads((ROOT / f"{STEM}.json").read_text())
PAIRS = json.loads((ROOT / f"{STEM}_pairs.json").read_text())
POST = json.loads((ROOT / f"{STEM}_posthoc.json").read_text())
FLAT = " ".join((ROOT / f"{STEM}.md").read_text().split())
STRATEGY = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
PLAN = (ROOT / RECORD["registration"]).read_text()
R, D = RECORD["registered"], RECORD["described"]
GROWN = {n: g for n, g in RECORD["growth"].items() if "skipped_on" not in g}


def num(x: float) -> str:
    return str(x).replace("-", "−")


def test_the_scripts_are_the_registered_ones_and_the_surfaces_the_frozen_ones():
    assert RECORD["finding"] == 154
    assert "/home/" not in json.dumps([RECORD, PAIRS, POST])
    for name, digest in RECORD["scripts_sha256"].items():
        assert hashlib.sha256((STUDY / name).read_bytes()).hexdigest() == digest, name
        assert (digest in PLAN) == (name != "atlas_record.py"), name
    frozen = (ROOT / f"{STEM}_frozen.json").read_bytes()
    assert hashlib.sha256(frozen).hexdigest() == RECORD["frozen_json_sha256"]
    for commit in ("registration_commit", "freeze_commit"):
        assert f"`{RECORD[commit]}`" in FLAT


def test_the_verdict_follows_the_registered_rule():
    assert all(RECORD["checks"].values())
    reached = {n: r["cells"] for n, r in RECORD["reach"].items()}
    assert RECORD["chosen"] == max(reached, key=lambda n: reached[n]) and reached[RECORD["chosen"]] >= 1000  # fmt: skip
    control = max(abs(v) for v in R["controls"].values())
    assert RECORD["verdict"] == "TRACE_DOES_NOT_HELP" and R["gain"] <= 0.05 and R["Z"] >= 2 * control  # fmt: skip
    assert f"`{RECORD['chosen']}`** | **{R['Z']}** |" in FLAT
    for v in (R["our_windings_Z"], R["x5c_Z"], R["halfway"], D["all_traces_nearest_first"]["Z"]):  # fmt: skip
        assert f"| {v} |" in FLAT
    b = R["gain_bootstrap_95"]
    assert f"is {num(R['gain'])} (95% interval {num(b['low'])} to {num(b['high'])})" in FLAT  # fmt: skip
    assert f"largest control is {control}" in FLAT
    best = max(t["Z"] for t in D["each_trace"].values())
    assert f"the highest Z of any single surface is {best}" in FLAT
    assert best - R["our_windings_Z"] <= 0.05


def test_the_growth():
    assert (len(RECORD["growth"]), len(GROWN)) == (23, 9)
    assert "Nine of the 23 starts were grown, and 14 were skipped" in FLAT
    areas = [g["area_vx2"] / 1e6 for g in GROWN.values()]
    assert f"at {min(areas):.1f} to {max(areas):.1f} million square voxels" in FLAT
    assert all(g["accepted"] == 1300 for g in GROWN.values())
    assert f"It took {sum(g['seconds'] for g in GROWN.values()) / 3600:.1f} hours" in FLAT  # fmt: skip


def test_the_table_of_surfaces():
    rows = re.findall(r"\| `(w\d+_r\d+_c\d+)` \| ([\d.]+)% \| (\d+)% \| (\d+)% \| ([\d.]+) \| ([\d.]+) \|", FLAT)  # fmt: skip
    assert {r[0] for r in rows} == set(D["each_trace"])
    for name, reached, beside, on, r, z in rows:
        t, e = D["each_trace"][name], RECORD["reach"][name]
        s = e["sheet"]
        assert reached == f"{100 * e['reached']:.1f}", name
        assert (beside, on) == (f"{100 * s['beside']:.0f}", f"{100 * s['on_over_beside']:.0f}"), name  # fmt: skip
        assert (float(r), float(z)) == (t["r_where_it_reaches"], t["Z"]), name
    none = sorted(n for n, r in RECORD["reach"].items() if r["cells"] == 0)
    assert f"`{none[0]}` and `{none[1]}`, reach none" in FLAT and len(none) == 2


def test_the_sheets():
    assert PAIRS["one_sheet"] == 0 and PAIRS["pairs"] == 36
    assert f"{PAIRS['part_one_sheet_part_apart']} of the 36 pairs share a sheet" in FLAT
    zone = RECORD["not_registered"]["zone_about_all_surfaces"]
    ours = RECORD["not_registered"]["zone_about_our_windings"]
    assert f"{100 * zone['on_some_surface']:.0f}% of the zone is on some surface, {100 * zone['beside_one_but_on_none']:.0f}% is beside at least one" in FLAT  # fmt: skip
    assert f"{100 * zone['beside_none']:.0f}% is beside none" in FLAT
    assert f"nine windings have {100 * ours['on_some_surface']:.0f}% on some surface" in FLAT  # fmt: skip
    a, b = (D["each_trace"][n]["on_cells_both_reach"] for n in ("w054_r060_c140", "w053_r060_c140"))  # fmt: skip
    assert f"read r {a['trace']} and {b['trace']}, against {a['our_windings']} and {b['our_windings']}" in FLAT  # fmt: skip
    both = D["all_traces_nearest_first"]["on_cells_both_reach"]
    assert f"({both['trace']} against {both['our_windings']})" in FLAT


def test_what_was_found_afterwards():
    assert POST["registered"] is False
    s = POST["surfaces"]["w053_r100_c060"]
    assert f"beside {100 * s['beside']:.0f}% of the zone, and {100 * s['below']:.0f}% of that is on one side" in FLAT  # fmt: skip
    assert f"(median {abs(s['median']):.0f}, about one sheet)" in FLAT and s["above"] < 0.01  # fmt: skip
    assert (round(-s["p90"]), round(-s["p10"])) == (5, 20)
    on = {n: v["skipped_on"] for n, v in POST["starts"].items() if v["on_the_winners_sheet"]}  # fmt: skip
    assert sorted(on.values(), key=str) == [None, *["w053_r060_c140"] * 3]
    left = next(n for n, v in on.items() if v is None)
    share = RECORD["reach"][left]["sheet"]["on_over_beside"]
    assert f"on their sheet for only {100 * share:.0f}% of the zone beside it" in FLAT
    assert f"covers only {100 * RECORD['reach']['w053_r060_c140']['sheet']['beside']:.0f}% of the zone" in FLAT  # fmt: skip


def test_the_strategy_states_it():
    chosen = RECORD["reach"][RECORD["chosen"]]["reached"]
    assert f"reaches {100 * chosen:.0f}% and scores Z {R['Z']}" in STRATEGY
    assert f"all nine together score {D['all_traces_nearest_first']['Z']}, against {R['our_windings_Z']}" in STRATEGY  # fmt: skip
    zone = RECORD["not_registered"]["zone_about_all_surfaces"]
    assert f"{100 * zone['beside_one_but_on_none']:.0f}% of the zone is beside a surface but on none" in STRATEGY  # fmt: skip
    assert "../reports/first_letters_0358_winding_surface.md" in STRATEGY
