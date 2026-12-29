"""Bind the December filing draft to the round's rollover record, the villa PR record it quotes, and the measured
records of the work it names."""

import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DRAFT = (ROOT / "docs/PRIZE_FILING_2026-12_DRAFT.md").read_text()
TEXT = " ".join(DRAFT.split())
ROLLOVER = json.loads(
    (ROOT / "reports/evidence/december_form_rollover_2026-12-07.json").read_text()
)
VILLA = json.loads(
    (ROOT / "reports/evidence/villa_open_prs_2026-12-24.json").read_text()
)
PRS = {pr["number"]: pr for pr in VILLA["prs"]}
PACIFIC = ZoneInfo("America/Los_Angeles")
OPENED = "6d96303ad"  # villa #2858's merge, the rollover
# Still-eligible First Letters scrolls (PHerc. 211, 846 and 0358 have been awarded): nothing made from them is claimed.
ELIGIBLE = ("0125", "0175", "0191", "0257", "0268", "0483", "0490", "0800", "0813", "0826", "1203", "1218", "1545")  # fmt: skip


def _utc(stamp: str) -> dt.datetime:
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def _pacific_day(stamp: str) -> str:
    return f"{_utc(stamp).astimezone(PACIFIC):%Y-%m-%d}"


def _section(heading: str) -> str:
    return DRAFT.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def _url_field() -> list:
    block = _section("URL field").split("```", 2)[1]
    return [line.strip() for line in block.splitlines()[1:] if line.strip()]


def _record(stem: str) -> dict:
    return json.loads((ROOT / f"reports/{stem}.json").read_text())


def test_the_round_s_deadline_and_form_are_the_rollover_s():
    row = {r["number"]: r for r in ROLLOVER["rollover_prs"]}[2858]
    assert row["state"] == "MERGED"
    opened = row["merged_at"]
    assert (f"opened {_utc(opened):%Y-%m-%d %H:%M} UTC ({_pacific_day(opened)} Pacific)** with villa "
            f"[#2858](https://github.com/ScrollPrize/villa/pull/2858) (merge `{OPENED}`)") in TEXT  # fmt: skip
    assert f"**deadline {row['deadline_after']}**" in TEXT
    form = ROLLOVER["filing_form"]
    assert form["url"] == row["form_after"]
    assert DRAFT.count(form["url"]) == 2  # the round's form and the filing-day check
    assert ROLLOVER["expected_form_title"] == form["title"] == "December 2026 Progress Prizes"  # fmt: skip
    assert form["accepting_responses"] and ROLLOVER["filing_form_title_matches"]
    assert (f"the form is titled “{form['title']}”, answers HTTP {form['http_status']} and accepts "
            "responses") in TEXT  # fmt: skip
    checked = _utc(ROLLOVER["checked_at_utc"])
    assert f"passed on {checked:%Y-%m-%d} at {checked:%H:%M} UTC" in TEXT
    assert "--expected-title 'December 2026 Progress Prizes'" in DRAFT
    assert "--month 2026-12 --filing docs/PRIZE_FILING_2026-12_DRAFT.md" in TEXT


def test_the_form_was_checked_again_after_the_rules_last_changed():
    again = _record("evidence/december_form_rollover_2026-12-24")
    form = again["filing_form"]
    assert form["url"] == ROLLOVER["filing_form"]["url"]
    assert form["accepting_responses"] and again["filing_form_title_matches"]
    at = _utc(again["checked_at_utc"])
    assert (f"and again on {at:%Y-%m-%d} at {at:%H:%M} UTC "
            "([record](../reports/evidence/december_form_rollover_2026-12-24.json))") in TEXT  # fmt: skip


def test_the_url_field_is_exactly_the_december_merges():
    """Each merge in "Merged in December" is cited once in the URL field, with its Pacific date; with none, it says so."""
    section = " ".join(_section("Merged in December").split())
    merged = re.findall(
        r"\[villa #(\d+)\]\((\S+?)\) \(merged (\d{4}-\d\d-\d\d) Pacific", section
    )
    assert _url_field() == [url for _, url, _ in merged]
    record = {
        row["number"]: row["mergedAt"] for row in VILLA["merged_since_2026_12_01"]
    }
    assert {int(number) for number, _, _ in merged} == set(record)
    for number, url, day in merged:
        assert url == f"https://github.com/ScrollPrize/villa/pull/{number}"
        assert day == _pacific_day(record[int(number)])
    if not merged:
        assert f"None as of {_utc(VILLA['checked_at_utc']):%Y-%m-%d}." in section


def test_no_pr_is_open_and_the_time_limits_are_the_record_s():
    lines = " ".join(VILLA["time_limits"]["lines"])
    assert '"0 0 * * *"' in lines and "14 days ago" in lines and "28 days ago" in lines
    assert "keep-open" in lines
    assert f'timezone: "{PACIFIC.key}"' in lines
    section = " ".join(_section("Closed without merge").split())
    assert ("close a PR after 14 days without activity or once it is 28 days old, at a daily run scheduled for "
            "midnight Pacific unless labelled `keep-open`") in section  # fmt: skip
    assert (
        f"{VILLA['time_limits']['commit']}/{VILLA['time_limits']['path']}#L5-L6"
        in section
    )
    assert "\n## Open" not in DRAFT
    assert not [n for n, pr in PRS.items() if pr["state"] == "OPEN"]
    checked = _pacific_day(VILLA["checked_at_utc"])
    assert f"No villa PR of ours is open as of {checked}." in section
    # The words that described #2933 as open, or as able to change the case, are gone.
    for stale in ("unless it merges", "would change the case", "is open again"):
        assert stale not in TEXT, stale


