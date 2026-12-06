# Design and architecture review — the owner's #597, staging production outputs before replacing them

Date: 2026-12-06. Baseline: `0ca3c0d` (main after the owner's #889).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-12-06. Since round #289's merge, the owner merged #889, which is
listed below for later rounds.

It takes **#597** (2026-11-25), the next merge in order. Before it, `scripts/production_predict.py` removed the
previous metadata, wrote the new Zarr store in place and wrote the new record last. A failure while writing either
lost the previous run. #597 staged both first:
- **The store and the record are prepared** on the destination filesystem while the previous outputs stay in place.
  `predict.py`'s `_stage_vc3d_zarr` became the public `stage_vc3d_zarr` for this.
- **The plan is checked again**, and the previous record invalidated, only after both are prepared.
- **The store is installed, then the record**, so a failed record install leaves no record rather than the old one.
- **`docs/VOLUME_INFERENCE.md`** describes that order, and says the command rechecks paths after staging.
- **`tests/test_production_predict.py`** checks that a failed preparation of either leaves the previous run
  byte-identical, and that a failed record install leaves no record.

Later merges revised the block: #599 passed the CT source and checkpoint alias to both checks, #601 moved the
record's preparation after the store's so that the memory profile's last sample follows it, and #613 released the
quantized image once the store is staged. This round reviews the block as it stands on `0ca3c0d`, but those merges
stay listed for their own rounds. None of this code is registered.

## What changed

### A failed store install publishes no record (`tests/test_production_predict.py`)

This round made 7 mutants of the publication block and of the staging helpers' own rechecks after staging. It ran
them against the 441 passing tests of `test_production_predict.py`, `test_production_artifact_plan.py`,
`test_regional_artifact_plan.py` and `test_volume_inference_contracts.py`.

Four were killed:
- no plan check before staging;
- no plan check after staging;
- no invalidation of the previous record;
- the invalidation moved before staging.

Three survived. The first is the order of installation: **the record installed before the store**. In the block,
the record's stack is entered before the store's context, so it exits after it. Swapped, every test still passed. A
failed record install still left no record, and a failed preparation still left the previous run. But if the store's
own install then failed, `staged_directory` would roll the previous store back under a new record that describes the
new run. `VOLUME_INFERENCE.md` says the command "publishes metadata last". The review of #585 pinned that order for
the regional commands, but the production command had no such test.

One new test kills it. **`test_a_failed_store_install_restores_the_store_and_publishes_no_record`** runs production
once, changes the checkpoint so that a rerun's pixels differ, and fails the rerun's store install at the rename that
would publish it. It then requires:
- no record at all;
- the previous store, file for file and byte for byte;
- no staging folder or file left behind.

The other two survivors drop the staging helpers' own rechecks on exit: the store tree's in `stage_vc3d_zarr`, from
#583, and each file's in `_stage_prediction_file`, from #580. They are redundant. Both callers recheck every
destination after staging and before installing: production with `plan.validate`, which inspects the store's tree and
the record, and the regional commands with `artifacts.validate`. The only window left is between that recheck and the
install. `save_vc3d_zarr`, the one other user of `stage_vc3d_zarr`, is called only by tests. So no test was added for
them.

The module was format-clean, and stays so. The test uses the module's existing imports and fixture, and the owner's
lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The installs come in the documented order.** On exit, the store's context runs first and installs the store, then
  the record's stack installs the record. The new test fails when they are swapped.
- **A failed store install keeps the previous store.** `staged_directory` renames the previous store aside, and
  renames it back when the new one cannot be published. The new test checks the restored files.
- **The documented failure cases hold.** #597's tests, still passing, show that a failed preparation of either
  artifact preserves the previous run, and that a failed record install leaves the record absent.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_production_predict.py` gives 29 passed, against 28 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the main checkout's 1,143 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `0ca3c0d`, with 7,190 tests passed
  against 7,189: the new test.
- **The 326 test modules outside the suite** give the same 23 failing ids as on `0ca3c0d`, with 3,943 passed, 143
  skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `0ca3c0d`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The production command and the staging helpers are unchanged.** Their mutants were run in a worktree, and the
  harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #598 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887 and #889.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
