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
