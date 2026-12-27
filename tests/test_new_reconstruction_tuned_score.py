"""The score of the tuned reader: what counts as better, that runs are paired by seed, and what is left out."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "repro" / "new_reconstruction"


@pytest.fixture(scope="module")
def tools():
    names = ("compare_labelled", "compare_tuned")
    before, path = {n: sys.modules.get(n) for n in names}, list(sys.path)
    sys.path.insert(0, str(HERE))
    loaded = {}
    try:
        for n in names:
            spec = importlib.util.spec_from_file_location(n, HERE / f"{n}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[n] = module
            spec.loader.exec_module(module)
            loaded[n] = module
        # small pages and few draws: the arithmetic is the same
        loaded["compare_labelled"].SQUARE, loaded["compare_labelled"].BINS, loaded["compare_tuned"].DRAWS = 128, 128, 500  # fmt: skip
        yield types.SimpleNamespace(**loaded)
    finally:
        sys.path[:] = path
        for n, m in before.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m


SHAPE = (512, 768)


def page(seed):
    """Ink, and a function that gives a map that finds it with the given strength."""
    rng = np.random.default_rng(seed)
    ink = np.kron(rng.random((SHAPE[0] // 8, SHAPE[1] // 8)) < 0.25, np.ones((8, 8))).astype(bool)  # fmt: skip

    def reading(strength, noise):
        return (strength * ink + np.random.default_rng(noise).normal(size=SHAPE)).astype(np.float32)  # fmt: skip

    return ink, reading


def parts(tools, strengths, first_noise=0):
    out = {}
    for place, seed in (("a", 1), ("b", 2)):
        ink, reading = page(seed)
        use = np.ones(SHAPE, bool)
        out[place] = [tools.compare_labelled.counts(reading(s, 100 * seed + first_noise + k), ink, use) for k, s in enumerate(strengths)]  # fmt: skip
    return out


@pytest.mark.parametrize(
    ("numbers", "want"),
    [((0.01, 0.001, 0.02), "FIRST_READS_BETTER"), ((0.009, 0.001, 0.02), "NOT_SETTLED"), ((0.02, -0.001, 0.04), "NOT_SETTLED"),
     ((-0.02, -0.03, -0.01), "SECOND_READS_BETTER"), ((0.001, -0.009, 0.009), "ABOUT_THE_SAME")],
)  # fmt: skip
def test_the_rule(tools, numbers, want):
    assert tools.compare_tuned.verdict(*numbers) == want


def test_a_better_reader_is_found_and_the_same_one_is_not(tools):
    t = tools.compare_tuned
    v5 = parts(tools, [1.0], 50)
    got = t.change(parts(tools, [1.2, 1.2, 1.2]), v5)
    assert got["verdict"] == "FIRST_READS_BETTER"
    assert got["interval"][0] < got["change"] < got["interval"][1]
    assert {p["squares"] for p in got["places"].values()} == {24}
    assert [len(p["first"]) for p in got["places"].values()] == [3, 3]
    assert t.change(v5, parts(tools, [1.2]))["verdict"] == "SECOND_READS_BETTER"
    assert t.change(parts(tools, [1.0, 1.0], 10), parts(tools, [1.0, 1.0], 20))["verdict"] == "ABOUT_THE_SAME"  # fmt: skip


def test_training_runs_that_disagree_widen_the_interval(tools):
    t, v5 = tools.compare_tuned, parts(tools, [1.0], 50)
    alike, apart = (t.change(parts(tools, s), v5)["interval"] for s in ([1.2, 1.2, 1.2], [0.9, 1.2, 1.5]))  # fmt: skip
    assert apart[1] - apart[0] > 3 * (alike[1] - alike[0])
    # runs that rise and fall together in both arms are compared seed by seed
    paired = t.change(parts(tools, [0.95, 1.25, 1.55]), parts(tools, [0.9, 1.2, 1.5], 50))["interval"]  # fmt: skip
    assert paired[1] - paired[0] < (apart[1] - apart[0]) / 2


def test_unequal_runs_are_refused(tools):
    with pytest.raises(ValueError, match="same number of runs"):
        tools.compare_tuned.change(parts(tools, [1, 1, 1]), parts(tools, [1, 1]))


def test_the_fine_labels_leave_out_the_unsure_and_the_uncovered(tools, tmp_path):
    (tmp_path / "labels").mkdir()
    ink = np.tile(np.array([[0, 64, 65, 127, 128, 255, 10, 200]], np.uint8), (10, 1))
    use = np.array([[True, True], [True, False]])
    np.savez(tmp_path / "labels" / "s.npz", ink=ink, use=use)
    is_ink, scored = tools.compare_tuned.fine_labels(tmp_path, "s")
    assert is_ink[0].tolist() == [False, False, False, False, True, True, False, True]
    assert scored[0].tolist() == [True, True, False, False, True, True, True, True]
    assert scored[5].tolist() == [True, True, False, False, False, False, False, False]
    assert not scored[8:].any()  # the last rows make no whole cell


def base_as_other(base, tmp_path):
    """Reader V5's own new maps, laid out as another reader's folder."""
    (tmp_path / "same").mkdir()
    for w in ("w058", "w060"):
        np.save(tmp_path / "same" / f"{w}.npy", np.load(base / "maps" / "v5" / f"new_{w}.npy"))  # fmt: skip
    return tmp_path / "same"


def test_1447_end_to_end(tools, tmp_path):
    cv2 = pytest.importorskip("cv2")
    base, runs = tmp_path / "p1447", tmp_path / "runs"
    for w, seed in (("w058", 1), ("w060", 2)):
        ink, reading = page(seed)
        labels = base / "data" / w / "labels"
        labels.mkdir(parents=True)
        cv2.imwrite(str(labels / "inklabels.png"), ink.astype(np.uint8) * 255)
        cv2.imwrite(str(labels / "mask.png"), np.full(SHAPE, 255, np.uint8))
        for k, (a, own, tuned) in enumerate((("old", 1.0, 1.0), ("new", 1.1, 1.4))):
            (base / "layers" / a).mkdir(parents=True, exist_ok=True)
            (base / "maps" / "v5").mkdir(parents=True, exist_ok=True)
            layers = np.lib.format.open_memmap(base / "layers" / a / f"{w}.npy", "w+", np.uint8, (31, *SHAPE))  # fmt: skip
            layers[15] = 1
            layers[15, : 25 * (k + 1)] = (
                0  # what either volume lacks is scored for none
            )
            np.save(base / "maps" / "v5" / f"{a}_{w}.npy", reading(own, 7 + k))
            for s in (1, 2):
                (runs / f"{a}_{s}").mkdir(parents=True, exist_ok=True)
                np.save(runs / f"{a}_{s}" / f"{w}.npy", reading(tuned, 10 * s + k))
    got = tools.compare_tuned.score(tmp_path, runs, "1447")
    assert got["v5_better_on"] == "new" and got["seeds"] == ["1", "2"]
    assert got["tuned_on_new_against_v5"]["verdict"] == "FIRST_READS_BETTER"
    assert got["tuned_on_new_against_tuned_on_old"]["change"] > got["tuned_on_new_against_v5"]["change"]  # fmt: skip
    assert got["tuned_on_old_against_v5_on_old"]["verdict"] == "ABOUT_THE_SAME"
    # a reader no verdict is about stands against V5 on the same squares, so a map of a run repeats that run's number
    other = tools.compare_tuned.score_others(tmp_path, runs, "1447", [runs / "new_1", base_as_other(base, tmp_path)])  # fmt: skip
    assert other["v5_better_on"] == "new" and set(other["others"]) == {"new_1", "same"}
    for w, place in other["others"]["new_1"]["places"].items():
        assert (
            place["first"] == got["tuned_on_new_against_v5"]["places"][w]["first"][:1]
        )
    assert other["others"]["same"]["change"] == 0 and other["others"]["same"]["interval"] == [0, 0]  # fmt: skip
    (runs / "old_3").mkdir()
    with pytest.raises(SystemExit, match="same runs"):
        tools.compare_tuned.score(tmp_path, runs, "1447")


def test_a_held_out_winding_end_to_end(tools, tmp_path, capsys):
    ink, reading = page(3)
    (tmp_path / "labels").mkdir()
    use = np.ones((SHAPE[0] // 4, SHAPE[1] // 4), bool)
    np.savez(tmp_path / "labels" / "w.npz", ink=ink.astype(np.uint8) * 200, use=use)
    runs = tmp_path / "runs"
    for name, strength in (("v5_old", 1.2), ("v5_new", 1.0), ("old_1", 1.2), ("new_1", 1.6)):  # fmt: skip
        (runs / name).mkdir(parents=True)
        np.save(runs / name / "w.npy", reading(strength, 5))
    out = tmp_path / "w.json"
    assert tools.compare_tuned.main(["verdict", str(tmp_path), "w", str(runs), str(out)]) == 0  # fmt: skip
    got = json.loads(out.read_text())
    assert got["where"] == "w" and got["v5_better_on"] == "old"
    assert got["tuned_on_new_against_v5"]["verdict"] == "FIRST_READS_BETTER"
    assert got["tuned_on_old_against_v5_on_old"]["change"] == 0
    assert tools.compare_tuned.main(["verdict", str(tmp_path), "w", str(runs), str(out)]) == 2  # fmt: skip
    capsys.readouterr()
    tools.compare_tuned.main(["maps", str(tmp_path), "w", str(runs / "v5_new" / "w.npy"), str(runs / "new_1" / "w.npy")])  # fmt: skip
    first, second = (json.loads(x) for x in capsys.readouterr().out.splitlines())
    assert first["map"] == "v5_new/w.npy" and first["auc"] < second["auc"]