def test_review_recommendations_are_distinct_from_current_pr_states():
    closed = _section("Closed without merge")
    listed = [int(n) for n in re.findall(r"(?m)^\* \[villa #(\d+)\]", closed)]
    assert sorted(listed) == sorted(
        n for n, pr in PRS.items() if pr["state"] == "CLOSED"
    )
    assert f"Villa closed {['three', 'four'][len(listed) - 3]} PRs" in closed
    for number in listed:
        assert f"#{number}" not in _section("Merged in December")
    heads = {2711: "a3ada154c", 2933: "56a19c6"}
    for number, head in heads.items():
        pr = PRS[number]
        section = " ".join(closed.split())
        latest = pr["villa_review_comments"][-1]
        assert any(
            s.startswith("I recommend merging") for s in latest["recommendation"]
        )
        assert pr["headRefOid"].startswith(latest["reviewed_head"]) and head.startswith(latest["reviewed_head"])  # fmt: skip
        assert (
            f"[villa #{number}](https://github.com/ScrollPrize/villa/pull/{number}), recommended "
            f"{_pacific_day(latest['at'])} Pacific at head `{head}`" in section
        )


def test_2880_is_listed_as_merged_with_the_record_s_merge_and_review():
    pr = PRS[2880]
    assert pr["state"] == "MERGED" and pr["mergedAt"]
    merged = " ".join(_section("Merged in December").split())
    review = pr["villa_review_comments"][-1]
    assert review["recommendation"] == ["I recommend merging."]
    assert pr["headRefOid"].startswith(review["reviewed_head"])
    assert (f"[villa #2880](https://github.com/ScrollPrize/villa/pull/2880) (merged {_pacific_day(pr['mergedAt'])} "
            f"Pacific by {pr['mergedBy']}, merge `{pr['mergeCommit'][:9]}`)") in merged  # fmt: skip
    assert (f"recommended merging on {_pacific_day(review['at'])} Pacific at head `{review['reviewed_head']}`"
            in merged)  # fmt: skip
    assert "The PR made no real-data run." in merged and "until measured" not in merged


def test_2880_s_real_data_before_and_after_are_the_run_record_s():
    """Before: stops at load. After: init and opt run, snap stops on the missing pred_dt; no surface written."""
    run = json.loads(
        (
            ROOT / "reports/evidence/villa_2880_init_snap_real_data_2026-12-18.json"
        ).read_text()
    )
    merged = " ".join(_section("Merged in December").split())
    before, after = run["steps"]["before"], run["steps"]["after"]
    assert run["villa_after"] == PRS[2880]["mergeCommit"]
    assert before["exit"] == after["exit"] == 1
    assert before["last_error"].endswith(
        "cylinder_seed missing required stage role(s): ['cyl_init']"
    )
    assert before["stages_completed"] == []
    assert (
        f"before #2880 the config stops at load in {before['seconds']} s with that error"
        in merged
    )
    stages = after["stages_completed"]
    assert [s["name"] for s in stages] == ["init", "opt"]
    assert "active loss 'pred_dt' missing forward artifact(s)" in after["last_error"]
    assert after["last_error"].startswith("RuntimeError: stage2.")
    assert not run["after_tifxyz_written"]
    seconds = sum(s["seconds"] for s in stages)
    assert (
        f"`init` and `opt` (1,500 steps in {seconds:.0f} s), then stops at the third, `snap`"
        in merged
    )
    assert "(`active loss 'pred_dt' missing forward artifact(s)`)" in merged
    assert "it still writes no surface" in merged
    manifests = run["published_lasagna_manifests"]
    assert manifests and all("pred_dt" not in m["channels"] for m in manifests.values())
    assert not any(
        any(s in key for s in ELIGIBLE) for key in manifests
    )  # no eligible scroll is cited
    assert "PHerc. 211, no longer eligible" in merged and "0211" not in ELIGIBLE
    assert (
        "Post hoc" not in merged
    )  # the post-hoc distances stay in the repro README, not the filing
    repro = ROOT / run["repro_dir"]
    for name, digest in run["repro_sha256"].items():
        assert hashlib.sha256((repro / name).read_bytes()).hexdigest() == digest, name


def test_2880_s_pred_dt_run_is_the_protocol_2_record_s():
    """With a pred_dt channel built by villa's builder: all three stages, a surface, its distance to the winner's."""
    run = json.loads(
        (
            ROOT / "reports/evidence/villa_2880_init_snap_pred_dt_2026-12-18.json"
        ).read_text()
    )
    merged = " ".join(_section("Merged in December").split())
    before, after = run["run2"]["before"], run["run2"]["after"]
    assert run["villa_fit"] == PRS[2880]["mergeCommit"]
    assert before["exit"] == 1 and before["stages_completed"] == []
    assert before["last_error"].endswith("missing required stage role(s): ['cyl_init']")
    assert (
        after["exit"] == 0 and after["tifxyz_written"] and after["last_error"] is None
    )
    assert [s["name"] for s in after["stages_completed"]] == ["init", "opt", "snap"]
    near = run["run2"]["after_vs_winner"]
    assert (
        near["compared_vertices"] == near["ours_valid_vertices"] < 1000
    )  # "on the winner's sheet" cannot apply
    assert (
        f"it runs all three and writes a surface in {after['seconds']} s, a median "
        f"{near['median_distance_vx']:.0f} voxels from the winner's surface, with "
        f"{100 * near['share_within']['10']:.1f}% of its {near['ours_valid_vertices']} vertices within 10"
    ) in merged
    # PROTOCOL_2.md's wording rule: the channel is ours, built with villa's builder from villa's published prediction
    assert (
        "Given a `pred_dt` channel we built with villa's own builder from villa's published surface prediction"
        in merged
    )
    assert "is not on the winner's sheet" in merged
    repro = ROOT / run["repro_dir"]
    for name, digest in run["repro_sha256"].items():
        assert hashlib.sha256((repro / name).read_bytes()).hexdigest() == digest, name


