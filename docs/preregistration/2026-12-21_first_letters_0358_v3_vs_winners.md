# Pre-registration: at PHerc. 0358's letters, does Reader V3 on our own band render draw the winners' ink better than Studio, and does the place then stand out on the page?

**Written 2026-12-20 to 21, before Reader V3 was run on any render of PHerc. 0358.** No Reader V3 map of PHerc. 0358
made by us exists. The one test run of the scripts was on an 18 × 320 × 400 array of random numbers. Finding 150. It
follows finding 149, on the owner's "Continue with the research and engineering work" of 2026-12-20.

## The question

Finding 149 compared Studio's map of our PHerc. 0358 band read with the winners' map over their letter zone.
- **Registered result:** they agree, r 0.5478, against controls of 0.1244 (slid) and 0.0199 (their reversed-depth
  map). The best window holding the place ranks 19th of 886 in the look-first order.
- **Post hoc, after its record:** on the look page's own pixels the place looks like the texture around it.
  - **Bright pixels:** on w053's two windows the place's share of the brightest 5% of pixels matches its share of
    the surface (1.13 and 0.85 times). On w054's window it is 2.5 times.
  - **Letters:** no letter is resolved, though two of Studio's blobs sit on the first two strokes of the read line.

The winners' reader is Reader V3 (MIT), and their map of this place shows letters. Studio, the reader of our pages,
draws thick blobs there. On PHerc. 211, Studio on our own fit drew the winner's letters (finding 124), but there the
winner's reader was Studio. So the open question is whether the reader that drew these letters draws them on our
geometry and render:

1. **Ink.** Over finding 149's cells, does Reader V3's map of our render agree with the winners' map by at least 0.10
   more than Studio's does?
2. **The page.** In finding 149's three look-first windows that hold the place, does the place stand out in Reader
   V3's map, which on our page it does not in Studio's?

If both hold, Reader V3 maps would make the owner's look at the six eligible bands a better detector than Studio's.
PHerc. 358's First Letters prize was awarded on 2026-12-17 (villa #3041), so the place may be viewed.

## What is known before the run

- **Finding 149's numbers:** in its record, `reports/first_letters_0358_studio_vs_winners.json`.
  - **Cells:** 135,041 cells (48.0% of the zone) carried from nine windings, w051 to w059.
  - **Studio by winding:** w053 0.5459, w054 0.6078. On the sign boxes 0.669.
  - **Every map of theirs:** each map read in depth order agrees with ours at 0.50 to 0.56, each read in reversed
    order at −0.004 to 0.042.
- **Their face:** along our render normal it sits at −3.68 / −2.35 / −0.97 / 0.76 / 3.09 voxels (5th to 95th
  percentile).
- **What I have seen.** I opened these after finding 149's record, and only these:
  - Studio's map and the winners' map over the zone's box;
  - the look page's three windows that hold the place (w053 x0 1300 and 0, w054 x0 1300), with the winners' map
    painted on the same pixels.
- **Reader V3 here before:**
  - **On PHerc. 211's winner surface** (finding 120): r 0.6271 against the winner's Studio map, against 0.53 for
    the recipe ensemble (`V3_NO_CLOSER` by 0.003). Its map had a clean ground, a few letter shapes and no readable
    word.
  - **Through our PHerc. 211 geometry** (finding 121): 0.6286.
- **The test run** on random numbers (scratch, deleted) showed three things:
  - **The layer windows:** depth −1 reads layers 0 to 16 of an 18-layer render and depth 0 reads 1 to 17, each in
    both orders.
  - **The outputs:** uint8 maps at the render's size.
  - **The GPU:** about 1.4 GB beside the loop's 13 GB.

## The run

**Reader V3** is finding 120's: checkpoint `reader-v3.pth`, SHA-256
`ea405417450abd8ace1b8ff79ebce3adb646c5e48ab95da46844d77efe984d8a` (MIT, HF `domenicor046/reader-v3` revision
`aee1d64b`). It runs in villa `0fb38c45`'s inference, with finding 120's flags: `--overlap 0.5 --blend-mode hann
--batch-size 4 --direction both`, and a 17-layer window from frame layer `s = depth + 25`.

**Our renders** are finding 126's 18-layer band renders, the frame's layers 24 to 41, so V3's window fits at:
- **depth −1:** frame layers 24 to 40, centred 0.5 voxels inward of our surface;
- **depth 0:** frame layers 25 to 41, centred 0.5 voxels outward.

