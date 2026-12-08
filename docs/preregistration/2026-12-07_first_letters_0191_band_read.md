# Pre-registration: the recipe's fit of a PHerc. 0191 band on an estimated scroll axis, read by Studio, as images for the owner

**Written 2026-12-07, before any of PHerc. 0191's band inputs has been downloaded, fitted, snapped, rendered or
read.** Finding 144. On this machine from PHerc. 0191 are only the published normal grids and the level-2 slab of the
surface prediction that the axis estimate used (`repro/first_letters/axis_estimate/`, 2026-11-29).

## The question

Finding 142 (`reports/first_letters_0257_studio_band.md`) fitted a PHerc. 0257 band on `vc_gen_umbilicus`'s estimated
axis. The fit came out `ON_SHEETS` and Studio read all 104 selected windings; the owner has not looked yet. Finding
141's registered consequence names PHerc. 0191 alongside 0257: a band read on the estimated axis may be registered,
with the windings within 1,000 voxels of that axis marked unreliable in advance. PHerc. 0191 is eligible for First
Letters, and its tracks, surface prediction and lasagna volumes are published, but no scroll axis is: the bucket's
`PHerc0191/representations/umbilicus` is empty (read 2026-12-07). **Fitted on that axis and read the same way as
PHerc. 0257, does any winding of a PHerc. 0191 band show letters to the owner's eye?**

## Why PHerc. 0191

- **Two of the eight eligible scrolls with lasagna volumes are unread.** Those eight are 0125, 0191, 0257, 0268,
  0358, 0800, 0813 and 0826; bands of the other six have been read (findings 125, 126, 129, 133, 139 and 142). Of
  0191 and 0268, the estimator agrees with itself better on 0191: the largest distance between its three repeats,
  median over the slices, is 222 voxels against 0268's 364, the least steady of the ten scrolls measured.
- **No other automatic axis covers it.** EconLearn's published umbilici (`EconLearn/vesuvius-first-letters-stage-loss`,
  `umbilici/`, MIT, read 2026-12-07) cover PHerc. 0175A, 0175B, 0306B, 0483A, 0483B, 0490A, 0490B, 0846A and 0846B,
  not 0191, 0257 or 0268.
- First Letters pays for at most five more scrolls (the prizes page, read 2026-11-29).

## Reachability, checked before this was written

- **The inputs are published** (anonymous listing, 2026-12-07): the CT `20250821151635-9.362um-1.2m-113keV-masked.zarr`
  (level 1 is 9,489 × 4,194 × 4,194); the m7 surface prediction
  `20250821151635-surface-20260413222639-surface-m7-L0-th0.2.zarr` and its normal grids; the lasagna run
  `20250821151635-lasagna-20260419180421` with `PHerc0191_nx`, `_ny`, `_grad_mag` (group 2 present) and
  `PHerc0191.lasagna.json`. The names follow `env.sh`'s pattern for every other scroll.
- **The tracks** on `dl.ash2txt.org` (anonymous HEAD requests, 2026-12-07): `extract.json` gives `effective_z_bounds`
  4500 to 17500 and `extraction_complete` true; the `.dbm` is 9.90 GB, `coordinates.i32` 9.27 GB and the crossings
  2.39 GB; all files together **20.95 GiB**, against PHerc. 0257's 13.64 and 0125's 20.61.
- **The scan:** 9.362 µm, 113 keV, 1.2 m, `env.sh`'s default.
- **The direction:** the open-data catalog (`metadata/history/20261208T032723Z/metadata.json`, read 2026-12-07) gives
  `z_direction_is_top_to_bottom` false and `left_handed_coordinates` false for volume 20250821151635, so the scroll is
  clockwise, derived as for every other scroll.
