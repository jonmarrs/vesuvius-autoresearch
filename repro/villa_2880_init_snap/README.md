# villa #2880 on real data (2026-12-18)

villa [#2880](https://github.com/ScrollPrize/villa/pull/2880) gave `lasagna/configs/init_snap.json` the
`model-init` and `init-mode` it needs to load. Its PR had no real-data run. This folder holds what was run here on
PHerc. 211 (no longer First Letters-eligible), as written in [PROTOCOL.md](PROTOCOL.md) before any fit. The record
is [villa_2880_init_snap_real_data_2026-12-18.json](../../reports/evidence/villa_2880_init_snap_real_data_2026-12-18.json).
Large inputs and outputs stay under `spiral_out/init_snap_2880` on the machine that ran them.

## Result

| step (attempt 3) | villa | exit | time | stopped at |
|---|---|---|---|---|
| start shells, `cyl_init_tool.py configs/init_cyl.json --inwards --shell-count 15` | 801e4cc82 | 1 | 101 s | shell 2: the libigl extension does not build against libigl 2.5.0 (shell 1 written) |
| before: `fit.py configs/init_snap.json` | 578541278 | 1 | 2 s | load: `stages_json: cylinder_seed missing required stage role(s): ['cyl_init']` |
| after: the same command | 801e4cc82 | 1 | 54 s | its third stage, `snap`: `active loss 'pred_dt' missing forward artifact(s)` |

After #2880 the config loads and runs its `init` and `opt` stages (500 and 1,000 steps, 23 s and 26 s), then stops:
`snap` weights a `pred_dt` channel, and villa's published lasagna predictions carry none (the manifests of PHerc. 211,
PHerc. 343 and PHerc. Paris 4 list `cos`, `grad_mag`, `nx` and `ny`). No surface was written, so by the protocol's
rule it does not "fit a surface", and the distance to the winner's sheet was not measured as registered.

**Post hoc, outside the protocol.** The `opt` stage's last snapshot, exported with villa's `fit2tifxyz.py`, lies a
median 13.3 voxels from the PHerc. 211 winner's v9 surface (38.5% of 924 vertices within 10 voxels, 63.7% within 20);
the crop it started from lay 729 voxels away, because only shell 1 was written and it passes 754 voxels from the seed.
The seed term pulled the surface across.

## With a `pred_dt` channel (protocols 2 and 3)

None of the 23 lasagna prediction sets villa publishes carries `pred_dt`. [PROTOCOL_2.md](PROTOCOL_2.md) built one
for the fit's region from villa's published PHerc. 211 surface prediction with villa's own builder
(`_compute_pred_dt_slab`, the function `predict3d --pred-dt` runs), then reran the before and after fits. After its
post hoc found the builder at fault, [PROTOCOL_3.md](PROTOCOL_3.md) fixed one line of the builder, checked the new
channel, and reran the after fit. Record:
[villa_2880_init_snap_pred_dt_2026-12-18.json](../../reports/evidence/villa_2880_init_snap_pred_dt_2026-12-18.json).

