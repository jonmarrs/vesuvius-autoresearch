# Pre-registration: which reader for the scrolls we have read, Studio or Reader V5?

**Written 2026-12-28, before Studio read any part of PHerc. 1447 here.** Finding 162.

## The question

Our band reads of PHerc. 0125, 0191, 0257, 0358, 0800, 0813 and 0826 give the owner Studio's maps to look at (paranke; the reader that won PHerc. 211's First Letters prize). Reader V5 (Domenico Russo) came out on December 22, after all of them.
villa has since published new volumes of five of those scrolls. Four are still on the Grand Prize list: 0125, 0191, 0257 and 0813 (0358 has its award). **If they are read again, which of the two readers should do it, and from which volume?**

Agreement with the winning map at PHerc. 211 or 0358 cannot say. Those maps were made by readers from the old volumes, so they favour the reader and the volume that made them. PHerc. 1447 has ink labels that people refined by hand.

## Why the test is fair to both

- **Neither reader was trained on PHerc. 1447.** Reader V5's README names it as never used. Studio's model card (`paranke/vesuvius-studio-multiscroll-cpt-20261023`, revision `850062aa`) lists its training scrolls: PHerc. 0814, 0841, 0009B, Paris 4, 0172, 0139, 1667, 0500P2,
  0343P, PHercMAN5 and fragments. 1447 is not among them.
- **Grey levels.** Studio takes raw grey levels and Reader V5 evens them out itself. In the labelled parts the two volumes are alike: mean 96.5 and 90.8 on w058, 93.8 and 88.0 on w060, and at most 0.3% above 200, where Studio cuts. So both are read as they are.
- **The surface.** villa issue #3076 (mrluker) reports that w058's mesh leaves the sheet in rows 30 to 219, columns 250 to 360 of its grid. No labelled pixel lies there: the labels are in columns 34 to 222. The void that the issue places at z 13,626 falls inside that stretch on our copy of the mesh, 1.3 voxels
  from one of its nodes, so the two grids are the same.

## What is read

| | |
|---|---|
| papyrus | windings w058 and w060, the old volume and the new; the layers of finding 160, not drawn again |
| Reader V5 | its maps of finding 160, not made again: AUC 0.8495 on the old volume, 0.8567 on the new |
| Studio | `studio-softloss-20261023-ema`, the winner's `inference.py`, stride 64 with Hann blending, bfloat16, as in our band reads. Batch 8 in place of 32, which changed one of our maps by at most 0.0031 (finding 157) |
| Studio's planes | 16 layers from 8 on one side of the surface to 7 on the other, as in finding 124 |
| layer order | both orders are read. The one with the higher mean AUC on the old volume is used throughout. This can only favour Studio, and by little: the wrong order reads at chance |
| score | pixel ROC AUC inside the certainty mask, as in findings 160 and 161, mean of the two windings; 95% interval from 4,000 draws of squares of 512 pixels within each winding |

## The verdicts

1. **Which reader, on the new volume?** Reader V5 less Studio.
2. **Which reader, on the old volume?** Reader V5 less Studio.
3. **Does Studio gain from the new volume?** Studio on new less Studio on old.

| verdict, for each | when |
|---|---|
| `FIRST_READS_BETTER` | the change is at least 0.01 and the interval lies above 0 |
| `SECOND_READS_BETTER` | the change is at most -0.01 and the interval lies below 0 |
| `ABOUT_THE_SAME` | the whole interval lies within 0.01 of 0 |
| `NOT_SETTLED` | anything else |

**Expected** (guesses, for the record): question 1, `FIRST_READS_BETTER` 62%, `NOT_SETTLED` 20%, `SECOND_READS_BETTER` 13%, `ABOUT_THE_SAME` 5%. Question 2, `FIRST_READS_BETTER` 65%. Question 3, `NOT_SETTLED` 55%, `FIRST_READS_BETTER` 35%.

**Beside them, no verdict:** each winding; both layer orders; both maps blurred by 4 and 8 pixels, since Studio's windows are averaged and a smoother map can gain by that alone; and the mean of the two readers' maps (each turned into ranks) against Reader V5, on the new volume.

## What follows

- **Question 1 `FIRST_READS_BETTER`:** I propose to the owner that PHerc. 0125, 0191, 0257 and 0813 are read again with Reader V5 from the new volumes.
- **`SECOND_READS_BETTER`:** the same with Studio, from the new volumes only if question 3 is not `SECOND_READS_BETTER`.
- **Otherwise:** a new read has to earn its place by the volume alone, and I say so.

Any new read has its own registration and needs the owner's yes. What it finds stays private under the prize rules.

## Limits known now

- One scroll and two windings, at 116 keV and 8.64 microns. Four of the scrolls we read were scanned at 113 keV and 9.36 microns.
- The AUC ranks pixels. It does not say whether a person can read the letters.
- The labels were refined over the predictions of another reader (Youssef Nader's), and drawn on the old volume.

## Rules

- Everything is scored once, after all eight readings exist. No image of a map is opened before.
- If a reading fails it is made again with the same settings.
- Studio's and Reader V5's maps (CC BY-NC 4.0) stay on this machine.
