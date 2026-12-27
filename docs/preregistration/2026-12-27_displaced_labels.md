# Amendment: the ink labels of findings 158, 159 and 161 were 7 pixels out of place

**Written 2026-12-27, before any map of a new volume was scored against a label in its right place, and before any tuned reader had read PHerc. 1447 or winding w047.** It amends `2026-12-25_new_reconstruction_ink.md`,
`2026-12-25_new_reconstruction_equal_training.md` and `2026-12-26_tuned_reader.md`.

## What was wrong

All three use villa's ink maps of a finer scan as answer key or labels, shrunk to the size of the coarse canvas. villa's program that carried a surface to the finer scan did not keep node 0 on node 0 (villa issue #2243, evilaliv3, October 2026),
so a map that is only shrunk lies 10 (1 - 1/k) pixels too far down and to the right. We had not read that issue. On December 26 finding 161 was stopped by hand for this, after two of its six runs.

Solved from the two published meshes of each surface (`place_label.py fit`), the displacement is **7.2 to 7.6 pixels in rows and in columns on all 57 surfaces**, about 63 to 70 microns each way. With it the meshes fit to a median of 0.11 voxels or
better on every surface; with none they miss by 0.4 to 2.4.

**Finding 160 is not affected.** Its labels were drawn by people. With the old volume and Reader V5 as released, w058's labels score highest where they are (AUC 0.8776, against 0.8753 and 0.8762 when moved 4 pixels either way).

## What was already seen

Old-volume maps only, on 6 of the 26 surfaces, r with the key moved up and left by 0, 4, 7 and 10 pixels:

| | 0 | 4 | 7 | 10 |
|---|---|---|---|---|
| `ink_9um`, 0009B | 0.1124 | 0.1212 | 0.1245 | 0.1255 |
| `ink_9um`, 0343P | 0.0490 | 0.0558 | 0.0596 | 0.0621 |
| Reader V3, 0009B | 0.3889 | 0.3953 | 0.3917 | 0.3817 |
| Reader V3, 0343P | 0.4274 | 0.4295 | 0.4231 | 0.4102 |

`ink_9um` agrees with the solved place. Reader V3 agrees best with one about half way, which is what a reader would do that had itself learned from displaced labels.

## What is done

The labels are made again in the solved place (`place_label.py make`), each checked against the CT of the finer scan (`check`). Everything else, programs, maps, layers, rules and lines, is as registered; `place_label.py root` makes a data folder that differs
from the first only in its labels. **The place comes from the meshes alone and is not adjusted to any reader.** Both numbers, with the key as it was and in its place, are reported for each finding, and the corrected one is the finding.

1. **Finding 158, scored again** from the maps that exist. Same score, same table of verdicts.
2. **Finding 159, trained again**, all 12 runs, because its readers learned from displaced labels; same seeds, 15,000 steps, same table. Its first 12 runs' maps are also scored against the key in its place, described only.
3. **Finding 161, from the start.** The pilot of five readings is repeated on the old arm with seed 0, and the same rule chooses (its first choice, 1e-4 for 10,000 steps, was made on displaced labels). The choice is written below and pushed before the
   six runs. The two runs that were finished are not used and their readers read nothing. The rules, tests, verdicts and the single reading of the test places stand.

## What I expect

- Finding 158: `NEW_READS_BETTER` again 95%. The key moves for both volumes alike.
- Finding 159: `NEW_TEACHES_MORE` again 88%.
- Finding 161, question 1 (tuned on new against V5): `FIRST_READS_BETTER` 40%, `NOT_SETTLED` 35%, `SECOND_READS_BETTER` 13%, `ABOUT_THE_SAME` 12%. A little better than before: the labels no longer teach an offset that the test does not have. Question 2: `FIRST_READS_BETTER` 40%, `NOT_SETTLED` 45%.

If a verdict of finding 158 or 159 changes, the merged report is corrected at its top, and `docs/RESEARCH_STRATEGY.md` with it.

## The choice for finding 161

**Added 2026-12-27 after the five new readings and before any of the six runs: rate 1e-4, 10,000 steps, the same as the first time.** AUC on w035, old volume, seed 0, with the labels in their place:

| rate | steps | AUC on w035 | AUC in the first pilot, labels displaced |
|---|---|---|---|
| V5 as released | | 0.8941 | 0.8885 |
| 1e-5 | 4,000 | 0.8936 | 0.8857 |
| 3e-5 | 4,000 | 0.8968 | 0.8881 |
| 1e-4 | 4,000 | 0.9041 | 0.8936 |
| **1e-4** | **10,000** | **0.9159** | **0.9048** |

The two columns differ in training labels and in answer key, so their difference is not a gain from better training. As before, the best setting is the highest rate and the longest run that were tried, nothing more is tried, and the rise of 0.0218 is
measured on a scroll the tuning trains on: it does not say that PHerc. 1447 will be read better.
