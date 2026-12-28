# Does deferring seam trim save time on three cached jobs?

December 27, 2026 Pacific. Secondary pilot for Villa #2711. The
[duplicate scores](2026-12-26_fiber_share_time.md) and prior job
times are known. The [retention model](../../reports/afv_generator_seam_cost.md#how-many-fitted-cubes-need-to-stay-available)
does not time a schedule with scoring and cleanup. Measure one
small batch directly before considering larger jobs.

1. Reuse all three Scroll 3 boxes from the cached stitching pilot
   with its pinned CT, six fields, patched generator and reviewed
   stitcher. Check source, input and control hashes. Verify the
   original runner on each box before timing. Stop on disagreement.
2. Compare trimming every job immediately with fitting all three,
   scoring each cleaned untrimmed output, keeping two pending fits
   plus the active one, then trimming only the two highest duplicate
   shares. Break ties by lower box index. Keep the third output
   untrimmed. Use the same fitting, cleanup and trim functions.
   Each job must fit once. Do not change the trims or retry rules.
3. Outside the timer check ordered coordinates and families against
   the appropriate saved arm for every job. Check trim acceptance,
   round counts and failures on every attempted trim. Verify the
   ranking scores and report any skipped output that differs from
   trimming all jobs. Jobs are separate zones.
4. Use one CPU thread, preloaded arrays and monotonic wall time.
   Include fitting, stitching, cleanup, temporary storage, scoring
   and selection as applicable. Exclude imports, input loading,
   inference, export and verification. Warm both arms once. Run
   six measured pairs in lexicographic order of the permutations
   of box indices 0, 1, 2. Within each pair use the same order,
   alternating which arm runs first, immediate first in pair one.
5. Predict a median paired deferred/immediate ratio at most 0.95
   and at least four faster pairs. Keep every trial, including
   warmups, ties and losses. Record scoring time and process peak
   memory. Keep measurements private for owner review.

This is a scheduling test on three smaller jobs. It cannot validate
the eight-cube memory budget, a connected zone or surface quality.
