# Pre-registration: do villa's new reconstructions make ink easier to read?

**Written 2026-12-25, before any ink map of a new reconstruction was made or opened.** Finding 158.

## The question

On 2026-12-23 villa published new reconstructions of 19 scrolls and pieces, made by its own `vc_tomography` from the same X-ray projections as the first ones.
Entrants for the Grand Prize and the 3D Ink Detection prize may now use either. villa's documentation says how they are made and does not say whether
ink reads better in them. **With the ink models people already use, on the same surfaces, does the new volume give a map closer to the true ink?**

## What others have already done, read before this was written

- **LynnHenry, villa pull request #3026 (open, since 2026-12-16): the same question on PHerc. 0172.** `ink_9um` fine-tuned on the old volume, run on both over 11
  segments: "no clear difference" (AUC 0.920 old, 0.916 new); a model retrained on the new volume did not beat it. For two team models over 53 segments the answer depended on which
  volume the labels came from: 0.080 and 0.069 lower on the new one with labels from the old, 0.017 higher with labels from the new. The author calls this agreement between models, not reading quality.
  It also says the volumes of 2026-12-23 are not tested.
- **campbelltron1, villa issue #3139 (2026-12-25): ten of the new volumes are 0.3% longer in z,** with a measured transform for each. Neither of our two pieces is among the ten. We had
  measured the same stretch before we found the issue, and the two agree: from new to old, 0.99665 to 0.99683 for the three scrolls there scanned as ours were, 0.99674 (0343P) and 0.99682 (0009B) here.

What this study adds is an answer key that comes from neither reconstruction, and volumes that differ from the old ones in the reconstruction alone (the name of PHerc. 0172's
new volume gives a delta/beta of 80, against 1000 here, and we found no record of how its old one was filtered).

## Why these two pieces, and not PHerc. 211 or 0358

The first idea was PHerc. 211, whose text is known. But its answer key, the winner's map, was made from the OLD volume, by the same reader. It would favour the old one
by construction. PHerc. 0343P and PHerc. 0009B have what that place lacks:

- **An answer key from a separate scan.** Each was scanned again at 2.215 or 2.401 microns, and villa publishes an ink map of that finer scan for 26
  flattened surfaces (8 and 18). It owes nothing to either coarse volume.
- **The same grey filter.** Old and new both use Paganin with delta/beta 1000 and an unsharp mask of 4 and 1.2. What differs is the reconstruction: geometry
  calibration, detector map, beam divergence and backprojector.
- **villa's own maps of the old volume,** by named checkpoints, so the old arm is villa's and not ours.
- **A reader that never saw them.** `ink_9um` (scrollprize/ink_9um, MIT) was trained on PHerc. 0139, Scroll 1667, PHerc. Paris 4 and PHerc. 0814.

Neither piece is on the Grand Prize list. No image is opened for the verdict; the report carries numbers.

## The two arms

| arm | CT | surfaces | read by |
|---|---|---|---|
| old | the first reconstruction, 8.64 microns | villa's 26 published surfaces, 31 layers | villa's published maps |
| new | `20261223151716` and `20261223152530`, 8.64 microns | the same 26, every point carried over by the measured mapping | the same checkpoints and settings, run here |

Readers: **`ink_9um`, seed 43, step 20,000 is the registered one.** Reader V3 (MIT) is described beside it with the same table. V3's training labels include
segments of both pieces, on the old volume, so for V3 a loss may only mean it remembers the old one; a gain or a tie would be informative.

All 26 surfaces count, also those where the reader sees next to nothing in the old volume: leaving those out would pick surfaces by how well the OLD volume did.

## Checked before this was written, from the CT and the old maps only

- **The decoder is exact.** villa also packed the first reconstruction of 0009B with the new codec. All 12 blocks compared are equal to the original, 4 of which hold data.
- **Our drawing of a surface is villa's.** From the old volume it gives villa's published layers: 99.8% of values equal, none off by more than one grey level (six tiles, ragged edges included).
- **Our reading is villa's.** On villa's published old layers, both checkpoints give villa's published maps to within one grey level (`ink_9um` on two surfaces, V3 on one).
- **The two volumes are not on the same grid.** Their array shapes agree to within one slice, but their z scales differ by 0.33%: a point can lie 20 voxels away.
  Surfaces cannot be carried over unchanged. `align.py` measures the displacement from the CT alone and fits a smooth mapping (a cubic polynomial) on every other
  surface. What is left on the surfaces that were NOT fitted:

  | piece | surfaces held out | depth, median and 95% (layers) | down the sheet, median and 95% (voxels) | across, median and 95% (voxels) | layers' correlation, old with new |
  |---|---|---|---|---|---|
  | 0343P | 4 | 0.07, 0.27 | 0.34, 0.84 | 0.05, 0.16 | 0.956 |
  | 0009B | 9 | 0.09, 0.31 | 0.51, 0.97 | 0.11, 0.30 | 0.940 |

  Where a surface runs past the measured tiles the polynomial is on its own: of the 1.16 million mesh nodes of 0009B inside the scan, 202 depart by more than 3 voxels from the
  straight-line part of the mapping, near the scan's ends; of 0343P's 107,871 none departs by 2.
