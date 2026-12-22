# Pre-registration: at PHerc. 0358's letters, how much of the gap to the winners' map is our surface?

**Written 2026-12-22, before any render of the winners' surface X5c was made by us and before Reader V3 was run on
it.** The one test of the reader script was on a 24 × 320 × 400 array of random numbers. Finding 151. It follows
finding 150, on the owner's yes of 2026-12-22 to registering and running it.

## The question

Finding 150 ran Reader V3, the winners' reader, on our own PHerc. 0358 renders. Its map agrees with the winners' map
at r 0.7159 over 135,041 cells, against Studio's 0.5478. What holds it below full agreement was not measured. It can
be our surface, or it can be our render path and the way we call the reader.

This runs the same reader, with the same call, on the winners' own surface X5c rendered by our renderer. Render path
and call are then finding 150's, and only the surface differs:

- **If X5c's map agrees with theirs much better than 0.7159,** our surface accounts for the difference.
- **If it lands near 0.7159,** our surface is not what limits agreement at this place.

## What is known before the run

From the `before` step (`v3_on_winner_surface.py before`), which reads geometry and the winners' published maps
only, and no ink map of ours:

- **How X5c is rendered.** Its grid normals point against those of our windings, which were rendered flipped. So X5c
  is rendered without `--flip-normals`, and its layers then run as our band renders' do. All five windings that carry
  at least 1000 cells say so (median cosine −0.9635 to −0.9911).
- **Where our surface sits from X5c**, on the 135,035 cells where it can be measured (5th / 25th / 50th / 75th / 95th
  percentile):
  - along the render normal: −2.82 / −0.83 / 0.82 / 2.17 / 3.34 voxels;
  - along the surface, from the transfer's nearest-cell choice: 0.48 / 1.09 / 1.6 / 2.17 / 2.86 voxels;
  - angle between the two surfaces: 2.07 / 5.27 / 9.27 / 16.07 / 36.94 degrees.
- **What those offsets cost the winners' own maps**, as r against their four-pass mean on the same cells:

| their map | r |
|---|---|
| one pass at depth 0 | 0.9961 |
| one pass at depth −2 / +2 | 0.9825 / 0.9853 |
| one pass at depth −4 / +4 | 0.9134 / 0.9574 |
| one pass turned 90° | 0.9827 |
| their mean, read at the transfer's offsets along the surface | 0.9974 |
| their single passes, read at the transfer's offsets and at our surface's depth | 0.9751 |

Their depth counts into the papyrus. That is the direction of our render normal here: by their chart's handedness
(`tifxyz2chart.py`), and because both sides read in `reverse`.

So neither the transfer nor our surface's depth offset explains 0.7159. If our render path is sound, X5c's map should
agree with theirs at well above 0.9, and the verdict is close to foregone. The run is made because we have
never checked our render path and reader call against theirs, and because its descriptions say where on our surface
the agreement is lost.

I have also seen what finding 150's registration lists, and finding 150's own images of the place.

## The run

**The render.** X5c (`PHerc0358_siteB_X5c.tifxyz`, a node every 4 voxels) is rendered by finding 126's image and
settings (sampler `75c79ac5f`, 1 voxel a pixel, 1 voxel a layer), from the same CT volume `20250821151737`
(`run_render_x5c.sh`). It has 24 layers, layers 21 to 44 of the 66-layer frame.

**Reader V3** is finding 150's checkpoint and call, unchanged (`run_reader_v3_x5c.sh`), at depths −4 to 3, both layer
orders: 16 maps. Depth d is centred d + 0.5 voxels along the render normal.

**The compared map** is finding 150's: the mean of depths −1 and 0, in the `reverse` order, with the same scaling. The
order is not chosen again: X5c's layers run as our renders' do, where finding 150 found `reverse`.

**The cells** are finding 150's 135,041, where our X5c render has CT in every layer and the offsets below exist.

**The offsets.** Our surface's value at a zone node comes from the nearest cell of our render, up to 4 voxels away.
X5c's map has no such error, and would gain from that alone. So it is read at the same offset along the surface as
the transfer made at each cell. Both maps then carry the same sideways error, and what differs is the surface. The
agreement without the offsets is described.

**The pixel rule.** The renderer samples pixel p at grid coordinate (p + 0.5) / (pixels per node), read from its source
(`QuadSurface::gen` on a centred canvas). The winners' chart has node i at pixel 4i. Positions here follow both.
Findings 110 to 150 placed our cells half a pixel less along each axis. That choice of cells is kept, and only the
offset is computed exactly.

## The registered comparison

**The measure** is finding 118's r, as findings 149 and 150 computed it, against the winners' `cons_rv3tta`.

**The difference** is X5c's r minus our surface's r on the same cells, with a 95% interval from finding 120's
bootstrap over 64-cell blocks.

