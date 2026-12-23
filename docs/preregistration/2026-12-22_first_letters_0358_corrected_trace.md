# Pre-registration: does a trace corrected by eye give a better surface at PHerc. 0358's letters?

**Written 2026-12-22, before anything was traced near the letters.** Finding 153. It follows finding 152, whose pilot
showed that villa's tracers, left alone, jump between this scroll's sheets or stop short.

## The question

At PHerc. 0358's letters our surface is what costs us (finding 151). The winners' surface was corrected by its authors.
This asks whether correction alone closes the gap: the same tracer, started from one of our windings where our own
look-first order says to look, with someone watching the CT and pulling the trace back when it leaves its sheet.

**The someone is Claude,** the assistant that writes these studies. It reads CT sections and gives the points. No person
corrects the trace.

## What is known before the run

- **The mark to beat.** Z is finding 152's score: Pearson r with the winners' map over all 280,942 cells of their letter
  zone, a cell the surface does not reach counting as blank. Our nine windings together have Z 0.4639 and reach 48.07%.
  The winners' surface, read directly, has 0.9502. Halfway is 0.707. The winners' surface put through this study's page
  path has 0.90, so that is about the most a perfect trace could score.
- **The correction works mechanically.** On the pilot window `w029:1300`, far from the letters, points up to 9 voxels off
  the trace ended within 0.1 voxels of it.
- **It has not been verified as reading the right sheet.** The pilot window has no reference. By eye, a trace of 7,744
  nodes with one correction followed one sheet over about 2,700 of them. Its last 15 rings had been grown without a
  look, and it cut across sheets in two places there. That is why a round here is 10 rings.
- **What I have seen of the place, and how it could bias me.** Ink maps of it, the winners' and ours, in the images of
  findings 149 to 151; none is a CT section or shows the winners' surface against the CT. Some of finding 149's outline
  their zone on our windings' pages, so I know roughly where on w053 and w054 it lies. That cannot move the starts, which
  follow the rule below. It could draw my care to that part of a trace. So the looks follow a fixed pattern over all new
  nodes, and every look and point is logged.

## The trace

**The tracer** is villa's `vc_grow_seg_from_seed` at `75c79ac5f` (finding 152's image) on the published surface
prediction and its normal grids: step 20, one thread, a fixed random seed.

**The starts** come from our windings and the published prediction only: the node nearest the middle of the winding's
height, at the column given, where the prediction is on.

| trace | winding and column | why | start, x y z |
|---|---|---|---|
| A | w053, column 97 | the middle of w053's two windows in the first 5% of the look-first order (ranks 19 and 29) | 2765 4433 9698 |
| B | w054, column 130 | the middle of w054's window there (rank 32) | 3210 4419 9555 |

These three windows were picked in finding 152 because they hold the letters. An eligible scroll would not tell us that,
and the first 5% there is 45 windows.

**B is traced only if A reaches less than a tenth of the zone.** That is one bit, computed after A is frozen
(`run_corrected_trace.sh reach`). The numbers behind it are not read until every trace is frozen.

**A round** is 10 more rings, then looks, then up to two passes of corrections. A pass has at most 12 places of 2 to 6
points, and can cut out regions to be grown again. A trace has at most 8 rounds, the start included. The limits are in the code.

**A look** shows CT sections straightened along the trace, with the outline of the published prediction. Looks are not
limited. After every growth I look at both directions, at most 5 nodes apart over the nodes that are new.

**What counts as leaving the sheet:** in a section, the bright band at the centre line goes on away from it, or the
centre line crosses a gap into another band. Where I cannot tell which band continues, I say so in the notes and do not
correct.

**The end.** A trace ends at 8 rounds, or earlier when every side has run onto torn or unreadable papyrus. It is then
frozen, leaving out rectangles where, by the last looks, it is not on the sheet or I cannot tell. The frozen files'
hashes are committed before any reach or score is computed.

