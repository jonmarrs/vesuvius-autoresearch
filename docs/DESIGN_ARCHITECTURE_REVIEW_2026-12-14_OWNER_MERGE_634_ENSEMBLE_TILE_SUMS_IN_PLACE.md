# Design and architecture review — the owner's #634, ensemble tile sums averaged and windowed in place

Date: 2026-12-14, checked on 2026-12-21. Baseline: `d88802b` (main after round #325's own record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 12:12 UTC firing on 2026-12-14. The firings from 13:12 onward are left for later rounds.
Since round #325's baseline, main gained only round #325's own record. The mutants and the checks under
Verification were run on `d88802b`.

It takes **#634** (2026-11-29), the next merge in order. For each tile, the ensemble command adds every member's
ink and fiber probabilities into two tile-sized sums. It then divided each sum by the member count and multiplied
it by the blending window, and each of those operations allocated a new tile-sized result before the blend. #634
changed `scripts/inference/ensemble_predict.py` to divide and multiply each sum in place, after the last member has
contributed, and to blend the sum itself into the regional accumulator. It takes the member count once, before the
tile loop. The order of the two operations is kept, so the blended values are unchanged. #634's test,
`test_ensemble_blends_directly_from_its_tile_sum_buffers`, runs a complete Hann region and a Gaussian shard with two
members. It requires every ink and fiber blend to add one of the tile sums the command allocated, and the weights'
blend not to. It also requires the exported planes to be exactly the members' probability.

Later merges kept these lines, and none of this code is registered.

## What changed

One test added to `tests/test_regional_memory_profile.py`. No other file changed, and no owner line changed.

This round made 11 mutants of #634's part of today's code:
- for each plane, the sum averaged and windowed out of place, as before #634; the mean or the window skipped; or the
  window applied before the mean;
- the member count fixed at two;
- each plane blended from the other plane's sum.

It ran them against the 13 test modules that reach either regional script or `capture_stream`: 1,170 passed and 19
skipped, with 6 ids deselected that fail on main in this container for want of villa. Nine are killed: the two
out-of-place blends by #634's own test, and the rest by older export tests. Two survived:
- **The window applied before the mean**, for either plane. Every ensemble in the tests has one member or two, and
  dividing by one or two is exact in floating point. So multiplying by the window first gives the same bits, and
  nothing can tell the two orders apart. #634 states that the order is kept, so that the values stay as before.

The new test:
- **`test_ensemble_of_three_takes_each_tile_mean_before_its_window`**, with a Hann and a Gaussian window, runs a
  complete region with three members, each giving 0.5, and requires both exported planes to be exactly 0.5. With the
  window applied first, the windowed sum of 1.5 divided by three misses half the window by one unit in the last place
  on 11 of the Hann window's 64 cells and 16 of the Gaussian's. The test kills both survivors.

With it, all 11 mutants are killed.

## Verified, no change needed

- **The sums are reused only after the last member.** The division and the multiplication follow the member loop,
  and each tile allocates fresh sums before its first member. #634's test checks that every ink and fiber blend adds
  one of those sums.
- **The values are those of the old expression.** On 64-voxel Hann and Gaussian windows, with two, three and five
  members, dividing in place and then multiplying in place gives exactly the bits of the old
  `ink_sum / len(models) * window`. The new test pins the order for three members.
- **The weights still come from the window.** The weights' blend adds the window itself, which the in-place
  operations never touch. #634's test requires that blend not to add a tile sum.
- **The member count cannot drift.** It is taken once before the tile loop, and nothing in the loop changes the
  member list.

## Observations for the owner (not changed)

- **None this round.** The one gap, an ensemble of more than two members, is closed by the new test.

## Verification

- **The 13 modules** above give 1,172 passed and 19 skipped with the new tests (1,170 before), with the same 6
  villa-dependent failures as before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `d88802b`,
  with 8,950 passed against main's 8,948 (the new test, with two windows).
- **The 318 test modules outside the suite** give the same 23 failing ids as on `d88802b`, with the same 4,136
  passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `d88802b`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `d88802b`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #636, #638, #640, #642, #643, #645, #647, #651, #653, #655,
  #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693,
  #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734,
  #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to
  #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to
  #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to
  #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135 and #1138 to #1140. #1100 and #1104
  were reviewed while open (reviews 6431081004 and 6430810898), and #1117 in round #319. The owner's #1128 and #1133,
  still open, were reviewed in 6433370903 and 6434020487, and #1142 and #1143 in 6435586629 and 6435586764.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
