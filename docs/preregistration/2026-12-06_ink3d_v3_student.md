# Pre-registration: a 9 µm 3D ink model taught by Reader V3 on PHerc. 0125's fitted windings, scored on PHerc0841

**Written 2026-12-06, before Reader V3 has run on any PHerc. 0125 render, before any label has been made and before
any training.** Finding 143. Approved by the owner on 2026-12-06 as a bounded pilot with a kill test.

## The question

On 2026-12-01 villa opened a \$150,000 3D Ink Detection prize (`scrollprize.org/docs/34_prizes.md`, villa #2830,
#2836, #2857): a method that predicts ink from one CT crop of at most 2.5 mm, with no segmentation, judged on the
top third in z of each of the 13 Grand Prize volumes, which are 8 to 9 µm scans and may not be used for training in
any form. Deadline 2027-01-10. On 2026-12-05 villa released `stos` (#2872; checkpoint `scrollprize/stos`
`stos-25.57m-linear-fs4.pt`, MIT), a 3D U-Net trained on sparse 3D scribbles in 2.4 µm scans of six scrolls only.
villa #2877 (open) scores it on PHerc0841, a scroll it was not trained on and that is not reserved, against the
organisers' ink labels: mean AUC over three segments **0.550 at the mesh point on the 9.366 µm scan** (0.571 on the
2.403 µm scan), where the 2D Reader V3 scores 0.875 at the same points.

Our First Letters chain already puts fitted windings on the 9 µm Grand Prize scans and reads them with 2D readers.
**Can a 3D model trained at 9 µm on Reader V3's reading of one band's windings detect PHerc0841's labelled ink
better than stos does?**

## Done before this was written (harness and geometry only; no ink of PHerc. 0125 read)

- **The harness reproduces #2877.** villa's `stos` runs from the source of villa `20d3626e9` in a Python 3.14 venv
  with villa's lock pins (torch 2.12.1+cu130, numpy 2.4.6, pyarrow 26.0.1, zarr 3.2.1), with a pure-Python stand-in
  for the native `vc_reader` (`repro/ink3d/shim/`) and local copies of only the CT chunks needed
  (`repro/ink3d/chunks.py`; a guard makes any read of an unfetched chunk raise). #2877's benchmark file at its head
  `50f8c08a` (sha256 `0c4c0d8a...`), unedited, on the 9.366 µm scan: stos (sha256 `6f6e11ce...94ba`) scores
  **0.550 at the point, 0.546 band max**, and per segment 0.503/0.495, 0.562/0.550, 0.586/0.592: #2877's table to
  the third decimal (`repro/ink3d/run_bench.sh`, 156 s).
- **The render geometry is exact.** On PHerc. 0125 winding w028 (a 256-pixel patch, all 18 layers), the CT sampled
  where `lift.py` places each render pixel (grid position (pixel + 0.5) × 0.05, layer i at i − 8.5 voxels along the
  grid normal as rendered) matches the render at r 0.9993, median difference 0.59 grey levels over 1,179,648 voxels;
  without the half-pixel shift r 0.9513; with the normal negated 0.16 (`lift.py check`).
- **Box candidates counted** (geometry only): the trusted nodes of the band's windings in 512-voxel cubes at z 10744
  to 11255 range from 1 to 26,414 per cube over 74 cubes.

Studio's maps of this band (finding 139) exist on this machine; nothing here reads them.

## Design

**Teacher.** Reader V3 (MIT; Hugging Face `domenicor046/reader-v3` revision `aee1d64b`, sha256 `ea405417...`),
run exactly as finding 120 ran it (`repro/first_letters/pherc0211_control/run_reader_v3.sh`: the PHerc. 343 recipe's
venv with villa `0fb38c45`, `vesuvius.ink_detection.inference.infer`, overlap 0.5, Hann blending, batch 4,
`--direction both`) at depth 0: the 17 layers 25 to 41 of the 66-layer frame, which are layers 1 to 17 of the band's
18-layer renders (`render_frame.py`). The map used is the `_reverse` output: finding 120's reading side on a render
whose layers run outward, as the band read rendered every PHerc. 0125 winding (finding 120 also found depth 0 its
best depth, r 0.6412). It runs on the windings with a trusted node in a chosen box.

**Boxes** (`lift.py boxes`): cubes of 512 voxels at z 10744 to 11255 (centre 11000) on an x-y grid of pitch 512;
candidates hold at least 15,000 trusted nodes (band_geometry.py's class 255: within 2 voxels of the predicted sheet,
layers running outward); six drawn without replacement by `numpy.random.default_rng(143)`. **The first five are the
training boxes, the sixth the held-out box.** All read below z 13893, where PHerc. 0125's reserved region begins
(two thirds of 20,840); the chunk plan refuses anything at or above it.

