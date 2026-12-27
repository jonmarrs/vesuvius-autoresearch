# Cost of measuring duplicate share before selecting fiber jobs

December 26, 2026 Pacific. The [fit retention replay](2026-12-26_seam_retained_fits.md)
omitted the cost of computing the scores that decide which jobs to trim.
Time the complete score from in-memory paths on the three smaller
Scroll 3 pilot boxes. These are reused inputs with known duplicate counts.

Compare the implementation at 9fc9dad2 with checking the first and last
sorted neighbor indices against the query fiber's sample interval.
Hold the half-voxel sampling, family partition, inclusive 1.5-voxel
radius and per-sample weighting fixed. Check the path and score files
against the original private join-cost registration before timing.
Require exact original and candidate agreement with every recorded full
share, path count and duplicate sample count. Independently check each
hit against the full neighbor lists. Check clipped shares against the
original with a half-open box from the coordinatewise lower quartile to
the upper quartile of all dense samples. Keep outside neighbors. Stop on
a mismatch. Keep all inputs and measurements private for owner review.

Primary comparison uses the three untrimmed maps in order. Repeat on
their trimmed counterparts as a control. For each arm warm up both
implementations once. Run twelve paired repetitions serially on one CPU
thread, alternating original first and candidate first. Each timed batch
scores all three boxes and sorts the three four-place shares descending,
breaking ties by box index. Include sampling, indexing and all queries.
Check the shares and ranking after each batch. Exclude loading, fitting,
validation and export. Use monotonic wall time. Keep every trial.

Predict a median paired candidate/original time ratio at most 0.75 and
identical rankings throughout. Report both median batch times, the
median paired ratio and how often each version wins or ties. Retain
slower trials and unmet predictions. This tests scoring only. It cannot
price the larger eight-job replay or change the historical trim timing,
switch counts or conclusions about surface quality.
