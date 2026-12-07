# Pre-registration: does a seam trim that keeps joins and lone traces still remove the generator's seam copies?

**Written 2026-11-27, before the repaired trim has run on any data.** Finding 140.

## The question

villa #2711 trims the ends a block border bends in villa's automated fiber generator (findings 106, 107 and 109).
villa's review (2026-11-25) found two regressions and recommends merging once both are repaired:

1. **A trim can remove a valid join.** It drops 16 voxels at a cut end before the neighbouring block is predicted;
   when the neighbour's copy starts late, the copies keep less than the catalogue's 24-voxel overlap, and main's one
   fiber becomes two. Finding 106's diagnosis counted 63 such degraded crossings on Scroll 3.
2. **A trace only one block detects can disappear,** when every point of it lies in the cut band.

The repair (`fiber-generator-trim-cut-ends` at `accc6d59c` on the owner's villa fork, not yet pushed) drops a cut
end only where another block of the zone has a spline of the same family within 3 voxels of 80% of the dropped
points, and only when both copies, without their own cut ends, still share 28 voxels (the catalogue's 24 plus 4).
Otherwise the end is kept, and a spline the trim would leave too short is kept whole. `generate` holds each block's
untrimmed splines until its neighbours are fitted. Files: `extend/stitch.py` sha256 `62eddc21…`, `cli.py`
`6bb3e869…`; the whole change against villa main `9c1afbb1b` is
`repro/fibers/villa_fiber_generator_trim_cut_ends_repaired_9c1afbb1b.patch`. The runner is
`scripts/afv_generator_seam_repair.py`.

**On the same predictions, does the repaired trim keep the seam fix's gain while losing no more face crossings than
main does?**

## Data and arms

The cached per-block fiber fields of findings 106 and 109, so the predictions are fixed and only the trim differs:
- **Scroll 3:** finding 106's eight held-out 512³ cubes, 8 blocks of 256 (`real` arm: each block predicted from its
  own crop);
- **Scrolls 1 and 5:** finding 109's ten cubes, four 512³ in blocks of 256 and six 256³ in blocks of 128.

Arms, each block's splines fitted from its cached field as before (`extract_splines`, threshold 60), stitched, and
cleaned at the CLI defaults (no `--extend`):
- **main:** untrimmed. **Gate:** each cube's row must equal its recorded `real/main` row exactly.
- **trim:** finding 106's trim. **Gate:** each row must equal its recorded `real/patched` (Scroll 3) or `real/trim`
  (Scrolls 1 and 5) row exactly.
- **repaired:** the new trim, each block trimmed against the untrimmed splines of the blocks whose read box meets its
  own.

Scored as before against the hand tracing: merge-penalized ERL and merges within 2 and 4 voxels, coverage, the
written-twice share (length within 1.5 voxels of a different same-family fiber), and the face crossings of the
one-block reference fibers (whole, broken, lost).

## Predictions

1. On the eight Scroll-3 cubes, repaired over main: merge-penalized ERL at tolerance 4 up on at least 7, median gain
   at least +8% (the trim's: +12.8%). Moderate confidence.
2. Lost face crossings on Scroll 3, summed: at most 190 with the repair (main 172, trim 278). Moderate.
3. The median written-twice share on Scroll 3: at most 0.15 (main 0.246, trim 0.104). Low to moderate.
4. On all eighteen cubes, ERL at tolerance 4 up over main on at least 15. Low to moderate.
5. Coverage at tolerance 4 falls less with the repair than with the trim, at the median over the eighteen. Moderate.

## Verdict, on the eight Scroll-3 cubes

| verdict | rule |
|---|---|
| `REPAIR_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at most 190 |
| `REPAIR_LOSES_THE_GAIN` | median gain under +3%, or up on 5 or fewer |
| `REPAIR_PARTLY` | otherwise |
| `DOES_NOT_RUN` | a main or trim row does not reproduce, or a step fails |

The ten Scroll-1 and -5 cubes are described beside it, not part of the verdict.

## What each verdict does

- **`REPAIR_KEEPS_THE_GAIN`:** the repair and these numbers go to villa #2711 as its revision. Pushing to the PR and
  replying to the review are the owner's decisions.
- **`REPAIR_PARTLY`:** the numbers go to the owner, who decides whether to post the revision as it is.
- **`REPAIR_LOSES_THE_GAIN`:** the gain depended on the ends the review asks to keep. The owner decides whether to
  withdraw #2711 or rethink it; the review is told either way.

## Limits

1. Cached fields from #1934's head, as findings 106 and 109 used; villa main has since moved its spline fitting to
   the native `vc_reader`. The stitcher and catalogue are byte-identical to main's.
2. Blocks of 256 and 128, not the default 512. The 1024³ default-zone case (finding 107) is measured after this, the
   same way, and described.
3. One hand tracing per cube.

## Cost

CPU only, from the cached fields: spline fitting, stitching and scoring, about three runs of each cube. A few hours.

## Addendum 1 (2026-11-27, after the eighteen cubes, before the 1024³ zone runs)

The registered verdict is in (`REPAIR_KEEPS_THE_GAIN`); this adds only the measurement limit 2 promised. Finding 107's
1024³ Scroll-3 zone in 8 blocks of 512 (villa's default `--block-size`), from its cached per-block fields
(`prob_block_0..7.npy`) and scan, so nothing is predicted. Three arms, each scored exactly as finding 107 scored its
two: `main` and `patched` (finding 107's zone trim) must equal finding 107's recorded rows, or nothing is reported as a
result; `repaired` is the new trim, each block against the untrimmed splines of the blocks whose read box meets its own
(all eight meet at the zone's centre). Reported, without a verdict: the zone's written fibers, length and written-twice
share, and inside the hand-traced cube the written-twice share and ScrollGT scores at τ = 2 and 4.

## Addendum 2 (2026-11-28, before any run with villa #2434)

**Why.** villa merged #2434 (joins at a shared end point, `22570d2bf`) on 2026-11-25, and #2711's head `8a7f76803`
now merges villa main `ee9198c85` above it. Finding 140's figures predate #2434, which changed three modules every
arm here runs through: the catalogue proposes a join between end points under 0.25 voxels apart (the direction taken
from the end's tangent, never stepping back along either end), `cleanup.cut_sharp_joins` no longer keeps a gap at a
join it cuts, and `stitch._gap_ranges` keeps a gap whose two ends meet at one point. **With #2434 in both arms, does
the repaired trim keep its gain over main?**

**Package.** #1934's head package as before, with #2434's own diff applied
(`repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch`, sha256 `d4f47ea8…`). Its `extend/catalog.py`,
`extend/stitch.py` and `extend/expander.py` then equal villa `ee9198c85`'s byte for byte; its `cleanup.py` is #1934's
with #2434's hunk (#1934's copy keeps scipy's morphology for `ExteriorBlack`, as every arm of findings 106 to 109 and
140 did). **Gate:** every `.py` file of the package equals #1934's except these four, which must have sha256
`8a488f15…` (`cleanup.py`), `5310073b…` (`catalog.py`), `b575b5d7…` (`expander.py`) and `ddd4cfd9…` (`stitch.py`);
and the loaded stitcher must chain two splines that meet at one shared end point into one fiber (#2434's own test
case), which #1934's makes two.

**Repaired trim.** `extend/stitch.py` at #2711's head `8a7f76803` (sha256 `60d4bc10…`). Its `trim_cut_ends` is
`accc6d59c`'s, the file finding 140 ran (`62eddc21…`): the two differ only in #2434's `_gap_ranges` hunk, and the
arms take only `trim_cut_ends` from it.

**Reproduction gate.** Before the new arms, the first Scroll-3 cube (`s3_00994_00494_01994_512`) runs again exactly as
finding 140 ran it (#1934's package, its three arms, the files whose sha256 finding 140 recorded): main and trim must
reproduce their recorded rows, and repaired must equal finding 140's recorded repaired row. Otherwise nothing is
reported as a result.

**Arms**, on finding 140's cached fields and blocks, scored as finding 140 scored them (the face-crossing reference
stays each cube's recorded one-block main fibers):
- `main`: untrimmed, with #2434;
- `repaired`: the repaired trim, with #2434.

Over the eighteen cubes, then finding 107's 1024³ zone, described as in addendum 1.

**Verdict, on the eight Scroll-3 cubes:** finding 140's rule with #2434 in both arms. Finding 140's lost-crossing line
of 190 was main's 172 plus 18; here it is main's own count plus 18.

| verdict | rule |
|---|---|
| `GAIN_HOLDS_AFTER_2434` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at most main's plus 18 |
| `GAIN_LOST_AFTER_2434` | median gain under +3%, or up on 5 or fewer |
| `GAIN_PARTLY_AFTER_2434` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

**Predictions.**
1. `GAIN_HOLDS_AFTER_2434`. Moderate to high confidence: #2434 joins pieces whose ends coincide, while the trim acts
   on copies that overlap.
2. The median gain at tolerance 4 on Scroll 3 lies within 2 percentage points of finding 140's +9.0%. Moderate.
3. #2434 moves main's own merge-penalized ERL at tolerance 4 by under 2% at the median over the eight Scroll-3 cubes.
   Low to moderate.
4. On the zone, the written-twice share with the repaired trim is at most 0.09 (finding 140: 0.078). Moderate.

**What each verdict does.**
- **`GAIN_HOLDS_AFTER_2434`:** the "figures predate #2434" caveat can come off #2711, with these numbers. Editing the
  PR body or telling the review is the owner's decision.
- **`GAIN_PARTLY_AFTER_2434` or `GAIN_LOST_AFTER_2434`:** the numbers go to the owner. #2711's figures stay labelled
  as measured before #2434, and the owner decides what to tell the review.

**Cost.** CPU, from the cached fields: the gate cube's three arms, two arms on each of the eighteen cubes, and the
zone's two. About three to four hours.

## Addendum 3 (2026-11-29, before any run of the outcome-checked trim on data)

**Why.** villa's review (2026-11-28 and 2026-11-29) found six more zones where #2711's head `8a7f76803` writes less than
main: two overlaps made admissible at one tip, which the catalogue then treats as ambiguous (at either tip); a shorter
continuation replacing the original; two blocks trimming the same tail; a neighbour too far away to join; a neighbour
with a bent start. Each of `trim_cut_ends`' tests approximates the catalogue's choices or the cleanup, and each review
round found a case the approximation misses. The owner's villa branch `fiber-trim-outcome-check` (`c8c642293`, on
`8a7f76803`, not pushed) checks the outcome instead. `generate` stitches the zone as main does. Then `trim_zone` trims
every block's cut ends at once and stitches the zone again. It keeps the trims only if every fiber main writes, after
the CLI's cleanup, lies within 3 voxels of one written fiber. Where fibers fail, it restores the trimmed splines near
them and stitches again, at most 4 times; after that, main's stitch stands. The review's six zones are tests there:
each keeps all of main's fibers, and with the check removed all six fail. **On real data, does the checked trim keep
the gain?**

**A concern, written before the data.** The trim drops a copy's bent cut end so that the two copies join.
`trim_cut_ends` proposes the drop only where 80% of the dropped points lie within 3 voxels of the neighbour's copy, so
the most bent fifth of an end, its tip, may lie farther. Where it does, main writes that tip, and the check counts
main's copy as shortened and restores the trim. The check could therefore give back the very joins that make the
gain. The tests' copies bend 1.6 voxels; real bends have not been measured. A synthetic two-block smoke run of the
runner (no scroll data) went through every arm and gate, but its seams did not exercise the restore path.

**Files.** `extend/stitch.py` at `c8c642293` (sha256 `6f73a0f5…`) is `8a7f76803`'s file with
`repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch` applied. It is villa main's file with lines added and
none removed: `trim_cut_ends` as at `8a7f76803`, and `trim_zone`. The `checked` arm takes `Stitcher` and `trim_zone`
from it. Catalogue, cleanup and spline fitting come from addendum 2's package, behind addendum 2's package gate. The
runner's `stitch_checked` follows the patch's change to `cli.generate`.

**Arms**, on addendum 2's cached fields and blocks, all with #2434, scored as addendum 2 scored them:
- `main`: must equal addendum 2's recorded `main` row on every cube and on the zone;
- `repaired`: #2711's head trim; must equal addendum 2's recorded `repaired` row on every cube and on the zone;
- `checked`: the outcome-checked trim. Its own stitch of main must equal `main`'s written fibers exactly.

If any of these gates fails, nothing is reported as a result.

**New measures.** For `repaired` and `checked`, count the fibers main writes that no single written fiber of their
family covers to within 3 voxels, and how far each lies from its nearest one. Coverage is measured by exact distance
to that fiber's segments, with main's fiber sampled every 0.25 voxels. This count is written independently of
`trim_zone`'s own check. Also described: whether the trims stood on each cube, the rounds `trim_zone` took, and the
time `checked` takes against `main`.

**Verdict, on the eight Scroll-3 cubes:**

| verdict | rule |
|---|---|
| `CHECK_DOES_NOT_HOLD` | with `checked`, any fiber main writes is uncovered, on any of the eighteen cubes or the zone |
| `CHECKED_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at most main's plus 18 |
| `CHECKED_LOSES_THE_GAIN` | median gain under +3%, or up on 5 or fewer |
| `CHECKED_PARTLY` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

**Predictions.**
1. With `checked`, no fiber main writes is uncovered anywhere. High confidence: the check holds the same radius, and its
   coarser sampling errs on the strict side.
2. With `repaired`, at least one fiber main writes is uncovered on at least 6 of the 8 Scroll-3 cubes, so the review's
   cases occur on real data. Moderate.
3. The trims stand on at least 16 of the 18 cubes rather than all being restored. Low to moderate.
4. `CHECKED_PARTLY`, with the median gain at tolerance 4 on Scroll 3 between +3% and `repaired`'s +9.0%. Low: the
   concern above could put it under +3%.
5. The median written-twice share on Scroll 3 with `checked` lies between `repaired`'s 0.176 and main's 0.246.
   Moderate.
6. `checked` takes at most twice `main`'s time at the median over the eighteen cubes. Moderate.

**What each verdict does.**
- **`CHECKED_KEEPS_THE_GAIN` or `CHECKED_PARTLY`:** the numbers go to the owner with `c8c642293`. Pushing it to #2711
  and replying to the review are the owner's decisions.
- **`CHECKED_LOSES_THE_GAIN`:** the gain depends on trims that move what main writes by more than 3 voxels. The owner
  decides whether to withdraw #2711 or to put the radius to the review.
- **`CHECK_DOES_NOT_HOLD`:** the check is wrong. Nothing goes to #2711 until it is fixed, and the fix needs its own
  addendum.

**Limits.** Addendum 2's: fields cached from #1934's head, cubes in blocks of 256 and 128, and one hand tracing per
cube. The zone uses villa's default 512 block size. The previews `generate` writes while it runs are main's at
`c8c642293`, and they are not measured.

**Cost.** CPU, from the cached fields: three arms on each of the eighteen cubes and on the zone. About three to four
hours; addendum 2's two arms took 1 h 49 min.

## Addendum 4 (2026-11-29, before any run of the joins-only trim on data)

**Why.** Addendum 3 decided `CHECKED_KEEPS_THE_GAIN` for `c8c642293`, which was pushed to #2711 on 2026-11-29. villa's
review of it (2026-11-30, 03:09 UTC) found two more ways it writes less than main, both reproduced natively:
- **A nearby trace masks a deletion.** Two blocks fit a trace and one also fits a distinct trace 2.83 voxels away over
  the same span. The trim cuts both copies of the first below the 100-voxel cleanup, and the check counts the second
  trace as its cover, since it lies within 3 voxels. A 128-voxel-block variant has a longer trace that follows a
  straight one's course before diverging absorb it.
- **`--extend` breaks a continuation.** The check ran before the extension. Main's extension joins a 33-voxel overlap;
  the trim leaves 23, under the extension's 24, and the fiber ends 59 voxels short.

The owner's villa branch `fiber-trim-outcome-check` at `a18fa07c1` (on `c8c642293`, not pushed) changes two things.
`trim_zone` compares the fibers the CLI finally writes, after the extension and the cleanup, for main and for each
trial. And a written fiber may cover two of main's only when each reaches 16 voxels (`CUT_END`) past the other along
it, as a seam join does; one fiber absorbed into another fails. Each of main's fibers is matched to its closest cover.
The review's first case and the extension case are tests there. In 1,500 random two- and four-block seams (scratch
fuzz, the generator and seeds of the 1,500 run for `c8c642293`), `c8c642293`'s acceptance lets one of main's fibers be
absorbed in 28, and `a18fa07c1`'s in none; none loses a fiber outright. `a18fa07c1` changes 126 of the 1,500 where
`c8c642293` changed 154, and cuts near-duplicate length from 4,762 voxels to 4,647 where `c8c642293` reached 4,577.

**A concern, written before the data.** The rule also refuses a legitimate merge. Where a fiber ends just past a
border, one block's bent copy can lie entirely inside the other copy's span; `c8c642293` let the catalogue fold it
in, and `a18fa07c1` keeps both. That gives back part of the gain, by an amount not yet measured.

**Files.** `extend/stitch.py` at `a18fa07c1` (sha256 `2b184716…`) is `c8c642293`'s file (`6f73a0f5…`) with the
`stitch.py` part of `repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch` applied. The runner's `stitch_joins`
follows the patch's change to `cli.generate` without `--extend`, the CLI's default: there `finish` is the stitch and
the cleanup, as before.

**Arms**, on addendum 2's cached fields and blocks, all with #2434, scored as addendum 3 scored them:
- `main`: must equal addendum 3's recorded `main` row on every cube and on the zone;
- `checked`: `c8c642293`'s trim; must equal addendum 3's recorded `checked` row on every cube and on the zone;
- `joins`: the joins-only trim. Its own stitch of main, and `checked`'s, must equal `main`'s written fibers exactly.

If any gate fails, nothing is reported as a result.

**New measure.** For `checked` and `joins`, `kept_main` counts the fibers main writes that are **lost** (no single
written fiber of the family within 3 voxels of every point, by exact distance to its segments, main's fiber sampled
every 0.25 voxels) or **absorbed** (each kept fiber belongs to its closest cover; two belonging to one written fiber
where neither reaches 16 voxels past the other along it). It is written independently of `trim_zone`'s check.

**Verdict, on the eight Scroll-3 cubes, with addendum 3's lines:**

| verdict | rule |
|---|---|
| `JOINS_CHECK_DOES_NOT_HOLD` | with `joins`, any fiber main writes is lost or absorbed, on any of the eighteen cubes or the zone |
| `JOINS_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at most main's plus 18 |
| `JOINS_LOSES_THE_GAIN` | median gain under +3%, or up on 5 or fewer |
| `JOINS_PARTLY` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

**Predictions.**
1. With `joins`, no fiber main writes is lost or absorbed anywhere. High confidence.
2. With `checked`, at least one fiber main writes is absorbed on at least one of the eighteen cubes or the zone, so
   the review's mechanism occurs on real data. Moderate.
3. `JOINS_PARTLY`, with the median gain at tolerance 4 on Scroll 3 between +3% and `checked`'s +6.3%. Low.
4. `joins` takes at most twice `main`'s time at the median over the eighteen cubes. Moderate.

**What each verdict does.**
- **`JOINS_KEEPS_THE_GAIN` or `JOINS_PARTLY`:** the numbers go to the owner with `a18fa07c1`. Pushing it to #2711
  and replying to the review are the owner's decisions.
- **`JOINS_LOSES_THE_GAIN`:** the gain rests on merges the review counts as losses. The owner decides whether to
  withdraw #2711.
- **`JOINS_CHECK_DOES_NOT_HOLD`:** the check is wrong; nothing goes to #2711 until it is fixed under its own addendum.

**Limits.** Addendum 3's. `--extend` is not run: the extension case rests on the branch's test, which uses a
stand-in for the extension (joins of at least 24 voxels), and on villa's CI. The review's 128-voxel case could not be
rebuilt from its description; the absorption test is the mechanism it describes.

**Cost.** CPU, from the cached fields: three arms on each of the eighteen cubes and on the zone, about two to three
hours. It runs after finding 141, which holds the GPU and part of the CPU until about 04:00 on 2026-11-30.

## Addendum 5 (2026-11-30, before any spacing between annotated fibers is computed)

**Why.** Addendum 4 (`JOINS_PARTLY`) found that `c8c642293`'s trim let one written fiber absorb 275 of main's fibers on
Scroll 3, and left open whether those were second copies of one fiber or distinct traces. On Scroll 3 the joins-only
trim gives up 2.3 points of median gain to keep them. villa's review calls two traces 2.83 voxels apart over 107
voxels distinct.

**Read from addendum 4's record after its decision, not registered** (`fold_reading` below; recorded figures have four
decimals, and each sum carries the bound that rounding allows). Net of everything else the two trims do differently,
`checked` writes 6,219 scored voxels fewer than `joins` on Scroll 3, 4,300 ± 103 of them within 2 voxels of the
annotation. Only 372 ± 206 voxels of annotation (9%, 4% to 14%) are within 2 voxels of `joins`'s fibers and not of
`checked`'s. At 4 voxels the figure is −24 ± 206 (0% to 4%). On Scrolls 1 and 5 it is 13% (10% to 17%) at 2 voxels and 0%
(0% to 3%) at 4, and on the zone's annotated cube 10% and 0%. So at the annotation's 4-voxel tolerance, whatever
`checked` folded lay on annotation that its other fibers also covered. That says the folds covered nothing the scores
can see. It does not say whether two distinct fibers can run as close as the review's case.

**The question, registered.** The annotation that scores these cubes traces every papyrus fiber in each cube by hand.
How often do two distinct annotated fibers run as close as the review's two traces?

**Measure** (`scripts/afv_generator_annotation_spacing.py`, tests `tests/test_afv_generator_annotation_spacing.py`).
- **Inputs:** each of addendum 4's eighteen cubes, with the annotation as it is scored: ScrollGT's target for the
  eight Scroll-3 cubes, and the harness's `ground_truth` for the ten of Scrolls 1 and 5.
- **Samples:** each fiber's edges are cut into pieces of at most 0.5 voxels, and pieces whose midpoint is outside the
  cube are dropped.
- **Alongside:** a piece of fiber A is alongside fiber B at radius r when a piece of B lies within r voxels and their
  directions differ by at most 30°, in either sense. A crossing is never alongside.
- **Close pair:** two fibers where one is alongside the other at r for at least 16 voxels (`CUT_END`).
- **Near-total pair:** a close pair whose alongside length is at least 80% of the shorter fiber's length in the cube.
  One fiber traced twice looks like this, and so do two fibers side by side for their whole length. Near-total pairs
  are counted in the verdict, and the share without them is reported beside it.
- **Share:** the annotated length alongside a close partner, each piece once, divided by all annotated length in the
  set's cubes.
- **Radii:** r = 3, the cover distance (the review's case is 2.83). Also r = 6, described: two fibers each within 3 of
  one written fiber.

**Verdict, on Scroll 3's eight cubes at r = 3:**

| verdict | rule |
|---|---|
| `ANNOTATED_FIBERS_NEVER_THAT_CLOSE` | share under 1% |
| `ANNOTATED_FIBERS_SOMETIMES_THAT_CLOSE` | 1% to under 5% |
| `ANNOTATED_FIBERS_OFTEN_THAT_CLOSE` | 5% or more |

Scrolls 1 and 5 and r = 6 are described and decide nothing.

**Predictions.**
1. `ANNOTATED_FIBERS_NEVER_THAT_CLOSE`. Moderate confidence. Same-direction fibers in one layer lie side by side
   about one fiber's width apart, more than 3 voxels at 7.91 µm. Against it: crushed wraps press layers together, and
   an annotation that splits one fiber into two overlapping traces counts as close.
2. On Scroll 3, the share at r = 6 is under 5%. Low confidence.
3. Fewer than 20 near-total pairs on Scroll 3. Low confidence.

**What each verdict does.**
- **`ANNOTATED_FIBERS_NEVER_THAT_CLOSE`:** by the standard the scores use, two traces within 3 voxels of each other
  over 16 voxels or more are one fiber. That is a reason, not a proof, to offer the review a trim that lets a written
  fiber absorb main's fibers lying within 3 voxels of it along their whole length. Writing and offering it is the
  owner's decision. Any such trim is measured under its own addendum before it goes anywhere, and nothing is posted
  from this addendum.
- **`ANNOTATED_FIBERS_OFTEN_THAT_CLOSE`:** distinct fibers do run that close. The joins-only rule is the right one, its
  cost is the price of keeping them, and nothing changes on #2711.
- **`ANNOTATED_FIBERS_SOMETIMES_THAT_CLOSE`:** described; the owner decides.

**Limits.**
- **What the annotation can show:** it is one team's hand tracing at 7.91 µm of what they could see. A fiber they did
  not trace cannot be close to anything.
- **Bias:** near-total pairs and split traces of one fiber are counted as close. Both can only push the share up,
  against the prediction.
- **Fibers, not traces:** this measures how close distinct fibers run. It does not measure whether the generator writes
  one fiber twice that close; that was addendum 4's count.
- **Coverage:** the eighteen cubes only. The zone's annotated cube is one of the eight.

**Cost.** CPU, about a minute per cube, on annotations already on this machine. It runs once, after this addendum is
committed.

## Addendum 6 (2026-11-30, before any run of the fold-copies trim on data)

**Why.** Addendum 5 found `ANNOTATED_FIBERS_NEVER_THAT_CLOSE`. Distinct hand-traced fibers run within 3 voxels of
each other, nearly parallel, for 16 voxels or more, along 0.22% of Scroll 3's annotated length; within 6 voxels, along
3.0%. Its consequence was a reason, not a proof, to offer the review a trim that folds a second copy. That means one of
main's fibers lying within 3 voxels of another of main's along its whole length, not merely within 3 voxels of the
written fiber. The owner asked for that trim to be written and measured (2026-11-30).

**The trim.** The owner's villa branch `fiber-trim-fold-copies` is at `a82e0db02`, on `6be48f2ea`, and is not pushed.
Its `_uncovered` is `a18fa07c1`'s with one exception. A written fiber may hold one of main's fibers inside another's
span, neither reaching 16 voxels past the other, when the inner one lies within `MATCH_RADIUS` (3 voxels) of the other
along its whole length. The distance is measured between their points resampled every 0.5 voxels. Two of
`6be48f2ea`'s tests are restated, and this is the point on which the trim departs from the review. The review's case 1
(2.83 voxels apart over 107) and its 128-voxel case (a drift of 0.03 voxels a voxel, 1.02 apart at the end) are now
written once; with the copy rule off, twice. A drift of 0.1 voxels a voxel (3.4 apart) keeps both. Two fibers 5 voxels
apart, both within 2.5 of a fiber written between them, are refused. So is a fiber 4 voxels from the other past one
point, though both lie within 2 voxels of the written fiber. The branch's stitch tests pass, apart from the known
failure of the stub CT reader; the other generator modules fail identically with and without the change here, for want
of the native reader and store.

In 1,500 random seams (the seeds of addenda 3 and 4), the fold-copies trim folds a fiber in 28, as `c8c642293` did.
None loses a fiber or absorbs a distinct one. It changes 154 seams and cuts near-duplicate length from 4,762 voxels to
4,577, both as `c8c642293`. The fuzz makes its copies within 0.6 voxels of each other, so every fold it can produce is
a copy. It does not test the distinct case; the tests above do.

**Files.** `extend/stitch.py` at `a82e0db02` (sha256 `2ff4cb05…`) is `a18fa07c1`'s file (`2b184716…`) with the
`stitch.py` part of `repro/fibers/villa_fiber_generator_copies_a82e0db02.patch` applied. `6be48f2ea` changes no
source over `a18fa07c1`. Runner: `repro/fibers/run_afv_generator_seam_copies.sh`. Record:
`reports/afv_generator_seam_copies.json`, written once.

**Arms**, on addendum 2's cached fields and blocks, all with #2434, scored as addendum 3 scored them:
- `main`: must equal addendum 4's recorded `main` row on every cube and on the zone;
- `joins`: `a18fa07c1`'s trim; must equal addendum 4's recorded `joins` row on every cube and on the zone;
- `copies`: the fold-copies trim. Its own stitch of main, and `joins`'s, must equal `main`'s written fibers exactly.

If any gate fails, nothing is reported as a result.

**Measure.** `kept_main` counts as in addendum 4, with one change for both trims. A pair it would call absorbed is
instead a copy folded when the fiber inside the other's span lies within 3 voxels of that other main fiber at every
point. The fiber is sampled every 0.25 voxels, and the distance is exact, to the other's segments. Copies are counted
and kept; lost and absorbed fibers are not kept. Also described: per Scroll-3 cube where the checked trim beat the
joins-only trim, the share of that difference the fold-copies trim reaches, (copies − joins) / (checked − joins). The
checked trim's gain is taken from addendum 4's record.

**Verdict, on the eight Scroll-3 cubes, with addendum 3's lines:**

| verdict | rule |
|---|---|
| `COPIES_CHECK_DOES_NOT_HOLD` | with `copies`, any fiber main writes is lost or absorbed (not a copy), on any of the eighteen cubes or the zone |
| `COPIES_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at most main's plus 18 |
| `COPIES_LOSES_THE_GAIN` | median gain under +3%, or up on 5 or fewer |
| `COPIES_PARTLY` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

**Predictions.**
1. With `copies`, no fiber main writes is lost or absorbed anywhere. High confidence: the trim's copy test, between
   resampled points, is never looser than the count's exact one.
2. The fold-copies trim folds at least one copy on at least 7 of the 8 Scroll-3 cubes. Moderate.
3. It reaches at least half of the checked trim's lead over the joins-only trim: median share at least 0.5 on Scroll
   3. Low.
4. `COPIES_PARTLY`. Low: `COPIES_KEEPS_THE_GAIN` needs +6%, and the checked trim reached +6.3%.
5. `copies` takes at most twice `main`'s time at the median over the eighteen cubes. Moderate.

**What each verdict does.**
- **`COPIES_KEEPS_THE_GAIN` or `COPIES_PARTLY`:** the numbers go to the owner with `a82e0db02`. Offering it on #2711
  is the owner's decision. That means a push, and a reply arguing, from addendum 5, that the review's case 1 is one
  fiber written twice.
- **`COPIES_LOSES_THE_GAIN`:** folding copies does not recover the gain, and #2711 stays at `6be48f2ea`.
- **`COPIES_CHECK_DOES_NOT_HOLD`:** the copy rule lets a distinct fiber go, and nothing from it goes to #2711.

**Limits.** Addendum 4's. The copy rule applies the annotation's standard: two traces within 3 voxels of each other
along their whole length are one fiber. The review judged its 2.83-voxel case distinct, and this run cannot settle
that; addendum 5 bears on it. `--extend` is not run.

**Cost.** CPU, from the cached fields: three arms on each of the eighteen cubes and on the zone. About three and three
quarter hours, as addendum 4 took. It runs once, after this addendum is committed.

## Addendum 7 (2026-11-30, before any join distance is measured on data)

**Why.** villa's fifth review of #2711 (2026-11-30) blocks on two same-family traces about 1.4 voxels apart, with
staggered ends, written as one fiber where main writes two. Rebuilt as tests (the owner's villa branch
`fiber-trim-staggered` at `3abdfe78e`, local), the join is the catalogue's own. The catalogue joins overlapping traces
whose median distance is within `overlap.MAX_MEDIAN`, 1.5 voxels, and with straight ends main itself writes the pair as
one. The trim drops the bent ends, so the same test then applies. The review asks that distinct staggered traces be
kept apart while copies of one track still join. Two blocks fitting one track read the same voxels where they overlap,
so their two fits may lie much closer than 1.4 voxels. If the joins the trim takes part in do, a tighter distance for
those joins alone would keep the review's pair apart at little cost. This measures that distance. The owner asked for
it (2026-11-30).

**Measure.** Each of the eighteen cubes and finding 107's zone is run as addendum 6 ran the joins-only arm
(`a18fa07c1`, the source of #2711's head `6be48f2ea`), on addendum 2's cached fields and package. Every catalogue the
run builds is recorded as it closes: main's, then each of `trim_zone`'s rounds. Where the trims stand, a join (a
catalogue link) of the last round with at least one trimmed source (a source whose length is not main's) is the
trim's. For each, the catalogue's own measures are recorded. For an overlap join: the median distance between the two
traces (the larger of the two directions, as `overlap.compare` takes it) and the 90th percentile. For a gap join: its
length and lateral offset. main's own overlap joins are recorded beside them. Script:
`scripts/afv_generator_trim_join_distances.py`. Runner: `repro/fibers/run_afv_generator_trim_join_distances.sh`.
Record: `reports/afv_generator_trim_join_distances.json`, written once.

On the review's case, rebuilt (block 0 over x 300–543, block 1 over x 480–760, bent at each border), the recording
finds one trim overlap join: at a median of 1.40 voxels with the traces 1.4 apart, and 0.30 with them 0.3 apart. With
them 1.6 apart the trims do not stand.

**Gates.** On every cube and the zone, main and the joins-only arm must write addendum 6's fibers (count and total
length), and the trim's check must fail addendum 6's fibers round by round. If any gate fails, nothing is reported as a
result.

**Verdict, on the eight Scroll-3 cubes, with a line of 1.0 voxel** (under the review's 1.4, with room for its pair to
stay apart):

| verdict | rule |
|---|---|
| `TRIM_JOINS_TIGHT` | at least 90% of the trim's overlap joins on Scroll 3 at or under 1.0 voxel |
| `TRIM_JOINS_SPREAD` | otherwise |
| `NO_TRIM_JOINS` | the trim makes no overlap join on Scroll 3 |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

Described, not deciding: the same for Scrolls 1 and 5 and for the zone; the trim's overlap joins that main does not
make; the trim's gap joins; main's own overlap joins.

**Predictions.**
1. `TRIM_JOINS_TIGHT`. Moderate: the two fits read the same voxels where the blocks overlap, but each block predicts
   its field near its own border, where the ends bend.
2. main's own overlap joins on Scroll 3 are as tight: at least 90% at or under 1.0 voxel. Moderate.
3. The median distance of the trim's overlap joins on Scroll 3 is under 0.5 voxels. Low.

**What each verdict does.**
- **`TRIM_JOINS_TIGHT`:** a guard is written on a local villa branch on `6be48f2ea`: a join with a trimmed source
  stands only where the catalogue's median distance is at most 1.0 voxel, with the review's case as a test (kept as two
  paths). It is measured under its own addendum before anything goes to #2711. Offering it is the owner's decision.
- **`TRIM_JOINS_SPREAD`:** no guard, since a tighter distance would cost the trim's joins. The answer to the review
  stays the tests at `3abdfe78e` and the argument that the join is main's own. Posting it is the owner's decision.
- **`NO_TRIM_JOINS` or `DOES_NOT_RUN`:** nothing follows from this addendum.

**Limits.** Addendum 4's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), one generator. The
distances are the catalogue's (its traces sampled every 2 voxels), not a test of which joins are two copies of one
fiber. A join under the line may still join two distinct fibers; addendum 5 found distinct annotated fibers that close
along 0.22% of Scroll 3's annotated length. Joins are counted, not weighted by the length they add, so what a guard
costs in ERLpen is for its own addendum. The line, 1.0 voxel, is chosen here, before the data, from the review's 1.4.

**Cost.** CPU, from the cached fields: main's and the joins-only trim's stitches on each of the eighteen cubes and on
the zone, without scoring. About half an hour (addendum 6's joins-only arm took about 95 s a 512³ cube and 787 s on the
zone). It runs once, after this addendum is committed.

## Addendum 8 (2026-11-30, before any run of the join-distance guard on data)

**Why.** Addendum 7 found `TRIM_JOINS_TIGHT`: 784 of the joins-only trim's 790 overlap joins on Scroll 3 lie at or
under 1.0 voxel at the catalogue's median distance, and none of the 1,273 on the eighteen cubes reaches the fifth
review's 1.4. By its registration, a guard at 1.0 voxel is written and measured here before anything goes to #2711.

**The guard.** The owner's villa branch `fiber-trim-join-distance` is at `cfd5ae0cf`, on `3abdfe78e` (the staggered
case's tests, on `6be48f2ea`), and is not pushed. Each time `trim_zone` stitches the zone, it first restores every
trimmed spline that the catalogue joins by an overlap whose median distance exceeds `JOIN_MEDIAN`, 1 voxel, and
stitches again. The check then runs as before. The branch changes one of `3abdfe78e`'s tests: the review's traces 1.4
voxels apart (and 1.1) now stay two fibers, while copies 0, 0.5 and 0.9 voxels apart still join. With `JOIN_MEDIAN` at
the catalogue's own 1.5, the 1.4 pair joins again. The branch's stitch tests pass, apart from the known failure of the
stub CT reader.

**Files.** `extend/stitch.py` at `cfd5ae0cf` (sha256 `7911b452…`) is `a18fa07c1`'s file (`2b184716…`) with the
`stitch.py` part of `repro/fibers/villa_fiber_generator_guard_cfd5ae0cf.patch` applied. Runner:
`repro/fibers/run_afv_generator_join_guard.sh`. Record: `reports/afv_generator_join_guard.json`, written once.

**Arms**, on addendum 2's cached fields and blocks, all with #2434, scored as addendum 3 scored them:
- `main`: must equal addendum 6's recorded `main` row on every cube and on the zone;
- `guard`: the join-distance guard. Its own stitch of main must equal `main`'s written fibers exactly.

The joins-only trim is not run again: its rows are addendum 6's, which reproduced addendum 4's. If any gate fails,
nothing is reported as a result.

**Measure.** `kept_main` as in addendum 6. Also described: how many trimmed splines the guard restores each time it
stitches, and on how many cubes its row is exactly the joins-only trim's.

**Verdict, on the eight Scroll-3 cubes:**

| verdict | rule |
|---|---|
| `GUARD_CHECK_DOES_NOT_HOLD` | with the guard, any fiber main writes is lost or absorbed (not a copy), on any of the eighteen cubes or the zone |
| `GUARD_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least the joins-only trim's (addendum 6's rows) less 0.5 points, and lost crossings at most main's plus 18 |
| `GUARD_COSTS_THE_GAIN` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

**Predictions.**
1. With the guard, no fiber main writes is lost or absorbed anywhere. High: the check is unchanged.
2. `GUARD_KEEPS_THE_GAIN`. Moderate: addendum 7 counts 6 of 790 overlap joins on Scroll 3 over the line, at most 2 a
   cube.
3. The guard's median gain at tolerance 4 on Scroll 3 is within 0.2 points of the joins-only trim's. Moderate.
4. The guard writes the joins-only trim's row exactly on at least 2 of the 8 Scroll-3 cubes, the two where addendum 7
   found no trim overlap join over the line. Moderate: an earlier round may join differently from the last.
5. The guard takes at most twice `main`'s time at the median over the eighteen cubes. Moderate.

**What each verdict does.**
- **`GUARD_KEEPS_THE_GAIN`:** the numbers go to the owner with `cfd5ae0cf`. Offering it on #2711 is the owner's
  decision: a push, and a reply to the fifth review with the guard and its tests.
- **`GUARD_COSTS_THE_GAIN`:** the guard costs the joins-only trim's gain. The owner chooses between it and the reply
  that argues from `3abdfe78e`'s tests.
- **`GUARD_CHECK_DOES_NOT_HOLD`:** nothing from it goes to #2711.

**Limits.** Addendum 4's. The line, 1 voxel, is addendum 7's, chosen before that addendum's data and not tuned since.
The guard reads the catalogue's own median distance; it does not tell two copies of one fiber from two distinct fibers
lying within a voxel of each other, which addendum 5 found along under 0.22% of Scroll 3's annotated length.
`--extend` is not run.

**Cost.** CPU, from the cached fields: two arms on each of the eighteen cubes and on the zone. About an hour and a
half. It runs once, after this addendum is committed.

## Addendum 9 (2026-12-05, before any overlap statistic or label is computed on data)

**Why.** villa's sixth and seventh reviews of #2711 (2026-12-02, on `cfd5ae0cf`) block on ScrollGT fibers 777 and 261
of `s3_03494_01494_00494_512`. Block 0 is given only 777's piece and block 1 only 261's, with opposing 1.6-voxel bends
at the cut ends. Trimmed, the catalogue joins them over an overlap whose median distance, 0.86 voxels, passes the
join-distance guard's 1 voxel, and the trim writes one fiber where main writes two. Rebuilt from the annotation (scratch
replay at the owner's villa branch `fiber-trim-join-distance`, `05369de89`, whose `stitch.py` is `cfd5ae0cf`'s), the
review's figures reproduce. With straight ends main itself joins the pair, and where each block fits both fibers the
trim writes main's fibers exactly. Over the overlap the two traces cross: 1.5 voxels apart at one end, 1.0 voxels at
the other, on the other side. A plan the owner shared (2026-12-05) proposes five gates on the trimmed overlap. On the
replay its separation gates tell the pair from two jittered copies of one fiber by a wide margin, while its tangent
gate refuses the copies too. The owner chose (2026-12-05) one minimal check, calibrated on real joins, measured before
anything goes to #2711.

**Statistics.** Over the overlap the catalogue joins two traces A and B by (from `uniquePrefixA` to A's end, and from
B's start to `uniqueSuffixB` before its end), each trace is sampled every 1 voxel of arc and each sample projected onto
the other trace, as `overlap._project` does:
- `max`: the largest distance from a sample of either trace's overlap to the other trace;
- `drift`: how far A's mean offset to B moves between the first and the last 4 voxels of the overlap;
- `crossing`: the smaller length of those two mean offsets where they point to opposite sides (negative dot product),
  else 0.

On the replay's join: max 1.92, drift 2.35 and crossing 1.03 (median 0.86, the catalogue's p90 1.36). On three pairs of
jittered copies of 777 (0.25-voxel noise, smoothed), with the same bends: max at most 0.32, drift at most 0.20, crossing
0. On two straight traces crossing at 2, 3 and 4 degrees, one per block and bent at the borders: max 0.56, 0.84 and
1.12, drift 0.94, 1.41 and 1.89, crossing 0.45, 0.68 and 0.91; the guard lets the trim join all three. On the fifth
review's staggered parallel traces, max is their distance and drift and crossing are 0; the median guard keeps those
1.1 and 1.4 voxels apart as two fibers.

**Labels.** Each trace's own part next to the overlap, up to 48 voxels of it, is sampled every 1 voxel. A sample is
assigned to the nearest annotated fiber where that fiber lies within 2 voxels of it and the sample lies at least 0.5
voxels nearer to it than to any other annotated fiber; otherwise to none. A side follows the fiber holding at least 8
samples and 60% of its samples. A join is `same`
where both sides follow one annotated fiber, `different` where they follow two, and `unassigned` otherwise. The
annotation is ScrollGT's target on Scroll 3 and the NML on Scrolls 1 and 5, as the cubes are scored; on the zone, the
centre cube's.

**Stage 1: measure.** Each of the eighteen cubes and finding 107's zone is run as addendum 7 ran it: the joins-only
trim (`a18fa07c1`), on addendum 2's cached fields and package, every catalogue recorded as it closes. A trim join is an
overlap join (a catalogue link) with at least one trimmed source in any of `trim_zone`'s stitches, counted once by its
two ends. Each gets the catalogue's median and p90 distance, the three statistics and its label. main's own overlap
joins are described the same way. Script: `scripts/afv_generator_join_identity.py`. Runner:
`repro/fibers/run_afv_generator_join_identity.sh`. Record: `reports/afv_generator_join_identity.json`, written once.
Gates: addendum 7's (main and the joins-only arm write addendum 6's fibers, and the check fails addendum 6's fibers
round by round, on every cube and the zone). If any gate fails, nothing is reported as a result.

**Stage 1: choosing the gate**, on the eight Scroll-3 cubes. For each statistic, its bound is the smallest multiple of
0.05 voxels, at least 0.25 (the catalogue's own quarter-voxel jitter tolerance), that at most 1% of Scroll 3's `same`
trim joins exceed. A statistic separates where the replay's value is at least 1.25 times its bound. Of those, the one
with the largest ratio of the replay's value to its bound is chosen.

| verdict | rule |
|---|---|
| `GATE_SEPARATES` | at least one statistic separates; the chosen one and its bound make the gate |
| `NO_CLEAN_GATE` | none separates |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

Described, not deciding: the statistics by label on each set and on main's own joins; the `different` trim joins one by
one; how many trim joins the gate would refuse by label and by cube, and how many of those the median guard already
refuses.

**Stage 2, only on `GATE_SEPARATES`: the gate measured.** The gate is written on a local villa branch on `05369de89`,
not pushed: each time `trim_zone` stitches the zone, a trimmed spline the catalogue joins by an overlap whose median
exceeds `JOIN_MEDIAN` (kept: the fifth review's parallel traces have no drift and no crossing) or whose chosen
statistic exceeds its bound is restored, and the zone is stitched again. Its tests: the replay's pair kept as two
fibers; two straight traces crossing at the shallowest of 2, 3 and 4 degrees whose chosen statistic exceeds the bound,
kept as two; a bent copy of one fiber still joined; the existing stitch tests unchanged. Run as addendum 8 ran the guard, with three arms on
addendum 2's cached fields: `main` (must equal addendum 6's row), `guard` (`cfd5ae0cf`, must equal addendum 8's row)
and `gate`, whose own stitch of main must equal `main`'s fibers. If any gate fails, nothing is reported as a result.

| verdict | rule |
|---|---|
| `GATE_CHECK_DOES_NOT_HOLD` | with the gate, any fiber main writes is lost or absorbed (not a copy), on any of the eighteen cubes or the zone |
| `GATE_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least the guard's (addendum 8's rows) less 0.5 points, and lost crossings at most main's plus 18 |
| `GATE_COSTS_THE_GAIN` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

Described, not deciding: written fibers that switch annotated fibers, for each arm: a fiber whose samples, every 1
voxel and assigned as the labels assign them, follow two or more annotated fibers for runs of at least 15 voxels each;
how many trimmed splines the gate restores; each arm's time.

**Predictions.**
1. `GATE_SEPARATES`. Moderate.
2. The chosen statistic is drift or crossing, not max. Moderate: addendum 7's catalogue p90 exceeds 1.3 voxels on 2.4%
   of Scroll 3's trim overlap joins, and the max can only be larger.
3. At most 2% of Scroll 3's labelled trim joins are `different`. Moderate: addendum 5 found distinct annotated fibers
   within 3 voxels of each other along 0.22% of Scroll 3's annotated length.
4. At least 60% of Scroll 3's trim joins are labelled (`same` or `different`). Low: fits lie a voxel or two from the
   hand traces, and fibers run close together.
5. Stage 2: `GATE_KEEPS_THE_GAIN`. Moderate.
6. Stage 2: on Scroll 3 the gate writes no more switching fibers in total than main. Low.

**What each verdict does.**
- **`GATE_SEPARATES`:** stage 2 runs.
- **`NO_CLEAN_GATE`:** no gate. The owner chooses between answering the reviews with the replay's findings (main makes
  the same join with straight ends; with each block fitting both fibers, the trim writes main's) and closing #2711.
- **`GATE_KEEPS_THE_GAIN`:** the numbers and the local branch go to the owner. A push, a reply or a body edit on #2711
  is the owner's decision.
- **`GATE_COSTS_THE_GAIN` or `GATE_CHECK_DOES_NOT_HOLD`:** nothing from it goes to #2711; the owner chooses as for
  `NO_CLEAN_GATE`.
- **`DOES_NOT_RUN`:** nothing follows from this addendum.

**Limits.** Addendum 4's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), one generator. The
labels depend on the hand traces' registration to the scan and on the 2-voxel radius: a join of fits a voxel or two off
their fiber where fibers run close may stay `unassigned`, and on Scrolls 1 and 5 an untraced fiber cannot make a join
`different`. The bound is set on Scroll 3's `same` joins only. Unless the data hold `different` joins, the replay is the
only distinct pair the gate is tested against, and a crossing shallow enough to stay under the bound joins as before.
The gate reads the two traces the catalogue joins; it does not tell copies from distinct fibers lying parallel within
`JOIN_MEDIAN`.

**Cost.** CPU, from the cached fields. Stage 1: main's and the joins-only trim's stitches on each cube and the zone,
with the labels; about 40 minutes (addendum 7 took about half an hour). Stage 2: three arms, about two and a half hours
(addendum 8's two took about two). Each runs once, after this addendum is committed.

## Addendum 10 (2026-12-06, before any run of the 0.8-voxel join line on data)

**Why.** villa's eighth review of #2711 (2026-12-06, on `b8b66c13d`, the crossing gate) rebuilds ScrollGT fibers 777
and 261 as the seventh did, with the seam moved from the cube's x 341 to 347. There the overlap is 30.8 voxels long and
its two ends' offsets point to the same side, so the crossing is 0, and its median, 0.87 voxels, passes the 1-voxel
line: the trim writes one path, x 433–581, where main writes two. Scratch probes before this addendum, not registered:
- Rebuilt with the seam at every x from 280 to 410, with both bend orders, the trim splices the pair only at 347–350,
  with the review's bend order, over joins a median 0.87–0.96 voxels apart that do not cross. At 351 and 352 with that
  order, main itself writes the pair as one path.
- Over ScrollGT's 21 fiber cubes, the distinct annotated pairs whose closest 24-voxel stretch lies within 1 voxel are
  eight. Five are in `s1_00497_02497_02997_256`: by the annotation's names and dates, each is one annotator's trace and
  a second trace 3 to 11 days later, 55 to 166 voxels of them within 1 voxel of each other, which makes them most
  likely one fiber traced twice. The other three are 648/1408 (0.575), 137/170 (0.631) and 777/261 (0.712).
- The review's construction swept across each close pair's closest stretch (both block roles, both bend orders) with
  the branch's code: among the Scroll-3 pairs, only 777/261 splices, at 4 placements, with the line at 1.0 voxel, and
  none at 0.8; 137/170 never splices. The Scroll-1 re-traces splice at 204 of 1,358 placements at 1.0, and 48 even
  at 0.5.
- On addendum 9's stage-1 record, a 0.8 line refuses 6 of Scroll 3's 562 `same` trim joins (1.07%; the 1-voxel line,
  5) and 1.5% of Scrolls 1 and 5's. Of the trim joins with a median over 0.8 and at most 1.0 that the gate does not
  already refuse, Scroll 3 has 6 (1 `same`, 5 `unassigned`, at most 2 a cube) and Scrolls 1 and 5 have 8.

The owner chose (2026-12-06) one more revision, measured here before anything goes to #2711. If villa's review blocks
it, #2711 is closed.

**The revision.** The owner's villa branch `fiber-trim-join-identity` is at `a3ada154c`, on `b8b66c13d`, and is not
pushed. It lowers `JOIN_MEDIAN` from 1 voxel to 0.8 and keeps the crossing gate (`JOIN_CROSSING = 0.7`); no other code
line changes. Its tests: the fifth review's staggered traces join 0, 0.5 and 0.7 voxels apart, and stay two fibers
0.9, 1.1 and 1.4 apart; at the seventh review's seam, 777 and 261 stay two with either line alone and join with neither; with
the seam at every x from 341 to 350, bent either way round, main writes two paths and the trim writes main's; with the
seam at 351, main writes the pair as one path. 36 of the 37 stitch tests pass, the failure being the known stub CT
reader. With `JOIN_MEDIAN` set back to 1.0, the seam test fails at 347.

**Files.** `extend/stitch.py` at `a3ada154c` (sha256 `12e1560b…`) is `b8b66c13d`'s file (`a69dc16f…`) with the
`stitch.py` part of `repro/fibers/villa_fiber_generator_join_line_a3ada154c.patch` applied. Script:
`scripts/afv_generator_join_line.py`. Runner: `repro/fibers/run_afv_generator_join_line.sh`. Record:
`reports/afv_generator_join_line.json`, written once.

**Arms**, on addendum 2's cached fields and blocks, all with #2434, scored as addendum 3 scored them:
- `main`: must equal addendum 9's recorded `main` row, its switch count included, on every cube and on the zone;
- `line`: `a3ada154c`. Its own stitch of main must equal `main`'s written fibers exactly.

The gate is not run again: its rows are addendum 9's. If any gate fails, nothing is reported as a result.

**Measure.** `kept_main` as in addendum 6. Also described: how many trimmed splines the line restores each time it
stitches; on which cubes its row is exactly the gate's; written fibers that switch annotated fibers, as addendum 9
counts them; each arm's time.

**Verdict, on the eight Scroll-3 cubes:**

| verdict | rule |
|---|---|
| `LINE_CHECK_DOES_NOT_HOLD` | with the line, any fiber main writes is lost or absorbed (not a copy), on any of the eighteen cubes or the zone |
| `LINE_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least the gate's (addendum 9's rows) less 0.5 points, and lost crossings at most main's plus 18 |
| `LINE_COSTS_THE_GAIN` | otherwise |
| `DOES_NOT_RUN` | a gate fails, or a step fails |

**Described, not deciding: the review's construction on every close pair.** `scripts/afv_generator_join_line_pairs.py`,
record `reports/afv_generator_join_line_pairs.json`, written once. In each of ScrollGT's fiber cubes, every pair of
distinct annotated fibers whose closest 24-voxel stretch (each fiber's chains resampled every 0.5 voxels and smoothed
over 2, the median distance from one to the other over 24 voxels of the first) lies within 1.0 voxel is swept: at
every seam x across that stretch, with both block roles and both bend orders, what main writes and what the trim
writes at 0.8 and at 1.0, in villa's own package at `a3ada154c` (the script's docstring has the construction). It
counts the placements where the trim splices the pair (writes fewer paths than main, one of them following a different
fiber at each end) and those where main itself joins it. This is the scratch sweep made reproducible, with the closest
chains rather than each fiber's longest; its counts are expected to match the scratch ones, not predicted.

**Predictions.**
1. With the line, no fiber main writes is lost or absorbed anywhere. High: the check is unchanged.
2. `LINE_KEEPS_THE_GAIN`. Moderate to high: the joins the line newly refuses are 6 of Scroll 3's 918 trim joins, at
   most 2 a cube.
3. The line's median gain at tolerance 4 on Scroll 3 is within 0.2 points of the gate's (+4.01%). Moderate.
4. The line writes the gate's row exactly on at least the 3 Scroll-3 cubes and the 5 Scroll-1 and 5 cubes where stage 1
   found no join it newly refuses. Moderate: an earlier round may join differently from the last.
5. On Scroll 3 the line writes no more switching fibers in total than the gate's 79. Low.
6. The line takes at most twice `main`'s time at the median over the eighteen cubes. Moderate to high: the gate took
   1.64 times.

**What each verdict does.**
- **`LINE_KEEPS_THE_GAIN`:** the numbers and `a3ada154c` go to the owner. A push, a reply to the eighth review and a
  body edit on #2711 are the owner's decision. This is the last revision: if villa's review blocks it, #2711 is closed.
- **`LINE_COSTS_THE_GAIN` or `LINE_CHECK_DOES_NOT_HOLD`:** nothing from it goes to #2711. The owner chooses between
  closing #2711 and answering the review with the evidence alone.
- **`DOES_NOT_RUN`:** nothing follows from this addendum.

**Limits.** Addendum 9's. The line was chosen after the eighth review and the scratch probes, to refuse the review's
joins at seams 347 to 350 (medians 0.87 to 0.96) with room to spare. It was not set by addendum 9's rule: the smallest
multiple of 0.05 that at most 1% of Scroll 3's `same` trim joins exceed is 1.0 itself (0.80 to 0.95 each leave 6 of 562
over, 1.07%, and 1.0 leaves 5). Two distinct traces lying parallel within 0.8 voxels over the whole overlap, without
crossing, still join. The sweep tests one construction (one fiber per block, opposing 1.6-voxel bends over the last 4
voxels, 2-voxel smoothing) on ScrollGT's annotated pairs only; other bends, smoothing and fits are not swept, though the
trim cuts the bent ends before the catalogue joins. `--extend` is not run.

**Cost.** CPU. The two arms on the eighteen cubes and the zone, from the cached fields: about four hours (addendum 9's
three took 4 h 40 min). The sweep: under an hour. Each runs once, after this addendum is committed, one after the
other.
