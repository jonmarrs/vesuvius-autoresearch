"""The filed December entry, its redacted record and the draft it came from agree.

The record holds the received answers and their hashes. These checks bind the public
copy of those answers to the record, and the record to the draft, which was filed
without edits, so that a change to any of the three shows here.
"""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD_PATH = ROOT / "reports/evidence/december_prize_submission_2026-12-31.json"
RECORD = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
FILED = (ROOT / "docs/PRIZE_FILING_2026-12_SUBMITTED.md").read_text(encoding="utf-8")
DRAFT_PATH = ROOT / "docs/PRIZE_FILING_2026-12_DRAFT.md"
DRAFT = DRAFT_PATH.read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
URLS = RECORD["submitted_public_fields"]["urls"]
CONTRIBUTION = RECORD["submitted_public_fields"]["contribution"]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def flat(text):
    return " ".join(text.split())


def draft_as_plain_text(draft):
    """The draft's answer as typed into the form: from (1) to the end of the required
    disclosure, a line per paragraph or list item, '*' bullets as '-', each link as its
    text and then its address in brackets, and no emphasis or code marks."""
    section = draft[
        draft.index("**(1) Which scroll data.**") : draft.index(
            "## Filing-day checklist"
        )
    ]
    section = section.replace(
        "## Required disclosure — include it", "Required disclosure."
    )
    lines: list[str] = []
    for raw in section.splitlines():
        stripped = raw.strip()
        bullet = stripped.startswith("* ")
        if not stripped:
            lines.append("")
        elif bullet:
            lines.append(raw[: len(raw) - len(raw.lstrip())] + "- " + stripped[2:])
        elif lines and lines[-1] and not stripped.startswith("**("):
            lines[-1] += " " + stripped
        else:
            lines.append(stripped)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", "\n".join(lines).strip())
    return re.sub(r"\n{3,}", "\n\n", text.replace("**", "").replace("`", ""))


def test_the_filed_document_shows_the_recorded_answers():
    urls, contribution = re.findall(r"```text\n(.*?)\n```", FILED, re.S)
    assert urls.split("\n") == URLS
    assert contribution == CONTRIBUTION


def test_the_record_hashes_are_its_public_answers():
    verification = RECORD["verification"]
    assert verification["text_hash_scope"].startswith("UTF-8 text with LF newlines")
    assert sha(CONTRIBUTION + "\n") == verification["submitted_contribution_txt_sha256"]
    assert sha("\n".join(URLS) + "\n") == verification["submitted_urls_txt_sha256"]


def test_the_submitted_answer_is_the_draft_unedited():
    preparation = RECORD["preparation"]
    digest = preparation["source_document_sha256"]["docs/PRIZE_FILING_2026-12_DRAFT.md"]
    assert hashlib.sha256(DRAFT_PATH.read_bytes()).hexdigest() == digest
    assert preparation["edits_from_draft"] == []
    assert "**No changes from the draft.**" in FILED
    assert draft_as_plain_text(DRAFT) == CONTRIBUTION


def test_the_url_field_is_the_drafts_and_lists_the_merges():
    drafted = re.search(r"## URL field\n\n```text\n(.*?)\n```", DRAFT, re.S).group(1)
    assert drafted.split("\n") == URLS
    merged = RECORD["merged_villa_prs"]
    assert [f"https://github.com/ScrollPrize/villa/pull/{n}" for n in merged] == URLS
    (number,) = merged
    assert f"the one December villa merge, **#{number}**" in flat(FILED)
    assert f"record one bundle: villa #{number}, with supporting work" in flat(README)
    assert f"villa #{number} ({URLS[0]}), merged on 2026-12-16." in CONTRIBUTION
    checks = RECORD["preparation"]["filing_day_checks"]
    assert f"#{number} merged 2026-12-16" in checks["upstream_claims"]
    assert RECORD["open_villa_prs_at_filing"] == []
    assert "No villa PR of ours was open at filing." in FILED


def test_the_filed_entry_states_the_recorded_receipt_and_deadline():
    receipt = RECORD["receipt"]
    pacific = datetime.fromisoformat(receipt["date_pacific"])
    utc = datetime.fromisoformat(receipt["date_utc"])
    deadline = datetime.fromisoformat(RECORD["deadline_pacific"])
    assert utc == pacific and deadline == datetime.fromisoformat(RECORD["deadline_utc"])
    assert RECORD["receipt_precedes_deadline"] is (utc < deadline) is True
    assert (
        f"dated **December {pacific.day}, 2026 at {pacific.hour - 12}:{pacific:%M:%S} "
        f"p.m. Pacific** (**December {utc.day} at {utc:%H:%M:%S} UTC**), before the "
        f"December {deadline.day}, {deadline.hour - 12}:{deadline:%M} p.m. Pacific deadline."
    ) in flat(FILED)
    assert utc < datetime.fromisoformat(receipt["verified_at_utc"]) < deadline
    assert receipt["email_recorded_with_response"] is receipt["terms_agreed"] is True
    assert (
        f"**December Progress Prize: entry filed** on December {pacific.day}."
        in flat(README)
    )


def test_the_form_is_the_draft_s_and_the_words_are_counted():
    assert RECORD["form"]["title"] == "December 2026 Progress Prizes"
    assert RECORD["form"]["url"] in DRAFT
    assert FILED.startswith("# December 2026 Progress Prize — filed entry\n")
    assert len(CONTRIBUTION.split()) == RECORD["contribution_words"]
    assert f"**{RECORD['contribution_words']:,} words**" in FILED


def test_the_record_claims_verification_only_with_every_field_matched():
    assert RECORD["status"] == "SUBMITTED_VERIFIED"
    assert RECORD["verification"]["all_prepared_fields_match"] is True
    assert "answers are byte-identical to the prepared text" in flat(FILED)


def test_no_private_field_is_published():
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    for text in (RECORD_PATH.read_text(encoding="utf-8"), FILED):
        assert not email.search(text)
    assert not {"name", "discord", "email"} & set(RECORD["submitted_public_fields"])