Both straddle the winners' face (median −0.97 voxels). Depth +1, which findings 120 and 121 used, needs layer 42,
which the render does not keep.

**The windings:** the nine that carry finding 149's cells, w051 to w059, at both depths and in both layer orders:
36 maps (`run_reader_v3_band.sh`).

**The reading order** is chosen from our own maps, before any is compared with the winners' (`v3_vs_winners.py
order`):
- **The cells:** the nine windings' lattice cells with render coverage that lie outside the zone's box widened by
  64 voxels.
- **The measure:** per winding, each order's map (the mean of its two depths) and Studio's map, both standardised
  and without background. Then Pearson r over all such cells pooled.
- **The rule:** the reading order is the one with the higher r. If the two are within 0.02, it is `reverse`, the
  convention of findings 120 and 121 for an outward-normal render (all nine windings were rendered flipped
  outward).
- **Too few cells:** if fewer than 1000 cells qualify, the run does not run.

**V3's map** in the reading order is the mean of its two depths: finding 120's scaling ((raw − 64) / 128, clipped to
0 to 1) and 4 × 4-pixel block means. It is carried to the zone by finding 149's transfer, unchanged
(`studio_vs_winners.place`), onto finding 149's cells.

## Question 1: Reader V3 against the winners' map, beside Studio

**The measure:** finding 118's r, as finding 149 computed it (`studio_e2e.score`), over the cells. These are finding
149's (carried, on their chart, both of their maps valid) where V3's two maps are finite.

**Controls on V3's map:**
- the largest |r| of four slides of 64 voxels;
- the winners' reversed-depth map `cons_rv3tta_FORWARD`;
- our other layer order (mean of its two depths).

**Studio's r** is recomputed on the same cells.

**Checks.** Any failure gives `DOES_NOT_RUN`:
- finding 148's reproduction check;
- X5c's chart check;
- the cells equal Studio's cells on the same run;
- Studio's recomputed r equals finding 149's 0.5478;
- all 36 maps exist at the render's size;
- the order step ran.

| verdict | rule |
|---|---|
| `V3_CLOSER` | V3's r ≥ Studio's r + 0.10, and ≥ 2 × each of the three controls |
| `V3_FARTHER` | V3's r ≤ Studio's r − 0.10 |
| `V3_LIKE_STUDIO` | otherwise, with V3's r ≥ 2 × each control |
| `V3_NOT_CLEAR` | otherwise |

**Described, not deciding:**
- finding 120's overlap for both readers;
- r with background;
- r at each depth alone;
- r by giving winding, by sign row, on and off the sign boxes, for both readers;
- V3's map against Studio's on the cells.

## Question 2: does the place stand out on the page?

**The windows** are finding 149's post hoc three: the look-first windows that hold the place (finding 138's 1000
cells) and rank in the first 5% of 886. They are ranks 19 (w053, x0 1300), 29 (w053, x0 0) and 32 (w054, x0 1300),
as `posthoc_example.py` drew them.

**The pixels.** In each window, V3's map is taken at full resolution: the mean of its two depths in the reading
order (raw / 255), turned into reading orientation as the look page's images are. Then:
- **The surface:** the look page's own image of the window above zero.
- **The place:** the pixels of finding 149's carried cells, as `posthoc_example.py` paints them.
- **The ratio:** the place's share of the surface's brightest 5% by value (ties included; the share selected is
  reported), over the place's share of the surface.
- **Studio's ratio** is computed the same way on the look image (finding 149's post hoc values: 1.13, 0.85, 2.50).

| verdict | rule |
|---|---|
| `V3_PLACE_STANDS_OUT` | V3's ratio ≥ 2.0 in at least two of the three windows |
| `V3_PLACE_DOES_NOT_STAND_OUT` | otherwise |
| `DOES_NOT_RUN` | not exactly these three windows |

Studio meets 2.0 in one of the three.

## Described: the glyph order and the images

- **Glyph scores.** The 306B team's glyph CNN (`glyph.py score`, finding 138's) scores every window of V3's maps of
  the nine windings: the reading order, the mean of the depths, as probabilities, at 9.362 µm.
  - **Reported:** the best rank of a place window among those windows, against the same among Studio's scores of
    the same windings' windows (`studio_fulldense/glyph.json`).
  - **Not comparable:** V3's scores and the other 102 windings' Studio scores, so there is no band rank.
- **Images.** V3's map of each of the three windows, plain and with the place outlined, is written beside finding
  149's. I look at them only after the record is written, and describe them:
  - whether any letter is recognisable;
  - whether the place differs from the rest of the window.
  The look is described, not scored. Nothing else of PHerc. 0358's V3 maps is opened.

## Predictions

1. **`V3_CLOSER`:** about 55%; `V3_LIKE_STUDIO` about 30%; `V3_FARTHER` or `V3_NOT_CLEAR` about 15%.
   - **For:** it is the winners' own reader on a face within a few voxels of theirs. On PHerc. 211 the same reader
     on our fit agreed with the winner's map at 0.82 (finding 124, Studio).
   - **Against:** their map is the mean of four passes, at depths 0 and ±2, and turned 90°, while ours is two
     depths. Our surface sits a median of about 2 voxels from theirs. And r is limited by 4-voxel cells.
2. **`V3_PLACE_STANDS_OUT`:** about 45%.
   - **For:** findings 120 and 121 saw V3 leave a clean ground.
   - **Against:** in w053's windows the place cells are sparse, and part of the place lies off their face.
3. **The reading order is `reverse`:** about 85%.
4. **Described:** V3's r on the sign boxes exceeds Studio's 0.669 there. About 60%.

## What each outcome changes

- **`V3_PLACE_STANDS_OUT` (with `V3_CLOSER` or `V3_LIKE_STUDIO`):** a hit made by V3 does not look like texture on
  our page, where Studio's does.
  - **The proposal:** I will propose to the owner, in a separate registration, a Reader V3 read of the six eligible
    bands, with look pages from V3's maps.
  - **The cost:** about 110 windings a band at about 3 to 4 minutes a map, so several GPU-hours a band beside the
    loop, which they slow. The owner decides the GPU time.
- **`V3_CLOSER` without standing out:** V3 draws the winners' ink better, but the page still hides the hit. No band
  is re-read. The weak step is the look itself, and I will say so.
- **`V3_LIKE_STUDIO` or `V3_FARTHER`, without standing out:** on our geometry, at this place, changing the reader does
  not help. The next registration renders the winners' own X5c surface from the same CT with our renderer and runs V3
  on it. That separates our render path from our geometry.
- **`DOES_NOT_RUN`:** the failing check is reported. The run is repeated only if the check names a bug, and the fix
  and the rerun are recorded as deviations.
- **In every case:**
  - nothing is posted outside this repository;
  - Reader V3's maps (MIT), Studio's (CC BY-NC 4.0) and the winners' (MIT) stay on this machine;
  - the report carries numbers.

## Costs

- **GPU:** 18 V3 runs (9 windings × 2 depths, both orders each), each about 2 to 4 minutes at 3240 × 9680 beside the
  loop. About an hour in all, with about 1.4 GB on the GPU.
- **CPU:** the order, the glyph scores and the comparison take about 10 minutes.
- **The loop:** it slows while V3 runs (memory note: 15 to 30% for side jobs).

## Inputs

`FL_ROOT=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters`; `W=$FL_ROOT/pherc0358_band/work`.

| input | where | SHA-256 |
|---|---|---|
| Reader V3 | `$FL_ROOT/pherc0211_control/inputs/reader_v3/reader-v3.pth` | `ea405417450abd8ace1b8ff79ebce3adb646c5e48ab95da46844d77efe984d8a` |
| glyph CNN weights | `$FL_ROOT/triage_inputs/gA.pt` | `36ae0d6d9fdaac9d8681af75ec9be17e9317f7f77aa9422ea8ff8d09dd6f19ad` |
| the winners' maps | `$FL_ROOT/pherc0358_winner_f149/inputs/…_uint8.npz` | `e12443c97e49e858c4ee4c4ca44fd77526686848a091e11f078bb5953e777ae5` |
| their sign boxes | `$FL_ROOT/pherc0358_winner_f148/inputs/PHerc0358_siteB_X5_signdef.json` | `22bd91deb75767dc13d7cf6e0e06d79d1a7cb4cd98bf537585c1785fb2ae5cb2` |
| Studio's glyph record | `$W/studio_fulldense/glyph.json` | `39eb4f86e67a7c883d888e847db166d4849885b61e18a5ca79f5c18d27dd5aae` |
| the look-first order | `$W/studio_fulldense/summary/look_first.json` | `9466e9699a176fe3…` (finding 149's) |
| renders w050 to w059 (set) | `$W/render_fulldense` | `6495618a8ccba6574ec7e31b65d5f467b804f8a53e4a15f45539afeac73fb848` (finding 149's) |
| Studio's maps (set) | `$W/studio_fulldense/maps` | `96850b6824cddf8be9a1e114ed2c7caba73914d155a822fb788356bb07c66220` (finding 149's) |

| script | SHA-256 |
|---|---|
| `repro/first_letters/pherc0358_winner/v3_vs_winners.py` | `24c6a7c7480cafd60a91394bc6229e51f2d8319960553416920c004a9a42d301` |
| `repro/first_letters/pherc0358_winner/run_reader_v3_band.sh` | `4490d171d513c243deecddb509b3995e69504c5f0d77010e21f66b0597fed32b` |
| `repro/first_letters/pherc0358_winner/run_v3_vs_winners.sh` | `4bd0804d4bb855a88011086f828ccba79b41e8221f4c25982c2e28df045c89df` |
| `repro/first_letters/pherc0358_winner/posthoc_example.py` | `15e8fd73c7beefbe9b24074eadf37019fd28e34336411c7c828e1a8766662d4e` |
| `repro/first_letters/pherc0358_winner/studio_vs_winners.py` | `f0604afe76efe3ae36f6eded2fd1f92478bde576b490f222333348f152d6568e` |
| `repro/first_letters/pherc0358_winner/winner_coverage.py` | `4dcbbe5832ae0f78811505f129c2ea1ded7da44d88b95bfe52825c130d8057be` |
| `repro/first_letters/pherc0358_winner/posthoc_rows.py` | `96e88788db92a3fdd952f6baf55186209176fc3c0adf1eceb9b040b1d25c3f94` |
| `repro/first_letters/triage/glyph.py` | `5fa37d7415672b8099b085dc27f78ebb23d8a14797a7418821083d01831fb633` |
| `repro/first_letters/pherc0211_control/compare_readers.py` | `921257a09acb1a2d5c27c899df4f3c7fa2ebe680ddc2db26fefc17cce1f5288b` |
| `repro/first_letters/pherc0211_control/studio_e2e.py` | `788c49ed84e23b43c0f649c9a230bf811cf8def123ecf54280769057cbea86e8` |
| `repro/first_letters/pherc0211_control/end_to_end.py` | `ea349afd6201f83f80468e8c251faf3512eeea8ce36815779969f9ee4b0e8c30` |
| `repro/first_letters/pherc0211_control/compare.py` | `784f3c0dbc50939297ae514b6d9859ca5a0e268e462ca38fb96ddff3d8cba7e8` |
| `repro/first_letters/pherc0211_control/band_triage.py` | `8f123c88c16006542c365a44159900249ef9cb9ae48f62f8fa7e99eed7c2e182` |
| `repro/first_letters/pherc343/mesh_step/transfer_maps.py` | `d2b6c2db1adc83059e6f6bd9167698c2f9afbbf5e05db7ca720e80064a36d229` |
| `repro/first_letters/pherc343/mesh_step/mesh_step_analysis.py` | `e3217e1df523a2f005e16c774a318b9639d1ce69a9bbae3f8998a5f7c5dccad1` |

Tests: `tests/test_first_letters_0358_v3_vs_winners.py`, 15 on finding 149's synthetic planes; 9 of 9 planted errors
caught.

## Commands

One detached unit, at nice 19, after this registration is committed and pushed:

```
repro/first_letters/pherc0358_winner/run_v3_vs_winners.sh
```

It writes `$FL_ROOT/pherc0358_winner_f150/`:
- `v3/`: the 36 maps and their logs;
- `order.json`;
- `v3_npy/`;
- `glyph_v3.json`;
- `run/v3_vs_winners.json` and `run/images/`.

## What the result cannot do

- **Legibility.** r and the ratio measure where ink is, not whether a letter can be read. The images are for the eye.
- **One place on one scroll.** And the reference is the winners' own V3 map, so V3 is favoured against Studio by
  being the same reader. That is the point of question 1, and the reason question 2 is asked.
- **The ratio uses a sample of the place:** the pixels of carried cells, which are sparse where our surface is
  stretched.

## Deviations

None yet.
