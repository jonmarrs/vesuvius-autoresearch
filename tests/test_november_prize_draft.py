"""Bind the November filing draft to the round's rollover record, villa's criteria at the rollover, and the measured
records of each contribution it names."""

import datetime as dt
import importlib.util
import json
import os
import re
import statistics
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
DRAFT = (ROOT / "docs/PRIZE_FILING_2026-11_DRAFT.md").read_text()
TEXT = " ".join(DRAFT.split())
ROLLOVER = json.loads(
    (ROOT / "reports/evidence/november_form_rollover_2026-11-05.json").read_text()
)
OPENED = "9c343a16494cf61d72727cbc85dc5e12e8773677"  # villa #2301's merge
# villa #2450, merged just before it
CRITERIA = "aa8784bff0b43149374f7d9928b899bc5f7ae30d"
OCTOBER_DEADLINE = dt.datetime(2026, 10, 31, 23, 59, tzinfo=ZoneInfo("America/Los_Angeles"))  # fmt: skip
# Each finding the draft cites, by its report's stem under reports/: the .md opens "Finding N:", the .json is its record.
FINDINGS = {
    100: "neural_tracer_steep_heading",
    103: "seed_heading_confirmation",
    105: "neural_tracer_link_splice",
    106: "afv_generator_block_seams",
    107: "afv_generator_default_zone",
    108: "afv_generator_cross_block_duplicates",
    109: "afv_generator_seam_confirmation",
    140: "afv_generator_seam_repair",
}


def _utc(stamp: str) -> dt.datetime:
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def _section(heading: str) -> str:
    return DRAFT.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def _url_field() -> list:
    block = _section("URL field").split("```", 2)[1]
    return [line.strip() for line in block.splitlines()[1:] if line.strip()]


def test_the_round_s_deadline_and_form_are_the_rollover_s():
    row = {r["number"]: r for r in ROLLOVER["rollover_prs"]}[2301]
    assert row["state"] == "MERGED"
    opened = _utc(row["merged_at"])
    assert f"opened {opened:%Y-%m-%d %H:%M} UTC (2026-11-04 Pacific)" in TEXT
    assert opened.astimezone(ZoneInfo("America/Los_Angeles")).date() == dt.date(2026, 11, 4)  # fmt: skip
    assert f"**deadline {row['deadline_after']}**" in TEXT
    form = ROLLOVER["filing_form"]
    assert form["url"] == row["form_after"]
    assert DRAFT.count(form["url"]) == 2  # the round's form and the filing-day check
    assert ROLLOVER["expected_form_title"] == form["title"] == "November 2026 Progress Prizes"  # fmt: skip
    assert form["accepting_responses"] and ROLLOVER["filing_form_title_matches"]
    assert (f"the form is titled “{form['title']}”, answers HTTP {form['http_status']} and accepts "
            "responses") in TEXT  # fmt: skip
    checked = _utc(ROLLOVER["checked_at_utc"])
    assert f"passed on {checked:%Y-%m-%d} at {checked:%H:%M} UTC" in TEXT
    assert "--expected-title 'November 2026 Progress Prizes'" in DRAFT


def test_the_url_field_is_exactly_the_november_merges():
    """Each merge in "Merged in November" is cited once in the URL field, with its Pacific date and UTC stamp."""
    merged = re.findall(
        r"\[villa #(\d+)\]\((\S+?)\) \(merged (\d{4}-\d\d-\d\d) Pacific; `(\S+)`",
        " ".join(_section("Merged in November").split()),
    )
    assert merged
    assert _url_field() == [url for _, url, _, _ in merged]
    for number, url, day, stamp in merged:
        assert url == f"https://github.com/ScrollPrize/villa/pull/{number}"
        when = _utc(stamp).astimezone(ZoneInfo("America/Los_Angeles"))
        assert when.date().isoformat() == day
        assert when > OCTOBER_DEADLINE and when.month == 11
    deadline = OCTOBER_DEADLINE.astimezone(dt.timezone.utc)
    assert f"after October's deadline ({deadline:%Y-%m-%d %H:%M} UTC)" in TEXT


def test_the_upstream_check_reads_only_the_november_merges():
    """Checklist step 3 runs scripts/check_filing_upstream_claims.py on this file. It reads every "#N (merged DATE)" as
    a villa merge and looks up any it was not given, so one of our own PRs written that way comes back stale."""
    spec = importlib.util.spec_from_file_location(
        "check_filing_upstream_claims",
        ROOT / "scripts/check_filing_upstream_claims.py",
    )
    cf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cf)
    merged = re.findall(
        r"\[villa #(\d+)\]\(\S+?\) \(merged (\d{4}-\d\d-\d\d) Pacific; `(\S+)`",
        " ".join(_section("Merged in November").split()),
    )
    prs = [{"number": int(n), "state": "MERGED", "mergedAt": t} for n, _, t in merged]

    def not_a_november_merge(number: int) -> dict:
        raise AssertionError(f"#{number} reads as a villa merge claim")

    checks, missing = cf.month_checks(DRAFT, prs, "2026-11", not_a_november_merge)
    assert merged and missing == []
    assert [c[:2] for c in checks] == [(f"#{n} merged {day}", True) for n, day, _ in merged]  # fmt: skip


def test_the_draft_names_the_villa_commits_its_quotes_are_checked_at():
    assert f"(merge `{OPENED[:9]}`)" in TEXT
    assert f"(`{CRITERIA[:9]}`, merged by" in TEXT


def test_2258_s_numbers_are_its_record():
    rows = json.loads(
        (ROOT / "reports/villa_fractional_plane_spacing_2026-10-20.json").read_text()
    )["rows"]
    fractional = [r for r in rows if abs(r["spacing"] - 52.733333) < 1e-5]
    changes = [f"{r['before']['dots']} → {r['after']['dots']}" for r in fractional]
    scrolls = [r["cube"].split("_")[0].removeprefix("s") for r in fractional]
    assert (f"At a fractional spacing of {fractional[0]['spacing']:.2f} voxels the seed counts change "
            f"{', '.join(changes[:-1])} and {changes[-1]} on masks from Scrolls {', '.join(scrolls[:-1])} and "
            f"{scrolls[-1]}") in TEXT  # fmt: skip
    worst = max(abs(r["after"]["dots"] - r["before"]["dots"]) / r["before"]["dots"] for r in fractional)  # fmt: skip
    assert f"at most {100 * worst:.2f}%" in TEXT
    assert all(r["identical"] for r in rows if r["spacing"] == 64.0)
    assert "the default 64-voxel seed spacing is unchanged" in TEXT


def _villa(rev: str, path: str) -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT / "villa"), "show", f"{rev}:{path}"],
            capture_output=True, text=True, check=True,
            # villa is a blob:none partial clone: a missing object must skip, not fetch
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        ).stdout  # fmt: skip
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"villa {rev} not in this checkout's submodule objects")


