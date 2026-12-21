# Design and architecture review — the owner's #628, regional checkpoints loaded from a bounded snapshot

Date: 2026-12-14, checked on 2026-12-21. Baseline: `48e41d6` (main after the owner's #1135).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 08:12 UTC firing on 2026-12-14. The firings from 09:12 onward are left for later rounds.
Since round #321's baseline, main gained round #321's own record and the owner's #1134 and #1135. Neither touches
the regional script, `capture_stream` or the 11 modules below. The mutants were run on `b6250c5`. The full checks
under Verification were run on `b6250c5`; the module #1134 and #1135 changed, the doc audit and the modules that
read the docs were run again on `48e41d6`.

It takes **#628** (2026-11-29), the next merge in order. Single-model regional prediction in
`scripts/inference/predict.py` read the whole checkpoint into one bytes object, hashed it, and deserialized it from
an in-memory copy of those bytes, as production did before #627. #628 moved it onto `capture_stream`, which round
#321 reviewed. The resolved path and the digest now come from the capture, and the checkpoint is loaded from the
copy inside the capture's block, which closes the copy afterwards. #628 parametrized
`test_checkpoint_hash_is_bound_to_bytes_actually_loaded` by checkpoint size. A small checkpoint must be loaded from
an in-memory buffer and a large one from a file of the checkpoint's size, the copy must be closed afterwards, and
the recorded path must be the checkpoint's. It also updated the inference guide.

#628 passed no limit to the capture. #797 later gave regional inference `--max_checkpoint_bytes`, with
production's 4 GiB default. The path assignment, the digest assignment and the load from the copy are #628's, and
none of this code is registered.

## What changed

One test added to `tests/test_regional_artifact_plan.py`, with the import it needs. No other file changed, and no
owner line changed.

This round made 8 mutants of #628's part of today's code: the recorded path taken from the request, left unset or
resolved again from the link; the digest read again from the captured path, or left unset; and the checkpoint
loaded after the copy is closed, from the captured path, or from the requested one. It ran them against the 11 test
modules that reach the regional script or `capture_stream`: 1,042 passed and 19 skipped, with 6 ids deselected that
fail on main in this container for want of villa. Six are killed:
- the requested path, by the link-retargeting test that #569 added before #628;
- the unset path and the load after closing, by any single-model run, since the artifact checks read the resolved
  path and a closed copy cannot be read;
- the unset digest and both loads from a path, by #628's parametrized test.

Two survived:
- **The link resolved again.** A path resolved again after the capture names whatever the link points to by then,
  not the file whose bytes were captured. #569's test moves the link only once the checkpoint is loaded, after the
  path is recorded.
- **The digest read again from the captured path.** A digest read from the path after the capture describes the
  file as it is then, not the bytes loaded. #628's test replaces the file inside the load, after the digest is
  recorded.

The new test:
- **`test_single_prediction_records_the_capture_not_a_later_read_of_its_link`** passes a link to the checkpoint. As
  soon as the capture yields, it moves the link to a copy of the checkpoint and rewrites the old target. The run's
  metadata must name the captured file and give the digest of its original bytes. It kills both survivors.

With it, all 8 mutants are killed.

## Verified, no change needed

- **The checkpoint is loaded from the copy, inside the block.** Loading from either path, or after the copy is
  closed, is killed.
- **The copy is closed after decoding.** #628's test requires it for both sizes.
- **The documented behavior matches.** `docs/VOLUME_INFERENCE.md` says that production and regional loading and
  hashing use the same captured bytes, and that the recorded digest identifies those bytes even if the path is
  replaced later. The new test holds the single-model regional path to that sentence for a replacement made between
  the capture and the record.

## Observations for the owner (not changed)

- **The two loaders record the captured path differently.** Regional prediction sets `resolved_checkpoint_path`,
  which the metadata builder prefers. Production overwrites `args.checkpoint` with the captured path and leaves
  `resolved_checkpoint_path` unset, so its metadata resolves that path a second time (round #321's observation).
  Both are correct today. Setting the same attribute in both would let one test cover both.

## Verification

- **The 11 modules** above give 1,043 passed and 19 skipped with the new test (1,042 before), with the same 6
  villa-dependent failures as before.
- **Ruff and mypy**, run on this branch at `48e41d6`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `b6250c5`,
  with 8,920 passed against main's 8,919 (the new test).
- **The 318 test modules outside the suite** give the same 23 failing ids as on `b6250c5`, with the same 4,128
  passed, 143 skipped and 2 xfailed.
- **The module #1134 and #1135 changed**, `tests/test_ink_pyramid_depth.py`, gives 122 passed on `48e41d6` and on
  this branch.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `48e41d6`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `48e41d6`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #629 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131,
  #1134 and #1135. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), and #1117 in
  round #319. The owner's #1128 and #1133, still open, were reviewed in 6433370903 and 6434020487.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
