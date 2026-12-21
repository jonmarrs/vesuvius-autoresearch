# Pre-registration: did our read of PHerc. 0358's band reach the face where the winners found letters?

**Written 2026-12-20, before any distance between the winners' surface and any of our windings was computed.**
Finding 148. Begun on the owner's "Continue with the research and engineering work" of 2026-12-20, after villa #3041
(merged 2026-12-17) recorded the First Letters award for PHerc. 358 to the Greek Library Team. Geometry only: no CT,
ink map, render or image is read, ours or theirs; no GPU.

## The question

Our band read of PHerc. 0358 (finding 126: the PHerc. 343 recipe's spiral fit of z 8872 to 10372, snapped,
flattened, rendered 66 layers deep and read by Studio on layers 26 to 41) made the pages that wait for the owner's
look. The winners found letters on one face of one lamella in the crumpled core, around XYZ (2600, 4100, 9900), which
is inside our band's z range. **Did the face they read lie inside Studio's slab of one of our read windings, parallel
to it, over most of their 4 cm² letter zone?**

If it did, our pipeline put their letters in front of the reader. A second registration would then ask what Studio
drew there and where the look-first order ranked those windows: that calibrates the owner's look on the six bands
still eligible. If it did not, the pages could not have shown these letters whatever the reader. A look at the other
six bands then tests only where a spiral fit lies on the sheets, and a blank look there is weaker evidence of no
letters than it seems. That bears on the campaign decision due in February.

## Reachability, checked before this was written

- **The winners' surface is public and is the one awarded.** The post (scrollprize.substack.com, December 17) names
  "siteB X5c". Their repository is github.com/l-pommeret/PHerc0358-first-letters, MIT, read at commit
  `30375c2e46e6e355eb1838dfa915671218f57b49`. Submission 04 holds `PHerc0358_siteB_X5c.tifxyz`. Its x, y and z tifs
  match the repository's `SHA256SUMS`.
- **Same volume, same coordinates.** Their meta.json gives volume `20250821151737` (the volume finding 126 fitted)
  and "native XYZ voxels, level 0". Our tifxyz windings are in the same frame: w050's bbox z runs 8873 to 10377.
- **Their chart and their letter zone agree.** X5c's note says mesh node (i, j) = chart pixel (4i, 4j), on X5's
  chart, which X5c keeps. `PHerc0358_siteB_X5_signs_zone.json` gives the zone polygon (`zone.vertices_yx`, chart
  pixels; 3.9554 cm² nominal, 0.99469 on the mesh) and the 14 sign boxes. `PHerc0358_siteB_X5_signdef.json` gives
  the boxes as [y0, y1, x0, x1].