| run | `pred_dt` builder | villa (fit) | exit | time | median distance to the winner's v9 surface | within 10 voxels |
|---|---|---|---|---|---|---|
| protocol 2, before | villa's | 578541278 | 1 | 2 s | stops at load, as without `pred_dt` | |
| protocol 2, after | villa's | 801e4cc82 | 0 | 209 s | 67.6 voxels (924 vertices) | 6.9% |
| protocol 3, after | one line fixed | 801e4cc82 | 0 | 144 s | 106.9 voxels (896 within the winner's footprint) | 4.6% |

With a `pred_dt` channel the config runs all three stages and writes a surface. The surface does not stay on the
winner's sheet: by the protocols' rule it "writes a surface", and nothing here says it fits the right one. The rule's
"on the winner's sheet" needs at least 1,000 vertices, which this 924-vertex mesh cannot meet in any case.

**The builder's bug.** The builder reads the prediction into a `uint8` 0/1 mask and computes the outside distance as
`cnd.distance_transform_edt(~m_gpu)`. On `uint8`, `~` gives 254 and 255, so no voxel is background, and CuPy returns
the distance to the block's corner: 82.6 voxels at a true distance of 1, 67.9 at 48 ([check_builder.py](check_builder.py)).
Clipped at 48, every outside voxel encodes 80, as far as the encoding goes. End to end on a synthetic sheet, villa's
builder writes 80 at 20, 10 and 2 voxels from it where 108, 118 and 126 are due; with
`cnd.distance_transform_edt(m_gpu == 0)` ([the diff](pred_dt_outer_edt_fix.diff)) it writes exactly those. At 12
winner vertices near the seed, villa's channel agrees within 3 with a local recomputation at 4 and the fixed one at
12 ([check_b.py](check_b.py)). The line dates from the builder's first version (villa #836, 2026-04-27) and is the
same at villa main 728f25be9; villa's 2D builder (`_compute_pred_dt_channel`) uses a boolean mask and is correct.

**The fix does not rescue this fit.** My recorded expectation was that it would keep the surface nearer the winner's
sheet (about 75%); it ended further away.

**Post hoc, outside the protocols** ([diag_posthoc.py](diag_posthoc.py)): each run's `opt`-stage surface lies near the
winner's sheet (median 11.7 and 13.4 voxels), so `snap` starts from an equivalent place. With villa's channel, `snap`
moves the vertices a median 64 voxels into whatever predicted voxels they touch. With the fixed one, they stay on the
prediction (median signed distance −1 voxel before and after) but slide a median 512 voxels. The stage's losses rise
(total 0.13 to 0.17, peaking at 0.36), its seed terms grow from about 0 to 14 and 22, and the nearest vertex ends 430
voxels from the seed. At this seed `init_snap.json`'s `snap` stage does not keep the surface where `opt` left it.
No vertex left the region the channel was built for.

## Four more seeds (protocol 4, 2026-12-19)

[PROTOCOL_4.md](PROTOCOL_4.md), saved before any of its fits ran, repeated the after fit from four more seeds on the
winner's surface. Each seed ran with villa's channel (protocol 2's) and with the fixed one (protocol 3's). The
protocol also fixed how the bug goes to villa: as a PR if the fixed channel's surface is no further from the
winner's at 3 or more of the 4 seeds, otherwise as an issue. The seeds are rows 43 and 47 and columns 141 and 161 of
the winner's 20-voxel grid, about 200 voxels from the first seed, because the data box is barely larger than one fit.
So this measures how much the outcome depends on where the fit starts, at one place, not across the scroll. Record:
[villa_2880_init_snap_pred_dt_seeds_2026-12-19.json](../../reports/evidence/villa_2880_init_snap_pred_dt_seeds_2026-12-19.json).

| seed (x y z) | median distance to the winner's v9 surface, villa's channel | the fixed channel |
|---|---|---|
| 3335 4056 8471 | 19.4 voxels | 21.0 voxels |
| 2953 3963 8443 | 54.2 voxels | 160.6 voxels |
| 3329 4061 8551 | 43.2 voxels | 149.2 voxels |
| 2945 3969 8522 | 58.6 voxels | 131.6 voxels |

All eight fits wrote a 924-vertex surface (exit 0, 60 to 71 s each with the GPU to themselves). The fixed channel's
surface is further from the winner's at all four seeds, by 1.5 voxels at the first and 2.2 to 3.5 times as far at
the others, as it was at protocol 2's seed. By the rule, an issue. At most 30 of a surface's 924 vertices came within
64 voxels of the data box's faces, in either arm. My recorded expectation (an issue, about 65%) held.

The fits ran with the autoresearch loop stopped, on the owner's go: [run4_with_loop_stop.sh](run4_with_loop_stop.sh)
stopped it once its cycle had been recorded (08:20:06 PST), and its watchdog restarted it at 08:30:01
([run4_orchestrate.log](run4_orchestrate.log)).

[uint8_edt_snippet.py](uint8_edt_snippet.py) shows the bug in a few lines, under the fit's venv: on a 96³ `uint8`
mask holding one sheet, the builder's expression gives 83.72, 88.0, 101.9 and 116.76 voxels at true distances of 1,
8, 28 and 47, and `~m` has no background voxel.

**What the channels hold** (added after the fits, same record). Over the region built, villa's channel puts four
values in the outside range (≤ 127): 80 at 82.1% of those voxels, and 92, 104 and 116 ([channel_values.py](channel_values.py)).
The three are 2×2 blocks at the surface's edge. The builder's writer halves y and x with `cv2.resize(INTER_AREA)`,
which averages k surface voxels (128) and 4 − k outside voxels (80) to 80 + 12k
([writer_downsample_check.py](writer_downsample_check.py), with villa's encode and writer step on a synthetic sheet).
Before that step every outside voxel is 80, as the README says above. The fixed channel holds 48 values, 80 to 127.

## Deviations

* Attempts 1 and 2 stopped on build dependencies this machine lacked (ninja for lasagna's CUDA kernels; libigl and
  Eigen headers), before any fit. Amendment 1, before any fit, grew the shells inward; the protocol's rule then used
  the one shell written.
* The environment is not villa's: vc_reader built CPU-only; CUDA 13.0's compiler from NVIDIA's PyPI wheels; Boost,
  concurrentqueue, lz4, libpng, libigl 2.5.0 and Eigen 3.4.0 from source ([build_env.log](build_env.log)). The
  extension's libigl calls (`igl::WindingNumberAABB`) do not compile against 2.5.0; VC3D fetches libigl at commit
  `ae8f959e` (`volume-cartographer/cmake/FetchLibigl.cmake`), not tried here. None of this bears on the two errors
  above: one is a check of the configuration, the other of the data's channels.
* Protocols 2 and 3: the builder needs CuPy, added with pinned versions and NVRTC linked in
  ([build_env_pred_dt.log](build_env_pred_dt.log)). `compare_winner.py` first ran under the fit's venv, which cannot
  read the winner's LZW-compressed TIFFs; it was rerun unchanged under the repository's venv, as for attempt 3.
  `check_builder.py` failed twice before it ran, on `python -I` (which ignores `PYTHONPATH`) and on a missing
  `__main__` guard (the builder's worker processes re-import the script); its empty output folders were moved to the
  trash. A log line I wrote with a guessed time was corrected to the file's own timestamp, and a line recording an
  NVRTC link that had not happened was removed before the link was made.

## Files

* [PROTOCOL.md](PROTOCOL.md): question, data, commands, measures and wording rule, with amendment 1.
* [build_env.sh](build_env.sh), [build_env.log](build_env.log): the environment.
* [run.sh](run.sh): the three steps, each run once.
* [compare_winner.py](compare_winner.py): the registered distance measure (written before any fit output).
* [record_result.py](record_result.py): collects the logs into the record.
* [PROTOCOL_2.md](PROTOCOL_2.md), [prep_pred_dt.py](prep_pred_dt.py), [run2.sh](run2.sh): the `pred_dt` channel
  from villa's builder, and the before and after fits.
* [PROTOCOL_3.md](PROTOCOL_3.md), [pred_dt_outer_edt_fix.diff](pred_dt_outer_edt_fix.diff),
  [check_builder.py](check_builder.py), [check_b.py](check_b.py), [prep_pred_dt_run3.py](prep_pred_dt_run3.py),
  [run3.sh](run3.sh): the fixed builder, its checks, its channel and the after fit.
* [record_result_2.py](record_result_2.py): collects protocols 2 and 3 into their record;
  [diag_posthoc.py](diag_posthoc.py): the post-hoc diagnostics.
* [build_env_pred_dt.log](build_env_pred_dt.log): what protocols 2 and 3 added to the environment.
* [PROTOCOL_4.md](PROTOCOL_4.md), [run4.sh](run4.sh), [run4_with_loop_stop.sh](run4_with_loop_stop.sh),
  [run4_orchestrate.log](run4_orchestrate.log), [record_result_4.py](record_result_4.py): the four more seeds, the
  loop's stop and restart around them, and their record; [uint8_edt_snippet.py](uint8_edt_snippet.py): the bug in
  a few lines; [channel_values.py](channel_values.py), [writer_downsample_check.py](writer_downsample_check.py): what
  the two channels hold, and why villa's holds four values.
