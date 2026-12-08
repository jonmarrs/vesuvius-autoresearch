PHerc. 0191's band, fitted on an estimated scroll axis, fits partly on the sheets (PARTLY_ON_SHEETS, 0.0006 short of the higher line), and Studio read all 115 selected windings with no failure; the windings near the estimated axis are marked, and the images wait for the owner's eye (2026-12-08)

Finding 144. PHerc. 0191 has no published scroll axis, so the recipe fitted the middle 1,500 slices of its tracked
range (z 10250 to 11750) at villa's defaults on `vc_gen_umbilicus`'s estimate, used as written (SHA-256 `98270e62…`,
checked by the chain), clockwise from the open-data catalog's flags. The read is finding 142's: the windings that
follow a predicted sheet, subdivided twice, snapped three times, flattened, rendered and read by Studio with its
empty-window skip, renders and Studio overlapped. Registered before anything of PHerc. 0191's band was fetched:
`docs/preregistration/2026-12-07_first_letters_0191_band_read.md` (commit `4c6a2ec2`). Record:
`reports/first_letters_0191_studio_band.json`, assembled by `repro/first_letters/eligible_band/band_record.py`. The
windings marked near the estimated axis: `reports/first_letters_0191_near_axis.json`, written by `band_index.py`.
Geometry described after the read: `reports/first_letters_0191_described.json`.

PHerc. 0191 is eligible for First Letters, so its images stay on this machine and this report carries numbers only. I
have not looked at them. Studio's weights and outputs are CC BY-NC 4.0.

**The read has no automatic verdict.** The registered outputs are the images, the contact sheet and the numbers
below; the decision is the owner's reading of the images. Every step of the chain exited 0, and every step of the read
exited 0 on all 115 windings.

**Nothing here measures the axis.** PHerc. 0191 has no hand-placed axis to compare with, and on two of the seven
scrolls that have one, the estimator landed 8 to 50 sheets off. The fit's table says the windings sit on predicted
sheets; the score cannot see whether a winding stays on one sheet or steps between them, which is what a wrong axis
would do. Nor does it see the direction (finding 116).

## How it ran

The registered command, once, from a worktree at `4c6a2ec2` whose `.venv` is the Python 3.10 environment findings 139
and 142 ran on. The run started at 23:13 PST on 2026-12-07 with 200 GiB free, after the owner approved freeing the
room (the registration requires 186), and the autoresearch loop was paused for it; it ended at 10:22 on 2026-12-08, and
the loop restarted at 11:10 after the described steps.

## Where to look

On this machine, in `spiral_out/first_letters/pherc0191_band/`:

- `work/studio_fulldense/summary/index.html`: every winding's Studio map, turned by the catalog's flags (both false),
  with each winding's median distance from the estimated axis. **The 42 windings nearer than 1,000 voxels, w010 to
  w055, are marked "near the estimated axis: unreliable"**, set by the page script from the meshes before anyone
  looked, as registered.
- `work/studio_fulldense/summary/look_first.html`: the 822 windows in the glyph network's order, the first 10 first,
  with the same mark. It orders the look and says nothing about where text is.
- `work/studio_fulldense/summary/contact_sheet.png`: all 115 at one eighth.
- `spiral_out/first_letters/look_here.html` links every band's two pages (`repro/first_letters/triage/bands_page.py`).

Of the inspection order's first ten windings (below), 1 is marked (w040); of the look-first page's first ten windows,
none.

The registered prediction, with low confidence: letter-like shapes on some windings, and a readable run of three or
more letters on none. It is tested only by the owner's reading.

## The fit, by finding 112's table