@pytest.mark.parametrize(
    "quote, path, now",
    [
        ("We discourage standalone analytic, auditing or evaluation tools, and instead encourage work that directly "
         "**advances unwrapping or ink detection**.", "34_prizes.md", True),
        ("Fixes for issues that are theoretically wrong but rarely or never cause problems in practice are unlikely "
         "to be awarded.", "34_prizes.md", True),
        ("Reveal **insightful, actionable** information", "34_prizes.md", False),
        ("facilitated improvements to unwrapping or ink detection", "34_prizes.md", False),
        ("improvements to tooling", "34_prizes.md", True),
        ("several bugfix PRs on our [villa](https://github.com/ScrollPrize/villa) monorepo", "34_prizes.md", False),
        ("This is why better diagnostics matter just as much as better models", "37_2026_open_problems.md", False),
    ],
)  # fmt: skip
def test_each_quoted_criterion_is_villa_s_wording(quote, path, now):
    """Quoted in the draft; present in villa at the rollover when added, and only before #2450 when removed."""
    assert f"“{quote}" in TEXT
    after = _villa(OPENED, f"scrollprize.org/docs/{path}")
    before = _villa(f"{CRITERIA}^", f"scrollprize.org/docs/{path}")
    assert (quote in after, quote in before) == (
        (True, False) if now else (False, True)
    )


def test_the_seed_heading_entry_quotes_the_fix_not_the_sheet_heading():
    """The queued fix is finding 100's `keep` arm; ×1.20/×1.43 are its `sheet` arm, which the draft does not propose."""
    d = json.loads((ROOT / f"reports/{FINDINGS[100]}.json").read_text())
    b, rows = d["baseline_rows_tol2"], d["rows_tol2"]
    s5 = ["s5_13497_01497_02497_256", "s5_16997_03997_04497_256"]
    keep = [rows["keep"][c]["coverage"] / b[c]["coverage"] for c in s5]
    sheet = [rows["sheet"][c]["coverage"] / b[c]["coverage"] for c in s5]
    section = " ".join(_section("Queued, not posted").split())
    assert (f"is finding 100's two held-out Scroll-5 cubes. The fix itself (finding 100's `keep` arm) raised their "
            f"coverage ×{keep[0]:.2f} and ×{keep[1]:.2f}.") in section  # fmt: skip
    assert (
        f"The ×{sheet[0]:.2f} and ×1.43 in finding 100 belong to a heading along the sheet"
        in section
    )
    assert round(sheet[1], 3) == 1.425  # finding 100's report rounds it to 1.43


def test_the_seed_heading_entry_s_rebase_is_the_stubbed_record():
    record = (
        ROOT / "reports/evidence/villa_volume_seed_heading_tests_eab6108b9_stubbed.txt"
    ).read_text()
    villa = re.search(r"^villa ([0-9a-f]{40}) \(", record, re.M)[1]
    section = " ".join(_section("Queued, not posted").split())
    assert f"the rebase onto villa main `{villa[:9]}`" in section
    assert "STUBBED" in record.splitlines()[0]
    assert "Those tests were run with the native readers stubbed only." in section


def test_finding_103_s_skip_figures_are_its_record():
    """How often the skip occurs: no unseen cube reached the registered 0.20 share, and the one that came nearest."""
    v = json.loads((ROOT / f"reports/{FINDINGS[103]}.json").read_text())["verdict"]
    share, gain = v["skip_share"], v["coverage_factor"]
    most = max(share, key=share.get)
    assert v["decision"] == "NO_HIGH_SKIP_CUBE" and v["high_skip_cubes"] == []
    assert max(share.values()) < 0.20
    section = " ".join(_section("Queued, not posted").split())
    assert (f"Finding 103 found no unseen cube that skipped 20% of its seed dots: the most was {share[most]:.3f}, "
            f"which gained {gain[most]:.3f}×.") in section  # fmt: skip


def test_each_finding_cited_is_the_report_it_names():
    assert {int(n) for n in re.findall(r"\b[Ff]inding (\d+)", TEXT)} == set(FINDINGS)
    for n, stem in FINDINGS.items():
        title = (ROOT / f"reports/{stem}.md").read_text().splitlines()[0]
        assert re.match(rf"(# )?Finding {n}: ", title), title
    links = re.findall(r"\[finding (\d+)\]\(\.\./reports/(\S+?)\.md\)", TEXT)
    assert links and all(FINDINGS[int(n)] == stem for n, stem in links)


def test_the_splice_entry_is_the_polyline_record():
    s = json.loads(
        (
            ROOT / "reports/evidence/neural_tracer_splice_polylines_2026-11-06.json"
        ).read_text()
    )
    assert s["finding"] == f"reports/{FINDINGS[105]}.json"
    h = s["summary"]["held_out"]
    m = h["tol2"]["merges"]
    section = " ".join(_section("Queued, not posted").split())
    assert (f"a median +{round(100 * h['tol4']['median_gain_poly'])}% at tolerance 4 and "
            f"+{100 * h['tol2']['median_gain_poly']:.1f}% at tolerance 2, with merges {m['base']:,} → {m['poly']:,}") in section  # fmt: skip
    assert (
        h["tol2"]["cubes_gaining"] == h["tol4"]["cubes_gaining"] == 10
        and "raised ERLpen on every cube" in section
    )
    assert h["tol2"]["n"] == h["tol4"]["n"] == 10
    assert "on the ten held-out cubes, splicing them as polylines" in section


def test_villa_objects_are_read_without_a_lazy_fetch(monkeypatch):
    seen = {}

    def run(cmd, **kwargs):
        seen.update(kwargs.get("env") or {})
        raise subprocess.CalledProcessError(128, cmd)

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(pytest.skip.Exception):
        _villa("HEAD", "README.md")
    assert seen.get("GIT_NO_LAZY_FETCH") == "1"


