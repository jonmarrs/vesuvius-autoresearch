# villa's new reconstructions show more ink to an existing reader, and it is not just sharpness (2026-12-25)

Finding 158. On 2026-12-23 villa published new reconstructions of 19 scrolls and pieces, made from the same X-ray projections as the old ones. This is the registered test of whether ink reads
better in them: `docs/preregistration/2026-12-25_new_reconstruction_ink.md` (commit `ad89a1e0`, pushed before any ink map of a new volume was made). Record: `reports/new_reconstruction_ink.json`.
The maps and layers stay on this machine.

**Verdict: `NEW_READS_BETTER`.** I had given that 20%. All checks passed.

villa's own reader `ink_9um`, which was never trained on these two pieces, read the same 26 published surfaces from both volumes. Each map was scored against villa's ink map of a separate, finer
scan of the same papyrus, which neither volume had a part in.

| mean r with the finer scan's ink | old volume | new volume | change | 95% interval | surfaces that improved |
|---|---|---|---|---|---|
| **`ink_9um`, all 26** | 0.1178 | **0.1716** | **+0.0538** | +0.0474 to +0.0600 | 25 of 26 |
| PHerc. 0009B | 0.1422 | 0.2099 | +0.0677 | +0.0592 to +0.0758 | 18 of 18 |
| PHerc. 0343P | 0.0630 | 0.0854 | +0.0224 | +0.0118 to +0.0326 | 7 of 8 |
| Reader V3, all 26 (described) | 0.4225 | 0.4242 | +0.0017 | −0.0037 to +0.0073 | 17 of 26 |
| PHerc. 0009B | 0.4453 | 0.4602 | +0.0149 | +0.0088 to +0.0211 | 16 of 18 |
| PHerc. 0343P | 0.3711 | 0.3433 | −0.0278 | −0.0397 to −0.0158 | 1 of 8 |

The rule needed +0.02 with the interval above 0. The gain is 46% of `ink_9um`'s old score.

**Reader V3 still reads these pieces far better, on either volume.** It was trained on parts of both, with the old volume, so it could be expected to lose on the new one. On 0343P it
did. On 0009B it gained a little in spite of that.

## Is it only sharpness? No

*Measured after the verdict. It explains the result and does not change it. The plan and its three possible readings were written before either filtered map was made.*

The new layers are much crisper: their detail is 1.7 times as strong as the old ones' at a quarter of a cycle per voxel, and over 3 times at the finest scales. If that were all, anyone could sharpen an old volume and
have the same gain. So one filter was made that gives either volume the other's sharpness, and `ink_9um` read 14 of the surfaces again.

| `ink_9um`, 14 surfaces | mean r | share of the gain |
|---|---|---|
| old volume | 0.1088 | 0 |
| **old volume, made as sharp as the new** | 0.1120 | **0.075** (interval on the change −0.0021 to +0.0082) |
| **new volume, made as soft as the old** | 0.1375 | **0.677** |
| new volume | 0.1512 | 1 |

Sharpening the old volume recovers next to nothing. Blurring the new one keeps two thirds of the gain. **So the new volumes carry ink signal that this kind of sharpening cannot bring out of the old ones**
(high confidence for these two pieces and this reader). The check covers one filter that depends on the size of a detail and not its direction. The second share is only just over the two thirds the plan asked for; on 0343P alone it
is 0.496.

## Moving a surface across: the two volumes are not on the same grid

The arrays have the same shape to within one slice, and still a point can lie up to 20 voxels away: the new volumes are about 0.3% longer in z. A surface or label copied across by position lands in the
wrong place. We fitted a smooth mapping from the CT alone. On the surfaces that were not used to fit it, what is left is:

| piece | depth, median and 95% (layers) | along the sheet, down and across, medians (voxels) |
|---|---|---|
| 0343P | 0.07, 0.27 | 0.34, 0.05 |
| 0009B | 0.09, 0.31 | 0.51, 0.11 |

The coefficients are in the record. **campbelltron1 found the same stretch independently and published transforms for ten other volumes** (villa issue #3139, 2026-12-25). Our two pieces are not among them.

**For our two pieces, the same thing as plain matrices**, in the layout of the open-data bucket's own transforms: `repro/new_reconstruction/transforms/`. On 2026-12-25 the bucket had none for these
volumes. `p_old = M @ [p_new, 1]`, x, y, z, level-0 voxels. Each surface is scored by a matrix fitted on the other half of the surfaces; the matrix published uses them all.

| piece | new to old volume | matched places | median error with no transform | median error with it | 95% | largest |
|---|---|---|---|---|---|---|
| 0343P | `20261223151716` to `20250521134555` | 190 | 7.60 | 0.34 | 0.73 | 0.97 |
| 0009B | `20261223152530` to `20250521125136` | 405 | 11.81 | 0.58 | 0.96 | 1.26 |

They hold where the surfaces are: z 930 to 3,979 in 0343P and 1,882 to 8,034 in 0009B. Beyond that they are extrapolated. Several of 0009B's surfaces overlap, so its two halves are not
fully apart. Finding 158 itself used the smooth mapping, not these.

## Guards

- **The same path on the old volume gives the old map.** One surface of 0343P, drawn and read by our whole chain from the old volume, matches villa's published map (r 0.9999).
- **Errors of position cannot make this gain.** A whole layer of depth moves the score by at most 0.015, a whole voxel along the sheet by at most 0.0032, and ours are smaller. They could only cost the new arm.
- **The interval counts shared papyrus once.** Several of 0009B's surfaces overlap; cubes of the scan are drawn for all of them together.

## Beside what others found

LynnHenry (villa pull request #3026) asked this on PHerc. 0172 and found no clear difference, with an answer that depended on which volume the labels came from. Here the answer key comes from neither. The volumes differ too:
0172's new one was filtered with a delta/beta of 80, these with 1000, the same as their old ones. The two results do not contradict each other.

## Predictions

1. `ABOUT_THE_SAME` 50%, `NEW_READS_BETTER` 20%: wrong. The layers of the two volumes correlate at 0.94 to 0.98, and I took that to mean the reader would see much the same thing.
2. A small loss for Reader V3: wrong overall (+0.0017), right on 0343P.

## What it means

- **As registered, the new volumes are the ones to read from** with `ink_9um`, or with a reader that has not been trained on the scroll in question.
- **It does not by itself call for reading any scroll again.** `ink_9um` on a new volume is still far below Reader V3 on an old one. What a better reader gains on a scroll it never saw is not measured here.
- **The next question is training.** If a reader trained from nothing learns more from the new volumes, that matters more than this. It is registered on its own as finding 159.

## Limits

- Two pieces, both scanned at 116 keV and 8.64 microns; four of the 13 Grand Prize scrolls were, and the other nine were not.
- The answer key is a model's map of the finer scan, not a transcription.
- `ink_9um` is a weak reader here: 0.17 is still low. The gain is in agreement with the finer scan's ink, not in letters read.
- No image was opened for any of this.
