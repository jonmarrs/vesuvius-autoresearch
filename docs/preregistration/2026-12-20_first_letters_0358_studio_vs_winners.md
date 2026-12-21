# Pre-registration: where PHerc. 0358's letters were found, did Studio's map of our band read show the winners' ink, and where did the look-first order rank the place?

**Written 2026-12-20, before any value of Studio's PHerc. 0358 maps was compared with any value of the winners' ink
maps, and before any glyph score or look-first rank of a window holding the place was read.** Finding 149. It is the
registered consequence of finding 148's `READ_REACHED_PART`, on the owner's "Continue with the research and
engineering work" of 2026-12-20.

## The question

Finding 148 found that our band read of PHerc. 0358 (finding 126) reached part of the face on which the Greek Library
Team found the awarded letters. Its best read winding, w053, held 41.7% of their 4 cm² letter zone inside Studio's
slab, parallel to it, and 57.7% of the line they read (row 2). Finding 148 measured geometry only. Its registration
named the next step: "a second registration, written before any image is opened, asks two things. Does Studio's map
on those windings correlate with the winners' published ink map there (finding 118's measure)? And did the
look-first order place those windows in their band's first 10?"

1. **Ink.** Over the zone cells our read windings carry, does Studio's map put ink where the winners' Reader V3 map
   does?
2. **Look-first.** Among the band's scored windows, in the glyph order that the look-first page shows first, where is
   the best window holding the place?

Together they calibrate the owner's look at the six bands still eligible:

- whether a band read like ours shows letters where letters are known;
- whether the look-first order puts them in front of the owner.

PHerc. 358's First Letters prize was awarded on 2026-12-17 (villa #3041), so the place may be viewed.

## Reachability, checked before this was written

- **The winners' maps.** Their submission 04 (`extra/regen/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz`,
  at commit `30375c2e46e6e355eb1838dfa915671218f57b49`, MIT) holds the ink maps of the whole X5c chart:
  - **Provenance:** its SHA-256, `e12443c97e49e858c4ee4c4ca44fd77526686848a091e11f078bb5953e777ae5`, is the one in
    their `extra/provenance.json`.
  - **Layout:** every array is 3881 × 5413 pixels, which is X5c's 971 × 1354 nodes at 4 pixels a node,
    (971 − 1) × 4 + 1 by (1354 − 1) × 4 + 1. That fits node (i, j) = chart pixel (4i, 4j), finding 148's reading of
    their note. 1 px = 1 voxel.
  - **Their README:** `cons_rv3tta` is "the map of these images (Reader V3, mean of four passes)": depth 0, −2 and
    +2 voxels, and the input turned by 90°. `cons_rv3tta_FORWARD` is "the same mean with the planes in reversed
    depth order (control)". `valid` is the surface. Values are uint8, 255 × the reader's output.
- **Our maps.** Studio's 111 maps of finding 126's band read (`studio_fulldense/maps/wNNN.npy`, written
  2026-11-21) are float32 at 20 render pixels a node: w053's is 3240 × 9680 for its 162 × 484 nodes.
- **The glyph order.** `studio_fulldense/glyph.json` (2026-11-24) holds 886 windows of the 111 windings. The
  look-first order (`summary/look_first.json`, written the same day by `look_first.py`) lists them in glyph order.
- **The transfer and the measures are reused, not rewritten:**
  - finding 110's lattice, transfer, background removal and slid control (`mesh_step_analysis.py`);
  - finding 124's scoring (`studio_e2e.score`);
  - finding 138's place windows, ranking and verdict (`band_triage.py`);
  - finding 148's zone and reproduction check (`winner_coverage.py`).
- **One change of means.** Finding 138 counted a lattice cell only where the render's 4× level had CT in every
  layer. The band renders no longer hold that level: only level 0 is on disk. The same test is made on level 0: a
  cell counts when every one of the 18 layers has a pixel above zero in its 4 × 4 block.
