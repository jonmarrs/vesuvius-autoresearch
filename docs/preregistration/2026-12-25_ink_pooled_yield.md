# Do the pooled inspection choices recover more labeled ink?

December 25, 2026 Pacific · Villa #2933

Freeze [pooled tile choices](2026-12-25_ink_pooled_review.md) before
reading labels. A change of location alone cannot show better yield.
Use the same physical tiles on two aligned binary label grids. Preserve
the original denominator including areas without labels.

* On the coarse grid use fully supervised and validated 4 by 4 blocks
  with scan support. Count eight or more ink pixels as ink and zero
  as bare. Leave one through seven unscored.
* On the native grid count each supervised and validated pixel on the
  same scan support. No thresholding by block.

Check a synthetic move from eight marked pixels in one block to seven
in another. Predict a loss of one sixteenth on the native grid and an
unresolved destination on the coarse grid. Retain missing-label bounds,
partial supervision, validation exclusions and shared-visit controls.

For existing predictions compare the full rebuild against published and
matched prefix inputs. Keep native fallback, prefix versus published,
individual checkpoints, spatial shifts and refused reads separate.
Report both measures and nulls. This secondary analysis cannot establish
that a person reads more letters.
