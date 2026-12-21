# Design and architecture review — the owner's #627, production checkpoints loaded from a bounded snapshot

Date: 2026-12-14, checked on 2026-12-21. Baseline: `6f784b5` (main after the owner's #1131).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 07:12 UTC firing on 2026-12-14. The firings from 08:12 onward are left for later rounds.
Since round #320's baseline, main gained round #320's own record and the owner's #1125 to #1127 and #1129 to
#1131. None of them touches `capture_stream`, production's use of it or the 9 modules below. The mutants were run on
`14c6f9e`. The full checks under Verification were run on `0eb4b8d`; #1131's two test modules, the doc audit and
the modules that read the docs were run again on `6f784b5`.

It takes **#627** (2026-11-29), the next merge in order. `scripts/production_predict.py` read the whole
checkpoint into one bytes object, hashed it, and deserialized it from an in-memory copy of those bytes. The
serialized checkpoint, up to the 4 GiB default limit, then shared host memory with the tensors decoded from it.
#627 added `capture_stream` to `src/vesuvius_autoresearch/core/file_capture.py`. Inside the existing bounded open,
which refuses nonregular files, files over the limit and files that change while read, it copies the file in
1 MiB blocks and hashes each block. A file of at most 8 MiB is copied to an in-memory buffer and a larger one to
an anonymous temporary file. It then rewinds the copy and yields the resolved path, the copy, the digest and the
size, and closes the copy when the caller's block ends. Production loads the checkpoint from the copy inside that
block, after checking that the captured path is the one its plan protected. #627 parametrized the production
metadata test by checkpoint size. A small checkpoint must be loaded from an in-memory buffer, a large one from a
file of the checkpoint's size, and either copy must be closed afterwards. #627 also moved the replacement tests
onto the context manager, and ran the change-detection tests of `tests/test_text_snapshot.py` on
`capture_stream` too.

Later merges built on it. #768 reads the blocks into one reused buffer, and #840 builds a small file's copy from
one bounded read, with a test of a file exactly 8 MiB long. The regional loader (#628), the ensemble loader (#671)
and the proofreader (#675) now capture through it as well. The 8 MiB bound, the rewind, the digest of the copied
bytes and the closing of the copy are #627's, and none of this code is registered.

## What changed

One test added to `tests/test_production_artifact_plan.py`. No other file changed, and no owner line changed.

This round made 14 mutants of #627's part of today's code. Nine were in `capture_stream`: the in-memory bound moved
by one byte either way, every capture in memory or in a temporary file, no rewind, the temporary copy's blocks not
hashed, either copy left open, and the copy yielded before the change check. Five were in production's use of it:
no path check, the requested path recorded instead of the captured one, the size and digest read again from the
path, and the checkpoint loaded after the copy is closed. It ran them against the 9 test modules that reach
`capture_stream`: 847 passed and 19 skipped, with 189 ids deselected that fail on main in this container for want
of villa. Thirteen are killed: eight by #627's own tests, three by tests written before it and moved onto
`capture_stream` by #627, and the two bound mutants by #840's test of an 8 MiB file. One survived:
- **The requested path recorded** instead of the captured one. When `--checkpoint` names a link, production
  captures and hashes the link's target. A dry run then reports the link, not the target. A real run's metadata
  resolves the link again when it is written, so a link moved after capture names a file other than the one hashed.
  No test passes a linked checkpoint and checks the path production reports.

The new test:
- **`test_a_linked_checkpoint_is_reported_by_the_file_whose_bytes_were_hashed`** passes a link to the checkpoint
  and moves it to another file as soon as the target is captured. A dry run must report the target's resolved path
  and its digest. It kills the survivor.

With it, all 14 mutants are killed.

## Verified, no change needed

- **The change check runs before the copy is used.** The bounded open closes, and checks the file's size and
  timestamps, before `capture_stream` yields. A copy yielded inside the open is killed: production would then see
  the replaced file as a change mid-load, where today it loads the bytes it captured.
- **The digest and size describe the copy.** Both come from the bytes written to the copy, not from the path. The
  mutants that read them again are killed by the test that replaces the checkpoint once it is captured.
- **The copy is closed on every exit.** It is entered on an `ExitStack` that ends with the caller's block, and
  #627's test requires the loaded stream to be closed afterwards, for both sizes.
- **The documented behavior matches.** `docs/VOLUME_INFERENCE.md` gives the 8 MiB in-memory bound, the 1 MiB block
  copy to a temporary file, the 4 GiB default and both modes' option spellings, as the code has them.

## Observations for the owner (not changed)

- **Production's metadata resolves the checkpoint path a second time.** The metadata builder in
  `scripts/inference/predict.py` takes `resolved_checkpoint_path` if set, and otherwise resolves `args.checkpoint`
  again. Production sets `args.checkpoint` to the captured, already resolved path, so the second resolution returns
  it unchanged. Setting `resolved_checkpoint_path` as well, as the plain predict path in the same file does when it
  captures its checkpoint, would make that independent of the order of the two assignments. Today it holds, and the
  new test pins it for the dry run.

## Verification

- **The 9 modules** above give 848 passed and 19 skipped with the new test (847 before), with the same 189
  villa-dependent failures as before.
- **Ruff and mypy**, run on this branch at `6f784b5`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `0eb4b8d`,
  with 8,919 passed against main's 8,918 (the new test).
- **The 318 test modules outside the suite** give the same 23 failing ids as on `0eb4b8d`, with the same 4,124
  passed, 143 skipped and 2 xfailed.
- **#1131's two test modules** give 109 passed and 6 skipped on `6f784b5` and on this branch.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `6f784b5`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `6f784b5`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #628 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127 and #1129 to
  #1131. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), and #1117 in round
  #319. The owner's #1128, still open, was reviewed in 6433370903.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
