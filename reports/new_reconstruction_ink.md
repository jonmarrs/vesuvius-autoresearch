# villa's new reconstructions show more ink to an existing reader, and it is not just sharpness (2026-12-25)

**Corrected on 2026-12-27: the answer key was 7 pixels out of place. The verdict stands, and the gain is a little larger.** villa's finer ink maps, shrunk to the size of the coarse canvas, lie 7.2 to 7.6 pixels too far down and to the right, because of how the finer
meshes were made (villa issue #2243, found by evilaliv3 in October; we had missed it). We solved the place of each map from the two published meshes and scored the same maps again
(`docs/preregistration/2026-12-27_displaced_labels.md`, commit `fb8b1d24`, pushed before the new scores were made). In the CT itself, 0.6 pixels down and 0.2 across are left in the median, 2.25 at most.

| mean r, key in its place | old volume | new volume | change | 95% interval | surfaces that improved |
|---|---|---|---|---|---|
| **`ink_9um`, all 26** | 0.1307 | **0.1898** | **+0.0591** | +0.0524 to +0.0656 | 25 of 26 |
| PHerc. 0009B | 0.1569 | 0.2300 | +0.0731 | +0.0644 to +0.0817 | 18 of 18 |
| PHerc. 0343P | 0.0716 | 0.0991 | +0.0275 | +0.0177 to +0.0371 | 7 of 8 |
| Reader V3, all 26 (described) | 0.4251 | 0.4294 | +0.0043 | −0.0012 to +0.0099 | 17 of 26 |

**One thing reads differently: the sharpness check is now `IN_BETWEEN`.** Making the old volume as sharp as the new still recovers next to nothing, 0.084 of the gain (interval on the change −0.0017 to +0.0093). But the new volume made as soft as the old keeps 0.646 of it, just
under the two thirds the plan asked for; it was 0.677, just over. On 0343P alone it keeps 0.415. So sharpening does not bring the gain to an old volume, and part of the gain does lie in the finest detail of the new one.

**One guard below was too narrow.** It said that errors of position cannot make this gain, and had tried one voxel. The key was off by seven. That error was the same for both volumes, so it lowered both scores and did not make the gain.

**What the gain looks like (added 2026-12-28).** Two crops of 8.3 by 12.4 mm were drawn, from the old volume, the new one and the finer scan (`repro/new_reconstruction/side_by_side.py`). The rule was fixed before looking: of each piece, the
surface whose gain is the median, where the finer scan shows most ink. **Neither volume's `ink_9um` map shows a readable letter in either crop.** Those surfaces score 0.0989 to 0.1577 (0009B) and 0.0341 to 0.0530 (0343P). The gain is one of
agreement over a whole surface, not one the eye sees there. These are the only images of this study that were opened.

*Everything below is as first published, with the key where it was.*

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

**A likely reason, not tested here.** villa's [account of the new method](https://github.com/ScrollPrize/villa/blob/54e1f07ad/foundation/vc_tomography/docs/explained/helical_pair.html), worked out on 0343P, says the sample
rose 0.32% further than the scanner recorded, 3.4 rows in every turn. The old volumes were built from the recorded rise, so each place was put together from X-ray pictures taken at slightly wrong heights.
Such a smear changes from place to place and with direction, and one filter for the whole volume cannot undo it. AndreasHad04 describes the same fault from the shape of the old volumes.

## Moving a surface across: the two volumes are not on the same grid

The arrays have the same shape to within one slice, and still a point can lie up to 20 voxels away: the new volumes are about 0.3% longer in z. A surface or label copied across by position lands in the
wrong place. We fitted a smooth mapping from the CT alone. On the surfaces that were not used to fit it, what is left is:

| piece | depth, median and 95% (layers) | along the sheet, down and across, medians (voxels) |
|---|---|---|
| 0343P | 0.07, 0.27 | 0.34, 0.05 |
| 0009B | 0.09, 0.31 | 0.51, 0.11 |

The coefficients are in the record.

**Someone else's measurements agree.** AndreasHad04 measured where hundreds of places of each scroll lie in the new volumes, by finding small blocks of the scan again, and published them on December 25
([vctomo-align](https://github.com/AndreasHad04/vctomo-align)). Our mapping, fitted before we knew of them, misses them by:

| piece | places | across the sheet, median and 95% (voxels) | in all, median and 95% | with no mapping, median |
|---|---|---|---|---|
| 0343P | 279 | 0.067, 0.270 | 0.304, 0.940 | 7.736 |
| 0009B | 244 | 0.092, 0.331 | 0.560, 1.096 | 11.806 |

**To move your own surfaces or labels, use theirs, not ours.** Their files (HARMOS) cover all 19 pairs of volumes, miss by 0.11 voxels at the median, and follow a fault that no smooth mapping can.
campbelltron1 found the stretch independently too and published matrices for ten of the volumes (villa issue #3139, 2026-12-25). Three other tools do the same job: scroll-relink, scan-bridge and carryover.

## Guards

- **The same path on the old volume gives the old map.** One surface of 0343P, drawn and read by our whole chain from the old volume, matches villa's published map (r 0.9999).
- **Errors of position cannot make this gain.** A whole layer of depth moves the score by at most 0.015, a whole voxel along the sheet by at most 0.0032, and ours are smaller. They could only cost the new arm.
- **The interval counts shared papyrus once.** Several of 0009B's surfaces overlap; cubes of the scan are drawn for all of them together.

## Beside what others found

**keethesh asked it on PHerc. 1447 and also found a gain** ([vctomo-ink](https://github.com/keethesh/vctomo-ink), December 25), against ink labels drawn by people, with two readers that had not been trained on that
scroll: Reader V3 went from AUC 0.827 to 0.839 (+0.012, interval 0.001 to 0.022) and Reader V4 from 0.805 to 0.825 (+0.020, 0.008 to 0.032). The two studies share no papyrus and no answer key. Theirs also
suggests that Reader V3 does gain on a scroll it has not seen, which ours could not test. We have not rerun it.

LynnHenry (villa pull request #3026) asked this on PHerc. 0172 and found no clear difference, with an answer that depended on which volume the labels came from. Here the answer key comes from neither. The volumes differ too:
0172's new one was filtered with a delta/beta of 80, these with 1000, the same as their old ones. The two results do not contradict each other.

## Predictions

1. `ABOUT_THE_SAME` 50%, `NEW_READS_BETTER` 20%: wrong. The layers of the two volumes correlate at 0.94 to 0.98, and I took that to mean the reader would see much the same thing.
2. A small loss for Reader V3: wrong overall (+0.0017), right on 0343P.

## What it means

- **As registered, the new volumes are the ones to read from** with `ink_9um`, or with a reader that has not been trained on the scroll in question.
- **It does not by itself call for reading any scroll again.** `ink_9um` on a new volume is still far below Reader V3 on an old one. What a better reader gains on a scroll it never saw is not measured here.
- **The next question was training, and it has its own answer.** A reader trained from nothing on a new volume also finds more ink than one trained on the old: finding 159, `reports/new_reconstruction_training.md`.

## Limits

- Two pieces, both scanned at 116 keV and 8.64 microns; four of the 13 Grand Prize scrolls were, and the other nine were not.
- The answer key is a model's map of the finer scan, not a transcription.
- `ink_9um` is a weak reader here: 0.17 is still low. The gain is in agreement with the finer scan's ink, not in letters read.
- No image was opened for any of this.
