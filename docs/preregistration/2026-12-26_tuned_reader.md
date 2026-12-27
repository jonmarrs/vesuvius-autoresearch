# Pre-registration: does Reader V5 read better after tuning on the new reconstructions?

**Written 2026-12-26, before any tuning.** Finding 161, the step that findings 158 to 160 led to.

## The question

Reader V5 (Domenico Russo, 2026-12-22) is the best public reader we know of for 8 to 9.4 micron scans. It learned from the old volumes. **If it is tuned on villa's new volumes, does it read a scroll it has never seen better than it
does as released?** And if so, **is it the new CT that helps, or would the same tuning on the old volumes do as much?**

## What is known already

- Finding 159: a reader trained from nothing on a new volume finds more ink than one trained on the old (mean r 0.3665 to 0.4091 on PHerc. 0009B).
- Finding 160, scored today: V5 as released gives a mean AUC of 0.8495 on the old volume of PHerc. 1447 and 0.8567 on the new, a change of +0.0072 (-0.0025 to +0.0173, `NOT_SETTLED`). **So the bar is 0.8567.** Its interval of about 0.01 to
  each side is also what this test can resolve.
- Nothing tuned has read either test place.

## What is compared

| | |
|---|---|
| start | `reader-v5.pt` as released (sha256 `f0b95b10...`, code `6b9b3d21`) |
| arm "new" | tuned on the new volumes, reads the new volume |
| arm "old" | the same seed, crops, order, turns, labels and steps, on the old volumes; reads the old volume |
| papyrus | 55 surfaces: finding 158's 26 of PHerc. 0009B and 0343P; PHerc. 0139, the 17 odd windings from w023 to w059 without w035 and w047 (731 cm²); PHerc. 0814, the 12 surfaces of at least 10 cm² (455 cm²) |
| labels | villa's ink maps of the separate finer scans (2.2 or 2.4 microns): ink from 128, blank to 64, the rest left out |
| surfaces in the new volumes | findings 158 and 159's own for PHerc. 0009B and 0343P; for PHerc. 0139 and 0814 the moved meshes AndreasHad04 publishes (vctomo-align `a257f104`), used as data; each is checked by matching layers old to new |
| tuning | all weights, AdamW, 200 warm-up steps then a cosine to zero, BCE and Dice on the sure pixels, crops of 384 pixels, two a step, half of the crops with ink, depth shifted by up to 2 layers, turns and mirrors; the running mean of the weights is kept |
| runs | seeds 1, 2, 3 in each arm |

V5 has already trained on PHerc. 0009B, 0139 and 0814, with old volumes and labels drawn by hand. So the arm "new" mostly shows it known writing in a new kind of CT.

## How the settings are chosen

On the **old** arm only, with seed 0, by the AUC on winding **w035** of PHerc. 0139 (in no training set here): rates of 1e-5, 3e-5 and 1e-4 for 4,000 steps, then the best of them for 10,000. The highest AUC wins; within 0.002 of it, the shorter run,
then the lower rate. Choosing on the old arm can only favour the old arm. The choice is added to this file, and pushed, before the six runs start.

**The choice, added 2026-12-26 after these five readings and before any of the six runs: rate 1e-4, 10,000 steps.** AUC on w035, old volume, seed 0:

| rate | steps | AUC on w035 |
|---|---|---|
| V5 as released | | 0.8885 |
| 1e-5 | 4,000 | 0.8857 |
| 3e-5 | 4,000 | 0.8881 |
| 1e-4 | 4,000 | 0.8936 |
| **1e-4** | **10,000** | **0.9048** |

The best setting is the highest rate and the longest run that were tried, so a better one may lie beyond them. The rule stands: nothing more is tried. These labels are villa's map of the finer scan on a scroll the tuning trains on, so the
rise of 0.0163 says that tuning does something, not that PHerc. 1447 will be read better.

**Two checks of the training papyrus, also added before any of the six runs.** Neither changed anything.

- *Layer order.* The labels say where ink is, not which way the layers run, and a stack the wrong way round would teach V5 nothing true. V5 as released read up to 24 crops of each of the 55 surfaces both ways (`layer_order.py`, old volumes). As stored it scores
  higher on all 55: median AUC 0.80, against 0.55 with the layers turned round. The closest is 0.711 against 0.662.
- *Scale.* villa issue #3153 (daskaersan, 2026-12-26) finds six segments of PHerc. 0814 whose layers are 3.9 times too coarse. None of them is used here. Every surface used, and both test windings, has 0.99 to 1.01 voxels to a pixel.

## The number and the verdicts

**PHerc. 1447, windings w058 and w060**, people's ink labels, pixel ROC AUC inside the certainty mask, exactly as finding 160 scored it: V5's author did not train on that scroll, and neither do we. Each number is a mean over the two
windings and the three runs. Its 95% interval draws squares of 512 pixels within each winding together with the training runs, 4,000 times; runs with the same seed stay paired.

1. **Is the tuned reader better?** Tuned on new, reading new, less V5 as released on the volume it reads best (the new one, 0.8567).
2. **Is it the new CT?** Tuned on new, reading new, less tuned on old, reading old.

| verdict, for each | when |
|---|---|
| `FIRST_READS_BETTER` | the change is at least 0.01 and the interval lies above 0 |
| `SECOND_READS_BETTER` | the change is at most -0.01 and the interval lies below 0 |
| `ABOUT_THE_SAME` | the whole interval lies within 0.01 of 0 |
| `NOT_SETTLED` | anything else |

**Expected** (guesses, for the record): question 1, `FIRST_READS_BETTER` 35%, `NOT_SETTLED` 35%, `SECOND_READS_BETTER` 20%, `ABOUT_THE_SAME` 10%. Question 2, `FIRST_READS_BETTER` 40%, `NOT_SETTLED` 45%.
The main risk is the labels: they are a model's maps of finer scans, and 1447's are drawn by people. Tuning may teach V5 the look of the maps at the cost of what it knew.

**Beside it, no verdict:** winding w047 of PHerc. 0139, which V5's author also held out, against villa's map of the finer scan (same scroll as the training papyrus, and the same kind of label, so it says less); the old arm against V5; each run; how V5's own layer-order finder
behaves after tuning, since nothing in the tuning looks after it.

**Described after the verdicts:** the mean of the three new-arm runs' weights, and the mean of that with V5's own. If a reader is ever offered to others, it is one of these two or none, and the report says how it was picked.

## Rules

- PHerc. 1447 and w047 are read once, after all six runs exist. Nothing is chosen on them.
- No image of a map is opened.
- If a run fails, it is run again with the same seed and settings. If the surfaces of the new volumes miss by more than 0.5 voxels in the median anywhere, that surface leaves both arms.
- Weights tuned from V5 stay under CC BY-NC 4.0 and name its author. Whether to release any is the owner's decision.
