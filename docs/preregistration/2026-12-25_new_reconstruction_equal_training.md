# Pre-registration: which volume teaches a fresh reader more?

**Written 2026-12-25, before any network was trained on a new volume.** Finding 159. It follows finding 158 (`docs/preregistration/2026-12-25_new_reconstruction_ink.md`), whose result was known.

## The question

Finding 158 read the same 26 surfaces of PHerc. 0009B and 0343P from villa's old and new reconstructions with readers that already exist. `ink_9um` scored 0.1178 on the old
and 0.1716 on the new; Reader V3 scored 0.4225 and 0.4242. Both were trained on old volumes or on pooled finer scans, and each may simply like one kind of image better.
**Trained from nothing, in the same way, on each volume: which reader sees more ink on papyrus it never saw?**

That is the question for anyone about to train a reader, and the nearest we can come to "which volume holds more ink that can be read".

## What is the same, and what differs

The two arms differ in the CT alone. For one fold and seed they share the starting weights, the crops and their order, the flips and turns, the labels, the steps and the learning rate.

- **Network:** villa's 9-micron reader (`ink_9um`'s own configuration, 34.5 million weights), started at random. Its released weights are not used.
- **Input:** 17 layers of 128 x 128 pixels, layers 7 to 23 moved by up to 2 either way in training, normalised as villa does (cut at the 1st and 99th percentile, then median and MAD).
- **Labels:** villa's ink map of the separate finer scan (2.401 microns), as finding 158's answer key. They come from neither volume.
- **Training:** AdamW, 3e-4 falling to nothing along a cosine after 500 steps, batches of 32, half of each batch from crops with ink, **15,000 steps**.

**Unseen papyrus.** The 18 surfaces of 0009B are cut at z = 5150 of the old volume, which halves their area. Fold `low` trains below it and is scored above; `high` the reverse. Nothing within
100 voxels of the cut is trained on or scored, and a test checks that no tile holding a scored cell touches a training crop. Because the cut is a plane through the scan, sheets that two of
villa's surfaces share fall on the same side. 0343P is never trained on and is mapped by every run.

**Runs:** 2 volumes x 2 folds x 3 seeds (1, 2, 3) = 12.

## How the length was chosen, on the old volume only

One pilot of fold `low` with seed 0, which is not among the registered seeds. Mean r on unseen papyrus:

| steps | 0009B, 18 surfaces | 0343P, 8 surfaces |
|---|---|---|
| 2,000 | 0.2815 | 0.1637 |
| 6,000 | 0.3355 | 0.1795 |
| 15,000 | 0.3639 | 0.1870 |

It still rises by 0.028 from 6,000 to 15,000, more than the 0.02 this study calls a change, so the shorter length could take faster learning for more ink. 15,000 is used. It may still not be the end of the climb.

The mapping code reads as villa's does: with `ink_9um`'s released weights it gives villa's published map of 0343P's `20250511003658` at r 0.9993, 160 pixels or more from the surface's edge (0.978 with
the edges, which villa's code treats a little differently).

## The registered number and the verdict

The score is finding 158's: Pearson r with the fine scan's map over 4 x 4 pixel cells, backgrounds taken off, on each surface's unseen part (at least 5,000 cells). **The number is the change, r(new)
minus r(old), averaged over the parts of 0009B and the seeds.** Two intervals guard it:

- **papyrus:** cubes of 512 voxels drawn with replacement, 4,000 times, the same cube for every run and surface;
- **training:** Student's t over the six pairs of runs (two folds, three seeds).

| result | verdict |
|---|---|
| change of +0.02 or more, both intervals above 0 | `NEW_TEACHES_MORE` |
| change of -0.02 or less, both intervals below 0 | `NEW_TEACHES_LESS` |
| both intervals inside -0.02 to +0.02 | `ABOUT_THE_SAME` |
| anything else | `NOT_SHOWN` |

PHerc. 0343P gets the same table and is described, not registered: a reader taught on one piece alone may read another too weakly to tell.

**It does not run** if a run is missing or the two arms differ in steps, rate, batch or number of crops.

## What I expect

`NEW_TEACHES_MORE` 50%, `NOT_SHOWN` 20%, `ABOUT_THE_SAME` 25%, `NEW_TEACHES_LESS` 5%. For more: Reader V3 gained 0.015 on 0009B from the new volume although its training on this very piece used the
old one. Against: a network can learn to sharpen for itself, so sharpness alone would not carry over into this test.

## What follows

- `NEW_TEACHES_MORE`: readers for these scans should be trained on the new volumes, and that is worth telling villa and others, with the numbers.
- `ABOUT_THE_SAME`: finding 158's gain belongs to that reader's taste in images. Either volume will do for training.
- `NEW_TEACHES_LESS`: the reverse, and as worth telling.
- `NOT_SHOWN`: said so, with the intervals.

## Limits known now

- The labels are a model's map of the finer scan, not a transcription.
- One piece decides it, scanned at 116 keV and 8.64 microns. Six pairs of runs is few.
- The new layers were drawn through a measured mapping whose error is about half a voxel along the sheet (finding 158). That can only cost the new arm.
- One network, one recipe, not tuned for either volume. The length was chosen on the old one, which can only favour it.

## How to run it

`repro/new_reconstruction/run_equal.sh train`, once, with the training loop paused. It goes on where it stopped if interrupted. Weights are not kept; maps stay on this machine.
