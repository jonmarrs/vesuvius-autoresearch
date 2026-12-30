# Do small displacements explain the held-out ink decisions?

December 30, 2026 Pacific. Secondary analysis of Villa #2933 at
a12237b4. We know the [circular displacement](2026-12-30_ink_shift_controls.md)
and [small offset AUC](2026-12-27_ink_registration.md) results.
A favorable wrapped shift can move distant calls across a boundary.
Test binary decisions at local offsets without wrap or recalibration.

1. Verify the displacement and registration packets (SHA-256
   `0f8d4be9bb85279843745f5079ecb29d5e9bf13afadfb2d09c6a8fb86fdf25cd`
   and `4507dc2ce7b125e7f3e85649accfdcc5ae776762aeefec8ae521adcefb90dd15`).
   Reproduce the displacement records and all registration class
   counts and pair credits. Stop on mismatch or missing class.
   Keep published P, matched prefix F and full rebuild C, checkpoints
   42 and 43, the eight regions and the original aligned held-out
   cutoffs of each arm. Exclude refusals. No inference runs.
2. As in the registration check, keep known labels with complete CT,
   supervision and validation support at every offset in the 5 by 5
   window. Sample decisions at label plus offset in level-2 cells
   (up to eight native pixels per axis). Use the same displacement in
   every region and arm. Compare original and restricted alignment
   separately. Count hits and bare errors gained, lost and retained
   relative to restricted alignment. Verify directly by indexing.
3. Primary analysis uses both scores and a 10% false positive cap in
   every calibration region. Predict C's pooled recall minus pooled
   false positive rate trails F at all 25 offsets. Predict no offset
   gives C two regions with at least 20% recall and at most 10% false
   positives. Predict at least 18 of 24 nonzero offsets give C a
   higher pooled margin than restricted alignment. Compare integer
   products and keep ties separate.
4. Report all offsets, regional passes, zero calls on known cells,
   margins and paired changes. Repeat for the single-map search,
   pooled and regional objectives, and 5% and 20% caps with recall
   floors twice the cap. Keep nulls and reversals private for owner
   review. These correlated controls on one volume cannot select a
   new alignment or isolate the effect of depth from calibration.
