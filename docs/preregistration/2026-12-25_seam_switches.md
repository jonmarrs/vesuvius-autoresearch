# Switching paths among written fibers in the Villa #2711 study

December 25, 2026 · Secondary check of published results for owner review

[Addendum 10](2026-11-27_afv_generator_seam_repair.md)
predicts exact agreement with the earlier gate on eight cubes and separately
compares total switching paths. At 44628b64 the exact comparison drops
the switch column. The report says switching counts agree between gate and
line. The untrimmed and line totals on Scroll 3 are already known to be
77 and 79, with fewer written paths after trimming.

## Checks fixed before recalculation

Use the [gate](../../reports/afv_generator_join_identity_gate.json) and
[line](../../reports/afv_generator_join_line.json) at 44628b64. Keep all
eight Scroll 3 cubes and all ten Scroll 1 and 5 cubes in their original
groups. Check the default zone separately. Require the same baseline
and integer counts from zero through the number of written paths. Use
the full zone denominator for its path count. Stop on inconsistent
inputs. No inference or new label selection.

1. Compare full gate and line rows, including switches. Expect all
   previously reported equalities to survive, given the published tables.
   In copies only, change just one switch count and check that the rows
   now differ. The descriptive check cannot change the ERL decision rule.
2. Divide total switching paths by total written paths in each group
   and arm. For each cube compare line with main using exact fractions.
   Report rises, ties and falls. Count how often a rise occurs even
   though the switch count did not rise. Expect at least one such cube
   on Scroll 3 because trimming can reduce the denominator. Retain zeros.
   If no paths were written, report the fraction as undefined.

This checks a descriptive warning per output. Different outputs can cover
different material. A rise cannot establish that a physical fiber switched
sheets, or that any specific path changed. Preserve the original counts,
cached time and adverse results.
