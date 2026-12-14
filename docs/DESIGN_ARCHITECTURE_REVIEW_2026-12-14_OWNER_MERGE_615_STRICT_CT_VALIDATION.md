# Design and architecture review — the owner's #615, removing full-chunk temporaries from strict CT validation

Date: 2026-12-14. Baseline: `b6d55d8` (main after the owner's #1006).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 19:12 UTC firing on 2026-12-13. The firings from 20:12 that day to 01:12 on 2026-12-14 are
left for later rounds. Since round #308's baseline, main gained round #308's own record, #1004, and three of the
owner's merges:
- **#1003** requires a known shared image before comparing upstream renders;
- **#1005** rejects ambiguous render records before pooling or comparing ink offsets;
- **#1006** reports the observed gain for constant ink offset sweeps.

None of them touches the CT reader.

It takes **#615** (2026-11-26), the next merge in order. In strict mode, `FastVesuviusVolume._read_chunk` in
`src/vesuvius_autoresearch/core/vesuvius_loader.py` checks each decoded CT block before returning it. For every
accepted dtype it ran `np.isfinite(ct).all()`, and for floating CT it also ran `np.any(np.abs(ct) > limit)`. Both
allocated arrays the size of the block. #615 replaced both checks:
- **integer CT.** The dtype check already admits only uint8 and uint16, whose values are finite and fit float32, so
  the finiteness check is dropped.
- **floating CT.** The block's minimum and maximum must lie within the float32 limits. Both reductions propagate NaN,
  which fails the comparison.

Its audit entry gives the traced validation allocations at 4096 by 4096:
- about 16 MiB for uint8 and nonnative uint16;
- 80 MiB for float32;
- 144 MiB for nonnative float64.

Afterwards they are at most 0.13 MiB. #615 changed three tests in `tests/test_volume_read_contracts.py`:
- **`test_strict_ct_validation_avoids_full_chunk_temporaries`** is new. It watches `np.isfinite` and `np.abs` for
  any call on a full block, for uint8, big-endian uint16, float32 and big-endian float64.
- **`test_strict_readers_reject_nonfinite_or_unrepresentable_ct`** now places one bad value at the block's last
  voxel. The values are NaN, both infinities and the float64 neighbours just beyond each float32 limit.
- **`test_strict_ct_accepts_exact_float32_limits`** is new. It requires both exact limits to pass.

All seven of #615's lines are still in place. None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 9 mutants of today's code, aimed at #615's part of it. It ran them against the 1,586 passing tests of
the 34 test modules that reach the CT reader, with 218 ids deselected that fail on main in this container for want of
villa.

#615's tests kill 7 of them:
- **no lower bound**, or **no upper bound**;
- **strict inequalities**, which refuse the exact limits;
- **the float64 limit**, which admits values float32 cannot hold;
- **NaN-ignoring reductions** (`np.nanmin` and `np.nanmax`);
- **the full-block `np.isfinite`** restored beside the reductions;
- **the full-block `np.abs`** restored in their place.

The other two survive and are equivalent:
- **checking integer CT too.** The reductions run, but uint8 and uint16 always fall within the float32 limits.
- **a chained comparison**, `-limit <= min <= max <= limit`. The minimum never exceeds the maximum, and NaN fails
  the first comparison either way.

With #615's tests deselected, the other modules kill only the two mutants that admit a value above the float32
maximum. `tests/test_preprocessing_contracts.py` does this with its overflow case. The other five survive, so #615's
tests are the only ones that pin the lower bound, NaN, the exact limits and the absence of full-block temporaries.
They pin all of them, so no test is added.

## Verified, no change needed

- **The arithmetic.** At 4096 by 4096, the old checks allocated a 16 MiB boolean array for every dtype. Floating CT
  then added the absolute values and a 16 MiB mask: 64 MiB of float32 or 128 MiB of float64. The traced peaks of
  80 MiB and 144 MiB are those two allocations, after the first one was freed.
- **NaN.** `np.min` and `np.max` return NaN when any element is NaN, and every comparison with NaN is false. So one NaN
  anywhere in the block fails the check, as the last-voxel cases show.
- **Byte order.** The reductions buffer nonnative floats rather than copying the whole block. Over a 1024-by-1024
  big-endian float64 block, the minimum and maximum peaked here at 0.13 MiB of traced memory. The old
  absolute-value check peaked at 9 MiB.
- **Values just above the float32 maximum.** The float64 neighbour of the float32 maximum casts to that maximum
  without a warning, yet strict reads refuse it. The old check refused it too, so #615 keeps that conservative
  boundary.
- **The doc.** `docs/VOLUME_INFERENCE.md` says strict reads use the extrema of floating CT to enforce finite float32
  limits before casting. That matches the code.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 34 modules** above give 1,586 passed and 27 skipped, with the same 218 villa-dependent failures as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 268 modules, gives the same 397 failing ids as on `b6d55d8`, with the same
  8,154 tests passed.
- **The 315 test modules outside the suite** give the same 23 failing ids as on `b6d55d8`, with the same
  3,879 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `b6d55d8`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `b6d55d8`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The reader is unchanged.** Its mutants were run in a worktree, and the harness restored each one. A container
  restart stopped one mutant midway. Its file was restored from the harness's backup, and the interrupted run was
  repeated.
- **Main moved.** During this round the owner merged #1007, which rejects invalid counts and zero means in the
  pooled-floor analysis. It touches neither the CT reader nor this record. I posted a comment review on it after
  the merge, and it is left for a later round.
- **Merged since round #232's baseline, and not reviewed:** #616 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 and #1006.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
