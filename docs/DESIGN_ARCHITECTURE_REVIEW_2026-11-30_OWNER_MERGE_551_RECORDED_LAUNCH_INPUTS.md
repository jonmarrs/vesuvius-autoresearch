# Design and architecture review — the owner's #551, the recorded proofreader launch's input checks

Date: 2026-11-30. Baseline: `f4b44c7` (main after the owner's #655).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:12 UTC firing on 2026-11-30. Since round #243's merge, the owner merged #655, which skips
the fiber probability work for ink-only regional exports. It is listed below for a later round.

It takes **#551**, which moves a recorded proofreader launch's array checks to after its sources are hashed. Before
#551, the launcher opened both arrays and checked them before receipt creation hashed the sources. A CT voxel changed
while the labels were hashed, or a label of 300 written after the check, still gave a receipt. #551 changes this:
- **`validate_input_arrays`** in `core/proofreader_session.py` now holds the checks the launcher made:
  - the same grid;
  - integer or boolean labels;
  - a patch that fits every axis;
  - two distinct arrays;
  - labels in 0 to 255, read in blocks of at most 64 voxels a side.
- **`create_record`** checks the arrays itself, in this order:
  1. it hashes the pinned proofreader source and fingerprints both sources within their limits;
  2. it opens and checks the arrays;
  3. it walks both sources' inventories again;
  4. it hashes the pinned source again.

  Only then does it publish the receipt.
- **The launcher** selects each array from its path, without opening the array's metadata. A plain launch checks the
  arrays in its preflight; a recorded launch leaves them to `create_record`.

`scripts/launch_proofreader.py` and `core/proofreader_session.py` are not registered; no defect was found in them,
so they are unchanged.

## What changed

### The checks are tested where they now live (`test_proofreader_session.py`, `test_proofreader_launcher.py`)

This round made 20 mutants of #551's changes. #551's four tests all run the launcher's command, which stops here
with "Villa proofreader missing" before it reads an input. Of the three modules' tests, the 106 that pass here killed
3. Six new test functions, 16 cases, kill 16 more. The last is equivalent, below.
- **The input arrays must suit the pinned proofreader.** Each check refuses its own case with its own message:
  - a different grid;
  - float labels;
  - a patch one voxel larger than an axis;
  - the CT given as its own labels;
  - a label of −1 or of 256.

  A patch equal to an axis, and signed labels holding 0 and 255, are accepted.
- **Receipt creation refuses inputs the proofreader cannot use.** Labels of 300, or a patch larger than an axis,
  leave no receipt. The patch is the config's own.
- **Receipt creation opens no array until both sources are within their limits.** An over-limit metadata file is
  refused before either array is opened.
- **Receipt creation refuses an input changed while the arrays are checked.** A CT or label voxel rewritten, or the
  pinned source edited, after the checks pass is named, and no receipt is written.
- **Only a plain launch checks the arrays in its preflight.** A recorded launch's preflight opens neither array and
  returns both paths, even with a label of 300. A plain launch refuses that label, and a patch larger than an axis.
- **An output inside a linked level 0 is refused.** An OME store's level 0 may link out of the store. The output is
  checked against the selected array as well as its source, so it cannot be put inside the linked level.

No code changed. No defect was found.

### One mutant is equivalent

**Not resolving the launcher's CT source path** changes nothing. The array is selected by
`select_local_zarr_array`, which resolves its argument, and `validate_plan_paths` resolves every path it is given.

## Verified, no change needed

- **The guide states the order the code follows.** For a recorded launch, the limits and fingerprints come before
  the arrays are opened. The inventories and the pinned source are checked again before the receipt is published,
  and the proofreader starts only after that.
- **Malformed metadata is still reported in both modes.** A recorded launch opens the arrays in `create_record`, so
  an unreadable `.zarray` is refused there, after its bytes are hashed and before any receipt.
- **The label range is read in the same bounded blocks.** The block loop moved unchanged. The existing test that
  reads a 66-voxel axis in blocks of at most 64 now runs against `validate_input_arrays` through the plain launch.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched modules.** `test_proofreader_session.py` and `test_proofreader_launcher.py` give 99 passed and 79
  failed, against 83 and 79 before. The 79 need villa, and are among the suite's known failing ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched modules.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #243's run. It runs both touched
  modules, and the 16 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,785 passed and 3 xfailed, as in
  round #243.
- **The doc audit**, run alone, lists the same unresolved references as on `f4b44c7`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **#551's code is unchanged.** Its mutants were run in a worktree, against the 106 tests that pass here of the two
  touched modules and `test_villa_baselines_launchers.py`, and then the 16 new cases.
- **The mutants are a sample.** All 20 were run again with the new tests: 19 are killed, and the equivalent one is
  not.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #553, #555, #557 and
  #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653 and #655.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
