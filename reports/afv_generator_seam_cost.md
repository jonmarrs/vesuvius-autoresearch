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

## Scope and reproduction

Both [timers](../scripts/afv_generator_join_line.py) start from cached
predictions and include spline fitting, stitching and cleanup. They
exclude inference, scoring and final AFV export. Keep the separate
1,024³ zone timing in the [draft](../docs/PRIZE_FILING_2026-12_DRAFT.md).
That zone has no corresponding crossing count here. These ratios
cannot estimate proofreading time or the effect on a fitted surface.

Run `python repro/fibers/seam_cost.py` from the repository root to
rebuild the table from the [frozen results](afv_generator_join_line.json).
The calculation uses only the Python standard library. The original
[study](afv_generator_seam_repair.md) and its verdict are unchanged.
