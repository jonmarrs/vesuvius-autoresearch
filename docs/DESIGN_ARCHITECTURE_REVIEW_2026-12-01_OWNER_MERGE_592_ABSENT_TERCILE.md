# Design and architecture review — the owner's #592, finishing the dense-snap comparison when a tercile is absent

Date: 2026-12-01. Baseline: `c98eed5` (main after the owner's #742).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:13 UTC firing on 2026-12-01. Since round #283's merge, the owner merged #742, which profiles
the proofreader launcher's preflight resources. It is listed below for a later round.

It takes **#592**, merged as a single commit. `repro/first_letters/eligible_band/dense_snap.py` compares finding 130's
two snap arms. A radius tercile with no finite distance is `None` in its winding's row, and the summary's median
raised on it, so one such winding stopped the comparison and no verdict was written. The review of #470 marked that
crash with a strict `xfail`. #592 fixed it:
- **A missing share is not a gain.** A winding missing either arm's share has no gain, and any missing gain makes the
  verdict `DOES_NOT_RUN`.
- **The gain and each arm's share** are summarised only when every winding was measured, and are otherwise absent.
- **A tercile's median** leaves out the windings without it, and is absent only when every winding lacks it.
- **The report test** signs an absent median as "absent".

`dense_snap.py` is registered, and #592 is the owner's change to it. This round only adds tests to registered code,
and found none to add.

## What changed

Nothing but this record. This round made 9 mutants of #592's lines, as they stand on `c98eed5`. The 30 passing tests
of `test_first_letters_dense_snap.py` and its report test kill all 9, each through a test #592 added or the one it
turned from `xfail` to passing:
- **The verdict scoring the measured gains while one is missing**, or only refusing when all are. Both are caught
  by `test_a_missing_gain_is_left_out_of_the_summary`, by `test_one_missing_arm_is_left_out_of_its_median` and by
  `test_the_verdict_at_its_other_edges`.
- **A gain computed when only the dense arm, or only the base arm, is missing.** Each of the two cases of
  `test_one_missing_arm_is_left_out_of_its_median` catches one.
- **The median keeping `None`.** Six tests catch it, among them
  `test_a_tercile_missing_on_one_of_two_windings_is_left_out_of_its_median`.
- **An empty median becoming NaN instead of absent.** Only the former `xfail`,
  `test_a_tercile_outside_the_field_does_not_stop_the_comparison`, catches it.
- **The gain or an arm's share summarised over the measured windings only.** The missing-gain test and both
  missing-arm cases catch all three forms.

No code or test changed. No defect was found.

## Verified, no change needed

- **Finding 130's record is unchanged by the fix.** `reports/first_letters_dense_snap.json` holds no absent value, so
  the registered comparison's numbers and its `DENSE_SNAP_HELPS` verdict stand as recorded.
- **The crash the review of #470 marked is closed.** Its strict `xfail` is gone, and the test now passes.

## Observations for the owner (not changed)

- **The fix changes registered code after its registration.** Finding 130's record names its registration commit. A
  rerun from that commit has the old behaviour, which stops only when a tercile lies outside the field; finding
  130's own windings have none, so its record is the same either way.

## Verification

- **No test module changed**, so there is no touched module to report.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 351 failing ids: round #283's 349, and 2 cases of the owner's new
  `test_profile_resources_reports_preflight_before_launched_child` from #742. They run the proofreader launcher,
  which stops here on villa's missing proofreader.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,910 passed, 143 skipped and
  3 xfailed, as in round #283. Both dense-snap modules are among them.
- **The doc audit**, run alone, lists the same unresolved references as on `c98eed5`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`dense_snap.py` is unchanged.** Its mutants were run in a worktree, against the two dense-snap test modules, and
  each mutant's failing tests were listed by name.
- **Merged since round #232's baseline, and not reviewed:** #593 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732, #734, #736, #738, #740 and #742.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
