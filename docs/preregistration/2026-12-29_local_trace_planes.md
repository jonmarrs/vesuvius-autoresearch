# Does one plane per box hide a local change near the seam?

December 29, 2026 Pacific, base b363f138. Secondary CPU check of Villa
#2711. The [box orientation results](2026-12-29_trace_plane.md) are
known. A box may span several sheets or a bend. Test the effect of
localizing the prediction and account for places without a unique fit.

1. Reproduce the private plane packet and earlier controls byte for
   byte. Keep the same three jobs, original AFV round trips, source
   order, families and default 40 then 16 spacing. Use the same nonzero
   hand edges with both endpoints in the box and the same seam subset
   with both x coordinates in [224, 288) in cube coordinates. Keep
   jobs 2 and 0 for selective trim. No new inference, timing or tuning.
2. At each reference midpoint fit the original length-weighted plane
   from predicted chords within 32 voxels, the overlap margin. Clip
   each within-strip chord to the ball before weighting. Use the
   midpoint only to locate the query. Do not fit to hand directions.
   Withhold normals without length or with eigenvalue gap at most 1e-8.
   Report edge counts and lengths resolved by both arms, one only or
   neither. Check clipping against a separate quadratic calculation,
   and local fits against weighted SVD. Require identical availability,
   clipped lengths within 1e-7 voxel and normal projectors within 1e-6.
   Stop on failure.
3. Score each arm's normal at each edge against its unit direction.
   Where either local normal is unresolved, use each arm's own box
   normal for that edge in both arms. This keeps all reference length
   and the same choice of scale across arms. Also score just the common
   local subset, comparing with the box normals on that same subset.
   Use length-weighted RMS within each job, then equal job weights.
   Leave empty subsets and affected means unscored. Keep skipped jobs
   at their untrimmed scores.
4. On the seam at radius 32 predict that both arms resolve at least
   half the length in every job and localization reduces untrimmed mean
   error by over 0.01 versus the box baseline. Predict that full trim
   lowers the mean with fallback by over 0.0001 versus untrimmed, and
   selective trim differs from full by over 0.0001 in absolute value.
   Report all jobs and changes. Repeat descriptively for the whole box
   and at radii 16 and 64 for both regions. Verify that using a radius
   containing all chords recovers the original box scores within 1e-8.

Keep measurements, nulls and proposed filing text private. The same
annotated cube supplies the queries and evaluation. Nearby chords may
come from different sheets. This cannot establish surface position,
identity, production accuracy or transfer to independent cubes.
