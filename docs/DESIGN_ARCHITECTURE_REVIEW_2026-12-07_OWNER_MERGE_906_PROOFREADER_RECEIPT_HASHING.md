# Design and architecture review — the owner's #906, checking proofreader receipt inputs before hashing

Date: 2026-12-07. Baseline: `ade1e66` (main after the owner's #911).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 03:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
04:12 to 10:12 are left for later rounds. Since round #294's baseline, main gained:
- **#906**, which this session reviewed and merged at the owner's request;
- **#907**, round #294's own record;
- **#908 to #911**, merged by the owner and listed below.

It takes **#906** out of order. The review of #906 offered two tests in a follow-up from this branch, and this round
carries them. The next merge in order, #602, is left for the next round.

#906 changed `prepare_record` in `src/vesuvius_autoresearch/core/proofreader_session.py`. Before it, each source was
inventoried and hashed in full before either array was opened. A launch that the label check would refuse had already
read both source trees. Now each source's bounded inventory is taken first, both arrays are checked against those
inventories, and only then is each source hashed from the same inventory. One final `_recheck_source_states` follows
both hashes, and then the pinned proofreader is checked. Before #906, `_fingerprint_source` rechecked each source
straight after hashing it. That recheck stays for `fingerprint_source` callers, but receipt creation now relies on the
final one alone. #908 and #909 later changed how the file list is built for hashing, and kept this order. None of this
code is registered.

## What changed

### A refused receipt, and a change after hashing, without Villa (`tests/test_proofreader_session.py`)

#906's own assertions are in `test_recorded_sparse_label_scan_uses_the_declared_fill` and
`test_preflight_only_validates_without_launch_or_receipt`. Both need the Villa proofreader. In this container, all 187
failing ids in the two proofreader modules fail on main for that reason, and they include both tests.

This round made 6 mutants of receipt creation. It ran them against the 183 passing tests of
`test_proofreader_session.py` and `test_proofreader_launcher.py`.

Four were killed:
- the final recheck dropped;
- the final recheck limited to the CT;
- the pinned proofreader check dropped;
- `_fingerprint_source`'s own recheck dropped.

Two survived, and neither is equivalent.
- **The hashing moved back before the array checks.** This is #906's change undone. A refused launch reads both
  source trees in full again.
- **The final recheck moved before the hashing.** A source changed after its hash is taken, and before the receipt is
  written, is no longer seen. The receipt would then describe a tree that is not on disk.

Two new tests kill both. Each calls `create_record` with `_receipt_inputs`, as the module's other receipt tests do,
so neither needs Villa.
- **`test_a_refused_receipt_hashes_no_source_file`** refuses a label of 300, or a patch size of 9 that does not fit
  the CT. It wraps `_hash_source_files`, and requires the refusal, no call, and no receipt.
- **`test_a_source_changed_after_it_is_hashed_leaves_no_receipt`** changes the CT, or the labels, just after that
  source's hash is taken. It requires "recorded CT changed during receipt creation", or the labels' message, that both
  sources were hashed, and no receipt.

The tests sit under a section comment, as the module's other review sections do. `ruff format` would change two
blocks of the owner's lines, at lines 1464 and 2800, on main too. Those are left as they are, and the new block is
format-clean.

No code changed. No defect was found.

## Verified, no change needed

- **One inventory guides all three steps.** The array checks take their entries from the inventory snapshots through
  `_selected_array_inventory`. The hashes walk the same snapshots, and the final recheck compares against them.
- **The receipt format is unchanged.** The hash loop moved into `_hash_source_files` without changing an entry, and
  `test_source_fingerprint_streams_files_and_keeps_the_receipt_format` still passes.
- **Bounds still come first.** `test_receipt_creation_opens_no_array_until_both_sources_are_within_their_limits`
  still passes, so an over-limit source is refused before either array is opened.

## Observations for the owner (not changed)

- **Villa-dependent tests carry #906's own assertions.** The two tests that #906 extended, and most of the two
  proofreader modules, fail without the Villa proofreader. Where `portable` runs without it, those assertions do not
  run. The two tests here keep #906's order checked there.

## Verification

- **The touched module.** The two proofreader modules give 187 passed, against 183 before, with the same 187
  villa-dependent failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `ade1e66`, with 7,228 tests passed
  against 7,224: the new cases.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `ade1e66`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `ade1e66`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Receipt creation is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #602 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901 and #908 to #911.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
