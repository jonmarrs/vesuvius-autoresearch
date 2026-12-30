"""Inference conventions shared with training, importable without torch.

Training requests num_layers + 2 * DEPTH_MARGIN slices and computes the ridge
channel over the returned block. The model receives num_layers slices.
Validation uses the fixed offset DEPTH_MARGIN. Training draws a random offset
below 2 * DEPTH_MARGIN that fits in the returned block. The ridge filter
min-max normalizes the block it is given, so ridges computed over the
num_layers slices alone are a different input.

The recipe strings are recorded in inference metadata, so outputs made under
other recipes (the QC gate before 2026-10-13, window-only ridges) can be told
apart by tools that compare them.

A checkpoint's depth_band is likewise a convention of its own volumes; see
depth_band_for.
"""

import os
import sys
from numbers import Integral

from .volume_paths import select_local_zarr_array, volume_location

DEPTH_MARGIN = 4
INK_PROBABILITY = "sigmoid(ink)"
INFERENCE_ARCHITECTURES = frozenset(
    {
        "gated_unet",
        "timesformer",
        "resnet3d_decoder",
        "lejepa_unet",
        "resenc_unet",
        "mednext",
        "neural_tracing_vit",
    }
)
TRAINING_ARCHITECTURES = INFERENCE_ARCHITECTURES | {"resnet3d", "i3d"}


def positive_integer(value, name, minimum=1):
    if not isinstance(value, Integral) or isinstance(value, bool) or value < minimum:
        requirement = "positive" if minimum == 1 else "nonnegative"
        raise ValueError(f"{name} must be a {requirement} integer")
    return int(value)


def validate_architecture(value, *, training=False):
    supported = TRAINING_ARCHITECTURES if training else INFERENCE_ARCHITECTURES
    if not isinstance(value, str) or value not in supported:
        context = "training" if training else "inference"
        raise ValueError(f"unknown {context} architecture: {value!r}")
    return value


# config.json's relative paths are relative to the checkout the loop trains in.
_REPO = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)


def _volume_keys(uri, bases):
    """Resolve each spelling to the selected array or the remote identity."""
    local_keys, remote_keys = set(), set()
    for base in bases:
        local, remote = volume_location(uri, base)
        if local is not None:
            # Preserve lexical root/level-0 matching for unavailable stores.
            # For existing paths, use the reader's actual selection.
            if local.name == "0" and not local.parent.exists():
                local = local.parent
            local_keys.add(str(select_local_zarr_array(local)))
        else:
            remote_keys.add(remote)
    # A URI-like path may exist under only one candidate checkout base. Do not
    # also let its remote spelling identify a different resource.
    return local_keys or remote_keys


def depth_band_for(saved_config, volume_uri, *, recorded_base_dir=None):
    """The checkpoint's depth_band for volume_uri, or None (the whole depth).

    A band names slices of the volumes it was set for: the training fragments'
    zarrs start at surface-volume layer 16 (finding 87), so [1, 27) there is
    layers 17-42. A volume built another way numbers its slices differently, so
    the same numbers would name other layers, or lie past a shallower volume.
    The band therefore applies only to the labeled volumes the checkpoint
    recorded (uri, uris, val_uri). By default recorded relative paths resolve
    against the working directory or this checkout. Live callers can supply
    their exact recorded_base_dir. unlabeled_uris are left out: UA-MT
    bands an unlabeled volume only when it is one of these (train.unlabeled_dataset
    applies this function) and reads any other over its whole depth.
    """
    band = saved_config.get("depth_band")
    if band is None:
        return None
    if (
        not isinstance(band, (list, tuple))
        or len(band) != 2
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in band)
        or not 0 <= band[0] < band[1]
    ):
        # A saved config bypasses ExperimentConfig's own check. A negative
        # start would wrap in slice arithmetic and name slices from the end
        # of the volume; an empty or reversed band names none. A falsy
        # non-None value ([], 0, False) is corrupt, not "whole depth".
        raise ValueError(
            f"checkpoint depth_band must be [start, end) with "
            f"0 <= start < end, not {band!r}"
        )
    recorded = []
    for key in ("uri", "uris", "val_uri"):
        value = saved_config.get(key)
        if value is None:
            continue
        if isinstance(value, str):
            # A single path recorded as a string is one volume.
            recorded.append(value)
        elif (
            key == "uris"
            and isinstance(value, (list, tuple))
            and all(isinstance(uri, str) for uri in value)
        ):
            recorded.extend(value)
        else:
            # Iterating a corrupt value would read a dict's keys as volumes
            # (applying the band to a volume the checkpoint never recorded)
            # or crash on a non-iterable; refuse it like a corrupt band.
            raise ValueError(
                f"checkpoint {key} must be a volume path"
                f"{' or a list of volume paths' if key == 'uris' else ''},"
                f" not {value!r}"
            )
    working_dir = os.getcwd()
    recorded_bases = (
        [working_dir, _REPO] if recorded_base_dir is None else [recorded_base_dir]
    )
    target = _volume_keys(str(volume_uri), [working_dir])
    if any(
        isinstance(uri, str) and uri and target & _volume_keys(uri, recorded_bases)
        for uri in recorded
    ):
        return [band[0], band[1]]
    print(
        f"depth_band {list(band)} is in the slice numbers of the checkpoint's own "
        f"volumes; {volume_uri} is not one of them, so the band is not applied",
        file=sys.stderr,
    )
    return None


def ridge_depth_context(use_ridges):
    """How the ridge channel's depth context was read, for recorded recipes."""
    if not use_ridges:
        return "none (no ridge channel)"
    return (
        f"up to num_layers + {2 * DEPTH_MARGIN} slices, window centred where the "
        "volume allows"
    )