- **What an error along the sheet could do.** Moving the old `ink_9um` map by a whole voxel changes its score by at most 0.0032 (nine surfaces, both ways).
- **What an error of depth could do.** Reading the old layers one whole layer higher or lower moves `ink_9um`'s score by at most 0.015 on 0343P's `20250511003658` and 0.008 on
  0009B's `20250919131642`. The error left is a tenth of that or less.
- **Grey levels do not matter to these readers.** Both rescale each patch by its median and spread, so a straight-line change of grey levels changes nothing.

## The registered number and the verdict

A map's score on a surface is Pearson r with the fine scan's map, over cells of 4 x 4 pixels that all three maps cover whole, after each map's broad background is
taken off (finding 118's high-pass). **The number is the change, r(new) minus r(old), averaged over the 26 surfaces.** Its 95% interval draws cubes of 512
voxels of the scan with replacement, 4,000 times. Several of 0009B's surfaces share sheets (up to 48% of one lies on another); a shared cube is drawn for all of them together,
so it does not count twice.

The old arm, measured before this was written (`before.json`):

| reader | mean r, old | 0009B | 0343P | lowest and highest surface | fine map slid half a canvas, mean |
|---|---|---|---|---|---|
| `ink_9um` | 0.1177 | 0.1422 | 0.0627 | 0.0062, 0.3288 | 0.0036 |
| Reader V3 | 0.4225 | 0.4453 | 0.3710 | 0.1839, 0.7521 | 0.0002 |

| result, for `ink_9um` | verdict |
|---|---|
| change of +0.02 or more, interval above 0 | `NEW_READS_BETTER` |
| change of -0.02 or less, interval below 0 | `NEW_READS_WORSE` |
| interval inside -0.02 to +0.02 | `ABOUT_THE_SAME` |
| anything else | `NOT_SHOWN` |

0.02 is about a sixth of the old mean, and above what a whole layer's error of depth can do. The first two rows are tried first.

**It does not run** if a map is missing or the held-out layers do not line up (median depth error over 0.25 of a layer, or 95% over 1).

## What I expect

`ABOUT_THE_SAME` 50%, `NEW_READS_BETTER` 20%, `NOT_SHOWN` 15%, `NEW_READS_WORSE` 15%, set after reading the two items above. The layers correlate at 0.96 to 0.98, so the reader sees much the same thing. The new ones are
rougher from voxel to voxel (on one surface 1.2 to 1.5 times), which could be detail or noise. For Reader V3 I expect a small loss, for the reason above.

## What follows

- `NEW_READS_BETTER`: the new volumes are the ones to read from now on, and the mapping is worth sharing, since every surface made on an old volume needs one.
- `ABOUT_THE_SAME` or `NOT_SHOWN`: no reason to read anything again because of them. The mapping is still needed by anyone who moves a surface across.
- `NEW_READS_WORSE`: existing readers should stay on the old volumes. It would not show that the new ones hold less ink: these readers were trained on the old kind.

In every case this measures **readers trained on old volumes**. Whether the new volumes hold more ink for a reader trained on them needs equal training on each, a separate
study to be registered on its own.

No scroll still open for a prize is read here.

## Limits known now

- The answer key is a model's map of the finer scan, not a transcription. Where that model misses ink, neither arm gets credit for finding it.
- The surfaces were traced for the old volumes or the fine scan. A surface traced on the new volume might sit better in it.
- Two pieces, both scanned at 116 keV and 8.64 microns. Four of the 13 Grand Prize scrolls were scanned that way; the other nine at 113 keV and 9.362 microns.

## What is frozen

| file (beside the data, not in the repository) | SHA-256 |
|---|---|
| `before.json` | `3aa5a4241e7e23fcbd99a261be5ff7ccc86c71665655f24e25bc8d2fb6bc9e83` |
| `align/PHerc0343P.json` | `d1f77e142345b086527cd2bd95a496bf8683d98f7b42210f56c329d73e23c83b` |
| `align/PHerc0009B.json` | `f556c4389afe2e063934bcfffc4d5bf29d3c41a7eacb9aae16d3343af74fcd2f` |
| `ink_9um` seed 43 step 20,000 | `b89b2ebcf49d71712c6c38631eec2306966c1602e80aa6f32a1d6123b0bdf1c9` |
| Reader V3 | `ea405417450abd8ace1b8ff79ebce3adb646c5e48ab95da46844d77efe984d8a` |

## How to run it

`repro/new_reconstruction/run.sh read`, once. It draws each surface's layers from the new volume, reads them with both models, and
compares. Maps and layers stay on this machine.
