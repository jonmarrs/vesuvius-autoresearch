# Can both local fits choose the same tilt within the loss check?

December 25, 2026 Pacific · Villa #2711 · Secondary analysis

A grid step alone does not tell us how strongly the objective separates
two tilts. Keep the original cross-patch contact selections, tilt grids
and samples. Reproduce each saved winner by loss, absolute slope, then
signed slope. Keep the relative-only control and the combined loss of
five times relative winding plus twice strip radius. No new fits,
interpolation or grid tuning. Never choose a tilt from reference scores.

Use the original strict absolute check of 0.0002 per loss component.
At a given slope apply the same change in relative winding to both
arms. First allow only that change, then only strip changes, then both.
Allow changes to vary by slope. Keep losses nonnegative and identical
inputs coupled. Ask whether any one slope can win in both arms.
Report the smallest worst excess above the two respective minima and
the number of possible shared winners. Test exact boundaries with a
synthetic pair. Confirm feasible changes by scoring explicit witnesses.

Keep missing views and all unchanged cases. Report every finer draw,
including ties and failed predictions. Treat them as repeats from one
selected route. This sensitivity check uses a verification threshold.
It cannot establish actual calculation errors, automatic acceptance or
improvement on an independently traced surface.
