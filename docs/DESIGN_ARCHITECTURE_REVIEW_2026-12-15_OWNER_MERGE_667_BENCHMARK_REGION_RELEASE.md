# Design and architecture review — the owner's #667, decoded regions released between benchmark reads

Date: 2026-12-15, checked on 2026-12-28. Baseline: `2dab929` (main after round #341's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 04:12 UTC firing on 2026-12-15. The firings from 05:12 onward are left for later rounds.
Since round #341's baseline, main gained the owner's #1262 and round #341's own record.

It takes **#667** (2026-11-30), the next merge in order. `scripts/benchmark_volume_cartographer.py` times repeated reads
of one region through two readers, a direct Zarr array and the `FastLocalVolume` wrapper, and checks each payload's
layout and digest outside the timed read. Each loop iteration kept its payload until the next read had returned, so two
decoded regions were live at once. #667 deletes the payload after it is checked, before the next read.
`docs/REPOSITORY_AUDIT.md`'s entry traced a 64 MiB region's peak allocations at about 128 MiB before and 64 or 65 MiB
after, in C and Fortran order, with the same digests. `docs/LOCAL_VOLUME_READS.md` now says the benchmark releases each
region after verification and before the next read.

#667's test, **`test_benchmark_releases_each_payload_before_the_next_decode`**, wraps every Zarr array read and
requires the array the previous read returned to be gone when the next read starts, over one warmup round and two
measured rounds. Later merges added a recheck of the source after the loop, which reads the region once more through
a reopened array; the test covers that read too. None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 8 mutants of today's loop, aimed at #667's release, and ran them against the 4 test modules that
reach the benchmark or its wrapper: 224 passed, with none failing. All 8 are killed by #667's test:
- **no release at all**;
- **the release only in measured rounds**, or **only in warmup**;
- **one release after each round**, so the round's first payload is live during its second read;
- **the release only after the direct reader**, or **only after the wrapper**;
- **each round's first payload kept** until the next round's first read;
- **the last payload kept** until the recheck after the loop.

## Verified, no change needed

- **The release is outside the timed read.** The payload is deleted after `timed` has returned its duration and
  after the check, so the measured interval holds only the read.
- **Nothing else keeps a payload.** `timed` returns the result it was given, the check keeps only the digest, and
  the read callables capture the readers and the selection, not a payload. The recheck's payload is a temporary,
  released once it is checked.
- **The test watches both readers' payloads.** The wrapper's `get_chunk` returns `np.asarray` of the Zarr array's
  result, which is that same array, so the array the test watches is the payload the loop holds. Were the wrapper to
  copy, the test would watch the freed original instead of the copy.
- **The document matches the code.** `docs/LOCAL_VOLUME_READS.md` drops returned arrays from what else adds to
  process memory: one payload at a time is live, and it is within the read budget checked before either path
  decodes.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 4 modules** above are in the standard suite, and give 224 passed on `2dab929`, with none failing.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `2dab929`, with the same 9,011
  passed.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `2dab929`, with the same
  5,397 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `2dab929`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `2dab929`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Merged since round #232's baseline, and not reviewed:** #669, #671, #673, #675, #676, #678, #680, #682, #684, #685,
  #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728,
  #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887,
  #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993,
  #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103,
  #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to
  #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262. #1100
  and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629,
  posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903,
  6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed.
  #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
