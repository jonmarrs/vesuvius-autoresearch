# Design and architecture review — the owner's #651, aligned probabilities released between mirror passes

Date: 2026-12-14, checked on 2026-12-27. Baseline: `e91b3a2` (main after the owner's #1252).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-12-14. The firings from 21:12 onward are left for later rounds.
Since round #333's baseline, main gained the owner's #1249, round #333's own record and, while this round's checks
ran, the owner's #1251 and #1252:
- #1249 checks whether any ink cutoff meets both a recall and a false positive target, in
  `repro/sota_data/ink_agreement.py`;
- #1251 ranks cleaned fiber paths before trimming retained fits, in `scripts/afv_generator_seam_repair.py`;
- #1252 compares selective and full trim on the same fitter jobs, in `repro/fibers/seam_cost.py`.

None touches `src/vesuvius_autoresearch/core/inference.py` or the 50 modules below. The full checks under
Verification were run on `d91555d`. The 50 modules, the mutants before and after the new test, ruff, mypy, the doc
audit and the modules that read the docs were run again on `e91b3a2`.

It takes **#651** (2026-11-29), the next merge in order. Regional single-model and ensemble prediction share
`multitask_probabilities` in `src/vesuvius_autoresearch/core/inference.py`. With test-time augmentation it runs the
model on the tile and on three mirrored copies, undoes each mirror on the view's probabilities, and adds them to
running sums. The owner's #620, reviewed in round #314, released each view's logits before the next forward. The
aligned ink and fiber probabilities stayed bound to the loop's names after they were added, so each later forward
began with the last view's pair still held. #651 deletes both names once they are added. `docs/REPOSITORY_AUDIT.md`'s
entry for #651 measured 512 KiB of previous-view probability storage at the third and fourth forwards on a
16-by-256-by-256 float32 tile, and none after. #651 extended the owner's mirror-pass test to keep a weak reference
to each aligned probability as its mirror is undone, and to check at each forward that none is alive.

Later merges reshaped the loop: it now returns no fiber for ink-only exports, sums the views in place when gradients
are off, and deletes each aligned probability as soon as it is added. #651's release stands in today's code as the
two `del` statements. None of this code is registered.

## What changed

One test (two cases) added to `tests/test_volume_inference_contracts.py`, at its end. No other file changed, and no
owner line changed.

This round made 4 mutants of #651's part of today's code: each aligned probability kept past the next forward, ink's
or fiber's, and each view's probability before its flip kept under another name, ink's or fiber's. It ran them
against the 50 test modules that reach the inference helpers or the regional predictors, the set round #314 used:
2,274 passed and 28 skipped, with 155 ids deselected that fail or error on main in this container for want of
villa. Keeping an aligned probability is killed by the owner's mirror-pass test. Round #314's mutants of the same
two lines were killed too.

Two survived: **each view's probability kept before its flip.** The sigmoid's output is needed only until it is
flipped. If the loop flips it into a new name and keeps the old one, the unaligned ink or fiber plane stays alive
through the next forward, the same 256 KiB per plane that #651 released on the audit's tile. The owner's test follows
the aligned probabilities, and the sigmoid's outputs only for the first view, whose outputs become the sums. It runs
with fiber only.

The new test, **`test_mirror_pass_releases_unaligned_probabilities_before_next_forward`**, keeps a weak reference to
every sigmoid output, with fiber and without it. At each forward, and at the end, every view's outputs but the
first's must be gone, and the returned ink must be the first view's storage.

With it, all 4 mutants are killed.

## Verified, no change needed

- **The release holds in both of today's paths.** With gradients off, the first view's outputs are the sums and the
  other views are added in place. With gradients on, each addition builds new sums. Either way the aligned names are
  deleted once added, and nothing else holds them.
- **Both regional predictors call it without gradients.** `scripts/inference/predict.py` and
  `scripts/inference/ensemble_predict.py` wrap their tile loops in `torch.no_grad()`. Under autograd, the sigmoid would
  keep its output for the backward pass whatever the loop deletes.
- **An ink-only export deletes a fiber name that holds nothing.** Without fiber, the view returns `None` for it, and
  the second `del` releases no storage.
- **The averages are unchanged.** The views are added in the same order and divided by four, as before #651. The
  owner's test compares both planes exactly with the expected averages.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,276 passed and 28 skipped on this branch at `e91b3a2`, against 2,274 on
  `e91b3a2`, with the same 155 villa-dependent failing or erroring ids. On `d91555d` they gave the same.
- **The mutants**, run again on `e91b3a2`, give the same results: 2 of 4 killed on main and 4 of 4 on this branch.
- **Ruff and mypy**, run on this branch at `e91b3a2`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It would reformat 4 places in the owner's lines of the test file, as it does on main.
  - Mypy is clean over the worktree's 1,285 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `d91555d`, with 8,983 passed against main's 8,981 (the new test, two cases).
- **The 355 test modules outside the suite** give the same 23 failing ids as on `d91555d`, with the same 5,255 passed,
  144 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `e91b3a2`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `e91b3a2`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The harness now deselects erroring ids.** On the first run, it deselected only main's failing ids, not its 30
  erroring ones in `tests/test_experimental_interfaces.py`, which need villa. The two survivors then stopped on one of
  those errors and were counted as killed. The run reported here deselects both. In rounds #304 to #333, main had no
  erroring id in the modules each round ran.
- **Merged since round #232's baseline, and not reviewed:** #653, #655, #657, #658, #660, #661, #663, #667, #669, #671,
  #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710,
  #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852,
  #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to
  #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009,
  #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127,
  #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to
  #1245, #1247 to #1249, #1251 and #1252. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898),
  #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154
  were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083,
  and merged on the commits reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
