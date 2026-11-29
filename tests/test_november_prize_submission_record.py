"""The filed November entry, its redacted record and the draft it came from agree.

The record holds the received answers and their hashes. These checks bind the public
copy of those answers to the record, and the record to the draft plus the two edits
it lists, so that an edit to any of the three shows here.
"""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD_PATH = ROOT / "reports/evidence/november_prize_submission_2026-11-29.json"
RECORD = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
FILED = (ROOT / "docs/PRIZE_FILING_2026-11_SUBMITTED.md").read_text(encoding="utf-8")
DRAFT_PATH = ROOT / "docs/PRIZE_FILING_2026-11_DRAFT.md"
DRAFT = DRAFT_PATH.read_text(encoding="utf-8")
URLS = RECORD["submitted_public_fields"]["urls"]
CONTRIBUTION = RECORD["submitted_public_fields"]["contribution"]
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def draft_as_plain_text(draft, urls):
    """The draft's answer as typed into the form: from (1) to the end of the required
    disclosure, a line per paragraph or list item, '*' bullets as '-', no emphasis or
    code marks, and link text alone where the link is in the URL field."""
    section = draft[
        draft.index('## "What is your contribution?"') : draft.index("## Do not add")
    ]
    body = section[section.index("**(1) Which scroll data.**") :]
    body = body.replace("## Required disclosure — include it", "Required disclosure.")
    lines: list[str] = []
    for raw in body.splitlines():
        if not raw.strip():
            if lines and lines[-1] != "":
                lines.append("")
            continue
        stripped = raw.lstrip(" ")
        indent = len(raw) - len(stripped)
        bullet = stripped.startswith("* ")
        starts_block = bullet or stripped.startswith(("**(", "Required disclosure."))
        if lines and lines[-1] != "" and not starts_block:
            lines[-1] += " " + stripped
        elif bullet:
            lines.append(" " * indent + "- " + stripped[2:])
        else:
            lines.append(stripped)
    text = "\n".join(lines).strip()
    text = LINK.sub(
        lambda m: m.group(1) if m.group(2) in urls else f"{m.group(1)} ({m.group(2)})",
        text,
    )
    text = text.replace("**", "").replace("`", "")
    return re.sub(r"\n{3,}", "\n\n", text)


def test_the_filed_document_shows_the_recorded_answers():
    urls, contribution = re.findall(r"```text\n(.*?)\n```", FILED, re.S)
    assert urls.split("\n") == URLS
    assert contribution == CONTRIBUTION


def test_the_record_hashes_are_its_public_answers():
    verification = RECORD["verification"]
    assert verification["text_hash_scope"].startswith("UTF-8 text with LF newlines")
    assert sha(CONTRIBUTION + "\n") == verification["submitted_contribution_txt_sha256"]
    assert sha("\n".join(URLS) + "\n") == verification["submitted_urls_txt_sha256"]


def test_the_submitted_answer_is_the_draft_with_the_two_listed_edits():
    digest = RECORD["preparation"]["source_document_sha256"][
        "docs/PRIZE_FILING_2026-11_DRAFT.md"
    ]
    assert hashlib.sha256(DRAFT_PATH.read_bytes()).hexdigest() == digest
    text = draft_as_plain_text(DRAFT, URLS)
    edits = RECORD["preparation"]["edits_from_draft"]
    assert len(edits) == 2
    for edit in edits:
        assert text.count(edit["from"]) == 1, edit["from"][:60]
        text = text.replace(edit["from"], edit["to"])
    assert text == CONTRIBUTION


def test_the_url_field_is_the_drafts_and_lists_the_merges():
    drafted = re.search(r"## URL field\n\n```text\n(.*?)\n```", DRAFT, re.S).group(1)
    assert drafted.split("\n") == URLS
    assert [
        f"https://github.com/ScrollPrize/villa/pull/{n}"
        for n in RECORD["merged_villa_prs"]
    ] == URLS
    for n in RECORD["merged_villa_prs"]:
        assert f"#{n}" in FILED


def test_the_answer_leaves_out_what_the_draft_excludes():
    assert "eligible" not in CONTRIBUTION
    assert "owner" not in CONTRIBUTION
    assert "(non-commercial), and we use them under that licence." in CONTRIBUTION


def test_the_counts_and_times_agree():
    assert len(CONTRIBUTION.split()) == RECORD["contribution_words"] == 723
    assert "**723 words**" in FILED
    receipt = RECORD["receipt"]
    utc = datetime.fromisoformat(receipt["date_utc"])
    assert utc == datetime.fromisoformat(receipt["date_pacific"])
    assert "15:39:52 UTC" in FILED and "7:39:52 a.m. Pacific" in FILED
    deadline = datetime.fromisoformat(RECORD["deadline_utc"])
    assert deadline == datetime.fromisoformat(RECORD["deadline_pacific"])
    assert RECORD["receipt_precedes_deadline"] is (utc < deadline) is True
    assert receipt["email_recorded_with_response"] is receipt["terms_agreed"] is True


def test_no_email_address_is_published():
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    for text in (RECORD_PATH.read_text(encoding="utf-8"), FILED):
        assert not email.search(text)
