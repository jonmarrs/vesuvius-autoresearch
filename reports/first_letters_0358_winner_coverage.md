Our PHerc. 0358 band read reached part of the face where the winners found letters: winding w053 alone holds 41.7% of their letter zone inside Studio's slab, and 57.7% of the read line's sign area (2026-12-20)

Finding 148. On 2026-12-17 villa #3041 recorded the First Letters award for PHerc. 358 to the Greek Library Team.
Their repository (github.com/l-pommeret/PHerc0358-first-letters, MIT, read at `30375c2e`) publishes the awarded
surface X5c and its 4 cm² letter zone. The zone lies on the same volume as finding 126's band, inside its z range.
The question was whether a winding of that band read held the zone inside the slab Studio reads (8 voxels along our
normal), within 30° of parallel.

Registered before any distance was computed: `docs/preregistration/2026-12-20_first_letters_0358_winner_coverage.md`
(commit `3d2c2ee0`). Record: `reports/first_letters_0358_winner_coverage.json`. Scripts:
`repro/first_letters/pherc0358_winner/winner_coverage.py` (as registered) and `posthoc_rows.py` (after the verdict).
Geometry only: no CT, ink map, render or image was read, ours or theirs. The winners' files and our surfaces stay
on this machine; this report carries numbers.

**Verdict `READ_REACHED_PART`, not the `READ_MISSED_THE_LETTERS` I predicted.** The best single read winding,
w053, holds 0.4172 of the zone's nodes inside Studio's slab and parallel to it. That is above the 0.25 line and
below the 0.50 line. Both reproduction checks passed:
- X5c has 562,147 valid nodes, as in the winners' audit;
- the zone's nodes give 3.9458 cm², against their 3.9344 cm² on the mesh.

## The registered numbers

Every share is of all 281,373 zone nodes. A node above the band, which no winding reaches, counts as not seen.

| | value |
|---|---|
| zone nodes inside the band's z (8872 to 10372) | 0.859 (zone z 8923.2 to 10876.7) |
| **best single read winding: w053, seen share** | **0.4172** |
| w053: within 8 voxels at any angle; on its sheet (within 2) | 0.4408; 0.1325 |
| w053: median distance of covered nodes | 7.42 voxels |
| next read windings by seen share | w054 0.2905, w055 0.1473, w052 0.1149, w056 0.0398 |
| union of the 111 read windings: seen; on a sheet | 0.7505; 0.296 |
| sign boxes only (94,526 nodes): w053 seen; union seen | 0.4189; 0.7287 |
| raw fit (120 windings): best w053 seen; union seen | 0.3852; 0.6699 |

**The zone moved along its own normals**, as a floor for coverage that is not specific to the face they read:

| shift | best winding | best seen | union seen |
|---|---|---|---|
| −24 voxels | w051 | 0.275 | 0.6397 |
| −16 voxels | w052 | 0.3636 | 0.6809 |
| +16 voxels | w054 | 0.3214 | 0.679 |
| +24 voxels | w055 | 0.3333 | 0.7098 |

## Predictions

1. **`READ_MISSED_THE_LETTERS`: did not hold.** I gave two reasons, and both were weaker than I assumed:
   - the zone above the band is 0.141 of it, not the larger share I had guessed from the corner points;
   - w053 follows the lower limb of the fold over the first two letter rows (below).
2. **The union sees at least 0.10 more than the best single winding: held** (0.7505 against 0.4172). Four windings
   from w052 to w055 share the zone, as on PHerc. 211 (finding 119).
3. **The shifted copies' union is within 0.10 of the true zone's: did not hold as stated.** It held at −16, +16 and
   +24 voxels, and missed at −24 (0.6397, 0.1108 below). The union is mostly not specific to their face. The best
   single winding is more so: the true zone's 0.4172 is above every shifted copy's best (0.275 to 0.3636).
4. **The raw fit's best single winding is within 0.05 of the read's: held** (w053 in both, 0.3852 against 0.4172).
   Dropping 9 raw windings by excess removed none that followed the zone. The snap and flatten raised w053's share
   by 0.032.

## Post hoc, not registered

Computed after the verdict with `posthoc_rows.py`. It applies the same rule, checked node for node against the
registered run, to the sign boxes of each letter row (the winners' `signdef.json`).

| read winding | row 2 (the line read, ἡ̣ δ̣ικαία) | row 3 | row 4 | signed offset of seen nodes, 5th / 25th / 50th / 75th / 95th percentile |
|---|---|---|---|---|
| w053 | 0.5768 | 0.5169 | 0.0304 | −6.53 / −0.92 / 1.99 / 4.25 / 6.77 voxels |
| w054 | 0.4255 | 0.1585 | 0.0989 | −6.03 / −0.69 / 2.1 / 4.48 / 7.14 voxels |

- **The offset barely matters.** With w053's seen nodes kept to Studio's exact layer window, its share is 0.4029
  for −7 to +8 voxels and 0.4007 for −8 to +7, against 0.4172 unsigned.
- **Where the zone is seen, it is near the surface.** The median offset is about 2 voxels. The registered "seen"
  is therefore close to "rendered at the centre of the read slab", not only at its edge.

## What this means

On PHerc. 0358 our pipeline was not where the letters were not. The spiral fit, snap, flatten and render put one
winding parallel to the winners' face, inside Studio's slab:
- over 42% of their 4 cm² letter zone;
- over 58% of the sign area of the line they read;
- over 52% of the next line.

So the pages of finding 126 could have shown part of these letters. Whether they did depends on the reader, and
whether they would have been looked at depends on the look-first order. Finding 148 measures neither. This is the
second scroll where the geometry reached an awarded surface (finding 119 on PHerc. 211). It is consistent with the
standing conclusion that the reader, not the geometry, is the gap.

It does not show:
- that Studio drew ink on w053 where the winners' Reader V3 did;
- that a person would read letters on our page;
- that the other six bands' fits lie as well on their own written faces.

## Next

The registered consequence of `READ_REACHED_PART` is a second registration, written before any image is opened.
It asks two things:
- does Studio's map on w053 (and w054) correlate with the winners' published ink map over the zone, by finding
  118's measure?
- where did the look-first order of finding 138 rank the windows that hold the zone?

The second answer is the most direct calibration the owner's look can get: what our pages did with a place where
letters were later found.
