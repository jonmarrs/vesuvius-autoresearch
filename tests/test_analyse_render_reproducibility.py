"""Tests for the render-reproducibility band.

The band decides whether the noise floor is the render. NaN comparisons are
all False, so an unvalidated NaN ink count fell through both thresholds into
RENDER REPRODUCIBLE -- the failure that looks most like success. Corrupt
metrics must refuse by name instead of earning a band.
"""

import json
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import analyse_render_reproducibility as mod  # noqa: E402


def _metrics(tmp_path, name, ink, strip=1_000_000):
    p = tmp_path / name
    p.write_text(
        json.dumps(
            {
                "summary": {
                    "total_fg_pixels": ink,
                    "total_pixels": strip,
                    "overall_fg_fraction": ink / strip,
                }
            }
        )
    )
    return str(p)


def _run(tmp_path, capsys, a, b):
    sys.argv = ["x", "--a", a, "--b", b]
    mod.main()
    return capsys.readouterr().out


@pytest.mark.parametrize(
    "ink_b,expected",
    [
        (100_000, "RENDER REPRODUCIBLE"),
        (101_000, "RENDER REPRODUCIBLE"),
        (102_000, "RENDER MATERIAL"),
        (101_420, "RENDER REPRODUCIBLE"),  # exactly +1.420%
        (101_421, "RENDER MATERIAL"),
        (103_000, "RENDER DOMINATES"),  # exactly +3.000%
        (102_999, "RENDER MATERIAL"),
        (104_000, "RENDER DOMINATES"),
        (96_000, "RENDER DOMINATES"),
    ],
)
def test_the_band_is_applied_mechanically(tmp_path, capsys, ink_b, expected):
    a = _metrics(tmp_path, "a.json", 100_000)
    b = _metrics(tmp_path, "b.json", ink_b)
    assert expected in _run(tmp_path, capsys, a, b)


_VALID = (
    '{"total_fg_pixels": 100000, "total_pixels": 1000000, '
    '"overall_fg_fraction": 0.1}'
)


@pytest.mark.parametrize(
    "summary_text",
    [
        _VALID.replace("100000", "NaN", 1),
        _VALID.replace("100000", "Infinity", 1),
        _VALID.replace("100000", "true", 1),
        _VALID.replace("100000", "-5", 1),
        _VALID.replace("100000", "0", 1),
        _VALID.replace("100000", "1000001", 1),
        _VALID.replace("1000000", "0"),
        _VALID.replace("1000000", "-1"),
        _VALID.replace("0.1", "10"),
        _VALID.replace("0.1", "0"),
        _VALID.replace("0.1", "NaN"),
        _VALID.replace("0.1", "1" + "0" * 400),
        '{"total_fg_pixels": 100000}',
        "null",
    ],
)
@pytest.mark.parametrize("corrupt", ["a", "b"])
def test_corrupt_metrics_are_refused_not_banded(
    tmp_path, capsys, summary_text, corrupt
):
    paths = {}
    for name in ("a", "b"):
        p = tmp_path / f"{name}.json"
        p.write_text(
            '{"summary": ' + (summary_text if name == corrupt else _VALID) + "}"
        )
        paths[name] = str(p)
    sys.argv = ["x", "--a", paths["a"], "--b", paths["b"]]
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert f"run {corrupt.upper()}" in str(e.value)
    assert "refused" in str(e.value)
    assert "BAND" not in capsys.readouterr().out
