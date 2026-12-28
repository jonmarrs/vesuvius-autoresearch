# Design and architecture review — the owner's #671, ensemble checkpoint digests bound to the loaded weights

Date: 2026-12-15, checked on 2026-12-28. Baseline: `0843d3b` (main after round #343's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 06:12 UTC firing on 2026-12-15. The firings from 07:12 onward are left for later rounds.
Since round #343's baseline, main gained only round #343's own record.

It takes **#671** (2026-11-30), the next merge in order. `scripts/inference/ensemble_predict.py` loads each member's
checkpoint and records the members' paths and configurations. It loaded each member from an open handle on its path,
and recorded no digest. #671 captures each member with `capture_stream`, which hashes one bounded read as it copies
it into a snapshot: in memory up to 8 MiB, in a temporary file above. It refuses a member whose path now resolves
somewhere other than where the preflight resolved it, loads the weights from the snapshot, and records the digests as
`ensemble_checkpoint_sha256s`, in member order. A later merge bounded the capture by `--max_checkpoint_bytes`, where
#671 passed the system's largest size, and records each member's byte count in the resource plan beside that limit.
`docs/VOLUME_INFERENCE.md` names the three member lists and says each digest comes from the snapshot that member's
weights were loaded from.

#671's two tests are in `tests/test_regional_artifact_plan.py`:
- **`test_ensemble_records_the_digest_of_each_loaded_snapshot`** runs two members, the second above 8 MiB. It
  rewrites each file after its capture and before decoding, and requires the original weights loaded, the original
  bytes' digests recorded, each snapshot closed before the next is loaded, and an in-memory snapshot for the small
  member only.
- **`test_ensemble_refuses_a_member_redirected_after_preflight`** turns the second member's path into a link to a
  copy once the first has loaded, and requires the run refused before the second model is built, with no output.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 8 mutants of #671's part of today's loop and record, and ran them against the 50 test modules round
#339 used: 2,305 passed and 28 skipped, with the same 155 ids deselected that fail or error on main in this container
for want of villa. All 8 are killed:
- **no selection check**, by #671's test of a redirected member;
- **the weights loaded from the path** instead of the snapshot, **the digest taken from the path after loading**,
  **the digests recorded in reverse**, **the first digest repeated**, **no digests recorded** and **only the last
  digest recorded**, by #671's test of the loaded snapshots;
- **the weights loaded once the capture has closed**, by the owner's test that the default training configuration
  can be published as inference metadata, whose ensemble case reads from the closed snapshot.

## Verified, no change needed

- **The digest is of the bytes loaded.** `capture_stream` hashes each block as it writes it to the snapshot, and
  refuses a file whose size, modification time or change time moved while it was read. The loader reads only the
  snapshot, so a file replaced after its capture changes neither the weights nor the digest.
- **A moved link is refused at either end.** The preflight resolves each requested path, and the capture resolves it
  again when it opens the file; a member whose link moved between the two is refused before it is loaded. A link
  moved after loading is refused by the recheck before any write, which the owner's
  `test_prediction_rechecks_the_requested_checkpoint_link_before_writes` runs for ensembles too.
- **One snapshot at a time.** The snapshot closes when the capture's block ends, before the next member is captured,
  and only the decoded state is kept. Temporary file space is one member's archive, as the document says.
- **The three lists line up.** The digest is appended in the same loop iteration as the member's configuration, and
  the paths are the ones the loop walks, so `ensemble_checkpoints`, `ensemble_checkpoint_sha256s` and
  `ensemble_model_configs` share the member order. Single-model and production runs record `checkpoint_sha256` from
  the same kind of capture.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,305 passed and 28 skipped on this branch, as on `0843d3b`, with the same 155
  villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `0843d3b`, with the same 9,013
  passed.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `0843d3b`, with the same
  5,397 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `0843d3b`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `0843d3b`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Merged since round #232's baseline, and not reviewed:** #673, #675, #676, #678, #680, #682, #684, #685, #688, #691,
  #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732,
  #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891
  to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996
  to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to
  #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149,
  #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262. #1100 and
  #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629,
  posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903,
  6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed.
  #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
