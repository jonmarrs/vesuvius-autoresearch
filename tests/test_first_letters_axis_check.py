"""axis_check.py: finding 145's verdict, that a fit's inner windings flag a wrong axis by their median excess."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "repro/first_letters/eligible_band")
)
import axis_check as C  # noqa: E402


def _rows(*items):
    return {
        f"w{i:03d}": {"excess": e, "r_own": r, "r_hand": h}
        for i, (e, r, h) in enumerate(items, 10)
    }


def test_inner_median_at_or_below_zero_is_flagged():
    rows = _rows(
        (-0.02, 100.0, 900.0),
        (0.01, 300.0, 1000.0),
        (-0.01, 450.0, 1100.0),
        (0.2, 800.0, 200.0),
    )
    v = C.scroll_verdict(rows, 500.0)
    assert v["verdict"] == "FLAGGED" and v["inner"]["windings"] == 3
    assert v["inner"]["excess_median"] == -0.01
    rows["w012"]["excess"] = 0.0  # median exactly 0: flagged
    assert C.scroll_verdict(rows, 500.0)["verdict"] == "FLAGGED"


def test_a_positive_median_is_not_flagged_even_when_it_rounds_to_zero():
    rows = _rows((0.00004, 100.0, 0.0), (0.00004, 200.0, 0.0), (-0.5, 900.0, 0.0))
    v = C.scroll_verdict(rows, 500.0)
    assert v["inner"]["excess_median"] == 0.0 and v["verdict"] == "NOT_FLAGGED"


def test_the_boundary_and_windings_without_area():
    rows = _rows((-0.1, 500.0, 0.0), (-0.1, None, 0.0), (0.05, 499.9, 0.0))
    v = C.scroll_verdict(
        rows, 500.0
    )  # 500 is not closer than 500; no area is no distance
    assert v["inner"]["windings"] == 1 and v["verdict"] == "NOT_FLAGGED"
    assert (
        C.scroll_verdict(_rows((-0.1, 600.0, 0.0), (-0.1, None, 0.0)), 500.0)["verdict"]
        == "NO_INNER_WINDINGS"
    )


def test_overall_verdict():
    assert C.overall(["FLAGGED", "FLAGGED"]) == "CHECK_FLAGS_BOTH"
    assert C.overall(["FLAGGED", "NOT_FLAGGED"]) == "CHECK_FLAGS_ONE"
    assert C.overall(["NO_INNER_WINDINGS", "FLAGGED"]) == "CHECK_FLAGS_ONE"
    assert C.overall(["NOT_FLAGGED", "NO_INNER_WINDINGS"]) == "CHECK_FLAGS_NEITHER"


def test_bins_are_described_from_either_axis():
    rows = _rows((0.1, 100.0, 1600.0), (0.2, 700.0, 1200.0), (0.3, 1600.0, None))
    own, hand = C.bins(rows, "r_own"), C.bins(rows, "r_hand")
    assert [
        own[k]["windings"] for k in ("0-500", "500-1000", "1000-1500", "1500-")
    ] == [1, 1, 0, 1]
    assert [
        hand[k]["windings"] for k in ("0-500", "500-1000", "1000-1500", "1500-")
    ] == [0, 0, 1, 1]


def _axis(path, x, y):
    path.write_text(
        json.dumps(
            {"control_points": [{"z": 0, "x": x, "y": y}, {"z": 100, "x": x, "y": y}]}
        )
    )


def _winding(folder, radius):
    import tifffile

    folder.mkdir(parents=True)
    t = np.linspace(0.0, 0.5, 30)
    zs = np.arange(4, dtype=np.float64)
    x = radius * np.cos(t)[None, :] * np.ones((4, 1))
    y = radius * np.sin(t)[None, :] * np.ones((4, 1))
    z = zs[:, None] * np.ones((1, 30))
    for c, a in zip("xyz", (x, y, z), strict=False):
        tifffile.imwrite(folder / f"{c}.tif", a.astype(np.float32))


def test_measure_run_reads_the_fit_s_own_axis_and_refuses_another(
    tmp_path, monkeypatch, capsys
):
    run = tmp_path / "pherc0813_band"
    arm = "full-axisvcgen"
    (run / "dataset").mkdir(parents=True)
    (run / f"work/fit_{arm}/dataset").mkdir(parents=True)
    _axis(run / "dataset/umbilicus.json", 0.0, 0.0)  # hand-placed: through the origin
    own = run / f"work/fit_{arm}/dataset/umbilicus.json"
    _axis(own, 300.0, 0.0)  # the estimate the fit used, 300 voxels off
    meshes = run / f"work/fit_{arm}/meshes"
    _winding(meshes / "w010", 320.0)
    _winding(meshes / "w011", 2000.0)
    (run / f"work/quality_{arm}.json").write_text(
        json.dumps(
            {
                "meshes": str(meshes),
                "windings": {"w010": {"excess": -0.03}, "w011": {"excess": 0.08}},
            }
        )
    )
    sha = hashlib.sha256(own.read_bytes()).hexdigest()
    # w012 was left unscored: it has no mesh, and it must not be read.
    quality = json.loads((run / f"work/quality_{arm}.json").read_text())
    quality["windings"]["w012"] = None
    (run / f"work/quality_{arm}.json").write_text(json.dumps(quality))
    loaded = []
    real_load = C.band_index.analysis.load_tifxyz

    def load(path):
        loaded.append(Path(path).name)
        return real_load(path)

    monkeypatch.setattr(C.band_index.analysis, "load_tifxyz", load)
    rows, skipped = C.measure_run(run, arm, sha)
    assert loaded == ["w010", "w011"]
    assert skipped == 1 and "w012" not in rows
    assert rows["w010"]["r_hand"] == pytest.approx(320.0, abs=1.0)
    assert rows["w010"]["r_own"] < 200.0  # the winding passes close to the estimate
    assert rows["w011"]["r_own"] > 1500.0
    assert C.scroll_verdict(rows, 500.0)["verdict"] == "FLAGGED"
    out = tmp_path / "check.json"
    monkeypatch.setattr(
        sys, "argv", ["axis_check", str(out), "--run", f"PHerc0813={run}={sha}"]
    )
    C.main()
    printed = json.loads(capsys.readouterr().out)
    assert printed["PHerc0813"]["skipped_unscored"] == 1
    scroll = json.loads(out.read_text())["scrolls"]["PHerc0813"]
    assert scroll["skipped_unscored"] == 1
    assert set(scroll["windings"]) == {"w010", "w011"}
    with pytest.raises(SystemExit, match="registered"):
        C.measure_run(run, arm, "0" * 64)


def _own_axis_only(tmp_path):
    """A fit whose own axis is registered, with no hand axis and no meshes."""
    run = tmp_path / "pherc0813_band"
    arm = "full-axisvcgen"
    (run / f"work/fit_{arm}/dataset").mkdir(parents=True)
    own = run / f"work/fit_{arm}/dataset/umbilicus.json"
    _axis(own, 300.0, 0.0)
    return run, arm, hashlib.sha256(own.read_bytes()).hexdigest()


@pytest.mark.parametrize("windings", [{}, {"w010": None, "w011": None}])
def test_no_scored_winding_stops_before_any_companion_read(
    tmp_path, monkeypatch, windings
):
    run, arm, sha = _own_axis_only(tmp_path)
    (run / f"work/quality_{arm}.json").write_text(json.dumps({"windings": windings}))
    with pytest.raises(SystemExit, match="scored no windings"):
        C.measure_run(run, arm, sha)
    out = tmp_path / "check.json"
    monkeypatch.setattr(
        sys, "argv", ["axis_check", str(out), "--run", f"PHerc0813={run}={sha}"]
    )
    with pytest.raises(SystemExit, match="scored no windings"):
        C.main()
    assert not out.exists()


@pytest.mark.parametrize("windings", [None, "missing"])
def test_a_missing_winding_table_stops_before_any_companion_read(tmp_path, windings):
    run, arm, sha = _own_axis_only(tmp_path)
    quality = {} if windings == "missing" else {"windings": None}
    (run / f"work/quality_{arm}.json").write_text(json.dumps(quality))
    with pytest.raises(SystemExit, match="no windings table"):
        C.measure_run(run, arm, sha)
