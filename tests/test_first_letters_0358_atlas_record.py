"""Finding 154's record: starts grown or skipped, the frozen files checked, and the zone's nodes sorted by surface."""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parents[1] / "repro/first_letters/pherc0358_winner"


@pytest.fixture(scope="module")
def ar():
    spec = importlib.util.spec_from_file_location("atlas_record", STUDY / "atlas_record.py")  # fmt: skip
    module = importlib.util.module_from_spec(spec)
    sys.modules["atlas_record"] = module
    spec.loader.exec_module(module)
    return module


def study(tmp_path: Path) -> Path:
    (tmp_path / "grown").mkdir()
    seeds = [{"name": n, "xyz": [i, 0, 0]} for i, n in enumerate("abc")]
    (tmp_path / "seeds.json").write_text(json.dumps({"seeds": seeds}))
    for i in (0, 2):
        note = {"seed": seeds[i], "area_vx2": 25 * i, "seconds": 1.0, "accepted": 1, "attempted": 2, "guards": {}, "tiles": []}  # fmt: skip
        (tmp_path / f"grown/{seeds[i]['name']}.json").write_text(json.dumps(note))
    (tmp_path / "grow.log").write_text('3 seeds\n{"name": "a"}\n{"skipped": "b", "already_on": "a"}\nGROW_EXIT 0\n')  # fmt: skip
    return tmp_path


def test_every_start_is_accounted_for(ar, tmp_path):
    g = ar.growth(study(tmp_path))
    assert list(g) == ["a", "b", "c"] and g["b"] == {"skipped_on": "a"}
    assert g["c"]["area_vx2"] == 50 and "tiles" not in g["c"]


def test_a_start_that_is_neither_grown_nor_skipped_is_an_error(ar, tmp_path):
    s = study(tmp_path)
    (s / "grown/c.json").unlink()
    with pytest.raises(KeyError):
        ar.growth(s)


def test_a_surface_changed_after_the_freeze_is_noticed(ar, tmp_path):
    s = study(tmp_path)
    f = s / "grown/a.json"
    (s / "frozen.json").write_text(json.dumps({"a.json": hashlib.sha256(f.read_bytes()).hexdigest()}))  # fmt: skip
    assert ar.frozen_files_unchanged(s)
    f.write_text("{}")
    assert not ar.frozen_files_unchanged(s)


def test_the_zone_is_sorted_by_the_surfaces_about_it(ar):
    y, x = np.meshgrid(np.arange(40) * 20.0, np.arange(40) * 20.0, indexing="ij")

    def flat(z, cols):
        ok = np.zeros((40, 40), bool)
        ok[:, cols] = True
        return np.stack([x, y, np.full(x.shape, z)], -1), ok

    ref, cells = flat(1000.0, slice(0, 40))
    z = ar.about(ref, cells, {"on_left": flat(1002.0, slice(0, 10)), "also_left": flat(999.0, slice(0, 10)), "next_sheet": flat(1014.0, slice(10, 30))})  # fmt: skip
    assert z["on_some_surface"] == z["on_two_or_more"] and abs(z["on_some_surface"] - 0.25) <= 0.05  # fmt: skip
    assert abs(z["beside_one_but_on_none"] - 0.5) <= 0.06 and abs(z["beside_none"] - 0.25) <= 0.05  # fmt: skip
    assert z["each"]["next_sheet"]["on"] == 0 and z["each"]["next_sheet"]["beside"] > 0.4  # fmt: skip
