# Protocol 2: villa #2880's after-run with the `pred_dt` channel its snap stage weights

Written 2026-12-18 from 20:45 PST, before the `pred_dt` channel below was built and before any fit read it. The file's
modification time is its record.

## Question

PROTOCOL.md's after-run (villa 801e4cc82) loaded `init_snap.json`, ran `init` and `opt`, and stopped at `snap`:
`active loss 'pred_dt' missing forward artifact(s)`. None of the 23 lasagna prediction sets villa publishes carries
`pred_dt`, and villa keeps the weight on purpose (villa #2418, 2026-11-24). Given a `pred_dt` channel built with
villa's own code from villa's published PHerc. 211 surface prediction, does the after-run complete all three stages and
write a surface, and where does that surface lie against the First Letters winner's v9 surface?

Known when this was written, from PROTOCOL.md's run and its post hoc: the opt-stage surface (exported from the
`stage1_001000` snapshot) has 924 vertices, lies within x 2106-4195, y 3611-4242, z 7849-9194, and is a median 13.28
voxels from the winner's surface (38.5% within 10). Nothing has been computed with `pred_dt`.

## The `pred_dt` channel

* Source: villa's published surface prediction
  `PHerc0211/representations/predictions/surfaces/20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr`,
  level 0 (full resolution, shape 19416 x 7948 x 7948, chunks 192), read from the band's local mirror. Every chunk the
  build reads (chunk z 39-48, y 17-24, x 9-23) is checked against the bucket's listing; missing ones are fetched by
  anonymous GET, and the list of fetched keys is kept. A chunk absent from the bucket reads as 0 (no surface), as
  villa's reader does.
* Code: villa 801e4cc82 `lasagna/preprocess_cos_omezarr.py`, `_compute_pred_dt_slab`, called directly with the
  arguments `predict3d --pred-dt` gives it (scaledown 2 from the prediction to the cos level, OME chunk 64, overlap
  48). `predict3d` itself is not run: it also runs the 3D U-Net, and the other channels are villa's published ones.
  Its binarisation is villa's (`> 0`), and its encoding is villa's (outside 80-127, inside 128-175).
* Output: `run2/data/PHerc0211_pred_dt.ome.zarr`, level 1 (the published `cos` group's level: 2x downsample, shape
  9708 x 3974 x 3974, chunk 64, uint8, fill 0), written only in the full-resolution region z [7552, 9344),
  y [3328, 4608), x [1792, 4480): the opt-stage surface's box with at least 150 voxels of margin, aligned to 128.
  Outside it the channel reads 0, which the loss treats as far outside a surface; the share of final vertices outside
  the region is reported.
* Manifest: PROTOCOL.md's manifest (`cos` left out, `umbilicus.json`) plus the group
  `"pred_dt": {"zarr": "PHerc0211_pred_dt.ome.zarr/1", "scaledown": 1, "channels": ["pred_dt"]}`.

## Steps, each run once (`run2.sh`)

1. Before, at 578541278: PROTOCOL.md's fit command with this manifest, `--init-shell-dir` = PROTOCOL.md's shells
   (`run/shells`, shell 1 only), output `run2/before`. Expected: the same load error.
2. After, at 801e4cc82: the same command, output `run2/after`.

Recorded: exit codes, last error lines, stage times, peak GPU memory of all processes, and the written surface.
Measured on a written surface with `compare_winner.py` unchanged (sha256 4c3f0b88af39f8af...): the median distance to
the winner's v9 surface and the shares within 5, 10 and 20 voxels, over our vertices within the winner's footprint.

## Wording rule, fixed now

* "Writes a surface" needs exit 0 and a written tifxyz with valid vertices.
* "On the winner's sheet" keeps PROTOCOL.md's rule: a median of 10 voxels or less on at least 1,000 compared
  vertices. Noted in advance: the opt-stage mesh has 924 vertices. If the written mesh keeps that size, the rule
  cannot be met whatever the distances, and they are reported as measured, without the phrase.
* The draft may describe this run only as made with a `pred_dt` channel we built with villa's function from villa's
  published surface prediction, never as a run on villa's published data alone.
* A failure is reported as it happened. One rerun is allowed only for a fault in our setup (a path, a manifest
  field), recorded as a deviation with the first run's log kept.

## Expectation, recorded before running

The after-run writes a surface: moderate confidence (about 65%). Its median distance to the winner's surface is at
most the opt stage's 13.28 voxels: low confidence (about 50%), since the snap can pull onto a neighbouring sheet.
