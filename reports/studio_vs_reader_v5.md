# Reader V5 finds hand-labelled ink better than Studio, the reader of our band reads (2026-12-28)

Finding 162. Registration: `docs/preregistration/2026-12-28_studio_vs_reader_v5.md`, commit `cfddf810`, pushed before Studio read any part of PHerc. 1447 here. Record: `reports/studio_vs_reader_v5.json`. The maps stay on this machine, and no image of one was opened.

**Verdict on question 1, which reader on the new volume: `FIRST_READS_BETTER`. Reader V5, by 0.031.** I had given that 62%.

**On the old volume, question 2: the same, by 0.028.** I had given that 65%. **Question 3, does Studio gain from the new volume: `NOT_SETTLED`** (55%).

Studio (paranke) won PHerc. 211's First Letters prize, and its maps are the ones our band reads put in front of the owner. Reader V5 (Domenico Russo) came out after those reads. PHerc. 1447 is in neither reader's training data, by their authors' lists, and two of its windings have ink labels that people refined by hand.

| pixel ROC AUC | w058 | w060 | mean change | 95% interval | verdict |
|---|---|---|---|---|---|
| Reader V5, new volume | 0.8796 | 0.8339 | | | |
| Studio, new volume | 0.8598 | 0.7920 | | | |
| Reader V5, old volume | 0.8776 | 0.8214 | | | |
| Studio, old volume | 0.8542 | 0.7893 | | | |
| **V5 less Studio, new volume (question 1)** | +0.0198 | +0.0419 | **+0.0308** | +0.0160 to +0.0473 | `FIRST_READS_BETTER` |
| **V5 less Studio, old volume (question 2)** | +0.0234 | +0.0321 | **+0.0278** | +0.0094 to +0.0469 | `FIRST_READS_BETTER` |
| **Studio, new less old (question 3)** | +0.0056 | +0.0027 | **+0.0041** | -0.0057 to +0.0131 | `NOT_SETTLED` |

- **Not smoothness.** With both maps blurred by 4 or 8 pixels, question 1 gives +0.0306 and +0.0306.
- **Not the layer order.** On the old volume Studio scores 0.8542 and 0.7893 in one order and is at chance in the other (0.4856 and 0.5037). The order that reads is used throughout.
- **Averaging the two readers does not help.** The mean of both maps, less Reader V5 alone, is -0.0040 (-0.0117 to +0.0031).
- **Reader V3 is about level with Studio here** (finding 160: 0.8529 and 0.7809 on the old volume). They were not compared by an interval.

## What it means

- **A new read of our bands should use Reader V5** (high confidence on this scroll, moderate for the others). Most of the gain is the reader. The new volume adds a little, and neither reader shows that it helps on this scroll beyond doubt.
- **Our earlier reads are not wrong, but they were made with the weaker reader.** Letters that Studio left out may show in Reader V5's maps. How likely that is, this test cannot say.
- **The proposal, for the owner:** read PHerc. 0125, 0191, 0257 and 0813 again with Reader V5 from the new volumes. Their surfaces are still on this machine, so no fit is needed. Each scroll needs its surfaces carried to the new volume, drawn and read. It needs its own
  registration, and both layer orders, because Reader V5's own finder chose the wrong one on w058 (finding 160).

## Limits

- One scroll and two windings, at 116 keV and 8.64 microns. The four scrolls of the proposal were scanned at 113 keV and 9.36 microns, which is the setup of PHerc. 211, where Studio did well.
- The surfaces here were edited by hand. Ours come from a fit and lie a few voxels off the sheet in places. Which reader copes better with that was not tested.
- The AUC ranks pixels. It does not say whether a person can read the letters, and Reader V5 marks more blank papyrus as ink than Reader V3 on one page of its author's (8.8% against 5.6%).
- The labels were refined over another reader's predictions, and drawn on the old volume.
