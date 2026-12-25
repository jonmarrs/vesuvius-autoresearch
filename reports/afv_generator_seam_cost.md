# What did the extra stitching time buy on the same cubes?

December 25, 2026 · Villa #2711 · Secondary analysis of finding 140, addendum 10

**All 18 cubes gained whole crossings. Three also gained a switching
path.** On the eight Scroll 3 cubes the reviewed trim took an extra
356.5 seconds for a net increase of 133 whole crossings. That works
out to 2.68 extra seconds per net additional whole crossing. A user
reusing predictions pays the extra processing time even on cubes
where switching increases.

## Same inputs, with and without trimming

Read each arrow from untrimmed to the reviewed 0.8-voxel line. The
first four measurements are totals. The next two count cubes with
more whole crossings, then the subset with no increase in switching
paths. Both use all cubes in that row as the denominator.

| Scrolls, size | Seconds | Whole | Lost | Switches | More whole | Also no more switches | s/net gain | Drop one (s) | Undefined drops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 580.3 → 936.8 | 853 → 986 | 172 → 155 | 77 → 79 | 8/8 | 6/8 | 2.68 | 2.44–3.09 | 0 |
| 1 and 5, 512³ | 263.7 → 404.9 | 374 → 430 | 58 → 51 | 21 → 22 | 4/4 | 3/4 | 2.52 | 2.31–2.91 | 0 |
| 1 and 5, 256³ | 81.6 → 135.7 | 199 → 214 | 26 → 25 | 4 → 4 | 6/6 | 6/6 | 3.61 | 3.12–4.01 | 0 |

The [registered prediction](../docs/preregistration/2026-12-25_seam_cost.md)
held for both 512³ groups. Removing any one cube left a positive net
gain. The 256³ group also passed that check. We made no prediction
for it. The ranges show how the pooled cost changes when omitting
each cube in turn. They measure sensitivity to cube choice. We have
only one timing per arm per cube, with main first, rounded to 0.1 s.

## What counts as a gain?

* The [reference](../scripts/afv_generator_join_line.py) comes from
  single-block predictions. At a block face, one output of the same
  family must cover at least 95% of the samples within two voxels
  over a window extending 40 voxels each way along the reference.
  A [lost crossing](../scripts/afv_generator_block_seams.py) has
  less than 80% coverage even pooling outputs. The remainder are broken.
* A [switch](../scripts/afv_generator_join_identity_gate.py) counts
  one written path that follows at least two hand traces for runs of
  15 samples or more each. We cannot assign these warnings to
  particular crossing gains from the totals. Unchanged counts can
  hide changes in which paths switch.
* For each row, divide extra seconds by the net change in whole
  crossings. A zero or negative denominator leaves the ratio undefined.
  The same output can cover several windows. The difference in totals
  cannot identify individual repairs, distinct fibers or correct
  sheet assignments.

## How much did lost crossings fall?

On Scroll 3, 1,304 reference windows were scored in each arm.
The net gain of 133 whole crossings balances 116 fewer broken windows
and 17 fewer lost windows. The same extra 356.5 seconds therefore cost
20.97 seconds per net reduction of one lost window. Do not add this
to the cost per whole crossing. We cannot tell which windows changed
category or how many previously covered windows became lost.

| Scrolls, size | Windows | Broken | Net fewer lost | Fewer / tied / more lost | s/net fewer lost | Drop one (s) | Undefined drops |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 1304 | 279 → 163 | 17 | 8 / 0 / 0 | 20.97 | 20.09–22.21 | 0 |
| 1 and 5, 512³ | 603 | 171 → 122 | 7 | 4 / 0 / 0 | 20.17 | 16.47–24.74 | 0 |
| 1 and 5, 256³ | 307 | 82 → 68 | 1 | 1 / 5 / 0 | 54.10 | 40.10–49.00 | 1 |

The [registered check](../docs/preregistration/2026-12-25_seam_losses.md)
compares losses per cube. Both 512³ groups had fewer losses on every
cube and retained a net reduction after every single omission. On
256³ cubes, all six gained whole crossings but five tied on losses.
Omitting the sole improving cube left no net reduction, so that ratio
is undefined. The range includes only defined omissions. These single
timings cannot establish a difference in efficiency between cube sizes.

