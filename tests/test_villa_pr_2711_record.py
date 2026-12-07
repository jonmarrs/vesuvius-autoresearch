"""villa #2711's dated record (reports/evidence/villa_pr_2711_2026-12-06.json): what the two drafts say about the
posting and its revision is the record's, and scripts/record_villa_pr.py writes what `gh` reports."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import re
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads(
    (ROOT / "reports/evidence/villa_pr_2711_2026-12-06.json").read_text()
)
PRIZE = " ".join((ROOT / "docs/PRIZE_FILING_2026-11_DRAFT.md").read_text().split())
VILLA_DRAFT = " ".join(
    (ROOT / "docs/VILLA_DRAFT_afv_generator_seam_trim.md").read_text().split()
)
PACIFIC = ZoneInfo("America/Los_Angeles")
RECORDER = ROOT / "scripts/record_villa_pr.py"


def _utc(stamp: str) -> dt.datetime:
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def _pacific_day(stamp: str) -> str:
    return _utc(stamp).astimezone(PACIFIC).date().isoformat()


def _posted() -> tuple[str, str]:
    """The posting's date and PR number as the villa draft's header states them."""
    m = re.search(
        r"\*\*POSTED (\d{4}-\d\d-\d\d) as \[villa #(\d+)\]\(https://github\.com/ScrollPrize/villa/pull/(\d+)\)\*\*",
        VILLA_DRAFT,
    )
    assert m and m.group(2) == m.group(3)
    return m.group(1), m.group(2)


def test_the_record_is_the_open_villa_pr_the_drafts_name():
    day, number = _posted()
    assert RECORD["repo"] == "ScrollPrize/villa"
    assert str(RECORD["number"]) == number
    assert RECORD["url"] == f"https://github.com/ScrollPrize/villa/pull/{number}"
    assert RECORD["author"] == "jonmarrs"
    assert RECORD["how"] == "scripts/record_villa_pr.py: gh pr view (read-only)"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", RECORD["checked_at_utc"])


def test_it_was_posted_on_the_day_both_drafts_state_in_pacific_time():
    day, _ = _posted()
    assert _pacific_day(RECORD["created_at"]) == day
    assert f"**Open, posted {day}," in PRIZE
    assert f"**Posted {day} as villa #{RECORD['number']}**" in PRIZE


def test_it_is_open_so_the_prize_draft_lists_it_among_the_open_prs():
    assert RECORD["state"] == "OPEN"
    assert RECORD["merged_at"] is None and RECORD["closed_at"] is None
    assert f"* [villa #{RECORD['number']}](" in PRIZE.split("**Open, posted", 1)[1]
    assert "It counts for November only if it merges by the deadline." in PRIZE


def test_the_revision_is_the_commit_and_the_reply_the_prize_draft_dates():
    """The revision was pushed and answered on 2026-11-27 Pacific, at the head `8a7f76803`."""
    short = re.search(
        r"revision\*\* \(pushed and answered (\d{4}-\d\d-\d\d) Pacific, head `([0-9a-f]+)`\)",
        PRIZE,
    )
    assert short, "the prize draft names no revision head"
    day, head = short.groups()
    assert VILLA_DRAFT.count(f"head `{head}`") == 1
    commits = {c["oid"]: c["committed_at"] for c in RECORD["commits"]}
    (oid,) = [o for o in commits if o.startswith(head)]
    assert _pacific_day(commits[oid]) == day
    replies = [
        c["created_at"]
        for c in RECORD["comments"]
        if c["author"] == RECORD["author"]
        and _utc(c["created_at"]) > _utc(commits[oid])
    ]
    assert replies and _pacific_day(replies[0]) == day


def test_villa_s_first_review_is_the_posting_day_the_prize_draft_dates():
    reviews = [c for c in RECORD["comments"] if c["author"] == "villa-review"]
    assert reviews
    assert _pacific_day(reviews[0]["created_at"]) == _pacific_day(RECORD["created_at"])
    assert "**The review** (2026-11-25)" in PRIZE


def test_the_branch_holds_the_commits_named_after_the_posting():
    stamps = [_utc(c["committed_at"]) for c in RECORD["commits"]]
    assert stamps == sorted(stamps)
    assert RECORD["head"] == RECORD["commits"][-1]["oid"]
    assert len({c["oid"] for c in RECORD["commits"]}) == len(RECORD["commits"])


# --- the recorder, run against a stand-in for gh ------------------------------------------------------------------


def _recorder():
    spec = importlib.util.spec_from_file_location(
        "record_villa_pr_under_test", RECORDER
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GH_PR = {
    "number": 7,
    "url": "https://github.com/ScrollPrize/villa/pull/7",
    "title": "a title",
    "state": "MERGED",
    "author": {"login": "jonmarrs", "name": "Jon"},
    "createdAt": "2026-11-25T17:36:03Z",
    "mergedAt": "2026-12-01T00:00:00Z",
    "closedAt": "2026-12-02T00:00:00Z",
    "headRefOid": "b" * 40,
    "commits": [
        {
            "oid": "a" * 40,
            "committedDate": "2026-11-25T17:26:53Z",
            "messageHeadline": "x",
        },
        {
            "oid": "b" * 40,
            "committedDate": "2026-11-27T17:55:33Z",
            "messageHeadline": "y",
        },
    ],
    "comments": [
        {
            "author": {"login": "villa-review"},
            "createdAt": "2026-11-25T18:15:09Z",
            "body": "secret",
        },
        {
            "author": {"login": "jonmarrs"},
            "createdAt": "2026-11-28T05:37:00Z",
            "body": "reply",
        },
    ],
}


def _record(tmp_path, monkeypatch, number="7"):
    module = _recorder()
    calls: list = []

    def gh(*args):
        calls.append(args)
        return GH_PR

    monkeypatch.setattr(module, "gh", gh)
    out = tmp_path / "villa_pr.json"
    before = dt.datetime.now(dt.UTC).replace(microsecond=0)
    module.main(number, str(out))
    after = dt.datetime.now(dt.UTC)
    return json.loads(out.read_text()), calls, (before, after), out


def test_the_recorder_writes_what_gh_reports(tmp_path, monkeypatch, capsys):
    record, _, (before, after), out = _record(tmp_path, monkeypatch)
    assert before <= _utc(record.pop("checked_at_utc")) <= after
    assert record == {
        "how": "scripts/record_villa_pr.py: gh pr view (read-only)",
        "repo": "ScrollPrize/villa",
        "number": 7,
        "url": "https://github.com/ScrollPrize/villa/pull/7",
        "title": "a title",
        "state": "MERGED",
        "author": "jonmarrs",
        "created_at": "2026-11-25T17:36:03Z",
        "merged_at": "2026-12-01T00:00:00Z",
        "closed_at": "2026-12-02T00:00:00Z",
        "head": "b" * 40,
        "commits": [
            {"oid": "a" * 40, "committed_at": "2026-11-25T17:26:53Z"},
            {"oid": "b" * 40, "committed_at": "2026-11-27T17:55:33Z"},
        ],
        "comments": [
            {"author": "villa-review", "created_at": "2026-11-25T18:15:09Z"},
            {"author": "jonmarrs", "created_at": "2026-11-28T05:37:00Z"},
        ],
    }
    text = out.read_text()
    assert text.endswith("}\n") and "secret" not in text
    assert capsys.readouterr().out == text


def test_the_recorder_only_views_the_one_pr(tmp_path, monkeypatch):
    _, calls, _, _ = _record(tmp_path, monkeypatch, number="07")
    assert len(calls) == 1
    args = calls[0]
    assert args[:4] == ("pr", "view", "7", "-R") and args[4] == "ScrollPrize/villa"
    assert args[5] == "--json"


def test_the_recorder_refuses_a_number_that_is_not_one(tmp_path, monkeypatch):
    module = _recorder()
    monkeypatch.setattr(module, "gh", lambda *a: pytest.fail("gh was called"))
    with pytest.raises(ValueError):
        module.main("7; rm -rf /", str(tmp_path / "x.json"))


def test_gh_reads_the_cli_s_json_and_stops_on_its_failure(tmp_path, monkeypatch):
    module = _recorder()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(
        "#!/bin/sh\n"
        'if [ "$3" = "404" ]; then echo "not found" >&2; exit 1; fi\n'
        'echo \'{"state": "OPEN"}\'\n'
    )
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{__import__('os').environ['PATH']}")
    assert module.gh("pr", "view", "1") == {"state": "OPEN"}
    with pytest.raises(subprocess.CalledProcessError):
        module.gh("pr", "view", "404")