def test_2880_s_snap_stage_note_is_the_listing_record_s():
    """No published lasagna prediction set carries pred_dt; villa keeps the snap weight on purpose."""
    listing = json.loads(
        (
            ROOT / "reports/evidence/villa_published_lasagna_channels_2026-12-18.json"
        ).read_text()
    )
    run = json.loads(
        (
            ROOT / "reports/evidence/villa_2880_init_snap_real_data_2026-12-18.json"
        ).read_text()
    )
    merged = " ".join(_section("Merged in December").split())
    manifests = listing["manifests"]
    assert manifests and listing["manifests_with_pred_dt"] == []
    assert all("pred_dt" not in channels for channels in manifests.values())
    assert set(run["published_lasagna_manifests"]) <= set(manifests)
    assert (
        f"none of the {len(manifests)} lasagna prediction sets villa publishes carries one"
        in merged
    )
    assert f"{_pacific_day(listing['listed_at_utc'])})." in merged
    intent = listing["snap_stage_intent"]
    assert (
        f"{intent['author']} wrote on villa #{intent['pr']} "
        f'({_pacific_day(intent["at"])} Pacific) "{intent["sentence"][:-1]}."'
    ) in merged


def test_2880_s_how_often_is_the_window_record_s():
    """The config had no init mode from #900's merge to #2880's; only #2673 and #2880 quote the error."""
    w = json.loads(
        (ROOT / "reports/evidence/villa_init_snap_window_2026-12-18.json").read_text()
    )
    merged = " ".join(_section("Merged in December").split())
    broke, fixed = w["broke"], w["fixed"]
    assert (broke["number"], fixed["number"]) == (900, 2880) and broke[
        "state"
    ] == fixed["state"] == "MERGED"
    assert fixed["mergeCommit"] == PRS[2880]["mergeCommit"]
    assert (broke["init_mode_default_before"], broke["init_mode_default_after"]) == (
        "arc",
        "cylinder_seed",
    )
    assert (
        "init-mode" not in broke["config_args_after"]
        and "init-mode" not in fixed["config_args_before"]
    )
    assert fixed["config_args_after"]["init-mode"] == "shell-dir-crop"
    assert w["first_commit_with_error_text"] == broke["mergeCommit"]
    assert (
        w["days_between_merges"]
        == (_utc(fixed["mergedAt"]).date() - _utc(broke["mergedAt"]).date()).days
    )
    assert (f"the config went without an init mode for {w['days_between_merges']} days, from villa #900 (merged "
            f"{broke['mergedAt'][:10]})") in merged  # fmt: skip
    assert "init_snap.json" in w["configs_in_folder_at_fix"]
    assert f"({len(w['configs_in_folder_at_fix'])} in `lasagna/configs`)" in merged
    assert w["issues_and_prs_mentioning_error"]["numbers"] == [2673, 2880]
    assert (
        "except #2880 and #2673" in merged
        and "how many runs it stopped is not known" in merged
    )


def test_the_prs_the_time_limits_closed_are_the_record_s():
    closed = " ".join(_section("Closed without merge").split())
    for number, why, words in (
        (2711, "no activity for 14 days", "after 14 days without activity"),
        (2465, "no activity for 14 days", "after 14 days without activity"),
        (2933, "no activity for 14 days", "after 14 days without activity"),
        (2501, "open for 28 days without being merged", "once it was 28 days old"),
    ):
        pr = PRS[number]
        assert pr["state"] == "CLOSED" and pr["mergedAt"] is None
        assert len(pr["closing_comment"]) == 1 and why in pr["closing_comment"][0]
        assert (
            f"[villa #{number}](https://github.com/ScrollPrize/villa/pull/{number})"
            in closed
        )
        assert f"on {_pacific_day(pr['closedAt'])}, {words}" in closed
    for number in (2711, 2933):
        at = _utc(PRS[number]["closedAt"]).astimezone(PACIFIC)
        assert (
            f"Villa closed it on {at:%Y-%m-%d}, after 14 days without activity ({at:%H:%M} Pacific"
            in closed
        )
    pr = PRS[2501]
    assert _utc(pr["closedAt"]) >= _utc(pr["createdAt"]) + dt.timedelta(days=28)
    assert (
        f"recommended merging it on {_pacific_day(pr['villa_review_comments'][-1]['at'])} Pacific"
        in closed
    )
    assert pr["villa_review_comments"][-1]["recommendation"] == ["I recommend merging."]
    test = pr["community_test"]
    assert (
        "no false positives" in test["body"]
        and "against the real bucket" in test["body"]
    )
    assert f"a community member's test against the real bucket on {_pacific_day(test['at'])} found no false positives" in closed  # fmt: skip
    assert (
        "The same change was opened again as villa #2933 (below), which closed too."
        in closed
    )


