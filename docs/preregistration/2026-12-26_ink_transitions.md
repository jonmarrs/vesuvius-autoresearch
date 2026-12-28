# Does the native retry rank ink higher across patch boundaries?

December 26, 2026 Pacific. Secondary comparison for Villa #2933.
Earlier whole-region ranking and [jump measurements](2026-12-26_ink_seams.md)
are known. The same-label jump check excluded changes in label.
Here the endpoints must have opposite labels.

Replay the earlier input, output, loader and refusal checks on the
same eight 512-square regions and both checkpoints. Use saved native
maps only. Compare 50% overlap with Hann blending against disjoint
128-pixel patches with constant blending. Score no refusal.

* Use the original known 4×4 cells on common support. Require full
  supervision and validation, with at least eight ink pixels for ink
  and zero for bare papyrus. Exclude intermediate counts.
* At each internal disjoint boundary r (32, 64 and 96 in cell units)
  pair rows r−d and r+d−1 at the same column. Repeat for columns.
  Use d=2 (12 native pixels between centers), with d=1 and 4 as
  sensitivities. Only the endpoints determine eligibility.
* Compare the sums of the 16 prediction bytes per cell. Count a win
  when ink scores higher, half credit for ties and zero for losses.
  Pool axes by pair count. Also show each axis separately.
* Take default minus disjoint on identical pairs. Average the two
  checkpoint differences within each region, then report the median
  across regions and counts of improvements, ties and declines.
  Also report checkpoint medians and support. Leave empty scores
  undefined and label available-case summaries. Require all eight
  regions for a group decision.
* Repeat at patch centers (16, 48, 80 and 112 cells). For spatial
  controls roll both prediction maps by 256 pixels vertically and
  separately horizontally, wrapping predictions only. Keep labels
  fixed. Compare the aligned default score with its mean over both
  shifts, and the paired gain at boundaries with that at centers.

Keep predictions, results including nulls and filing guidance private
for owner review. This measures local ordering on selected pairs.
It cannot isolate stride from blending or establish reading accuracy.
