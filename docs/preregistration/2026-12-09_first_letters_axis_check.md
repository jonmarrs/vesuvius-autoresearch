# Pre-registration: does a band fit flag a wrong scroll axis? PHerc. 0813 and 0826 refitted on `vc_gen_umbilicus`'s axes

**Written 2026-12-09, before either refit exists.** Finding 145. The owner approved the run and the disk it needs on
2026-12-09. No read, no render and no image: this measures fits only.

## The question

Findings 142 and 144 fitted and read bands of PHerc. 0257 and 0191 on `vc_gen_umbilicus`'s estimated axes, and
nothing measured those axes. Finding 141 moved PHerc. 211's published axis 15 sheets: the windings within 500 voxels
of the true centre then stopped following the sheets. If the same shows when distance is measured from the axis the
fit used, the fit could flag a wrong axis before a read is spent on it. PHerc. 0268 is the last eligible scroll our
pipeline can fit. It has only an estimated axis, and the least steady estimate of the ten scrolls measured.

**Refitted on `vc_gen_umbilicus`'s estimate, which lies 13 to 50 sheets (PHerc. 0813) and 8 to 30 sheets (PHerc. 0826)
from their hand-placed axes, do the windings within 500 voxels of that estimate have a median excess at or below
zero?**

## What was seen before this was written

