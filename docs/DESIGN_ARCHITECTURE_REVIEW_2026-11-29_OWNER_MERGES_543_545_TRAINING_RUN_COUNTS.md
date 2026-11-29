# Design and architecture review — the owner's #543 and #545, the training run's counts

Date: 2026-11-29. Baseline: `bda8736` (main after the owner's #649).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-11-29. Since round #240's merge, the owner merged #649, which reuses
the float32 probability quantization's scratch space. It is listed below for a later round.

It takes two merges that make `run_result.json` count one training run:
- **#543.** `loader_warnings` and `augmentation_fallbacks` now count only this run's events, taken as the difference
  from the process's counts when the run starts. The training loaders' workers stop before final validation.
- **#545.** It adds `training_ct_reads`: for the labeled and the UA-MT loader, how many backend CT calls returned
  and how many raised. Each call is counted in `FastVesuviusVolume`, through a new `CTReadCounts` that both training
  datasets pass down. Each loader worker writes its own pair of counters, and the run reads them after its loaders
  stop.

`scripts/training/` takes tests only. `CTReadCounts` and the datasets are in `core/vesuvius_loader.py`, which is not
registered; no defect was found there, so it is unchanged.

## What changed

### The read counts are tested where they are kept (`tests/test_volume_read_contracts.py`)

#545's test counts one returned read. Of this round's 11 mutants of the counting, it and the module's other tests
killed 4. Three new test functions, 3 cases, kill the other 7:
- **Each worker has its own pair of counters.**
  - With two workers, the main process's pair comes first, then one pair a worker, so no two writers share a counter.
  - The snapshot sums every pair.
  - A stand-in for torch's worker info plays the main process and each worker.
- **A backend call that raises** is counted as raised, and the error still reaches the caller.
- **Both training datasets count their reads.** The labeled dataset, from a patch catalog, and the unlabeled one each
  hand their counter to the volume, and one read counts once.

No code changed. No defect was found.

### #543's counts need villa to run here

#543's counting is inline in `train()`, and its test runs the real trainer. The trainer's patch discovery uses villa's
`find_valid_patches`, which this container lacks, so that test fails here before training starts. #543's change was
not mutated.

## Verified, no change needed

- **The UA-MT loader's counter needs no worker pairs.** `train()` builds it with none, and the unlabeled loader always
  runs with no workers (`workers=0 if is_unlabeled`). Only the labeled loader is given the worker count.
- **A returned read is counted before it is checked.** The training-data guide says a return may still be rejected by
  later validation. #545's test checks this: an incomplete read counts as returned and is then refused.
- **The guide's rate is the snapshot's.** "raised / (returned + raised)" are the two numbers it gives, and validation
  reads, which get no counter, are excluded.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_read_contracts.py` gives 72 passed, against 69 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #240's run. It runs the touched module,
  and the 3 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,761 passed and 4 xfailed, as in
  round #240.
- **The doc audit**, run alone, lists the same unresolved references as on `bda8736`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`vesuvius_loader.py` is unchanged.** Its mutants were run in a worktree. The new tests build a small Zarr volume,
  label image and patch catalog under `tmp_path`.
- **The mutants are a sample.** All 11 were run again with the new tests, and all 11 are killed.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #547, #549, #551, #553,
  #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634, #636, #638, #640, #642, #645, #647 and #649.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