- **The axis:** `vc_gen_umbilicus` built from villa `ccb431818`, run 2026-11-29 by `run_vc_gen_umbilicus.sh` on the
  published level-0 xy normal grids, z 4500 to 17500 every 250 slices, seed 1, three repeats, exactly as for PHerc.
  0257: `spiral_out/first_letters/axis_tools/pub_PHerc0191/umbilicus_est.json`, 53 control points, all inside the
  scroll, SHA-256 `98270e624d035ebfdfe3f5d96b72b39fc6fb85733444419b07ef76ebca100b5f`. It is used as written, for
  finding 142's reason: smoothing brought the estimate nearer the hand-placed axis on at most 4 of the 7 scrolls that
  have one.
- **The estimate is less steady in this band than 0257's was.** At the band's seven slices (z 10250 to 11750) the
  largest distance between the three repeats is 494, 46, 476, 437, 298, 11 and 182 voxels (PHerc. 0257's band: 21 to
  99), and the control points move 99 to 424 voxels per 250 slices (0257: 31 to 388; PHerc. 211's hand-placed axis
  moves a median 132). Agreement between repeats is not accuracy: PHerc. 0813's repeats agreed to 166 voxels and the
  estimate was 13 to 50 sheets off.
- **The band:** the middle 1,500 slices of the tracked range, **z 10250 to 11750**, `env.sh`'s default, as for PHerc.
  0257, 0125 and 0800. One other window was considered from the estimate alone: z 11500 to 13000 has steadier repeats
  (median 164 voxels, largest 221) but larger steps between control points (166 to 600 voxels per 250 slices).
  Neither measure is accuracy, so the convention is kept.