**Controls on X5c's map:** the largest |r| of four slides of 64 voxels; the winners' reversed-depth map; our other
layer order.

**Checks.** Any failure gives `DOES_NOT_RUN`:
- finding 148's reproduction check and X5c's chart check;
- finding 150's 135,041 cells and its r of 0.7159 are reproduced;
- at least 99% of those cells are kept;
- X5c was rendered as the `before` step says;
- our V3 map of X5c lies best on the winners' chart when moved by at most 1 pixel (moves of up to 4 pixels tried).

| verdict | rule |
|---|---|
| `X5C_NOT_CLEAR` | X5c's r is below 2 × the size of any control |
| `OUR_SURFACE_COSTS` | the difference is ≥ 0.10 and its interval lies above 0 |
| `OUR_SURFACE_IS_NOT_THE_LIMIT` | the difference is ≤ 0.05 |
| `BETWEEN` | otherwise |

**Described, not deciding:**
- X5c's r read directly, without the offsets, and over the whole zone;
- X5c's r at each depth, and the mean of all eight;
- X5c's maps read at our surface's depth as well as its offsets: what depth alone costs in our own render;
- our X5c map against their single pass at depth 0, beside that pass against their mean;
- both surfaces' r on and off the sign boxes, by sign row, by giving winding, by our distance from X5c along the
  normal, and by the angle between the two surfaces;
- the sign boxes' share of the brightest 5% of cells over their share of the cells, for each map and theirs;
- **images**, opened only after the record is written: our V3 map of X5c over the zone beside theirs, and the three
  maps on the cells. PHerc. 358's prize was awarded on 2026-12-17, so the place may be viewed.

## Predictions

1. **`OUR_SURFACE_COSTS`:** about 90%. `BETWEEN` about 4%, `OUR_SURFACE_IS_NOT_THE_LIMIT` about 3%, and
   `X5C_NOT_CLEAR` or `DOES_NOT_RUN` about 3%.
2. **X5c's r at the offsets is 0.90 or more:** about 80%. Our call has no mirror averaging and no turned pass, and our
   render has no layer exactly on the surface.
3. **At our depth as well as our offsets, X5c's r falls by less than 0.05:** about 85%.
4. **Our surface's r falls as the angle to X5c grows** (0 to 5° against 20° and more): about 75%.

## What each outcome changes

- **`OUR_SURFACE_COSTS`:** at this place the surface is worth work before the reader or the render. The angle and
  distance tables say which part to try first. I would propose that as its own registration, with X5c as the
  reference. It would be a test on an awarded scroll, not a re-read of any eligible band.
- **`OUR_SURFACE_IS_NOT_THE_LIMIT`:** the remaining gap lies in our render path or our call of the reader. The next
  step is to compare them with the winners' published steps, and not to work on the surface for this place's sake.
- **`BETWEEN`:** both are reported with the interval, and nothing is proposed from this run alone.
- **`X5C_NOT_CLEAR` or `DOES_NOT_RUN`:** the failing check is reported. The run is repeated only if the check names a
  bug, and the fix and the rerun are recorded as deviations.
- **In every case** nothing is posted outside this repository, and the maps stay on this machine.

## What the result cannot do

- **It is agreement with the winners' map, not ink.** Their map is the same reader on the same surface, so X5c is
  favoured by construction. A high r on X5c shows that our render path reproduces theirs. It does not show that
  every difference on our surface is lost ink.
- **It covers only the cells our surface reaches.** These are 48% of the zone. The other 52%, where no read winding
  comes within 4 voxels, is a cost of our surface that this difference does not contain.
- **One place on one scroll**, in a crumpled core. On PHerc. 211, reading through our geometry cost nothing measurable
  (finding 121: 0.6286 against 0.6271).
- **X5c was corrected by its authors for this place.** It is not what an automatic fit could be expected to give.

## Costs

- **CT:** a few gigabytes streamed from the public open-data bucket.
- **GPU:** 8 V3 runs at 3884 × 5416, about 15 to 25 minutes beside the loop, which slows meanwhile.
- **CPU:** the render and the comparison, about 20 minutes.

## Inputs

`FL_ROOT` is the first-letters run directory (`eligible_band/env.sh`); `W=$FL_ROOT/pherc0358_band/work`.