def test_the_seam_trim_entry_is_finding_106s_record():
    d = json.loads((ROOT / "reports/afv_generator_block_seams.json").read_text())
    v = d["verdict"]
    rows = [r["rows"] for r in d["cubes"].values()]
    lost = [
        sum(r[f"real/{k}"]["crossings"]["lost"] for r in rows)
        for k in ("main", "patched")
    ]
    n = sum(sum(r["real/main"]["crossings"].values()) for r in rows)
    m = v["P3_merges_tol2"]
    section = " ".join(_section("Queued, not posted").split())
    assert v["decision"] == "SUPPORTED" and len(rows) == 8
    g = {t: statistics.median(r["real/patched"][t]["erl_merge_penalized"] / r["real/main"][t]["erl_merge_penalized"] - 1 for r in rows)
         for t in ("tol2", "tol4")}  # fmt: skip
    assert (round(g["tol4"], 4), round(g["tol2"], 4)) == (
        v["P2_median_gain_tol4"][0],
        v["P4_median_gain_tol2"][0],
    )
    assert (f"a median +{100 * g['tol4']:.1f}% at tolerance 4 and "
            f"+{100 * g['tol2']:.1f}% at tolerance 2, with merges {m[0]} → {m[1]} at tolerance 2") in section  # fmt: skip
    assert f"Lost face crossings rise, {lost[0]} → {lost[1]} of {n:,}." in section
    erl = [
        [r[f"real/{k}"][t]["erl_merge_penalized"] for k in ("main", "patched")]
        for r in rows
        for t in ("tol2", "tol4")
    ]
    assert (
        all(b > a for a, b in erl)
        and "trimming the cut ends raised ERLpen on every cube" in section
    )


def test_the_seam_trim_case_in_practice_is_finding_107s_record():
    d = json.loads((ROOT / f"reports/{FINDINGS[107]}.json").read_text())
    r, section = d["result"], " ".join(_section("Queued, not posted").split())
    m, p = r["rows"]["main"], r["rows"]["patched"]
    assert (
        d["verdict"]["decision"] == "BITES_AT_DEFAULTS"
        and "(`BITES_AT_DEFAULTS`)" in section
    )
    assert (
        (r["zone"], r["block"]) == (1024, 512)
        and "1024³ zone of the Scroll-3 scan at villa's default block size of 512"
        in section
    )
    assert (
        f"**On main:** {m['zone']['duplicated_share']:.3f} of the zone's written length"
        in section
    )
    assert f"**With the trim:** {p['zone']['duplicated_share']:.3f}." in section
    g = [
        100
        * (
            p["cube"][t]["erl_merge_penalized"] / m["cube"][t]["erl_merge_penalized"]
            - 1
        )
        for t in ("tol4", "tol2")
    ]
    c = 100 * (p["cube"]["tol4"]["coverage"] / m["cube"]["tol4"]["coverage"] - 1)
    assert (f"ERLpen rises {g[0]:+.1f}% at tolerance 4 and {g[1]:+.1f}% at tolerance 2, with merges "
            f"{m['cube']['tol2']['merges']} → {p['cube']['tol2']['merges']} at tolerance 2 and coverage "
            f"{c:.1f}% at tolerance 4").replace("coverage -", "coverage −") in section  # fmt: skip


def test_the_seam_trim_revision_is_finding_140s_record():
    r = json.loads((ROOT / f"reports/{FINDINGS[140]}.json").read_text())
    z = json.loads((ROOT / "reports/afv_generator_seam_repair_zone.json").read_text())["rows"]  # fmt: skip
    s, section = r["scroll3"], " ".join(_section("Queued, not posted").split())
    assert (
        r["verdict"] == "REPAIR_KEEPS_THE_GAIN" and "(`REPAIR_KEEPS_THE_GAIN`)" in TEXT
    )
    assert s["up_tol4"] == s["cubes"] == 8 and "Scroll-3 cubes, ERLpen rose on every cube" in section  # fmt: skip
    assert f"a median {100 * s['median_gain_tol4']:+.1f}% at tolerance 4" in section
    lost, d = s["lost_crossings"], s["duplicated_share_median"]
    assert (f"Lost face crossings were {lost['repaired']} against main's {lost['main']} (the first version's "
            f"{lost['trim']})") in section  # fmt: skip
    assert f"moved a median {100 * s['coverage_tol4_median_change']['repaired']:+.1f}%" in section  # fmt: skip
    assert f"same-family copy fell {d['main']:.3f} → {d['repaired']:.3f}" in section
    m, p = z["main"], z["repaired"]
    g = 100 * (p["cube"]["tol4"]["erl_merge_penalized"] / m["cube"]["tol4"]["erl_merge_penalized"] - 1)  # fmt: skip
    assert (f"that share fell {m['zone']['duplicated_share']:.3f} → {p['zone']['duplicated_share']:.3f}, and the "
            f"hand-traced cube's ERLpen rose {g:+.1f}% at tolerance 4") in section  # fmt: skip


def test_the_rest_of_the_seam_defect_is_finding_108s_record():
    d = json.loads((ROOT / f"reports/{FINDINGS[108]}.json").read_text())
    one = json.loads((ROOT / f"reports/{FINDINGS[106]}.json").read_text())["cubes"]
    section = " ".join(_section("Queued, not posted").split())
    assert d["verdict"]["decision"] == "SUPPORTED" and "(`SUPPORTED`)" in section
    rows = [d["cubes"][c]["rows"] for c in d["cubes"]]
    gain = {t: [r["trim+dup"][t]["erl_merge_penalized"] / r["trim"][t]["erl_merge_penalized"] - 1 for r in rows]
            for t in ("tol4", "tol2")}  # fmt: skip
    assert (
        all(x > 0 for x in gain["tol4"] + gain["tol2"])
        and "over the trim alone on every cube" in section
    )
    m = d["verdict"]["P3_merges_tol2"][0]
    assert (f"a median +{100 * statistics.median(gain['tol4']):.1f}% at tolerance 4 and "
            f"+{100 * statistics.median(gain['tol2']):.1f}% at tolerance 2, with merges {m[0]} → {m[1]} at "
            "tolerance 2") in section  # fmt: skip
    f = [d["cubes"][c]["rows"]["trim+dup"]["tol4"]["erl_merge_penalized"]
         / one[c]["rows"]["one/main"]["tol4"]["erl_merge_penalized"] for c in d["cubes"]]  # fmt: skip
    assert (
        f"eight blocks reach {min(f):.3f} to {max(f):.3f} of one block's ERLpen at tolerance 4"
        in section
    )


