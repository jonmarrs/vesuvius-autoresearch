A band fit's inner windings do not reliably flag a wrong scroll axis: PHerc. 0826 flagged by 0.003, PHerc. 0813 not flagged (2026-12-13)

Finding 145. Two eligible bands whose hand-placed axes are published, PHerc. 0813 (finding 129's band, z 9996 to
11496) and PHerc. 0826 (finding 114's band, z 10250 to 11750), were fitted again with one change: the scroll axis was
`vc_gen_umbilicus`'s estimate, which misses both. The question was whether the windings within 500 voxels of the axis
the fit used then stop following the sheets, as they did when finding 141 moved PHerc. 211's axis 15 sheets. Registered
before either refit ran: `docs/preregistration/2026-12-09_first_letters_axis_check.md` (commit `73c4bda3`). Record:
`reports/first_letters_axis_check.json`, from `axis_check.py`'s output, the run log, each fit's gate, log and quality
record, the published-axis fits' quality records and the memory-pressure traces. Scripts as run: `axis_check.py`,
`run_fit.sh` (its `full-axisTAG` arm) and `run_quality.sh` in `repro/first_letters/eligible_band/`.

**Verdict `CHECK_FLAGS_ONE`**, against the prediction `CHECK_FLAGS_BOTH` (moderate confidence): PHerc. 0826 `FLAGGED`,
PHerc. 0813 `NOT_FLAGGED`. **As registered, the check is not used:** no fit-only test of the axis stands before a read
on an estimated axis, PHerc. 0268's included. Every step exited 0 and each fit ran 30,000 steps on its registered
estimate. PHerc. 0826's fit was rerun once after systemd-oomd killed the first attempt before its first step (below).

## The registered numbers

The windings closer than 500 voxels to the axis the fit used, by `axis_split.py`'s area-weighted distance:

| scroll | estimate | inner windings | median excess | positive | published-axis fit, seen before | verdict |
|---|---|---|---|---|---|---|
| PHerc. 0813 | `b7e48eb0…` | 29 (w010 to w038) | 0.0249 | 0.5862 | 0.0245 (16) | `NOT_FLAGGED` |
| PHerc. 0826 | `042a589a…` | 28 (w010 to w037) | −0.003 | 0.25 | 0.039 (13) | `FLAGGED` |

On PHerc. 0813, 29 windings near the estimate have a median excess of 0.0249, 17 of them positive, against 0.0245 for
the published-axis fit's 16. On PHerc. 0826, 28 windings have a median of −0.003, 7 of them positive. Each fit's log
prints the SHA-256 of the axis it read, and both are the registered estimates.

## What it means

- **PHerc. 0813's wrong axis is not visible in the fit.** The estimate lies 350 to 1,400 voxels from the hand-placed
  axis over the band's lower 1,000 slices (below). Yet the inner windings follow the sheets as well as on the published
  axis (0.0249 against 0.0245), and the whole band scores close to finding 129's fit (median excess 0.0733 against
  0.091, positive share 0.8917 against 0.9167). Neither the registered sign nor the band-wide quality marks it.
- **PHerc. 0826's flag is narrow.** All 28 inner values lie between −0.0097 and +0.0091. This band's excess is low
  under either axis (band median 0.0013 refitted, 0.0043 published). On this scroll, finding 116 showed the score
  cannot tell a spiral that follows the sheets from one that must cross them. A median of −0.003 has the registered
  sign but no margin.
- **The record so far.** Thirteen fits have been measured this way. On the published axes and on the two estimates
  that went on to be read (PHerc. 0257 and 0191), all nine values are positive. Of the four fits on known-wrong axes,
  three are at or below zero: finding 141's two moves on one scroll, and PHerc. 0826 by 0.003. The fourth, PHerc.
  0813, is positive. So a positive value does not mean the axis is right. Whether a negative value reliably means a
  wrong one rests on three fits, two of them on one scroll.
- **For PHerc. 0268**, the last eligible scroll our pipeline can fit, there is no fit-only way to know whether its
  estimated axis is right. Findings 142 and 144 marked the windings within 1,000 voxels of an estimated axis unreliable
  in advance and let the read show what it shows. That remains the default and is not a check.

## Described, deciding nothing

**The same windings, binned by distance from the estimate and from the hand-placed axis** (windings, median excess,
positive share):

| scroll | axis | 0–500 | 500–1,000 | 1,000–1,500 | 1,500 and beyond |
|---|---|---|---|---|---|
| PHerc. 0813 | estimate | 29, 0.0249, 0.5862 | 15, 0.1003, 0.9333 | 24, 0.053, 1.0 | 52, 0.1132, 1.0 |
| PHerc. 0813 | hand-placed | 4, 0.041, 0.5 | 33, 0.0364, 0.697 | 14, 0.0583, 0.9286 | 69, 0.0998, 1.0 |
| PHerc. 0826 | estimate | 28, −0.003, 0.25 | 4, 0.004, 0.75 | 3, 0.0452, 0.6667 | 85, 0.0198, 0.7412 |
| PHerc. 0826 | hand-placed | 0 | 31, −0.0026, 0.2903 | 3, 0.0452, 1.0 | 86, 0.0172, 0.7326 |

None of PHerc. 0826's refitted windings comes within 500 voxels of its hand-placed axis. Its outermost 34 windings
(w096 to w129) have excess within 0.002 of zero.

