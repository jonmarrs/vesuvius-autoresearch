# Design and architecture review — the owner's #625, shard normalization divides into the denominator's storage

Date: 2026-12-14, checked on 2026-12-20. Baseline: `cfa053d` (main after the owner's #1121).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 05:12 UTC firing on 2026-12-14. The firings from 06:12 onward are left for later rounds.
Since round #318's baseline, main gained round #318's own record and the owner's #1100, #1104 and #1117 to #1121.
Only #1117 changes a file below. The first mutant run was on `3832e96`, the final run on `62b6d37`, and the checks
under Verification on `cfa053d`.

It takes **#625** (2026-11-29), the next merge in order. `normalize_blend` in
`src/vesuvius_autoresearch/core/inference.py` divides a blended plane by its weights. For a shard, which may leave
pixels uncovered, it divided by the weights with uncovered pixels set to one. That selection allocated a plane and
the quotient another. #625 writes the quotient into the selection's own storage, with
`torch.div(values, denominator, out=denominator)`. It does so only when both planes are float32, of one shape, on
one device and contiguous, and neither needs gradients. Its second commit leaves empty planes to plain division, to
keep forward-mode differentiation of an empty shard. Its tests require one selection, returned as the quotient, with
neither input changed. They also check gradients through values or weights, the forward gradient of an empty shard,
and broadcast and promoted inputs falling back to plain division.

Two later merges built on it. #638 selects large denominators in bounded blocks, and adds the forward-mode tangent
check to the gate, now named `can_reuse`. #663 divides in place into a caller's values plane (`reuse_values`),
which every production caller asks for. The same gate decides all three paths. None of this code is registered.

## What changed

Three tests (nine cases) added, with no other file changed and no owner line changed:
two in `tests/test_volume_inference_contracts.py` and one in `tests/test_afv_generator_join_identity.py`.

This round made 16 mutants of #625's part of today's code: each condition of the gate dropped or narrowed, the
gradient check reduced to one operand, and the reuse removed, redirected into the values plane, or applied whatever
the gate says. It ran them against the 3 test modules that call `normalize_blend`: 336 passed and 19 skipped, with
3 ids deselected that fail on main in this container for want of villa. Ten are killed, by #625's tests as later
merges extended them. Six survived:
- **The dtype check on values alone.** Float32 values with float16 weights then have their float32 quotient
  written into the float16 selection. With `reuse_values`, float32 values are divided in place, so float64 weights
  give a float32 quotient instead of a float64 one. No test pairs float32 values with weights of another dtype.
- **The values contiguity check dropped.** A transposed values plane then gets the quotient in the selection's
  row-major layout, where plain division keeps the values' layout. With `reuse_values` the in-place path reshapes
  the transposed plane with `view(-1)`, which raises.
- **The denominator contiguity check dropped.** Transposed weights give a transposed selection, and the quotient
  comes back in that layout instead of the values' row-major one.
- **Reuse for any matching dtype**, not only float32. Float64 or half planes would get the same quotient in the
  selection's storage. This is equivalent: the float32 scope is a choice, and both regional loops allocate float32.
- **The empty-plane check dropped.** This is equivalent since #638. An empty plane with a forward-mode tangent is
  stopped by the tangent check, and one without divides into empty storage either way.
- **The device check dropped.** This needs a second device to test, and this container has only a CPU.

The new tests in `tests/test_volume_inference_contracts.py`:
- **`test_float32_shard_promotes_over_other_weight_dtypes`** (float64 and float16 weights, with and without
  `reuse_values`) requires a new plane in the promoted dtype, equal to plain division, with neither input changed.
  It kills the values-only dtype check.
- **`test_strided_shard_keeps_the_plain_quotient_layout`** (values or weights transposed, with and without
  `reuse_values`) requires the plain quotient's values and strides, with neither input changed. It kills both
  contiguity mutants.

With them, all 13 non-equivalent mutants that can run here are killed. The regional loops' planes are contiguous
float32, so neither case arises there; the tests pin that the reuse stays invisible to any caller.

The owner's #1117 was reviewed while it was open and merged during this round. It records each overlap's original
trace IDs beside the filtered fiber indices in `scripts/afv_generator_join_identity.py`, and rejects an ID list
whose length differs from the fibers'. Ten mutants of it were run on its merge with main, and again with the round's
final mutants. Eight are killed by #1117's own tests. A length check that rejects only too few IDs survived, since
its test passes an empty list, and keeping the caller's list rather than a tuple is equivalent. The added test,
**`test_source_ids_reject_more_ids_than_annotated_fibers`**, passes two IDs for one fiber and kills the first. The
script is the measure Addendum 9 of the seam-repair registration names. Only a test is added, and its records are
unchanged.

## Verified, no change needed

- **The reuse never writes into a caller's tensor.** The selection is always new storage, from `torch.where` or
  from `_select_shard_denominator`'s `torch.empty_like`. The mutant that divides into the values plane is killed by
  #625's check that both inputs are unchanged.
- **Gradients.** `out=` functions support neither autograd nor forward-mode differentiation. The gate checks both
  operands for each, and every mutant that drops a check or an operand is killed.
- **Broadcast.** Without the shape check, a weight row that broadcasts over the values would reach the in-place
  path, whose value and weight blocks no longer pair up. #625's broadcast case kills that mutant.
- **#1117's IDs stay aligned.** `Annotation` numbers fibers with `enumerate` over the full filtered list, including
  traces without edges, and the IDs come from the same list. The `Fiber` dataclass in
  `src/vesuvius_autoresearch/fibers/skeleton_io.py` types `id` as `int`, so `int(f.id)` holds for the loader's rows.
  The pair sweep, `scripts/afv_generator_join_line_pairs.py`, keys its chains by exported fiber IDs, as #1117's
  audit entry says. Each cube's record refuses to be written twice, so no historical record changes.

## Observations for the owner (not changed)

- **`values.numel() > 0` is now redundant.** #625's second commit added it so an empty dual shard would not reach
  the `out=` division. Between #625 and #638 a nonempty dual shard did reach it, and raised: an emulation of #625's
  gate gives "Trying to use forward AD with div_out that does not support it because it is an out= function". #638's
  tangent check closed that for every size, which leaves the empty-plane check with nothing to stop. It is harmless.
  No production path uses forward-mode differentiation.
- **Production reaches #625's branch only off CPU and CUDA.** All three callers, `scripts/inference/predict.py`,
  `scripts/inference/ensemble_predict.py` and `scripts/production_predict.py`, pass `reuse_values=True`. A shard on
  CPU or CUDA divides in place into its values plane (#663), and a complete region divides by its weights directly.
  #625's division into the selection is what a shard gets on any other device, where the blockwise path is not
  used, and what a caller that keeps its values plane gets. It remains the right default for that caller.
- **#1100 merged at `27dcc67`**, after the owner's commit addressing the three points of review 6431081004: chunk
  coverage along every ray, the overlap over every voxel, and the long report line. That commit is not reviewed here.

## Verification

- **The 7 modules** above (the 3 that call `normalize_blend` and #1117's 4) give 483 passed and 23 skipped with the
  new cases (474 passed before), with the same 3 villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format --check` passes on
    `tests/test_afv_generator_join_identity.py`. On `tests/test_volume_inference_contracts.py` it lists only the
    same four owner hunks as on main.
  - Mypy is clean over the worktree's 1,195 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes `tests/test_volume_inference_contracts.py`. It gives the same 405
  failing ids as on `cfa053d`, with 8,914 passed against main's 8,906 (the eight new cases).
- **The 317 test modules outside the suite**, `tests/test_afv_generator_join_identity.py` among them, give the same
  23 failing ids as on `cfa053d`, with 4,065 passed against main's 4,064 (the new case), and the same 143 skipped
  and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `cfa053d`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `cfa053d`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #626 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115 and #1118 to #1121. #1100 and #1104 were reviewed while
  open (reviews 6431081004 and 6430810898), and #1117 in this round.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
