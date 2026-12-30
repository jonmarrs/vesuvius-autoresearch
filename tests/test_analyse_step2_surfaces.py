"""Step-2 across-surfaces summary: tested before any step-2 arm rendered."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyse_step2_surfaces as step2  # noqa: E402
from analyse_step2_surfaces import PAIRS, effects  # noqa: E402


def _ink(mult):
    ink = {}
    for s, (a, b) in PAIRS.items():
        ink[a] = 3_000_000
        ink[b] = round(3_000_000 * mult[s])
    return ink


def test_partial_sample_is_refused():
    ink = _ink({s: 1.05 for s in PAIRS})
    del ink["step2_s6"]
    with pytest.raises(ValueError, match="partial"):
        effects(ink)


def test_effects_are_ratios_and_summarised():
    r = effects(_ink({"up1": 1.0532, "s4": 1.03, "s5": 1.08, "s6": 1.05}))
    assert r["per_surface"]["up1"] == pytest.approx(0.0532)
    assert r["min"] == pytest.approx(0.03) and r["max"] == pytest.approx(0.08)
    assert r["all_positive"] and r["all_clear_floor"]


def test_a_null_surface_is_reported_not_hidden():
    r = effects(_ink({"up1": 1.05, "s4": 1.0, "s5": 1.04, "s6": 1.06}))
    assert not r["all_positive"] and not r["all_clear_floor"]


ARMS = [name for pair in PAIRS.values() for name in pair]
DEFAULT_ARMS = [default for default, _step2 in PAIRS.values()]


@pytest.mark.parametrize("arm", ARMS)
@pytest.mark.parametrize(
    "bad",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        -1,
        True,
        "3000000",
        3_150_000.5,
        3_000_000.0,
    ],
)
def test_a_corrupt_count_is_refused(arm, bad):
    ink = _ink({s: 1.05 for s in PAIRS})
    ink[arm] = bad
    with pytest.raises(ValueError, match=f"{arm} ink count"):
        effects(ink)


@pytest.mark.parametrize("arm", DEFAULT_ARMS)
def test_a_zero_default_count_is_refused(arm):
    ink = _ink({s: 1.05 for s in PAIRS})
    ink[arm] = 0
    with pytest.raises(ValueError, match="zero"):
        effects(ink)


def test_a_zero_step2_count_is_a_real_drop():
    ink = _ink({s: 1.05 for s in PAIRS})
    ink["step2_s4"] = 0
    r = effects(ink)
    assert r["per_surface"]["s4"] == pytest.approx(-1.0)
    assert not r["all_positive"]


def test_an_overflowing_ratio_is_refused():
    ink = _ink({s: 1.05 for s in PAIRS})
    ink["detfit_s4"] = 1
    ink["step2_s4"] = 10**400
    with pytest.raises(ValueError, match="s4 effect is not finite"):
        effects(ink)


def _write_arm(root: Path, name: str, payload):
    path = root / name / "ink_metric" / "metrics.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, str):
        path.write_text(payload)
    else:
        path.write_text(json.dumps(payload))


def _spiral(tmp_path: Path) -> Path:
    spiral = tmp_path / "spiral_out"
    for _surface, (default, step2_arm) in PAIRS.items():
        _write_arm(spiral, default, {"summary": {"total_fg_pixels": 3_000_000}})
        _write_arm(spiral, step2_arm, {"summary": {"total_fg_pixels": 3_150_000}})
    return spiral


def _run(spiral: Path, out: Path, monkeypatch):
    monkeypatch.setattr(step2, "SPIRAL_OUT", spiral)
    monkeypatch.setattr(sys, "argv", ["analyse_step2_surfaces.py", "--out", str(out)])
    return step2.main()


def test_cli_refuses_nan_json_and_keeps_the_prior_report(tmp_path, monkeypatch):
    spiral = _spiral(tmp_path)
    _write_arm(spiral, "step2_s4", '{"summary": {"total_fg_pixels": NaN}}')
    out = tmp_path / "report.json"
    out.write_text("prior report")
    with pytest.raises(ValueError, match="non-finite JSON number"):
        _run(spiral, out, monkeypatch)
    assert out.read_text() == "prior report"


@pytest.mark.parametrize("arm", ["detfit_s4", "step2_s4"])
@pytest.mark.parametrize(
    "payload, match",
    [
        ('{"summary": {"total_fg_pixels": 3150000.5}}', "non-negative integer"),
        ('{"summary": {"total_fg_pixels": true}}', "non-negative integer"),
        ('{"summary": {"total_fg_pixels": "3150000"}}', "non-negative integer"),
        ('{"summary": {"total_fg_pixels": null}}', "non-negative integer"),
        (
            '{"summary": {"total_pixels": 100, "total_fg_pixels": 4000000}}',
            "integer between 0 and total_pixels",
        ),
        (
            json.dumps(
                {
                    "summary": {"total_pixels": 100, "total_fg_pixels": 40},
                    "strips": [{"total_pixels": 100, "fg_pixels": 10}],
                }
            ),
            "do not match scored strips",
        ),
    ],
)
def test_cli_refuses_a_corrupt_metrics_file_and_keeps_the_prior_report(
    tmp_path, monkeypatch, arm, payload, match
):
    spiral = _spiral(tmp_path)
    _write_arm(spiral, arm, payload)
    out = tmp_path / "report.json"
    out.write_text("prior report")
    with pytest.raises(ValueError, match=match):
        _run(spiral, out, monkeypatch)
    assert out.read_text() == "prior report"


def test_cli_refuses_an_overflowing_step2_count_and_keeps_the_prior_report(
    tmp_path, monkeypatch
):
    spiral = _spiral(tmp_path)
    _write_arm(
        spiral,
        "step2_s4",
        '{"summary": {"total_fg_pixels": ' + "1" + "0" * 400 + "}}",
    )
    out = tmp_path / "report.json"
    out.write_text("prior report")
    with pytest.raises(ValueError, match="s4 effect is not finite"):
        _run(spiral, out, monkeypatch)
    assert out.read_text() == "prior report"


def test_cli_writes_finite_effects(tmp_path, monkeypatch):
    spiral = _spiral(tmp_path)
    out = tmp_path / "report.json"
    assert _run(spiral, out, monkeypatch) == 0
    report = json.loads(out.read_text())
    assert report["all_positive"] and report["all_clear_floor"]
    assert report["per_surface"]["s4"] == pytest.approx(0.05)
    assert set(report["ink"]) == set(ARMS)
    for name in ARMS:
        expected = 3_000_000 if name in DEFAULT_ARMS else 3_150_000
        assert report["ink"][name] == expected
        assert type(report["ink"][name]) is int


@pytest.mark.parametrize(
    "arm, payload, match",
    [
        ("detfit_s4", '{"summary": {"total_fg_pixels": -1}}', "non-negative integer"),
        ("detfit_up1", '{"summary": {"total_fg_pixels": 0}}', "zero"),
    ],
)
def test_cli_refuses_a_bad_default_count_and_keeps_the_prior_report(
    tmp_path, monkeypatch, arm, payload, match
):
    spiral = _spiral(tmp_path)
    _write_arm(spiral, arm, payload)
    out = tmp_path / "report.json"
    out.write_text("prior report")
    with pytest.raises(ValueError, match=match):
        _run(spiral, out, monkeypatch)
    assert out.read_text() == "prior report"


def test_cli_accepts_counts_that_match_total_pixels_and_strips(tmp_path, monkeypatch):
    spiral = _spiral(tmp_path)
    for _surface, (default, step2_arm) in PAIRS.items():
        for name, foreground in ((default, 3_000_000), (step2_arm, 3_150_000)):
            _write_arm(
                spiral,
                name,
                {
                    "summary": {
                        "total_pixels": 4_000_000,
                        "total_fg_pixels": foreground,
                    },
                    "strips": [{"total_pixels": 4_000_000, "fg_pixels": foreground}],
                },
            )
    out = tmp_path / "report.json"
    assert _run(spiral, out, monkeypatch) == 0
    assert json.loads(out.read_text())["ink"]["detfit_s4"] == 3_000_000


def test_cli_refuses_a_partial_sample_and_keeps_the_prior_report(tmp_path, monkeypatch):
    spiral = _spiral(tmp_path)
    (spiral / "step2_s4" / "ink_metric" / "metrics.json").unlink()
    out = tmp_path / "report.json"
    out.write_text("prior report")
    with pytest.raises(
        ValueError, match=r"partial sample refused: missing \['step2_s4'\]"
    ):
        _run(spiral, out, monkeypatch)
    assert out.read_text() == "prior report"


def test_direct_cli_launch_adds_the_repo_root_to_sys_path(tmp_path):
    """Launch the script itself. Pytest already has the repo root on sys.path."""
    script = (
        Path(__file__).resolve().parents[1] / "scripts" / "analyse_step2_surfaces.py"
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    helped = subprocess.run(
        [sys.executable, str(script), "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert helped.returncode == 0, helped.stderr
    assert "usage:" in helped.stdout
    assert "ModuleNotFoundError" not in helped.stderr


def test_cli_launch_through_a_symlink_still_finds_the_repo_root(tmp_path):
    """`.resolve()` must follow a symlink back to the script's real directory."""
    script = (
        Path(__file__).resolve().parents[1] / "scripts" / "analyse_step2_surfaces.py"
    )
    link = tmp_path / "analyse_step2_surfaces.py"
    link.symlink_to(script)
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    helped = subprocess.run(
        [sys.executable, str(link), "--help"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert helped.returncode == 0, helped.stderr
    assert "usage:" in helped.stdout
    assert "ModuleNotFoundError" not in helped.stderr