def test_the_2711_figures_are_finding_140_s():
    record = _record("afv_generator_join_line")
    assert (record["finding"], record["addendum"]) == (140, 10)
    assert f"addendum {record['addendum']}" in TEXT and f"`{record['verdict']}`" in TEXT
    zone = record["zone"]
    before = zone["rows"]["main"]["zone"]["duplicated_share"]
    after = zone["rows"]["line"]["zone"]["duplicated_share"]
    assert f"written-twice share falls from {before:.4f} to {after:.4f}" in TEXT
    s3 = record["scroll3"]
    assert (f"rises on {s3['up_tol4']} of {s3['cubes']} (median +{100 * s3['median_gain_tol4']:.2f}%)") in TEXT  # fmt: skip
    times = zone["seconds"]
    ratio = times["line"] / times["main"]
    trim = zone["checks"]["line"]["seconds"]["trim_zone"]
    entry = " ".join(
        _section("Closed without merge").split("* [villa #2711]", 1)[1].split()
    )
    assert (
        f"{times['line']:,.1f} seconds against {times['main']:.1f} for main ({ratio:.2f}×)"
        in entry
    )
    assert f"{trim:.1f} seconds in the trim stage" in entry
    assert "cached predictions" in entry
    assert "excludes model inference and final AFV export" in entry


def test_the_finding_141_figures_are_its_record_s():
    record = _record("first_letters_0211_axis_tolerance")
    assert record["finding"] == 141 and f"`{record['verdict']}`" in TEXT
    arms = record["summary"]["arms"]
    right = arms["long"]["registered"]["right"]
    assert right == arms["cross"]["registered"]["right"]
    along = arms["long"]["registered"]["wrong"]
    across = arms["cross"]["registered"]["wrong"]
    assert (f"r {along['r']:.4f} on {along['cell_share']:.4f} of the mask cells along the crush and r "
            f"{across['r']:.4f} on {across['cell_share']:.4f} across it, against r {right['r']:.4f} on "
            f"{right['cell_share']:.4f} with the published axis") in TEXT  # fmt: skip


def test_the_finding_143_figures_are_its_record_s():
    record = _record("ink3d_v3_student")
    assert record["finding"] == 143 and record["verdict"] == "STUDENT_BELOW"
    student = record["student_mean_at_point_unrounded"]
    assert student < record["kill_line"]
    assert (f"scores {student:.3f} mean AUC on villa #2877's public PHerc0841 benchmark at 9.366 µm, against "
            f"{record['stos']['mean_at_point']:.3f} for `stos`. That is below the {record['kill_line']} line") in TEXT  # fmt: skip


def test_nothing_made_from_an_eligible_scroll_is_claimed_or_linked():
    """The contribution and the URL field name no still-eligible scroll; finding 143 waits for the owner."""
    claimed = _section('"What is your contribution?"') + "\n".join(_url_field())
    assert not [s for s in ELIGIBLE if s in claimed]
    assert "**Not filed: villa's 3D Ink Detection prize pilot**" in DRAFT
    assert "on 2026-12-09 the owner closed it" in TEXT
    assert "Not for this filing: anything made from a still-eligible scroll." in TEXT
    # The band reads merged since the November filing, each named with its scroll.
    assert ("(finding 142, PHerc. 0257; finding 144, PHerc. 0191), the fits of finding 145 (PHerc. 0813 and 0826)"
            in TEXT)  # fmt: skip
    assert {"0257", "0191", "0813", "0826"} <= set(ELIGIBLE)


def test_2933_names_the_group_required_for_the_depth_check():
    section = _section("Closed without merge")
    entry = " ".join(section.split("* [villa #2933]", 1)[1].split("\n* ", 1)[0].split())
    head = PRS[2933]["headRefOid"]
    source = f"https://github.com/ScrollPrize/villa/blob/{head}/vesuvius/src/vesuvius/ink_detection"
    assert f"({source}/volume_io.py#L93-L156)" in entry
    assert f"({source}/inference/infer.py#L1255-L1257)" in entry
    assert "open the pyramid group" in entry
    assert "standalone array skips the depth check" in entry
    # Native resolution still depends on the group's occupancy scan.
    inference = f"{source}/inference/infer.py"
    assert f"({inference}#L56)" in entry
    assert f"({inference}#L411-L437)" in entry
    assert f"({inference}#L1447-L1458)" in entry
    assert "level 3" in entry and "occupancy" in entry
    assert "zero patches" in entry and "all-zero TIFF" in entry
    assert "verified level-0 array directly" in entry


def test_2933_folder_retry_requires_a_fresh_output_and_verification():
    section = _section("Closed without merge")
    entry = " ".join(section.split("* [villa #2933]", 1)[1].split("\n* ", 1)[0].split())
    head = PRS[2933]["headRefOid"]
    source = f"https://github.com/ScrollPrize/villa/blob/{head}/vesuvius/src/vesuvius/ink_detection/inference/infer.py"
    assert f"({source}#L1556-L1587)" in entry
    assert f"({source}#L1650-L1655)" in entry
    assert f"({source}#L1461-L1470)" in entry
    assert "`--folder`" in entry and "before the depth check" in entry
    assert "unused `--output-prefix`" in entry and "`--roi` bounds" in entry
    assert "`segments_ran`" in entry and "`segments_skipped`" in entry
    assert "`input_resolution`" in entry and "`layer_indices`" in entry


def test_2933_native_fallback_cost_depends_on_the_parent_grid():
    section = _section("Closed without merge")
    entry = " ".join(section.split("* [villa #2933]", 1)[1].split("\n* ", 1)[0].split())
    head = PRS[2933]["headRefOid"]
    source = f"https://github.com/ScrollPrize/villa/blob/{head}/vesuvius/src/vesuvius/ink_detection/inference/infer.py"
    for lines in ("L1685-L1698", "L303-L335", "L1346-L1356"):
        assert f"({source}#{lines})" in entry

    # Dense square examples with no partial final stride. A patch that
    # only touches the half-open ROI boundary contributes no pixels.
    def count(parent, start, stop, stride):
        origins = range(0, parent - 128 + 1, stride)
        return sum(x < stop and x + 128 > start for x in origins) ** 2

    crop = count(512, 0, 512, 64)
    interior = count(1024, 256, 768, 64)
    disjoint = count(512, 0, 512, 128)
    assert f"512 × 512 crop takes {crop} patches" in entry
    assert f"centered in a 1024 × 1024 input takes {interior} patches" in entry
    assert f"{disjoint} patches at `--overlap 0`" in entry
    assert "50% overlap" in entry and "Hann" in entry
    assert "before occupancy filtering" in entry and "runtime" in entry