- **The script.** `studio_vs_winners.py` has run on its tests' synthetic planes. Its `reach` step has run on the
  real data (below). That step reads geometry, the renders'
  coverage and the winners' `valid` mask, and no ink value or glyph score.

**The geometry, from `reach`** (`FL_ROOT/pherc0358_winner_f149/reach.json`; 1 min 43 s, 1.0 GB):

- **Checks:** finding 148's reproduction passes (562,147 valid nodes; 281,373 zone nodes, 3.9458 cm² against
  3.9344). The chart passes: 3881 × 5413 as expected, and every zone node's pixel (4i, 4j) is on `valid`.
- **Coverage:** all 111 read windings have a map and a render. Ten have a lattice cell within 4 voxels of a zone node
  (w050 to w059).
- **Carried cells:** 135,252 zone cells (48.1% of the zone), with transfer distance median 2.43 and 95th percentile
  3.81 voxels. By winding: w053 59,467, w054 40,435, w055 19,512, w052 9,387, w056 4,908, w057 782, w051 583,
  w058 154, w059 24.
- **Place windows:** 16 hold the place (at least 1,000 carried cells), on w052 (5), w053 (5), w054 (2), w055 (2)
  and w056 (2). On w052 and w053 they sit at both ends of the winding's columns, so the zone straddles where those
  turns begin and end.
- **The glyph record:** all 886 of its windows have a glyph score.

**Two earlier `reach` runs were stopped by me and wrote nothing.**

- **The first** read each render one layer at a time. That decompresses every 18-layer chunk 18 times, and it had
  read 231 GB in 9 minutes. `coverage` now reads whole chunk rows.
- **The second** kept every winding that finding 138's box test passed: most of the band, for this curved zone. It
  reached its 16 GB memory cap. The test is now exact: a winding is kept when one of its lattice cells lies within 4
  voxels of a zone node. The transfer can take nothing from any other winding, so the cells it carries are
  unchanged.

The tests cover both changes. They now number 12, all passing, and 12 of 12 planted errors are caught.

## What was seen before this was written

- **All of finding 148's numbers** (its report and record), including its post-hoc rows. w053 holds 57.7% of row 2,
  51.7% of row 3 and 3.0% of row 4 within the slab. Where it holds them, their face sits a median 1.99 voxels from
  ours along our normal.
- **From the winners' repository:**
  - the READMEs of submission 04 and its `extra/` folder;
  - `LISEZ_MOI_maps_fable0358_x5b.txt`;
  - `provenance.json`;
  - the two image scripts `make_encre_seule.py` and `belle_image.py`;
  - the npz's array names, shapes and types, and its `valid` mask (through `reach`).

  Their two PNG images and every ink array were not opened.
- **From our files:**
  - the shapes of the w053 and w054 maps, surfaces and renders;
  - `orient.json`: w053 was rendered flipped, 89.5% of its normals pointing inward;
  - the glyph record's keys and window count, and the key layout of `look_first.json` and `summary.json`.
- **Earlier reports:** finding 126's report says its images were not looked at, as PHerc. 0358 was then eligible.
  The owner's look at its pages is still to come.
- **The look page.** From 2026-11-24 to 2026-12-20, the local look page listed each band's first ten look-first
  windows, PHerc. 0358's among them. I do not know which windings those ten are on, and I did not read them for this
  work. Earlier sessions may have shown them to me; I cannot rule that out.
- **No image of ours or theirs from PHerc. 0358 has been opened in this work.**

## Inputs

`FL_ROOT=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters`.

