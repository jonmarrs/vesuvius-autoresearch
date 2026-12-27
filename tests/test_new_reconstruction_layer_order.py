"""The check of the training surfaces' layer order (finding 161)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "repro" / "new_reconstruction"))
layer_order = pytest.importorskip("layer_order")


def test_the_auc_agrees_with_counting_every_pair():
    rng = np.random.default_rng(0)
    score, ink = rng.integers(0, 6, 80).astype(np.float32), rng.random(80) < 0.4
    pairs = score[ink][:, None] - score[~ink][None]
    want = ((pairs > 0) + 0.5 * (pairs == 0)).mean()
    assert layer_order.auc_of(score, ink) == pytest.approx(want)


def test_a_surface_without_both_kinds_of_pixel_decides_nothing():
    assert np.isnan(layer_order.auc_of(np.arange(4.0), np.zeros(4, bool)))
    assert layer_order.order(float("nan"), 0.6) == "unsure"


@pytest.mark.parametrize(("stored", "turned", "said"), [(0.8, 0.5, "as_stored"), (0.5, 0.8, "turned_round"), (0.61, 0.6, "unsure")])  # fmt: skip
def test_the_order_is_the_one_that_scores_clearly_higher(stored, turned, said):
    assert layer_order.order(stored, turned) == said
