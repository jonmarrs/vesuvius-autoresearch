"""Addendum A scores only a significant reduction across the seven fits."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analyse_gap_contrast_exploratory as mod  # noqa: E402
from analyse_gap_ink_arm import welch  # noqa: E402

BASE = [0.78, 0.79, 0.80, 0.81]
REDUCTION = [0.60, 0.61, 0.62]


def _arguments(tmp_path, monkeypatch, base, gap):
    args = []
    for tags, scores in ((mod.BASE_ARMS, base), (mod.GAP_ARMS, gap)):
        for tag, score in zip(tags, scores, strict=False):
            path = tmp_path / f"{tag}.json"
            path.write_text(json.dumps({"strips": [{mod.METRIC: score}]}))
            args.append(f"{tag}={path}")
    out = tmp_path / "result.json"
    out.write_text("previous")
    monkeypatch.setattr(sys, "argv", ["contrast", *args, "--out", str(out)])
    return out


@pytest.mark.parametrize(
    ("base", "gap", "reason"),
    [
        ([0.8] * 4, [0.8] * 3, "zero variance"),
        ([0.8] * 4, [0.6] * 3, "zero variance"),
        ([0] * 4, REDUCTION, "zero baseline"),
        (BASE[:3], REDUCTION, "4 BASE and 3 GAP"),
        (BASE, REDUCTION[:2], "4 BASE and 3 GAP"),
        (BASE, [float("nan"), 0.6, 0.7], "gap133"),
        (BASE, [float("inf"), 0.6, 0.7], "gap133"),
        (BASE, [True, 0.6, 0.7], "gap133"),
        (BASE, [-0.1, 0.6, 0.7], "gap133"),
        (BASE, [1.1, 0.6, 0.7], "gap133"),
    ],
)
def test_invalid_comparison_preserves_report(
    tmp_path, monkeypatch, capsys, base, gap, reason
):
    out = _arguments(tmp_path, monkeypatch, base, gap)
    with pytest.raises(SystemExit, match=reason):
        mod.main()
    text = capsys.readouterr().out
    assert "prediction:" not in text and "Retired." not in text
    assert out.read_text() == "previous"


@pytest.mark.parametrize(
    ("gap", "met"),
    [
        (REDUCTION, True),
        ([0.78, 0.80, 0.81], False),
        ([0.91, 0.92, 0.93], False),
        ([0, 0, 0], True),
    ],
)
def test_only_significant_reduction_supports_prediction(
    tmp_path, monkeypatch, capsys, gap, met
):
    out = _arguments(tmp_path, monkeypatch, BASE, gap)
    assert mod.main() == 0
    text = capsys.readouterr().out
    data = json.loads(out.read_text(), parse_constant=pytest.fail)
    assert data["result"] == welch(BASE, gap)
    assert data["prediction_met"] is met
    assert ("-> MET" in text) is met
    assert ("Retired." in text) is not met
    assert "EXPLORATORY" in text
