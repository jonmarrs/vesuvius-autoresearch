# Which part of a cross-patch loss improved on excluded draws?

December 26, 2026 Pacific. Secondary comparison for Villa #2711.
The [shared tilt comparison](2026-12-26_shared_tilt.md) used the same
fiber route when resampling two patches. Its total savings and geometry
results are known. Register the component analysis before scoring.

Replay the earlier comparisons and verify the frozen choices, sampled
draw identities, full fine grids and paired winding values. Keep the
coarse tie, missing patch and unchanged controls. Compare each arm's
entire strip loss curve across draws for exact equality. If curves
differ, retain those differences and do not describe the term as fixed.

For each excluded draw, keep the original, edited and common slopes
chosen on the other four draws by the combined objective. Do not
optimize again for either component. On each arm subtract its separate
choice's loss from the common choice's loss for each of the following.

* Relative winding on the sampled patches, multiplied by five.
* Strip radius on the route, multiplied by two.

Require their exact sum to reproduce each previous combined saving.
Sum arms within a draw. Report signed contributions, means, wins,
ties and losses for each component and the total. Count strict total
wins with nonpositive winding savings. Keep all draws and null results.

Repeat on the prior single-training-draw choices against each other
draw. Average over training choices within each excluded draw before
taking group means. Also replay both copied-arm controls and the
winding-only selection control. With identical choices both components
must contribute zero. No new sampling, inference or surface fit.

Keep predictions, results and filing suggestions private. A lower
winding loss on reused geometry cannot establish a better surface
or automatic acceptance of an edited link.