| | value |
|---|---|
| windings scored (villa's fit writes w000 to w129; the score starts at w010) | 120 |
| median sheet-following excess, 30,000-step fit | 0.0694 (p10 0.0166, p90 0.1212) |
| share of windings with positive excess | 0.9583 |
| median excess of the 300-step fit (the floor; at most 0.03) | 0.0006 |
| **finding 112's table** | **`PARTLY_ON_SHEETS`** (line P2 met; P1 missed) |

Line P1 asks for a median excess of at least 0.07 with at least 0.80 of the windings positive; the median is 0.0694,
0.0006 short, while 0.9583 are positive. **The registered prediction (`PARTLY_ON_SHEETS` or better, low confidence)
holds, at its lower end.**

| windings, in index order | median excess | positive | median on-sheet share |
|---|---|---|---|
| w010 to w049 | 0.044 | 0.9 | 0.3094 |
| w050 to w089 | 0.0693 | 1.0 | 0.3218 |
| w090 to w129 | 0.0937 | 0.975 | 0.3402 |

**Selected for the read:** the 115 windings with positive excess. Not selected: w017, w021, w026, w028 and w127.

Unlike PHerc. 0257, where the outermost third ran past the papyrus (median excess 0.0164), here the outermost third
fits best; the middle slice below shows predicted papyrus beyond the band's last winding.

## The windings near the estimated axis

**The registered prediction that the marked windings follow the sheets worse holds.** It was described, with moderate
confidence, and decides nothing. Splitting the 120 raw fitted windings by the same 1,000-voxel rule, with each
winding's median distance from the estimated axis weighted by area (`axis_split.py`, finding 142's corrected measure,
which reproduces that finding's record exactly):

| raw fitted windings | windings | median excess | positive |
|---|---|---|---|
| within 1,000 voxels of the estimated axis (w010 to w055) | 46 | 0.0449 | 0.913 |
| farther out (w056 to w129) | 74 | 0.0782 | 0.9865 |

- **The line falls where the page's does.** The raw windings within 1,000 voxels are w010 to w055, and those of them
  read are the ones the page marks (42 of 115 read).
- **The far group mixes windings of very different reach.** By index, excess rises from the inner third to the outer,
  so the comparison is not of like with like.
- **Within 500 voxels** of the estimated axis, the 18 raw windings w010 to w027 have a median excess of 0.0394, with
  0.8333 positive. Finding 141's windings within 500 voxels of the true centre, fitted on an axis moved 15 sheets, did
  not follow the sheets. These do, by the score; whether each stays on one sheet the score cannot say.

## The registered numbers of the read

| | value |
|---|---|
| windings snapped, flattened, rendered and read | 115 of 115 (none failed) |
| renders flipped by the registered rule (most normals point inward against the scroll's axis) | none; kept: 115 |
| share of normals pointing inward against the axis | median 0.0172 (0.0057 to 0.113) |
| reading orientation (the catalog's flags) | both (mirrored and upside down): 115 |
| share of the rendered area at probability 0.5 or more | median 0.027 (0.0072 to 0.099) |
| largest share over one 380-pixel tile | median 0.2865 (0.0375 to 0.8692) |
| tiles scored | 10,520 |
| rendered pixels | 1,946,031,052 |

**Inspection order** (largest tile share first), the first ten: w099, w098, w040, w056, w102, w074, w124, w120, w103,
w073. These numbers order the windings and decide nothing.

**No render was flipped:** the windings point outward against the estimated axis. The most inward points inward on
0.113 of its nodes.

## Described: the geometry of what was read

From the geometry alone, by `band_geometry.py` after the read. None of it changes a registered output.

**The orientation is right everywhere.** The band-centre measure gives a median 0.0137 inward, against 0.0172 from the
axis, so the two measures agree.

**Few windings are stacked.** Of the 109 pairs of neighbouring windings (both read, indices one apart), 6 have more
than 30% of their nodes within 2 voxels of the neighbour (w011 and w012, w013 to w016, w019 and w020, w024 and w025),
all within the marked inner windings. At PHerc. 0257, 2 of 92 were; at PHerc. 0125, 16 of 78.

| median over the 115 windings | snapped winding | final (flattened) winding |
|---|---|---|
| nodes within 2 voxels of the predicted sheet | 0.7868 | 0.7364 |
| nodes inside the predicted sheet | 0.6443 | 0.5811 |

| final nodes within 2 voxels of the predicted sheet, median | value |
|---|---|
| inner third of radii | 0.771 |
| middle third | 0.7497 |
| outer third | 0.6854 |
| final nodes within 2 voxels of the snapped triangles | 0.9996 |

- **The trusted share** (final nodes within 2 voxels of the predicted sheet with layers running outward) is a median
  0.7248 (0.461 to 0.7513). No winding is under 0.4; at PHerc. 0257, 14 were, all outermost.

**The band does not reach the papyrus's edge at its middle slice.** At z 11000 (`outer_sheets.py`):

| raw fitted winding | sheet runs beyond it, median (p10 to p90) | outermost sheet minus the winding's radius, median voxels |
|---|---|---|
| w050 | 60 (45.9 to 90.3) | 1476.0 |
| w090 | 34 (23.2 to 66) | 998.1 |
| w100 | 27 (14 to 52.1) | 674.6 |
| w105 | 21 (13 to 55) | 573.3 |
| w110 | 18 (8 to 51) | 580.7 |
| w115 | 13 (1 to 39.4) | 377.4 |
| w120 | 9 (0.9 to 34) | 265.7 |
| w125 | 2 (0 to 35.9) | 72.3 |
| w129 | 1 (0 to 29.5) | 7.3 |

So at that slice the predicted papyrus runs to about the fit's last winding at a median angle and well beyond it at
some: villa's default of 130 windings stops near the edge here, where at PHerc. 0257 the papyrus ended near w100 to
w105. Each row is a median over the angles where the winding crosses the slice (80 to 132 of them). One slice only.

**Sheet coverage** at the same slice (`sheet_coverage.py`): of 29,567 predicted-sheet runs in the band's range, the
raw fit covers 0.4247, the 115 read raw windings 0.4184 and the 5 left out 0.0088; the read windings as rendered cover
0.5935, with 0.1787 covered by two or more. Leaving the 5 out lost 0.0063 of the runs. A run is not a sheet, so these
compare bands: at PHerc. 0257 the read windings covered 0.5531, at PHerc. 0125 0.5677.

## What it cost

| step | wall time | registered |
|---|---|---|
| fetch the volumes | 42 min 19 s | |
| fetch the tracks | 18 min 32 s | |
| make the dataset | 0 s | |
| distance field | 19 min 9 s | |
| fit, 300 steps | 6 min 16 s | |
| fit, 30,000 steps | 3 h 5 min 26 s | |
| quality | 16 min 9 s | |
| select | 3 s | |
| densify | 19 s | |
| read, 115 windings | 6 h 20 min 40 s | |
| **all** | **11 h 8 min 53 s** | **about 8 h 38 min, as finding 142** |

| read step | wall time |
|---|---|
| snap, three passes | 39 min 3 s |
| flatten, 115 windings | 1 h 35 min 48 s (median 41 s, at most 87 s) |
| orient | 8 s |
| render, 115 windings | 3 h 4 min 34 s (median 100 s, at most 228 s) |
| Studio, 115 windings | 3 h 55 min 21 s (median 127 s, at most 198 s) |
| summarise | 4 min 43 s |

- **Per winding the read took 3.3 minutes**, on canvases a median 28.5152 million pixels (5.4096 to 53.6112), larger
  than PHerc. 0257's 24.9056. The overlapped read took 0.68 of its steps' time.
- **Disk:** the inputs take 12.7 GB and the tracks 22.5 GB. The renders take 46.9 GB and Studio's maps 12.8 GB; the
  renderer's CT cache, outside the run directory, grew to 26.7 GiB. The chain started with 200 GiB free and ended with
  52; no render met the guard. The registration's corrected start rule (186 GiB) held with about 7 GiB to spare at
  the last render; finding 142's 155 GiB would have had the guard refuse the last renders.
- **GPU memory:** the fit peaked at 12,979 MiB in use by all processes (the 300-step fit at 11,831).
- **Memory pressure** on the user's session crossed 50%, systemd-oomd's line, on 4 samples (sampled every 2 s), from
  00:35:25 to 00:35:31, at most 57.71%, as the 300-step fit loaded: about 8 s, under oomd's 20 s, as at finding 142.
  It stayed under the line for the rest of the run.

## What this does to the campaign

The registered consequences:

- **If the owner sees letters on an unmarked winding,** that place is a candidate. Before anything is submitted, the
  axis there is checked (placed by hand in VC3D's umbilicus tool, or the place refit on a second estimate), under a
  separate registration with the submission-quality image.
- **If the owner sees letters only on marked windings,** a weaker candidate, handled the same way.
- **If the owner sees none,** this band shows no letters under this pipeline on this estimated axis, weaker evidence
  than a blank band on a published axis.

Seven eligible bands now wait for the owner's eye: PHerc. 0826, 0358, 0813, 0800, 0125, 0257 and this one, each with a
look-first page, all linked from `look_here.html`.

## What this does not show

1. **Anything about letters, yet.** That rests on the owner's reading of the images.
2. **The axis's accuracy.** Nothing here measures it.
3. **That a winding stays on one sheet.** The score sees sheets, not which one.
4. **A strong negative, if none are seen.** One band, unrefined, on an axis that may be tens of sheets off.
5. **That the predicted sheet is the text-bearing one.** The geometry is measured against the surface prediction.
6. **What lies beyond w129.** The papyrus continues past the fit's last winding at some angles; it was not fitted.
7. **Whether a submission built on Studio's CC BY-NC weights is accepted.** The owner decided to use them.
