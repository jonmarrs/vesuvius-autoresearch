# Pre-registration: do surfaces grown by villa's winding surface model read better at PHerc. 0358's letters?

**Written 2026-12-23, before the model was run anywhere near the letters.** Finding 154. It follows findings 151 to 153: at
this place our surface is what costs us, villa's older tracers jump sheets or stop short, and correcting one by eye did not
help.

## The question

On 2026-12-09 villa published a model that predicts papyrus sheets with their winding identity from the CT alone
(`scrollprize/winding_surface_model`), with a grower that extends one sheet from a point and refuses a step whose winding
does not match. **Does a surface it grows from our own starts, with no correction, give a better read of the winners' letter
zone than our nine windings?**

## Is this scroll a fair test of the model?

Its training list is not published, so this is a check and not a proof.

- **No public label lies on the winners' sheet here.** The model's data code describes a 28-scroll set of surface patches. The
  public ATLAS-15k has 28 scrolls and 86 patches on PHerc. 0358. None comes within 2 voxels of the winners' surface in their
  letter zone. The nearest is 9 voxels away, on a neighbouring sheet. 13% of the zone is within 192 voxels, a cube's width, of a patch.
- **The CT itself may have been seen.** villa's scripts also draw unlabelled cubes from this scroll, for self-training on an earlier
  model's own output. That gives the model no outside answer.
- **The dates.** The weights were uploaded on 2026-12-09. The winners' repository is dated 2026-12-14.

## What is known before the run

- **The mark to beat,** from finding 152: Z is Pearson r with the winners' map over all 280,942 cells of their zone, a cell not
  reached counting as blank. Our nine windings: 0.4639, reaching 48.07%. The winners' surface: 0.9502. Halfway: 0.707.
- **From finding 153:** a trace started at w053's column 97 lay on the winners' sheet where it lay beside the zone, and most of the
  zone lies past a torn fold on one side of it. I know this. It cannot move the starts, which finding 152 fixed before.
- **The pilot,** on the window `w029:1300`, far from the letters. Record:
  `reports/first_letters_0358_winding_surface_pilot.json`.
  - **It grows large surfaces.** At the settings below, one covers 5.31 million square voxels in 20 minutes, more than the
    zone's 4 cm². Finding 152's older tracers stopped at 1.79 million.
  - **It is mostly consistent with itself.** Of eight surfaces from separate seeds, three pairs share a sheet somewhere. Two of
    them agree within 2 voxels on 95% and 100% of what they share. The third agrees on 13% and lies over 10 voxels apart on 60%.
  - **One seed of the eight probably jumped sheets.** Three of the other surfaces follow the older tracers' surfaces there, within 2 voxels
    on 65% to 78% of what they share and beyond 10 on at most 4%. The one from the middle seed lies beyond 10 on over half of it. The
    large surface grew from that seed.
  - **Consistent is not correct.** Nothing in that window says which sheet is right.

## The run

- **Starts:** the 23 seeds that finding 152 chose by rule at the letters' place and never used: a node about every 40 in the three
  windows w053:1300, w053:0 and w054:1300 (ranks 19, 29 and 32 of our look-first order), where the published surface prediction
  is on. Those windows were picked because they hold the letters. An eligible scroll would not tell us that.
- **Order:** the best-ranked window first, then the seed nearest its middle. **A seed within 4 voxels of a surface already grown is
  left out:** its sheet is done. A start is a position only; the model finds the direction.
- **Settings:** villa's defaults at `ecd2c46e6`, except the size: at most 1,300 cubes, and at most 36 steps of 60 voxels each way.
- **No correction, no second try.** If the run is interrupted, the unfinished surface starts again and the finished ones stay.
- **Freeze:** the files' hashes are committed before any surface is compared with the winners'.
- **Scoring:** finding 152's scripts, unchanged, on every fourth node (their 20-voxel grid).

## The comparison

**The verdict** is on one surface, the one that reaches the most zone cells, by findings 152 and 153's table:

| verdict | rule |
|---|---|
| `TRACE_CLOSES_HALF_THE_GAP` | Z ≥ 0.707, and the 95% interval of its gain over our windings lies above 0 |
| `TRACE_HELPS` | the gain is ≥ 0.10, and its interval lies above 0 |
| `TRACE_DOES_NOT_HELP` | the gain is ≤ 0.05 |
| `BETWEEN` | otherwise |
| `TRACE_NOT_CLEAR` | Z is below 2 × the size of a control: the map slid 64 voxels, the winners' reversed-depth map, our other layer order |
| `TRACE_DOES_NOT_REACH` | no surface reaches 1,000 cells |
| `DOES_NOT_RUN` | a check fails |

**Described, not deciding:**
- **all surfaces together, nearest first.** Our nine windings are scored that way, so this is the like-for-like comparison. It uses
  the winners' surface to choose among sheets, as theirs does;
- each surface's reach, r where it reaches, and r on the cells it shares with our windings;
- **whether a surface keeps to one sheet:** of the zone's nodes beside it, the share it lies on;
- how many surfaces were grown and skipped, their areas and times, and what stopped them;
- images of the zone, opened only after the record is written.

## Predictions