| input | where | SHA-256 |
|---|---|---|
| the winners' maps | `FL_ROOT/pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz` | `e12443c97e49e858c4ee4c4ca44fd77526686848a091e11f078bb5953e777ae5` |
| X5c, the zone, the sign boxes | `FL_ROOT/pherc0358_winner_f148/inputs/` (finding 148's `manifest.json`) | as registered there |
| the read windings (111) | `FL_ROOT/pherc0358_band/work/final_fulldense` | `4c1ca7736b11a8c81d8dc48ceffcd094219672319e5cdfa15652222c76663440` (finding 148's set hash) |
| Studio's maps (111) | `…/work/studio_fulldense/maps` | `96850b6824cddf8be9a1e114ed2c7caba73914d155a822fb788356bb07c66220` (set hash of the `.npy` files, as finding 148's) |
| the renders of the windings near the zone | `…/work/render_fulldense/wNNN_18.zarr` | `6495618a8ccba6574ec7e31b65d5f467b804f8a53e4a15f45539afeac73fb848` (set hash of every file of w050 to w059's renders, 20,295) |
| the glyph record | `…/work/studio_fulldense/glyph.json` | `39eb4f86e67a7c88…` (full value in the record) |
| the look-first order | `…/work/studio_fulldense/summary/look_first.json` | `9466e9699a176fe3…` |
| the orientation | `…/work/studio_fulldense/orient.json` | `623c51919897a4ac…` |

**Scripts.** Every module the script imports is pinned. Each is unchanged from main, except finding 148's two, which
come from PR #1133:

| script | SHA-256 |
|---|---|
| `repro/first_letters/pherc0358_winner/studio_vs_winners.py` | `f0604afe76efe3ae36f6eded2fd1f92478bde576b490f222333348f152d6568e` |
| `repro/first_letters/pherc0358_winner/winner_coverage.py` (finding 148) | `4dcbbe5832ae0f78811505f129c2ea1ded7da44d88b95bfe52825c130d8057be` |
| `repro/first_letters/pherc0358_winner/posthoc_rows.py` (finding 148) | `96e88788db92a3fdd952f6baf55186209176fc3c0adf1eceb9b040b1d25c3f94` |
| `repro/first_letters/pherc343/mesh_step/mesh_step_analysis.py` (finding 110) | `e3217e1df523a2f005e16c774a318b9639d1ce69a9bbae3f8998a5f7c5dccad1` |
| `repro/first_letters/pherc0211_control/band_triage.py` (finding 138) | `8f123c88c16006542c365a44159900249ef9cb9ae48f62f8fa7e99eed7c2e182` |
| `repro/first_letters/pherc0211_control/studio_e2e.py` (finding 124) | `788c49ed84e23b43c0f649c9a230bf811cf8def123ecf54280769057cbea86e8` |
| `repro/first_letters/pherc0211_control/compare_readers.py` (finding 120) | `921257a09acb1a2d5c27c899df4f3c7fa2ebe680ddc2db26fefc17cce1f5288b` |
| `repro/first_letters/pherc0211_control/compare.py` (finding 118) | `784f3c0dbc50939297ae514b6d9859ca5a0e268e462ca38fb96ddff3d8cba7e8` |
| `repro/first_letters/pherc0211_control/end_to_end.py` (finding 121) | `ea349afd6201f83f80468e8c251faf3512eeea8ce36815779969f9ee4b0e8c30` |
| `repro/first_letters/triage/glyph.py` (finding 138) | `5fa37d7415672b8099b085dc27f78ebb23d8a14797a7418821083d01831fb633` |

## Procedure

Run once, with the repository's venv, at nice 19 beside the loop. CPU only.

```sh
W=$FL_ROOT/pherc0358_band/work; I=$FL_ROOT/pherc0358_winner_f148/inputs; O=$FL_ROOT/pherc0358_winner_f149
python repro/first_letters/pherc0358_winner/studio_vs_winners.py run $O/studio_vs_winners.json \
  --winner $I/PHerc0358_siteB_X5c.tifxyz --zone $I/PHerc0358_siteB_X5_signs_zone.json \
  --signs $I/PHerc0358_siteB_X5_signdef.json --read $W/final_fulldense --renders $W/render_fulldense \
  --maps $W/studio_fulldense/maps --orient $W/studio_fulldense/orient.json \
  --theirs $O/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz \
  --glyph $W/studio_fulldense/glyph.json --look-first $W/studio_fulldense/summary/look_first.json \
  --image $O/studio_vs_winners.png
```

**Checks first.** If one fails, there is no verdict on question 1:

- finding 148's reproduction check;
- the chart is X5c's grid at 4 pixels a node, and at least 99% of the zone's nodes have their pixel (4i, 4j) on the
  `valid` surface.

## Question 1: Studio's map against the winners' map

- **Cells.**
  - Each node of X5c inside the winners' zone (finding 148's zone, 281,373 nodes, 4 voxels apart) is a cell.
  - Finding 110's transfer gives it the nearest 4 × 4-pixel lattice cell of the read windings near the zone, within
    4 voxels (finding 124's carry, finding 138's place).
  - A cell counts when our lattice cell's render has CT in every layer, and the node's 4 × 4 chart block lies
    wholly on the winners' `valid` surface.
- **Ours:** Studio's map from the band read, unchanged, as 4 × 4 block means, carried.
- **Theirs:** `cons_rv3tta` / 255, the mean over each node's 4 × 4 chart block (pixels 4i − 2 to 4i + 1, and
  across). The block is centred half a voxel off the node, the half voxel finding 110 allows.
