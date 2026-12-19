# Protocol 3: the same after-run with `pred_dt` built by villa's builder with one line fixed

Written 2026-12-18 from 20:59 PST, after PROTOCOL_2.md's run and its post-hoc checks, before the fixed builder was
written or run. The file's modification time is its record.

## What PROTOCOL_2.md's run and its post hoc found

* With `pred_dt` built by villa's `_compute_pred_dt_slab` (801e4cc82, identical at villa main 728f25be9), the after-run
  (villa 801e4cc82, `init_snap.json`) completed all three stages and wrote a 924-vertex surface in 209 s. Its median
  distance to the winner's v9 surface is 67.56 voxels (6.9% within 10), against 13.28 after the opt stage: the snap
  moved the vertices a median 69 voxels.
* Post hoc: villa's surface prediction marks the winner's sheet near the seed (86% of 150 sampled winner vertices
  have a predicted voxel within 2 voxels; random points in the same box 57%; x and y swapped 65%), but the built
  `pred_dt` reads 80 ("47 or more voxels outside") at winner vertices a local recomputation puts on the surface.
* Cause, shown on a synthetic sheet: the builder's reader makes a `uint8` 0/1 mask and the GPU loop computes the
  outside distance as `cnd.distance_transform_edt(~m_gpu)`. On `uint8`, `~` gives 254 and 255, so no voxel is
  background; CuPy then returns the distance to the block's corner (67.88 at a true distance of 48, 82.57 at 1).
  Clipped at 48, every outside voxel encodes 80. Inside distances (`edt(m_gpu)`) are right. The bug is in the
  builder's first version (villa #836, 2026-04-27); villa's 2D builder `_compute_pred_dt_channel` uses a boolean mask
  and is not affected.

## The fix and its check

* Fixed builder: villa 801e4cc82 with one line of `lasagna/preprocess_cos_omezarr.py` changed,
  `outer_dt = cnd.distance_transform_edt(~m_gpu)` to `outer_dt = cnd.distance_transform_edt(m_gpu == 0)`, committed
  on a local branch in a new worktree (`villa-wt-pred-dt-fix`). Nothing else changes.
* Built exactly as PROTOCOL_2.md's channel (`prep_pred_dt.py` with its villa folder and output folder as arguments;
  same region, level, chunking), into `run3/data`.
* The builder is accepted only if, before any fit: (a) on the synthetic sheet the fixed line gives the true distances
  (exactly, at 1, 8, 28 and 48 voxels); and (b) at the 12 winner vertices of the post-hoc check (rng seed 1), the built
  channel is within 3 of the local recomputation at 10 or more of them. If not, no fit is run and that is reported.

## Step, run once (`run3.sh`)

After, at 801e4cc82 (the fit code unchanged): PROTOCOL_2.md's fit command with run3's manifest, output `run3/after`.
The before-run is not repeated: it stops at load before reading any data.

Measured with `compare_winner.py` unchanged (sha256 4c3f0b88af39f8af...), as in PROTOCOL_2.md, and the same post-hoc
sampling of `pred_dt` at our vertices.

## Wording rule, fixed now

* PROTOCOL_2.md's rules hold ("writes a surface"; "on the winner's sheet" needs a median of 10 voxels or less on at
  least 1,000 vertices, which a 924-vertex mesh cannot meet).
* The comparison this run supports is the builder's before and after, on the same fit code, data and seed:
  PROTOCOL_2.md's surface (buggy builder) against this one (fixed builder). One seed on one scroll: it shows what the
  bug does here, not how often a fit lands on the right sheet.
* Nothing is posted to villa from this without the owner's decision.

## Expectation, recorded before running

The fixed builder passes its check: high confidence. With it, the snap keeps the surface nearer the winner's sheet
than the buggy builder's 67.56 voxels: moderate confidence (about 75%). Its median is at most the opt stage's 13.28:
about 50%, since the snap pulls each vertex to the nearest predicted sheet, which can be a neighbour.