1. **`TRACE_CLOSES_HALF_THE_GAP` about 10%, `TRACE_HELPS` about 15%, `BETWEEN` about 10%, `TRACE_DOES_NOT_HELP` about 50%,**
   `TRACE_NOT_CLEAR` about 5%, `TRACE_DOES_NOT_REACH` or `DOES_NOT_RUN` about 10%.
2. **The best surface reaches more of the zone than finding 153's corrected trace, 7.2%:** about 80%.
3. **Of the zone's nodes beside the best surface, it lies on at least half:** about 55%.
4. **All surfaces together have a higher Z than our nine windings:** about 40%.

## What each outcome changes

- **`TRACE_CLOSES_HALF_THE_GAP` or `TRACE_HELPS`:** the model replaces our band fit as the way to get a surface at a high-ranked
  window. The next step would be a second place with a known answer, PHerc. 211 or 343, before any eligible scroll.
- **`TRACE_DOES_NOT_HELP`, but on the winners' sheet where it lies beside the zone:** what limits it is reach, and the question is
  joining surfaces across the fold.
- **`TRACE_DOES_NOT_HELP` with jumps or on other sheets:** the model does not solve this place, and we stop here with it.
- **In every case** nothing is posted outside this repository, and the maps and surfaces stay on this machine.

## What the result cannot do

- **It is one place on one scroll.** villa's own criteria ask for several.
- **The start windows are known to hold letters.** This tests the surface, not the search.
- **Agreement is with the winners' map,** which is the same reader on their surface.
- **The model's repository states no licence.** It is used here for research, and only numbers leave this machine.

## Costs

About 20 minutes of GPU a surface, with the training loop paused, for at most 5 hours at a time. A
surface that reaches the zone then costs a render and four reader maps, 3 to 6 minutes.

## Inputs and scripts

- **The model:** `atlas_joint_192_v4_step9000.pt` of `scrollprize/winding_surface_model` at `dcd02fe3`, SHA-256
  `812916b7b79d3755b71c7185bc6e80f5b454dcc01baed17cad4da55a0db8afb9`.
- **Everything else** is finding 152's, by the paths in `run_atlas_traces.sh`. In `repro/first_letters/pherc0358_winner/`:

| script | SHA-256 |
|---|---|
| `atlas_seeds.py` | `82ee90f58cd0661d56c85bfd7c02d606e76121d62b91bc818dc9e759c81e3a11` |
| `atlas_grow.py` | `a15a7663f08da2a1a3217764a256e52f96548134d9a8668b2681d586a15e52ce` |
| `run_atlas_traces.sh` | `f831654b2a8183be4af45867b994b3472aff605f87400465fbb21145b08f983d` |
| `with_loop_paused.sh` | `c7af65e9474a09e4f9d4eb6dfed73098732969a2ced4f5652b6482fe85b09fb2` |
| `trace_pages.py` | `e77ad8dd7b008b0cc4718e4460b71a0345117c1ccfe1a45af9a68aa39bd370c7` |
| `trace_vs_winners.py` | `a77e104257976f40ea96502089a74989e9acc67571521c8fd806d276a642c9b5` |
| `run_render_page.sh` | `e37d316c8c5902f732a7667b42b67829cf58415107b5e783936fcdabcb1b9759` |
| `run_reader_v3_band.sh` | `4490d171d513c243deecddb509b3995e69504c5f0d77010e21f66b0597fed32b` |

- **The seeds:** finding 152's `place_seeds_preview.json`, SHA-256
  `8ac8799930ee6b7c9c91e933a01849f95bd38cef1d128807969af3ba681b41cf`.

Tests: `tests/test_first_letters_0358_atlas_grow.py` and `tests/test_first_letters_0358_atlas_pilot.py`. The scoring steps were run once on two
pilot surfaces, where the answer is `TRACE_DOES_NOT_REACH`.

## Commands

```
run_atlas_traces.sh grow
run_atlas_traces.sh freeze
run_atlas_traces.sh score
```

## Deviations

None in the growth: one session of 3 h 22 min, no surface interrupted, no setting changed.

## The freeze

Written after the surfaces were frozen and before any was compared with the winners'.

- **Nine surfaces were grown and 14 starts skipped,** each because it lay within 4 voxels of a surface already grown. Every surface
  reached the limit of 1,300 cubes, at 5.21 to 5.61 million square voxels: 49.1 million together, in 3.4 hours of growing.
- **The frozen files:** `reports/first_letters_0358_winding_surface_frozen.json` lists the SHA-256 of all 63. Its own is
  `d127a44d3e4bd8d5d182263c54e595d37241ff767a7b7f121430577affff5660`.
- **Not registered: the nine do not agree with each other.** By the pilot's measure, all 36 pairs lie beside each other somewhere.
  None keeps to one sheet throughout. 15 share a sheet in one part and lie on different sheets in another, so in each of those
  at least one of the two jumped. The other 21 share under a tenth of what lies alongside. This uses the frozen files only.
  Script `atlas_pairs.py`; record `reports/first_letters_0358_winding_surface_pairs.json`.
- **The record builder,** `atlas_record.py`, was written while the surfaces grew and committed before this note.

**What I expect now.** The registered predictions stand and are what will be scored. Having seen the pairs, I would put
`TRACE_DOES_NOT_HELP` at about 65%, and prediction 3 (the best surface lies on at least half of the zone beside it) at about 35%.
