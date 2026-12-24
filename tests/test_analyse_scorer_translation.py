"""Scorer-translation bands: a corrupt spread/count is refused, never verdicted.

NaN comparisons are all False, so a NaN spread fell through LAYOUT-SENSITIVE
and SENSITIVE, SMALL to INSENSITIVE with exit 0; +inf and True read as
LAYOUT-SENSITIVE. A NaN total_fg_pixels in an arm's metrics likewise made
the spread NaN and produced INSENSITIVE.
"""

import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyse_scorer_translation as mod  # noqa: E402


@pytest.mark.parametrize(
    "spread,floor,name",
    [
        (0.01, 0.001, "LAYOUT-SENSITIVE"),
        (0.02, 0.001, "LAYOUT-SENSITIVE"),
        (0.003, 0.001, "SENSITIVE, SMALL"),
        (0.0029, 0.001, "INSENSITIVE"),
        (0.0, 0.0, "SENSITIVE, SMALL"),  # registered >= MARGIN*floor, unchanged
    ],
)
def test_registered_bands_unchanged(spread, floor, name):
    assert mod.verdict(spread, floor)[0] == name


@pytest.mark.parametrize(
    "spread,floor",
    [
        (math.nan, 0.001),
        (math.inf, 0.001),
        (-math.inf, 0.001),
        (-0.001, 0.001),
        (True, 0.001),
        ("0.02", 0.001),
        (None, 0.001),
        (0.005, math.nan),
        (0.005, math.inf),
        (0.005, -0.001),
        (0.005, True),
    ],
)
def test_corrupt_spread_or_floor_refused(spread, floor):
    with pytest.raises(ValueError, match="spread|floor"):
        mod.verdict(spread, floor)


def _study(tmp_path, bad_arm=None, bad_value=None):
    for name in list(mod.ARMS) + [mod.SRC]:
        d = tmp_path / name / "ink_metric"
        d.mkdir(parents=True)
        value = bad_value if name == bad_arm else 1_698_831
        raw = value if value in ("NaN", "Infinity") else json.dumps(value)
        (d / "metrics.json").write_text('{"summary": {"total_fg_pixels": ' + raw + "}}")
    return tmp_path


@pytest.mark.parametrize("bad", ["NaN", "Infinity", 0, -5, True, 1.5, "1698831", None])
def test_main_refuses_corrupt_count(tmp_path, monkeypatch, capsys, bad):
    _study(tmp_path, bad_arm="stx_x8", bad_value=bad)
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 1
    assert "VERDICT: VOID" in capsys.readouterr().out


def test_main_valid_study_still_verdicts(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    monkeypatch.setattr(mod, "block_sd", lambda *a: 0.1)
    out = tmp_path / "out.json"
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(out)]
    )
    assert mod.main() == 0
    assert "VERDICT: INSENSITIVE" in capsys.readouterr().out
    assert json.loads(out.read_text())["spread"] == 0.0


def test_main_huge_counts_do_not_overflow(tmp_path, monkeypatch, capsys):
    _study(tmp_path, bad_arm="stx_x8", bad_value=10**400)
    monkeypatch.setattr(mod, "block_sd", lambda *a: 0.1)
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 0
    assert "VERDICT: LAYOUT-SENSITIVE" in capsys.readouterr().out


def test_exact_boundary_not_flipped_by_float(tmp_path, monkeypatch, capsys):
    # Exact spread 10d/(1000d+1) < 1% but float(spread) == 0.01.
    d = 10**30 + 1
    a = (999 * d + 1) // 10
    for name in list(mod.ARMS) + [mod.SRC]:
        p = tmp_path / name / "ink_metric"
        p.mkdir(parents=True)
        value = a + d if name == "stx_x8" else a
        (p / "metrics.json").write_text(
            json.dumps({"summary": {"total_fg_pixels": value}})
        )
    monkeypatch.setattr(mod, "block_sd", lambda *args: 0.1)
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 0
    assert "VERDICT: SENSITIVE, SMALL" in capsys.readouterr().out


def test_main_missing_source_refused(tmp_path, monkeypatch):
    _study(tmp_path)
    (tmp_path / mod.SRC / "ink_metric" / "metrics.json").unlink()
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit, match="not scored"):
        mod.main()


def test_main_duplicate_key_refused(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    p = tmp_path / "stx_x8" / "ink_metric" / "metrics.json"
    p.write_text(
        '{"summary": {"total_fg_pixels": 1698831, "total_fg_pixels": 3000000}}'
    )
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    assert mod.main() == 1
    assert "VERDICT: VOID" in capsys.readouterr().out
