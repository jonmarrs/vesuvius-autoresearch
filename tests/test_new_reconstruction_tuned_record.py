"""Finding 161's record builder: it copies, it refuses what is missing or was made with other settings."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "repro" / "new_reconstruction"))
rec = pytest.importorskip("record_tuned")

PAIRS = ("tuned_on_new_against_v5", "tuned_on_new_against_tuned_on_old")


def put(path: Path, what) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(what if isinstance(what, str) else json.dumps(what))


@pytest.fixture
def data(tmp_path):
    t = tmp_path / "tuning"
    (tmp_path / "labels_placed").mkdir()
    (tmp_path / "labels").symlink_to("labels_placed")
    read = {"read": "x.npy", "layer_order": {"would_turn": False, "forward": 0.6, "reverse": 0.3}}  # fmt: skip
    for arm in ("old", "new"):
        for s in "123":
            put(t / "runs" / f"{arm}_{s}" / "record.json", {"arm": arm, "seed": int(s), "rate": 1e-4, "steps": 10000, "surfaces": 55, "crops": 9,
                                                            "crops_with_ink": 4, "size": 384, "batch": 2, "losses": [1.1, 0.9], "seconds": 5})  # fmt: skip
            put(t / "runs" / f"{arm}_{s}" / "reader.pt", f"{arm}{s}")
            for w in rec.PLACES:
                put(t / "logs" / f"read_{arm}_{s}_{w}.log", "noise\n" + json.dumps(read) + "\n")  # fmt: skip
        for r in ("new3", "new3_v5"):
            for w in rec.PLACES:
                put(t / "logs" / f"after_{r}_{arm}_{w}.log", read)
    put(t / "logs" / "pilot_scores.log", '{"map": "1e-4:4000/a.npy", "auc": 0.89}\n{"map": "1e-4:10000/a.npy", "auc": 0.9}\n{"map": "v5/a.npy", "auc": 0.88}\n')  # fmt: skip
    put(t / "layer_order_old.json", {"count": {"as_stored": 2}, "surfaces": [{"stored": 0.8, "turned": 0.5}, {"stored": 0.7, "turned": 0.6}]})  # fmt: skip
    put(t / "prep_new.log", 'x\n{"segment": "a", "median_layer_row_col": [0.02, 0.09, 0.01]}\n{"segment": "b", "median_layer_row_col": [0.03, 0.01, 0.01]}\nALL_NEW\n')  # fmt: skip
    scored = {"seeds": ["1", "2", "3"], "gain_line": 0.01, **{p: {"verdict": "NOT_SETTLED"} for p in PAIRS}}  # fmt: skip
    put(t / "run_1447.json", {"where": "1447", **scored})
    put(t / "run_w047.json", {"where": "20260206000001", **scored})
    for f in ("after_1447.json", "after_w047.json"):
        put(t / f, {"others": {}})
    return tmp_path


def test_the_record(data, tmp_path):
    out = tmp_path / "r.json"
    assert rec.main([str(data), str(out)]) == 0
    got = json.loads(out.read_text())
    assert got["verdicts"] == dict.fromkeys(PAIRS, "NOT_SETTLED")
    assert [r["auc_w035"] for r in got["settings"]["pilot"]] == [0.88, 0.89, 0.9]
    assert got["checks"]["moved_meshes"] == {"surfaces": 2, "largest_median_miss_voxels": 0.09, "limit": 0.5}  # fmt: skip
    assert len(got["runs"]) == 6 and len({r["weights_sha256"] for r in got["runs"].values()}) == 6  # fmt: skip
    assert set(got["v5_layer_order"]) == {"old_1", "old_2", "old_3", "new_1", "new_2", "new_3", "new3_on_old", "new3_on_new", "new3_v5_on_old", "new3_v5_on_new"}  # fmt: skip


@pytest.mark.parametrize("change", [{"rate": 3e-5}, {"steps": 4000}, {"seed": 2}, {"crops": 8}])  # fmt: skip
def test_a_run_with_other_settings_is_refused(data, change):
    path = data / "tuning" / "runs" / "new_3" / "record.json"
    put(path, {**json.loads(path.read_text()), **change})
    with pytest.raises(SystemExit):
        rec.record(data)


def test_what_is_missing_is_refused(data):
    (data / "tuning" / "after_1447.json").unlink()
    with pytest.raises(SystemExit, match="after_1447"):
        rec.record(data)


def test_runs_on_the_displaced_labels_are_refused(data):
    (data / "labels").unlink()
    (data / "labels").mkdir()
    with pytest.raises(SystemExit, match="labels in their place"):
        rec.record(data)


def test_a_reading_that_was_not_made_afresh_is_refused(data):
    put(data / "tuning" / "logs" / "read_new_2_w058.log", {"already": "w058.npy"})
    with pytest.raises(SystemExit, match="read_new_2_w058"):
        rec.record(data)


def test_what_it_calls_registered_is_in_the_registration_and_its_amendment():
    first_text, text = (" ".join((ROOT / f).read_text().split()) for f in (rec.REGISTRATION, rec.AMENDMENT))  # fmt: skip
    first, second = rec.EXPECTED.values()
    assert "question 1 (tuned on new against V5): " + ", ".join(f"`{k}` {v:.0%}" for k, v in first.items()) in text  # fmt: skip
    assert "Question 2: " + ", ".join(f"`{k}` {v:.0%}" for k, v in second.items()) in text  # fmt: skip
    for t in (first_text, text):
        assert "rate 1e-4, 10,000 steps" in t and (rec.RATE, rec.STEPS) == (
            1e-4,
            10_000,
        )