- **Formats.** Their nodes are 4 voxels apart (scale 0.25). Ours are 20 apart (scale 0.05) in both the read surfaces
  `work/final_fulldense/wNNN.tifxyz` (111, the flattened surfaces Studio's renders were made from) and the raw fit
  `work/fit_full/2026-11-20_PHerc0358_slice-8872-10372_0-patch/meshes/fitted/wNNN` (120 raw windings, w010 to w129,
  villa's `_spliced` twins skipped). Finding 110's distance projects along our normal, which takes out the sideways
  offset of a coarse grid.
- **The script runs.** `winner_coverage.py` was run only on the synthetic planes in its tests (13 pass; 7 of 7
  planted errors caught).

## What was seen before this was written

- **From the winners' files:**
  - the zone's eight corner points run from z 9351 to 10879, so part of the zone lies above our band's top,
    z 10372. Their share of the zone was not computed.
  - the zone's split by their description: 81.1% on the lower limb of the fold (W5), 18.9% on its flank, 0 on the
    hinge;
  - their meta.json audit: 562,147 valid nodes in X5c.
- **From our files:**
  - the bboxes of w050 (read and raw);
  - the count of read and raw windings;
  - finding 126's report;
  - the render's 66 layers, and Studio's layers 26 to 41 (`run_studio_band.sh`).
- **Finding 119's result on PHerc. 211's winning surface** (`PARTLY_ON_IT`). The fit lay on that sheet almost
  everywhere, but no single winding followed it: the chosen winding held 31.2% of the nodes within 2 voxels and
  50.3% within 5.

No distance between their surface and ours has been computed. No image of ours or theirs from PHerc. 0358 has been
opened in this work.

## Inputs

**The winners' files** are under `FL_ROOT/pherc0358_winner_f148/inputs/`, where
`FL_ROOT=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters`. They are fetched at the commit above, and
`manifest.json` lists each file's source and SHA-256:

| file | SHA-256 |
|---|---|
| `PHerc0358_siteB_X5c.tifxyz/x.tif` | `ab093d4b3418ec9da972555c9491677c8f6f64fe92f466285dbbc51749d24437` |
| `PHerc0358_siteB_X5c.tifxyz/y.tif` | `12fd13d773e382d722536b1282a0e83f4dcb213d5d7d131b5b27f8a7dade44a0` |
| `PHerc0358_siteB_X5c.tifxyz/z.tif` | `b718c6adeb239b397354c57b565a29aca67b3b567cf2a225987020d88dd7764c` |
| `PHerc0358_siteB_X5c.tifxyz/meta.json` | `594a2bf31984d43103f65ff90e47c7c80f548aaae2527de6e8e86c1c1bc8b04c` |
| `PHerc0358_siteB_X5_signs_zone.json` | `6881801cb38c6936…` (full value in `manifest.json`) |
| `PHerc0358_siteB_X5_signdef.json` | `22bd91deb75767dc…` (full value in `manifest.json`) |

**Ours** are under `FL_ROOT/pherc0358_band/work/`, unchanged since finding 126. Each set is hashed as the SHA-256
of the sorted `sha256sum` lines of its `.tif` files:

| set | hash |
|---|---|
| the read windings (`final_fulldense`, 111) | `4c1ca7736b11a8c81d8dc48ceffcd094219672319e5cdfa15652222c76663440` |
| the raw fit (`fit_full/…/fitted`, 120, `_spliced` skipped) | `94bcaa0cebb6e0d3c08090e543746caf35dcf2db9334026838ae9cb07b96bcc9` |

**Scripts:**

| script | SHA-256 |
|---|---|
| `repro/first_letters/pherc0358_winner/winner_coverage.py` | `4dcbbe5832ae0f78811505f129c2ea1ded7da44d88b95bfe52825c130d8057be` |
| `repro/first_letters/pherc343/mesh_step/mesh_step_analysis.py` (finding 110's, unchanged) | `e3217e1df523a2f005e16c774a318b9639d1ce69a9bbae3f8998a5f7c5dccad1` |

## Procedure

Run once, with the repository's venv, at nice 19 beside the loop:

```sh
W=$FL_ROOT/pherc0358_band/work; I=$FL_ROOT/pherc0358_winner_f148/inputs
python repro/first_letters/pherc0358_winner/winner_coverage.py run $FL_ROOT/pherc0358_winner_f148/winner_coverage.json \
  --winner $I/PHerc0358_siteB_X5c.tifxyz --zone $I/PHerc0358_siteB_X5_signs_zone.json \
  --signs $I/PHerc0358_siteB_X5_signdef.json --read $W/final_fulldense \
  --fit $W/fit_full/2026-11-20_PHerc0358_slice-8872-10372_0-patch/meshes/fitted
```

**Reproduction checks first.** If either fails, there is no verdict: the script stops and reports the difference.

- X5c's valid nodes must equal the 562,147 of the winners' own audit.
- The zone's nodes × 16 px² × (9.362 µm)² must lie within 2% of their nominal 3.9554 cm² × 0.99469 on the mesh.

## Measures

The reference is X5c's nodes inside the zone polygon. Every share is of **all** of them: a node above the band,
which no winding reaches, counts as not seen. Per reference node and per winding, the distance is finding 110's: to
the winding's nearest node, along the winding's normal there, uncovered beyond 30 voxels sideways.

- **Seen by a winding:** covered, within **8 voxels** along its normal, and normals within **30°** of parallel.
  Studio's layers 26 to 41 lie −7 to +8 voxels from the surface layer 33, so 8 unsigned is that slab plus one voxel
  on one side. A reference node at a hole's edge, with no normal of its own, is held to the distance alone.
- **On a winding's sheet:** within 2 voxels (finding 110's line), any angle.
- **Primary:** the **best single read winding's seen share**. One page shows one winding.
- **Described:**
  - the union of seen nodes over all read windings;
  - the share on any read winding's sheet;
  - the share of the zone inside the band's z range;
  - the top five read windings;
  - the same measures on the sign boxes;
  - the same measures on the raw fit;
  - the best and union seen shares of the zone moved −24, −16, +16 and +24 voxels along its own normals. These are
    faces outside the slab, a floor for coverage that is not specific to the face they read.

## Verdict (primary measure)

| verdict | best single read winding's seen share |
|---|---|
| `READ_REACHED_THE_LETTERS` | ≥ 0.50 |
| `READ_REACHED_PART` | ≥ 0.25 and < 0.50 |
| `READ_MISSED_THE_LETTERS` | < 0.25 |

The lines are finding 110's P1 share (0.50) and finding 119's `PARTLY` share (0.25).

## Predictions, fixed now

1. **`READ_MISSED_THE_LETTERS`.** Confidence low to moderate (about 55%). Two reasons. Part of the zone lies above
   the band's top (four of the eight corner points do). And the zone sits on a fold in the crumpled core, where a
   smooth spiral turn is unlikely to follow one lamella. On uncrumpled PHerc. 211, the best single winding held
   50.3% of the winning surface within 5 voxels.
2. **The union of read windings sees at least 0.10 more than the best single one.** The windings switch across the
   zone, as on PHerc. 211. Low confidence.
3. **The shifted copies' union is within 0.10 of the true zone's.** Coverage by a winding every few tens of voxels
   is not specific to their face. Low confidence.
4. **The raw fit's best single winding is within 0.05 of the read's.** Dropping 9 raw windings by excess (finding
   126) removed none that followed the zone. Moderate confidence.

## What each outcome changes

- **`READ_MISSED_THE_LETTERS`:** none of our pages could have shown these letters.
  - The report says so, together with where the zone lay relative to our windings (out of the band, or crossed
    by them).
  - The strategy's First Letters section records that a spiral-fit band read did not reach the one place letters
    were found on a scroll we had read.
  - Any route that follows one lamella through a fold, as the winners did, is a separate proposal for the owner,
    not started here.
- **`READ_REACHED_PART` or `READ_REACHED_THE_LETTERS`:** a second registration, written before any image is opened,
  asks two things. Does Studio's map on those windings correlate with the winners' published ink map there
  (finding 118's measure)? And did the look-first order place those windows in their band's first 10?
- **In every case:**
  - nothing is posted outside this repository;
  - the winners' files and our surfaces stay on this machine;
  - the report carries numbers only.

## Deviations

None yet.
