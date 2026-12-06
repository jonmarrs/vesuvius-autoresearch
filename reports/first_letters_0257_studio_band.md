PHerc. 0257's band, fitted on an estimated scroll axis, fits on the sheets (ON_SHEETS), and Studio read all 104 selected windings with no failure; the windings near the estimated axis are marked, and the images wait for the owner's eye (2026-12-05)

Finding 142. PHerc. 0257 has no published scroll axis, so the recipe fitted the middle 1,500 slices of its tracked
range (z 10250 to 11750) at villa's defaults on `vc_gen_umbilicus`'s estimate, used as written (SHA-256 `0d181aed…`,
checked by the chain), clockwise from the open-data catalog's flags. The read is finding 139's: the windings that
follow a predicted sheet, subdivided twice, snapped three times, flattened, rendered and read by Studio with its
empty-window skip, renders and Studio overlapped. Registered before anything of PHerc. 0257's band was fetched:
`docs/preregistration/2026-11-30_first_letters_0257_band_read.md` (commit `de8988be`), amended before the run to start
with at least 155 GiB free (commit `2435073e`). Record: `reports/first_letters_0257_studio_band.json`, assembled by
`repro/first_letters/eligible_band/band_record.py`. The windings marked near the estimated axis:
`reports/first_letters_0257_near_axis.json`, written by `band_index.py`; the registration says the record carries it,
but `band_record.py` at the registered commit does not read it, so it is its own record. Geometry described after the
read: `reports/first_letters_0257_described.json`.

PHerc. 0257 is eligible for First Letters, so its images stay on this machine and this report carries numbers only. I
have not looked at them. Studio's weights and outputs are CC BY-NC 4.0.

**The read has no automatic verdict.** The registered outputs are the images, the contact sheet and the numbers
below; the decision is the owner's reading of the images. Every step of the chain exited 0, and every step of the read
exited 0 on all 104 windings.

**Nothing here measures the axis.** PHerc. 0257 has no hand-placed axis to compare with, and on two of the seven
scrolls that have one, the estimator landed 8 to 50 sheets off. `ON_SHEETS` says the windings sit on predicted sheets;
the score cannot see whether a winding stays on one sheet or steps between them, which is what a wrong axis would do.
Nor does it see the direction (finding 116).

## How it ran