def test_2933_aligned_crop_preserves_parent_patch_origins():
    section = _section("Closed without merge")
    entry = " ".join(section.split("* [villa #2933]", 1)[1].split("\n* ", 1)[0].split())
    example = entry.split("**Preserving patch context.**", 1)[1].split(" * ", 1)[0]
    examples = re.findall(r"`--roi (\d+) (\d+) (\d+) (\d+)`", example)
    assert len(examples) == 2
    parent, local = [tuple(map(int, bounds)) for bounds in examples]
    assert parent == (128, 384, 128, 384)
    extract = re.search(r"extract \[(\d+), (\d+)\) on both axes", example)
    assert extract
    offset, end = map(int, extract.groups())
    assert tuple(x + offset for x in local) == parent
    assert f"{end - offset} × {end - offset} extract" in example

    # Dense, stride-aligned examples. Compare positions in original pixels.
    def starts(side, offset, bounds):
        def axis(lo, hi):
            return [
                x + offset
                for x in range(0, side - 128 + 1, 64)
                if lo < x + 128 and x < hi
            ]

        return {(y, x) for y in axis(*bounds[:2]) for x in axis(*bounds[2:])}

    reference = starts(512, 0, parent)
    assert starts(end - offset, offset, local) == reference
    clipped = starts(256, 128, (0, 256, 0, 256))
    assert clipped < reference
    shifted = starts(384, 96, tuple(x - 96 for x in parent))
    assert len(shifted) == len(reference) and shifted.isdisjoint(reference)
    assert f"{len(reference)} patch origins" in example
    assert f"retains only {len(clipped)}" in example


def test_2933_s_case_is_the_community_test_the_record_holds():
    """#2933's figures are the community member's test of the same change on #2501, as recorded."""
    section = " ".join(_section("Closed without merge").split())
    test = PRS[2501]["community_test"]
    body = test["body"]
    assert "opened all 32 current ink/ surface volumes" in body
    assert (
        "The 17 folders that still have the #2107 defect" in body
        and "are refused at levels 1-5" in body
    )
    assert (
        "The 7 folders that declare z-scale 2^k" in body
        and "the 8 phercparis4 folders" in body
    )
    assert "open at every level" in body and 32 == 17 + 7 + 8
    assert (f"(on #2501, {_pacific_day(test['at'])}) opened all 32 published `ink/` surface volumes: the 17 that still "
            "have #2107's defect are refused at levels 1 to 5 and open at level 0, and the other 15 open at every "
            "level. Those figures are the community member's.") in section  # fmt: skip
    assert "(fixes villa #2107, reported by EhimenNathan)" in section
    assert "The rule is Bryant Le's, from the closed villa #2256." in section


def test_the_builder_defect_note_is_the_pred_dt_record_s():
    record = _record("evidence/villa_2880_init_snap_pred_dt_2026-12-18")
    line = record["pred_dt_builder_line"]
    assert line["function"] == "_compute_pred_dt_slab" and "~m_gpu" in line["villa"] and "m_gpu == 0" in line["fixed"]  # fmt: skip
    since = re.fullmatch(
        r"(villa #\d+) \([0-9a-f]+, (\d{4}-\d\d-\d\d)\)", line["since"]
    )
    assert since
    run3 = record["run3"]
    assert run3["after"]["exit"] == 0 and run3["after"]["tifxyz_written"]
    median = run3["after_vs_winner"]["median_distance_vx"]
    assert median > record["run2"]["after_vs_winner"]["median_distance_vx"]
    assert ("villa's `_compute_pred_dt_slab` gives every voxel outside the predicted surfaces the same value, 80, "
            "the farthest distance the channel encodes") in TEXT  # fmt: skip
    assert f"(since {since.group(1)}, {since.group(2)}). One line fixes it." in TEXT
    assert (f"With it fixed, the same run writes its surface in {run3['after']['seconds']} s, a median "
            f"{median:.0f} voxels from the winner's surface") in TEXT  # fmt: skip
    issue = _record("evidence/villa_issue_3069_2026-12-19")
    assert (
        issue["url"] == f"https://github.com/ScrollPrize/villa/issues/{issue['number']}"
    )
    assert "`pred_dt`" in issue["title"] and "PROTOCOL_4.md" in issue["decided_by"]
    assert (
        f"[villa #{issue['number']}]({issue['url']}), opened {issue['created_pacific'][:10]}."
        in TEXT
    )


def test_the_owner_note_names_the_reported_defect_and_keeps_it_out_of_the_contribution():
    """The owner's note says #3069 is reported, as an issue, and (1) to (4) leave it out."""
    issue = _record("evidence/villa_issue_3069_2026-12-19")
    assert "only once it is reported" not in TEXT
    assert (f"The `pred_dt` builder defect is reported, as villa #{issue['number']} on "
            f"{issue['created_pacific'][:10]}, but as an issue, not a fix, so (1) to (4), which claim only what "
            "merged, leave it out") in TEXT  # fmt: skip
    for n in (1, 2, 3, 4):
        assert f"#{issue['number']}" not in _contribution_part(n), n


def _contribution_part(n: int) -> str:
    section = _section('"What is your contribution?"')
    # The part headings, "**(1) Which scroll data.**" and on; not the intro's "from **(1)** to the end of **(4)**".
    assert section.count(f"\n**({n}) ") == 1
    return " ".join(section.split(f"\n**({n}) ")[1].split(f"\n**({n + 1}) ")[0].split())


