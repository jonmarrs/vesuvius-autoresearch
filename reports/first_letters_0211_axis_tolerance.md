A fit whose scroll axis is 15 sheets off still reads the text where PHerc. 211's prize was won: alike along the crush, partly across it (2026-11-30)

Finding 141. Finding 119's fit of PHerc. 211's band (z 7650 to 9150) was run twice more with one change: the
published scroll axis moved by one vector, 15 sheets of the surface prediction along the crush (arm long, (dy, dx) =
(+104, +509), 520 voxels) and across it (arm cross, (+333, −68), 340 voxels). Each fit's four raw windings that reach
the winner's surface most were snapped, flattened, rendered and read by Studio as finding 137's were, and scored
against finding 121's windings (arm right) by finding 124's statistic. Registered before either fit ran:
`docs/preregistration/2026-11-29_first_letters_axis_tolerance.md` (commit `54f8ac8f`). Record:
`reports/first_letters_0211_axis_tolerance.json`, from the run's `summary.json` and each arm's `compare.json`,
`geometry.json`, `between.json`, `choose.json`, `orient.json`, gates, GPU trace and snap report. Scripts as run:
`run_axis_tolerance.sh` and `axis_tolerance.py` in `repro/first_letters/pherc0211_control/`, and the
`full-axisTAG` arms of `repro/first_letters/eligible_band/run_fit.sh`.

**Verdict `TOLERATES_15_SHEETS_PARTLY`**, by the registered table, as predicted (low confidence): arm long
`AXIS_READS_ALIKE`, arm cross `AXIS_READS_PARTLY`. **Both arms `OUTER_WINDINGS_HOLD`**, as predicted (moderate
confidence). Every step exited 0, arm right gave finding 124's r 0.8247 again, and every render sampled along the
winner's normals (all flipped, median cosines −0.9862 to −0.9983). Each fit ran on its moved axis: the SHA-256 its
log prints for `umbilicus.json` is the arm's `axis.json` (`15ad0780…`, `ea49ec62…`), not the published file's
(`b6da51b5…`), and its windings sit differently about the scroll (below). **So, as registered, a band read of PHerc.
0191 or 0257 on `vc_gen_umbilicus`'s axis may be registered, with the windings within 1,000 voxels of the estimated
axis marked unreliable in advance.** It needs about 140 GB of disk; 32 GB was free when this was written, and
freeing it is the owner's decision.

## The registered numbers

Each arm is scored on its own cells: the winner's mask cells, of 550,482, that its windings reach within 4 voxels
with finite maps.

