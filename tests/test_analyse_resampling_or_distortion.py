"""The resampling-or-distortion rule, tested before either arm was rendered."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyse_resampling_or_distortion as mod  # noqa: E402
from analyse_resampling_or_distortion import HI, LO, REF, verdict  # noqa: E402


def test_bands_are_fractions_of_the_relayout_reference():
    assert REF == 0.135
    assert (LO, HI) == (0.02, 0.07)


def test_verdict_bands():
    assert verdict(0.10)[0] == "RE-SAMPLING SUFFICES"
    assert verdict(0.07)[0] == "RE-SAMPLING SUFFICES"
    assert verdict(0.05)[0] == "BOTH CONTRIBUTE"
    assert verdict(0.02)[0] == "DISTORTION REQUIRED"
    assert verdict(0.0002)[0] == "DISTORTION REQUIRED"
    assert verdict(0)[0] == "DISTORTION REQUIRED"
    assert verdict(np.int64(0))[0] == "DISTORTION REQUIRED"
    assert verdict(np.float32(0.05))[0] == "BOTH CONTRIBUTE"


@pytest.mark.parametrize(
    "bad", [float("nan"), float("inf"), float("-inf"), -0.01, True, "0.08", None]
)
def test_a_corrupt_sd_is_not_verdicted(bad):
    """NaN fails both band comparisons and used to fall through to BOTH
    CONTRIBUTE. +inf used to read as RE-SAMPLING SUFFICES, and a negative
    sd as DISTORTION REQUIRED."""
    with pytest.raises(ValueError, match="sd"):
        verdict(bad)


def test_a_nan_ink_column_makes_the_aligned_sd_undefined():
    ref = np.ones(5000)
    arm = np.ones(5000)
    arm[100] = np.nan
    sd = mod.aligned_block_sd(ref, arm, 0, block=2048)
    assert not np.isfinite(sd)
    with pytest.raises(ValueError, match="sd"):
        verdict(sd)


def _study(tmp_path):
    for name in (mod.ZERO, mod.PRIMARY, mod.SECONDARY):
        work = tmp_path / name
        preds = work / "ink_metric" / "predictions"
        preds.mkdir(parents=True)
        (work / "VILLA_SHA").write_text("abc\n")
        Image.new("L", (8, 8), 255).save(preds / "strip_mask.0.png")
        if name != mod.ZERO:
            (work / "ink_metric" / "metrics.json").write_text("{}")
            (tmp_path / f"{name}.render.log").write_text("no trim\n")


def _stub_compare(monkeypatch):
    monkeypatch.setattr(
        mod,
        "compare",
        lambda *a, **k: {
            "covered_ratio": 1.0,
            "fg_ratio": 1.0,
            "density_ratio": 1.0,
            "block": {mod.BLOCK: {"sd": 0.09, "lag1": 0.0}},
        },
    )


def test_main_still_verdicts_a_finite_primary_sd(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    _stub_compare(monkeypatch)
    monkeypatch.setattr(mod, "fg_columns", lambda *a, **k: np.ones(4096))
    monkeypatch.setattr(mod, "aligned_block_sd", lambda *a, **k: 0.0882)
    report = tmp_path / "verdict.json"
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    assert json.loads(report.read_text())["verdict"] == "RE-SAMPLING SUFFICES"
    assert "RE-SAMPLING SUFFICES" in capsys.readouterr().out


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.01])
def test_main_refuses_a_corrupt_sd_and_keeps_the_prior_report(
    tmp_path, monkeypatch, capsys, bad
):
    _study(tmp_path)
    _stub_compare(monkeypatch)
    monkeypatch.setattr(mod, "fg_columns", lambda *a, **k: np.ones(4096))
    monkeypatch.setattr(mod, "aligned_block_sd", lambda *a, **k: bad)
    report = tmp_path / "verdict.json"
    report.write_text("prior\n")
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 1
    output = capsys.readouterr().out
    assert "VERDICT: VOID" in output
    assert "rs_t005 sd" in output
    assert "(rs_t005:" in output
    assert "BOTH CONTRIBUTE" not in output
    assert "RE-SAMPLING SUFFICES" not in output
    assert "DISTORTION REQUIRED" not in output
    assert report.read_text() == "prior\n"


def test_main_lets_an_unexpected_sd_error_propagate(tmp_path, monkeypatch):
    _study(tmp_path)
    _stub_compare(monkeypatch)
    monkeypatch.setattr(mod, "fg_columns", lambda *a, **k: np.ones(4096))

    def _boom(*_a, **_k):
        raise TypeError("aligned sd failed unexpectedly")

    monkeypatch.setattr(mod, "aligned_block_sd", _boom)
    monkeypatch.setattr(sys, "argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(TypeError, match="unexpectedly"):
        mod.main()


def test_main_degenerate_columns_void_not_crash(tmp_path, monkeypatch, capsys):
    _study(tmp_path)
    _stub_compare(monkeypatch)
    monkeypatch.setattr(mod, "fg_columns", lambda *a, **k: np.zeros(4096))
    report = tmp_path / "verdict.json"
    report.write_text("prior\n")
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 1
    output = capsys.readouterr().out
    assert "VERDICT: VOID" in output
    assert "(rs_t005:" in output
    assert report.read_text() == "prior\n"


def test_trim_is_parsed_from_the_render_log(tmp_path):
    from analyse_resampling_or_distortion import parse_trim

    log = tmp_path / "r.log"
    log.write_text("x\ntrim grid 8266x426 -> 8263x424 (rect c=1+8263 r=0+424)\ny\n")
    assert parse_trim(log) == (1, 0)
    log.write_text("no trim here\n")
    assert parse_trim(log) == (0, 0)


def test_aligned_block_sd_removes_a_pure_offset():
    """A reference and an arm that is the SAME content, trimmed by 1 cell (10 px)
    and shifted 5 px, must read ~0 once aligned -- and clearly >0 if not."""
    import numpy as np
    from analyse_resampling_or_distortion import aligned_block_sd

    rng = np.random.default_rng(0)
    # Ink comes in coherent runs, not independent columns: independent noise would
    # average out over a 2048-px block and hide a misalignment, as real ink does not
    # (a 10 px offset of the real reference masks gives sd 0.013).
    runs = rng.exponential(300.0, 240) * (rng.random(240) < 0.3)
    ref = np.repeat(runs, 50)[:12000]
    off = 15
    arm = ref[off : off + 11000].copy()
    assert aligned_block_sd(ref, arm, off, block=2048) < 1e-12
    assert aligned_block_sd(ref, arm, 0, block=2048) > 0.005