def test_the_seam_changes_on_other_scrolls_are_finding_109s_record():
    d = json.loads((ROOT / f"reports/{FINDINGS[109]}.json").read_text())
    section = " ".join(_section("Queued, not posted").split())
    assert d["verdict"]["decision"] == "CONFIRMED" and "(`CONFIRMED`)" in section
    cubes = d["cubes"]
    assert len(cubes) == 10 and sorted(c[:2] for c in cubes).count("s1") == 3

    def figures(names):
        rows = [cubes[c]["rows"] for c in names]
        gain = {t: [r["real/trim+dup"][t]["erl_merge_penalized"] / r["real/main"][t]["erl_merge_penalized"] - 1
                    for r in rows] for t in ("tol4", "tol2")}  # fmt: skip
        assert all(x > 0 for x in gain["tol4"] + gain["tol2"])
        m = [sum(r[f"real/{k}"]["tol2"]["merges"] for r in rows) for k in ("main", "trim+dup")]  # fmt: skip
        return (f"a median +{100 * statistics.median(gain['tol4']):.1f}% at tolerance 4 and "
                f"+{100 * statistics.median(gain['tol2']):.1f}% at tolerance 2"), f"with merges {m[0]} → {m[1]} at tolerance 2"  # fmt: skip

    big = [c for c in cubes if cubes[c]["block"] == 256]
    assert len(big) == 4 and all(cubes[c]["size"] == 512 for c in big)
    assert sum(cubes[c]["block"] == 128 for c in cubes) == 6
    gains, merges = figures(big)
    assert f"both changes raised ERLpen over main on every cube, {gains}, {merges}" in section  # fmt: skip
    gains, merges = figures(list(cubes))
    assert f"**All ten:** {gains}, up on every cube, {merges}" in section
    cov = [100 * (r["rows"]["real/trim+dup"]["tol4"]["coverage"] / r["rows"]["real/main"]["tol4"]["coverage"] - 1)
           for r in cubes.values()]  # fmt: skip
    assert all(x < 0 for x in cov)
    assert (f"coverage at tolerance 4 fell on every cube, a median {statistics.median(cov):.1f}%"
            .replace("median -", "median −")) in section  # fmt: skip


def test_the_orientation_defect_s_counts_are_the_catalog_record():
    """How often the recipe's orientation rule bites: the catalog volumes counted by their two flags."""
    r = json.loads((ROOT / "reports/evidence/catalog_orientation_flags_2026-11-22.json").read_text())  # fmt: skip
    c = r["volumes_by_case"]
    mirrored = c["mirrored_left_right"] + c["mirrored_top_bottom"]
    assert r["volumes_with_both_flags"] == r["volumes"] - c["unknown"]
    assert (f"of the {r['volumes_with_both_flags']} volumes in the open-data catalog with both flags set, the rule "
            f"holds on {c['rule_holds']}. {c['turned_180']} have z running top to bottom") in TEXT  # fmt: skip
    assert (
        f"On the {mirrored} volumes with left-handed coordinates it would come out mirrored"
        in TEXT
    )
    assert f"The other {c['unknown']} volumes have a flag unset" in TEXT
    assert (
        "20261119T152337Z" in r["source"]
        and "latest catalog snapshot, 2026-11-19" in TEXT
    )


def test_the_skip_s_figures_are_its_record():
    r = json.loads((ROOT / "reports/studio_skip_empty_windows.json").read_text())
    runs, ratio = r["runs"], r["time_ratio_skip_over_full"]
    largest = max(
        p["abs_difference"]["max"]
        for name, p in r["pairs"].items()
        if name.startswith("skip_")
    )
    assert r["verdict"] == "SKIP_ADOPTED"
    assert f"largest difference {largest:g}, no pixel across 0.5" in TEXT
    assert all(p["share_same_side_of_half"] == 1.0 for p in r["pairs"].values())
    assert (
        f"{ratio['w062']} and {ratio['w065']} of the full loop's time on two band windings"
        in TEXT
    )
    empty = [
        round(100 * (1 - runs[f"skip_{w}"]["run"] / runs[f"skip_{w}"]["windows"]))
        for w in ("w062", "w065")
    ]
    assert f"where {empty[0]}% and {empty[1]}% of the windows hold no CT" in TEXT
    own = round(
        runs["skip_pherc0211"]["seconds"] / runs["full_pherc0211"]["seconds"], 4
    )
    assert f"nearly all CT, {own}." in TEXT


OPEN_PRS = json.loads(
    (ROOT / "reports/evidence/villa_open_prs_2026-11-24.json").read_text()
)
PACIFIC = ZoneInfo("America/Los_Angeles")


def _open_list() -> str:
    lead = "**Open, and recommended for merging by villa's review**"
    return " ".join(DRAFT.split(lead, 1)[1].split("\n## ", 1)[0].split())


def test_the_open_prs_are_the_record_s_and_the_merged_one_moved_up():
    """The open list's check stamp, each entry's recommendation date and the orientation issue's state are the
    record's. A PR the record shows merged is in "Merged in November" with its date, and not in the open list."""
    checked = _utc(OPEN_PRS["checked_at_utc"]).astimezone(PACIFIC)
    section = _open_list()
    merged = sorted(n for n, pr in OPEN_PRS["prs"].items() if pr["state"] == "MERGED")
    assert merged == ["2463"]
    assert (
        f"(checked {checked:%Y-%m-%d %H:%M} Pacific: #2463 has merged, above; these two have not)"
        in " ".join(section.split())
    )
    listed = re.findall(
        r"\[villa #(\d+)\]\(https://github\.com/ScrollPrize/villa/pull/(\d+)\), "
        r"recommended (\d{4}-\d\d-\d\d) Pacific:",
        section,
    )
    assert [n for n, _, _ in listed] == ["2501", "2465"]
    for number, linked, day in listed:
        pr = OPEN_PRS["prs"][number]
        assert linked == number and pr["author"] == "jonmarrs"
        assert pr["state"] == "OPEN" and pr["merged_at"] is None
        recommended = _utc(pr["villa_review_recommends_merging_at"]).astimezone(PACIFIC)
        assert recommended.date().isoformat() == day
    above = " ".join(_section("Merged in November").split())
    for number in merged:
        pr = OPEN_PRS["prs"][number]
        day = _utc(pr["merged_at"]).astimezone(PACIFIC).date().isoformat()
        assert (
            f"[villa #{number}](https://github.com/ScrollPrize/villa/pull/{number}) (merged {day} Pacific; `{pr['merged_at']}`"
            in above
        )
        assert f"villa/pull/{number})," not in section
    issue = OPEN_PRS["orientation_issue"]
    assert issue["state"] == "OPEN" and issue["comments"] == 0
    assert f"]({issue['url']}), posted {_utc(issue['createdAt']).astimezone(PACIFIC):%Y-%m-%d}; open, with no reply at {checked:%Y-%m-%d %H:%M} Pacific)" in TEXT  # fmt: skip