| arm | windings | cells | cell share | r | wrong-side control | largest slid control | verdict |
|---|---|---|---|---|---|---|---|
| right (finding 121's) | w033, w034, w035, w036 | 457,405 | 0.8309 | 0.8247 | −0.0471 | 0.1141 | |
| long, 520 voxels | w026, w021, w022, w031 | 415,702 | 0.7552 | 0.8161 | −0.0714 | 0.0957 | `AXIS_READS_ALIKE` |
| cross, 340 voxels | w034, w032, w020, w033 | 357,617 | 0.6496 | 0.8362 | −0.0348 | 0.0993 | `AXIS_READS_PARTLY` |

| rule | needed | long | cross |
|---|---|---|---|
| alike: r at least the right arm's minus 0.05 | 0.7747 | 0.8161 | 0.8362 |
| alike: cell share at least 0.8 of the right arm's | 0.6647 | 0.7552 | **0.6496** |
| alike and partly: r at least twice the absolute value of each control | 0.1914 (long), 0.1986 (cross) | 0.8161 | 0.8362 |
| partly: r at least 0.40, cell share at least 0.25 | | met | met |

Arm cross misses `AXIS_READS_ALIKE` on one rule, by 0.0151 of cell share. How much a refit of this band moves the
cell share is not measured, so the miss is the registered outcome and no more than that: it is not evidence that the
cross direction is worse by any particular amount.

**The geometric line.** The median excess (finding 112's sheet-following score) of each fit's raw windings whose
median distance from the published axis is 1,000 to 1,500 voxels, against finding 119's 0.1895; the line holds at
0.1595 or above.

| fit | windings | median excess | line |
|---|---|---|---|
| published axis (finding 119) | 26 | 0.1895 | |
| long | 28 | 0.2067 | `OUTER_WINDINGS_HOLD` |
| cross | 26 | 0.233 | `OUTER_WINDINGS_HOLD` |

**Predictions.**
1. Long `AXIS_READS_PARTLY`, cross `AXIS_READS_PARTLY`, over both `TOLERATES_15_SHEETS_PARTLY`, low confidence: held
   over both and for cross; not held for long, which read alike.
2. Both arms `OUTER_WINDINGS_HOLD`, moderate confidence: held.
3. Which direction is worse was withheld. Cross reaches less of the winner's surface; long reads it nearer arm
   right's r. Neither difference is measured against refit noise.

## Described

**Sheets between the axes** (runs of the level-2 surface prediction on the segment between them, gap 2), at z 7700,
8000, 8400, 8800 and 9100: long 13, 16, 13, 15, 17; cross 15, 18, 15, 12, 13. Medians 15 and 15, as chosen.

**Where the windings lie.** The raw windings of each fit by their median distance from the published axis, with
their median excess:

| distance from the published axis (voxels) | published axis | long | cross |
|---|---|---|---|
| 0 to 500 | 29 windings, 0.2801 | 4, 0.0019 | 26, 0.0269 |
| 500 to 1,000 | 31, 0.1169 | 48, 0.0889 | 34, 0.163 |
| 1,000 to 1,500 | 26, 0.1895 | 28, 0.2067 | 26, 0.233 |
| beyond 1,500 | 34, 0 | 40, 0 | 34, 0 |

Within 500 voxels of the scroll's centre, neither moved-axis fit's windings follow sheets (excess 0.0019 and 0.0269
against 0.2801): the cost the registration expected at the inner windings. From 1,000 voxels out both are at least
as good as the published fit's.

**Reach.** The share of the winner's lattice points within 2 and 4 voxels of any raw winding: long 0.2676 and
0.7695, cross 0.1422 and 0.549, against 0.2616 and 0.8189 for finding 119's fit. The four chosen windings' points
within 4 voxels: long 132,977, 102,052, 91,256 and 68,300 (the fifth, w025, 52,939); cross 121,803, 118,142,
15,153 and 14,929 (the fifth, w019, 8,467).

**Each winding**, on its arm's own cells (arm right as in finding 137):

| arm | winding | cells | r |
|---|---|---|---|
| long | w026 | 142,698 | 0.8349 |
| long | w021 | 79,701 | 0.7934 |
| long | w022 | 94,056 | 0.8127 |
| long | w031 | 99,247 | 0.8206 |
| cross | w034 | 130,044 | 0.849 |
| cross | w032 | 139,908 | 0.8739 |
| cross | w020 | 24,909 | 0.5883 |
| cross | w033 | 62,756 | 0.8013 |

In arm cross two windings carry 0.75 of the cells, and the third and fourth reach little of the winner's surface.
Read with the reach above, the cross fit lost cells because fewer of its windings come near the winner's sheet, not
because the windings that do are read worse. This is a reading of the numbers, not a separate measurement.

**Common cells.** Long and right share 397,574 cells (share 0.7222): r 0.8241 and 0.8324. Cross and right share
342,617 (0.6224): r 0.8392 and 0.8363. Only the moved-axis arm reaches 0.0329 (long) and 0.0272 (cross) of the
mask cells. With the background left in, r is 0.7225 (long) and 0.7321 (cross), against 0.7383. Transfer distances,
median and 95th percentile: long 2.05 and 3.58 voxels, cross 2.04 and 3.55, right 1.94 and 3.45.

**The snap** (one pass, the recipe's):

| arm | winding | median offset | 90th percentile | already on the sheet | rejected |
|---|---|---|---|---|---|
| long | w026 | 1.24 | 3.38 | 0.632 | 0.066 |
| long | w021 | 1.40 | 3.72 | 0.554 | 0.095 |
| long | w022 | 2.73 | 5.68 | 0.255 | 0.128 |
| long | w031 | 0.88 | 3.15 | 0.703 | 0.058 |
| cross | w034 | 1.38 | 5.27 | 0.506 | 0.100 |
| cross | w032 | 1.56 | 3.90 | 0.553 | 0.067 |
| cross | w020 | 2.19 | 5.58 | 0.324 | 0.155 |
| cross | w033 | 3.47 | 7.47 | 0.213 | 0.177 |

## What it means

- At this place, an axis 15 sheets off costs the read little where the fit's windings reach the winner's sheet:
  r 0.8161 and 0.8362 against 0.8247. What it can cost is reach: across the crush, the fit put fewer windings on
  the winner's sheet (0.549 of the winner's points within 4 voxels of a winding, against 0.8189).
- The cost falls on the inner windings, as expected: within 500 voxels of the true centre, the moved-axis fits'
  windings do not follow sheets. From 1,000 voxels out they do, as well as the published fit's.
- So, by the registered rule, a band read of PHerc. 0191 or 0257 may be registered on `vc_gen_umbilicus`'s axis
  (published grids, seed 1, three repeats), with the windings within 1,000 voxels of that axis marked unreliable
  before any page is looked at. It needs about 140 GB of disk against 32 GB free; the renders of the five bands
  already read (167 GB, regenerable, not referenced by the look-first pages) are the candidate, and the owner
  decides.

## Limits

1. One place on one scroll: PHerc. 211, crushed and anticlockwise, with the text 316 to 906 voxels from the axis.
2. One magnitude, 15 sheets, in two directions, one seed each. `vc_gen_umbilicus` was 13 to 50 sheets off on
   PHerc. 0813 and 8 to 30 on 0826; 30 to 50 sheets is not tested here, and whether PHerc. 0191, 0257 and 0268
   fall among the close or the far cases is not known.
3. Refit-to-refit variation of r and cell share at this place is not measured. Arm cross's 0.0151 miss of the
   alike rule is inside what an unmeasured refit could move.
4. The distance bins are measured from the published axis, which a band read on an estimated axis will not have.
   The registered rule marks windings by distance from the estimated axis instead.
5. "Sheets" are runs of the level-2 surface prediction on a straight segment, an instrument, not a count of papyrus
   layers. "Reads" means agreement with Studio's map of the winner's surface on the cells within 4 voxels of it.
   Four windings per arm, chosen by reach; Studio only.

## Cost

| step | long | cross |
|---|---|---|
| shift, between | 1 s | 2 s |
| fit (30,000 steps) | 10,810 s | 10,437 s |
| quality | 394 s | 372 s |
| geometry | 2 s | 3 s |
| choose | 56 s | 54 s |
| snap | 11 s | 11 s |
| flatten | 256 s | 219 s |
| orient | 1 s | 1 s |
| render | 192 s | 200 s |
| planes | 38 s | 38 s |
| infer | 674 s | 702 s |
| compare | 15 s | 13 s |

With the check, the rebuilt renders' presence check and the summary (5 s), 24,507 s in all: 6 h 48 min 27 s,
against the registration's estimate of 7 to 8 hours. The fits peaked at 10,611 and 10,199 MiB of GPU memory, and
the arms at 14,481 and 14,483 MiB (all processes). Each arm wrote about 3.5 GB: the fit 0.74 GB, its renders
2.3 GB, maps and planes about 0.4 GB.
