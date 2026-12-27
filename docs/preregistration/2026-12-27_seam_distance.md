# Can a distance check catch a switch between nearby traces?

December 27, 2026 Pacific. Secondary study for Villa #2711. The
[ordered runs](2026-12-26_seam_trace_order.md) are known. A path
could change traces while remaining close to one or the other
throughout. Does checking distance to either trace miss warnings
that checking against one fixed trace would catch?

1. Repeat the pinned replay for both pairs, both block roles and
   directions, all placements, the untrimmed arm and the 0.8 and
   1.0 cutoffs. Reproduce all endpoint codes, run flags and spans
   before scoring. Stop on mismatch. Preserve the same definition
   of a supported warning on the same path.
2. For each complete output path bound its greatest distance to
   the nearer of the two reference polylines. Also bound that
   distance to each fixed reference and take the better of those
   two maxima. Include turns and ends. Use samples at most half a
   voxel apart on all lines and account for gaps between samples.
   Check bounds against an independent distance calculation.
3. At two voxels report definitely within (upper bound at most
   two), definitely outside (lower bound above two) and unresolved.
   Count a missed switch only if a supported warning stays within
   two of the union but exceeds two for each fixed reference.
   Keep matching ends and unsupported warnings as separate controls.
   Repeat descriptively at four voxels.
4. Count placements with any such path. Pair each trim with the
   untrimmed output on that placement. Report gains, losses, ties,
   paths by category, pair and bend, including negative outcomes.
   On the 0.8 and 2.4 bends together predict at least half the
   untrimmed supported placements meet the missed-switch criterion,
   no new ones at cutoff 0.8 and at least one new one at 1.0.
   Report the original 1.6 bend separately.

Keep results private for owner review. These correlated constructions
on two pairs cannot establish physical fiber identity, switching
frequency on generated cubes or an improvement in surface fitting.
