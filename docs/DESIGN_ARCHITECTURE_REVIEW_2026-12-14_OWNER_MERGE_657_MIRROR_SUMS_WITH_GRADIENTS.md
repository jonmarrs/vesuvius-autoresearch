# Design and architecture review — the owner's #657, mirror sums kept out of place with gradients on

Date: 2026-12-14, checked on 2026-12-27. Baseline: `9dc0edd` (main after round #336's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-12-14. The firings from 2026-12-15 onward are left for later rounds.
Since round #336's baseline, main gained only round #336's own record.

It takes **#657** (2026-11-30), the next merge in order. Without augmentation, `multitask_probabilities` in
`src/vesuvius_autoresearch/core/inference.py` returns the first view's probability planes. With it, the three mirrors
were each added into a new sum, and the sum divided into a new quotient. #657 adds `_accumulate_probability`. When
gradients are off, each mirror is added into the first view's sigmoid outputs in place, if the two have one dtype,
and the sums are divided in place. A mirror of another dtype still makes a new, promoted sum. With gradients on, the
old arithmetic is kept, out of place. `docs/REPOSITORY_AUDIT.md`'s entry for #657 measured 2 MiB less allocation per
16-by-256-by-256 float32 tile with both heads, and says that probabilities and the tested gradients matched exactly.

#657 made **`test_mirror_pass_releases_logits_and_probability_scratch`** also require that both returned planes
share storage with the first view's sigmoid outputs. It added
**`test_mirrored_inference_preserves_probability_dtype_promotion`**, a float32 first view and float64 mirrors.

Today's code for this part is as #657 left it. Both regional predictors call the helper with gradients off. None of
this code is registered.

## What changed

One test (2 cases) added to `tests/test_volume_inference_contracts.py`, at its end. No other file changed, and no
owner line changed.

This round made 9 mutants of #657's code and ran them against the 50 test modules that reach the inference helpers
or the regional predictors, the set rounds #314 and #334 to #336 used: 2,294 passed and 28 skipped, with 155 ids
deselected that fail or error on main in this container for want of villa. Eight are killed:
- **sums never reused**, **reused only with gradients on**, **never added in place**, **added into the mirror instead
  of the sum**, and **reused sums divided out of place, as before #657**, by #657's check of the returned storage;
- **added in place across dtypes**, by #657's dtype test;
- **the reused ink sum, or the reused fiber sum, not divided**, by a regional test of a complete region, which expects
  an exported probability of 0.5 everywhere and gets 2.

One survived: **sums reused with gradients on as well**. Sigmoid's backward reads its output, so adding a mirror into
that output with gradients on makes backpropagation fail. No published plane changes, since both predictors run with
gradients off. But #657 kept the old arithmetic for gradients on, and its audit entry says the gradients matched. No
test backpropagates through the helper: #657's tests run with gradients off, and round #335's runs with gradients on,
but with inputs that need none.

The new test, **`test_mirrored_probabilities_backpropagate_when_gradients_are_enabled`**, runs the helper with
gradients on, with and without fiber. The input and a scale in the model need gradients. Both planes must equal, to
the bit, the four views averaged outside the helper, and so must the gradients to the input and the scale.

With it, all 9 mutants are killed.

## Verified, no change needed

- **Only the helper's own planes are written.** With gradients off, the first view's planes are new sigmoid outputs,
  and each mirror is a new flipped copy. Neither is the caller's batch, the model's logits or a view of them.
- **Dtype promotion is kept.** A sum of one dtype and a mirror of another is made out of place, at the promoted
  dtype, and later mirrors of that dtype are added into it in place. A mirror of lower precision than the sum is also
  added out of place, though in place would give the same values. That costs a plane only in a run that mixes
  precisions across views, which neither predictor does.
- **The callers only read the returned planes.** The single predictor adds them, weighted, into its accumulators,
  and the ensemble adds them into its tile sums. Each call's planes are new storage, so no caller sees one change.
- **The returned planes are as before.** `[:, 0]` of the divided sums has the shape, dtype and values of the old
  quotient's, and with one channel it is contiguous.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,296 passed and 28 skipped on this branch, against 2,294 on `9dc0edd`, with the
  same 155 villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It would reformat 4 places in the owner's lines of the test file, as it does on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids
  as on `9dc0edd`, with 9,004 passed against main's 9,002 (the new test, 2 cases).
- **The 363 test modules outside the suite** give the same 23 failing ids as on `9dc0edd`, with the same
  5,336 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `9dc0edd`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `9dc0edd`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **The records of rounds #335 and #336 lost their last line.** Both end mid-sentence, in the list of merges still not
  reviewed from before. The line they lost is the last line of this record, and its list is unchanged since round
  #334's record. My script that rewrapped the list of merges not reviewed dropped it in round #335, and round #336's
  record was drafted from that one. This record was checked against round #334's for the line.
- **Merged since round #232's baseline, and not reviewed:** #658, #660, #661, #663, #667, #669, #671, #673, #675, #676,
  #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716,
  #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
  to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923,
  #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134,
  #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249,
  #1251 to #1253. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and
  #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open,
  in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits
  reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
