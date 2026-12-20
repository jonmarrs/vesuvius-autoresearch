"""scripts/record_villa_pr_facts.py: the villa-review rows it records (no network: the gh calls are not run)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/record_villa_pr_facts.py"
spec = importlib.util.spec_from_file_location(
    "record_villa_pr_facts_under_test", SCRIPT
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _c(login, at, body):
    return {"user": {"login": login}, "created_at": at, "body": body}


def test_review_rows_keep_only_villa_review_with_head_and_recommendations():
    rows = mod.review_rows(
        [
            _c("vercel", "2026-12-10T07:40:36Z", "deploy abcdef1 I recommend merging."),
            _c(
                "villa-review",
                "2026-12-10T07:52:08Z",
                "Rejects levels.\n\nI recommend merging. The opener helps.\n\nReview at `56a19c6`.\n"
                "I recommend merging for users evaluating ink models.",
            ),
            _c(
                "villa-review[bot]",
                "2026-12-11T00:00:00Z",
                "No head named; not recommended.",
            ),
        ]
    )
    assert rows == [
        {
            "at": "2026-12-10T07:52:08Z",
            "reviewed_head": "56a19c6",
            "recommendation": [
                "I recommend merging.",
                "I recommend merging for users evaluating ink models.",
            ],
        },
        {"at": "2026-12-11T00:00:00Z", "reviewed_head": None, "recommendation": []},
    ]


def test_the_since_date_names_the_merged_list_key():
    src = SCRIPT.read_text()
    assert "f\"merged_since_{a.since.replace('-', '_')}\"" in src
    assert "dt.date.fromisoformat(a.since)" in src


def test_time_limit_evidence_captures_schedule_and_timezone():
    for line in ('- cron: "0 0 * * *"', 'timezone: "America/Los_Angeles"'):
        assert any(needle in line for needle in mod.NEEDLES)