Exploratory, 2026-12-08, `inner_excess.py` in the session scratchpad, not registered. The table covers every kept band
fit. Each raw winding is placed by its area-weighted distance from the axis that fit used (`axis_split.py`'s measure),
and the table gives the median excess of the windings under 500 voxels:

| fit | axis | windings | median excess | positive |
|---|---|---|---|---|
| PHerc. 211, winner band | published | 23 | 0.2966 | 0.652 |
| PHerc. 211, default band | published | 19 | 0.0766 | 0.789 |
| PHerc. 0125 | published | 15 | 0.0837 | 0.6 |
| PHerc. 0358 | published | 18 | 0.036 | 0.778 |
| PHerc. 0800 | published | 19 | 0.066 | 0.579 |
| PHerc. 0813 | published | 16 | 0.0245 | 0.625 |
| PHerc. 0826 | published | 13 | 0.039 | 0.538 |
| PHerc. 211, winner band, axis moved along the crush (f141) | moved 15 sheets | 10 | -0.0398 | 0.3 |
| PHerc. 211, winner band, axis moved across the crush (f141) | moved 15 sheets | 10 | -0.0284 | 0.4 |
| PHerc. 0257 | estimated | 18 | 0.0854 | 0.833 |
| PHerc. 0191 | estimated | 18 | 0.0394 | 0.833 |

Every published axis is positive and both moved axes are negative. But the wrong-axis evidence is two fits on one
scroll, and that scroll has the highest published-axis value. PHerc. 0813's published-axis value (0.0245) is close to
zero. This test adds two wrong axes on two other scrolls, chosen because the estimator is known to miss on them.

## Procedure

In `repro/first_letters/eligible_band/`, for PHerc. 0813 and then PHerc. 0826, each step only if the one before it
exited 0. The estimated axes are the files written on 2026-11-29 (`FL_ROOT/axis_tools/`):
- **PHerc. 0813:** `pub_PHerc0813/umbilicus_est.json`, SHA-256
  `b7e48eb036a61ba097b58808533d25c5fa279b5a2c24d8ec68c54169ee4008c2`.
- **PHerc. 0826:** `pub_PHerc0826/umbilicus_est.json`, SHA-256
  `042a589a2d32dcce2c68211dc8cd9d305dee07669bffb134806b4153d6542679`.

```sh
# PHerc. 0813: finding 129's band, z 9996 to 11496; its distance field (work/surf_sdt) is kept from finding 129
export FL_SCROLL=PHerc0813 FL_Z_BEGIN=9996 FL_Z_END=11496
bash setup/fetch_volumes.sh && bash setup/fetch_tracks.sh && bash setup/make_dataset.sh &&
FL_AXIS=$FL_ROOT/axis_tools/pub_PHerc0813/umbilicus_est.json bash run_fit.sh full-axisvcgen &&
bash run_quality.sh full-axisvcgen

# PHerc. 0826: finding 114's band (read in finding 125), the default z 10250 to 11750; its distance field is rebuilt
export FL_SCROLL=PHerc0826
bash setup/fetch_volumes.sh && bash setup/fetch_tracks.sh && bash setup/make_dataset.sh && bash run_sdt.sh &&
FL_AXIS=$FL_ROOT/axis_tools/pub_PHerc0826/umbilicus_est.json bash run_fit.sh full-axisvcgen &&
bash run_quality.sh full-axisvcgen

python -I axis_check.py <record>.json \
  --run PHerc0813=$FL_ROOT/pherc0813_band=b7e48eb036a61ba097b58808533d25c5fa279b5a2c24d8ec68c54169ee4008c2 \
  --run PHerc0826=$FL_ROOT/pherc0826_band=042a589a2d32dcce2c68211dc8cd9d305dee07669bffb134806b4153d6542679
```

The fit is finding 141's arm (`run_fit.sh full-axisTAG`): villa's defaults and the recipe's overrides, with only the
scroll axis replaced. The fit reads a copy of the band's dataset whose `umbilicus.json` is the estimate, and
`axis_check.py` refuses a fit whose copy does not have the registered SHA-256. `fetch_volumes.sh` writes the
hand-placed (published) axis into the band's own `dataset/umbilicus.json`, as for the first fits; `axis_check.py`
reads it only for the described bins.

The measure (`axis_check.py`, tested in `tests/test_first_letters_axis_check.py`) works on each raw winding that
`run_quality.sh` scored. A winding's distance is the area-weighted median of its nodes' slice-plane distances from the
axis the fit used: `axis_split.py`'s `winding_distance`, finding 142's correction. A winding closer than 500 voxels is
inner. A winding with no area has no distance and is in no bin.

## Verdict, fixed now

Per scroll, from the unrounded median excess of the inner windings:
- **FLAGGED:** at or below 0;
- **NOT_FLAGGED:** above 0;
- **NO_INNER_WINDINGS:** no winding is closer than 500 voxels. The check cannot flag then, and this counts as not
  flagged.

Over the two scrolls:
- **CHECK_FLAGS_BOTH:** both flagged. The sign becomes the axis check run before any read on an estimated axis
  (PHerc. 0268 first) and is reported beside the fit verdict. PHerc. 0257's and 0191's positive values are then
  reported as passing it, which is still not a measurement of either axis.
- **CHECK_FLAGS_ONE or CHECK_FLAGS_NEITHER:** the check is not used.

Described, deciding nothing:
- the same windings binned at 0–500, 500–1,000, 1,000–1,500 and 1,500 voxels and beyond, from both the estimate and
  the hand-placed axis;
- `run_quality.sh`'s own summary of each refit, against the same band's published-axis fit (findings 129 and 114).

## Predictions

**CHECK_FLAGS_BOTH, moderate confidence.** PHerc. 0826 is the less sure: its estimate is nearer (8 to 30 sheets) and
its published-axis fit's value is low (0.039).

## What it cannot do

- **Validate the check for errors under 8 sheets.** Finding 141 tested 15.
- **Show that a positive value means a right axis.** There are three wrong-axis scrolls at most.
- **Measure PHerc. 0257's or 0191's axis.**
- **Disclosure.** PHerc. 0813 and 0826 are eligible. Nothing is rendered or read, and the record carries fit numbers
  only.

## Cost and when it runs

- **Compute:** about 4 to 5 hours a scroll, most of it the 30,000-step fit on the GPU. The scrolls run one after the
  other. The training loop is paused for the run, as allowed for campaign runs, and restarted after it.
- **Disk:**
  - per scroll: inputs about 12 GB, tracks 17 GiB (PHerc. 0813) or 11 GiB (PHerc. 0826), a 12 GB distance field
    (PHerc. 0826 only) and fit outputs under 1 GB;
  - **PHerc. 0813 starts only with at least 60 GiB free and PHerc. 0826 with at least 66 GiB**, as `df -B1G`
    reports it;
  - the owner approved freeing about 68 GB of re-downloadable data for this on 2026-12-09, each part deleted after
    a SHA-256 manifest;
  - the inputs downloaded here are kept after the run until the owner decides.
- **Nothing is uploaded.**
