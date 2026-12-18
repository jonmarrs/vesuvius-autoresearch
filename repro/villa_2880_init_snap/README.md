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

## Deviations

* Attempts 1 and 2 stopped on build dependencies this machine lacked (ninja for lasagna's CUDA kernels; libigl and
  Eigen headers), before any fit. Amendment 1, before any fit, grew the shells inward; the protocol's rule then used
  the one shell written.
* The environment is not villa's: vc_reader built CPU-only; CUDA 13.0's compiler from NVIDIA's PyPI wheels; Boost,
  concurrentqueue, lz4, libpng, libigl 2.5.0 and Eigen 3.4.0 from source ([build_env.log](build_env.log)). The
  extension's libigl calls (`igl::WindingNumberAABB`) do not compile against 2.5.0; VC3D fetches libigl at commit
  `ae8f959e` (`volume-cartographer/cmake/FetchLibigl.cmake`), not tried here. None of this bears on the two errors
  above: one is a check of the configuration, the other of the data's channels.

## Files

* [PROTOCOL.md](PROTOCOL.md): question, data, commands, measures and wording rule, with amendment 1.
* [build_env.sh](build_env.sh), [build_env.log](build_env.log): the environment.
* [run.sh](run.sh): the three steps, each run once.
* [compare_winner.py](compare_winner.py): the registered distance measure (written before any fit output).
* [record_result.py](record_result.py): collects the logs into the record.
