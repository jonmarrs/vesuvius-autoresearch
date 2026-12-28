# Reader V5 gains little from the new volume of PHerc. 1447, and the test cannot settle it (2026-12-26)

Finding 160. Registration: `docs/preregistration/2026-12-25_reader_v5_on_1447.md`, commit `021af67e`, pushed before the new volume was drawn on these surfaces. Record: `reports/reader_v5_on_1447.json`. The maps stay on
this machine, and no image of one was opened.

**Verdict: `NOT_SETTLED`.** I had given that 40%, and a clear gain 45%.

Findings 158 and 159 showed that villa's new volumes read better with `ink_9um` and teach a fresh reader more. Reader V5 (Domenico Russo, December 22) is the best public reader we know of for these scans, and it learned from old volumes. So
does it gain from the new volume alone, on a scroll it was not trained on? Windings w058 and w060 of PHerc. 1447 have ink labels drawn by people (Youssef Nader's set). The score is the pixel ROC AUC inside their certainty mask.

| pixel ROC AUC | w058, old | w058, new | w060, old | w060, new | mean change | 95% interval |
|---|---|---|---|---|---|---|
| **Reader V5 (registered)** | 0.8776 | 0.8796 | 0.8214 | 0.8339 | **+0.0072** | -0.0025 to +0.0173 |
| Reader V3 (described) | 0.8529 | 0.8634 | 0.7809 | 0.7907 | +0.0101 | -0.0002 to +0.0216 |
| `ink_9um` (described) | 0.6832 | 0.6973 | 0.5645 | 0.6129 | +0.0312 | +0.0151 to +0.0486 |

- **The guard held.** On the published old layers V5 gives 0.8810 and 0.8190 here; its author has 0.8830 and 0.8230. The limit was 0.005.
- **The mapping held.** At places left out of the fit it misses by 0.07 to 0.10 voxels in the median. The limit was 0.5.
- **All three readers score higher on the new volume, on both windings.** Only `ink_9um`, the weakest, does so clearly.
- **Reader V3 repeats keethesh's result** (+0.012, interval 0.001 to 0.022, on four windows of the same two windings; vctomo-ink), here on all of the labels.
- **Smoother maps do not explain it.** With both maps blurred by 4 or 8 pixels V5's change is +0.0075 and +0.0080.
- **The labels favour the old volume.** They were drawn on it.

## Reader V5 turns one of the two windings the wrong way round

*Looked at after the verdict.* Everything above reads the layers in the order that the labels' authors give. V5 also has its own finder for that order, which its command line uses by default. On w058 it picks the opposite order, and it is sure of it.

| on the old volume | V5's score for the right order | for the opposite one | AUC, right order | AUC, opposite order |
|---|---|---|---|---|
| w058 | 0.166 | 0.831 | 0.8776 | 0.4828 |
| w060 | 0.660 | 0.294 | 0.8214 | 0.4870 |

An AUC of 0.5 is chance. The new volume and the published layers give the same picture. By default the command reads one order alone once the two scores differ by 0.12, so on w058 it would save only the map that holds nothing. **Until that is changed, run
Reader V5 with `--direction both`** and keep the map that shows writing. Its author reports 13 right
choices out of 13, on pages the benchmark does not name, so this may be rare.

## What it means

- **For reading, use the new volume with V5 too.** It scored no worse on either winding (moderate confidence that it helps, low confidence in how much).
- **The reader matters more than the volume here.** V5 on the old volume (mean 0.850) beats Reader V3 on the new one (0.827).
- **The bar for a tuned reader is V5 on the new volume, 0.857.** Finding 161 (`docs/preregistration/2026-12-26_tuned_reader.md`) tunes V5 on new volumes and tests it here.

## Limits

- Two windings with 57 labelled squares of 512 pixels. The interval is about 0.01 to each side, so a gain this small could not have been shown.
- **The w058 mesh leaves the sheet in one stretch, and no label lies there** (added 2026-12-28). villa issue #3076 (mrluker) places it in rows 30 to 219, columns 250 to 360 of the mesh. The labels lie in columns 34 to 222, so none of the 3,862,224 labelled pixels is in it, and no score here changes.
- One scroll, at one energy. No other place with ink labels drawn by people was tested.
- Our 31 layers sit half a layer from the published 24. That alone moves V5's score by -0.003 and +0.002.
