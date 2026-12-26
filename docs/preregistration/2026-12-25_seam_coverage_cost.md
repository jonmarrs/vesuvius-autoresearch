# What did the extra time buy against hand traces?

December 25, 2026 Pacific · Villa #2711 · Secondary analysis of finding 140

The [cost per crossing](../../reports/afv_generator_seam_cost.md)
uses single-block predictions as references. A whole crossing need
not cover any more hand annotation. Published coverage summaries,
timings and individual example rows are already known. This calculation
uses the same frozen records as the [cost study](2026-12-25_seam_cost.md)
at `ca556464`. No new data or performance trials.

Compare the 0.8 line with untrimmed main on every cube. Keep Scroll 3
at 512³, Scrolls 1 and 5 at 512³ and Scrolls 1 and 5 at 256³ separate.
Exclude the default zone because only its inner cube has annotations.
Retain the earlier 1.0 gate as a control. Require matching v3 targets
and tolerances and count equal gate and line coverage values at the
recorded precision. Do not reuse line timings for the earlier gate.

At four voxels, then two, multiply each paired coverage change by
that cube's annotated length. Sum over cubes before dividing the extra
cached seconds by net gain in thousands of voxel lengths. Allow half
a last place either way for coverage (four decimals), length and each
time (one decimal). Clip coverage to [0, 1]. Keep the same length for
both arms. Round limits outward. Report gains, unresolved signs and
losses per cube. Leave cost undefined unless the pooled lower gain
is positive. Include ties and adverse results.

Expect a positive lower gain for Scroll 3 at both tolerances, given
the earlier median coverage changes. Make no prediction for the other
groups. Test unequal target lengths across cubes, a rounded tie and
a decrease. The estimate measures net coverage, with no assumption
about which individual locations changed or how long review takes.
