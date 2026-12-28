# Do the two selected tilts still win on a different draw?

December 25, 2026 Pacific · Villa #2711 · Secondary analysis

The [loss tolerance check](2026-12-25_cross_patch_margin.md) asks
whether the two fits could share a winner within an arithmetic limit.
It does not show whether a preference between the two tilts repeats
when we draw different points from the same two patches.

Keep all original finer draws and the exact slope grid. On each draw
select the original and edited winners separately by loss, absolute
slope and signed slope. Use five times winding plus twice strip loss.
Verify the saved winners, matched winding curves, sample counts and
distinct draw identifiers. Stop on a mismatch. Keep the original coarse
result, missing case and unchanged controls. Use no omitted vertices
to select or score a slope.

Freeze each selected pair and score it on every other draw, keeping
both directions. For each arm report the other tilt's loss minus its
own tilt's loss on that arm's evaluation curve. A positive difference
favors the arm's own choice. Report how often both strictly favor their
own choices, either choice wins on both curves, the preferences reverse,
or a tie occurs. Average each arm's signed differences over the other
draws for each selection, retaining losses. Report the same-draw scores
separately. Repeat with winding alone as a control.

Reproduce a synthetic case where both draws shift one step but neither
pair keeps both preferences on the other draw. Check ties and unchanged
inputs. Keep numerical predictions, saved curves and results private.
The ordered pairs reuse one route and are dependent. This checks sample
sensitivity only. It cannot validate the proposed contacts, measure
arithmetic error or establish a surface improvement.
