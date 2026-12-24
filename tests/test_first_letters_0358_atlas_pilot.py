"""Finding 154's pilot: each pair of surfaces is compared once, and the record carries what the runs wrote."""

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

STUDY = Path(__file__).resolve().parents[1] / "repro/first_letters/pherc0358_winner"


@pytest.fixture(scope="module")
def ap():
    spec = importlib.util.spec_from_file_location("atlas_pilot", STUDY / "atlas_pilot.py")  # fmt: skip
    module = importlib.util.module_from_spec(spec)
    sys.modules["atlas_pilot"] = module
    spec.loader.exec_module(module)
    return module


def sheet(radius: float, n: int = 40) -> tuple[np.ndarray, np.ndarray]:
    """A 20-voxel grid on a cylinder about the axis x = y = 4000."""
    z, a = np.meshgrid(np.arange(n) * 20.0 + 9000, np.arange(n) * 20.0 / radius, indexing="ij")  # fmt: skip
    return np.stack([4000 + radius * np.cos(a), 4000 + radius * np.sin(a), z], -1), np.ones((n, n), bool)  # fmt: skip


@pytest.fixture
def folders(ap, tmp_path):
    import trace_pages

    jump, ok = sheet(1000)
    away, _ = sheet(1015)
    jump[:, 20:] = away[:, 20:]
    for run, name, xyz in (("eight", "a", sheet(1000)[0]), ("eight", "b", sheet(1000.5)[0]), ("eight", "c", jump), ("big", "big_a", sheet(1000)[0]), ("full", "full_a", sheet(1000)[0])):  # fmt: skip
        trace_pages.write_tifxyz(tmp_path / run / "thinned" / name, xyz, ok, name)
        note = {"area_vx2": 640000, "seconds": 9.5, "accepted": 8, "attempted": 9, "tiles_max": 25, "guards": {}, "gpu_peak_mib": 11874, "tiles": []}  # fmt: skip
        (tmp_path / run / f"{name}.json").write_text(json.dumps(note))
    (tmp_path / "bare").mkdir()
    trace_pages.write_tifxyz(tmp_path / "older/auto_grown_s", *sheet(1001), "s")
    (tmp_path / "axis.json").write_text(json.dumps({"control_points": [{"x": 4000, "y": 4000, "z": 0}, {"x": 4000, "y": 4000, "z": 20000}]}))  # fmt: skip
    return tmp_path


def test_the_pilot_s_record(ap, folders):
    out = folders / "record.json"
    assert ap.main([str(out), "--pilot", str(folders), "--older", str(folders / "older"), "--umbilicus", str(folders / "axis.json")]) == 0  # fmt: skip
    d = json.loads(out.read_text())
    each = d["separate_seeds"]["each"]
    assert set(each) == {"eight/a / eight/b", "eight/a / eight/c", "eight/b / eight/c"}
    assert each["eight/a / eight/b"]["kind"] == "one sheet"
    assert each["eight/a / eight/c"]["kind"] == each["eight/b / eight/c"]["kind"] == "both"  # fmt: skip
    assert {k: d["separate_seeds"][k] for k in ("pairs", "one_sheet", "part_one_sheet_part_apart", "other")} == {"pairs": 3, "one_sheet": 1, "part_one_sheet_part_apart": 2, "other": 0}  # fmt: skip
    older = d["older_tracers"]
    assert older["pairs"] == 5 and older["one_sheet"] == 4 and older["part_one_sheet_part_apart"] == 1  # fmt: skip
    assert set(d["large_against_each_other"]) == {"full/full_a / big/big_a"}
    assert len(d["large_against_the_eight"]) == 6
    assert d["surfaces"]["eight/a"]["seconds"] == 9.5 and "tiles" not in d["surfaces"]["eight/a"]  # fmt: skip


