# Does the starting end of an unlinked fiber change the evidence?

December 28, 2026 Pacific (December 29 UTC), base 4ff0a162.
Secondary analysis for Villa #2711. The [spacing check](2026-12-29_strip_spacing.md)
fixed the retained span. Greedy thinning starts at the first source
vertex and can omit the other end. Reordering whole fibers does not
test the effect of reversing the vertices inside each fiber.

1. Reproduce the [chord record](2026-12-29_strip_chords.md) byte for
   byte, including the earlier point, AFV and generator controls.
   Keep the same origins, families, full annotation cube, 49 original
   strips in each schedule and local unlinked fitter views. No new
   inference, fitting, threshold selection or direction optimization.
2. Reverse every dense line before either spacing pass, leaving its
   family and coordinates intact. Pair by original source line within
   each box and trim arm. Map selected indices back to source order.
   Check both directions against the pinned fitter and both index
   passes. Keep missing strips separate. Record changed index sets,
   shared vertices, endpoint and count changes. Require identity at
   zero spacing on both passes. Stop on any control mismatch.
3. Compare support from a single hand trace at all retained points
   and along all straight chords. Use the previous inclusive radii,
   bisection limit and independent bounds. As a control also reverse
   the order after thinning alone. Require identical support decisions
   for that control. Report paired gains, losses, both, neither and
   unresolved cases. Do not credit missing strips or pool trace IDs.
4. At spacing 40 then 16 and radius four predict that reversing the
   untrimmed lines changes at least 40 retained index sets, changes
   continuous support on at least five paired strips, and leaves the
   full and untrimmed continuous support totals equal. Withhold any
   decision sensitive to missing or unresolved cases. Keep ties and
   failures. Report per box and pooled for no trim, full trim and
   trimming only boxes 0 and 2. Repeat descriptively at radius two,
   at spacing 0 then 16 and at 0 then 0.

Keep measurements private for owner review. This is a sensitivity
test on one cube. It cannot identify the correct orientation, show
that any production line was reversed or establish surface accuracy.
