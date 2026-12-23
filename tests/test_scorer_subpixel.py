"""Half-pixel IMAGE re-sample: builder and rule, tested before the arm existed.

A corrupt sd is refused, never verdicted: NaN comparisons are all False, so a
NaN sd fell through to BOTH with exit 0; +inf/True read as SCORER AMPLIFIES
and a negative sd as RENDER-SIDE. A NaN/zero ink count likewise printed a
NaN ratio (or crashed) beside a verdict.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyse_scorer_subpixel as mod  # noqa: E402
from analyse_scorer_subpixel import HI, LO, pixel_stats, verdict  # noqa: E402
from build_subpixel_image_arm import half_pixel_shift_x  # noqa: E402


def test_a_constant_image_is_unchanged():
    s = np.full((7, 50), 123, np.uint8)
    out = half_pixel_shift_x(s)
    assert out.dtype == np.uint8 and out.shape == s.shape
    assert (out == 123).all()


def test_a_ramp_moves_by_exactly_half_a_pixel():
    s = np.tile((2 * np.arange(100)).astype(np.uint8), (3, 1))  # 0, 2, 4, ...
    out = half_pixel_shift_x(s)
    assert (out[:, :-1] == s[:, :-1] + 1).all()  # value at k + 0.5
    assert (out[:, -1] == s[:, -1]).all()  # last column has no right neighbour: kept


def test_verdict_bands():
    assert (LO, HI) == (0.02, 0.06)
    assert verdict(0.08)[0] == "SCORER AMPLIFIES"
    assert verdict(0.06)[0] == "SCORER AMPLIFIES"
    assert verdict(0.04)[0] == "BOTH"
    assert verdict(0.02)[0] == "RENDER-SIDE"
    assert verdict(0.01)[0] == "RENDER-SIDE"
    assert verdict(0)[0] == "RENDER-SIDE"


@pytest.mark.parametrize(
    "bad", [math.nan, math.inf, -math.inf, -0.01, True, "0.08", None]
)
def test_corrupt_sd_refused(bad):
    with pytest.raises(ValueError, match="sd"):
        verdict(bad)


def test_pixel_stats_undefined_is_none_not_nan():
    empty = pixel_stats(np.zeros((2, 2), np.uint8), np.zeros((2, 2), np.uint8))
    assert empty == {"mean_abs_diff": None, "p90_abs_diff": None, "r": None}
    const = pixel_stats(np.full((2, 2), 100, np.uint8), np.full((2, 2), 110, np.uint8))
    assert const["mean_abs_diff"] == 10.0 and const["r"] is None
    with pytest.raises(ValueError, match="shapes differ"):
        pixel_stats(np.zeros((2, 2), np.uint8), np.zeros((2, 3), np.uint8))
    with pytest.raises(ValueError, match="non-finite"):
        pixel_stats(np.array([[math.nan]]), np.array([[1.0]]))


def _study(tmp_path, bad_name=None, bad_value=None):
    for name in (mod.ZERO, mod.ARM):
        d = tmp_path / name / "ink_metric"
        d.mkdir(parents=True)
        value = bad_value if name == bad_name else 1000
        raw = value if value in ("NaN", "Infinity") else json.dumps(value)
        (d / "metrics.json").write_text('{"summary": {"total_fg_pixels": ' + raw + "}}")
    return tmp_path


@pytest.mark.parametrize("bad", ["NaN", "Infinity", 0, -5, True, 1.5, "1000", None])
def test_main_refuses_corrupt_count(tmp_path, monkeypatch, capsys, bad):
    _study(tmp_path, bad_name=mod.ARM, bad_value=bad)
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 1
    assert "VERDICT: VOID" in capsys.readouterr().out


def test_main_refuses_nan_sd(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    monkeypatch.setattr(mod, "fg_columns", lambda p: np.ones(4096))
    monkeypatch.setattr(mod, "aligned_block_sd", lambda *a: math.nan)
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 1
    assert "VERDICT: VOID" in capsys.readouterr().out


def test_main_missing_reference_refused(tmp_path, monkeypatch):
    _study(tmp_path)
    (tmp_path / mod.ZERO / "ink_metric" / "metrics.json").unlink()
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit, match="not scored"):
        mod.main()


def test_main_valid_study_still_verdicts(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    monkeypatch.setattr(mod, "fg_columns", lambda p: np.ones(4096))
    monkeypatch.setattr(mod, "aligned_block_sd", lambda *a: 0.04)
    strip = np.tile(np.arange(100, dtype=np.uint8), (4, 1))
    monkeypatch.setattr(mod, "load_strip", lambda p: strip)
    monkeypatch.setattr(mod, "parse_trim", lambda p: (0, 0))

    class _Image:
        MAX_IMAGE_PIXELS = None

        @staticmethod
        def open(path):
            return strip

    monkeypatch.setitem(sys.modules, "PIL", type(sys)("PIL"))
    sys.modules["PIL"].Image = _Image
    out = tmp_path / "out.json"
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(out)]
    )
    assert mod.main() == 0
    assert "VERDICT" in capsys.readouterr().out
    data = json.loads(out.read_text())
    assert data["verdict"] == "BOTH" and data["ink_ratio"] == 1.0


def test_main_degenerate_columns_void_not_crash(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    monkeypatch.setattr(mod, "fg_columns", lambda p: np.zeros(4096))
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 1
    assert "VERDICT: VOID" in capsys.readouterr().out


def test_main_missing_descriptive_strips_still_verdicts(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    monkeypatch.setattr(mod, "fg_columns", lambda p: np.ones(4096))
    monkeypatch.setattr(mod, "aligned_block_sd", lambda *a: 0.04)
    out = tmp_path / "out.json"
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(out)]
    )
    assert mod.main() == 0
    assert "VERDICT" in capsys.readouterr().out
    data = json.loads(out.read_text())
    assert data["verdict"] == "BOTH"
    assert data["pixels_image"]["r"] is None
    assert data["pixels_rendered"]["r"] is None


def test_main_duplicate_key_refused(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    p = tmp_path / mod.ARM / "ink_metric" / "metrics.json"
    p.write_text('{"summary": {"total_fg_pixels": 1000, "total_fg_pixels": 2000}}')
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 1
    assert "VERDICT: VOID" in capsys.readouterr().out