The registered command, once, from a worktree at `de8988be` whose `.venv` is the Python 3.10 environment finding 139
ran on (the main checkout's moved to 3.11 on 2026-12-03). The chain's scripts in `repro/first_letters/eligible_band/`
and `repro/first_letters/triage/` are the same at `de8988be` and on main. The run started at 23:04 PST on 2026-12-04
with 171 GiB free, after the owner approved freeing the room, and the autoresearch loop was paused for it.

## Where to look

On this machine, in `spiral_out/first_letters/pherc0257_band/`:

- `work/studio_fulldense/summary/index.html`: every winding's Studio map, turned by the catalog's flags (both false),
  with each winding's median distance from the estimated axis. **The 38 windings nearer than 1,000 voxels, w010 to
  w054, are marked "near the estimated axis: unreliable"**, set by the page script from the meshes before anyone
  looked, as registered.
- `work/studio_fulldense/summary/look_first.html`: the 620 windows in the glyph network's order, the first 10 first,
  with the same mark. It orders the look and says nothing about where text is.
- `work/studio_fulldense/summary/contact_sheet.png`: all 104 at one eighth.

Of the inspection order's first ten windings (below), 5 are marked; of the look-first page's first ten windows, 1
(w049).

The registered prediction, with low confidence: letter-like shapes on some windings, and a readable run of three or
more letters on none. It is tested only by the owner's reading.

## The fit, by finding 112's table

| | value |
|---|---|
| windings scored (villa's fit writes w000 to w129; the score starts at w010) | 120 |
| median sheet-following excess, 30,000-step fit | 0.093 (p10 -0.0025, p90 0.1953) |
| share of windings with positive excess | 0.8667 |
| median excess of the 300-step fit (the floor; at most 0.03) | 0.0003 |
| **finding 112's table** | **`ON_SHEETS`** (lines P1 and P2 both met) |

**The registered prediction (`PARTLY_ON_SHEETS` or better, low confidence) holds, one line better.**

| windings, in index order | median excess | positive | median on-sheet share |
|---|---|---|---|
| w010 to w049 | 0.0862 | 0.825 | 0.3089 |
| w050 to w089 | 0.1271 | 1.0 | 0.3655 |
| w090 to w129 | 0.0164 | 0.775 | 0.1065 |

**Selected for the read:** the 104 windings with positive excess. Not selected: w011, w013, w021, w029, w030, w042,
w046, w104, w106, w107, w108, w111, w124, w126, w128 and w129.

**Described: the 16 left out lie off the predicted sheet, not between sheets.** At PHerc. 0125 and 0800 the windings
left out lay more on the sheet when moved 6 voxels along their normals. Here moving them changes little, and they lie
a median 17 voxels from it:

| median over the windings | positive (104) | not positive (16) |
|---|---|---|
| nodes inside the predicted sheet | 0.3211 | 0.1021 |
| the same, moved 6 voxels each way | 0.2078 | 0.1079 |
| median distance to the sheet, voxels | 3.0 | 17.0 |

## The windings near the estimated axis

**The registered prediction that the marked windings follow the sheets worse holds**, narrowly. It was described,
with moderate confidence, and decides nothing. Splitting the 120 raw fitted windings by the same 1,000-voxel rule,
with each winding's median distance from the estimated axis weighted by area:

| raw fitted windings | windings | median excess | positive |
|---|---|---|---|
| within 1,000 voxels of the estimated axis (w010 to w054) | 45 | 0.0832 | 0.8444 |
| farther out (w055 to w129) | 75 | 0.1028 | 0.88 |

- **The line falls where the page's does.** Weighted by area, the raw windings within 1,000 voxels are w010 to w054,
  and those of them read are the ones the page marks (38 of 104 read). The page's distances (the median over the
  flattened winding's nodes) lie a median -3.1 voxels (-13.3 to 1.3) from the raw fit's area-weighted ones.
- **The far group mixes the band's best windings with those past the papyrus.** By index, w050 to w089 are all
  positive and w090 to w129 have a median excess of 0.0164, so the comparison is not of like with like.
- **Within 500 voxels** of the estimated axis, the 18 raw windings w010 to w027 have a median excess of 0.0854.
  Finding 141's windings within 500 voxels of the true centre, fitted on an axis moved 15 sheets, did not follow the
  sheets. These do, by the score; whether each stays on one sheet the score cannot say.

### Correction, 2026-12-05: the first version split the raw windings by counting nodes

The first version of this report (#849) said this prediction did not hold: 51 raw windings (w010 to w060) within
1,000 voxels at a median excess of 0.0986, against 69 farther out at 0.0873. It took the plain median over the raw fit's
nodes, and the fit's nodes lie closer together near the axis, so that median sits nearer the axis than the surface
does. It also said the flattened windings lie a median 68.6 voxels farther from the axis than their raw fits, on about
twice the area. Neither holds. Followed through the read, w050's area-weighted median distance is 918.1 voxels raw,
917.2 snapped and 919.1 flattened, and its area 11.8, 11.9 and 11.4 million square voxels. The 6.1 million came from
the raw fit's `meta.json`, which counts its valid grid cells times 20 by 20 voxels, though the fit's nodes lie 23 by 26
to 29 voxels apart. The page's mark and every other number here are unchanged.

## The registered numbers of the read

| | value |
|---|---|
| windings snapped, flattened, rendered and read | 104 of 104 (none failed) |
| renders flipped by the registered rule (most normals point inward against the scroll's axis) | none; kept: 104 |
| share of normals pointing inward against the axis | median 0.0066 (0.0004 to 0.0677) |
| reading orientation (the catalog's flags) | both (mirrored and upside down): 104 |
| share of the rendered area at probability 0.5 or more | median 0.0756 (0.0055 to 0.2713) |
| largest share over one 380-pixel tile | median 0.38 (0.0559 to 0.8193) |
| tiles scored | 6,875 |
| rendered pixels | 1,299,266,725 |

**Inspection order** (largest tile share first), the first ten: w097, w072, w034, w032, w033, w043, w061, w031, w101,
w081. These numbers order the windings and decide nothing.

**No render was flipped:** the windings point outward against the estimated axis. The most inward, w010, points
inward on 0.0677 of its nodes.

## Described: the geometry of what was read

From the geometry alone, by `band_geometry.py` after the read. None of it changes a registered output.

**The orientation is right everywhere.** The least outward winding still points outward on 0.9323 of its nodes. The
band-centre measure gives a median 0.0069 inward, so the two measures agree.

**Few windings are stacked.** Of the 92 pairs of neighbouring windings (both read, indices one apart), 2 have more
than 30% of their nodes within 2 voxels of the neighbour (w031 and w032, w043 and w044). At PHerc. 0125, 16 of 78
were; at PHerc. 0800, 4 of 66; at PHerc. 0813, 2 of 102.

| median over the 104 windings | snapped winding | final (flattened) winding |
|---|---|---|
| nodes within 2 voxels of the predicted sheet | 0.8186 | 0.7717 |
| nodes inside the predicted sheet | 0.6941 | 0.6325 |

| final nodes within 2 voxels of the predicted sheet, median | value |
|---|---|
| inner third of radii | 0.8275 |
| middle third | 0.8276 |
| outer third | 0.6888 |
| final nodes within 2 voxels of the snapped triangles | 0.9998 |

- **The trusted share** (final nodes within 2 voxels of the predicted sheet with layers running outward) is a median
  0.7674 (0.1624 to 0.8401). 14 windings are under 0.4: every winding read from w112 to w127, the outermost read.
- **The three snap passes**, by the snap's own report (each row before that pass moves the nodes): nodes within 2
  voxels of the sheet run's centre 0.319, 0.596, 0.665; median move 2.085, 0.51 and 0.25 voxels. All three are lower
  than at PHerc. 0125 (0.369, 0.737, 0.794).

**The band runs past the papyrus's edge at its middle slice.** At z 11000 (`outer_sheets.py`):

| raw fitted winding | sheet runs beyond it, median (p10 to p90) | outermost sheet minus the winding's radius, median voxels |
|---|---|---|
| w050 | 51 (32.6 to 56) | 1092.5 |
| w090 | 12 (1 to 19) | 311.3 |
| w100 | 3 (0 to 25) | 124.3 |
| w105 | 0 (0 to 12.8) | -16.2 |
| w110 | 0 (0 to 10.6) | -179.4 |
| w115 | 0 (0 to 10.4) | -158.4 |
| w120 | 0 (0 to 5.1) | -281.4 |
| w125 | 0 (0 to 1) | -339.0 |
| w129 | 0 (0 to 0) | -376.4 |

So at that slice the predicted papyrus ends near w100 to w105, earlier in the index than at PHerc. 0125 (w110 to w115),
and the low trust of w112 to w127 fits it. Each row is a median over the angles where the winding crosses the slice (55
to 145 of them), so the windings' radii need not rise with their index. One slice only.

**Sheet coverage** at the same slice (`sheet_coverage.py`, as for finding 133): of 25,921 predicted-sheet runs in the
band's range, the raw fit covers 0.3335, the 104 read raw windings 0.3209 and the 16 left out 0.0183; the read windings
as rendered cover 0.5531, with 0.1326 covered by two or more. Leaving the 16 out lost 0.0126 of the runs. A run is not
a sheet, so these compare bands: at PHerc. 0125 the read windings covered 0.5677, at PHerc. 0800 0.5942, at PHerc.
0813 0.5643.

## What it cost

| step | wall time | registered |
|---|---|---|
| fetch the volumes | 27 min 1 s | |
| fetch the tracks | 7 min 0 s | |
| make the dataset | 0 s | |
| distance field | 12 min 7 s | |
| fit, 300 steps | 3 min 38 s | |
| fit, 30,000 steps | 2 h 51 min 10 s | about 2 h 50 min, as finding 139 |
| quality | 5 min 53 s | |
| select | 4 s | |
| densify | 15 s | |
| read, 104 windings | 4 h 50 min 34 s | about 5 h 6 min, as finding 139 |
| **all** | **8 h 38 min** | **about 8 h 21 min, as finding 139** |

| read step | wall time |
|---|---|
| snap, three passes | 1445 s |
| flatten, 104 windings | 1 h 31 min 52 s (median 41 s, at most 92 s) |
| orient | 4 s |
| render, 104 windings | 2 h 20 min 18 s (median 79 s, at most 178 s) |
| Studio, 104 windings | 2 h 41 min 40 s (median 97 s, at most 148 s) |
| summarise | 4 min 52 s |

- **Per winding the read took 2.8 minutes**, on canvases a median 24.9056 million pixels (3.6784 to 40.4712). The
  overlapped read took 0.69 of its steps' time.
- **Disk:** the inputs take 8.1 GB and the tracks 14.6 GB. The renders take 31.1 GB and Studio's maps 10.2 GB. The
  chain started with 171 GiB free and ended with 67; no render met the guard.
- **GPU memory:** the fit peaked at 10,119 MiB in use by all processes (the 300-step fit at 9,577).
- **Memory pressure** on the user's session crossed 50%, systemd-oomd's line, on 4 samples (sampled every 2 s), from
  23:51:40 to 23:51:46, at most 57.73%, as the 300-step fit loaded: about 8 s, under oomd's 20 s. It stayed under the
  line for the rest of the run.

## What this does to the campaign

The registered consequences:

- **If the owner sees letters on an unmarked winding,** that place is a candidate. Before anything is submitted, the
  axis there is checked (placed by hand in VC3D's umbilicus tool, or the place refit on a second estimate), under a
  separate registration with the submission-quality image.
- **If the owner sees letters only on marked windings,** a weaker candidate, handled the same way.
- **If the owner sees none,** this band shows no letters under this pipeline on this estimated axis, weaker evidence
  than a blank band on a published axis.

Six eligible bands now wait for the owner's eye: PHerc. 0826, 0358, 0813, 0800, 0125 and this one, each with a
look-first page.

## What this does not show

1. **Anything about letters, yet.** That rests on the owner's reading of the images.
2. **The axis's accuracy.** Nothing here measures it.
3. **That a winding stays on one sheet.** The score sees sheets, not which one.
4. **A strong negative, if none are seen.** One band, unrefined, on an axis that may be tens of sheets off.
5. **That the predicted sheet is the text-bearing one.** The geometry is measured against the surface prediction.
6. **Where the papyrus ends away from the middle slice.**
7. **Whether a submission built on Studio's CC BY-NC weights is accepted.** The owner decided to use them.
