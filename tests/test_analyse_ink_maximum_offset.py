"""The offset sweep's rule, tested before any arm was built.

The branch that matters is the one where MY MODEL is refuted, not the
hypothesis: the quadratic was assumed from two points, and if the sweep does
not support it no vertex may be claimed. A per-voxel ratio has failed to
extrapolate three times in this project.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analyse_ink_maximum_offset.py"
sys.path.insert(0, str(REPO / "scripts"))
from analyse_ink_maximum_offset import ARMS, MARGIN, F  # noqa: E402

SHA, IMG = "be09a8503", "sha256:cafe"


def _write(root: Path, arm: str, val: float, sha: str = SHA, img: str = IMG) -> None:
    d = root / arm / "ink_metric"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(json.dumps({"summary": {"total_fg_pixels": val}}))
    (root / arm / "VILLA_SHA").write_text(sha + "\n")
    (root / arm / "RENDER_IMAGE").write_text(f"image_id={img}\n")


def _sweep(root: Path, f, **kw) -> Path:
    for x, arm in ARMS.items():
        _write(root, arm, f(x), **kw)
    return root


def run(root: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--spiral-out", str(root), *args],
        capture_output=True,
        text=True,
    )


def test_partial_sweep_is_refused_before_provenance(tmp_path):
    """A missing arm must give the registered refusal, not a FileNotFoundError."""
    for x, arm in list(ARMS.items())[:-1]:
        _write(tmp_path, arm, 1e6)
    r = run(tmp_path)
    assert r.returncode != 0
    assert "refused" in (r.stdout + r.stderr)
    assert "FileNotFoundError" not in r.stderr


def test_mixed_instrument_voids_the_sweep(tmp_path):
    _sweep(tmp_path, lambda x: 1e6)
    (tmp_path / ARMS[2.0] / "VILLA_SHA").write_text("otherSHA\n")
    r = run(tmp_path)
    assert r.returncode == 1 and "VOID" in r.stdout


def test_a_vertex_at_the_predicted_offset_is_reported(tmp_path):
    """Peak at +1.4 with 1.4% gain -- the registered prediction."""
    z = 1_698_914
    peak_gain = 0.0136
    k = peak_gain / (1.42**2)
    r = run(_sweep(tmp_path, lambda x: z * (1 + peak_gain - k * (x - 1.42) ** 2)))
    assert "VERDICT: LEVER EXISTS" in r.stdout, r.stdout
    assert "in band" in r.stdout, r.stdout


def test_a_vertex_at_zero_is_no_free_lever(tmp_path):
    z = 1_698_914
    r = run(_sweep(tmp_path, lambda x: z * (1 - 0.012 * x * x)))
    assert "NO FREE LEVER" in r.stdout


def test_a_badly_fitting_sweep_claims_no_vertex(tmp_path):
    """THE model-refutation branch: a sawtooth is not a parabola. No vertex is
    claimed -- but the lever verdict is read off the OBSERVED arms (amendment
    2026-09-22), and here +1 vx really does out-score 0 vx by ~35%."""
    z = 1_698_914
    r = run(_sweep(tmp_path, lambda x: z * (1 + 0.3 * ((int(x) % 2) - 0.5))))
    assert "NO VERTEX CLAIMED" in r.stdout, r.stdout
    assert "LEVER EXISTS" in r.stdout, r.stdout


def _asymmetric_peak_at_zero(x: float) -> float:
    """The MEASURED -4/0/+4 arms, joined by a curve whose maximum is EXACTLY 0 vx:
    quadratic on each side, steeper inward (the observed 4.41x asymmetry)."""
    y0, yin, yout = 1_698_914, 1_363_076, 1_622_775
    a = (y0 - yin) / 16 if x < 0 else (y0 - yout) / 16
    return y0 - a * x * x


def test_asymmetry_alone_is_not_a_lever(tmp_path):
    """The case the registered parabola rule got WRONG: every displaced arm scores
    below 0 vx, yet a symmetric quadratic through an asymmetric curve puts its
    vertex at +1.13 vx with a +0.51% 'gain' -- inside the predicted band. The
    original rule returned LEVER EXISTS, PREDICTION MET here."""
    r = run(_sweep(tmp_path, _asymmetric_peak_at_zero))
    assert "NO FREE LEVER" in r.stdout, r.stdout
    assert "LEVER EXISTS" not in r.stdout, r.stdout


def test_a_displaced_arm_just_below_the_margin_is_no_lever(tmp_path):
    z = 1_698_914
    bump = 0.9 * MARGIN * F
    r = run(
        _sweep(
            tmp_path, lambda x: z * (1 + bump) if x == 1.0 else z * (1 - 0.01 * x * x)
        )
    )
    assert "NO FREE LEVER" in r.stdout, r.stdout


def test_a_displaced_arm_just_above_the_margin_is_a_lever(tmp_path):
    z = 1_698_914
    bump = 1.5 * MARGIN * F
    r = run(
        _sweep(
            tmp_path, lambda x: z * (1 + bump) if x == 1.0 else z * (1 - 0.01 * x * x)
        )
    )
    assert "LEVER EXISTS" in r.stdout, r.stdout


def test_floor_is_the_recorded_measurement():
    """F was once typed as 0.000141 -- ten times the measured 24 px / 1,698,831."""
    rec = json.loads((REPO / "reports" / "flat_displacement_floor.json").read_text())[
        "F"
    ]
    assert abs(F - rec) / rec < 1e-3, (F, rec)


def test_an_upward_parabola_claims_no_vertex(tmp_path):
    """A minimum is not a maximum; the script must not report its vertex as a peak."""
    z = 1_698_914
    r = run(_sweep(tmp_path, lambda x: z * (1 + 0.01 * x * x)))
    assert "NO VERTEX CLAIMED" in r.stdout


def test_constants_match_the_registration():
    src = SCRIPT.read_text()
    assert "PRED_LO, PRED_HI = 0.4, 2.4" in src
    assert "R2_MIN = 0.8" in src


@pytest.mark.parametrize(
    "record", ["image_id=unknown", "image_id=", f"image_id={IMG} image_id=other"]
)
def test_unknown_or_conflicting_images_void_the_sweep(tmp_path, record):
    _sweep(tmp_path, _asymmetric_peak_at_zero)
    for arm in ARMS.values():
        (tmp_path / arm / "RENDER_IMAGE").write_text(record + "\n")
    out = tmp_path / "report.json"
    out.write_text("prior report")
    result = run(tmp_path, "--json", str(out))
    assert result.returncode == 1 and "VOID" in result.stdout
    assert "RENDER_IMAGE" in result.stdout and "flat_study_in" in result.stdout
    assert "best displaced arm" not in result.stdout
    assert out.read_text() == "prior report"


@pytest.mark.parametrize("filename", ["VILLA_SHA", "RENDER_IMAGE"])
def test_one_missing_record_voids_the_sweep(tmp_path, filename):
    _sweep(tmp_path, _asymmetric_peak_at_zero)
    (tmp_path / "offset_p3" / filename).unlink()
    result = run(tmp_path)
    assert result.returncode == 1 and "VOID" in result.stdout
    assert "offset_p3" in result.stdout and filename in result.stdout
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("score", [1_000_000, 0.1])
def test_constant_sweep_keeps_observed_gain_without_claiming_a_peak(tmp_path, score):
    # The mean of seven identical floats (e.g. 0.1) can differ from the input.
    _sweep(tmp_path, lambda x: score)
    out = tmp_path / "report.json"
    r = run(tmp_path, "--json", str(out))
    assert r.returncode == 0, r.stderr
    assert "R^2 undefined" in r.stdout and "NO VERTEX CLAIMED" in r.stdout
    assert "prediction 1" not in r.stdout and "prediction 2" in r.stdout
    report = json.loads(out.read_text())
    assert report["verdict"] == "NO FREE LEVER"
    assert report["observed_gain"] == 0
    assert report["offsets"] == {str(x): score for x in ARMS}
    assert report["r2"] is None and report["best_displaced_offset"] is None
    assert "x0" not in report and "model_gain" not in report


def test_one_pixel_change_is_not_a_constant_sweep(tmp_path):
    _sweep(tmp_path, lambda x: 1_000_000 + (x == 1.0))
    out = tmp_path / "report.json"
    r = run(tmp_path, "--json", str(out))
    assert r.returncode == 0, r.stderr
    report = json.loads(out.read_text())
    assert report["r2"] is not None and report["best_displaced_offset"] == 1.0
    assert report["observed_gain"] == pytest.approx(1e-6)
    assert "NO FREE LEVER" in r.stdout and "rescoring noise" in r.stdout
    assert "cannot move the objective" not in r.stdout


@pytest.mark.parametrize(
    "offset,score", [(0, 0), (1, -1), (2, float("nan")), (3, float("inf")), (-2, True)]
)
def test_invalid_sweep_cannot_replace_a_report(tmp_path, offset, score):
    _sweep(tmp_path, lambda x: score if x == offset else 1_000_000)
    out = tmp_path / "report.json"
    out.write_text("previous report")
    r = run(tmp_path, "--json", str(out))
    assert r.returncode != 0 and ARMS[offset] in r.stderr
    assert "Traceback" not in r.stderr and "VERDICT:" not in r.stdout
    assert out.read_text() == "previous report"