def test_2501_s_entry_quotes_its_record():
    r = OPEN_PRS["pr_2501"]
    corr = r["recomputed_level2_chunk_correlations"]
    same = corr["Same-index 4×4 mean, median of the 17 slices"]
    pool = corr["4-deep pool, median of the 17 slices"]
    assert f"(median correlation {same}), not a 4-deep pool ({pool})" in TEXT
    assert (
        "AUC of 0.54 on the truncated level 2 and 0.91–0.93" in r["reporter_auc_line"]
    )
    assert "Those figures are the reporter's" in r["reporter_auc_line"]
    assert ("measured `ink_9um` at AUC 0.54 on the shortened level and 0.91 to 0.93 rebuilt from level 0. Those "
            "figures are the reporter's and were not rerun here.") in TEXT  # fmt: skip
    issue = OPEN_PRS["issue_2107"]
    assert ("in 18 of 33 surface volumes, pyramid level 2 holds only the first 17 of 65 depth slices while "
            "declaring z-scale 1") in issue["title"]  # fmt: skip
    assert ("in 18 of the 33 surface volumes of the `scrollprize/datasets` `ink/` bucket, level 2 holds only the "
            "first 17 of 65 depth slices while declaring a Z scale of 1 (#2107)") in TEXT  # fmt: skip
    prior = OPEN_PRS["pr_2256"]
    closed = _utc(prior["closed_at"]).astimezone(PACIFIC)
    assert prior["author_name"] == "Bryant Le" and prior["state"] == "CLOSED"
    assert (
        f"the rule is Bryant Le's, from his #2256, stale-closed on {closed:%Y-%m-%d}."
        in TEXT
    )
    review = r["review_port_and_renderer_line"]
    assert (
        "ports Bryant Le's rule from the stale-closed #2256 with his agreement"
        in review
    )
    assert "Main's renderer preserves depth in new renders" in review
    assert "main's renderer keeps depth in new renders" in TEXT
    assert issue["author"] == "EhimenNathan" and "#2107 is EhimenNathan's" in TEXT
    assert "@EhimenNathan and @AndreasHad04 for the pixel evidence" in r["credit_line"]
    assert "the PR thanks EhimenNathan and AndreasHad04 for the pixel evidence" in TEXT


def test_no_run_is_still_going_and_the_triage_entry_quotes_its_record():
    """Finding 138 has reported, so no section claims a run still going; its entry quotes its record and audit."""
    assert "Still running" not in DRAFT
    record = json.loads(
        (ROOT / "reports/first_letters_0211_band_triage.json").read_text()
    )
    assert record["verdict"] == "TRIAGE_FINDS_THE_TEXT"
    reg, audit = record["registered"], record["audit_after_the_result"]
    flat = " ".join(DRAFT.split())
    assert (
        f"ranks {reg['best_place_rank']}nd of {reg['windows']}; counting only the windows on their own grid, "
        f"{audit['grid_only']['best_place_rank']}th of {audit['grid_only']['windows']}"
        in flat
    )
    assert (
        audit["best_place_window"]["end_window"]
        and "without those windows the text ranks 9th" in flat
    )
    assert "[report](../reports/first_letters_0211_band_triage.md)" in flat
    assert "the network is Liam Warner's and Nicola Bodill's" in flat
    assert "PHerc. 0125" not in DRAFT


def test_the_wrong_hand_entry_quotes_its_record():
    """Finding 137's entry: the registered numbers of both arms and the net sheet steps of the checks after it."""
    record = json.loads(
        (ROOT / "reports/first_letters_0211_wrong_hand.json").read_text()
    )
    reg = record["registered"]
    assert record["verdict"] == "WRONG_HAND_READS_ALIKE"
    entry = TEXT.split(
        "**A fit declared to turn the wrong way, tested at the known place**", 1
    )[1]
    entry = entry.split("**Failures and fixes on the way:**", 1)[0]
    assert "(../reports/first_letters_0211_wrong_hand.md)" in entry
    w, r = reg["wrong"], reg["right"]
    assert (
        f"r {w['r']} on {w['cell_share']} of the winner's cells, against {r['r']} on {r['cell_share']}"
        in entry
    )
    net = sorted(
        v["net_dk_per_row"]
        for v in record["audit_after_the_result"]["seams"]["by_winding"].values()
    )
    assert f"a net {net[0]} to {net[-1]} sheets a turn" in entry
    assert "PHerc. 0125" not in DRAFT  # an eligible scroll: not named in this filing


def test_the_form_answers_quote_only_numbers_the_draft_states_above():
    """The paste-ready sections repeat numbers; each must already be stated above, where the other tests bind it to
    its record. A number that appears only in the answers has no test behind it."""
    head = '\n## "What is your contribution?"\n'
    body, rest = DRAFT.split(head, 1)
    answers = head + rest.split("\n## Filing-day checklist\n", 1)[0]
    for name in (
        '"What is your contribution?"',
        "Required disclosure — include it",
        "Do not add",
    ):
        assert f"\n## {name}\n" in answers
    number = re.compile(r"(?<![\w.])[−-]?\d+(?:,\d{3})*(?:\.\d+)?")
    flat_body = " ".join(body.split())
    missing = sorted({n for n in number.findall(answers) if n not in flat_body})
    assert missing == [], missing
    for heading in ("**(1) Which scroll data.**", "**(2) How it increases the probability of reading.**",
                    "**(3) What it enables that was not possible before.**", "**(4) Evidence.**"):  # fmt: skip
        assert heading in answers
    # the skip's timings were measured on an eligible scroll's windings: not quoted in the answers
    assert "0.5918" not in answers and "0.5781" not in answers
    # the evidence points at the known places' reports only, not at a glob that takes in eligible bands' reports
    assert (
        "`reports/first_letters_*.md`" not in answers
        and "`reports/studio_*.md`" not in answers
    )
    for path in re.findall(r"`(reports/[\w*]+\.md)`", answers):
        assert not any(s in path for s in ("0826", "0358", "0813", "0800", "0125")), (
            path
        )
        assert list(ROOT.glob(path)), path
    # nothing of a still-eligible scroll, by name
    for scroll in ("0826", "0358", "0813", "0800", "0125", "0191", "0257", "0268"):
        assert f"PHerc. {scroll}" not in answers and f"PHerc{scroll}" not in answers


def test_the_disclosure_lists_the_failed_predictions_as_the_reports_state_them():
    disclosure = " ".join(_section("Required disclosure — include it").split())
    for report, predicted, found in (
        ("first_letters_0211_reader_control", "`READER_PARTLY`", "`READER_AGREES`"),
        ("first_letters_0211_reader_v3", "`V3_CLOSER`", "`V3_NO_CLOSER`"),
    ):
        text = " ".join((ROOT / f"reports/{report}.md").read_text().split())
        assert f"I had predicted {predicted}" in text and f"**Verdict {found}**" in text
        assert f"{predicted} predicted, {found} found" in disclosure
    tiling = " ".join((ROOT / "reports/studio_published_tiling.md").read_text().split())
    assert "not as predicted (I predicted `PUBLISHED_TILING_ADOPTED`" in tiling
    assert "**Verdict `WINNERS_TILING_KEPT`**" in tiling
    wrong = json.loads(
        (ROOT / "reports/first_letters_0211_wrong_hand.json").read_text()
    )
    assert wrong["verdict"] == "WRONG_HAND_READS_ALIKE"
    triage = json.loads(
        (ROOT / "reports/first_letters_0211_band_triage.json").read_text()
    )
    assert triage["predictions"]["2_best_place_window_on_w035"]["result"] == "w033"
    assert triage["audit_after_the_result"]["grid_only"]["best_place_rank"] == 9
    assert "a high rank on w035 predicted, 2nd found, on w033" in disclosure