## Which windows became whole?

**At least 16 broken windows on Scroll 3 became whole.** The saved
counts allow zero previously lost windows to have become whole.
They also allow new losses in every group despite the net improvement.
The extra seconds per net gain cannot be read as time per repair.

| Scrolls, size | Lost → whole | Broken → whole | No longer whole | Newly lost |
|---|---:|---:|---:|---:|
| 3, 512³ | 0–172 | 16–279 | 0–318 | 0–155 |
| 1 and 5, 512³ | 0–58 | 10–171 | 0–173 | 0–51 |
| 1 and 5, 256³ | 0–26 | 3–82 | 0–93 | 0–25 |

Each range gives the possible count from the recorded totals alone.
“No longer whole” includes broken and lost. “Newly lost” includes
windows that started whole or broken. The columns overlap and their
extremes need not occur together. These are logical limits, with no
estimate of how likely any count is.

For example, if a cube starts with 20 broken windows and ends with
only 15 windows outside the whole category, at least five broken
windows became whole. At most all 20 could, if there are enough
whole windows. Apply the [same calculation](../docs/preregistration/2026-12-25_seam_transitions.md)
within each cube before summing. Pooling Scroll 3 first would give
a lower bound of zero instead of 16. The frozen rows lack the window
identities needed to [measure the transitions](../docs/REPOSITORY_AUDIT.md#pair-crossings-on-the-same-reference-windows).

## How often did written paths switch?

The switch **count** rose on two Scroll 3 cubes. The **share** rose
on all eight. On the other six, trimming wrote fewer paths while the
number flagged stayed the same. The 15-sample rule above flags each
path at most once. These shares describe the output a reviewer would
receive. They cannot distinguish a new bad join from a change in how
many pieces the generator writes.

| Inputs | Untrimmed | Earlier gate (1.0) | Reviewed line (0.8) | Share up / tied / down | Up with unchanged count |
|---|---:|---:|---:|---:|---:|
| Scroll 3 | 77/5237 (1.470%) | 79/5138 (1.538%) | 79/5138 (1.538%) | 8 / 0 / 0 | 6 |
| Scrolls 1 and 5 | 25/3018 (0.828%) | 26/2964 (0.877%) | 26/2964 (0.877%) | 7 / 3 / 0 | 6 |
| Default zone | 14/5770 (0.243%) | 15/5685 (0.264%) | 15/5687 (0.264%) | 1 / 0 / 0 | 0 |

The last two columns compare the reviewed line with untrimmed output
using unrounded fractions on each input. All three ties had zero
switches. The zone uses every path written across 1,024³, but only
the inner cube supplies annotations. Keep it separate from the cubes.
The two trimmed zone percentages round alike despite different totals.

This [secondary check](../docs/preregistration/2026-12-25_seam_switches.md)
also compared complete rows with the [earlier gate](afv_generator_join_identity_gate.json).
Including switches preserved the original ten exact matches and the
original verdict. Equal summary rows cannot establish path identity.
See the [reproduction](../docs/REPOSITORY_AUDIT.md#count-switching-fibers-against-the-paths-written).

## Scope and reproduction

Both [timers](../scripts/afv_generator_join_line.py) start from cached
predictions and include spline fitting, stitching and cleanup. They
exclude inference, scoring and final AFV export. Keep the separate
1,024³ zone timing in the [draft](../docs/PRIZE_FILING_2026-12_DRAFT.md).
That zone has no corresponding crossing count here. These ratios
cannot estimate proofreading time or the effect on a fitted surface.

Run `python repro/fibers/seam_cost.py` from the repository root to
rebuild both cost tables and the transition bounds from the [frozen results](afv_generator_join_line.json)
and check the [earlier gate](afv_generator_join_identity_gate.json).
The calculation uses only the Python standard library. The original
[study](afv_generator_seam_repair.md) and its verdict are unchanged.
