# Pre-registration: does a fit whose scroll axis is 15 sheets off still read the text where PHerc. 211's prize was won?

**Written 2026-11-29, before any fit with a moved axis has run.** Finding 141.

PHerc. 211's First Letters prize was awarded on 2026-11-15, so the place is a positive control and may be viewed.
Studio's weights and outputs are CC BY-NC 4.0 and stay on this machine.

## The question

Three eligible scrolls have every input villa's spiral fit needs except a scroll axis: PHerc. 0191, 0257 and 0268.
Their tracks, surface predictions and lasagna volumes are published, but no umbilicus is (checked on 2026-11-29 in
the open-data bucket). The seven published axes are hand-placed: their metadata says "manual points only". Of the
17 scrolls still eligible after the PHerc. 846 awards, eight have the lasagna volumes the fit requires (read
2026-11-13). Five of those have been fitted and read here; these three are the rest.

Villa has an estimator, `vc_gen_umbilicus`, which runs on the published xy normal grids. On the seven scrolls with
a hand-placed axis it is close on three and far on three (`repro/first_letters/axis_estimate/`, run on
2026-11-29; distances over each read band's z range, sheets of the surface prediction crossed between the two axes
at z 10000, 10250, 10500 and 10700):

| scroll | median distance (voxels) | sheets between |
|---|---|---|
| PHerc. 0211 | 12 | 1, 2, 1, 2 |
| PHerc. 0125 | 80 | 0, 1, 3, 3 |
| PHerc. 343 | 145 | 2, 0, 2, 1 |
| PHerc. 0800 | 270 | 1, 3, 6, 3 |
| PHerc. 0358 | 549 | 0, 12, 15, 1 |
| PHerc. 0813 | 520 | 50, 33, 43, 13 |
| PHerc. 0826 | 689 | 30, 26, 8, 17 |

Its three repeats per slice agree to a median of 22 to 81 voxels per scroll, so the far cases are bias, not noise.
A second estimator tried on the same day (the first harmonic of sheet-crossing counts around a point) moved by up
to 277 voxels on PHerc. 343 as its one setting changed, and was dropped; on PHerc. 0358, 0800, 0813 and 0826 its
minimum lay 5 to 27 sheets from the hand-placed axis.

So the question is not which estimate is closest to the hand, but how wrong an axis the fit can take. **At PHerc.
211's winner place, does finding 119's fit with the published axis moved 15 sheets, along the crush and across it,
still put windings on the winner's sheet that Studio reads as it reads finding 121's?** Fifteen is about the median
of the far cases above. And separately: do the fit's windings well away from both axes still follow sheets?

This is a hard place for the test. The winner's surface lies 316 to 906 voxels from the published axis (5th to 95th
percentile, median about 480) and wraps all the way round it, and both moved axes pass within 30 voxels of it
somewhere. A fit whose
origin sits on the text-bearing winding is the worst case. Most windings of a band read lie much farther out, which
is what the second, geometric line measures.

## Reachability, checked before this was written

- **The fit differs from finding 119's in the axis alone.** `run_fit.sh` gains arms `full-axisTAG`: `full` with a
  copy of the dataset whose `umbilicus.json` is the file `FL_AXIS` names, as finding 137's arm copied it with the
  direction changed. Tests run the launcher's own blocks: the copy differs from the published dataset only in the
  axis, the published files are left as they were, and an arm without its file is refused. The fit's cache holds
  the lasagna and distance-field stores and patch overlays, none of which depends on the axis.
- **The shifts.** `axis_tolerance.py shift` moves every control point of the published axis by one vector. The
  vectors were chosen on the surface prediction at level 2 (`slab_PHerc0211.zarr`, chunks 10 and 11, z 7680 to
  9215), before any fit, as the smallest length in 20-voxel steps whose median count of sheets crossed over z 7700,
  8000, 8400, 8800 and 9100 reaches 15, along the crush's long axis (direction (0.20, 0.98) in (y, x), from the
  principal axes of the slice's sheets; towards +x) and across it (towards +y):
  - **long:** (dy, dx) = (+104, +509), 520 voxels; sheets 13, 16, 13, 15, 17.
  - **cross:** (dy, dx) = (+333, −68), 340 voxels; sheets 15, 18, 15, 12, 13.
