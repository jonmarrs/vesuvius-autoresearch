# Design and architecture review — the owner's #572, the single prediction's early region check

Date: 2026-11-30. Baseline: `2ae1bce` (main after the owner's #700).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-11-30. Since round #263's merge, the owner merged #700, which streams
the proofreader's TIFF export inventory rechecks. It is listed below for a later round.

It takes **#572**. The single prediction now checks its region and plans its tiles before it opens the CT, so an
empty shard is refused before the reader or any model:
- **`validate_region` can defer z.** With `allow_auto_z`, a missing z passes until a source is open. Every other
  origin, the size, the stride and the shard are still checked at once.
- **`predict.py` checks early.** It checks the region with z deferred and plans the tiles, before the CT setup. Once
  the CT is open, it checks the region again against the opened array's shape.

`predict.py` and `src/vesuvius_autoresearch/core/inference.py` are not registered, so a defect could be fixed here.
None was found.

## What changed

### The region check's own rules are tested directly (`tests/test_region_tile_iteration.py`)

This round made 6 mutants of #572's lines, as they stand on `2ae1bce`. The 405 passing tests of the four prediction
modules and `test_region_tile_iteration.py` killed 3:
- the early check without `allow_auto_z`;
- the tile plan moved back after the CT opens, which #572's own test refuses because it fails if the reader is
  opened;
- z required to be positive.

The other 3 are in `validate_region`'s own rules, which the full runs never reach: they always pass a z or open a
source first. Two new test functions, 4 cases, kill them:
- **z is deferred only while automatic depth has no source.** A missing z passes with `allow_auto_z` and no shape.
  Without `allow_auto_z`, or once the shape is known, it is refused as a nonnegative integer.
- **A negative x, y or part id is refused**, each by name.

No code changed. No defect was found.

## Verified, no change needed

- **The final check uses the opened array.** After the reader opens, `predict.py` calls `validate_region` with the
  array's shape. So an automatic z is checked against the volume it was chosen from, as #572's audit entry says.
- **An empty shard opens nothing.** `region_tiles` refuses a shard with no tiles before the CT setup. #572's
  fixture fails if the reader opens, for an explicit z and for automatic depth.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_region_tile_iteration.py` gives 14 passed, against 10 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #263. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,903 passed, 143 skipped and
  3 xfailed, as in round #263. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `2ae1bce`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both files are unchanged.** Their mutants were run in a worktree, against the 405 passing tests of the five
  modules, and then the 4 new cases. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 6 were run again with the new tests, and all 6 are killed.
- **Merged since round #232's baseline, and not reviewed:** #573 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698 and #700.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
