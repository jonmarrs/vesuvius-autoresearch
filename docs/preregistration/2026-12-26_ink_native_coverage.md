# Does a complete ink occupancy scan skip nonempty native patches?

Follow the [scan budget](2026-12-26_ink_scan_budget.md) on its same
three size-selected surfaces. Their schedules are known. Register this
check before inspecting native chunks for the comparison. Use the same
pinned readers, depth refusal control and complete level-3 scans.
Use Villa's 128 × 128 level-0 grid, no user mask and stride 64.

* Compare scheduled origins against dense origins on the same input.
  Check every omitted patch for any nonzero native voxel on planes
  24–40 inclusive, the centered 17 of 65. This is the raw input test
  before normalization. Predict at least one omitted nonempty patch
  on at least two surfaces. Keep an all-zero control and check eight
  scheduled origins per surface as positive controls.
* Count distinct native positions with such signal in omitted patches,
  then exclude those covered by any scheduled patch. Predict at least
  one remaining position overall. A position under both kinds of patch
  keeps some context. Verify against direct rectangle intersections.
* Repeat with planes 0–16, all 65 planes, and stride 128. Report each
  surface separately including zeros. No labels, model runs, runtime
  claims or inference about reading quality. Keep results private.

Use the first eight selected origins in SHA-256 order of the ASCII
string `index:y:x` on each grid, using the frozen census index.
Require identical published native chunk listings around retrieval,
verify sizes and record digests. Reuse identical Xet objects only
within the same array. Require all needed keys and matching metadata.
Cap unique downloads at 750 MiB. If over budget, restrict each grid
to its first 64 omitted origins in the same hash order and explicitly
report sample counts only. Stop on missing inputs or failed controls.