def test_the_contribution_claims_only_december_s_merges():
    """(2) names #2880 with its merge day and no open PR; open PRs move in only once merged."""
    claim = _contribution_part(2)
    merged = {
        row["number"]: row["mergedAt"] for row in VILLA["merged_since_2026_12_01"]
    }
    for number, at in merged.items():
        assert (f"[villa #{number}](https://github.com/ScrollPrize/villa/pull/{number}), merged on "
                f"{_pacific_day(at)}.") in claim  # fmt: skip
    for number, pr in PRS.items():
        if number not in merged:
            assert pr["mergedAt"] is None and f"#{number}" not in claim
    window = _record("evidence/villa_init_snap_window_2026-12-18")
    days = re.search(r"went without an init mode for (\d+) days", TEXT).group(1)
    assert f"For {days} days it stopped at load." in claim and days in json.dumps(
        window
    )
    run = _record("evidence/villa_2880_init_snap_real_data_2026-12-18")
    assert (
        "before #2880 the config stops at load in 2 s" in TEXT
        and "before #2880 it stops in 2 s" in claim
    )
    assert run is not None
    pred = _record("evidence/villa_2880_init_snap_pred_dt_2026-12-18")
    assert (
        f"all three, writing a surface in {pred['run2']['after']['seconds']} s."
        in claim
    )
    f141 = _record("first_letters_0211_axis_tolerance")["summary"]["arms"]
    along, across = (
        f141["long"]["registered"]["wrong"],
        f141["cross"]["registered"]["wrong"],
    )
    right = f141["long"]["registered"]["right"]
    assert (f"at r {along['r']:.4f} along the crush and r {across['r']:.4f} across it, against r {right['r']:.4f} "
            "with the published axis (finding 141). It covers less of the text: "
            f"{along['cell_share']:.4f} and {across['cell_share']:.4f} of the mask cells, against "
            f"{right['cell_share']:.4f}.") in claim  # fmt: skip
    assert "within about 15 sheets, the one offset tested" in claim
    assert "#2711" not in _contribution_part(3) + _contribution_part(1)
    assert "#2933" not in _contribution_part(3) + _contribution_part(1)


def test_the_disclosed_predictions_are_the_protocols_and_report_s():
    p2 = " ".join(
        (ROOT / "repro/villa_2880_init_snap/PROTOCOL_2.md").read_text().split()
    )
    p3 = " ".join(
        (ROOT / "repro/villa_2880_init_snap/PROTOCOL_3.md").read_text().split()
    )
    assert "The after-run writes a surface: moderate confidence (about 65%)." in p2
    assert "at most the opt stage's 13.28 voxels: low confidence (about 50%)" in p2
    assert (
        "nearer the winner's sheet than the buggy builder's 67.56 voxels: moderate confidence (about 75%)"
        in p3
    )
    assert "Its median is at most the opt stage's 13.28: about 50%" in p3
    pred = _record("evidence/villa_2880_init_snap_pred_dt_2026-12-18")
    run2, run3 = pred["run2"], pred["run3"]
    assert run2["after"]["tifxyz_written"]
    m2, m3 = (
        run2["after_vs_winner"]["median_distance_vx"],
        run3["after_vs_winner"]["median_distance_vx"],
    )
    assert m2 > 13.28 and m3 > m2 and m3 > 13.28
    assert (f"predicted at about 50%, not held ({m2:.2f}). Its other prediction, that a surface is written (about "
            "65%), held") in TEXT  # fmt: skip
    assert (f"a surface nearer the winner's than {m2:.2f} voxels, predicted at about 75%, and a median within 13.28, "
            f"about 50%, neither held ({m3:.2f})") in TEXT  # fmt: skip
    report = " ".join(
        (ROOT / "reports/first_letters_0211_axis_tolerance.md").read_text().split()
    )
    assert "Long `AXIS_READS_PARTLY`, cross `AXIS_READS_PARTLY`" in report and "not held for long, which read alike" in report  # fmt: skip
    assert (
        "finding 141: arm long `AXIS_READS_PARTLY` predicted, `AXIS_READS_ALIKE` found;"
        in TEXT
    )


def test_the_builder_defect_s_four_seeds_are_the_protocol_4_record_s():
    """Protocol 4: the fixed channel's surface further from the winner's at every seed, so an issue, as written."""
    run = _record("evidence/villa_2880_init_snap_pred_dt_seeds_2026-12-19")
    seeds = run["seeds"]
    assert len(seeds) == 4 and run["protocol"] == "PROTOCOL_4.md"
    worse = [
        s
        for s, r in seeds.items()
        if r["fixed"]["median_distance_vx"] > r["villa"]["median_distance_vx"]
    ]
    counted = sum(r["counts_for_fixed"] for r in seeds.values())
    assert counted == run["seeds_counting_for_fixed"] == 4 - len(worse)
    assert run["decision_by_rule"] == ("PR" if counted >= 3 else "ISSUE") == "ISSUE"
    for r in seeds.values():
        for arm in ("villa", "fixed"):
            assert r[arm]["exit"] == 0 and r[arm]["tifxyz_written"]
    # Saved before the first fit; the fits ran with the loop stopped and ended with it unpaused.
    first_fit = run["times_pacific"]["fits"][0]
    assert run["protocol_last_modified_pacific"] < first_fit.replace("T", " ")
    assert run["loop"]["stopped"] <= run["times_pacific"]["fits"][0] <= run["times_pacific"]["fits"][1] <= run["loop"]["unpaused"]  # fmt: skip
    words = {
        4: "all four",
        3: "three of the four",
        2: "two of the four",
        1: "one of the four",
    }
    assert (f"From four more seeds about 200 voxels away it did so at {words[len(worse)]} "
            "([record](../reports/evidence/villa_2880_init_snap_pred_dt_seeds_2026-12-19.json), protocol 4), so by "
            "the rule fixed before those fits, the defect went to villa as an issue, not as a fix: [villa #") in TEXT  # fmt: skip
    # villa's channel off the surface: 80, and 2x2 surface-edge blocks averaged by the writer to 80 + 12k
    values = run["channel_values"]["run2_outside_values"]
    assert sorted(int(v) for v in values) == [80 + 12 * k for k in range(4)]
    assert f"outside range {sum(values.values())}" in run["channel_values"]["output"][0]
    assert run["writer_downsample_check"]["output"][-1].endswith("True")
    repro = ROOT / run["repro_dir"]
    for name, digest in run["repro_sha256"].items():
        assert hashlib.sha256((repro / name).read_bytes()).hexdigest() == digest, name


