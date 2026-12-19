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
    (ROOT / "reports/evidence/villa_open_prs_2026-12-18.json").read_text()
)
PRS = {pr["number"]: pr for pr in VILLA["prs"]}
PACIFIC = ZoneInfo("America/Los_Angeles")
OPENED = "6d96303ad"  # villa #2858's merge, the rollover
# Still-eligible First Letters scrolls (PHerc. 211 and 846 have been awarded): nothing made from them is claimed.
ELIGIBLE = ("0125", "0175", "0191", "0257", "0268", "0358", "0483", "0490", "0800", "0813", "0826", "1203", "1218", "1545")  # fmt: skip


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


def test_the_open_prs_and_their_time_limits_are_the_record_s():
    lines = " ".join(VILLA["time_limits"]["lines"])
    assert '"0 0 * * *"' in lines and "14 days ago" in lines and "28 days ago" in lines
    assert ("close a PR after 14 days without activity or once it is 28 days old, at a daily run scheduled for "
            "00:00 UTC") in TEXT  # fmt: skip
    section = " ".join(
        _section("Open, recommended for merging by villa's review").split()
    )
    for number in (2711,):
        pr = PRS[number]
        assert pr["state"] == "OPEN" and pr["mergedAt"] is None and "keep-open" not in pr["labels"]  # fmt: skip
        latest = pr["villa_review_comments"][-1]
        assert any(
            s.startswith("I recommend merging") for s in latest["recommendation"]
        )
        assert (
            f"[villa #{number}](https://github.com/ScrollPrize/villa/pull/{number})"
            in section
        )
    review = PRS[2711]["villa_review_comments"][-1]
    assert (
        f"recommended {_pacific_day(review['at'])} Pacific at head `a3ada154c`"
        in section
    )
    assert "a3ada154c".startswith(review["reviewed_head"])
    idle = _utc(PRS[2711]["updatedAt"]) + dt.timedelta(days=14)
    old = _utc(PRS[2711]["createdAt"]) + dt.timedelta(days=28)
    assert idle < old
    assert (f"first daily run after {idle:%Y-%m-%d %H:%M} UTC (14 days idle), and in any case after "
            f"{old:%Y-%m-%d %H:%M} UTC (28 days)") in section  # fmt: skip
    assert "villa #2501" not in section and "villa #2880" not in section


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
    """#2465 (14 days idle) and #2501 (28 days old) closed unmerged; the draft dates each and claims neither."""
    merged = " ".join(_section("Merged in December").split())
    assert "villa's PR time limits closed two of ours unmerged" in merged
    for number, why, words in (
        (2465, "no activity for 14 days", "after 14 days without activity"),
        (2501, "open for 28 days without being merged", "once it was 28 days old"),
    ):
        pr = PRS[number]
        assert pr["state"] == "CLOSED" and pr["mergedAt"] is None
        assert len(pr["closing_comment"]) == 1 and why in pr["closing_comment"][0]
        assert f"villa #{number} (" in merged
        assert f"on {_pacific_day(pr['closedAt'])}, {words}" in merged
    pr = PRS[2501]
    assert _utc(pr["closedAt"]) >= _utc(pr["createdAt"]) + dt.timedelta(days=28)
    assert (
        f"recommended merging it on {_pacific_day(pr['villa_review_comments'][-1]['at'])} Pacific"
        in merged
    )
    assert pr["villa_review_comments"][-1]["recommendation"] == ["I recommend merging."]
    test = pr["community_test"]
    assert (
        "no false positives" in test["body"]
        and "against the real bucket" in test["body"]
    )
    assert f"a community member's test against the real bucket on {_pacific_day(test['at'])} found no false positives" in merged  # fmt: skip
    assert "Neither counts for this round unless it is reopened and merged." in merged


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
    ratio = zone["seconds"]["line"] / zone["seconds"]["main"]
    assert f"{ratio:.2f} times main's run time on the zone" in TEXT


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
