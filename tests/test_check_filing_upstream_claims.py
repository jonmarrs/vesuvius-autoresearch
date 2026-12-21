"""scripts/check_filing_upstream_claims.py --month: every merge of the month is cited, with its date.

From October the filing has no tally sentence or PR table, so the September claims
cannot be located in it and the script could only fail. What the October draft does
state is each villa merge, as "[villa #N](url) (merged YYYY-MM-DD)", and its checklist
says to list every merge of the month first. These pin that a merge of the month
without such a claim is an error, never a pass, and that each stated date is the
Pacific date of the live merge.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO / "scripts"))
import check_filing_upstream_claims as cf  # noqa: E402

# gh state on 2026-10-18, plus one September merge.
PRS = [
    {"number": 2141, "state": "OPEN", "mergedAt": None},
    {"number": 2044, "state": "MERGED", "mergedAt": "2026-10-12T01:49:09Z"},
    {"number": 2022, "state": "MERGED", "mergedAt": "2026-10-11T23:25:33Z"},
    {"number": 1842, "state": "MERGED", "mergedAt": "2026-09-23T17:00:00Z"},
]
CITED = (
    "[villa #2022](https://github.com/ScrollPrize/villa/pull/2022) (merged 2026-10-11).\n"
    "[villa #2044](https://github.com/ScrollPrize/villa/pull/2044) (**merged 2026-10-11 Pacific**).\n"
)


def _no_lookup(number: int) -> dict:
    raise AssertionError(f"looked up #{number}, which is in the PR list")


def _summary(checks):
    return [(name, ok) for name, ok, _ in checks]


def test_merge_dates_are_pacific():
    # #2044 merged at 01:49 UTC on the 12th, which was the evening of the 11th in Pacific time.
    assert cf.pacific_date("2026-10-12T01:49:09Z") == "2026-10-11"


def test_every_merge_of_the_month_cited_with_its_date_passes():
    checks, missing = cf.month_checks(CITED, PRS, "2026-10", lookup=_no_lookup)
    assert missing == []  # #1842 merged in September and needs no claim
    assert _summary(checks) == [
        ("#2022 merged 2026-10-11", True),
        ("#2044 merged 2026-10-11", True),
    ]


def test_a_merge_of_the_month_left_out_is_an_error_not_a_pass():
    checks, missing = cf.month_checks(
        CITED.splitlines()[0], PRS, "2026-10", lookup=_no_lookup
    )
    assert missing == ["merged claim for #2044 (merged 2026-10-11)"]


def test_a_merge_cited_without_a_date_is_not_located():
    text = CITED.replace(" (**merged 2026-10-11 Pacific**)", " was merged")
    _, missing = cf.month_checks(text, PRS, "2026-10", lookup=_no_lookup)
    assert missing == ["merged claim for #2044 (merged 2026-10-11)"]


def test_an_unlinked_citation_is_located():
    text = "#2022 (merged 2026-10-11) and #2044 (merged 2026-10-11)"
    checks, missing = cf.month_checks(text, PRS, "2026-10", lookup=_no_lookup)
    assert missing == [] and all(ok for _, ok, _ in checks)


def test_a_wrong_date_is_stale():
    text = CITED.replace("(merged 2026-10-11).", "(merged 2026-10-12).")
    checks, _ = cf.month_checks(text, PRS, "2026-10", lookup=_no_lookup)
    assert _summary(checks) == [
        ("#2022 merged 2026-10-12", False),
        ("#2044 merged 2026-10-11", True),
    ]


def test_an_open_pr_claimed_merged_is_stale():
    text = (
        CITED
        + "[villa #2141](https://github.com/ScrollPrize/villa/pull/2141) (merged 2026-10-18)\n"
    )
    checks, _ = cf.month_checks(text, PRS, "2026-10", lookup=_no_lookup)
    assert ("#2141 merged 2026-10-18", False) in _summary(checks)


def test_a_pr_not_ours_is_looked_up():
    text = (
        CITED
        + "[villa #1886](https://github.com/ScrollPrize/villa/pull/1886) (merged 2026-09-25)\n"
    )
    seen = []

    def lookup(number: int) -> dict:
        seen.append(number)
        return {"number": number, "state": "MERGED", "mergedAt": "2026-09-25T18:00:00Z"}

    checks, missing = cf.month_checks(text, PRS, "2026-10", lookup=lookup)
    assert seen == [1886]
    assert missing == [] and all(ok for _, ok, _ in checks)


def test_the_october_draft_states_its_merges_in_the_checked_form():
    text = (_REPO / "docs/PRIZE_FILING_2026-10_DRAFT.md").read_text()
    # Not ours: the draft cites villa's neural tracer by its merge. gh state on 2026-10-19.
    others = {
        2045: {"number": 2045, "state": "MERGED", "mergedAt": "2026-10-12T04:35:15Z"}
    }
    # Updated from GitHub on 2026-10-22; retain the earlier fixtures for the checker cases above.
    current_prs = PRS + [
        {"number": 2155, "state": "MERGED", "mergedAt": "2026-10-21T19:50:31Z"}
    ]
    checks, missing = cf.month_checks(
        text, current_prs, "2026-10", lookup=others.__getitem__
    )
    assert missing == []
    assert checks and all(ok for _, ok, _ in checks), checks
    assert ("#2045 merged 2026-10-11", True) in _summary(checks)
    assert ("#2155 merged 2026-10-21", True) in _summary(checks)


@pytest.mark.parametrize(
    "month",
    ["2026/10", "2026-1", "2026-10-11", "2026-13", "2026-00", "10-2026", "２０２６-10"],
)
def test_a_month_not_written_yyyy_mm_is_refused(month):
    # It is matched as a prefix of the merge dates: "2026/10" matched no merge,
    # required no claim, and passed; "2026-10-11" required that day's only.
    with pytest.raises(cf.argparse.ArgumentTypeError, match="YYYY-MM"):
        cf.month_arg(month)
    assert cf.month_arg("2026-10") == "2026-10"


def test_the_command_refuses_a_malformed_month_before_asking_github(monkeypatch):
    def no_gh(*args):
        raise AssertionError("gh was called")

    monkeypatch.setattr(cf, "gh", no_gh)
    monkeypatch.setattr(sys, "argv", ["check", "--month", "2026/10"])
    with pytest.raises(SystemExit) as stop:
        cf.main()
    assert stop.value.code == 2


OPEN = "## Open, recommended for merging by villa's review"
CLOSED = "## Closed without merge"
TRIM = "* [villa #2711](https://github.com/ScrollPrize/villa/pull/2711), recommended earlier"
INK = "* [villa #2933](https://github.com/ScrollPrize/villa/pull/2933), resubmits #2501"
DECEMBER = [
    {"number": 2711, "state": "CLOSED", "mergedAt": None},
    {"number": 2933, "state": "OPEN", "mergedAt": None},
]


def test_a_recommended_pr_can_close_without_changing_the_merge_list():
    text = f"{OPEN}\n{TRIM}\n{INK}"
    checks, missing = cf.month_checks(text, DECEMBER, "2026-12", lookup=_no_lookup)
    assert not missing
    assert _summary(checks) == [("#2711 open", False), ("#2933 open", True)]
    assert cf.report(checks, missing) == 1


def test_only_top_level_status_entries_make_claims():
    text = f"{CLOSED}\n{TRIM}\n{OPEN}\n{INK}\n  * See #2501\n## Notes\n{TRIM}"
    checks, missing = cf.month_checks(text, DECEMBER, "2026-12", lookup=_no_lookup)
    assert not missing
    assert _summary(checks) == [("#2711 closed", True), ("#2933 open", True)]


@pytest.mark.parametrize("heading", [OPEN, CLOSED])
def test_a_later_merge_invalidates_either_status_even_if_the_date_is_correct(heading):
    text = f"{heading}\n{TRIM}\n## Notes\n#2711 (merged 2026-12-23)"

    def lookup(number):
        assert number == 2711
        return {"number": number, "state": "MERGED", "mergedAt": "2026-12-24T03:00:00Z"}

    checks, missing = cf.month_checks(text, [], "2026-12", lookup=lookup)
    assert not missing
    assert [ok for _, ok in _summary(checks)] == [True, False]


@pytest.mark.parametrize(
    "bad", ["", "* villa #2711", TRIM.replace("pull/2711", "pull/2933")]
)
def test_malformed_or_empty_status_claims_cannot_pass(bad):
    checks, missing = cf.month_checks(
        f"{OPEN}\n{bad}", DECEMBER, "2026-12", lookup=_no_lookup
    )
    assert cf.report(checks, missing) == 2


@pytest.mark.parametrize(
    ("heading", "expected"),
    [("## Open PRs", "open"), ("## Closed pull requests", "closed")],
)
def test_reworded_pr_headings_still_check_the_list(heading, expected):
    text = f"{heading}\n{TRIM}"
    checks, missing = cf.month_checks(text, DECEMBER, "2026-12", lookup=_no_lookup)
    assert not missing
    assert _summary(checks) == [(f"#2711 {expected}", expected == "closed")]