**`run_quality.sh`'s summary of each refit, against the same band's published-axis fit:**

| scroll | fit | windings scored | median excess | p10 | p90 | positive share | on-sheet median |
|---|---|---|---|---|---|---|---|
| PHerc. 0813 | estimate (this finding) | 120 | 0.0733 | −0.0009 | 0.1415 | 0.8917 | 0.3004 |
| PHerc. 0813 | published (finding 129) | 120 | 0.091 | 0.0051 | 0.162 | 0.9167 | 0.2961 |
| PHerc. 0826 | estimate (this finding) | 120 | 0.0013 | −0.0055 | 0.1114 | 0.625 | 0.1482 |
| PHerc. 0826 | published (finding 114) | 120 | 0.0043 | −0.0071 | 0.1665 | 0.5917 | 0.1744 |

**How far each estimate lies from the hand-placed axis in the band.** Measured after the verdict, for this report:
the (x, y) distance in voxels at every 250th slice, both axes linear between their control points.

| PHerc. 0813, z | 9996 | 10246 | 10496 | 10746 | 10996 | 11246 | 11496 |
|---|---|---|---|---|---|---|---|
| voxels | 1402.6 | 1042.2 | 1293.4 | 519.3 | 353.4 | 28.7 | 29.2 |

| PHerc. 0826, z | 10250 | 10500 | 10750 | 11000 | 11250 | 11500 | 11750 |
|---|---|---|---|---|---|---|---|
| voxels | 570.6 | 591.9 | 488.3 | 988.9 | 849.5 | 1368.0 | 60.3 |

Finding 141 moved the axis by one constant vector (520 and 340 voxels). These estimates wander by about 1,000 voxels
within one band, and PHerc. 0813's is within 30 voxels of the hand-placed axis over the band's top 250 slices. One
possible reason PHerc. 0813's inner windings still follow the sheets is that the fit can follow the part of the band
where the axis is nearly right. That is post hoc and untested.

## How it was run

In `repro/first_letters/eligible_band/` at the registration commit, for PHerc. 0813 and then PHerc. 0826:
- PHerc. 0813 kept its distance field; PHerc. 0826's was rebuilt.
- Each scroll was fetched, its dataset made, then `run_fit.sh full-axisvcgen` ran with `FL_AXIS` naming
  `vc_gen_umbilicus`'s estimate, then `run_quality.sh full-axisvcgen`.
- `axis_check.py` then ran over both.

The fit is villa's defaults and the recipe's overrides (30,000 steps, seed 1), with only the scroll axis replaced: it
reads a copy of the band's dataset whose `umbilicus.json` is the estimate. `axis_check.py` refuses a fit whose copy has
a different SHA-256.

## The rerun

The registered procedure ran once, as unit `f145`, from 2026-12-09 23:15 PST. PHerc. 0813 finished (fit and quality
exit 0), and so did PHerc. 0826's downloads, dataset and distance field. At 2026-12-10 04:31:14, two minutes into PHerc.
0826's fit, systemd-oomd killed the unit: memory pressure on `user@1000.service` had stayed above 50% for more than
20 s while the fit built and loaded its resident pools (pressure peaked at 72.21%, 10 of 54 samples above 50%). The
fit's last line was `Creating optimizer`, so no optimisation step ran. The only things in its folder were the dataset
copy and an empty patch folder. The registration does not say what to do after such a kill.

On 2026-12-13 the steps that had not finished were rerun once from the same commit, as unit `f145-0826`: PHerc. 0826's
fit, its quality step and `axis_check.py`.
- The killed attempt's folder and log were kept, renamed with `.oomd-killed-2026-12-10`.
- The two resident pools the killed attempt had finished building were reused. Villa writes a pool's `meta.json` last,
  so a pool that has one is complete.
- The file cache was dropped before the rerun.

Nothing else changed. No result of either scroll was looked at before the rerun was decided. Pressure in the rerun
peaked at 42.99% (none of 6,085 samples above 50%).

## What it cannot do

- **Measure PHerc. 0257's, 0191's or 0268's axis.**
- **Describe a single axis error.** Each estimate's error varies by about 1,000 voxels within the band, so "13 to 50
  sheets" and "8 to 30 sheets" describe the scroll, not one offset.
- **Settle the sign with this sample.** Four wrong-axis fits on three scrolls; the one flag here is 0.003 below zero.
- **Disclosure.** PHerc. 0813 and 0826 are eligible. Nothing was rendered or read, and the record carries fit numbers
  only.

## Cost

- **Compute:**
  - PHerc. 0813: 4 h 23 min, of which the fit took 11,278 s and the quality step 1,084 s.
  - PHerc. 0826: 4 h 15 min, of which the fit took 10,526 s and the quality step 1,710 s, plus the killed attempt's
    2 min.
  - Peak GPU memory 12,659 and 11,637 MiB.
- **Training loop:** paused from 2026-12-09 23:15 to 2026-12-13 15:20 (3 d 16 h). For 3 d 7 h 24 min of that, the
  unit was dead after the kill: oomd had also closed the terminal of the session that started it, and nothing noticed
  until 2026-12-13.
- **Disk:** 109 GiB free at the start and 67 GiB at the end. The downloaded inputs and tracks (PHerc. 0813 27 GiB,
  PHerc. 0826 18 GiB) are kept until the owner decides.
- **Nothing was uploaded.**
