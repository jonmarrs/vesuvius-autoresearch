"""Finding 164's added test (repro/new_reconstruction/known_text_chance.py), and the reader going on after a stop."""

from __future__ import annotations

import argparse
import json
import sys
import types
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("known_text_chance", "known_text_v5", "band_v5_record", "band_v5")
CELLS = {8: 4, 9: 2000, 10: 180000, 12: 240000}  # w010 and w012 hold the letters


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in NAMES:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import band_v5
    import known_text_chance

    yield known_text_chance, band_v5
    for n in NAMES:
        sys.modules.pop(n, None)


def band(first: float, count: int = 20) -> dict:
    """`count` windings of three windows; those of w010 and w012 score `first` more than the others' spread allows."""
    rng = np.random.default_rng(0)
    return {"missing": [], "windings": {f"w{w:03d}": [{"x0": x, "glyph": float(rng.random() + first * (w in (10, 12)))} for x in (0, 1300, 2000)]
                                        for w in range(count)}}  # fmt: skip


def place() -> dict:
    return {"windows": {f"w{w:03d}": {"place_cells": c, "by_window": [{"x0": x, "place_cells": c} for x in (0, 1300, 2000)]}
                        for w, c in (dict.fromkeys(range(20), 0) | CELLS).items()}}  # fmt: skip


def names(record: dict) -> list[str]:
    return list(record["windings"])


def test_letters_ranked_first_have_support_and_last_have_none(modules):
    kc, _ = modules
    high, low = (kc.judge(b, band(0), place(), names(b)) for b in (band(5), band(-5)))
    assert high["reading"]["windings"] == ["w010", "w012"] and high["reading"]["mean_rank"] == 3.5  # fmt: skip
    # 16 windings hold no part of the letters and have one run of three windows each: 120 pairs, none as high
    assert (high["reading"]["pairs_elsewhere"], high["reading"]["p"]) == (120, round(1 / 121, 5))  # fmt: skip
    assert high["the_order_has_support"] is True
    assert low["reading"]["p"] == 1.0 and low["the_order_has_support"] is False


def test_p_counts_the_pairs_ranked_as_high(modules):
    kc, _ = modules
    b, held = band(-0.1), place()
    ranks = {k: i for i, k in enumerate(kc.order(kc.windows(b)), 1)}
    mean = {w: np.mean([r for k, r in ranks.items() if k[0] == w]) for w in names(b)}
    free = [w for w in names(b) if int(w[1:]) not in CELLS]
    seen = (mean["w010"] + mean["w012"]) / 2
    as_high = sum((mean[v] + mean[w]) / 2 <= seen + 1e-9 for v, w in combinations(free, 2))  # fmt: skip
    got = kc.judge(b, b, held, names(b))["reading"]
    assert 0 < as_high < 120
    assert got["p"] == round((1 + as_high) / 121, 5) and got["mean_rank"] == round(seen, 2)  # fmt: skip


def test_a_pair_is_of_two_windings_and_a_run_of_neighbours(modules):
    ranks = {("w002", x): r for x, r in ((0, 1), (1300, 2), (2600, 3), (3900, 10))} | {("w001", 0): 4}  # fmt: skip
    assert modules[0].runs(ranks, 3, set()) == [("w002", 2.0), ("w002", 5.0)]
    assert modules[0].runs(ranks, 3, {"w002"}) == []


def test_the_luck_of_the_best_of_eleven(modules):
    luck = modules[0].luck_of_the_best
    assert (round(luck(10, 11, 467), 2), round(luck(24, 11, 467), 2)) == (0.21, 0.44)
    draws = np.random.default_rng(1).permuted(np.tile(np.arange(1, 41), (20000, 1)), axis=1)[:, :3].min(1)  # fmt: skip
    assert abs(luck(5, 3, 40) - (draws <= 5).mean()) < 0.015


@pytest.mark.parametrize("order", [0, 1])
def test_a_band_with_a_winding_missing_is_refused(modules, order):
    whole, short = band(1), band(1)
    short["windings"].pop("w003")
    pair = [whole, whole]
    pair[order] = short
    with pytest.raises(SystemExit, match="19 of 20 windings"):
        modules[0].judge(*pair, place(), names(whole))
    pair[order] = band(1) | {"missing": ["w003"]}
    with pytest.raises(SystemExit, match="missing"):
        modules[0].judge(*pair, place(), names(whole))