def test_the_seam_trim_revision_states_finding_140s_addendum_2():
    d = json.loads((ROOT / f"reports/{FINDINGS[140]}_after_2434.json").read_text())
    text = " ".join(TEXT.split())
    assert (
        d["verdict"] == "GAIN_HOLDS_AFTER_2434" and "(`GAIN_HOLDS_AFTER_2434`)" in text
    )
    assert "16 of the 22 figures the PR quotes are the same" in text


# --- the open-PR record's script, run against a stand-in for gh --------------------------------------------------

RECORDER = ROOT / "scripts/record_villa_open_prs.py"


def _recorder():
    spec = importlib.util.spec_from_file_location(
        "record_villa_open_prs_under_test", RECORDER
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _comment(login: str, body: str, at: str) -> dict:
    return {"author": {"login": login}, "body": body, "createdAt": at}


BODY_2501 = "\n".join(
    [
        "Refuse a pyramid level whose depth contradicts its Z scale. The pixel evidence is below.",
        "| Comparison | Level 0 | Level 2 |",
        "|---|---|---|",
        "| Same-index 4×4 mean, median of the 17 slices | 0.999964 |",
        "| 4-deep pool, median of the 17 slices | 0.5 | 0.18166 |",
        "   The issue reporter reported an ink_9um AUC of 0.54 on the truncated level 2.   ",
        "Thanks to @EhimenNathan and @AndreasHad04 for the pixel evidence.",
    ]
)
# What gh would return for each object read, before it keeps only the --json fields asked for.
GH_OBJECTS = {
    ("pr", "2463", "ScrollPrize/villa"): {
        "number": 2463,
        "title": "lasagna: flow-gate channels",
        "state": "MERGED",
        "mergedAt": "2026-11-24T14:10:01Z",
        "createdAt": "2026-11-06T19:27:56Z",
        "author": {"login": "jonmarrs", "name": "Jon"},
        "comments": [
            _comment(
                "villa-review",
                "Looks right. I recommend merging.",
                "2026-11-18T01:00:00Z",
            ),
            _comment(
                "villa-review",
                "Re-checked. I recommend merging.",
                "2026-11-20T20:28:46Z",
            ),
            _comment("someone", "I recommend merging.", "2026-11-21T00:00:00Z"),
            _comment("villa-review", "One question first.", "2026-11-22T00:00:00Z"),
        ],
        "body": "",
    },
    ("pr", "2465", "ScrollPrize/villa"): {
        "number": 2465,
        "title": "docs: uint8/uint16 mix",
        "state": "OPEN",
        "mergedAt": None,
        "createdAt": "2026-11-06T19:28:33Z",
        "author": {"login": "jonmarrs"},
        "comments": [
            _comment("someone", "I recommend merging.", "2026-11-20T00:00:00Z")
        ],
        "body": "",
    },
    ("pr", "2501", "ScrollPrize/villa"): {
        "number": 2501,
        "title": "Refuse a pyramid level whose depth contradicts its Z scale (fixes #2107)",
        "state": "OPEN",
        "mergedAt": None,
        "createdAt": "2026-11-10T18:28:04Z",
        "author": {"login": "jonmarrs"},
        "comments": [
            _comment(
                "villa-review",
                "First pass.\nThis PR ports an older rule.",
                "2026-11-15T00:00:00Z",
            ),
            _comment(
                "villa-review",
                "I recommend merging.\n  This PR ports Bryant Le's rule from #2256.  ",
                "2026-11-22T05:12:19Z",
            ),
            _comment("someone", "This PR ports nothing.", "2026-11-23T00:00:00Z"),
        ],
        "body": BODY_2501,
    },
    ("issue", "2107", "ScrollPrize/villa"): {
        "title": "ink/ label bucket: level 2 holds only 17 of 65 slices",
        "author": {"login": "EhimenNathan", "name": "Ehimen"},
        "state": "OPEN",
    },
    ("pr", "2256", "ScrollPrize/villa"): {
        "author": {"login": "bnleft", "name": "Bryant Le"},
        "state": "CLOSED",
        "closedAt": "2026-11-06T08:14:48Z",
    },
    ("issue", "2", "Nieuwlaar/pherc343-first-letters"): {
        "state": "OPEN",
        "comments": [{"body": "a"}, {"body": "b"}],
        "createdAt": "2026-11-23T03:11:52Z",
    },
}


def _stand_in_gh(objects: dict, calls: list):
    def gh(*args: str) -> dict:
        calls.append(args)
        kind, verb, number, flag, repo, json_flag, fields = args
        assert (verb, flag, json_flag) == ("view", "-R", "--json"), args
        found = objects.get((kind, number, repo))
        if found is None:
            raise subprocess.CalledProcessError(1, ["gh", *args])
        return {field: found[field] for field in fields.split(",")}

    return gh


def _record(tmp_path, monkeypatch, objects=None):
    module = _recorder()
    calls: list = []
    monkeypatch.setattr(module, "gh", _stand_in_gh(objects or GH_OBJECTS, calls))
    out = tmp_path / "villa_open_prs.json"
    before = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    module.main(str(out))
    after = dt.datetime.now(dt.timezone.utc)
    return out, json.loads(out.read_text()), calls, (before, after)


def test_the_recorder_writes_what_gh_reports(tmp_path, monkeypatch, capsys):
    out, record, _, (before, after) = _record(tmp_path, monkeypatch)
    stamp = record.pop("checked_at_utc")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp)
    assert before <= _utc(stamp) <= after
    assert record == {
        "how": "scripts/record_villa_open_prs.py: gh pr view / gh issue view (read-only)",
        "prs": {
            "2463": {
                "title": "lasagna: flow-gate channels",
                "state": "MERGED",
                "merged_at": "2026-11-24T14:10:01Z",
                "created_at": "2026-11-06T19:27:56Z",
                "author": "jonmarrs",
                # villa-review's latest recommendation; another author's, and a later review without one, do not count.
                "villa_review_recommends_merging_at": "2026-11-20T20:28:46Z",
            },
            "2465": {
                "title": "docs: uint8/uint16 mix",
                "state": "OPEN",
                "merged_at": None,
                "created_at": "2026-11-06T19:28:33Z",
                "author": "jonmarrs",
                "villa_review_recommends_merging_at": None,
            },
            "2501": {
                "title": "Refuse a pyramid level whose depth contradicts its Z scale (fixes #2107)",
                "state": "OPEN",
                "merged_at": None,
                "created_at": "2026-11-10T18:28:04Z",
                "author": "jonmarrs",
                "villa_review_recommends_merging_at": "2026-11-22T05:12:19Z",
            },
        },
        "pr_2501": {
            # The figure is the row's last cell.
            "recomputed_level2_chunk_correlations": {
                "Same-index 4×4 mean, median of the 17 slices": 0.999964,
                "4-deep pool, median of the 17 slices": 0.18166,
            },
            "reporter_auc_line": "The issue reporter reported an ink_9um AUC of 0.54 on the truncated level 2.",
            "credit_line": "Thanks to @EhimenNathan and @AndreasHad04 for the pixel evidence.",
            # From villa-review's latest comment, not an earlier one or another author's.
            "review_port_and_renderer_line": "This PR ports Bryant Le's rule from #2256.",
        },
        "orientation_issue": {
            "url": "https://github.com/Nieuwlaar/pherc343-first-letters/issues/2",
            "state": "OPEN",
            "comments": 2,
            "createdAt": "2026-11-23T03:11:52Z",
        },
        "issue_2107": {
            "title": "ink/ label bucket: level 2 holds only 17 of 65 slices",
            "author": "EhimenNathan",
            "state": "OPEN",
        },
        "pr_2256": {
            "author": "bnleft",
            "author_name": "Bryant Le",
            "state": "CLOSED",
            "closed_at": "2026-11-06T08:14:48Z",
        },
    }
    text = out.read_text()
    assert text.endswith("}\n") and "4×4" in text
    assert capsys.readouterr().out == text


