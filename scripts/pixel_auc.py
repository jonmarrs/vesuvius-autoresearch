"""Pooled pixel-level AUC over many per-patch probability/label arrays. Kept in
its own module (no `train` import) so train.py can import it without the circular
dependency that `measure_ink_auc.py` would introduce."""

import numpy as np
from sklearn.metrics import roc_auc_score


def _patch_list(arrays, name):
    if isinstance(arrays, (str, bytes)):
        raise ValueError(f"{name} must be a sequence of per-patch arrays")
    try:
        return list(arrays)
    except TypeError:
        raise ValueError(f"{name} must be a sequence of per-patch arrays") from None


def pooled_pixel_auc(prob_arrays, label_arrays):
    """prob_arrays / label_arrays: lists of 1-D arrays (per-patch flattened
    sigmoid probabilities and binary labels). Concatenates all pixels and returns
    a single roc_auc_score; returns 0.5 if only one class is present.

    Each probability patch must pair with a label patch of the same shape,
    probabilities must be finite and in [0, 1], and labels must be exactly
    0 or 1. Anything else is refused rather than pooled: a NaN label used to
    compare False against the 0.5 threshold and silently count as a negative,
    and patches whose shapes disagreed still pooled whenever their totals
    happened to match, pairing pixels with the wrong labels.
    """
    probs = _patch_list(prob_arrays, "prob_arrays")
    labels = _patch_list(label_arrays, "label_arrays")
    if len(probs) != len(labels):
        raise ValueError(
            f"prob_arrays and label_arrays must hold the same number of "
            f"patches, got {len(probs)} and {len(labels)}"
        )
    if not probs:
        raise ValueError("prob_arrays and label_arrays must not be empty")

    checked_probs = []
    checked_labels = []
    for index, (prob_patch, label_patch) in enumerate(zip(probs, labels, strict=True)):
        p = np.asarray(prob_patch)
        y = np.asarray(label_patch)
        if p.shape != y.shape:
            raise ValueError(
                f"patch {index}: probability shape {p.shape} does not match "
                f"label shape {y.shape}"
            )
        if p.dtype.kind not in "iuf" or not np.isfinite(p).all():
            raise ValueError(
                f"patch {index}: probabilities must be finite numbers in [0, 1]"
            )
        if p.size and (p.min() < 0 or p.max() > 1):
            raise ValueError(
                f"patch {index}: probabilities must be finite numbers in [0, 1]"
            )
        if y.dtype.kind not in "biuf" or not np.isfinite(y).all():
            raise ValueError(f"patch {index}: labels must be exactly 0 or 1")
        if y.size and not np.isin(y, (0, 1)).all():
            raise ValueError(f"patch {index}: labels must be exactly 0 or 1")
        checked_probs.append(p.ravel().astype(float))
        checked_labels.append(y.ravel().astype(int))

    p = np.concatenate(checked_probs)
    y = np.concatenate(checked_labels)
    if not p.size:
        raise ValueError("prob_arrays and label_arrays hold no pixels")
    if y.min() == y.max():
        return 0.5
    return float(roc_auc_score(y, p))