def test_the_criteria_change_is_the_record_s():
    """villa #3012 changed what the Progress section favours after the round opened; the draft quotes old and new."""
    change = _record("evidence/december_criteria_change_2026-12-23")
    section = " ".join(_section("The criteria changed on December 14").split())
    assert "criteria have not changed" not in TEXT
    assert change["commit"].startswith("e1fc3e432") and "`e1fc3e432`" in section
    assert _pacific_day(change["committed_at"]) == "2026-12-14"
    assert (
        f"[villa #{change['pr']}](https://github.com/ScrollPrize/villa/pull/{change['pr']})"
        in section
    )
    added, removed, kept = (
        " ".join(change[k]).replace("*", "") for k in ("added", "removed", "bug_fixes")
    )
    for quote in (
        "Show side-by-side comparisons with existing methods",
        "on diverse real data, not just on one cherry-picked region",
    ):
        assert (
            f'"{quote}"' in section and quote in added and quote not in removed + kept
        )
    assert (
        '"quantitatively and/or qualitatively"' in section
        and "quantitatively and/or qualitatively" in removed
    )
    assert "Improve results quantitatively on real data" in added
    assert '"before/after screenshots, logs, etc."' in section
    assert "before/after screenshots, logs, etc." in kept


def test_the_first_letters_prize_is_closed_and_the_progress_text_did_not_move():
    closed = _record("evidence/first_letters_prize_closed_2026-12-25")
    section = " ".join(_section("The criteria changed on December 14").split())
    progress = closed["progress_section"]
    assert progress["sha256_after_3012"] == progress["sha256_at_this_commit"]
    assert progress["changed_lines_since_3012"] == [] and "byte for byte" in section
    assert _pacific_day(closed["merged_at"]) == "2026-12-24"
    assert f"[villa #{closed['pr']}](https://github.com/ScrollPrize/villa/pull/{closed['pr']}) (2026-12-24 Pacific) closed that prize" in section  # fmt: skip
    assert not any("First Letters" in p["title"] for p in closed["open_prizes"])
    strategy = " ".join((ROOT / "docs/RESEARCH_STRATEGY.md").read_text().split())
    top = strategy.split("**November 16 status")[0]
    assert "**December 25: the First Letters prize is closed.**" in top
    assert f"merge `{closed['commit'][:9]}`" in top
    assert closed["archive_page"]["awards_it_still_allowed"] == 4 and "up to four awards still unmade" in top  # fmt: skip
    for scroll in ("0125", "0191", "0257", "0800", "0813", "0826"):
        assert f"PHerc{scroll}" in closed["grand_prize_scrolls"] and scroll in top
    deadlines = {p["id"]: p["cadence"] for p in closed["open_prizes"]}
    assert "January 10th, 2027" in deadlines["3d-ink-detection"] and "3D Ink Detection (January 10, 2027;" in top  # fmt: skip
    for prize, name in (("grand-prize-2027", "the 2027 Grand Prize"), ("first-title", "PHerc. Paris. 4's title")):  # fmt: skip
        assert "June 25th, 2027" in deadlines[prize] and f"{name} (June 25, 2027)" in top  # fmt: skip


def test_the_0358_figures_are_their_records_and_are_not_claimed():
    v3 = _record("first_letters_0358_v3_on_winner_surface")
    traced = _record("first_letters_0358_corrected_trace")
    pilot = _record("first_letters_0358_local_trace_pilot")
    grown = _record("first_letters_0358_winding_surface")
    assert (v3["finding"], pilot["finding"], traced["finding"]) == (151, 152, 153)
    assert grown["finding"] == 154 and grown["verdict"] == "TRACE_DOES_NOT_HELP"
    entry = TEXT.split("**Not filed: what limits reading at PHerc. 0358's letters**")[1].split("**Not filed:")[0]  # fmt: skip
    r = v3["registered"]
    assert f"at r {r['r']} on the winners' surface and {r['our_surface_r_same_cells']} on ours" in entry  # fmt: skip
    z = traced["corrected"]["registered"]
    assert f"Z {z['Z']} against {z['our_windings_Z']} for our windings" in entry
    g = grown["registered"]
    assert g["our_windings_Z"] == z["our_windings_Z"]
    assert f"the one that reaches the most scores Z {g['Z']} (finding 154," in entry
    claimed = _section('"What is your contribution?"') + "\n".join(_url_field())
    assert "0358" not in claimed and not re.search(r"finding 15[1234]", claimed)


