# Do the same ink cutoffs work in the same regions after rebuilding?

December 30, 2026 Pacific. Secondary CPU comparison for closed Villa
#2933 at ddc02757. The [separate input bounds](2026-12-30_ink_cap_violations.md)
are known. Even matching histograms can hide different successful
regions or incompatible cutoffs.

1. Reproduce the earlier matched, ceiling, strict and violation records.
   Use the same eight disjoint regions, known cells and saved predictions
   from checkpoints 42 and 43. Exclude refusals. Stop on missing classes
   or failed controls. No new inference or threshold selection.
2. First demonstrate the ambiguity on synthetic scores. On each pair
   of inputs apply identical inclusive byte cutoffs to both maps in the
   same checkpoint order. Count a region once if it exceeds the bare
   false positive cap on either input. Count a success only if that
   region meets both targets on both inputs. This does not require
   identical cell decisions.
3. Primary comparison uses aligned published P and full rebuild C,
   10% maximum false positives and 20% minimum ink recall. Predict
   fewer shared successes at the best fixed pair than the smaller of
   the two separate maxima, and fewer than for P with the matched
   prefix F. Compare F with C as well.
4. Record the full histogram, ceiling and tie count at each violation
   budget, and minimum cost for one shared success. Report how many
   cutoff pairs reach both separate maxima and how many also retain
   the smaller maximum on common regions. Verify independently with
   one-dimensional sweeps. Repeat for either checkpoint alone (one
   cutoff zero), both half-map shifts, and 5% and 20% caps with recall
   twice the cap. Retain nulls, ties and reversals.

Keep measurements and suggested filing text private for owner review.
These retrospective bounds use the scored labels. Preserve the held-out
results. No inference about reading quality or incidence follows.