- **r:** finding 118's. Pearson over the cells of the two maps, each with its broad background taken off: finding
  110's Gaussian-weighted local mean, sigma 16 cells (64 voxels). The cell is the same size as finding 118's, so are
  the sigma and the slide.
- **Controls:**
  - **Slid:** our carried map slid 16 cells (64 voxels) in each of four directions on X5c's grid; the largest
    absolute r (finding 110's).
  - **Reversed depth:** the winners' own control map, `cons_rv3tta_FORWARD`, taken the same way, against our
    carried map. It stands in for finding 124's Studio-on-reversed-planes control, which the band read did not make.
    If our agreement with their map came from texture both readers see on either side of the sheet, their reversed
    map would agree with ours about as well.

| outcome | verdict |
|---|---|
| a check fails, fewer than 1,000 cells (finding 121's minimum), or a number is missing | `DOES_NOT_RUN` |
| r at least 0.30, and at least twice the absolute value of each control | `STUDIO_AGREES` |
| r at least 0.15, and at least twice each control, below 0.30 | `STUDIO_PARTLY` |
| otherwise | `STUDIO_DISAGREES` |

**Why finding 118's lines (0.30 and 0.15).** As there, the reference is a different reader from ours. What it was
calibrated against, on PHerc. 211's winning surface:

- Reader V3 against the winner's Studio map, on the same render: r 0.6271 (finding 120);
- our whole pipeline with Studio against that map: 0.8247 (finding 124).

Finding 124's 0.70 and 0.40 were for Studio against itself.

**Described, not deciding:**

- **Agreement:**
  - finding 120's overlap and its slid control;
  - r with the background left in;
  - their map against their reversed control.
- **Where:**
  - r by giving winding;
  - by letter row (finding 148's rows of the sign boxes);
  - inside and outside the sign boxes;
  - against each of their other published maps (single passes, controls, three other readers).
- **Geometry:**
  - the transfer distances;
  - where their face sits along our render normal (the giving winding's grid normal, reversed where the render was
    flipped), and so on which of Studio's 16 planes it falls.
- **The image:** Studio's carried map above theirs, both without background, cropped to the zone's box, on this
  machine. I will look at it only after the record is written. The look is described, not scored. No other part of
  PHerc. 0358's maps is opened.

## Question 2: the look-first rank of the place

Finding 138's rule, by its own code:

- **Holding the place:** a window (`glyph.py`'s, 2,600 render pixels wide at a 1,300-pixel stride) of a winding near
  the zone holds the place when at least 1,000 of the carried zone cells fall in its columns.
- **The order:** every scored window of the band, in glyph order, which is the look-first order.
- **The measure:** the rank of the best window holding the place.

| outcome | verdict |
|---|---|
| no read window holds 1,000 of the place's cells | `BAND_READ_MISSES_THE_PLACE` |
| a step fails, or windows hold the place but none of them has a score | `DOES_NOT_RUN` |
| the best place window ranks among the band's first 10 | `TRIAGE_FINDS_THE_TEXT` |
| otherwise, within the first 5% of the band's windows (at least the first 10) | `TRIAGE_RANKS_THE_TEXT_HIGH` |
| otherwise | `TRIAGE_MISSES_THE_TEXT` |

Described, as finding 138:

- the row score's rank of the best place window;
- every place window with its scores and rank;
- the top twenty windows;
- each place winding's rank by its best window;
- whether the look-first file's order is the glyph order.

## Predictions, fixed now

1. **Question 1: `STUDIO_DISAGREES`**, low confidence (about 45%; `STUDIO_PARTLY` about 35%, `STUDIO_AGREES` about
   20%).
   - **For agreement:** w053 lies within about 2 voxels of their face over the line they read. Studio and Reader V3
     agreed at r 0.63 on PHerc. 211.
   - **Against:**
     - PHerc. 0358's ink is faint: the winners needed a hand-corrected surface and a four-pass mean to show it;
     - the 4-voxel cells and a carry of up to 4 voxels blur thin strokes;
     - Studio was not trained on PHerc. 0358;
     - most of the zone lies between letters.
2. **Question 2: `TRIAGE_MISSES_THE_TEXT`**, low confidence (about 50%; `TRIAGE_RANKS_THE_TEXT_HIGH` about 35%,
   `TRIAGE_FINDS_THE_TEXT` about 15%).
   - **The chance baseline:** if Studio's map shows no strokes there, the place ranks like any window. If its 16
     windows were independent random draws among 886, one would rank in the first 10 with probability 0.167 and in
     the first 45 with 0.569.
   - **Why lower than that:** the 16 overlap in five groups, so their scores move together, which lowers both
     chances.
3. **Described:** r on the sign boxes exceeds r outside them by at least 0.05, if question 1 is `STUDIO_PARTLY` or
   better. Low confidence.

## What each outcome changes

- **Studio agrees or partly, and the triage finds the text or ranks it high:** a band read like ours, with the
  look-first order, would have put PHerc. 0358's letters in front of the owner.
  - The owner's look at the six eligible bands becomes the campaign's next step, and I will say so.
  - The image of this place goes to the owner as the example of what to look for.
- **Studio agrees or partly, and the triage misses the text:** the reader drew the ink, and the order did not bring
  it forward. Any new triage is registered on this place and on PHerc. 211's (finding 138) before it orders a look.
- **`STUDIO_DISAGREES`:** at the one place letters are known on a scroll we read, Studio on our geometry did not draw
  the winners' ink. A blank look at the eligible bands then says little.
  - The next registration runs Reader V3 (MIT, the winners' reader, already run here in finding 120) on w053's
    render, compared the same way, to separate the reader from the geometry.
  - That needs the GPU for about the time of finding 120's run.
- **`BAND_READ_MISSES_THE_PLACE`:** this contradicts finding 148's geometry, so the transfer is checked first.
- **In every case:**
  - nothing is posted outside this repository;
  - Studio's outputs (CC BY-NC 4.0), the winners' maps and the image stay on this machine;
  - the report carries numbers.

## What the result cannot do

- **Legibility.** r measures where two maps put ink, not whether ours shows letters. The image is for the eye.
- **One place on one scroll.** And the reference is the winners' map, not the letters: a map can be wrong where the
  letters are faint.
- **The zone is mostly not letters.** r over the whole zone includes papyrus between and around the signs; the rows
  and the sign boxes are described for that reason.
- **4-voxel cells.** The comparison is coarser than the 1-voxel maps. Strokes thinner than a few cells weigh less
  than they would on the eye.

## Deviations

None yet.
