# Design and architecture review — the owner's #519, the checkpoint pickle audit

Date: 2026-11-30. Baseline: `eb5e0d9` (main after the owner's #667).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 07:13 UTC firing on 2026-11-30. Since round #248's merge, the owner merged #667, which releases
decoded regions between benchmark reads. It is listed below for a later round.

It takes **#519's `audit_pickle.py`**, the last part of #519 not yet reviewed, as #563's follow-ups left it. The
audit reads a zip checkpoint's pickles without running them. It refuses the checkpoint unless a full `torch.load` of
it could only rebuild tensors, plain containers and the classes allowed. It has three parts:
- **The archive.** A file is a torch zip only when:
  - it starts with the zip local-file signature;
  - zipfile did not slide its central directory;
  - nothing comes before the first member or after the end record;
  - no two member names are equal but for case, in the central directory or in torch's own record list.

  The pickles audited are the `.pkl` records torch's reader returns, in any case.
- **The opcodes.** Every pickle in a record is walked with `pickletools`, nothing unpickled. Each name it imports is
  checked against the allowlist. Opcodes the pickler never writes, the copyreg extensions, a `STACK_GLOBAL` whose
  names cannot be traced, and a `BUILD` on a class are all refused.
- **The report.** A record that holds no pickle, or that breaks before its `STOP`, is refused, and so is a zip with
  no `.pkl` record.

The script is under `repro/first_letters/`, so this round adds tests only.

## What changed

### Rules the docstrings state are tested one at a time (`tests/test_first_letters_0211_gp_timesformer.py`)

This round made 24 mutants of the audit. The 184 tests of the two modules that test it killed 14. Seven new test
functions, 9 cases, kill 9 more. The last is equivalent, below.
- **The archive.**
  - A pickle placed in front of a zip is refused as not a zip checkpoint, with the offline-conversion message, as
    the module docstring says. Without the signature check, zipfile would find the archive behind it and the file
    would be refused only as shifted.
  - A local record the directory does not list, at offset 0 ahead of the listed members, is refused as shifted. All
    the offsets agree and nothing trails the archive, so only the first-member check catches it.
  - Member names equal but for case are refused by each layer alone: the central directory's check, and the check
    on the list torch's reader returns. Each layer masks the other's loss in a full audit.
- **The opcodes.**
  - A frame whose declared end is past its `STOP` is refused even when the bytes after the `STOP` are a harmless
    pickle. `pickle.load` would never run those bytes, so auditing them as a pickle would audit what does not run.
  - A string too long to keep still counts as a push. `builtins` two pushes before `dict`, with a skipped string
    between, is not read as `builtins.dict`. The `STACK_GLOBAL` is refused as untraceable.
- **The report.**
  - A record that imports and then breaks is refused as unreadable, and the import it made is still listed.
  - A zip whose `.pkl` record is empty, or that has no `.pkl` record, is refused with "no pickle".

No code changed. No defect was found.

### One mutant is equivalent

**Dropping the zip64 marker test** from the shifted-archive check changes nothing in practice. When the end record
holds `0xFFFFFFFF` as the central directory's offset, zipfile's real `start_dir` equals it only for a directory that
starts at exactly that byte, 4 GiB into the file. Otherwise the next comparison, which every other shifted archive
also fails, refuses the file.

## Verified, no change needed

- **The module docstring states what the audit does.** It describes the non-zip refusal, the case-insensitive `.pkl`
  suffix, the duplicate and shifted-archive refusals, and the wrapper's copy, checksum and audit before the load.
- **The audit loads its refusal sentence by file path.** It runs as `python -I` from the wrapper, and another
  `vesuvius_autoresearch` on the path cannot supply the message.
- **A torch state dict passes with nothing allowed**, and an optimizer's class passes only when allowed, as #519's
  own tests check.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_0211_gp_timesformer.py` gives 80 passed and 1 skipped, against 71 and 1
  before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #248's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,794 passed: round #248's 3,785 and the 9 new cases.
  - 3 xfailed, as in round #248.
- **The doc audit**, run alone, lists the same unresolved references as on `eb5e0d9`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`audit_pickle.py` is unchanged.** Its mutants were run in a worktree, against the 184 tests that pass here of
  `test_first_letters_0211_gp_timesformer.py` and `test_checkpoint_gate_519_followups.py`. One more is skipped.
- **One kill was checked by hand.** The harness reported "no tests ran" for the mutant that lets `DUP` through. Run
  directly, it fails `test_dup_is_refused_and_the_replay_keeps_its_identity[dup]`.
- **The mutants are a sample.** The 10 that survived were run again with the new tests: 9 are killed, and the
  equivalent one is not.
- **#519 is now reviewed in full**, and with it the list from round #182.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653, #655, #657, #660, #663 and #667.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
