# A reader trained from nothing on villa's new volumes finds more ink on papyrus it never saw (2026-12-25)

**Corrected on 2026-12-28: all 12 readers were trained again, on ink labels in their right place. The verdict stands, `NEW_TEACHES_MORE`, and the gain is larger.** The first 12 had learned from labels 7.2 to 7.6 pixels too far down and to the right, and
were scored against the same ones (villa issue #2243, as in `reports/new_reconstruction_ink.md`). Everything else was kept: programs, layers, seeds, 15,000 steps, score and rule (`docs/preregistration/2026-12-27_displaced_labels.md`, commit `fb8b1d24`,
pushed before the new runs). I had given this verdict 88%. **The table here is the finding.**

| mean r with the finer scan's ink, on unseen papyrus | trained on and reading the old volume | trained on and reading the new volume | change | interval, other papyrus | interval, other training runs |
|---|---|---|---|---|---|
| **PHerc. 0009B (registered)** | 0.3916 | **0.4436** | **+0.0520** | +0.0458 to +0.0573 | +0.0416 to +0.0624 |
| PHerc. 0343P (described) | 0.1957 | 0.2312 | +0.0355 | +0.0263 to +0.0444 | +0.0256 to +0.0454 |

The gain on 0009B is 13% of the old score. As before, all 36 of its parts improved in all three seeds, and in each half the weakest run on the new volume beats the strongest on the old. The six pairs of runs gained between 0.0353 and 0.0618.

| 0009B, mean r of the three seeds | old | new |
|---|---|---|
| trained low, scored high | 0.3787, 0.3760, 0.3725 | 0.4395, 0.4230, 0.4342 |
| trained high, scored low | 0.3991, 0.4156, 0.4075 | 0.4550, 0.4509, 0.4589 |

**On 0343P the gain is less uneven than it was.** 15 of its 16 parts improved (14 before). It still leans on `20250511003658`, which gained 0.068 and 0.116, but without that surface the mean gain is now 0.027, where it was 0.017.

**The gap in training loss still does not close:** 0.0083 in steps 2,000 to 4,000, 0.0086 in steps 6,000 to 9,000, 0.0086 in the last 3,000.

**How much was the key, and how much the training?** The first readers' own maps, scored against the key in its place (described, not the registered number), give a gain between the two. So on 0009B about a quarter of the rise from +0.0427 to +0.0520 is the key and the rest came with the new training. Six pairs cannot settle whether that rest is more than the difference between one set of runs and another:

| mean r, key in its place, readers trained on displaced labels | old volume | new volume | change | interval, other papyrus | interval, other training runs |
|---|---|---|---|---|---|
| **PHerc. 0009B** | 0.3848 | 0.4300 | +0.0452 | +0.0388 to +0.0511 | +0.0392 to +0.0513 |
| PHerc. 0343P | 0.1933 | 0.2189 | +0.0256 | +0.0163 to +0.0343 | +0.0160 to +0.0352 |

What is said under "What it means" and "Limits" below holds for the new runs too.

*Everything below is as first published, from the readers trained on displaced labels.*

Finding 159, the registered follow-up to finding 158 (`reports/new_reconstruction_ink.md`). Registration: `docs/preregistration/2026-12-25_new_reconstruction_equal_training.md`, commit `2ce6a4c1`,
pushed before any network was trained on a new volume. Record: `reports/new_reconstruction_training.json`. The maps stay on this machine and the weights were not kept.

**Verdict: `NEW_TEACHES_MORE`.** I had given that 50%.

Finding 158 showed that a reader which already exists reads better from the new volumes. That could have been one reader's taste in images. So here two sets of readers were trained in the same way from random
weights, one on the old volume of PHerc. 0009B and one on the new. In each pair the starting weights, crops, order, flips, labels and 15,000 steps were the same; only the CT differed. Each reader was scored on the half
of 0009B it had not trained on, against villa's ink map of a separate, finer scan.

| mean r with the finer scan's ink, on unseen papyrus | trained on and reading the old volume | trained on and reading the new volume | change | interval, other papyrus | interval, other training runs |
|---|---|---|---|---|---|
| **PHerc. 0009B (registered)** | 0.3665 | **0.4091** | **+0.0427** | +0.0360 to +0.0484 | +0.0372 to +0.0481 |
| PHerc. 0343P (described) | 0.1804 | 0.2054 | +0.0250 | +0.0158 to +0.0342 | +0.0147 to +0.0353 |

The rule needed +0.02 with both intervals above 0. The gain on 0009B is 12% of the old score.

**It is the same everywhere on 0009B.** All 36 scored parts of its 18 surfaces improved, in all three seeds. The six pairs of runs gained between 0.0365 and 0.0510.

| 0009B, mean r of the three seeds | old | new |
|---|---|---|
| trained low, scored high | 0.3555, 0.3612, 0.3507 | 0.4005, 0.4011, 0.4017 |
| trained high, scored low | 0.3667, 0.3786, 0.3862 | 0.4032, 0.4228, 0.4254 |

In each half the weakest run on the new volume beats the strongest on the old.

**On 0343P the gain is real but uneven.** No run trained on that piece, so both readers are weak there. 14 of its 16 parts improved, but one surface, `20250511003658`, gained 0.068 and 0.100, and without it the mean gain is
0.017.

## Is it only that the new volume is quicker to learn from?

*Looked at after the verdict.* The registration warned that 15,000 steps may not be the end of the climb, so a reader on the old volume might catch up with more. There is no sign of it. The gap in training loss between the
arms opens in the first 2,000 steps and then stays: 0.0077 in steps 2,000 to 4,000, 0.0077 in steps 6,000 to 9,000, 0.0075 in the last 3,000. That is the loss on the training half; scores on unseen papyrus were taken only
at the end. Much longer training is not tested.

## What it means

- **Readers for these scans should be trained on the new volumes, and read from them** (high confidence for 0009B, moderate for other scrolls scanned the same way).
- **Together with finding 158, this points to better ink signal in the new volumes themselves** (moderate to high confidence). Sharpening the old one did not recover the gain, and neither did letting a network learn its own
  filters from it.
- **These readers are not for use.** They learned from half of one piece, to compare two volumes. Reader V3 was trained on far more.
- **The next step it supports** is a reader trained on the new volumes of several scrolls and tested on a scroll that none of the readers has seen.

## Limits

- One piece decides the verdict, at 116 keV and 8.64 microns. Other energies and voxel sizes are not tested.
- Six pairs of runs, in two halves of one piece, are few. The interval over training runs treats them as separate draws.
- The labels are a model's map of the finer scan, not a transcription, and the same kind of map is the answer key.
- The old layers are villa's own, the new ones were drawn by our code. On the old volume the two agree (r 0.9999 between the maps read from them, finding 158).
- One network and one recipe. The number of steps was chosen on the old volume, which can only have favoured it.
- No image was opened for any of this.
