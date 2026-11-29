# Design and architecture review — the owner's #519, #546 and #563, the checkpoint gate

Date: 2026-11-29. Baseline: `81edfee` (main after the owner's #630).
Reviewer: Claude (Anthropic), at the owner's request.

This round began at the 17:12 UTC firing on 2026-11-24. The session stopped, and the round resumes at the 14:12 UTC
firing on 2026-11-29. In between, the owner merged 70 pull requests: #546 and #560 to #630. Those this round does not
take are listed below for later rounds.

It takes the checkpoint gate:
- **#519**, merged before round #232, refuses every checkpoint that is not a torch zip. Before any
  `weights_only=False` load it audits the pickle against an allowlist. The gate is
  `core/checkpoint_refusal.py` and `core/checkpoint_tools.py`, with the pickle walk in
  `repro/first_letters/pherc0211_control/audit_pickle.py`.
- **#546** loads the published nnUNet fiber checkpoints weights-only, with NumPy scalars allowed, so the audit no
  longer refuses `fiber_hz_vt`.
- **#563** closes #519's post-merge findings. One of them, LOW-3, is that five scripts loaded Lightning checkpoints
  with `weights_only=False` after checking only the zip signature. They now load through a new helper,
  `load_lightning_checkpoint`, which audits first.

Before the session stopped, this round had found LOW-3's five sites itself, with a test that failed on them. #563
fixed them first, in the same way, so that test was replaced by the broader one below.

The two core modules are not registered. No defect was found in them, so neither changed. `audit_pickle.py` is
registered and is left for a later round.

## What changed

### Every unpickling site in the repository is checked (`tests/test_checkpoint_gate_519_followups.py`)

#563's test names six files and checks that each loads through the helper. A new script that unpickles a checkpoint
would not be among them. Five new test functions, 16 cases, scan the repository's own Python instead. Two kinds of
call may unpickle a checkpoint whole: a Lightning `load_from_checkpoint`, and a torch load whose `weights_only` is not
plainly `True`. A torch load without the keyword counts too, since it follows the installed torch's default. The test
allows either only inside `load_lightning_checkpoint` and `load_checkpoint`, which audit the pickle first. Its other
tests check the scan itself:
- it finds exactly those two sites today;
- it counts each way to unpickle and leaves safe loads alone;
- it names a site by its innermost function.

Three mutants outside #563's six files survived the owner's tests, and the scan kills all three:
- `weights_only=False` in the glyph triage's load;
- `weights_only=False` in the PHerc. 343 checker;
- the glyph load without the keyword.

The scan leaves out villa and its preserved copy, which are upstream code, and the tests, which build refused
checkpoints on purpose. It covers `repro/gp_winner/`. The ResEnc script there patches `torch.load` to audit first and
then set `weights_only=False` through its keyword arguments. The scan reads keywords as written, so it does not see
that load; #519's test of the patched load is what guards it. The test says so.

### The gate's edges are tested

This round made 34 mutants of the two core modules, and the existing tests killed 21. Twelve new test functions, 16
cases, kill the 11 others that are not equivalent:
- **URLs.**
  - A name with `://` after a directory, such as `sub/hf://scrollprize/w.pt`, is refused even when a file has that
    name. fsspec reads `sub/hf` as a protocol and fails, while torch would open the local file.
  - A one-letter scheme is a scheme, as the module's rule states. fsspec reads `x:w.pt` as a local name today, so
    this pins the rule rather than a live gap.
- **A path, not a buffer.** The Lightning helper refuses a buffer, bytes or a number with the gate's own
  `TypeError`, before Lightning is called.
- **The signature.**
  - An empty zip archive starts with its end record, `PK\x05\x06`. `zipfile.is_zipfile` accepts it, torch does not
    read it as a zip, and neither does the gate.
  - A checkpoint held as bytes is judged by its first four bytes, and a clean one passes the audit.
  - `checkpoint_is_zip` answers `False` for a missing file or a URL rather than raising.
- **The audit's copy of a buffer** is deleted after an audit that passes and after one that refuses.
- **The Lightning helper audits the file Lightning opens.** Through a symlinked directory, `link/../w.pt` and its
  absolute form name different files. With a clean checkpoint on one side and a refused one on the other, the helper
  audits and hands over the same file, the absolute one.
- **`load_checkpoint`.**
  - A weights-only load is not audited: torch's weights-only unpickler refuses a zip carrying `os.system`, with or
    without NumPy scalars, and nothing runs.
  - `allow_numpy_scalars` does not turn an audited full load into a weights-only one.
- **The ResEnc allowlist** admits the warmup scheduler its checkpoints record, and the detector allowlist refuses it.

### Two mutants are equivalent, and one was remade

- **Dropping the `^` from the scheme pattern** changes nothing: `_SCHEME.match` anchors at the start anyway.
- **Loading the audit module afresh on every call**, without its cache, runs the same audit from the same file, only
  more slowly.
- **Deleting the ResEnc allowlist's one extra name** left `{}`, an empty dict, and the module failed to import. That
  mutant was remade as a misspelt class name, which only the new ResEnc test kills.

### The touched module is in the standard suite (`scripts/run_validation_tests.py`)

The scan names the loop's `checkpoint_tools.py`, so `test_every_test_of_the_loops_code_is_in_the_standard_suite`
asked for the module in `VALIDATION_TESTS`. It is listed beside `test_checkpoint_tool_contracts.py`.

## Verified, no change needed

- **#563's six Lightning sites** load through `load_lightning_checkpoint` with the detector allowlist. The helper
  refuses a caller's `weights_only`, and hands Lightning the absolute local path it audited.
- **#546's fiber loader** is weights-only with NumPy scalars, and #546's test checks that torch refuses a malicious
  bundle there.
- **Every other torch load in our code is `weights_only=True`**, apart from the ResEnc script's audited one: the
  PHerc. 343 checker, the glyph triage, and the production, training and promotion loaders through
  `load_checkpoint`.

## Observations for the owner (not changed)

- **`local_checkpoint_path` resolves `..` without the filesystem.** Through a symlinked directory, `link/../w.pt` is
  `./w.pt` to the gate, while the system would open the `w.pt` beside the link's target. The audit and the load agree,
  so nothing unaudited is loaded, but the file loaded may not be the one the caller meant. `os.path.realpath` would
  follow the link for both.
- **`scripts/detect_sheet_switches.py` reads its cache with `pickle.load`.** The cache is the script's own output
  from an earlier run, so it is outside the checkpoint gate. A cache from anywhere else would run whatever it names.

## Verification

- **The touched module.** `test_checkpoint_gate_519_followups.py` gives 113 passed, against 81 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,133 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 236 modules, gives round #232's 290 failing ids and one more.
  - The new one is `test_every_test_of_the_loops_code_is_in_the_standard_suite`, which asked for the touched
    module, as above. It is now listed, which makes the suite 237 modules, and that test passes.
  - The owner's 70 merges brought no new failing id to the suite.
- **The 322 test modules outside the suite**, eight more than round #232's, give the same 23 failing ids. They ran
  with the touched module: 3,802 passed and 4 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `81edfee`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The two core modules and `audit_pickle.py` are unchanged.** Their mutants were run in a worktree. The new tests
  write their checkpoints under `tmp_path`, and the stand-in scheduler module is removed from `sys.modules` after its
  test.
- **The mutants are a sample.** All 37 were run against the owner's tests, and the 15 survivors and the remade one
  against the new tests: 14 are killed, and the 2 equivalent ones are not.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #524, #527, #535, #541,
  #542, #543, #545, #547, #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597 and #599 to
  #630.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
