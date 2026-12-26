# How much dense flat inference work would the depth check refuse?

Counting groups gives the same weight to small and large surfaces.
Before measuring, freeze the public Hugging Face scrollprize/datasets
bucket listing of `ink/<collection>/<surface>/*.zarr` groups. Read only
Zarr metadata. Require a complete listing and headers for levels 0–5.
Report exceptions and stop short of a census claim for incomplete
coverage or changed inputs on recheck.

* Compare Villa's `select_volume_level` on the same local group headers
  at `514d256b` (base) and `56a19c62` (closed #2933). Count base accepts
  refused specifically for depth. Check native acceptance and require
  matching shapes when both accept. Verify with the guard disabled.
* Primary case is a full level-2 pass per group, one direction, one
  checkpoint, square patches of 128 and stride 64. Predict that the
  share of dense patch origins refused exceeds the group share. For
  refused groups, predict that native retry takes more than 16 times
  the combined original patch count. Compare totals before division.
  An empty denominator leaves that comparison undefined.
* Repeat for levels 1–5 with the corresponding area factor `4**level`,
  and at stride 128. Verify counts against the pinned flat scheduler's
  per-axis positions. Keep ties, nulls and reversals. Record totals,
  source pins and filing language privately for owner review.

This budgets work before occupancy filtering. It cannot measure actual
usage, runtime, chunk completeness, or ink quality. No model runs.

Listing clarification before scoring: the wildcard also finds label,
mask and projection groups. Keep every `<surface>/<surface>.zarr` and
require a 3D stack. Check that all other group names identify auxiliary
products. Report unmatched folders separately. The first inventory
started requesting all headers before narrowing the download.

Reader follow-up after the initial null: Zarr 2.18.3 exposes a non-dict
Attributes object, which bypasses the guard. Retain those results. Repeat
unchanged with the dict attributes used by Villa's `vc_reader` `ZarrGroup`.
Check this against the native reader if available. Require agreement
between the dict case and an independent shape/scale check. Treat this
follow-up as diagnostic and keep it separate from the initial run.
