# Can two checkpoints share a false positive budget after an ink rebuild?

December 28, 2026 Pacific (December 29 UTC), base 404be3d5. Secondary
study for Villa #2933. The [individual cutoff limits](2026-12-27_ink_cutoff_limits.md)
are known. Two maps can each find ink yet mark different cells.
Requiring both scores to pass separately calibrated cutoffs can leave
some of the allowed false positives unused on the calibration regions.

1. Reproduce the previous cutoff record, including the input, label,
   alignment, saved map and refusal checks. Stop on mismatch or a
   missing class. Retain all eight disjoint regions, known cells,
   checkpoints 42 and 43 in that order, published P, prefix F and
   full-depth rebuild C. Reuse parent outputs. Score no refusal.
2. Leave one region out. On the other seven pooled regions choose
   two inclusive byte cutoffs (0 through 256). A cell must pass both.
   Maximize known ink hits subject to calling at most 10% of known
   bare cells ink. Break ties by fewer false positives, then higher
   cutoff for 42, then higher for 43. Zero can admit every score at
   one checkpoint. Record such pairs and any that call nothing.
   Verify optima independently and check counts on the selected masks.
3. Compare with the intersection of the two earlier held-out masks
   calibrated separately at the same limit. Also report each alone.
   For each rule count held-out regions reaching at least 20% ink
   recall at at most 10% bare false positives. Report both rates and
   paired gains, losses and ties. The pooled training limit gives no
   guarantee for the omitted region.
4. Predict that joint calibration on C gains at least two passing
   regions net over the intersection, and that C passes in more
   regions than P and F under joint calibration. Compare all three
   input pairs. Repeat on the two half-map rolls against fixed labels,
   keeping aligned cutoffs. Predict more passes on aligned C than on
   either roll. Repeat descriptively at 5% and 20% false positive
   limits with recall targets twice the limit.

Keep failures, nulls and all results private for the owner. No new
inference or training. These reused regions on one volume cannot
establish production incidence or an operating threshold.
