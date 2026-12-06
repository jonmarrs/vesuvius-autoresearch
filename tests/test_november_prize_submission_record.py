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


# --- review of #633: the filed entry's own statements are the record's ---
README = (ROOT / "README.md").read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.split())


def clock(moment, seconds=True):
    """'7:39:52 a.m.' as the filed entry writes a time of day."""
    hour = moment.hour % 12 or 12
    rest = f"{moment:%M:%S}" if seconds else f"{moment:%M}"
    return f"{hour}:{rest} {'a.m.' if moment.hour < 12 else 'p.m.'}"


def test_the_filed_entry_states_the_recorded_receipt_and_deadline():
    receipt = RECORD["receipt"]
    pacific = datetime.fromisoformat(receipt["date_pacific"])
    utc = datetime.fromisoformat(receipt["date_utc"])
    deadline = datetime.fromisoformat(RECORD["deadline_pacific"])
    assert (
        f"The emailed copy is dated **{pacific:%B} {pacific.day}, {pacific.year} at "
        f"{clock(pacific)} Pacific** (**{utc:%B} {utc.day} at {utc:%H:%M:%S} UTC**), "
        f"before the {deadline:%B} {deadline.day}, {clock(deadline, seconds=False)} "
        "Pacific deadline."
    ) in flat(FILED)
    assert receipt["emailed_copy_received"] is True
    verified = datetime.fromisoformat(receipt["verified_at_utc"])
    assert utc < verified < datetime.fromisoformat(RECORD["deadline_utc"])
    filed_on = f"{pacific:%B} {pacific.day}"
    assert f"**November Progress Prize: entry filed** on {filed_on}." in flat(README)


def test_the_form_and_month_are_the_filed_entry_s():
    month = datetime.strptime(RECORD["month"], "%Y-%m")
    assert RECORD["form"]["title"] == f"{month:%B %Y} Progress Prizes"
    assert FILED.startswith(f"# {month:%B %Y} Progress Prize — filed entry\n")


def test_the_filed_entry_and_readme_name_the_recorded_prs_and_scrolls():
    merged = " and ".join(f"#{n}" for n in RECORD["merged_villa_prs"])
    first, second = re.fullmatch(
        r".* checked at PHerc\. (\d+) and (\d+)", RECORD["entry"]
    ).groups()
    route = (
        "the First Letters route on one RTX 4090, checked at "
        f"PHerc. {first} and PHerc. {second}."
    )
    assert f"the two November villa merges, **{merged}**, and {route}" in flat(FILED)
    assert f"record one bundle: villa {merged}, and {route}" in flat(README)
    *others, last = (f"#{n}" for n in RECORD["open_villa_prs_at_filing"])
    assert (
        f"Villa {', '.join(others)} and {last} were open at filing and are not claimed."
    ) in flat(FILED)


def test_the_filing_day_merge_dates_are_the_answer_s():
    claims = RECORD["preparation"]["filing_day_checks"]["upstream_claims"]
    dates = dict(re.findall(r"#(\d+) merged (\d{4}-\d\d-\d\d)", claims))
    assert claims.startswith("scripts/check_filing_upstream_claims.py --month ")
    assert sorted(map(int, dates)) == sorted(RECORD["merged_villa_prs"])
    for number, day in dates.items():
        assert f"villa #{number}, merged on {day}" in CONTRIBUTION


def test_the_filed_entry_quotes_the_two_recorded_edits():
    text = flat(FILED)
    removed, reworded = RECORD["preparation"]["edits_from_draft"]
    assert removed["to"] == ""
    label = removed["from"].strip().split(":", 1)[0]
    assert "**Two changes from the draft.**" in text
    assert f'* the "{label}" paragraph is removed:' in text
    before, after = (
        reworded[key].removeprefix("are ").removesuffix(".") for key in ("from", "to")
    )
    assert f'* "{before}" became "{after}":' in text


def test_the_record_claims_verification_only_with_every_field_matched():
    assert RECORD["status"] == "SUBMITTED_VERIFIED"
    assert RECORD["verification"]["all_prepared_fields_match"] is True
    assert (
        "The received URL and contribution answers are byte-identical to the prepared "
        "text"
    ) in flat(FILED)