- **The code** (this branch): `env.sh` names PHerc. 0191 (volume 20250821151635, clockwise) with an empty axis stamp,
  so `setup/fetch_volumes.sh` copies the file `FL_AXIS` names, refusing it unless its SHA-256 is `FL_AXIS_SHA256`
  (finding 142's code, unchanged). Test: `tests/test_first_letters_0191_band.py`.
- **The reader and the scripts** are finding 142's: `run_after_controls.sh` reads findings 131, 132 and 134's records
  (`STUDIO_SKIP_EMPTY=1`, `FL_DENSIFY=2`, `FL_SNAP_PASSES=3`), and the read overlaps renders and Studio (`FL_OVERLAP=1`).
- **Not checked:** the band's size, its share of the tracks and the fit's cost on this scroll.

## Disk: finding 142's start rule left out the renderer's CT cache

Finding 142's amendment (2026-12-04) set the start requirement at 155 GiB free by replaying finding 139's run
directory. The renderer runs with `HOME` set to `pherc343_repro/vchome` (`run_render.sh`), so the CT it reads is cached
in `pherc343_repro/vchome/.VC3D/remote_cache`, outside every band's run directory, on the same disk. That cache was not
in the replay. When it was deleted on 2026-12-07 it held 21 GiB for PHerc. 0257, 23 for 0125, 26 for 0800 and 30 for
PHerc. 211, read several times (`.VC3D/DELETED_CACHE_2026-12-07.txt`). Finding 142 is consistent with this: free space fell from 171 to 67 GiB, while its run directory
holds 80.6 GiB. It started with 171 GiB, so no render was refused. **The 155 GiB rule was about 26 GiB short for
the largest band.**

The same estimate as the amendment's, with the cache added. Use before the first render is finding 139's 51.8 GiB plus
PHerc. 0191's larger tracks (+0.34). Add the renders of all but one winding, 76/98 of those windings' Studio maps, the
largest per-band cache seen (26 GiB) and the guard's 50 GiB:

| Band read so far | Windings | Renders (GiB) | Studio maps (GiB) | Start requirement for PHerc. 0191 (GiB) |
|---|---|---|---|---|
| PHerc. 0257 | 104 | 29.3 | 10.2 | about 165 |
| PHerc. 0800 | 90 | 33.0 | 7.7 | about 167 |
| PHerc. 0125 | 98 | 34.6 | 10.5 | about 170 |
| PHerc. 0358 | 111 | 33.2 | 14.3 | about 172 |
| PHerc. 0813 | 110 | 44.3 | 18.3 | about 186 |

**The chain starts with at least 186 GiB free as `df -B1G` reports it.** On 2026-12-07 at 22:55 PST, 154 GiB is free.
What to free is the owner's decision. The guard itself is unchanged: it refuses a render below 50 GiB free and deletes
nothing.

## Procedure

```sh
FL_SCROLL=PHerc0191 FL_AXIS=$FL_ROOT/axis_tools/pub_PHerc0191/umbilicus_est.json \
  FL_AXIS_SHA256=98270e624d035ebfdfe3f5d96b72b39fc6fb85733444419b07ef76ebca100b5f FL_OVERLAP=1 \
  run_after_controls.sh bash run_band_and_read.sh
```

In `repro/first_letters/eligible_band/`, run once, each step only if the one before exited 0. The steps are finding
142's:
1. inputs (with the estimated axis copied in; the chain stops if its SHA-256 is not the one above), distance field,
   smoke and full fit at villa's defaults, clockwise;
2. quality, then the selection of the windings with positive excess, and their subdivision;
3. the read: snap (three passes), the stacked check, flatten, orient by the axis, 18-layer renders, Studio on our
   layers 41 down to 26, and the images.

Afterwards, described, as for finding 142:
- `run_quality.sh smoke` and `band_fit_verdict.py`;
- `band_geometry.py --masks`;
- `band_record.py --finding 144 --quality-arm full`;
- the inspection page, `band_index.py --top-to-bottom false --left-handed false --geometry … --near-axis 1000`, and
  the look-first page, `run_look_first.sh fulldense`;
- at the band's middle slice, z 11000: `outer_sheets.py` and `sheet_coverage.py`.

## Marked before anyone looks

Every winding whose median distance from the estimated axis, in the slice plane, is under **1,000 voxels** is marked
"near the estimated axis: unreliable" on both pages, and listed in `near_axis.json`, which the record carries. The
mark is set by the page scripts from the meshes alone, before any image is looked at, and is never changed after.

## Predictions, fixed now

- **The fit:** `PARTLY_ON_SHEETS` or better by finding 112's table, low confidence. PHerc. 0257 reached `ON_SHEETS`,
  but its estimate was steadier in its band than this one is.
- **The marked windings follow the sheets worse:** the median excess of the raw windings within 1,000 voxels of the
  estimated axis below that of those farther out, the distance weighted by area as in finding 142's correction
  (2026-12-05), moderate confidence. Described; it decides nothing.
- **The read:** letter-like shapes on some windings, and a readable run of three or more letters on none, low
  confidence.

## Decision rule

As finding 142: the fit's numbers decide only which windings are read, and the read has no automatic verdict.

- **The owner sees letters on an unmarked winding:** that place is a candidate. Before anything is submitted, the
  axis there is checked (placed by hand in VC3D's umbilicus tool, or the place refit on a second estimate), under a
  separate registration with the submission-quality image.
- **The owner sees letters only on marked windings:** a weaker candidate, handled the same way; the mark says the
  winding may lie across sheets there.
- **The owner sees none:** this band shows no letters under this pipeline on this estimated axis. That is weaker
  evidence than a blank band on a published axis.

## What the result cannot do

- **The axis's accuracy.** Nothing here measures it: PHerc. 0191 has no hand-placed axis to compare with.
- **A negative is weak:** one band, unrefined, on an axis that may be tens of sheets off.
- **A positive is the owner's reading.**
- **Disclosure.** PHerc. 0191 is eligible. The images stay on this machine, and the report carries numbers only. I do
  not view them.
- **Licence.** Studio's weights and outputs are CC BY-NC 4.0.

## Cost and when it runs

- **Compute:** finding 142 (PHerc. 0257, the same scan) took 8 h 38 min. About the same here. The training loop is
  paused for it, as the owner allowed for campaign runs (roadmap status of 2026-11-13).
- **Disk:** at least 186 GiB free at the start (above).
- **When:** once the owner has freed the room. Nothing is uploaded.
