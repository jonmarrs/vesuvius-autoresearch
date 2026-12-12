"""Data pipeline for the TimeSformer detector: read 8-bit converted layers, tile into
64px subtiles with depth-as-channels, and apply the proven augmentations. Lifted from
repro/gp_winner/train_ours.py with globals removed and cfg injected."""

import glob
import os
import random
import stat
from pathlib import Path

import albumentations as A
import cv2
import numpy as np
import torch.nn.functional as F
from albumentations.pytorch import ToTensorV2
from torch.utils.data import Dataset

from vesuvius_autoresearch.core.prediction_artifacts import prediction_stem

_ROTATE = A.Compose([A.Rotate(5, p=1)])


def _train_aug(cfg):
    return A.Compose(
        [
            A.Resize(cfg.size, cfg.size),
            A.HorizontalFlip(p=0.5),
            A.VerticalFlip(p=0.5),
            A.RandomBrightnessContrast(p=0.75),
            A.ShiftScaleRotate(
                rotate_limit=360, shift_limit=0.15, scale_limit=0.15, p=0.75
            ),
            A.OneOf(
                [A.GaussNoise(var_limit=[10, 50]), A.GaussianBlur(), A.MotionBlur()],
                p=0.4,
            ),
            A.CoarseDropout(
                max_holes=2,
                max_width=int(cfg.size * 0.2),
                max_height=int(cfg.size * 0.2),
                mask_fill_value=0,
                p=0.5,
            ),
            A.Normalize(mean=[0] * cfg.in_chans, std=[1] * cfg.in_chans),
            ToTensorV2(transpose_mask=True),
        ]
    )


def _valid_aug(cfg):
    return A.Compose(
        [
            A.Resize(cfg.size, cfg.size),
            A.Normalize(mean=[0] * cfg.in_chans, std=[1] * cfg.in_chans),
            ToTensorV2(transpose_mask=True),
        ]
    )


def read_volume_mask(cfg, fragment_id):
    """Load layers and the fragment mask without requiring ground-truth ink.

    Return padded arrays and the original (height, width). Training adds ink
    labels through read_image_mask; evaluation loads annotations separately after
    inference. Keep clipping and usable windows identical to the training recipe;
    pad only to the next tile boundary and retain one final CT stack.
    """
    cfg.validate()
    prediction_stem(fragment_id)
    root = cfg.data_root
    images: np.ndarray | None = None
    pad0 = pad1 = 0
    original_shape: tuple[int, ...] | None = None
    for channel, i in enumerate(range(cfg.start_idx, cfg.end_idx)):
        p = os.path.join(root, fragment_id, "layers", f"{i:02d}.tif")
        image = cv2.imread(p, 0)
        if image is None:
            raise FileNotFoundError(f"could not read layer: {p}")
        if original_shape is not None and image.shape != original_shape:
            raise ValueError(
                f"layer shape mismatch: {p} has {image.shape}, expected {original_shape}"
            )
        original_shape = image.shape
        if images is None:
            pad0 = -image.shape[0] % cfg.tile_size
            pad1 = -image.shape[1] % cfg.tile_size
            images = np.zeros(
                (image.shape[0] + pad0, image.shape[1] + pad1, cfg.in_chans),
                dtype=image.dtype,
            )
        # Avoid retaining every padded layer alongside a second stacked volume.
        destination = images[: image.shape[0], : image.shape[1], channel]
        np.clip(image, 0, 200, out=destination)
        del image
    mask_path = os.path.join(root, fragment_id, f"{fragment_id}_mask.png")
    frag_mask = cv2.imread(mask_path, 0)
    if frag_mask is None:
        raise FileNotFoundError(f"could not read mask: {mask_path}")
    if frag_mask.shape != original_shape:
        raise ValueError(
            f"mask shape mismatch: {mask_path} has {frag_mask.shape}, expected {original_shape}"
        )
    if pad0 or pad1:
        frag_mask = np.pad(frag_mask, [(0, pad0), (0, pad1)], constant_values=0)
    return images, frag_mask, original_shape


def read_ink_label(cfg, fragment_id, expected_shape):
    """Load annotations alone, aligned to an already loaded/predicted volume."""
    prediction_stem(fragment_id)
    directory = os.path.join(cfg.data_root, fragment_id)
    ink = glob.glob(os.path.join(glob.escape(directory), "*inklabels.*"))
    if len(ink) != 1:
        raise ValueError(
            f"expected exactly one inklabels file for {fragment_id}, found {len(ink)}"
        )
    mask = cv2.imread(ink[0], 0)
    if mask is None:
        raise FileNotFoundError(f"could not read mask: {ink[0]}")
    if mask.shape != tuple(expected_shape):
        raise ValueError(
            f"mask shape mismatch: {ink[0]} has {mask.shape}, expected {tuple(expected_shape)}"
        )
    return mask.astype("float32") / 255.0


def read_image_mask(cfg, fragment_id):
    """Load the volume, ink labels and fragment mask for supervised workflows."""
    images, frag_mask, original_shape = read_volume_mask(cfg, fragment_id)
    return images, read_ink_label(cfg, fragment_id, original_shape), frag_mask


