"""Finding 160's report says what its record holds, and its verdict is the registered rule's."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def words(path: str) -> str:
    return " ".join((ROOT / path).read_text().split())


RECORD = json.loads((ROOT / "reports/reader_v5_on_1447.json").read_text())
REPORT = words("reports/reader_v5_on_1447.md").replace("**", "")
REGISTRATION = words(RECORD["registration"])
READERS = {k: v["as_released"] for k, v in RECORD["readers"].items()}


@pytest.fixture(scope="module")
def compare():
    before = sys.modules.pop("compare_labelled", None)
    sys.path.insert(0, str(ROOT / "repro/new_reconstruction"))
    try:
        import compare_labelled

        yield compare_labelled
    finally:
        sys.path.pop(0)
        sys.modules.pop("compare_labelled", None)
        if before is not None:
            sys.modules["compare_labelled"] = before


def test_the_verdict_is_the_registered_rule_s(compare):
    for r in READERS.values():
        assert compare.verdict(r["change"], *r["interval"]) == r["verdict"]
    assert RECORD["verdict"] == READERS["v5"]["verdict"] == "NOT_SETTLED"
    assert "Verdict: `NOT_SETTLED`. I had given that 40%, and a clear gain 45%." in REPORT  # fmt: skip
    assert "first verdict at 45% and `NOT_SETTLED` at 40%" in REGISTRATION
    assert f"commit `{RECORD['registration_commit'][:8]}`" in REPORT
    assert compare.GAIN == RECORD["gain_line"] == 0.01 and "at least 0.01" in REGISTRATION  # fmt: skip


def test_the_table():
    for label, name in (("Reader V5 (registered)", "v5"), ("Reader V3 (described)", "reader_v3"), ("`ink_9um` (described)", "ink9um")):  # fmt: skip
        r, w = READERS[name], READERS[name]["windings"]
        scores = " | ".join(f"{w[p][a]:.4f}" for p in ("w058", "w060") for a in ("old", "new"))  # fmt: skip
        row = f"| {label} | {scores} | {r['change']:+.4f} | {r['interval'][0]:+.4f} to {r['interval'][1]:+.4f} |"  # fmt: skip
        assert row in REPORT, row
        assert r["change"] == pytest.approx(np.mean([w[p]["change"] for p in w]), abs=1e-4)  # fmt: skip
        assert all(w[p]["new"] > w[p]["old"] for p in w)
    assert [n for n, r in READERS.items() if r["interval"][0] > 0] == ["ink9um"]
    assert sum(p["squares"] for p in READERS["v5"]["windings"].values()) == 57


def test_the_guard_and_the_mapping_held():
    here, author = RECORD["guard"]["here"], RECORD["guard"]["author"]
    assert all(abs(here[w] - author[w]) <= 0.005 for w in ("w058", "w060"))
    assert f"V5 gives {here['w058']:.4f} and {here['w060']:.4f} here; its author has {author['w058']:.4f} and {author['w060']:.4f}" in REPORT  # fmt: skip
    left_out = [v["median"] for k, v in RECORD["mapping_left_over_voxels"].items() if k != "matrix_alone"]  # fmt: skip
    assert len(left_out) == 4 and max(left_out) < 0.5
    assert f"misses by {min(left_out):.2f} to {max(left_out):.2f} voxels" in REPORT
    old = READERS["v5"]["windings"]
    moved = [old[w]["old"] - here[w] for w in ("w058", "w060")]
    assert f"moves V5's score by {moved[0]:+.3f} and {moved[1]:+.3f}" in REPORT


def test_blurring_and_the_means():
    b = RECORD["readers"]["v5"]["both_maps_blurred"]
    assert f"V5's change is {b['sigma_4']['change']:+.4f} and {b['sigma_8']['change']:+.4f}" in REPORT  # fmt: skip
    mean = {(n, a): np.mean([READERS[n]["windings"][w][a] for w in ("w058", "w060")]) for n in READERS for a in ("old", "new")}  # fmt: skip
    assert f"V5 on the old volume (mean {mean['v5', 'old']:.3f}) beats Reader V3 on the new one ({mean['reader_v3', 'new']:.3f})" in REPORT  # fmt: skip
    assert f"V5 on the new volume, {mean['v5', 'new']:.3f}" in REPORT


def test_the_layer_order():
    order, turned = RECORD["v5_layer_order"], RECORD["after_the_verdict"]["v5_auc_with_the_layers_turned_round"]  # fmt: skip
    assert {k: v["would_turn"] for k, v in order.items()} == {f"{a}_{w}": w == "w058" for a in ("published", "old", "new") for w in ("w058", "w060")}  # fmt: skip
    for w in ("w058", "w060"):
        o = order[f"old_{w}"]
        row = (f"| {w} | {o['as_the_labels_authors']:.3f} | {o['turned']:.3f} | "
               f"{READERS['v5']['windings'][w]['old']:.4f} | {turned[f'old_{w}']:.4f} |")  # fmt: skip
        assert row in REPORT, row
    assert all(0.45 < v < 0.55 for v in turned.values()) and len(turned) == 4
    assert min(abs(o["as_the_labels_authors"] - o["turned"]) for k, o in order.items() if k.endswith("w058")) > 0.12  # fmt: skip


def test_no_path_of_this_machine_is_in_the_record():
    assert "/home/" not in json.dumps(RECORD)