| input | where | SHA-256 |
|---|---|---|
| X5c | `$FL_ROOT/pherc0358_winner_f148/inputs/PHerc0358_siteB_X5c.tifxyz` | x `ab093d4b3418ec9d…`, y `12fd13d773e382d7…`, z `b718c6adeb239b39…` (finding 148's manifest) |
| Reader V3 | `$FL_ROOT/pherc0211_control/inputs/reader_v3/reader-v3.pth` | `ea405417450abd8ace1b8ff79ebce3adb646c5e48ab95da46844d77efe984d8a` |
| the winners' maps | `$FL_ROOT/pherc0358_winner_f149/inputs/…_uint8.npz` | `e12443c97e49e858c4ee4c4ca44fd77526686848a091e11f078bb5953e777ae5` |
| V3's maps of our surface (set) | `$FL_ROOT/pherc0358_winner_f150/v3` | `5f00d61c1b0b950b806f65c9a41505bcfc56368bb7821af6505cb46c12b284b3` (finding 150's) |
| their sign boxes | `$FL_ROOT/pherc0358_winner_f148/inputs/PHerc0358_siteB_X5_signdef.json` | `22bd91deb75767dc13d7cf6e0e06d79d1a7cb4cd98bf537585c1785fb2ae5cb2` |
| our renders and Studio's maps | `$W` | finding 149's sets |

| script | SHA-256 |
|---|---|
| `repro/first_letters/pherc0358_winner/v3_on_winner_surface.py` | `ca4d2bfb9970b11f2e941417f1d2ba487cd6b21063b6243587e8f5d359f9b7f8` |
| `repro/first_letters/pherc0358_winner/run_v3_on_winner_surface.sh` | `7c97a56f7738b66d6eda45eb208357d9b1f0fde7c43437fb3155ef3b10d9f979` |
| `repro/first_letters/pherc0358_winner/run_render_x5c.sh` | `6b40dbbf56dbe23772411da75e705a1521ecb0cc4528840ff55196ebf605dc1a` |
| `repro/first_letters/pherc0358_winner/run_reader_v3_x5c.sh` | `7296f91706cf4c154cb44fbc4cfaa6428026c1a00d69fa7a8dbff11d70434526` |
| `repro/first_letters/pherc0358_winner/v3_vs_winners.py` | `24c6a7c7480cafd60a91394bc6229e51f2d8319960553416920c004a9a42d301` |
| `repro/first_letters/pherc0358_winner/posthoc_example.py` | `15e8fd73c7beefbe9b24074eadf37019fd28e34336411c7c828e1a8766662d4e` |
| `repro/first_letters/pherc0358_winner/studio_vs_winners.py` | `f0604afe76efe3ae36f6eded2fd1f92478bde576b490f222333348f152d6568e` |
| `repro/first_letters/pherc0358_winner/winner_coverage.py` | `4dcbbe5832ae0f78811505f129c2ea1ded7da44d88b95bfe52825c130d8057be` |
| `repro/first_letters/pherc0358_winner/posthoc_rows.py` | `96e88788db92a3fdd952f6baf55186209176fc3c0adf1eceb9b040b1d25c3f94` |
| `repro/first_letters/eligible_band/env.sh` | `03cbe208b898919aa54d3bf53b2a8467eb732e02653b4b4106be8f6a2cd1d536` |
| `repro/first_letters/pherc0211_control/compare_readers.py` | `921257a09acb1a2d5c27c899df4f3c7fa2ebe680ddc2db26fefc17cce1f5288b` |
| `repro/first_letters/pherc0211_control/studio_e2e.py` | `788c49ed84e23b43c0f649c9a230bf811cf8def123ecf54280769057cbea86e8` |
| `repro/first_letters/pherc0211_control/end_to_end.py` | `ea349afd6201f83f80468e8c251faf3512eeea8ce36815779969f9ee4b0e8c30` |
| `repro/first_letters/pherc0211_control/compare.py` | `784f3c0dbc50939297ae514b6d9859ca5a0e268e462ca38fb96ddff3d8cba7e8` |
| `repro/first_letters/pherc0211_control/band_triage.py` | `8f123c88c16006542c365a44159900249ef9cb9ae48f62f8fa7e99eed7c2e182` |
| `repro/first_letters/pherc343/mesh_step/transfer_maps.py` | `d2b6c2db1adc83059e6f6bd9167698c2f9afbbf5e05db7ca720e80064a36d229` |
| `repro/first_letters/pherc343/mesh_step/mesh_step_analysis.py` | `e3217e1df523a2f005e16c774a318b9639d1ce69a9bbae3f8998a5f7c5dccad1` |

Tests: `tests/test_first_letters_0358_v3_on_winner_surface.py`, 35 on finding 149's synthetic planes; 26 of 26 planted
errors caught.

## Commands

One detached unit, at nice 19, after this registration is committed and pushed:

```
repro/first_letters/pherc0358_winner/run_v3_on_winner_surface.sh
```

It writes `$FL_ROOT/pherc0358_winner_f151/`: `before.json`, `render/`, `ctcache/`, `v3/`, `logs/`,
`run/v3_on_winner_surface.json` and `run/images/`.

## Deviations

None yet.
