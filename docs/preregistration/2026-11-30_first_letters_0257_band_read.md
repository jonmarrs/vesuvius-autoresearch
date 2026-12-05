# Pre-registration: the recipe's fit of a PHerc. 0257 band on an estimated scroll axis, read by Studio, as images for the owner

**Written 2026-11-30, before any of PHerc. 0257's band inputs has been downloaded, fitted, snapped, rendered or
read.** Finding 142. On this machine from PHerc. 0257 are only the published normal grids and the level-2 slab of the
surface prediction that the axis estimate and its sheet counts used (`repro/first_letters/axis_estimate/`).

## The question

Findings 125, 126, 129, 133 and 139 read bands of PHerc. 0826, 0358, 0813, 0800 and 0125 the way finding 124 read
PHerc. 211. PHerc. 0257 is eligible for First Letters, and its tracks, surface prediction and lasagna volumes are
published, but no scroll axis is: the bucket's `PHerc0257/representations/umbilicus` is empty (read 2026-11-30).

Finding 141 (`TOLERATES_15_SHEETS_PARTLY`, both arms `OUTER_WINDINGS_HOLD`;
`reports/first_letters_0211_axis_tolerance.md`) moved PHerc. 211's published axis 15 sheets and refit the band.
Studio's read of the winner's surface held: r 0.8161 on 0.7552 of the mask cells along the crush and r 0.8362 on
0.6496 across it, against 0.8247 on 0.8309. Within 500 voxels of the true centre the moved-axis fits' windings did not
follow the sheets. Its registered consequence: a band read of PHerc. 0191 or 0257 on `vc_gen_umbilicus`'s axis may be
registered, with the windings within 1,000 voxels of the estimated axis marked unreliable in advance. **Fitted on
that axis and read the same way as PHerc. 0125, does any winding of a PHerc. 0257 band show letters to the owner's
eye?**

## Why PHerc. 0257

Of the three eligible scrolls with no published axis, the estimator agrees with itself best on PHerc. 0257. The
largest distance between its three repeats, median over the slices, is 123 voxels on PHerc. 0257, 222 on 0191 and
364 on 0268 (84 to 293 on the seven scrolls with a hand-placed axis). Agreement between repeats is not accuracy:
PHerc. 0813's repeats agreed to 166 voxels and the estimate was 13 to 50 sheets off. Without a hand-placed axis it is
the only evidence there is. PHerc. 0191 is left for a later read; PHerc. 0268's estimate is the least steady of the
ten scrolls measured.

## Reachability, checked before this was written

- **The inputs are published** (checked 2026-11-30, anonymous listing): the CT
  `20250821151750-9.362um-1.2m-113keV-masked.zarr`; the m7 surface prediction
  `20250821151750-surface-20260413222639-surface-m7-L0-th0.2.zarr`; the lasagna run
  `20250821151750-lasagna-20260419180421`; and the spiral tracks on `dl.ash2txt.org`, whose `extract.json` gives
  `effective_z_bounds` 4500 to 17500 and `extraction_complete` true (the `.dbm` is 6.44 GB and `coordinates.i32`
  6.00 GB). The names follow `env.sh`'s pattern for every other scroll.
- **The scan:** 9.362 µm, 113 keV, 1.2 m, `env.sh`'s default.
- **The axis:** `vc_gen_umbilicus` built from villa `ccb431818`, run by `run_vc_gen_umbilicus.sh` on the published
  level-0 xy normal grids, z 4500 to 17500 every 250 slices, seed 1, three repeats:
  `spiral_out/first_letters/axis_tools/pub_PHerc0257/umbilicus_est.json`, 53 control points, all inside the scroll,
  SHA-256 `0d181aed803505fe30425482bc9ad4a0075db981e1e5536a995f264eb610f372`. Villa's fit reads only each control
  point's x, y and z (`umbilicus.py`, `json_umbilicus_z_to_yx`) and interpolates linearly in z, so the file's extra
  fields are ignored. Inside the band its control points move 31 to 388 voxels per 250 slices; PHerc. 211's
  hand-placed axis moves a median 132.
- **The axis is used as written.** On the seven scrolls with a hand-placed axis, smoothing the estimate along z
  (running medians over 5 or 9 control points, a running mean over 5, a line fitted over the band ±1,000 slices)
  brought it nearer the hand-placed axis on at most 4 of the 7, and on PHerc. 211 took it from 12.4 voxels to 13.1 to
  61.7. The estimate's error is bias, not jitter, so no smoothing is justified.
