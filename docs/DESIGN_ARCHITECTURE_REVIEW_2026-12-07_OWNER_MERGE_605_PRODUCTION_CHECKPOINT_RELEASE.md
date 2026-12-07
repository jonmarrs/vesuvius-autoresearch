# Design and architecture review — the owner's #605, releasing production's saved checkpoint state

Date: 2026-12-07. Baseline: `32bec08` (main after round #298's #917).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 07:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
08:12 to 15:12 are left for later rounds. Since round #298's baseline, main gained only #917, round #298's own record.
The owner merged #918 to #920 after this round's baseline. They touch the proofreader's directory walks and ranked
inference planning, not the production command, and are left for later rounds.

It takes **#605** (2026-11-26), the next merge in order. Production still held unused optimizer storage when it
opened the CT. It also still held the saved weights when it moved the initialized model to the device. #605 added two
statements to `scripts/production_predict.py`:
- **`del ckpt`**, straight after the weights are taken from `model_state_dict`, or from the legacy `model` entry;
- **`del state`**, straight after strict loading and before the model is moved.

It also added a sentence to `docs/VOLUME_INFERENCE.md`, and a test to `tests/test_production_predict.py`,
`test_production_releases_saved_checkpoint_storage`, for both entries. The test saves a checkpoint with an unused
optimizer tensor and weak-references the storage of that tensor and of the weights. It requires the optimizer's
storage gone when the CT is opened and the weights' storage gone when the model is moved, and checks the pixels.

Later merges kept both releases in place. #627 (`58985f4`, "Bound production checkpoint snapshot memory") moved the
decode inside `capture_stream`, and the checkpoint path check from #600 now sits there too. The test is unchanged.
None of this code is registered.

## What changed

### Nothing beyond this record

This round made 6 mutants of #605's releases. It ran them against the 198 passing tests of
`test_production_predict.py`, `test_production_artifact_plan.py`, `test_volume_read_contracts.py` and
`test_villa_baselines_launchers.py`, with 3 villa-dependent ids deselected. Each of those fails on main too.

Five were killed, and #605's test alone kills each of them:
- the checkpoint kept, or released only after the CT is opened;
- the saved weights kept, or released only after the model is moved;
- the legacy `model` entry ignored.

One survived, and it is equivalent: **the weights taken as a shallow copy of the checkpoint's dictionary.** The copy
holds the same tensors, so every storage is released at the same point.

With #605's test deselected, all six survive. It is the only test of these releases, and the only production test of
the legacy `model` entry. It runs in the curated suite, but not in the `portable` profile, as round #297 noted.

No test was added, because no non-equivalent mutant survived.

No code changed. No defect was found.

## Verified, no change needed

- **The configuration holds no tensor.** `config_dict` is the checkpoint's `config` entry, which outlives `del ckpt`.
  It must pass `json.dumps` before any later step, so it cannot hold a tensor that would keep checkpoint storage alive.
- **The capture's snapshot is closed.** `capture_stream` enters its snapshot in an `ExitStack`: a `BytesIO` for a
  checkpoint up to 8 MiB, otherwise a temporary file. The stack closes it when the `with` block ends, before the CT is
  opened. Production's `snapshot` name stays bound to the closed object, but a closed `BytesIO` holds no buffer.
- **The weights are released before the device copy.** `model.load_state_dict` copies into the model's own
  parameters, so after `del state` the model holds the only weights, on the CPU until `.to(device)` moves them.

## Observations for the owner (not changed)

- **A dry run keeps the saved weights to the end.** It returns its plan before the model is built, with `state` still
  bound. The dry run does no inference, and its process ends with the plan, so this was left as it is.

## Verification

- **The production modules.** No test module changed. The four modules above give 198 passed and 1 skipped. They
  also give 3 failures, each villa-dependent and the same on `32bec08`.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `32bec08`, with the same 7,235 tests
  passed.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `32bec08`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The baseline.** `32bec08` has the same tree as round #298's branch, because #917 merged with nothing else on main.
  Its runs on that branch are the baseline here.
- **The doc audit**, run alone on clean worktrees, lists the same unresolved references as on `32bec08`. A full
  run leaves the ignored `scripts/_finetune_lejepa_runner.py` behind, which four dated records cite, so the audit is
  compared without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The production command is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #606 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911, #913 and #915.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
