A 9 µm 3D ink model taught by Reader V3 on PHerc. 0125's windings scores 0.588 on PHerc0841, below the 0.65 kill line (STUDENT_BELOW); on a held-out box of PHerc. 0125 it agrees with its teacher at AUC 0.837 (2026-12-07)

Finding 143. villa's `stos` 3D U-Net (MIT, trained only at 2.4 µm) was fine-tuned at 9 µm on 2,774,612 points of
Reader V3's reading of PHerc. 0125's fitted windings, then scored with villa #2877's benchmark on PHerc0841's
9.366 µm scan, which it was not trained on. Registered before Reader V3 ran on any PHerc. 0125 render, before any
label and before any training: `docs/preregistration/2026-12-06_ink3d_v3_student.md` (commit `feff7e31`), amended
before any label or training to pause the autoresearch loop for the GPU steps (commit `c51c0415`, the owner's
decision). Record: `reports/ink3d_v3_student.json`, assembled by `repro/ink3d/report.py` (committed in `a42bd773`
while the student trained, before any score of it existed).

PHerc. 0125 is an eligible First Letters scroll. Its teacher maps, labels and the student's predictions on it stay
on this machine, and this report carries numbers only. I have not looked at any of them as images. Nothing was trained
on PHerc0841 or on any reserved region: every PHerc. 0125 chunk read lies below z 13893. The student checkpoint stays
on this machine (SHA-256 `8db9a4fa…`); any release is the owner's decision.

## Verdict: `STUDENT_BELOW`

The registered score is the mean over #2877's three segments of AUC at the mesh point, on the 9.366 µm scan:
**0.588 for the student, against 0.550 for stos** (harness run of the same command) and the kill line of 0.65 (stos +
0.10). The registered consequence: stop, report, and nothing further on this route without a new decision.

| segment | points | student at point | stos at point | student band max | stos band max |
|---|---|---|---|---|---|
| 20260220213127-w00 | 30,905 | 0.5870 | 0.5031 | 0.5792 | 0.4953 |
| 20260220214732-auto_grown_20260220144552896 | 18,750 | 0.6091 | 0.5618 | 0.6067 | 0.5499 |
| 20260221022814-auto_grown_20260220174252405 | 10,558 | 0.5686 | 0.5864 | 0.5714 | 0.5917 |
| **mean over segments** | | **0.5883** | **0.5504** | **0.5857** | **0.5456** |

Kept with the verdict, deciding nothing:
- The student is above stos by 0.0379 on the mean (so not at or below 0.550). It is above on two segments and below
  on the third (0.5686 against 0.5864).
- Across the nine offsets (−4 to +4 voxels), the student's best is 0.5907 on the first segment (at −3), 0.6151 on the
  second (at −3 and −2) and 0.5768 on the third (at −4). No offset reaches 0.65 on any segment.

## The held-out box: the student learned its teacher

On the sixth box (608,528 points that were never trained on, 513 voxels or more from the nearest training box, read
from the same windings), the student's prediction at each point against Reader V3's map there has an AUC of **0.8367**
with teacher ≥ 0.5 as ink (1.8% of points), Pearson r 0.4004. stos scores 0.5573 and r 0.0193 on the same points.
The registered prediction for this number was about 0.80.

## Predictions against the result

- Verdict `STUDENT_CLEARS`, at about 0.68 (low to moderate confidence): **failed**. The student scored 0.588.
- Held-out box agreement AUC about 0.80: **held** (0.837).