def test_the_recorder_only_views(tmp_path, monkeypatch):
    _, _, calls, _ = _record(tmp_path, monkeypatch)
    assert {(kind, verb) for kind, verb, *_ in calls} == {
        ("pr", "view"),
        ("issue", "view"),
    }
    assert {(kind, number, repo) for kind, _, number, _, repo, *_ in calls} == set(
        GH_OBJECTS
    )


def test_an_author_without_a_name_is_recorded_as_none(tmp_path, monkeypatch):
    objects = dict(GH_OBJECTS)
    objects[("pr", "2256", "ScrollPrize/villa")] = {
        "author": {"login": "bnleft"},
        "state": "CLOSED",
        "closedAt": "2026-11-06T08:14:48Z",
    }
    _, record, _, _ = _record(tmp_path, monkeypatch, objects)
    assert record["pr_2256"]["author_name"] is None


@pytest.mark.parametrize("hits", [0, 2])
def test_a_quoted_line_must_be_the_only_one(hits):
    text = "\n".join(["intro"] + ["  needle here  "] * hits)
    with pytest.raises(SystemExit, match=f"'needle': {hits} lines"):
        _recorder().line_with(text, "needle")
    assert (
        _recorder().line_with("intro\n  needle here  \nend", "needle") == "needle here"
    )


def test_gh_reads_the_cli_s_json_and_stops_on_its_failure(tmp_path, monkeypatch):
    module = _recorder()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    args_file = tmp_path / "args"
    gh = bin_dir / "gh"
    gh.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$@" > {args_file}\n'
        'if [ "$3" = "404" ]; then echo "not found" >&2; exit 1; fi\n'
        'echo \'{"state": "OPEN"}\'\n'
    )
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    assert module.gh("pr", "view", "1", "-R", "o/r", "--json", "state") == {
        "state": "OPEN"
    }
    assert args_file.read_text().split() == [
        "pr",
        "view",
        "1",
        "-R",
        "o/r",
        "--json",
        "state",
    ]
    with pytest.raises(subprocess.CalledProcessError):
        module.gh("pr", "view", "404", "-R", "o/r", "--json", "state")


@pytest.mark.parametrize("day", ["2026-11-23", "2026-11-24"])
def test_each_committed_record_has_the_recorder_s_shape(tmp_path, monkeypatch, day):
    _, fresh, _, _ = _record(tmp_path, monkeypatch)
    committed = json.loads(
        (ROOT / f"reports/evidence/villa_open_prs_{day}.json").read_text()
    )

    def keys(record):
        return {
            name: sorted(value) if isinstance(value, dict) else None
            for name, value in record.items()
        } | {f"prs/{n}": sorted(pr) for n, pr in record["prs"].items()}

    assert keys(committed) == keys(fresh)
    assert committed["how"] == fresh["how"]


def _merged_list() -> str:
    """The "Merged in November" entries: the section up to the open list's lead."""
    lead = "**Open, and recommended for merging by villa's review**"
    return _section("Merged in November").split(lead, 1)[0]


def _merged_entry(number: str) -> str:
    entries = " ".join(_merged_list().split())
    return entries.split(f"[villa #{number}]", 1)[1].split("* [villa #", 1)[0]


def test_a_merged_pr_keeps_the_record_s_recommendation_date():
    """A PR moved up from the open list keeps the date villa's review recommended it, as the record gives it."""
    merged = [n for n, pr in OPEN_PRS["prs"].items() if pr["state"] == "MERGED"]
    assert merged
    for number in merged:
        stamp = OPEN_PRS["prs"][number]["villa_review_recommends_merging_at"]
        day = _utc(stamp).astimezone(PACIFIC).date().isoformat()
        assert (
            f"recommended for merging by villa's review on {day} Pacific"
            in _merged_entry(number)
        )


def test_the_draft_counts_its_november_merges():
    entries = re.findall(r"^\* \[villa #\d+\]", _merged_list(), re.M)
    words = {2: "two", 3: "three", 4: "four", 5: "five"}
    assert (
        f"villa #2258, the first of November's {words[len(entries)]} merges so far"
        in TEXT
    )


def test_the_strategy_states_the_record_s_merge_and_check_times():
    """The research strategy's upstream note gives the merge's time and the check's time in Pacific, as the record
    does. It names the PRs still open, and its short merge commit is the one the draft links."""
    strategy = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
    checked = _utc(OPEN_PRS["checked_at_utc"]).astimezone(PACIFIC)
    for number, pr in OPEN_PRS["prs"].items():
        link = f"[#{number}](https://github.com/ScrollPrize/villa/pull/{number})"
        if pr["state"] == "MERGED":
            merged = _utc(pr["merged_at"]).astimezone(PACIFIC)
            note = strategy.split(f"{link} merged on ", 1)[1]
            assert note.startswith(
                f"November {merged.day} ({merged:%H:%M} Pacific, merge commit `"
            )
            short = note.split("`", 2)[1]
            commit = re.search(
                r"\(https://github\.com/ScrollPrize/villa/commit/([0-9a-f]{40})\)",
                _merged_entry(number),
            )
            assert len(short) >= 7 and commit and commit.group(1).startswith(short)
        else:
            open_list = strategy.split(
                f"At the November {checked.day} upstream check ({checked:%H:%M} Pacific),",
                1,
            )
            assert link in open_list[1].split("were open and unmerged", 1)[0]