def test_letters_on_another_number_of_windings_are_refused(modules):
    b, p = band(1), place()
    p["windows"]["w015"]["place_cells"] = 100000
    with pytest.raises(SystemExit, match="two windings"):
        modules[0].judge(b, b, p, names(b))


def test_it_reads_the_run_folder(modules, tmp_path, capsys):
    b = band(5)
    for order in ("reading", "reversed"):
        (tmp_path / order).mkdir()
        (tmp_path / order / "glyph.json").write_text(json.dumps(b))
    (tmp_path / "windings.txt").write_text("\n".join(names(b)))
    (tmp_path / "p.json").write_text(json.dumps(place()))
    assert modules[0].main([str(tmp_path), str(tmp_path / "p.json")]) == 0
    assert json.loads(capsys.readouterr().out)["the_order_has_support"] is True


def test_a_winding_stopped_before_its_log_line_is_read_again(modules, monkeypatch, tmp_path):  # fmt: skip
    """w001 is done; w002 has both maps, but its layers are still there: no sheet and no log line were written."""
    _, band_v5 = modules
    seen: list[int] = []

    def read_slab(model, layers, reverse, batch_size):
        seen.append(int(layers.max()))
        return np.zeros(layers.shape[1:], np.float32), None

    cuda = types.SimpleNamespace(max_memory_reserved=lambda: 0)
    for name, stub in {
        "torch": types.SimpleNamespace(cuda=cuda),
        "read_v5": types.SimpleNamespace(SHA=dict.fromkeys(("weights", "infer.py", "network.py"), "x"), sha256=lambda p: "x"),
        "reader_v5": types.SimpleNamespace(find_direction=lambda m, x: (None, 0.5, 0.5), load_reader=lambda w, d: None, read_slab=read_slab),
    }.items():  # fmt: skip
        monkeypatch.setitem(sys.modules, name, stub)
    monkeypatch.setattr(sys, "path", list(sys.path))
    (tmp_path / "windings.txt").write_text("w001\nw002\nw003\n")
    (tmp_path / "layers").mkdir()
    for order in band_v5.ORDERS:
        (tmp_path / order / "maps").mkdir(parents=True)
        for w in ("w001", "w002"):
            np.save(tmp_path / order / "maps" / f"{w}.npy", np.ones((8, 8), np.float16))
    for n in (2, 3):
        np.save(tmp_path / "layers" / f"w00{n}.npy", np.full((21, 8, 8), n, np.uint8))
    band_v5.read(argparse.Namespace(out=tmp_path, code=tmp_path, weights=tmp_path / "w.pt", batch=2, patience=1))  # fmt: skip
    assert seen == [2, 2, 3, 3]
    logged = [json.loads(line)["winding"] for line in (tmp_path / "log.jsonl").read_text().splitlines()]  # fmt: skip
    assert logged == ["w002", "w003"] and not list((tmp_path / "layers").iterdir())
    assert sorted(p.name for p in (tmp_path / "sheet").iterdir()) == ["w002_2.zarr", "w003_2.zarr"]  # fmt: skip


# --- review of #1346: runs on one winding, a share of exactly a tenth, and p at the line ---
def test_two_runs_on_one_winding_are_not_a_pair(modules):
    kc, _ = modules
    b = band(5)
    for w, listed in b["windings"].items():
        if w not in ("w010", "w012"):
            listed.append({"x0": 2700, "glyph": 0.5})
    got = kc.judge(b, band(0), place(), names(b))["reading"]
    # 16 free windings of four windows hold two runs of three each: 32 runs
    assert got["pairs_elsewhere"] == 32 * 31 // 2 - 16


def test_a_winding_with_exactly_a_tenth_of_the_letters_is_one_of_theirs(modules):
    b, p = band(1), place()
    for w, cells in (("w008", 0), ("w009", 100), ("w010", 450), ("w012", 450)):
        p["windows"][w]["place_cells"] = cells
    with pytest.raises(SystemExit, match="two windings"):
        modules[0].judge(b, b, p, names(b))


def test_a_p_of_exactly_the_line_has_support(modules, monkeypatch):
    kc, _ = modules
    monkeypatch.setattr(kc, "letters_rank", lambda scores, place: {"p": kc.LINE})
    b = band(5)
    assert kc.judge(b, band(0), place(), names(b))["the_order_has_support"] is True
