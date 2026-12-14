# Design and architecture review — the owner's #622, a reused production host batch

Date: 2026-12-14. Baseline: `83d5725` (main after round #315's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:12 UTC firing on 2026-12-14. The firings from 03:12 onward are left for later rounds.
Since round #315's baseline, main gained only round #315's own record.

It takes **#622** (2026-11-29), the next merge in order. Production prediction, `scripts/production_predict.py`,
reads each tile, prepares it on the CPU, and runs the model on batches of tiles. Before #622 it kept every prepared
tile of a batch in a list, stacked the list into a new batch tensor, and ran the model while the list still held the
tiles. #622 instead copies each tile into one host buffer as it is prepared. The buffer has room for the smaller of
the requested batch size and the tile count, and is allocated once, on the first tile:
- each tile goes into the slot after the last filled one, and the tile itself is dropped;
- a full buffer runs through the model, and the next batch overwrites it;
- a final partial batch runs only the filled rows;
- the buffer is released before blend normalization.

The logits' batch check now counts the tile origins waiting for the batch. #622 measured 128 MiB of host input
storage at model entry before and 64 MiB after, for sixteen 16-by-256-by-256 float32 tiles. It added a test with
complete and remainder batches, and with a batch size larger than the tile count.

Later merges kept the buffer:
- #669 weights a batch's probabilities in place;
- #791 and #792 budget the blend accumulators and the input batch before the CT is opened;
- #798 streams the tile origins instead of listing them.

The buffer and its slots are as #622 left them. None of this code is registered.

## What changed

Two tests (three cases) added to `tests/test_production_predict.py`. No other file changed, and no owner line
changed.

This round made 11 mutants of #622's part of today's code, the host buffer and the batch check. It ran them against
the four test modules that name the script: 205 passed and 1 skipped, with 3 ids deselected that fail on main in
this container for want of villa. Eight are killed:
- **a buffer sized to the batch size** when there are fewer tiles;
- **every tile in the first slot**;
- **the prepared tile kept** past its copy;
- **no final flush**, or **the final flush over the whole buffer**;
- **a new buffer for each batch**;
- **the buffer kept** past blend normalization;
- **the tile origins kept** after a flush.

Three survived:
- **Flushing at or above capacity** is equivalent. A flush clears the origins, so their count never passes the
  capacity.
- **Each tile in the slot before its own.** Every slot is still filled, so the batches run whole. But the rows no
  longer match the origins, and each tile's prediction lands at another tile's origin. The fixture's CT is uniform,
  and its model returns a constant, so every tile looks the same.
- **The batch check without the row count.** A model that returns too few or too many rows still fails, in the
  `zip` that pairs the rows with their origins. But it fails with Python's message, not as a malformed model.

The new tests:
- **`test_production_batches_place_each_tile_at_its_own_origin`** writes a CT whose values vary with position and
  uses a model whose logits follow its input. It runs production with batches of one tile and of four, and requires
  identical exports. With batches of one, a tile can only go in the one slot. It kills the slot mutant. Run alone,
  it also kills every tile in the first slot, no final flush, and the final flush over the whole buffer.
- **`test_production_refuses_logits_for_another_batch_size`** returns one row too few, or one too many, and requires
  the script's own shape error. It kills the batch-check mutant.

With them, ten of the 11 mutants are killed, and the survivor is the equivalent one.

## Verified, no change needed

- **A reused buffer is safe to overwrite.** On CUDA, `batch.to(device)` copies from pageable host memory before it
  returns. On the CPU the model reads the buffer itself, and the next tile is written only after the forward
  returns. Either way no forward can see a later batch's tiles.
- **Unfilled rows are never read.** The buffer comes from `new_empty`, but a full batch runs only once every slot is
  written, and a partial batch runs only the filled rows. #622's test checks the batch sizes the model sees.
- **The final partial batch is a view.** Slicing the buffer to the filled rows makes no copy, and the logits' batch
  check counts the same rows.
- **The buffer is released before normalization.** #622's test holds a weak reference to each batch's storage and
  asserts that all are gone when `normalize_blend` runs.

## Observations for the owner (not changed)

- **The fixtures cannot see where a tile goes.** Every production test with more than one tile uses a uniform CT and
  a model that returns a constant. The one test with a varied CT and a real model,
  `test_real_resenc_checkpoint_roundtrip`, covers a single tile. So a tile blended at another tile's origin leaves
  every export unchanged, as long as every pixel stays covered. This round's origin test compares batches of one and
  of four, so it sees a tile in the wrong slot. It would not see an origin error that both runs share. A varied CT
  over several tiles, with the expected export computed independently, would.

## Verification

- **The four modules** above give 208 passed and 1 skipped with the new cases (205 before), with the same 3
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,185 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 269 modules, includes the changed module. It gives the same 397 failing ids as on
  `83d5725`, with 8,275 passed against main's 8,272 (the three new cases). The first branch run had one more failure:
  `test_the_pattern_finds_every_lock_holder_and_its_training` did not find one of its own stand-in processes through
  `pgrep`. Neither that test nor the handoff script it checks is touched here. It passed on the one rerun of the suite,
  which gave the counts above, and three times alone. It also passed 100 trials of its own check run beside 8 and
  24 busy processes. The cause was not found.
- **The 317 test modules outside the suite** give the same 23 failing ids as on `83d5725`, with the same
  3,936 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `83d5725`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `83d5725`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #623 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009 and #1011 to #1019.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
