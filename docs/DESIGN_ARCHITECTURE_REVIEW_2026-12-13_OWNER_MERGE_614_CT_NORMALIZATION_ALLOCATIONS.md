# Design and architecture review — the owner's #614, reducing CT normalization allocations

Date: 2026-12-13. Baseline: `a2457d1` (main after round #307's #1002).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:12 UTC firing on 2026-12-13. The firings from 19:12 to 22:12 that day are left for later
rounds. Since round #307's baseline, main gained the owner's #1001, which has the LeJEPA launcher find its volumes
and Villa in its own checkout, and #1002, round #307's own record. Neither touches the CT reader.

It takes **#614** (2026-11-26), the next merge in order. `FastVesuviusVolume.read_ct` in
`src/vesuvius_autoresearch/core/vesuvius_loader.py` turns a decoded CT block into float32. For uint8 and uint16 it
cast the block to float32 and then divided into a second array. A block in nonnative byte order was first copied
into native order. #614 rewrote the integer path:
- **classification.** The dtype is classified in native byte order, so a big-endian uint16 still scales by 65535,
  with no byte-order copy.
- **one cast.** The block is cast once to native float32, and that array is divided by its scale in place.
- **the fallback.** An unknown dtype still falls back to the /255 scale with its limited warning, and floating CT
  still passes through as float32.

Its audit entry gives the traced normalization peak at 4096 by 4096. It falls from 128 MiB to 64 MiB for uint8 and
native uint16, and from 160 MiB to 64 MiB for nonnative uint16. #614 added
`test_integer_ct_normalization_reuses_the_float32_cast` to `tests/test_volume_read_contracts.py`. For read-only
strided uint8, little-endian uint16 and big-endian uint16 blocks, it requires one cast, the returned array to be that
cast, exact values and unchanged source bytes.

No later merge changed `read_ct`. All its integer-path lines are #614's, and none of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 8 mutants of today's code, aimed at #614's part of it. It ran them against the 1,586 passing tests of
the 34 test modules that reach the CT reader, with 218 ids deselected that fail on main in this container for want of
villa.

#614's test kills 5 of them:
- **dividing into a new array**, as before #614;
- **swapping the byte order first**, as before #614;
- **classifying in stored byte order**, which sends big-endian uint16 to the /255 fallback;
- **scaling uint16 by 255**;
- **casting to float64**.

The modules kill one more, **warning on uint8**, through the S3 dataset module's check of which dtypes warn. The other
two survive and are equivalent:
- **`copy=False` on the integer cast.** A cast to another dtype always copies.
- **checking for floating CT in stored byte order.** `np.issubdtype` ignores byte order.

With #614's test deselected, the other modules kill the three value mutants and the warning mutant. The two
allocation mutants, dividing into a new array and swapping the byte order first, survive. So #614's test is the only
one that pins the saving, and it pins it in both byte orders. No test is added.

## Verified, no change needed

- **The arithmetic.** A 4096-by-4096 uint8 slice is 16 MiB and its float32 form 64 MiB. Before #614, the cast and
  the divided copy made 128 MiB. A nonnative uint16 slice added a 32 MiB byte-order copy, for 160 MiB. One in-place
  float32 array is 64 MiB.
- **Byte order.** The float32 cast writes native order whatever the source's order, so classifying the native dtype
  and dividing the cast give the same values as before. The S3 dataset module checks big-endian uint16 at 65535 and
  4096 through `read_ct` and slicing.
- **The source.** The block from `_read_chunk` is only read. #614's test makes it read-only and strided, and checks
  its bytes are unchanged.
- **The warning text.** An unknown dtype's warning now names the dtype in native order, so a big-endian int16 store
  is reported as `int16`. The /255 fallback does not depend on byte order, so nothing else changes.
- **Strict reads** still refuse booleans and other integer and complex encodings before any fallback, as
  `tests/test_volume_read_contracts.py` checks.
- **The doc.** `docs/VOLUME_INFERENCE.md` says the reader scales the native float32 cast in place. That matches.
- **What this container cannot run.** The labeled dataset's big-endian case in `tests/test_labeled_dataset_contracts.py`
  needs villa here and was among the deselected ids. The S3 dataset module covers `read_ct` in both byte orders.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 34 modules** above give 1,586 passed and 27 skipped, with the same 218 villa-dependent failures as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 265 modules, gives the same 397 failing ids as on `a2457d1`, with the same
  8,098 tests passed.
- **The 318 test modules outside the suite** give the same 23 failing ids as on `a2457d1`, with the same
  3,906 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `a2457d1`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `a2457d1`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The reader is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Owner PRs.** This session reviewed the owner's #1001 with a comment only. It posted after the owner had merged
  the PR, and noted one untested guard: an empty inherited `PYTHONPATH` must not add the caller's directory.
- **Merged since round #232's baseline, and not reviewed:** #615 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000 and #1001.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