The student reproduces its teacher on unseen CT of the scroll it was trained on, and gains little on another scroll.
This test cannot say why. The registration's limits are all live: one scroll, one band, five boxes, one teacher with
no ground truth on PHerc. 0125 (so the student learns the teacher's errors too), labels on the winding surface
while the teacher reads a 17-layer slab, and PHerc0841's labels carried from the 2.403 µm canvas to the 9.366 µm mesh
by #2877's map (residual ≤ 2.5 px). Training from scratch was not tested.

## How it ran

The registered command (`repro/ink3d/run_pilot.sh`), as systemd unit `f143-pilot`, from this branch at `f53ef027`
(amendment 1 plus a trap that makes a stopped unit lift the loop pause). Steps skip outputs that already exist, so the run
resumed across three launches:
- 21:25 PST on 2026-12-06: the teacher ran out of GPU memory on w014 beside the loop. The retry was committed as
  `a06ee192`; it reruns the same command, so outputs are unchanged.
- 21:29: maps for 39 windings were written when amendment 1 was registered at 22:05. I stopped the unit at 23:14 to
  edit the script, rather than edit it while bash was reading it.
- 23:16: this launch ran to the end.

Amendment 1 is headed 22:05 PST, when it was written; it was committed at 23:15:25 (`c51c0415`). The pilot log puts
the first label step at 02:58:07 on 2026-12-07 and the training at 03:06:34, both after the commit.

| step | numbers |
|---|---|
| boxes | 6 cubes of 512 voxels at z 10744 to 11255, drawn from 37 candidates; 19,691 to 26,102 trusted nodes each |
| teacher | Reader V3 on 98 windings, 98 maps; 19,733 s of wall time summed over windings (slowest 919 s), including the minute's wait before each out-of-memory retry; the last launch's teacher step took 13,297 s; w014 needed 10 retries |
| labels | train 2,774,612 points (490,548 to 652,238 per box, 98 windings), teacher ≥ 0.5 on 2.86%, mean 0.2807; held out 608,528 points (47 windings), 1.8%, mean 0.2744 |
| CT | 4,119 chunks for training (8.04 GiB planned; 3,510 fetched, 591 absent from the bucket outside the scroll's mask and written as zeros, 18 already here) and 460 for the held-out box; stos's own chunk rule needs 4,119, none outside the plan |
| smoke | B = 8 (2 parts of 16 crops) completed 20 updates at 1.40 updates/s, peak 6,444 MiB, with nothing else on the GPU |
| budget | 1.40 updates/s × 30 h ≈ 151,000 updates, capped at the registered U = 20,000 |
| training | 20,000 updates in 8,002 s (2 h 13 min), peak 6,572 MiB; loss 0.6379 at update 1,000, 0.6009 at 20,000 |
| scores | benchmark 135 s; both held-out agreements under a minute |

The loop was paused from 03:05:32 to 05:22:37 PST on 2026-12-07, 2 h 17 min instead of the 32 hours estimated; the
watchdog restarts it after the pause is lifted.

One thing ran outside the registered steps. At about 03:15, beside the training, I checked the agreement step end to
end on 3,000 held-out points with the 20-update smoke checkpoint (19 s, AUC 0.5732 against the teacher). Its output
is not used, and it is the 1,540 MiB "other" peak in the training run's GPU samples.

## Training on PHerc. 0125 is allowed by the prize text

The review of this PR asked whether the rule excludes the whole of each Grand Prize volume from training, or only its
judged top third. The prize text at villa `20d3626e9` (`scrollprize.org/docs/34_prizes.md`) reserves "the highest-z
third of each 8–9 µm scroll volume listed under the 2027 Grand Prize (the highest 1/3 of that listed volume's z-voxel
range), plus any other scan, at any resolution, covering the same physical region", and says "All other data, at any
resolution, is yours to use however you like". PHerc. 0125's listed volume is `20250821151825` (shape 20,840 in z,
so the reserved third starts at z 13,893.3), the scan trained on here, and nothing was read at or above z 13893.

The same rule bars "any model trained on them, whether as a teacher, an initialisation or a component". The 13 listed
scrolls are PHerc. 0125, 0191, 0211, 0257, 0268, 0358, 0800, 0813, 0826, 1203, 1218, 1447 and 1545
(villa's `scrollprize.org/src/data/prizeEligibility.json`). stos's manifest lists PHerc1667, 0139, Paris4, 0814, 0009B and 0500P2, none of
them listed, so the initialisation is clear. Reader V3's training labels are 70 segments of PHerc. 0139, 0814, 0500P2,
0009B, 0343P and 0172, none listed either. Reader V3 is Reader v2 trained further on those labels, but Reader v2's own
starting weights were never checked (finding 120's registration). **So whether the teacher is clear is not
established.** PHerc0841 is not listed. This matters only if the route is taken up again, and then Reader v2's
lineage would have to be checked first.

## Changed after the score, in response to review

None of these changes alters this run's outputs, scores or verdict.
- `report.py` now applies the verdict to the benchmark's unrounded mean (0.58825…) rather than the four-place copy.
  Before, a mean from 0.64995 to just under 0.65 would have read as `STUDENT_CLEARS`. It also keeps every launch's
  steps, so a relaunch cannot drop the training run, and names the teacher times as wall time.
- `run_pilot.sh` now sets the traps that lift the loop pause before calling `stop.sh`. Before, a `stop.sh` that set
  the flag and then failed would have left the loop paused. It also skips the pause on a machine without the loop
  checkout.
- `chunks.py fetch` now refuses a volume whose `fill_value` is not 0. Absent chunks are written as zeros, and both
  volumes used here have a zero fill.

## Where to look

On this machine, in `spiral_out/ink3d/`:
- `pilot/student_9366.json`: the benchmark's full output for the student.
- `bench/stos_9366.json`: the same for stos.
- `pilot/agree_student.json` and `pilot/agree_stos.json`: the held-out agreement numbers.
- `pilot/run/`: the training log, GPU samples, settings and checkpoints every 2,500 updates.
- `logs/pilot.log`: every launch.

The teacher maps and labels are under `pilot/` and stay on this machine.
