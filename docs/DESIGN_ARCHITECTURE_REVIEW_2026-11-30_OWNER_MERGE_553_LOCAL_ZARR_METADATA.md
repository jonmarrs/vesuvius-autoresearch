# Design and architecture review — the owner's #553, local Zarr metadata at volume open

Date: 2026-11-30. Baseline: `b3eff18` (main after the owner's #657).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 03:12 UTC firing on 2026-11-30. Since round #244's merge, the owner merged #657, which reuses
the regional mirror sums during inference. It is listed below for a later round.

It takes **#553**, which makes the shared local reader, `FastLocalVolume` in `volume_cartographer_wrapper/volume.py`,
check an array's metadata when it opens. Before #553:
- a zero or wrong-rank chunk was accepted;
- a fractional size was truncated, and a boolean became an integer;
- any chunk separator was taken from `.zarray`;
- malformed metadata raised Zarr's own exception through the proofreader launcher.

Now the shape and the chunks must be three positive integers. The separator Zarr resolves must be a dot or a slash,
and the edited-label verifier makes the same separator check. A failure to open names the selected array as a
`ValueError`.

The reader and `core/proofreader_session.py` are not registered. This round found one defect next to #553's checks,
in the memory order, and fixes it.

## What changed

### The reader refuses a memory order other than C or F (`volume_cartographer_wrapper/volume.py`)

Zarr v2 stores chunks in C or F order. Zarr 2.18.3 opens a `.zarray` with any `order` value, and #553's checks
passed it, so the value was first used at the first chunk read:
- **`1` raised `TypeError: order must be str, not int`.** The plain proofreader launch reads wide labels' chunks for
  its range check. The launcher catches only `OSError`, `ValueError` and `RuntimeError`, so the launch would end in
  a traceback rather than "Proofreader launch failed". Reproduced through the launcher's preflight with uint16
  labels.
- **`"A"` and null were read as C order**, a layout the store does not name.

The reader now refuses any order other than `"C"` or `"F"` at open, as a `ValueError` naming the array. Two new
test functions, 4 cases:
- `1`, `"A"` and null are refused at open, with the array's path. All three fail on the old code.
- A volume written in F order is read in its own layout. This passes on both.

The local volume reads guide now states the open-time rules #553 added, and this one.

### #553's checks are tested once more (`tests/test_volume_read_benchmark_contracts.py`)

This round made 19 mutants of #553's changes. The 255 tests that pass here, of six modules that use the reader,
killed 16. One new test function, 2 cases, kills one more:
- **A codec entry Zarr cannot build is refused as the reader's own error.** A compressor with an unknown argument,
  or a filter that is not a codec, makes Zarr raise `TypeError` at open. The reader names the array as a
  `ValueError`, which is what the launcher catches. This kills dropping `TypeError` from the errors the reader
  turns into its own.

The other 2 cannot be reached with Zarr 2.18.3, below.

### Two mutants cannot be reached with this Zarr

- **The separator's default when the array has none.** Zarr 2.18.3 always sets the opened array's separator, and an
  omitted one resolves to a dot, so the default is never used.
- **`KeyError` among the errors turned into the reader's own.** No metadata this round tried raises it at open.
  Missing keys and undecodable values raise Zarr's `MetadataError`, and codecs raise `ValueError` or `TypeError`.
  The clause may serve another Zarr 2 version.

## Verified, no change needed

- **The proofreader guide's sentence is the verifier's check:** a bare uint8 array of the CT shape, positive chunk
  sizes, a dot or slash separator and zero fill.
- **A recorded launch refuses malformed metadata too.** Receipt creation opens the arrays with the same reader, so
  `null` metadata is refused there as a `ValueError` and no receipt is written. Round #244 checked this.
- **Fill values are not checked at open**, as the audit entry says. A list fill value opens and fills an absent
  chunk; the prepared-fragment check is the place for stored training data.

## Observations for the owner (not changed)

- **The edited-label verifier opens its store itself**, not through the shared reader, so it does not get the order
  check. Villa writes that store, so its order is Zarr's default. A store edited by hand to carry `"order": 1`
  fails at the first crop with Zarr's `TypeError`. The checker's command line catches it and exits 1, but its
  message does not name the store.

## Verification

- **The touched module.** `test_volume_read_benchmark_contracts.py` gives 84 passed, against 78 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched files.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #244's run. It runs the touched
  module, and the 6 new cases pass in it. It also runs the wheel installation test, which reads a volume through
  the installed reader.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,785 passed and 3 xfailed, as in
  round #244.
- **The doc audit**, run alone, lists the same unresolved references as on `b3eff18`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **#553's mutants were run in a worktree**, against the 255 tests that pass here of six modules that use the
  reader, and then the 2 new codec cases. The fix's own 4 mutants are all killed by the new order tests.
- **The mutants are a sample.** All 19 of #553's were run again with the new tests: 17 are killed, and the 2 above
  are not.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653, #655 and #657.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
