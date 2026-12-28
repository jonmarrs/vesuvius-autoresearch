"""Finding 159's report says what its record holds, and its verdict is the registered rule's."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def words(path: str) -> str:
    return " ".join((ROOT / path).read_text().split()).replace("−", "-")


RECORD = json.loads((ROOT / "reports/new_reconstruction_training.json").read_text())
REPORT = words("reports/new_reconstruction_training.md")
REGISTRATION = words(RECORD["registration"])
MAIN, OTHER = RECORD["PHerc0009B"], RECORD["PHerc0343P"]


@pytest.fixture(scope="module")
def compare_equal():
    names = ("compare", "compare_equal")
    before = {n: sys.modules.pop(n, None) for n in names}
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import compare_equal

        yield compare_equal
    finally:
        sys.path.pop(0)
        for n, m in before.items():
            sys.modules.pop(n, None)
            if m is not None:
                sys.modules[n] = m


def scores(piece: dict) -> np.ndarray:
    """(parts, arms, seeds)"""
    return np.array([[u["old"], u["new"]] for u in piece["by_unit"]])


def test_the_verdict_is_the_registered_rule_s(compare_equal):
    for piece in (MAIN, OTHER):
        got = compare_equal.verdict(piece["change"], piece["interval_papyrus"], piece["interval_training"])  # fmt: skip
        assert got == piece["verdict"]
    assert RECORD["verdict"] == MAIN["verdict"] == "NEW_TEACHES_MORE"
    assert "**Verdict: `NEW_TEACHES_MORE`.** I had given that 50%." in REPORT
    assert "`NEW_TEACHES_MORE` 50%" in REGISTRATION
    assert "change of +0.02 or more, both intervals above 0" in REGISTRATION and compare_equal.GAIN == 0.02  # fmt: skip
    assert f"commit `{RECORD['registration_commit'][:8]}`" in REPORT


def test_the_registered_runs_were_made_alike():
    runs = RECORD["runs"]
    assert set(runs) == {f"{a}_{f}_{s}" for a in ("old", "new") for f in ("low", "high") for s in (1, 2, 3)}  # fmt: skip
    for f in ("low", "high"):
        for key in ("steps", "rate", "batch", "crops", "crops_with_ink"):
            assert len({r[key] for n, r in runs.items() if f"_{f}_" in n}) == 1
    assert {r["steps"] for r in runs.values()} == {15000}
    assert "**15,000 steps**" in REGISTRATION


def test_the_main_table():
    plain = REPORT.replace("**", "")
    for label, p in (("PHerc. 0009B (registered)", MAIN), ("PHerc. 0343P (described)", OTHER)):  # fmt: skip
        a, b, r = p["interval_papyrus"], p["interval_training"], p["mean_r"]
        row = (f"| {label} | {r['old']:.4f} | {r['new']:.4f} | {p['change']:+.4f} | "
               f"{a['low']:+.4f} to {a['high']:+.4f} | {b['low']:+.4f} to {b['high']:+.4f} |")  # fmt: skip
        assert row in plain, row
    assert f"The gain on 0009B is {round(100 * MAIN['change'] / MAIN['mean_r']['old'])}% of the old score" in REPORT  # fmt: skip


def test_the_means_and_pairs_come_from_the_parts():
    for p in (MAIN, OTHER):
        r = scores(p)
        assert len(r) == p["units"]
        assert np.allclose(r.mean((0, 2)), [p["mean_r"]["old"], p["mean_r"]["new"]], atol=1e-4)  # fmt: skip
        for f, said in zip(("low", "high"), p["change_by_fold_and_seed"], strict=True):
            of = r[[u["fold"] == f for u in p["by_unit"]]].mean(0)
            assert np.allclose(of[1] - of[0], said, atol=2e-4)


def test_the_gain_is_the_same_everywhere_on_0009b():
    r = scores(MAIN)
    assert len(r) == 36 and (r[:, 1] > r[:, 0]).all()
    assert len({u["surface"] for u in MAIN["by_unit"]}) == 18
    pairs = np.array(MAIN["change_by_fold_and_seed"])
    assert f"gained between {pairs.min():.4f} and {pairs.max():.4f}" in REPORT
    for f, label in (("low", "trained low, scored high"), ("high", "trained high, scored low")):  # fmt: skip
        old, new = r[[u["fold"] == f for u in MAIN["by_unit"]]].mean(0)
        row = f"| {label} | {', '.join(f'{x:.4f}' for x in old)} | {', '.join(f'{x:.4f}' for x in new)} |"  # fmt: skip
        assert row in REPORT, row
        assert new.min() > old.max()


def test_0343p_leans_on_one_surface():
    gain = np.diff(scores(OTHER).mean(2), axis=1)[:, 0]
    one = np.array([u["surface"].startswith("20250511003658") for u in OTHER["by_unit"]])  # fmt: skip
    assert len(gain) == 16 and (gain > 0).sum() == 14 and one.sum() == 2
    assert np.round(gain[one], 3).tolist() == [0.068, 0.1]
    assert round(gain[~one].mean(), 3) == 0.017
    assert "14 of its 16 parts improved" in REPORT and "gained 0.068 and 0.100, and without it the mean gain is 0.017" in REPORT  # fmt: skip


def test_the_gap_in_training_loss_stays():
    g = RECORD["training_loss_old_less_new_by_steps"]
    assert g["0-1000"] < g["1000-2000"] < min(v for k, v in g.items() if int(k.split("-")[0]) >= 2000)  # fmt: skip
    assert (f"{g['2000-4000']:.4f} in steps 2,000 to 4,000, {g['6000-9000']:.4f} in steps 6,000 to 9,000, "
            f"{g['12000-15000']:.4f} in the last 3,000") in REPORT  # fmt: skip


def test_the_first_runs_against_the_key_in_its_place():
    c = RECORD["first_runs_on_corrected_key"]
    assert c["described_only"] and "will be trained again" not in REPORT
    for name, short in (("PHerc0009B", "**PHerc. 0009B**"), ("PHerc0343P", "PHerc. 0343P")):  # fmt: skip
        r, p, t = c[name], c[name]["interval_papyrus"], c[name]["interval_training"]
        row = (f"| {short} | {r['mean_r']['old']:.4f} | {r['mean_r']['new']:.4f} | {r['change']:+.4f} | "
               f"{p['low']:+.4f} to {p['high']:+.4f} | {t['low']:+.4f} to {t['high']:+.4f} |")  # fmt: skip
        assert row in REPORT, row


def test_the_runs_on_labels_in_their_place_are_the_finding(compare_equal):
    again = RECORD["trained_again"]
    amendment = words(again["registration"])
    assert "Finding 159: `NEW_TEACHES_MORE` again 88%" in amendment and again["expected_NEW_TEACHES_MORE"] == 88  # fmt: skip
    assert "I had given this verdict 88%" in REPORT and f"commit `{again['registration_commit']}`" in REPORT  # fmt: skip
    assert again["verdict"] == again["PHerc0009B"]["verdict"] == "NEW_TEACHES_MORE"
    top = REPORT[: REPORT.index("*Everything below is as first published")]
    strategy = words("docs/RESEARCH_STRATEGY.md")
    for label, name in (("**PHerc. 0009B (registered)**", "PHerc0009B"), ("PHerc. 0343P (described)", "PHerc0343P")):  # fmt: skip
        p = again[name]
        a, b, r = p["interval_papyrus"], p["interval_training"], p["mean_r"]
        assert compare_equal.verdict(p["change"], a, b) == p["verdict"]
        row = (f"| {label.replace('**', '')} | {r['old']:.4f} | {r['new']:.4f} | {p['change']:+.4f} | "
               f"{a['low']:+.4f} to {a['high']:+.4f} | {b['low']:+.4f} to {b['high']:+.4f} |")  # fmt: skip
        assert row in top.replace("**", ""), row
        assert np.allclose(scores(p).mean((0, 2)), [r["old"], r["new"]], atol=1e-4)
        assert f"{p['change']:+.4f}" in strategy
    main = again["PHerc0009B"]
    assert f"The gain on 0009B is {round(100 * main['change'] / main['mean_r']['old'])}% of the old score" in top  # fmt: skip


def test_the_new_runs_differ_from_the_first_in_their_labels_only():
    first, again = RECORD["runs"], RECORD["trained_again"]["runs"]
    assert set(first) == set(again)
    for name, run in again.items():
        assert all(run[k] == first[name][k] for k in ("steps", "rate", "batch")), name
    for f in ("low", "high"):
        for key in ("crops", "crops_with_ink"):
            assert len({r[key] for n, r in again.items() if f"_{f}_" in n}) == 1


def test_what_the_correction_says_of_the_parts():
    again = RECORD["trained_again"]
    main, other = again["PHerc0009B"], again["PHerc0343P"]
    r = scores(main)
    assert len(r) == 36 and (r[:, 1] > r[:, 0]).all()
    pairs = np.array(main["change_by_fold_and_seed"])
    assert f"gained between {pairs.min():.4f} and {pairs.max():.4f}" in REPORT
    for f, label in (("low", "trained low, scored high"), ("high", "trained high, scored low")):  # fmt: skip
        old, new = r[[u["fold"] == f for u in main["by_unit"]]].mean(0)
        row = f"| {label} | {', '.join(f'{x:.4f}' for x in old)} | {', '.join(f'{x:.4f}' for x in new)} |"  # fmt: skip
        assert row in REPORT, row
        assert new.min() > old.max()
    gain = np.diff(scores(other).mean(2), axis=1)[:, 0]
    one = np.array([u["surface"].startswith("20250511003658") for u in other["by_unit"]])  # fmt: skip
    assert len(gain) == 16 and (gain > 0).sum() == 15 and one.sum() == 2
    assert np.round(gain[one], 3).tolist() == [0.068, 0.116] and round(gain[~one].mean(), 3) == 0.027  # fmt: skip
    assert (
        "gained 0.068 and 0.116, but without that surface the mean gain is now 0.027"
        in REPORT
    )
    g = again["training_loss_old_less_new_by_steps"]
    assert (f"{g['2000-4000']:.4f} in steps 2,000 to 4,000, {g['6000-9000']:.4f} in steps 6,000 to 9,000, "
            f"{g['12000-15000']:.4f} in the last 3,000") in REPORT  # fmt: skip