# --- review of #573: the route's figures in the body and the answers, held to their records -----------------------


def _report_record(stem):
    return json.loads((ROOT / f"reports/{stem}.json").read_text())


def _form_answers():
    head = '\n## "What is your contribution?"\n'
    return " ".join(
        DRAFT.split(head, 1)[1].split("\n## Filing-day checklist\n", 1)[0].split()
    )


def _signed(value):
    """Two places, with the draft's minus sign."""
    return f"{value:.2f}".replace("-", "−")


def test_the_route_s_correlations_in_the_body_and_the_answers_are_their_records():
    """The end-to-end read at PHerc. 211, our own fit at PHerc. 343, and the released readers at PHerc. 211: each r and
    its controls, where the body states them and where the answers repeat them."""
    answers = _form_answers()
    e2e = _report_record("first_letters_0211_studio_e2e")["registered"]
    own = _report_record("first_letters_343_studio_own")["registered"]
    control = _report_record("first_letters_0211_reader_control")["registered"]
    assert (f"give r = {_signed(e2e['r'])} against the winner's map (reversed planes "
            f"{_signed(e2e['control_wrong_side'])}, slid {_signed(e2e['control_slid']['largest_absolute'])})") in TEXT  # fmt: skip
    assert (f"draws the winner's letters at PHerc. 211: r = {_signed(e2e['r'])} against the winner's map, reversed "
            f"planes {_signed(e2e['control_wrong_side'])}.") in answers  # fmt: skip
    assert (f"give r = {_signed(own['r'])} against Studio's map of that surface (reversed planes "
            f"{_signed(own['control_wrong_side'])}, slid {_signed(own['control_slid']['largest_absolute'])})") in TEXT  # fmt: skip
    assert (
        f"At PHerc. 343 our fit's windings give r = {_signed(own['r'])} and draw the same letters."
        in answers
    )
    assert f"r = {_signed(control['r'])} against controls of {_signed(control['control_slid']['largest_absolute'])} and below" in TEXT  # fmt: skip
    assert (
        f"the same place gives r = {_signed(control['r'])} and no readable letter"
        in answers
    )


def test_the_band_s_cost_and_its_read_in_the_body_and_the_answers_are_their_records():
    """The 1,500-slice fit's steps and time, and the whole-band read's windings."""
    answers = _form_answers()
    band = _report_record("first_letters_0211_winner_band")
    fit = band["steps"]["fit_full"]
    slices = f"{band['band'][1] - band['band'][0]:,}"
    hours, minutes = fit["seconds"] // 3600, fit["seconds"] % 3600 // 60
    windings = _report_record("first_letters_0211_band_triage")["windings_read"]
    assert f"the recipe's {fit['steps']:,}-step fit of a {slices}-slice band around the surface ({hours} h {minutes} min," in TEXT  # fmt: skip
    assert (
        f"a {slices}-slice band fitted in {hours} h {minutes} min and {windings} windings read"
        in answers
    )
    assert (
        f"the way we read eligible bands: {windings} windings, and every window scored"
        in TEXT
    )


# --- review of #574: the villa-only submission draft, held to the records -----------------------------------------

SUBMIT_DRAFT = (ROOT / "docs/PRIZE_FILING_2026-11_SUBMIT_DRAFT.md").read_text()


def test_the_villa_only_draft_s_seeding_figures_are_2258_s_record():
    """#574's narrower draft (the two villa merges only, not the entry filed) states villa #2258's seeding figures; they
    are its record's, as the main draft's are."""
    text = " ".join(SUBMIT_DRAFT.split())
    rows = json.loads(
        (ROOT / "reports/villa_fractional_plane_spacing_2026-10-20.json").read_text()
    )["rows"]
    fractional = [r for r in rows if abs(r["spacing"] - 52.733333) < 1e-5]
    changes = [f"{r['before']['dots']:,} → {r['after']['dots']:,}" for r in fractional]
    worst = max(
        abs(r["after"]["dots"] - r["before"]["dots"]) / r["before"]["dots"]
        for r in fractional
    )
    assert (
        f"{', '.join(changes[:-1])} and {changes[-1]} (at most {100 * worst:.2f}% change)"
        in text
    )
    scrolls = [r["cube"].split("_")[0].removeprefix("s") for r in fractional]
    assert f"masks from Scrolls {', '.join(scrolls[:-1])} and {scrolls[-1]}." in text
    first = next(r for r in fractional if r["cube"].startswith("s1_"))

    def first_three(planes):
        return ", ".join(
            sorted((p for p in planes if p.startswith("z")), key=lambda p: int(p[1:]))[
                :3
            ]
        )

    assert (f"At {first['spacing']:.4f} voxels on one Scroll 1 mask, the first three planes changed from "
            f"{first_three(first['before']['planes'])} to {first_three(first['after']['planes'])}.") in text  # fmt: skip
    assert all(r["identical"] for r in rows if r["spacing"] == 64.0)
    assert "Default 64-voxel seeding was unchanged." in text


def test_the_villa_only_draft_s_urls_and_merge_times_are_the_records():
    """Its URL field is the filed entry's two merges, and each merge's Pacific day and UTC stamp are the ones the main
    draft and the open-PR record give."""
    text = " ".join(SUBMIT_DRAFT.split())
    urls = (
        SUBMIT_DRAFT.split("## URL field", 1)[1]
        .split("```text\n", 1)[1]
        .split("\n```", 1)[0]
        .split("\n")
    )
    filed = json.loads(
        (
            ROOT / "reports/evidence/november_prize_submission_2026-11-29.json"
        ).read_text()
    )
    assert sorted(urls) == [
        f"https://github.com/ScrollPrize/villa/pull/{n}"
        for n in filed["merged_villa_prs"]
    ]
    merged = re.findall(
        r"\[Villa #(\d+)\]\(\S+?\) \(merged (\d{4}-\d\d-\d\d) Pacific; `(\S+)`\)", text
    )
    assert sorted(n for n, _, _ in merged) == sorted(
        str(n) for n in filed["merged_villa_prs"]
    )
    main = dict(
        re.findall(
            r"\[villa #(\d+)\]\(\S+?\) \(merged \d{4}-\d\d-\d\d Pacific; `(\S+)`", TEXT
        )
    )
    recorded = json.loads(
        (ROOT / "reports/evidence/villa_open_prs_2026-11-24.json").read_text()
    )["prs"]
    for number, day, stamp in merged:
        assert (
            _utc(stamp).astimezone(ZoneInfo("America/Los_Angeles")).date().isoformat()
            == day
        )
        assert stamp == main[number]
        if number in recorded:
            assert stamp == recorded[number]["merged_at"]
