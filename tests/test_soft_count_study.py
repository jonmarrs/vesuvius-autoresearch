"""Offline tests for the soft-count study's statistics (synthetic data only)."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


study = _mod("soft_count_study")
sums_mod = _mod("soft_count_sums")


def test_pooled_sd_is_within_group_on_the_log_scale() -> None:
    # Two groups at very different means but identical relative spread: pooling must not see the gap.
    g1 = [100.0, 110.0, 121.0]
    g2 = [1000.0, 1100.0, 1210.0]
    sd, df = study.pooled_sd([g1, g2])
    assert df == 4
    assert math.isclose(sd, math.log(1.1), rel_tol=1e-12)


def test_ratio_is_half_when_soft_spread_is_half_on_the_log_scale() -> None:
    rng = np.random.default_rng(0)
    h = [[math.exp(x) for x in rng.normal(0, 0.06, 6)] for _ in range(2)]
    s = [[math.exp(0.5 * math.log(v)) for v in g] for g in h]  # ln S = 0.5 ln H exactly
    r = study.ratio_with_ci(h, s, np.random.default_rng(1))
    assert math.isclose(r["R"], 0.5, rel_tol=1e-12)
    assert r["ci"][0] <= 0.5 + 1e-9 and r["ci"][1] >= 0.5 - 1e-9
    assert study.classify(*r["ci"], "less", "more") == "less"


def test_classify_and_d_verdict_directions() -> None:
    assert study.classify(0.5, 0.9, "better", "worse") == "better"
    assert study.classify(1.1, 1.5, "better", "worse") == "worse"
    assert study.classify(0.8, 1.2, "better", "worse") == "no detectable difference"
    assert study.d_verdict(1.0, [1.1, 1.4]) == "S discriminates better"
    assert study.d_verdict(1.0, [0.5, 0.9]) == "S discriminates worse"
    assert study.d_verdict(1.0, [0.8, 1.3]) == "no detectable difference"
    assert study.d_verdict(-0.4, [-0.6, -0.3]) == "S discriminates worse"


def test_sums_threshold_matches_villa_ge() -> None:
    p = np.array([[0.0, 0.25, 0.5, 0.75], [1.0, 0.49, 0.51, 0.5]], dtype=np.float16)
    r = sums_mod.sums(p)
    assert r["H_from_float16"] == 5  # >= 0.5, as villa's mask = fg_prob >= fg_threshold
    assert math.isclose(r["S"], float(p.astype(np.float64).sum()))
    assert math.isclose(r["S_sub_threshold"], 0.25 + float(np.float16(0.49)))
    assert r["pixels"] == 8


def test_threshold_counts_use_ge_and_float16_cut() -> None:
    thr = _mod("soft_count_thresholds")
    p = np.array([[0.1, 0.2, 0.3, 0.4, 0.5, 0.05]], dtype=np.float16)
    c = thr.counts(p)
    assert c == {"0.1": 5, "0.2": 4, "0.3": 3, "0.4": 2, "0.5": 1}


@pytest.mark.parametrize("local_maps", [0, 1, 2])
def test_sums_requires_one_map_in_the_literal_scored_directory(tmp_path, local_maps):
    scored = tmp_path / "run[1]"
    predictions = scored / "predictions"
    predictions.mkdir(parents=True)
    (scored / "metrics.json").write_text('{"summary": {"total_fg_pixels": 2}}')
    for i in range(local_maps):
        np.save(
            predictions / f"{i}_flat_prob.npy", np.array([[0.5, 1]], dtype=np.float16)
        )
    sibling = tmp_path / "run1" / "predictions"
    sibling.mkdir(parents=True)
    np.save(sibling / "0_flat_prob.npy", np.zeros((1, 2), dtype=np.float16))

    out = tmp_path / "sums.json"
    args = ["soft_count_sums.py", str(scored), str(out)]
    if local_maps != 1:
        with pytest.raises(
            SystemExit, match=f"expected one probability map, found {local_maps}"
        ):
            sums_mod.main(args)
        assert not out.exists()
        return

    assert sums_mod.main(args) == 0
    result = json.loads(out.read_text())
    assert (result["H"], result["S"]) == (2, 1.5)
    assert result["prob"] == str(predictions / "0_flat_prob.npy")


def test_thresholds_load_the_literal_map_recorded_in_sums(tmp_path):
    thr = _mod("soft_count_thresholds")
    arm = tmp_path / study.arm_dir("seed02")
    arm.mkdir()
    prob = arm / "tile[1]_flat_prob.npy"
    np.save(prob, np.array([[0.25, 0.5]], dtype=np.float16))
    (arm / "sums.json").write_text(json.dumps({"prob": str(prob)}))

    counts = thr.arm_counts(tmp_path, "seed02")
    assert counts["0.5"] == 1
    assert json.loads((arm / "thresholds.json").read_text()) == counts


def test_thresholds_do_not_cache_counts_for_a_missing_map(tmp_path):
    thr = _mod("soft_count_thresholds")
    arm = tmp_path / study.arm_dir("seed02")
    arm.mkdir()
    prob = arm / "tile[1]_flat_prob.npy"
    (arm / "sums.json").write_text(json.dumps({"prob": str(prob)}))
    np.save(arm / "tile1_flat_prob.npy", np.ones((1, 2), dtype=np.float16))

    with pytest.raises(FileNotFoundError):
        thr.arm_counts(tmp_path, "seed02")
    assert not (arm / "thresholds.json").exists()


@pytest.mark.parametrize(
    "prob",
    [
        np.array([[0.5, np.nan]], dtype=np.float16),
        np.array([[0.5, np.inf]], dtype=np.float16),
        np.array([[0.5, 2.0]], dtype=np.float16),
        np.array([[0.5, -1.0]], dtype=np.float16),
        np.zeros((0, 3), dtype=np.float16),
        np.array([[0, 255]], dtype=np.uint8),
        np.ones((2, 2, 2), dtype=np.float16),
        np.array(0.5, dtype=np.float16),
    ],
)
def test_corrupt_probability_maps_are_refused(prob):
    # A NaN used to make S NaN (invalid JSON) and count as background in the
    # threshold reader; out-of-range values made soft counts no probability
    # map can produce, and the study then took logs of them.
    thr = _mod("soft_count_thresholds")
    with pytest.raises(ValueError, match="probability map"):
        sums_mod.sums(prob)
    with pytest.raises(ValueError, match="probability map"):
        thr.counts(prob)


def test_corrupt_map_writes_no_sums_or_threshold_cache(tmp_path):
    thr = _mod("soft_count_thresholds")
    scored = tmp_path / "run"
    predictions = scored / "predictions"
    predictions.mkdir(parents=True)
    (scored / "metrics.json").write_text('{"summary": {"total_fg_pixels": 1}}')
    prob = predictions / "0_flat_prob.npy"
    np.save(prob, np.array([[0.5, np.nan]], dtype=np.float16))
    out = tmp_path / "sums.json"
    with pytest.raises(ValueError, match="probability map"):
        sums_mod.main(["soft_count_sums.py", str(scored), str(out)])
    assert not out.exists()

    arm = tmp_path / study.arm_dir("seed02")
    arm.mkdir()
    (arm / "sums.json").write_text(json.dumps({"prob": str(prob)}))
    with pytest.raises(ValueError, match="probability map"):
        thr.arm_counts(tmp_path, "seed02")
    assert not (arm / "thresholds.json").exists()
