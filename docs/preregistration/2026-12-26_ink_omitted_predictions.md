# Do skipped native patches change the flat ink TIFF?

Use the [native coverage study](2026-12-26_ink_native_coverage.md)
to select every omitted 128 × 128 patch with centered signal as an
ROI. The selection is known and conditional on the inputs. The
private registration preceded model runs. This copy omits the
prior study's measured scope.

* Run the flat path at Villa 514d256b with the 56a19c62 loader and
  ink_9um step 75000 seeds 42 and 43. Confirm the affected group at
  level 2 refuses before any model call or TIFF. Compare group level
  0 using its complete level-3 scan against the same native array
  opened directly, with no user mask. Preserve parent dimensions,
  grid, centered layers 24–40, forward direction, batch one, CPU,
  Hann blending and no augmentation. Verify all native chunks under
  contributing dense patches, including neighbors beyond each ROI.
* At stride 64, pool distinct parent pixels in the union of those
  ROIs. Require repeated pixels to agree within each arm. Among
  positions with any nonzero raw value on the selected planes,
  predict at least 1% change by one or more uint8 steps for each
  seed and mean absolute change below one step for each. Report
  all positions separately, plus maximum change and crossings of
  128 in either direction. A zero denominator is undefined.
* Repeat at stride 128 on its own affected ROIs. Predict no group
  forwards there and some nonzero direct output on raw signal per
  seed. Record actual calls including repeats between ROIs.
* For each seed and stride rerun the lexicographically first affected
  ROI as a group with a synthetic all-occupied scan. Require the
  direct result and forward count exactly. Verify ROI sidecars and
  fresh output paths. Stop on failed controls or missing inputs.

Keep nulls and reversals. These are selected regions from a retry,
not a comparison of reading accuracy. Keep results private.