- **Finding 124's arm is rebuilt and reproduces exactly.** Finding 121's renders were removed for disk on
  2026-11-24. Its four final windings were rendered again today as it rendered them (66 layers, flipped, the same
  image and sampler) under the arm name `e2e_f141right`, which leaves finding 121's own gate records as they were.
  The compare, dry-run with that rebuild as both arms, gives finding 124's numbers exactly: r 0.8247, controls
  −0.0471 and 0.1141, cell share 0.8309.
- **The geometric line runs.** `axis_tolerance.py geometry` on finding 119's fit against itself: its 26 raw
  windings whose median distance from the published axis is 1,000 to 1,500 voxels have a median excess of 0.1895
  (finding 112's sheet-following score, on the quality record of 2026-11-16), and the line reads
  `OUTER_WINDINGS_HOLD`. Its windings beyond 1,500 voxels lie past the papyrus (median excess 0), so they are left
  out; those within 1,000 voxels are within about twice either shift.
- **The weights and environment** are finding 123's, checked by SHA-256 as in findings 124 and 137.

## Procedure

`repro/first_letters/pherc0211_control/run_axis_tolerance.sh`, once:

1. **check:** finding 123's weights and the winner's `inference.py` against their SHA-256 values.
2. **right_render:** finding 121's four renders, rebuilt above; rendered again only if missing.
3. For each arm, long then cross, each step only if the one before exited 0:
   1. **shift, between:** the moved axis, and the sheets crossed between it and the published one (described).
   2. **fit:** `run_fit.sh full-axisTAG`: 30,000 steps, the recipe's overrides, villa's defaults otherwise.
   3. **quality, geometry:** finding 112's score of every raw winding, and the geometric line below.
   4. **choose:** finding 137's rule: the four raw windings with the most winner lattice points within 4 voxels.
      If none comes within 4 voxels, the arm is `AXIS_DOES_NOT_READ` with cell share 0 (finding 137's amendment 1).
   5. **snap** (one pass), **flatten**, **orient** (each render flipped or kept from its normals against the
      winner's), **render** (66 layers), **planes** (layers 41 to 26 and reversed), **infer** (the winner's command,
      `--stride 64 --blend hann`): finding 137's steps, unchanged.
   6. **compare:** finding 137's comparison, arm right (finding 121's windings, finding 124's maps) against the arm.
4. **summary:** the table below over both arms.

## The registered numbers and the verdict

**Each arm, at the text**, by finding 137's table and margins, unchanged (finding 124's statistic on each arm's own
cells; the right arm must give r 0.8247 again; every render must sample along the winner's normals):

| arm verdict | the moved-axis arm |
|---|---|
| `AXIS_READS_ALIKE` | r at least the right arm's minus 0.05 (0.7747), cell share at least 0.8 of the right arm's (0.6647), r at least twice the absolute value of each control |
| `AXIS_READS_PARTLY` | otherwise: r at least 0.40, cell share at least 0.25, r at least twice each control |
| `AXIS_DOES_NOT_READ` | otherwise, or no raw winding within 4 voxels of the winner's surface |
| `DOES_NOT_RUN` | a step fails, finding 124's r does not come out again, or a render samples against the winner |

**Over both arms:**

| verdict | rule |
|---|---|
| `TOLERATES_15_SHEETS` | both arms `AXIS_READS_ALIKE` |
| `TOLERATES_15_SHEETS_PARTLY` | neither arm `AXIS_DOES_NOT_READ` nor `DOES_NOT_RUN`, and not both alike |
| `DOES_NOT_TOLERATE_15_SHEETS` | either arm `AXIS_DOES_NOT_READ` |
| `DOES_NOT_RUN` | either arm `DOES_NOT_RUN` |

**Each arm, away from both axes** (the geometric line): the median excess of the moved-axis fit's raw windings whose
median distance from the published axis is 1,000 to 1,500 voxels, against finding 119's 0.1895 over the same range.

| line | rule |
|---|---|
| `OUTER_WINDINGS_HOLD` | at least 0.1895 − 0.03 = 0.1595 |
| `OUTER_WINDINGS_DEGRADE` | below that |
| `OUTER_NOT_MEASURED` | fewer than 10 such windings, or no score |

The margin of 0.03 is above the 0.020 that finding 115 could not tell from seed noise, and is not a measured floor.

**Described, deciding nothing:** the sheets between the axes at each z; both arms' excess in distance bins of 500
voxels; each arm against the right arm on their common cells; the share of the winner's cells only the moved-axis
arm reaches; each winding's cells and r; transfer distances; the four windings chosen and their reach.

## Predictions

1. **Long arm `AXIS_READS_PARTLY`, cross arm `AXIS_READS_PARTLY`; over both, `TOLERATES_15_SHEETS_PARTLY`.** Low
   confidence. For: finding 137's wrong-direction fit read the text alike, so the fit puts windings on sheets locally
   even when its global model is wrong. Against: here the fit's origin sits on the text-bearing winding, and the
   windings round it must curl about a point that is not the scroll's centre.
2. **Both arms `OUTER_WINDINGS_HOLD`.** Moderate confidence. At 1,000 to 1,500 voxels the shift is at most about
   half the windings' distance from the axis, and the fit's transform is free to absorb that.
3. **Withheld:** which direction is worse. The crush makes 15 sheets 520 voxels one way and 340 the other, and I
   have no reason to say whether distance or sheet count is what the fit feels.

## What each verdict does

- **`TOLERATES_15_SHEETS`:** an axis 15 sheets off reads the text even at the scroll's inner windings. Register a
  band read of PHerc. 0191 or 0257 on `vc_gen_umbilicus`'s axis (published grids, seed 1, three repeats), subject to
  disk, which the owner decides.
- **`TOLERATES_15_SHEETS_PARTLY` and both arms `OUTER_WINDINGS_HOLD`:** an estimated axis costs the inner windings.
  A band read on it may be registered with the windings within 1,000 voxels of the estimated axis marked unreliable
  in advance.
- **`DOES_NOT_TOLERATE_15_SHEETS`, or either arm `OUTER_WINDINGS_DEGRADE`:** no band read on an estimated axis. The
  axes of PHerc. 0191, 0257 and 0268 must be placed by hand (the owner, in VC3D's umbilicus tool) or by an
  estimator checked against the seven hand-placed axes by sheets crossed.
- **`DOES_NOT_RUN`:** the failure is fixed and the run repeated under an amendment.

## Limits

1. One place on one scroll: PHerc. 211, crushed and anticlockwise, where the text lies within about 20 windings of
   the centre. A round scroll, or text farther out, may tolerate more.
2. One magnitude (15 sheets) in two directions; one seed per arm. The geometric line's margin is not a measured
   floor.
3. "Sheets" are runs of the level-2 surface prediction on a straight segment (gap 2), an instrument, not a count
   of papyrus layers.
4. The estimator's errors are measured at one slab per scroll (z 9984 to 10751) for the sheet counts. Whether
   PHerc. 0191, 0257 and 0268 fall among the close or the far cases is not known, and this study does not say.
5. Studio only; four windings, chosen by reach.

## Cost and when it runs

Finding 119's fit took 3 h 32 min and finding 137's 2 h 52 min on this band (10 to 12 GB of GPU memory). The four
windings' snap, flatten, render and Studio took about 20 minutes in finding 137. Two arms: about 7 to 8 hours, run
now on an idle GPU. The rebuilt renders of four windings took 2.2 GB; about 40 GB is free.
