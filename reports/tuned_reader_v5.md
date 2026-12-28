# Tuning Reader V5 on villa's new volumes made it read an unseen scroll worse (2026-12-28)

Finding 161. Registration: `docs/preregistration/2026-12-26_tuned_reader.md`, commit `a12a16fb`, amended in `docs/preregistration/2026-12-27_displaced_labels.md` (commit `fb8b1d24`, labels put in their place) and with the settings chosen in
commit `dea475b6`, all pushed before any tuned reader had read a test place. Record: `reports/tuned_reader_v5.json`. The maps and weights stay on this machine, and no image of a map was opened.

**Verdict on question 1, is the tuned reader better than V5 as released: `SECOND_READS_BETTER`. No, it is worse.** I had given that 13%, and a gain 40%.

**Verdict on question 2, does tuning on the new CT beat the same tuning on the old: `NOT_SETTLED`.** I had given that 45%.

Reader V5 (Domenico Russo, December 22) is the best public reader we know of for these scans. We tuned it for 10,000 steps on 55 surfaces of PHerc. 0009B, 0343P, 0139 and 0814, three times on villa's new volumes and three times on the old ones. The labels were villa's ink maps of finer
scans. The test is two windings of PHerc. 1447, a scroll that neither V5 nor the tuning was trained on, with ink labels drawn by people.

| PHerc. 1447, pixel ROC AUC | w058 | w060 | mean change | 95% interval | verdict |
|---|---|---|---|---|---|
| V5 as released, new volume | 0.8796 | 0.8339 | | | |
| tuned on new, reads new (three runs) | 0.8535, 0.8562, 0.8483 | 0.7948, 0.7886, 0.7908 | | | |
| tuned on old, reads old (three runs) | 0.8616, 0.8545, 0.8585 | 0.7999, 0.7989, 0.7974 | | | |
| **tuned on new less V5 (question 1)** | -0.0269 | -0.0425 | **-0.0347** | -0.0525 to -0.0175 | `SECOND_READS_BETTER` |
| **tuned on new less tuned on old (question 2)** | -0.0055 | -0.0073 | **-0.0064** | -0.0172 to +0.0038 | `NOT_SETTLED` |
| tuned on old less V5, both on old (described) | -0.0194 | -0.0227 | -0.0210 | -0.0393 to -0.0039 | `SECOND_READS_BETTER` |

All six tuned readers score below V5 on both windings, on either volume. So the harm comes from the tuning, not from the new CT.

## On a scroll it was tuned on, the same tuning helps

Winding w047 of PHerc. 0139 was kept out of the tuning, but other windings of that scroll were in it, and its answer key is the same kind of label: villa's map of a finer scan. This was registered as described only.

| w047, pixel ROC AUC | reads the old volume | reads the new volume |
|---|---|---|
| V5 as released | 0.8841 | 0.9271 |
| tuned on the same volume (three runs) | 0.8997, 0.9017, 0.8999 | 0.9400, 0.9402, 0.9387 |

Tuned on new less V5 is +0.0125 there (+0.0071 to +0.0179). So the tuning worked as training. What it learned did not carry over to PHerc. 1447.

**V5 as released also gains from the new volume on w047**, 0.8841 to 0.9271, with no tuning. No interval was planned or made for that number, and the key is a model's map.

## What does not explain it

- **Not the sharpness of the maps** (looked at after the verdict). With every map blurred by 4 or 8 pixels the change on question 1 is -0.0331 and -0.0308, and both intervals stay below 0.
- **Not one bad run.** The three runs lie within 0.008 of each other on each winding.
- **Not the order of the layers.** Everything here reads them in the order that the labels' authors give. V5's own finder still picks the wrong order on w058, as finding 160 reported, and tuning did not change that.

Two explanations are left, and this test cannot tell them apart: PHerc. 1447 is another scroll, or its labels are of another kind. The registration named the second as the main risk, that tuning on a model's maps teaches V5 the look of those maps at the cost of what it knew.

## The two averaged readers

Described after the verdicts, as registered. Both read the new volume.

| less V5 as released | PHerc. 1447 | 95% interval | w047 | 95% interval |
|---|---|---|---|---|
| mean of the three tuned readers | -0.0299 | -0.0463 to -0.0141 | +0.0137 | +0.0086 to +0.0190 |
| mean of that and V5 | -0.0085 | -0.0217 to +0.0046 | +0.0118 | +0.0081 to +0.0156 |

Going half the way back to V5 undoes most of the harm and keeps most of the gain on w047. It is still not better than V5 on the scroll that counts.

## What it means

- **Use Reader V5 as released, on the new volume** (high confidence against these tuned readers, on PHerc. 1447). I do not recommend releasing any of them.
- **A gain on a scroll that the tuning trains on says nothing about a new scroll.** The settings were chosen on w035 of PHerc. 0139, where the best setting gained 0.0218. It was also the highest rate and the longest run tried, the one that moves V5 furthest.
  A later attempt should choose its settings on a scroll that is left out of the tuning.
- **It does not contradict findings 158 and 159.** They compare the two volumes. Here the tuning costs more than any difference between the volumes.

## Limits

- One test scroll, two windings, 57 labelled squares of 512 pixels, three runs in each arm.
- **The w058 mesh leaves the sheet in one stretch, and no label lies there** (added 2026-12-28). villa issue #3076 (mrluker) places it in rows 30 to 219, columns 250 to 360 of the mesh. The labels lie in columns 34 to 222, so none of the 3,862,224 labelled pixels is in it, and no score here changes.
- One recipe. A gentler one, one with labels drawn by people, or one that holds on to V5's weights was not tried.
- The labels of PHerc. 1447 were drawn on the old volume.