def _tiles_for_fragment(cfg, fragment_id, is_valid):
    image, mask, frag_mask = read_image_mask(cfg, fragment_id)
    imgs, labels, xyxys = [], [], []
    ts, sz = cfg.tile_size, cfg.size
    x1_list = range(0, image.shape[1] - ts + 1, cfg.stride)
    y1_list = range(0, image.shape[0] - ts + 1, cfg.stride)
    for a in y1_list:
        for b in x1_list:
            if np.any(frag_mask[a : a + ts, b : b + ts] == 0):
                continue
            if not is_valid and np.all(mask[a : a + ts, b : b + ts] < 0.05):
                continue
            for yi in range(0, ts, sz):
                for xi in range(0, ts, sz):
                    y1, x1 = a + yi, b + xi
                    y2, x2 = y1 + sz, x1 + sz
                    imgs.append(image[y1:y2, x1:x2])
                    labels.append(mask[y1:y2, x1:x2, None])
                    if is_valid:
                        xyxys.append([x1, y1, x2, y2])
    return imgs, labels, xyxys, mask.shape


def validate_training_inputs(cfg):
    """Inspect all selected CT paths before decoding either side of the split.

    Device/inode equality catches aliases, not copied or overlapping scan regions.
    This is a local preflight, not a content hash or a concurrent-writer lock.
    """
    fragments = [*cfg.train_fragment_ids, cfg.valid_fragment_id]
    for fid in fragments:
        prediction_stem(fid)
    if cfg.valid_fragment_id in cfg.train_fragment_ids:
        raise ValueError("valid_fragment_id must not occur in train_fragment_ids")
    if len(set(cfg.train_fragment_ids)) != len(cfg.train_fragment_ids):
        raise ValueError("duplicate training fragment IDs would repeat samples")
    seen = {}
    for fid in fragments:
        for index in range(cfg.start_idx, cfg.end_idx):
            path = Path(cfg.data_root) / fid / "layers" / f"{index:02d}.tif"
            info = path.stat()
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"CT layer must be a regular file: {path}")
            identity = (info.st_dev, info.st_ino)
            previous = seen.get(identity)
            if previous is not None and previous[0] != fid:
                raise ValueError(
                    f"CT layer overlap: {previous[0]!r} ({previous[1]}) and "
                    f"{fid!r} ({path}) use the same file; choose disjoint fragment inputs"
                )
            seen[identity] = (fid, path)


def build_datasets(cfg):
    cfg.validate()
    validate_training_inputs(cfg)
    tr_imgs, tr_labels = [], []
    for fid in cfg.train_fragment_ids:
        frag_imgs, frag_labels, _, _ = _tiles_for_fragment(cfg, fid, is_valid=False)
        tr_imgs += frag_imgs
        tr_labels += frag_labels
    v_imgs, v_labels, v_xyxys, pred_shape = _tiles_for_fragment(
        cfg, cfg.valid_fragment_id, is_valid=True
    )
    if not tr_imgs or not v_imgs:
        raise ValueError(
            "no usable training or validation tiles; check fragment masks and tile_size"
        )
    train_ds = CustomDataset(tr_imgs, cfg, labels=tr_labels, transform=_train_aug(cfg))
    coordinates = np.asarray(v_xyxys)
    valid_ds = CustomDataset(
        v_imgs, cfg, xyxys=coordinates, labels=v_labels, transform=_valid_aug(cfg)
    )
    return train_ds, valid_ds, coordinates.copy(), pred_shape


class CustomDataset(Dataset):
    def __init__(self, images, cfg, xyxys=None, labels=None, transform=None):
        self.images = images
        self.cfg = cfg
        self.labels = labels
        self.transform = transform
        self.xyxys = xyxys

    def __len__(self):
        return len(self.images)

    def _fourth_augment(self, image):
        image_tmp = np.zeros_like(image)
        cropping_num = random.randint(
            min(18, self.cfg.in_chans), min(26, self.cfg.in_chans)
        )
        start_idx = random.randint(0, self.cfg.in_chans - cropping_num)
        crop_indices = np.arange(start_idx, start_idx + cropping_num)
        start_paste_idx = random.randint(0, self.cfg.in_chans - cropping_num)
        tmp = np.arange(start_paste_idx, start_paste_idx + cropping_num)
        np.random.shuffle(tmp)
        cutout_idx = random.randint(0, 2)
        temporal_random_cutout_idx = tmp[:cutout_idx]
        image_tmp[..., start_paste_idx : start_paste_idx + cropping_num] = image[
            ..., crop_indices
        ]
        if random.random() > 0.4:
            image_tmp[..., temporal_random_cutout_idx] = 0
        return image_tmp

    def __getitem__(self, idx):
        if self.xyxys is not None:
            image = self.images[idx]
            label = self.labels[idx]
            xy = self.xyxys[idx]
            data = self.transform(image=image, mask=label)
            image = data["image"].unsqueeze(0)
            if self.cfg.full_res:
                label = data["mask"]
            else:
                label = F.interpolate(
                    data["mask"].unsqueeze(0),
                    (self.cfg.size // 16, self.cfg.size // 16),
                ).squeeze(0)
            return image, label, xy
        image = self.images[idx]
        label = self.labels[idx]
        image = image.transpose(2, 1, 0)
        image = _ROTATE(image=image)["image"].transpose(0, 2, 1)
        image = _ROTATE(image=image)["image"].transpose(0, 2, 1).transpose(2, 1, 0)
        image = self._fourth_augment(image)
        data = self.transform(image=image, mask=label)
        image = data["image"].unsqueeze(0)
        if self.cfg.full_res:
            label = data["mask"]
        else:
            label = F.interpolate(
                data["mask"].unsqueeze(0), (self.cfg.size // 16, self.cfg.size // 16)
            ).squeeze(0)
        return image, label