def test_the_letters_pairs_use_the_pilot_s_measure(ap, folders):
    import atlas_pairs

    out = folders / "pairs.json"
    assert atlas_pairs.main([str(out), str(folders / "eight/thinned"), "--umbilicus", str(folders / "axis.json")]) == 0  # fmt: skip
    d = json.loads(out.read_text())
    assert (d["surfaces"], d["pairs_possible"], d["pairs"]) == (3, 3, 3)
    assert (d["one_sheet"], d["part_one_sheet_part_apart"], d["other"]) == (1, 2, 0)


ROOT = STUDY.parents[2]
PLAN = (ROOT / "docs/preregistration/2026-12-23_first_letters_0358_winding_surface.md").read_text()  # fmt: skip


def test_the_registration_pins_the_scripts_it_runs():
    pinned = dict(re.findall(r"\| `([a-z0-9_]+\.(?:py|sh))` \| `([0-9a-f]{64})` \|", PLAN))  # fmt: skip
    assert len(pinned) == 8 and "HASH_TABLE" not in PLAN and "PILOT_TEXT" not in PLAN
    for name, digest in pinned.items():
        assert hashlib.sha256((STUDY / name).read_bytes()).hexdigest() == digest, name


def test_the_registration_states_the_pilot_s_record():
    d = json.loads((ROOT / "reports/first_letters_0358_winding_surface_pilot.json").read_text())  # fmt: skip
    flat = " ".join(PLAN.split())
    full = d["surfaces"]["full/full_w029_r060_c140"]
    assert f"covers {full['area_vx2'] / 1e6:.2f} million square voxels in {full['seconds'] / 60:.0f} minutes" in flat  # fmt: skip
    s = d["separate_seeds"]
    assert (s["one_sheet"], s["part_one_sheet_part_apart"]) == (2, 1)
    near = sorted(c["within_2"] for c in s["each"].values() if c["kind"] == "one sheet")
    split = next(c for c in s["each"].values() if c["kind"] == "both")
    assert f"on {near[0]:.0%} and {near[1]:.0%} of what they share" in flat
    assert f"agrees on {split['within_2']:.0%} and lies over 10 voxels apart on {split['beyond_10']:.0%}" in flat  # fmt: skip
    older = {p: c for p, c in d["older_tracers"]["each"].items() if p.startswith("eight/") and c["alongside"] >= 0.3}  # fmt: skip
    same = [c for c in older.values() if c["within_2"] >= 0.5]
    assert len({p.split(" / ")[0] for p, c in older.items() if c["within_2"] >= 0.5}) == 3  # fmt: skip
    assert f"on {min(c['within_2'] for c in same):.0%} to {max(c['within_2'] for c in same):.0%} of what they share and beyond 10 on at most {max(c['beyond_10'] for c in same):.0%}" in flat  # fmt: skip
    middle = [c for p, c in older.items() if p.startswith("eight/w029_r060_c140")]
    assert middle and all(c["beyond_10"] > 0.5 for c in middle)


def test_the_freeze_note_states_the_frozen_files_and_the_pairs():
    flat = " ".join(PLAN.split())
    raw = (ROOT / "reports/first_letters_0358_winding_surface_frozen.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() in PLAN and f"of all {len(json.loads(raw))}" in flat  # fmt: skip
    d = json.loads((ROOT / "reports/first_letters_0358_winding_surface_pairs.json").read_text())  # fmt: skip
    assert d["surfaces"] == 9 and d["pairs"] == d["pairs_possible"] == 36
    assert d["one_sheet"] == 0
    assert f"{d['part_one_sheet_part_apart']} share a sheet in one part" in flat
    assert f"The other {d['other']} share under a tenth" in flat
    # "both" needs a tenth on the same sheet, so with a tenth or more apart "other" is under one; the record rounds to 0.01.
    assert all(c["within_2"] <= 0.1 and c["beyond_10"] >= 0.5 for c in d["each"].values() if c["kind"] == "other")  # fmt: skip