- **The direction:** the open-data catalog (`metadata.json`, read 2026-11-20) gives `z_direction_is_top_to_bottom`
  false and `left_handed_coordinates` false for volume 20250821151750, so the scroll is clockwise, as PHerc. 0813 and
  343. Unlike PHerc. 0125's, this direction is not declared: it is derived as for every other scroll.
- **The band:** the middle 1,500 slices of the tracked range, **z 10250 to 11750**, `env.sh`'s default, inside the
  estimated axis's control points (z 4500 to 17500).
- **The code** (this branch): `env.sh` names PHerc. 0257 with an empty axis stamp, and `setup/fetch_volumes.sh`
  copies the file `FL_AXIS` names into the dataset in place of a published axis, printing its SHA-256; it fails
  without one, or when the file's SHA-256 is not `FL_AXIS_SHA256`. `band_index.py --near-axis VOXELS` shows each
  winding's median distance from the axis and marks the nearer ones, recording them in `near_axis.json`;
  `look_first.py` repeats the mark. Tests:
  `tests/test_first_letters_0257_band.py`, and new cases in `tests/test_first_letters_band_index.py` and
  `tests/test_look_first.py`.
- **The reader and the scripts** are finding 139's: `run_after_controls.sh` reads findings 131, 132 and 134's
  records (today `STUDIO_SKIP_EMPTY=1`, `FL_DENSIFY=2`, `FL_SNAP_PASSES=3`), and the read overlaps renders and Studio
  (`FL_OVERLAP=1`).
- **Not checked:** the band's size, its share of the tracks and the fit's cost on this scroll.

## Procedure

```sh
FL_SCROLL=PHerc0257 FL_AXIS=$FL_ROOT/axis_tools/pub_PHerc0257/umbilicus_est.json \
  FL_AXIS_SHA256=0d181aed803505fe30425482bc9ad4a0075db981e1e5536a995f264eb610f372 FL_OVERLAP=1 \
  run_after_controls.sh bash run_band_and_read.sh
```

In `repro/first_letters/eligible_band/`, run once, each step only if the one before exited 0. The steps are finding
139's:
1. inputs (with the estimated axis copied in; the chain stops if its SHA-256 is not the one above), distance field,
   smoke and full fit at villa's defaults, clockwise;
2. quality, then the selection of the windings with positive excess, and their subdivision;
3. the read: snap (three passes), the stacked check, flatten, orient by the axis, 18-layer renders, Studio on our
   layers 41 down to 26, and the images.

Afterwards, described:
- `run_quality.sh smoke` and `band_fit_verdict.py` (finding 112's table needs the 300-step fit's score);
- `band_geometry.py --masks`;
- `band_record.py --finding 142 --quality-arm full`;
- the inspection page, `band_index.py --top-to-bottom false --left-handed false --geometry … --near-axis 1000`, and
  the look-first page, `run_look_first.sh fulldense`;
- at the band's middle slice, z 11000: `outer_sheets.py` and `sheet_coverage.py`, as for finding 133.

## Marked before anyone looks

Every winding whose median distance from the estimated axis, in the slice plane, is under **1,000 voxels** is marked
"near the estimated axis: unreliable" on both pages, and listed in `near_axis.json`, which the record carries. The
mark is set by the page scripts from the meshes alone, before any image is looked at, and is never changed after.

## Predictions, fixed now

- **The fit:** `PARTLY_ON_SHEETS` or better by finding 112's table, low confidence. Finding 141's moved-axis fits'
  windings 1,000 to 1,500 voxels out followed the sheets as well as the published fit's, but an estimate 30 or more
  sheets off is outside what it tested.
- **The marked windings follow the sheets worse:** the median excess of the raw windings within 1,000 voxels of the
  estimated axis below that of those farther out, moderate confidence. Described; it decides nothing.
- **The read:** letter-like shapes on some windings, and a readable run of three or more letters on none, low
  confidence.

## Decision rule

As findings 133 and 139: the fit's numbers decide only which windings are read, and the read has no automatic verdict.

