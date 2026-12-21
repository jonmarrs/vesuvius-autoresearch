# Design and architecture review — the owner's #629, regional checkpoint entries released before setup

Date: 2026-12-14, checked on 2026-12-21. Baseline: `8ca46a0` (main after round #322's own record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 09:12 UTC firing on 2026-12-14. The firings from 10:12 onward are left for later rounds.
Since round #322's baseline, main gained only round #322's own record. The mutants and the checks under
Verification were run on `8ca46a0`.

It takes **#629** (2026-11-29), the next merge in order. Regional prediction kept each decoded checkpoint whole,
optimizer state and all, until its model had loaded the saved weights. So the entries a prediction never uses were
still live when the CT was opened and the model was built, and the saved weights were still live when the model
moved to its device. #629 applied production's fix to `scripts/inference/predict.py` and
`scripts/inference/ensemble_predict.py`. Once a checkpoint and its configuration are validated, each keeps only the
configuration and the model state and deletes the checkpoint. After strict loading on CPU, it deletes the model
state before moving the model. #629's test is parametrized for one model and for an ensemble of two. It saves
nonzero weights and an unused optimizer tensor, and tracks both storages by weak reference. The optimizer storage
must be gone when the CT is opened and when each model is built, and the saved weights must be gone when each model
moves to its device. The exported probabilities must match the saved weights.

Later merges kept these lines. #795 opened the ensemble's CT during its first member, after that member's
checkpoint is released, and changed the test's CT check to one open. The four deletions are #629's, and none of
this code is registered.

## What changed

No code and no test changed. This record is the round's only file.

This round made 9 mutants of #629's part of today's code, five in single-model prediction and four in the
ensemble:
- the checkpoint kept whole for the rest of the run;
- for one model, the checkpoint released only just before the model is built, or just after;
- for an ensemble member, the checkpoint released only just before its model is built;
- the model state kept for the rest of the run, or released only after the model has moved.

It ran them against the 13 test modules that reach either regional script or `capture_stream`: 1,168 passed and 19
skipped, with 6 ids deselected that fail on main in this container for want of villa. **All 9 are killed, each by
#629's own test.** No test was needed.

## Verified, no change needed

- **Every release point has its own check.** A checkpoint kept until just before its model is built is caught at
  the CT open, for one model and for the ensemble's first member. One kept just past construction is caught at
  construction. Model state kept past the transfer is caught at the transfer.
- **The ensemble releases per member.** Each member's checkpoint is released before its own model is built, and
  its state before its own transfer. The test tracks the latest member at each construction and transfer, so a
  member that kept its checkpoint would be caught at its own construction.
- **The outputs are the saved weights'.** The test saves a bias of 1 and requires the exported probabilities to
  equal its sigmoid, so a release that dropped the weights before loading would be caught.

## Observations for the owner (not changed)

- **The inference guide documents this order for production only.** `docs/VOLUME_INFERENCE.md` says production
  discards unused checkpoint entries before opening the CT and releases the saved weights after strict loading,
  before moving the model. Both regional commands have done the same since #629, but the regional section does not
  say so. A sentence there would give the regional memory observations the same footing.

## Verification

- **The 13 modules** above give the same 6 villa-dependent failures, 1,168 passed and 19 skipped on main and on
  this branch.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `8ca46a0`, with the same 8,932 passed.
- **The 318 test modules outside the suite** give the same 23 failing ids as on `8ca46a0`, with the same 4,128
  passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `8ca46a0`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `8ca46a0`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #630, #631, #634, #636, #638, #640, #642, #643, #645,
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
