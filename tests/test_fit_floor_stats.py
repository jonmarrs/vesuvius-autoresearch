"""Fit-floor uncertainty reporting must refuse corrupt spreads.

A negative CV made ci() return an inverted interval and a NaN CV made
fmt() print a NaN interval as a valid 95% CI; df <= 0 and alpha outside
(0, 1) likewise produced NaN/inverted bounds instead of an error.
"""

import math

import pytest

from scripts.fit_floor_stats import ci, fmt, fmt_cv, fmt_mde, mde_3v3


def test_positive_cv_interval_brackets_the_cv():
    interval = ci(0.1, 5)
    assert interval is not None
    lo, hi = interval
    assert 0 < lo < 0.1 < hi
    assert "95% CI" in fmt(0.1, 5)


def test_zero_cv_has_no_interval_or_mde():
    assert ci(0.0, 5) is None
    assert mde_3v3(0.0) is None
    assert "zero variance" in fmt(0.0, 5)


@pytest.mark.parametrize("cv", [-0.1, math.nan, math.inf, -math.inf, True, "0.1"])
def test_corrupt_cv_is_refused_everywhere(cv):
    with pytest.raises(ValueError, match="cv"):
        ci(cv, 5)
    with pytest.raises(ValueError, match="cv"):
        fmt(cv, 5)
    with pytest.raises(ValueError, match="cv"):
        fmt_cv(cv)
    with pytest.raises(ValueError, match="cv"):
        mde_3v3(cv)


@pytest.mark.parametrize("df", [0, -3, True, 2.5, "5"])
def test_non_positive_or_non_integer_df_is_refused(df):
    with pytest.raises(ValueError, match="df"):
        ci(0.1, df)


@pytest.mark.parametrize("alpha", [0, 1, 1.5, -0.05, math.nan, True])
def test_alpha_outside_open_unit_interval_is_refused(alpha):
    with pytest.raises(ValueError, match="alpha"):
        ci(0.1, 5, alpha)


@pytest.mark.parametrize("value", [-0.01, math.nan, math.inf, True])
def test_corrupt_mde_is_not_formatted_as_a_percentage(value):
    with pytest.raises(ValueError, match="mde"):
        fmt_mde(value)


def test_valid_formatting_is_unchanged():
    assert fmt_cv(0.00005) == "5e-05"
    assert fmt_cv(0.123456) == "0.1235"
    assert fmt_mde(0.0005) == "0.05%"
    assert fmt_mde(0.123) == "12.3%"
    assert mde_3v3(0.1) == pytest.approx(2.802 * 0.1 * math.sqrt(2 / 3))
