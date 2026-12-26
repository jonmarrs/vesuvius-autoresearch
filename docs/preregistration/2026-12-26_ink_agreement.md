# Do two checkpoints change the same ink predictions in the same direction?

December 26, 2026 Pacific. Secondary comparison for Villa #2933.
Earlier ranking and review-area results are known. Register this
pixel comparison before computing checkpoint agreement.

Use the eight fixed regions, both checkpoints and the saved level-2
parent outputs. Replay the [earlier input, output and loader checks](2026-12-26_ink_transitions.md)
including geometry, layer order, paired input hashes, valid-map
parity and refusals. A refusal has no score. No new inference.

For each checkpoint subtract the published map from the full-depth
rebuild in signed byte levels. For each pixel where the two changes
have the same sign, credit the smaller absolute change. Give zero
credit elsewhere. Sum this shared change and divide by the mean of
the two absolute-change sums. Also report the shared change per
pixel and each checkpoint's mean absolute change. No change from
either checkpoint leaves the fraction undefined.

* Primary comparison uses the full 128×128 maps. Compute per-region
  scores, then medians across the eight regions.
* For a spatial control roll the second checkpoint's difference map
  by 64 pixels along each axis separately, wrapping at the edges.
  Subtract the mean of the two control fractions within each region.
  Count positive, tied and negative contrasts before taking the median.
* Repeat with the matched 17-plane prefix rebuild in place of the
  full rebuild, then with full versus prefix. Compare shared change
  per pixel between the primary and prefix-only pairs within regions.
* Repeat using just the original known cells on common support,
  keeping the mask fixed for shifts. Separately repeat the full-map
  comparison after subtracting each difference map's own spatial
  mean to remove uniform brightness changes.

Require all eight defined contrasts for group decisions. Keep empty
scores undefined, and retain ties, failures and the earlier label
nulls. Keep predictions, results and filing suggestions private for
owner review. Agreement alone cannot establish accuracy or legibility.