def test_the_scrollgt_submission_is_the_record_s_and_is_not_claimed():
    """One outside submission, AI-prepared, reproduced, and short of the bar: said as such, for its use by others."""
    record = _record("evidence/scrollgt_issue19_loomline_2026-12-24")
    issue, counts, cubes = record["issue"], record["counts"], record["cubes"]
    outside = [x["number"] for x in record["issues_and_prs_by_others"] if not x["is_pr"]]  # fmt: skip
    assert outside == [issue["number"]]  # so "first" holds
    rows = list(cubes.values())
    n = len(rows)
    assert n == counts["cubes"] == counts["reproduced"] == 21
    assert all(r["label_checks_pass"] and not r["card_fields_that_differ"] for r in rows)  # fmt: skip
    up = sum(r["erl_merge_penalized"] > r["cc_erl_merge_penalized"] for r in rows)
    down = sum(r["erl"] < r["cc_erl"] for r in rows)
    assert (up, down) == (
        counts["penalized_above_connected_components"],
        counts["erl_below_connected_components"],
    )
    assert counts["above_on_both"] == 0
    assert "AI agent" in record["submission"]["prepared_by"]
    claim = _contribution_part(2)
    assert (f"received its first leaderboard submission from outside this project on {_pacific_day(issue['created_at'])}, "
            f"on its {n} fiber cubes: Loomline, a fiber tracer whose author says an AI agent prepared it "
            f"([issue #{issue['number']}]({issue['url']})). Its unmodified code gave the submitted scores here on all "
            f"{n} cubes") in claim  # fmt: skip
    assert (f"merge-penalized expected run length is higher on {up} of {n} cubes and its raw one is lower on {down} of "
            f"{n}, so it does not clear the benchmark's bar, which is both.") in claim  # fmt: skip
    assert issue["url"] not in _url_field()
    assert (
        "ScrollGT, inkdelta and inkagree** are evaluation tools and are not claimed here."
        in TEXT
    )


def test_the_claim_says_what_2880_s_surface_does_not_show():
    """Every seed run with villa's own pred_dt channel counts: protocol 2's and protocol 4's four."""
    first = _record("evidence/villa_2880_init_snap_pred_dt_2026-12-18")["run2"]
    more = _record("evidence/villa_2880_init_snap_pred_dt_seeds_2026-12-19")["seeds"]
    medians = [first["after_vs_winner"]["median_distance_vx"]] + [
        r["villa"]["median_distance_vx"] for r in more.values()
    ]
    assert len(medians) == 5
    assert (f"From the five seeds tried with that channel, the surfaces are a median {min(medians):.0f} to "
            f"{max(medians):.0f} voxels from the winner's, so the fix lets the config run; it does not show a good "
            "surface.") in _contribution_part(2)  # fmt: skip
    before = _record("evidence/villa_2880_init_snap_real_data_2026-12-18")["steps"]["before"]  # fmt: skip
    error = before["last_error"].removeprefix("ValueError: ")
    assert f"the log ends in `{error}`, with no stage completed" in _contribution_part(4)  # fmt: skip
    assert before["stages_completed"] == []


def test_the_volumes_and_readers_item_is_its_records_and_says_its_limits():
    """Findings 158 (corrected key), 161 and 162: other people's volumes and readers, measured here."""
    ink = _record("new_reconstruction_ink")
    fixed = ink["corrected"]
    reader, v3 = (fixed["readers"][k]["all"] for k in ("ink9um", "reader_v3"))
    assert fixed["verdict"] == "NEW_READS_BETTER"
    claim = _contribution_part(2)
    r, ci = reader["mean_r"], reader["interval_95"]
    assert (f"their {reader['surfaces']} published surfaces from the new volumes: mean r {r['new']:.4f} against "
            f"{r['old']:.4f}, a gain of {reader['change']:.4f} (95% interval {ci['low']:.4f} to {ci['high']:.4f}), on "
            f"{reader['surfaces_better']} of {reader['surfaces']} surfaces (finding 158)") in claim  # fmt: skip
    sharp = fixed["sharpness"]["all"]["share_of_the_gain"]["S"]
    assert f"Sharpening the old volume recovers {sharp} of that gain." in claim
    assert v3["interval_95"]["low"] < 0 < v3["interval_95"]["high"]
    assert f"gains {v3['change']:.4f}, which is not clear of zero" in claim
    readers = _record("studio_vs_reader_v5")
    lead = readers["as_registered"]["v5_less_studio_on_new"]
    low, high = lead["interval"]
    assert (f"by {lead['change']:.4f} of ROC AUC on the new volume ({low:.4f} to {high:.4f}; finding "
            f"{readers['finding']})") in claim  # fmt: skip
    tuned = _record("tuned_reader_v5")
    lost = tuned["run_1447"]["tuned_on_new_against_v5"]
    assert f"lowered it there by {-lost['change']:.4f} (finding {tuned['finding']})" in claim  # fmt: skip
    assert "neither map shows a readable letter" in claim
    report = " ".join((ROOT / "reports/new_reconstruction_ink.md").read_text().split())
    assert "**Neither volume's `ink_9um` map shows a readable letter in either crop.**" in report  # fmt: skip
    # what was predicted, and the first figure the correction replaced
    assert "`ABOUT_THE_SAME` 50%, `NEW_READS_BETTER` 20%: wrong" in report
    assert "predicted at 50%, a gain at 20%; a gain found" in TEXT
    given = tuned["expected"]["tuned_on_new_against_v5"]
    assert (f"beats the released one predicted at {given['FIRST_READS_BETTER']:.0%}, one that loses to it at "
            f"{given['SECOND_READS_BETTER']:.0%}; it lost") in TEXT  # fmt: skip
    assert lost["verdict"] == "SECOND_READS_BETTER"
    first = ink["readers"]["ink9um"]["all"]["change"]
    assert f"the first gain was {first:.4f}." in TEXT
