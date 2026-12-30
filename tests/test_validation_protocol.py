"""The validation protocol must refuse a depth band naming no slices.

ExperimentConfig refuses a band without 0 <= start < end, but promotion
and planning pass depth_band straight to validation_protocol. A reversed,
negative, boolean or fractional band used to mint a protocol string for a
sample that can never be drawn, and an incumbent record or fingerprint
could be filed and compared under it.
"""

import pytest

from scripts.training.validation_protocol import (
    INK_ONLY_PROTOCOL,
    VALIDATION_PROTOCOL,
    validation_protocol,
)


def test_no_band_is_the_base_protocol():
    assert validation_protocol() == VALIDATION_PROTOCOL
    assert validation_protocol(None) == VALIDATION_PROTOCOL
    assert validation_protocol(None, base=INK_ONLY_PROTOCOL) == INK_ONLY_PROTOCOL


def test_a_valid_band_is_part_of_the_protocol():
    assert validation_protocol([0, 26]) == f"{VALIDATION_PROTOCOL}+z0-26"
    assert validation_protocol((1, 27)) == f"{VALIDATION_PROTOCOL}+z1-27"


@pytest.mark.parametrize(
    "band",
    [
        [10, 5],
        [5, 5],
        [0, 0],
        [-1, 5],
        [True, 5],
        [1.5, 2.5],
        "ab",
        [],
        [1],
        [1, 2, 3],
        0,
        False,
    ],
)
def test_an_invalid_band_is_refused(band):
    with pytest.raises(ValueError, match="depth_band"):
        validation_protocol(band)
