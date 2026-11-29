# Design and architecture review — the owner's #541, local file URIs for training inputs

Date: 2026-11-29. Baseline: `6daf9e8` (main after round #238's merge).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-11-29. Round #238's PR was merged at the start of this firing; its
review had not been posted when the 20:12 firing's work stopped. Since round #238's baseline, the owner merged #645,
which reuses the numeric proofreader mask's validation buffers. It is listed below for a later round.

It takes **#541**, which lets training and validation name their volumes as absolute local `file://` URIs. The new
`training_volume_path` in `scripts/training/input_paths.py` decodes such a URI without following the volume's link.
It leaves anything else, and any name that exists as written, as it is. It refuses a relative or remote file URI.
These places now use it:
- the trainer's labeled, unlabeled and validation datasets;
- the validation fingerprint;
- the pseudo-label's segment name;
- checkpoint protection;
- the workspace status command.

`scripts/training/` takes tests only. No defect was found elsewhere in #541, so no code changed.

## What changed

### The decoding is tested where it needs no villa (`test_training_data_sources.py`, `test_workspace_status.py`)

This round made 18 mutants of #541's changes. #541's tests that run here killed 10. Four new test functions, 4
cases, kill 5 more:
- **A file URI is decoded without following the volume's link.** For a symlinked `visible #1/surface_volume.zarr`,
  the percent-encoded URI gives the link's path, not its target. So does the URI with its scheme in capitals, or
  with `localhost`.
- **Validation labels are found beside a percent-encoded file URI volume**, `held out #1`.
- **A pseudo-label is named by the decoded segment:** `seg #1_pseudo.png`, not `seg%20%231_pseudo.png`.
- **A blocked file URI stops that volume's checks** in the workspace report. It gives one entry for the volume, and
  none for its labels.

No code changed. No defect was found.

### Three mutants need villa to tell apart

**Passing the raw URI instead of the decoded path** to the trainer's labeled, unlabeled or validation dataset was not
killed here. #541's tests of those three call sites run the trainer's patch discovery, which uses villa's
`find_valid_patches`. This container has no villa checkout, so those tests fail before they reach the datasets. The
one that runs here, validation with a patch catalog, passes either way, because the dataset opens a file URI itself.
The labeled dataset's sidecars are found from the decoded path, which #541's sidecar test checks where villa is
present.

## Verified, no change needed

- **The training-data guide states what the code does.**
  - Percent-encoded names are decoded.
  - Sidecars are found beside the visible link.
  - The same spelling names the pseudo-label's segment.
  - A URI and its path give one fingerprint.
  - The workspace checks take the inspected checkout as their base.
- **A relative or remote file URI is refused**, as #541's workspace test checks for `file:train/...` and
  `file://another-host/...`.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched modules.** `test_training_data_sources.py` and `test_workspace_status.py` give 99 passed and 16
  failed, against 95 and 16 before. The 16 need villa's `find_valid_patches`.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched modules.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #238's run. It runs both touched
  modules, and the 4 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,760 passed and 4 xfailed, as in
  round #238.
- **The doc audit**, run alone, lists the same unresolved references as on `6daf9e8`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **#541's code is unchanged.** Its mutants were run in a worktree, against the 163 tests of the three touched
  modules that pass here, and then the 4 new ones. The 16 that fail here all need villa's `find_valid_patches`, and
  are among the suite's known failing ids.
- **The mutants are a sample.** 15 of the 18 are killed, and the 3 above are not, here.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #542, #543, #545, #547,
  #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634, #636, #638, #640, #642 and #645.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
