"""Deterministic-flatten bands: a corrupt mean is refused, never banded.

NaN comparisons are all False, so a NaN mean fell through WHOLE CAUSE and
MOSTLY to ATTRIBUTION WRONG with exit 0, and a negative mean read as WHOLE
CAUSE. The stage0 it/s median likewise accepted nan/inf/negative spellings
from the log, so one corrupt rate poisoned the speed cost.
"""

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyse_deterministic_flatten import band_for, median_its  # noqa: E402


@pytest.mark.parametrize(
    "mean,warns,band",
    [
        (0.0, [], "WHOLE CAUSE"),
        (0.009, [], "WHOLE CAUSE"),
        (0.01, [], "MOSTLY"),
        (0.5, ["op does not have a deterministic implementation"], "MOSTLY"),
        (1.0, ["op does not have a deterministic implementation"], "RESIDUAL NAMED"),
        (7.151, [], "ATTRIBUTION WRONG"),
    ],
)
def test_registered_bands_unchanged(mean, warns, band):
    assert band_for(mean, warns)[0] == band


@pytest.mark.parametrize(
    "mean",
    [math.nan, math.inf, -math.inf, -0.001, -5.0, True, "0.5", None, 10**400],
)
def test_corrupt_mean_refused(mean):
    with pytest.raises(ValueError, match="mean NN distance"):
        band_for(mean, [])


def _log(tmp_path, rates):
    log = tmp_path / "det_chain.log"
    log.write_text("".join(f"stage0 1000/4500 x {rate} \n" for rate in rates))
    return log


def test_median_its_ignores_corrupt_rates(tmp_path):
    assert median_its(_log(tmp_path, ["100", "nan", "200"])) == 150.0
    assert median_its(_log(tmp_path, ["nan", "inf", "-3", "0"])) is None
    assert median_its(_log(tmp_path, ["100", "200", "300"])) == 200.0


def test_median_its_averages_the_two_middle_rates(tmp_path):
    # An even number of log lines has no single middle rate; taking the upper
    # one overstates the speed and understates the determinism slowdown.
    assert median_its(_log(tmp_path, ["100", "200"])) == 150.0
    assert median_its(_log(tmp_path, ["400", "100", "300", "200"])) == 250.0


def test_median_its_still_requires_matched_steps(tmp_path):
    log = tmp_path / "det_chain.log"
    log.write_text("stage0 100/4500 x 999 \nstage0 900/4500 x 100 \n")
    assert median_its(log) == 100.0


# --- review of #1341: a median, not a mean, of the rates ---
def test_median_its_is_not_moved_by_one_fast_line(tmp_path):
    assert median_its(_log(tmp_path, ["100", "110", "1000"])) == 110.0
    assert median_its(_log(tmp_path, ["100", "110", "120", "1000"])) == 115.0