**Labels** (`lift.py labels`): every 4th render pixel in each direction, on a trusted node, inside a box; the point
on the winding surface (layer offset 0; the teacher's 17 layers centre half a voxel outward of it); `ink` = the
map's value / 255. One parquet row per point (`points_zyx`, float `ink`), which stos reads as soft targets
(categories `ink` at 0.5 or more, else `no_ink`). Held-out box rows go to a separate file and are never trained on.

**CT.** The chunks within stos's own training margin (`required_chunk_coords`: ⌈√3 × 128 × 1.4⌉ + 8 + 2 = 321
voxels) of every training label, and within 136 of every held-out label, fetched from the public bucket as stored.

**Student** (villa `stos.train` at `20d3626e9`, this venv, one GPU): `--init-from` the stos checkpoint, with the
README's fine-tune settings except the GPU count: `--max-queries 8192 --tube-radius 0 --papyrus-threshold 0.25
--ink-anchor-share 0.40 --ink-loss-share 0.30 --learning-rate 3e-4 --final-learning-rate 3e-5`, warm-up 1,000
updates, cooldown over the last 20%, bfloat16, no compile, seed 0. **16 crops per update** (the README's 8 GPUs ×
8 = 64 does not fit one shared GPU): `--batch-size B --parts 16/B` with B the largest of 8, 4, 2 (tried in that order)
whose 20-update smoke run, beside the running loop, completes and peaks under the GPU memory the other processes
leave (24,564 MiB less their peak during the smoke, less 1,024; `run_train.sh smoke`, `pilot.py budget`). **Updates U** = the smoke run's rate × 30 hours, rounded down to a thousand, at most 20,000. The model scored
is the EMA teacher weights at update U.

**Score** (`run_bench.sh`, the same command as the harness check): #2877's benchmark, 9.366 µm scan, default tiles.

## Verdict (registered)

On the mean over the three segments of AUC at the mesh point on the 9.366 µm scan:

| verdict | when | consequence |
|---|---|---|
| `STUDENT_CLEARS` | ≥ 0.65 (stos + 0.10) | the route works at the judged resolution: bring the owner a scale-up (more boxes, bands and scrolls) |
| `STUDENT_BELOW` | < 0.65 | stop: report, and nothing further on this route without a new decision |

Kept with the verdict, deciding nothing: the band max, each segment, each offset; the held-out box (student against
teacher: AUC with teacher ≥ 0.5 as ink, and Pearson r); the training loss curve; whether the student is below stos
(≤ 0.550).

**Predictions.** `STUDENT_CLEARS`, at about 0.68 (confidence low to moderate). Held-out box agreement AUC about 0.80.

## Limits stated in advance

- One scroll, one band, five boxes, one seed, one teacher; no ground truth on PHerc. 0125, so the student learns the
  teacher's reading, including its errors. The kill line asks only that it beat stos clearly on another scroll.
- Labels sit on the winding surface; the teacher reads a slab of 17 layers. The benchmark's band max covers ±4 voxels.
- PHerc0841's labels are drawn on the 2.403 µm canvas and carried to the 9.366 µm mesh by #2877's map (its residual
  ≤ 2.5 px). Its six default tiles are #2877's choice.
- stos-init is not tested against training from scratch.

## Amendment 1 (2026-12-06, 22:05 PST, before any label was made and before any training; the owner's decision)

The design assumed training beside the running loop. Measured from 21:29 to 21:49 at 10-second intervals, the loop's
training process holds about 22 GB of the 24,564 MiB card for most of each cycle (its own recorded peak is about 9 GB;
the rest is PyTorch's cache, which only that process can release). Memory frees only at a cycle's end. 10 GB or more
was free in 17% of samples, so no micro-batch could hold for 30 hours. The owner chose to pause the loop for the
training phase:
- `run_pilot.sh` stops the loop (`stop.sh`) before the smoke runs, and lifts the pause after the scores, or on any
  exit after pausing. The cron watchdog then restarts the loop within 5 minutes.
- The smoke rule keeps its form; "the other processes" are then whatever else is running.

The teacher step runs beside the loop. A winding that runs out of GPU memory is retried with the same command (commit
`a06ee192`), so its outputs are unchanged. Teacher maps of 39 windings existed when this was written; none has been
viewed or used.

## Data handling

PHerc. 0125 is an eligible First Letters scroll. Its teacher maps, labels and the student's predictions on it stay
on this machine and are never viewed as images; the report carries numbers only. Nothing is trained on PHerc0841 or
on any reserved region. The student checkpoint stays local; any release is the owner's decision.