- **The owner sees letters on an unmarked winding:** that place is a candidate. Before anything is submitted, the
  axis there is checked (placed by hand in VC3D's umbilicus tool, or the place refit on a second estimate), under a
  separate registration with the submission-quality image.
- **The owner sees letters only on marked windings:** a weaker candidate, handled the same way; the mark says the
  winding may lie across sheets there.
- **The owner sees none:** this band shows no letters under this pipeline on this estimated axis. That is weaker
  evidence than a blank band on a published axis.

## What the result cannot do

- **The axis's accuracy.** Nothing here measures it: PHerc. 0257 has no hand-placed axis to compare with.
- **A negative is weak:** one band, unrefined, on an axis that may be tens of sheets off.
- **A positive is the owner's reading.**
- **Disclosure.** PHerc. 0257 is eligible. The images stay on this machine, and the report carries numbers only. I do
  not view them.
- **Licence.** Studio's weights and outputs are CC BY-NC 4.0.

## Cost and when it runs

- **Compute:** finding 139 (PHerc. 0125, the same scan) took 8 h 21 min: 2 h 50 min to fit and 5 h 6 min to read 98
  windings. About the same here.
- **Disk:** finding 139's inputs took 8.4 GB and its tracks 22.1 GB; its run directory's work files now take 70 GB
  (renders 36.7 GB, Studio's maps 11.3 GB). The render guard refuses a render below 50 GB free and deletes nothing.
  As for finding 139, the chain starts with **at least 140 GB free**. On 2026-11-30, 32 GB is free; what to free is
  the owner's decision.
- **When:** after finding 140's addendum 4, once the disk allows it and the owner has freed the room. Nothing is
  uploaded.

## Amendment, 2026-12-04, made before the run (nothing for PHerc. 0257 has been fetched or run)

**The disk requirement above was carried over from finding 139 without checking it against the render guard, and
its unit is ambiguous.** The guard in `run_studio_band.sh` (`FL_MIN_FREE_GB`, default 50) reads `df -B1G`, which
counts GiB, before each render. A refused render exits 28 and is recorded as a failed step, so that winding is not
read. All sizes below are GiB of allocated space.

- **Finding 139, measured.** Its run directory (`pherc0125_band`, 97.7 GiB in 209,491 files) was replayed file by
  file at each file's modification time. When the first render was checked, 51.8 GiB were in use: inputs 8.0,
  tracks 20.6, the surface SDT 12, fits and snaps 2.3, and flattened windings 9.8. When the last of its 98 renders
  was checked, 93.4 GiB were in use. With `FL_OVERLAP=1`, Studio had finished 76 of its 98 maps by then.
- **The 140 GB rule on finding 139's band.** Starting with 140 GiB free, the guard would have refused the last 10 of
  finding 139's 98 renders. Starting with 130.4 GiB (140 GB read as decimal), it would have refused 26. Starting
  with 145 GiB, it would have refused none.
- **PHerc. 0257's inputs are smaller.** Its published tracks total 13.64 GiB (anonymous HEAD requests, 2026-12-04),
  6.97 GiB less than PHerc. 0125's. The two scans have the same level-0 cross-section, 8,388 and 8,387 voxels
  square.
- **The band's size is not known before the fit** ("Not checked" above), and the bands read so far differ. For
  each band, the space in use when the last render is checked was estimated as the renders of all but one
  winding, plus 76/98 of those windings' Studio maps. For finding 139 this estimate gives 42.3 GiB above the
  pre-render use,
  against 41.6 measured. Taking PHerc. 0257's pre-render use as 44.8 GiB (finding 139's 51.8 less the smaller
  tracks), the start requirement would be:

  | Band | Windings | Renders (GiB) | Studio maps (GiB) | Start requirement (GiB) |
  |---|---|---|---|---|
  | PHerc. 0800 | 90 | 33.0 | 7.7 | about 133 |
  | PHerc. 0125 | 98 | 34.6 | 10.5 | about 137 |
  | PHerc. 0358 | 111 | 33.2 | 14.3 | about 139 |
  | PHerc. 0813 | 110 | 44.3 | 18.3 | about 153 |

  The loop writes about 0.6 GiB in ten hours.

**The chain therefore starts with at least 155 GiB free as `df -B1G` reports it.** That covers the largest band read
so far. The guard, the procedure, the predictions and the decision rule are unchanged. On 2026-12-04 at 19:45 PST,
98 GiB is free.
