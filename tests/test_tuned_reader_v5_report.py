"""Finding 161's report says what its record holds, and its verdicts are the registered rule's."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / "reports/tuned_reader_v5.json").read_text())
REPORT = " ".join((ROOT / "reports/tuned_reader_v5.md").read_text().split()).replace("**", "")  # fmt: skip
MAIN, SAME = RECORD["run_1447"], RECORD["run_w047"]
W047 = "20260206000001"
QUESTIONS = ("tuned_on_new_against_v5", "tuned_on_new_against_tuned_on_old")


def runs(values: list[float]) -> str:
    return ", ".join(f"{v:.4f}" for v in values)


def between(interval: list[float]) -> str:
    return f"{interval[0]:+.4f} to {interval[1]:+.4f}"


@pytest.fixture(scope="module")
def rule():
    names = ("compare_labelled", "compare_tuned")
    before = {n: sys.modules.pop(n, None) for n in names}
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import compare_tuned

        yield compare_tuned.verdict
    finally:
        sys.path.pop(0)
        for n, m in before.items():
            sys.modules.pop(n, None)
            if m is not None:
                sys.modules[n] = m


def test_the_verdicts_are_the_registered_rule_s(rule):
    blurred = RECORD["described_with_blurred_maps"].values()
    for r in (MAIN, SAME, *blurred):
        for q in (*QUESTIONS, "tuned_on_old_against_v5_on_old"):
            assert rule(r[q]["change"], *r[q]["interval"]) == r[q]["verdict"]
    assert [MAIN[q]["verdict"] for q in QUESTIONS] == ["SECOND_READS_BETTER", "NOT_SETTLED"]  # fmt: skip
    first, second = (RECORD["expected"][q] for q in QUESTIONS)
    assert f"I had given that {first['SECOND_READS_BETTER']:.0%}, and a gain {first['FIRST_READS_BETTER']:.0%}." in REPORT  # fmt: skip
    assert f"I had given that {second['NOT_SETTLED']:.0%}." in REPORT
    for key in ("registration_commit", "amendment_commit", "settings_chosen_in_commit"):
        assert f"`{RECORD[key]}`" in REPORT


def test_the_main_table():
    p = MAIN["tuned_on_new_against_v5"]["places"]
    old = MAIN["tuned_on_new_against_tuned_on_old"]["places"]
    assert f"| V5 as released, new volume | {p['w058']['second'][0]:.4f} | {p['w060']['second'][0]:.4f} |" in REPORT  # fmt: skip
    assert f"tuned on new, reads new (three runs) | {runs(p['w058']['first'])} | {runs(p['w060']['first'])} |" in REPORT  # fmt: skip
    assert f"tuned on old, reads old (three runs) | {runs(old['w058']['second'])} | {runs(old['w060']['second'])} |" in REPORT  # fmt: skip
    for label, q in (("tuned on new less V5 (question 1)", QUESTIONS[0]), ("tuned on new less tuned on old (question 2)", QUESTIONS[1]),
                     ("tuned on old less V5, both on old (described)", "tuned_on_old_against_v5_on_old")):  # fmt: skip
        r = MAIN[q]
        a, b = (r["places"][w]["change"] for w in ("w058", "w060"))
        row = f"| {label} | {a:+.4f} | {b:+.4f} | {r['change']:+.4f} | {between(r['interval'])} | `{r['verdict']}` |"  # fmt: skip
        assert row in REPORT, row
    assert sum(x["squares"] for x in p.values()) == 57


def test_every_tuned_reader_is_below_v5_and_the_runs_agree():
    for q in (QUESTIONS[0], "tuned_on_old_against_v5_on_old"):
        for p in MAIN[q]["places"].values():
            assert max(p["first"]) < p["second"][0]
            assert np.ptp(p["first"]) < 0.008
    old_v5 = MAIN["tuned_on_old_against_v5_on_old"]["places"]
    for w, p in MAIN[QUESTIONS[0]]["places"].items():
        assert max(p["first"]) < old_v5[w]["second"][0]


def test_the_winding_of_a_scroll_it_was_tuned_on():
    new, old = SAME[QUESTIONS[0]], SAME["tuned_on_old_against_v5_on_old"]
    n, o = new["places"][W047], old["places"][W047]
    assert f"| V5 as released | {o['second'][0]:.4f} | {n['second'][0]:.4f} |" in REPORT
    assert f"(three runs) | {runs(o['first'])} | {runs(n['first'])} |" in REPORT
    assert f"is {new['change']:+.4f} there ({between(new['interval'])})" in REPORT


def test_blurring_does_not_explain_it():
    four, eight = (RECORD["described_with_blurred_maps"][b] for b in ("4", "8"))
    assert (four["blur"], eight["blur"]) == (4, 8)
    a, b = four[QUESTIONS[0]], eight[QUESTIONS[0]]
    assert max(a["interval"][1], b["interval"][1]) < 0
    assert f"question 1 is {a['change']:.4f} and {b['change']:.4f}" in REPORT


def test_the_averaged_readers():
    for label, name in (("mean of the three tuned readers", "new3_on_new"), ("mean of that and V5", "new3_v5_on_new")):  # fmt: skip
        a, b = (RECORD[f"after_{w}"]["others"][name] for w in ("1447", "w047"))
        row = f"| {label} | {a['change']:+.4f} | {between(a['interval'])} | {b['change']:+.4f} | {between(b['interval'])} |"  # fmt: skip
        assert row in REPORT, row


def test_the_settings_and_the_layer_order():
    pilot = {(r["rate"], r["steps"]): r["auc_w035"] for r in RECORD["settings"]["pilot"]}  # fmt: skip
    best = max(pilot, key=pilot.__getitem__)
    assert best == (RECORD["settings"]["rate"], RECORD["settings"]["steps"]) == (1e-4, 10_000)  # fmt: skip
    assert f"the best setting gained {pilot[best] - pilot[(None, None)]:.4f}" in REPORT
    for places in RECORD["v5_layer_order"].values():
        assert [places[w]["would_turn"] for w in ("w058", "w060", "w047")] == [True, False, False]  # fmt: skip
