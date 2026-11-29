# Design and architecture review — the owner's #535, the sheet-coverage measure

Date: 2026-11-29. Baseline: `70e3ff4` (main after the owner's #642).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-11-29. Since round #237's merge, the owner merged #642, which captures
the boolean proofreader masks in one pass. It is listed below for a later round.

It takes **#535**, the report of PHerc. 0800's band read. With the report, its records and the strategy's note, it
adds `repro/first_letters/eligible_band/sheet_coverage.py`. The report used it after it was first written, to ask
how many predicted-sheet crossings carry a winding at one slice. The measure works like this:
- It cuts each winding by the plane z, taking a point on every grid edge that straddles it.
- It walks 360 rays from the published axis through the surface prediction's slice, splitting each ray into runs of
  sheet.
- It counts a run as covered when a cut within half a degree lies on it, widened by one grid voxel each way. Only
  runs inside the first set's radial range on that ray are counted.

The report's own numbers are checked by #535's report tests. The module is under `repro/first_letters/`, so this
round adds tests only.

## What changed

### The measure's rules are tested one at a time (`tests/test_first_letters_sheet_coverage.py`)

This round made 26 mutants of the module, and #535's tests killed 7. Eight new test functions, 8 cases, kill 17
more. The last 2 are equivalent, below.
- **The axis** is read in order of height, whatever the order of its control points.
- **The cut.**
  - It crosses z along a row as well as down a column. #535's cylinders cross it only down their columns.
  - It interpolates along a slanted edge, in x as in y.
- **The runs.**
  - A sheet is the SDT's values 1 to 127: 0 and 128 are not.
  - A run ends on its last sheet voxel.
- **The range.** A ray needs two cut points of the first set: one winding seen once on every ray gives no range, and
  two give every ray one.
- **The numbers.**
  - Each third of the range is reported. Windings on the inner four of twelve rings cover that third and no other.
  - The record keeps each set's winding count.
  - Shares are kept to four decimals.
- **The command.**
  - It reads the level-1 slice nearest z: z 23 is slice 12.
  - It skips blank lines in a list, and takes a list whose path has "=" in it.
  - It rounds the axis to a tenth of a voxel.
  - It prints its usage without four arguments and a set.

No code changed. No defect was found.

### Two mutants are equivalent

**Dropping either half of the cut's validity check**, `x > 0` or `z > 0`, changes nothing for a winding. Villa marks
a missing node (−1, −1, −1), so each half alone excludes it, and a real node has both positive.

## Verified, no change needed

- **The module does what its docstring says:**
  - 360 rays, one a degree;
  - level 1 of the SDT, two working voxels a grid voxel;
  - values 1 to 127 inside a sheet;
  - half a degree and one grid voxel of tolerance;
  - the range taken from the first set.
- **The report's table and claims are the record's.** #535's report tests check the four sets' shares, the 0.044
  lost by leaving the 30 out, the comparison with PHerc. 0813 and PHerc. 211, and the thirds.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_sheet_coverage.py` gives 12 passed, against 4 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #237's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,760 passed: round #237's 3,752 and the 8 new cases.
  - 4 xfailed, as in round #237.
- **The doc audit**, run alone, lists the same unresolved references as on `70e3ff4`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`sheet_coverage.py` is unchanged.** Its mutants were run in a worktree. The tests build small slices, windings
  and an SDT under `tmp_path`.
- **The mutants are a sample.** All 26 were run again with the new tests: 24 are killed, and the 2 equivalent ones
  are not.
- **The rest of #535**, the report, its records and its tests, was not mutated this round.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #541, #542, #543, #545,
  #547, #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634, #636, #638, #640 and #642.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
