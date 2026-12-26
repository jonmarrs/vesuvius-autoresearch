# Do shared changes separate labeled ink from bare papyrus?

December 26, 2026 Pacific. Secondary analysis for Villa #2933.
The [agreement results](2026-12-26_ink_agreement.md) and earlier
ranking results are known. Register this label comparison before
scoring. Use the same eight regions, two checkpoints, level-2 parent
maps and known cells on common support. Reproduce the previous scores
and checks first. Refusals have no score. No new inference.

For each pixel subtract the published intensity from the full rebuild
at each checkpoint. Keep the smaller absolute change with its sign
when both changes point the same way. Otherwise keep zero. Include
those zeros in the denominator for each class.

* Within each region subtract mean shared change on known bare cells
  from mean shared change on known ink cells. A positive result means
  the shared part increased ink contrast in grayscale levels.
* Keep the two class means, the same contrast change for each checkpoint,
  their average and the average minus the shared part. Report all
  regions and the median of each quantity across regions.
* Roll both checkpoints together by 64 pixels along Y and X separately
  while keeping labels and support fixed. Compare aligned shared
  contrast change to the mean of the two shifts within region.
* Repeat for the matched prefix rebuild minus published, then full
  minus prefix. Also subtract the prefix vs published shared contrast
  change from the primary within each region. This difference need
  not equal the direct full vs prefix score.

Count gains, ties and losses. Keep missing classes undefined and require
all eight regions for decisions. Preserve negative results and the earlier
ranking null. Contrast cannot establish legibility, calibration or
out-of-sample accuracy. Keep thresholds, measurements and filing
suggestions private for owner review.