**What is never shown while tracing:** a flattened view, an ink map, the winners' surface, their zone, or any reach.

## The comparison

The frozen trace is laid out, rendered, read by Reader V3 and scored by finding 152's scripts, unchanged.

**The verdict** is on one trace, the one that reaches the most zone cells:

| verdict | rule |
|---|---|
| `TRACE_CLOSES_HALF_THE_GAP` | Z ≥ 0.707, and the 95% interval of its gain over our windings lies above 0 |
| `TRACE_HELPS` | the gain is ≥ 0.10, and its interval lies above 0 |
| `TRACE_DOES_NOT_HELP` | the gain is ≤ 0.05 |
| `BETWEEN` | otherwise |
| `TRACE_NOT_CLEAR` | Z is below 2 × the size of a control: the map slid 64 voxels, the winners' reversed-depth map, our other layer order |
| `TRACE_DOES_NOT_REACH` | no trace reaches 1000 cells |
| `DOES_NOT_RUN` | a check fails: finding 148's reproduction, X5c's chart, finding 150's cells, our windings' Z reproduced |

**Described, not deciding:**
- **what the corrections added:** each trace's uncorrected twin, with the same start and the same growths, made after the
  freeze and scored the same way;
- r where a trace reaches, and on the cells it shares with our windings; Z by sign row and in the sign boxes;
- of the zone's nodes beside a trace, the share it lies on: whether it keeps to the winners' sheet;
- the rounds, passes, places and looks each trace took, and the regions left out;
- all traces together, nearest first;
- **images** of the zone, opened only after the record is written.

## Predictions

1. **`TRACE_CLOSES_HALF_THE_GAP`: about 10%.** It needs over half of a 4 cm² zone on the right sheet, and finding 151
   found a fold there. `TRACE_HELPS` about 10%, `BETWEEN` about 5%, `TRACE_DOES_NOT_HELP` about 55%, `TRACE_NOT_CLEAR` about
   10%, and `TRACE_DOES_NOT_REACH` or `DOES_NOT_RUN` about 10%.
2. **A reaches a tenth of the zone or more:** about 50%. Our winding may start it on a neighbouring sheet.
3. **A corrected trace that reaches 1000 cells lies on the winners' sheet for more of the zone beside it than its
   uncorrected twin:** about 65%.

## What each outcome changes

- **`TRACE_CLOSES_HALF_THE_GAP` or `TRACE_HELPS`:** correction is worth its time at a high-ranked window. The next step
  would be a plan for one window of an eligible scroll, with a person at the CT, because those scrolls' images are
  not for me to view.
- **`TRACE_DOES_NOT_HELP` with the trace on the winners' sheet:** the surface is right and the read is not better. That
  would contradict finding 151 and be looked into first.
- **`TRACE_DOES_NOT_HELP` or `TRACE_DOES_NOT_REACH` with the trace on another sheet:** what limits us is choosing the sheet,
  not keeping to it. Tracing neighbouring sheets as a stack would be the next question.
- **In every case** nothing is posted outside this repository, and the maps stay on this machine.

## What the result cannot do

- **It is one place, one corrector and one or two starts.** A miss does not show that correction by an expert fails.
- **It is agreement with the winners' map,** which is the same reader on their surface.
- **My reading of the sections is judgement.** Every look and every point is logged, so it can be checked.

## Costs

About 20 seconds to several minutes of tracing a pass; a few gigabytes of CT from the public bucket; for each scored
trace, a render and four reader maps, which took 6 minutes for the winners' surface. The training loop slows meanwhile.

## Inputs and scripts

Inputs are finding 152's, by the paths in `run_corrected_trace.sh`. In `repro/first_letters/pherc0358_winner/`:

| script | SHA-256 |
|---|---|
| `corrected_trace.py` | `077c1dd0b0740661b9e6e5d0bbde72805f2ba270a05bb196bf9a9070b964aec9` |
| `run_corrected_trace.sh` | `ecba6b2d6896ee7ee7cac8357af015110184822fcd6d35bd5062bb24a7ee889f` |
| `trace_pages.py` | `e77ad8dd7b008b0cc4718e4460b71a0345117c1ccfe1a45af9a68aa39bd370c7` |
| `trace_vs_winners.py` | `a77e104257976f40ea96502089a74989e9acc67571521c8fd806d276a642c9b5` |
| `run_render_page.sh` | `e37d316c8c5902f732a7667b42b67829cf58415107b5e783936fcdabcb1b9759` |
| `run_reader_v3_band.sh` | `4490d171d513c243deecddb509b3995e69504c5f0d77010e21f66b0597fed32b` |
| `trace_seeds.py` | `a58febcc8f3b87e24fe08256d8ad680bf378f68b95434eadd1521ad787537098` |
| `Dockerfile.tracer` | `b84b7e5c241743ac4f3d93e827767b6332f4fff7a9e4bf380a8c6e03d51f2979` |

Tests: `tests/test_first_letters_0358_corrected_trace.py`, 23, with 21 of 21 planted errors caught; finding 152's 59 for
the steps it shares. The chain was run once from start to verdict on the pilot window, where the answer is
`TRACE_DOES_NOT_REACH`.

## Commands

```
corrected_trace.py start $FL_ROOT/pherc0358_winner_f153/trace_A --seed 2765 4433 9698
corrected_trace.py look | correct | grow | freeze ...
run_corrected_trace.sh reach
run_corrected_trace.sh score
```

## Deviations

Written after trace A was frozen and before any reach or score was computed.

- **The outlines were also read as numbers and as a map** (`section_numbers.py`, 32 times; `offset_map.py`, in round 8). Two sections
  had given me different offsets for one place. Both scripts print what the sections draw, the published prediction, and
  nothing of ink, the winners or reach. I also enlarged and tiled the section images to read them.
- **A cut-out does not do what I planned.** The tracer fills holes in the present rectangle before it grows outward, and
  points inside a cut-out do not hold what is grown there later. The one cut-out, in round 2, cost most of round 3's
  growth, and its correction had to be made again. After that I used none.
- **The looks after a growth were not quite the pattern.** Rows were at most 5 nodes apart throughout. Columns were up to 6
  apart in rounds 6 and 8 and up to 8 in round 7. From round 6 on I did not look at the new rows below the fold at the
  bottom; all of them are left out.
- **Trace B is not made, although A reaches less than a tenth of the zone.** B's start lies 0.5 voxels from trace A's kept surface,
  at its node (54, 89), 6.6 voxels from that node: at this place w053 and w054 are the same sheet. B would trace A's sheet again from
  23 nodes away, and could not change the verdict. I found this from the two starts and A's own geometry, after the one bit and
  before reading any reach. The plan should have checked that its two starts lay on two sheets.

**Trace A, frozen** 2026-12-23 00:13 local time: 8 rounds, 9 passes, 74 places, 352 points, 38 looks. 18,769 nodes were grown and
6,177 kept (2.47 million square voxels). Its log and my notes are `reports/first_letters_0358_corrected_trace_A_log.json` and
`reports/first_letters_0358_corrected_trace_A_notes.md`. SHA-256 of the frozen files:

| file | SHA-256 |
|---|---|
| `x.tif` | `da94b9c0cba0cc996b07a18e21da5c6f4295e258795003a93d42596fdcb43ad2` |
| `y.tif` | `270928b7a417340449d58b5dcf2c4cc4f084d87a7ae4023ff264b0dc6235d589` |
| `z.tif` | `13a5562089baf5ed1b9a7699460473d2fdded4f982064b7881eacc49483b8722` |

My confidence at the freeze: that what is kept lies on one sheet over most of its area, about 80%; that this is the
winners' sheet, about 45%.
