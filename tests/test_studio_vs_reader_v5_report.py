"""Finding 162's report says what its record holds, and its verdicts are the registered rule's."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def words(path: str) -> str:
    return " ".join((ROOT / path).read_text().split())


RECORD = json.loads((ROOT / "reports/studio_vs_reader_v5.json").read_text())
REPORT = words("reports/studio_vs_reader_v5.md").replace("**", "")
REGISTRATION = words(RECORD["registration"])
MAIN = RECORD["as_registered"]
QUESTIONS = {
    "V5 less Studio, new volume (question 1)": "v5_less_studio_on_new",
    "V5 less Studio, old volume (question 2)": "v5_less_studio_on_old",
    "Studio, new less old (question 3)": "studio_new_less_old",
}


@pytest.fixture(scope="module")
def compare_tuned():
    names = ("compare_labelled", "compare_tuned")
    before = {n: sys.modules.pop(n, None) for n in names}
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import compare_tuned

        yield compare_tuned
    finally:
        sys.path.pop(0)
        for n, m in before.items():
            sys.modules.pop(n, None)
            if m is not None:
                sys.modules[n] = m


def test_the_verdicts_are_the_registered_rule_s(compare_tuned):
    for q in MAIN.values():
        assert compare_tuned.verdict(q["change"], *q["interval"]) == q["verdict"]
    assert RECORD["verdicts"] == {k: v["verdict"] for k, v in MAIN.items()}
    assert "question 1, `FIRST_READS_BETTER` 62%" in REGISTRATION and "I had given that 62%" in REPORT  # fmt: skip
    assert "Question 2, `FIRST_READS_BETTER` 65%" in REGISTRATION and "I had given that 65%" in REPORT  # fmt: skip
    assert "Question 3, `NOT_SETTLED` 55%" in REGISTRATION
    assert f"commit `{RECORD['registration_commit'][:8]}`" in REPORT


def test_the_table():
    for label, key in QUESTIONS.items():
        q = MAIN[key]
        a, b = (q["places"][w]["change"] for w in ("w058", "w060"))
        low, high = q["interval"]
        row = f"| {label} | {a:+.4f} | {b:+.4f} | {q['change']:+.4f} | {low:+.4f} to {high:+.4f} | `{q['verdict']}` |"  # fmt: skip
        assert row in REPORT, row
    for arm in ("new", "old"):
        places = MAIN[f"v5_less_studio_on_{arm}"]["places"]
        for side, name in (("first", "Reader V5"), ("second", "Studio")):
            row = f"| {name}, {arm} volume | {places['w058'][side][0]:.4f} | {places['w060'][side][0]:.4f} |"  # fmt: skip
            assert row in REPORT, row


def test_reader_v5_s_scores_are_finding_160_s():
    before = json.loads((ROOT / "reports/reader_v5_on_1447.json").read_text())
    for w, p in before["readers"]["v5"]["as_released"]["windings"].items():
        for arm in ("old", "new"):
            assert MAIN[f"v5_less_studio_on_{arm}"]["places"][w]["first"] == [p[arm]]


def test_what_is_said_beside_the_verdicts():
    blur = [RECORD["both_maps_blurred"][f"sigma_{s}"]["v5_less_studio_on_new"]["change"] for s in (4, 8)]  # fmt: skip
    assert f"question 1 gives {blur[0]:+.4f} and {blur[1]:+.4f}" in REPORT
    order = RECORD["layer_order"]
    other = {"up": "down", "down": "up"}[order["used"]]
    used, wrong = (list(order["auc"][o]["old"].values()) for o in (order["used"], other))  # fmt: skip
    assert f"scores {used[0]:.4f} and {used[1]:.4f} in one order and is at chance in the other ({wrong[0]:.4f} and {wrong[1]:.4f})" in REPORT  # fmt: skip
    m = RECORD["mean_of_both_less_v5_on_new"]
    assert f"is {m['change']:+.4f} ({m['interval'][0]:+.4f} to {m['interval'][1]:+.4f})" in REPORT  # fmt: skip
