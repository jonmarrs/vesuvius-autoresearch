# Do the interiors of seam paths support their endpoint warnings?

December 26, 2026 Pacific. Secondary analysis of Villa #2711. The
[original sweep](../../reports/afv_generator_join_line_pairs.json)
and earlier bend sensitivity have known endpoint results. A nearest
trace at an end need not stay nearer in the interior.

1. Replay both Scroll 3 pairs at all original placements with bends
   of 1.6, 0.8 and 2.4 voxels. Keep the pinned stitcher, fits, cleanup,
   roles, directions, untrimmed control and both join cutoffs. Require
   agreement with all recorded endpoint codes and the original 1.6
   placement records before scoring. Stop on mismatch.
2. Use the existing interior neighbor test in both directions. Exclude
   ten voxels at each end. On the centered half-voxel grid require a
   consecutive run spanning at least ten voxels within two voxels of
   one reference and at least half a voxel nearer it than the other.
   Require two such runs on the same written path, one for each trace,
   in the order indicated by its ends. Permit gaps and report paths
   supporting both orders. Mark paths too short for two runs separately.
   Check against a direct distance calculation and run scan.
3. Count placements with any opposite-end warning and those with a
   warning supported in its own direction. Also count placements with
   an ordered pair of runs on a path with matching ends. Compare each
   trim with the untrimmed arm on the same placements. Keep every
   placement, including failures, and break down by pair and bend.
4. Across the two additional bend sizes predict that at least half
   the baseline warning placements have interior support, that the
   0.8 cutoff adds no supported warning placements and that the 1.0
   cutoff adds more than 0.8. Report the 1.6 control separately.
   Retain ties, failures and individual warning records privately.

These constructed placements reuse the same hand traces. They cannot
measure natural switching, prove a false join or validate a surface.
