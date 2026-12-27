# Can validation labels resolve the effect of native ink scheduling?

Use the [registered ROI comparison](2026-12-26_ink_omitted_predictions.md).
Predictions and crossing counts are known. Freeze the protocol before
joining these regions to labels. Do not choose new regions or run models.

* Verify both checkpoints' group and direct TIFF digests, grid, layer
  window and the prior counts. Keep distinct positions with nonzero
  signal in any selected native plane. Analyze strides 64 and 128
  separately on their original regions.
* Apply the earlier native label contract on the pinned v2 masks.
  Require supervision and validation at that position and nonzero CT
  on every stored plane at both resolutions throughout its aligned
  4 × 4 native cell. Match the earlier positive control
  counts of known ink and bare coarse cells in each of the eight
  regions. Report each filter's coverage
  and the known ink and bare counts for all and changed signal positions.
* Primary prediction at stride 64: fewer than half of signal positions
  changed by either checkpoint have a usable label. Predict the sign
  of the direct minus group mean Brier score remains unresolved but the
  absolute difference is below 0.02 for every binary completion.
  Use TIFF bytes divided by 255 and average the two checkpoints' losses
  equally. One unknown position has one shared label across all maps.
* Repeat for classification error at byte threshold 128 and for the
  stride-128 regions. Also report individual checkpoint bounds and
  repeat with only supervision and validation as a sensitivity check.
  Verify endpoints against explicit extremizing label assignments.
  Identical maps must give zero change. Reverse the comparison to
  check the signs. Stop if the controls or input verification fail.

Report nulls and undefined scores for empty subsets. These ranges
describe missing labels on a selected pixel set. They do not estimate
whole-surface accuracy or sampling uncertainty. Keep results private.
