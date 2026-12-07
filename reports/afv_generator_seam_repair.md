Finding 140: the seam trim repaired as villa's review asked keeps most of its gain and loses almost no face crossings. ERLpen rose over villa main on 8 of 8 Scroll-3 cubes, by a median +9.0% at tolerance 4 (the original trim: +12.8%), with 178 face crossings lost against main's 172 (the original trim: 278) and coverage unchanged (2026-11-27)

The result of `docs/preregistration/2026-11-27_afv_generator_seam_repair.md`, registered at fe726fc7 (pushed 10:04:13
PST on 2026-11-27). The run went from 10:04:28 to 12:26:06 PST on 11-27, on the CPU, in two systemd user units
(the first cube in one, the other seventeen in the next). It was run by the commands that `repro/fibers/run_afv_generator_seam_repair.sh` records. Nothing was predicted:
every field is the cached `real` field of findings 106 and 109.

Inputs:
* villa main `9c1afbb1b`, the base of villa #2711. The #1934 head's `extend/stitch.py`, `catalog.py` and `overlap.py`
  are byte-identical to it.
* The #1934 head's prediction and spline modules.
* The repaired trim: villa #2711's branch plus the local commit `accc6d59c`, whose `extend/stitch.py` has sha256
  `62eddc21…`. The whole change against `9c1afbb1b` is
  `repro/fibers/villa_fiber_generator_trim_cut_ends_repaired_9c1afbb1b.patch`.
* Finding 106's trim: its first form (sha256 `c9ab1700…`) on Scroll 3, and its zone form (sha256 `362b78b1…`) on
  Scrolls 1 and 5.
* Scoring: ScrollGT, scoring version 3.

Results: `reports/afv_generator_seam_repair.json`, written once by the runner's verdict step.

**Decision `REPAIR_KEEPS_THE_GAIN`.** On Scroll 3, ERLpen at τ = 4 rose on 8 of 8 cubes, by a median +9.0%, and 178
crossings were lost, so all three of the rule's conditions held. By the registered rule, "the repair and these numbers
go to villa #2711 as its revision. Pushing to the PR and replying to the review are the owner's decisions."

The gate passed on all eighteen cubes: villa main's stitching and finding 106's trim each reproduced its recorded row
exactly. So the cached fields, the scoring and the two old arms are the ones findings 106 and 109 measured, and only
the trim differs between arms.

## What was run

villa's automated fiber generator (`vesuvius.fiber_spline_generator`, VC3D's **Generate automated fibers…**) at its
defaults (threshold 60, join angle 45°, minimum length 100, margin 32, no `--extend`). Each cube was cut into 8 blocks
of half its side, and each block's field was predicted from its own crop. The splines fitted from those fields were
stitched three ways:
* **main:** villa main's stitching, which trims nothing.
* **trim:** finding 106's trim, which drops 16 voxels at every end a block border cuts. This is villa #2711 as posted.
* **repaired:** the trim villa's review asked for (2026-11-25). A cut end is dropped only under two conditions:
  * another block whose read box meets this one has a spline of the same family within 3 voxels of 80% of the
    dropped points;
  * both copies, each without its own cut ends, still share 28 voxels (the catalogue's 24, plus 4).

  Otherwise the end is kept. A spline the trim would leave too short is kept whole. `generate` holds each block's
  untrimmed splines until every block whose read box meets its own has been fitted.

The review found two regressions in the trim as posted:
1. Trimming before the neighbour is seen can leave two copies less than the 24-voxel overlap they need, so one fiber
   on main becomes two.
2. A trace only one block detects, lying wholly in the cut band, disappears.

Lost face crossings measure the first regression. Coverage measures the second.

## Result: Scroll 3 (the verdict)

Finding 106's eight held-out 512³ cubes, in blocks of 256.

| cube | block | ERLpen τ = 4, main | trim | repaired | repaired over main, τ = 4 | τ = 2 | repaired over trim, τ = 4 | merges, τ = 2 | written length beside a same-family copy | face crossings lost | coverage τ = 4, repaired over main |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 256 | 37.67 | 46.5 | 44.18 | +17.3% | +9.1% | −5.0% | 43 → 38 → 43 | 0.248 → 0.073 → 0.159 | 29 → 45 → 30 | +0.1% |
| `s3_00994_01994_00494_512` | 256 | 33.3 | 38.15 | 37.22 | +11.8% | +6.1% | −2.4% | 56 → 53 → 56 | 0.217 → 0.095 → 0.143 | 28 → 39 → 30 | +0.2% |
| `s3_00994_02494_01494_512` | 256 | 29.72 | 32.64 | 32.25 | +8.5% | +4.9% | −1.2% | 66 → 55 → 64 | 0.245 → 0.114 → 0.187 | 18 → 27 → 18 | −0.0% |
| `s3_01994_01494_00994_512` | 256 | 33.18 | 40.27 | 38.22 | +15.2% | +7.9% | −5.1% | 12 → 8 → 10 | 0.286 → 0.150 → 0.205 | 18 → 25 → 20 | +0.6% |
| `s3_01994_01994_01494_512` | 256 | 36.71 | 37.82 | 38.04 | +3.6% | +3.2% | +0.6% | 36 → 30 → 35 | 0.175 → 0.091 → 0.137 | 15 → 22 → 14 | +0.5% |
| `s3_02994_02494_01994_512` | 256 | 51.89 | 60.7 | 56.78 | +9.4% | +14.2% | −6.5% | 53 → 52 → 54 | 0.293 → 0.166 → 0.224 | 26 → 42 → 25 | +0.1% |
| `s3_03494_01494_00494_512` | 256 | 25.2 | 27.01 | 26.24 | +4.1% | +4.5% | −2.9% | 88 → 78 → 88 | 0.249 → 0.151 → 0.210 | 13 → 29 → 16 | +0.1% |
| `s3_04494_00994_01494_512` | 256 | 32.59 | 36.2 | 34.8 | +6.8% | +5.5% | −3.9% | 85 → 72 → 83 | 0.235 → 0.086 → 0.165 | 25 → 49 → 25 | −0.2% |

Three-part cells read main → trim → repaired. "−0.0%" is a change smaller than 0.05% in either direction.

**Over the eight Scroll-3 cubes**

| | main | trim | repaired |
|---|---|---|---|
| face crossings whole / broken / lost | 853 / 279 / 172 | 884 / 142 / 278 | 958 / 168 / 178 |
| merges, τ = 2, summed | 439 | 386 | 433 |
| merges, τ = 4, summed | 1610 | 1483 | 1586 |
| written length beside a same-family copy, median | 0.246 | 0.104 | 0.176 |
| fibers written, summed | 5,236 | 4,469 | 4,943 |
| written length, voxels, summed | 879,004 | 771,968 | 846,568 |
| coverage, τ = 4, median | 0.3287 | 0.3197 | 0.3291 |
| coverage, τ = 2, median | 0.2722 | 0.2624 | 0.2717 |
| precision, τ = 4, median | 0.8865 | 0.8939 | 0.8870 |
| splits, τ = 4, summed | 30,903 | 15,989 | 23,368 |

The face crossings are those of the 1,304 reference fibers that the cube as one block writes across a block face.
**Whole** means one written fiber carries the reference fiber across the face; **broken** means its copies on the two
sides were written as separate fibers; **lost** means no fiber is written there.

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (moderate) | ERLpen at τ = 4, repaired over main, up on at least 7 of 8 Scroll-3 cubes, median gain at least +8% | 8 of 8, median +9.0% | yes |
| P2 (moderate) | lost face crossings on Scroll 3, summed, at most 190 | 178 | yes |
| P3 (low to moderate) | median written-twice share on Scroll 3 at most 0.15 | 0.176 | no |
| P4 (low to moderate) | ERLpen at τ = 4 up over main on at least 15 of the 18 cubes | 18 of 18 | yes |
| P5 (moderate) | coverage at τ = 4 falls less with the repair than with the trim, median over the 18 | +0.1% against the trim's −3.3% | yes |

## Result: Scrolls 1 and 5 (described, not deciding)

Finding 109's ten cubes, which no step of the generator work before finding 109 had used. Four are 512³ in blocks of
256, and six are 256³ in blocks of 128.

| cube | block | ERLpen τ = 4, main | trim | repaired | repaired over main, τ = 4 | τ = 2 | repaired over trim, τ = 4 | merges, τ = 2 | written length beside a same-family copy | face crossings lost | coverage τ = 4, repaired over main |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s1_02494_01494_03994_512` | 256 | 34.31 | 39.99 | 37.93 | +10.6% | +4.3% | −5.2% | 109 → 103 → 109 | 0.309 → 0.174 → 0.249 | 13 → 24 → 13 | +0.6% |
| `s1_08994_02494_03494_512` | 256 | 46.96 | 56.91 | 54.58 | +16.2% | +9.5% | −4.1% | 62 → 60 → 61 | 0.290 → 0.132 → 0.202 | 17 → 32 → 18 | −0.0% |
| `s1_09997_02497_03497_256` | 128 | 39.37 | 52.29 | 44.44 | +12.9% | +13.9% | −15.0% | 5 → 2 → 5 | 0.418 → 0.123 → 0.333 | 3 → 5 → 3 | −0.5% |
| `s5_05497_01997_02997_256` | 128 | 39.91 | 65.31 | 47.7 | +19.5% | +3.6% | −27.0% | 5 → 3 → 5 | 0.504 → 0.235 → 0.416 | 2 → 9 → 2 | +0.1% |
| `s5_05497_02497_02497_256` | 128 | 33.36 | 37.2 | 35.07 | +5.1% | +5.6% | −5.7% | 8 → 7 → 8 | 0.400 → 0.205 → 0.332 | 7 → 6 → 6 | +0.6% |
| `s5_08994_02994_03994_512` | 256 | 43.48 | 48.07 | 47.74 | +9.8% | +2.0% | −0.7% | 38 → 33 → 38 | 0.212 → 0.095 → 0.157 | 8 → 10 → 8 | +0.1% |
| `s5_08997_02497_04997_256` | 128 | 43.35 | 62.09 | 49.66 | +14.6% | +27.5% | −20.0% | 4 → 3 → 3 | 0.429 → 0.110 → 0.340 | 4 → 9 → 4 | −0.0% |
| `s5_11497_05497_03997_256` | 128 | 45.67 | 58.56 | 52.74 | +15.5% | +8.8% | −9.9% | 15 → 14 → 14 | 0.521 → 0.288 → 0.454 | 2 → 12 → 3 | +0.1% |
| `s5_15494_04494_02494_512` | 256 | 22.18 | 23.11 | 23.17 | +4.5% | +5.6% | +0.3% | 68 → 63 → 69 | 0.195 → 0.074 → 0.128 | 20 → 27 → 21 | +0.4% |
| `s5_16997_03497_03997_256` | 128 | 22.22 | 24.95 | 23.84 | +7.3% | +10.4% | −4.4% | 11 → 10 → 10 | 0.417 → 0.164 → 0.310 | 8 → 14 → 8 | +0.2% |

**Over the ten Scroll-1 and -5 cubes**

| | main | trim | repaired |
|---|---|---|---|
| face crossings whole / broken / lost | 573 / 253 / 84 | 615 / 147 / 148 | 638 / 186 / 86 |
| merges, τ = 2, summed | 325 | 298 | 322 |
| merges, τ = 4, summed | 887 | 824 | 872 |
| written length beside a same-family copy, median | 0.409 | 0.148 | 0.321 |
| fibers written, summed | 3,018 | 2,461 | 2,832 |
| written length, voxels, summed | 532,092 | 455,701 | 509,317 |
| coverage, τ = 4, median | 0.4380 | 0.4226 | 0.4375 |
| coverage, τ = 2, median | 0.3048 | 0.2959 | 0.3039 |
| precision, τ = 4, median | 0.9146 | 0.9171 | 0.9132 |
| splits, τ = 4, summed | 22,200 | 11,451 | 17,318 |

**Gains in ERLpen, median (range)**

The last column is the share of the trim's gain over main at τ = 4 that the repair keeps, as a median.

| cubes | trim over main, τ = 4 | repaired over main, τ = 4 | repaired over main, τ = 2 | repaired over trim, τ = 4 | share of the trim's gain kept |
|---|---|---|---|---|---|
| 8 | +12.8% (+3.0% to +23.4%) | +9.0% (+3.6% to +17.3%) | +5.8% (+3.2% to +14.2%) | −3.4% (−6.5% to +0.6%) | 0.72 |
| 10 | +18.9% (+4.2% to +63.6%) | +11.7% (+4.5% to +19.5%) | +7.2% (+2.0% to +27.5%) | −5.4% (−27.0% to +0.3%) | 0.57 |

## What it shows

1. **The review's first regression is gone, to within a few crossings.** The trim as posted lost 106 more face
   crossings than main on Scroll 3 (278 against 172) and 64 more on Scrolls 1 and 5 (148 against 84). The repair loses
   6 and 2 more. Per cube, the repair loses at most 3 crossings more than main, and 1 fewer on three cubes. It also
   carries the most fibers whole across the faces of the three arms: 958 of 1,304 on Scroll 3 (main 853, trim 884).
2. **The second regression is gone as far as coverage can see it.** Coverage at τ = 4 is main's to within 0.7% on all
   eighteen cubes (median +0.1%). The trim was below main on all eighteen (median −3.3%).
3. **The repair keeps about three quarters of the gain on Scroll 3, and somewhat over half on Scrolls 1 and 5.** The
   median ERLpen gain over main at τ = 4 is +9.0% against the trim's +12.8% on Scroll 3, and +11.7% against +18.9% on
   Scrolls 1 and 5. The repair scores below the trim on 7 of 8 and 9 of 10 cubes. The largest losses are on the 256³
   cubes cut in blocks of 128, a size no villa user runs, where the trim's gains were largest.
4. **The gain is fewer breaks, not fewer merges.** Merges are almost main's (433 against 439 at τ = 2 on Scroll 3;
   the trim had 386). Splits at τ = 4 fall by a quarter (30,903 → 23,368), where the trim halved them. The repair
   joins the bent copies that a neighbour holds, and leaves the rest as main does.
5. **More copies are left than predicted (P3 failed).** The written-twice share falls from 0.246 to 0.176 on Scroll 3,
   not to 0.15 or below. The ends the repair keeps are, by construction, ends no neighbouring copy covers closely
   enough, or ends whose trimming would break a join. Some of the length they keep still lies beside a same-family
   fiber. Finding 108's catalogue change, which #2711 does not include, is the measured remedy for that residue.

## Checks made after the result (not registered)

* **The runner's arm is what villa's `generate` does.** The runner fits every block, then trims each block against
  the untrimmed splines of the blocks whose read box meets its own. The repaired `generate` does the same thing in a
  different order: it releases each block once every such block is fitted. Each block's trim depends only on its own
  splines and on those untrimmed neighbours, so the order changes nothing. A simulation of `generate`'s release and
  free bookkeeping, copied from `accc6d59c`, ran on five zone layouts (2×2×2 grids of 128, 256 and 512; 4×2×3 of 512;
  and a 2×3×1 grid of uneven sizes). Every block was released after all its neighbours were fitted, in index order,
  and every held spline set was freed by the end.
* **Previews come later on multi-block zones.** In a 2×2×2 zone, every block's read box meets every other's at the
  centre, so no block is released, and no VC3D preview appears, until the eighth block is fitted. On the 4×2×3 grid,
  at most 17 of the 24 blocks' spline sets are held at once. The splines are point lists, not fields, so the memory
  cost is small, but the live preview is delayed. A one-block zone, VC3D's default, is unchanged.
* **Only the trim differs from villa main.** The #1934 head's `extend/stitch.py`, `catalog.py` and `overlap.py`
  (where `MIN_OVERLAP = 24.0`) are byte-identical to villa main `9c1afbb1b`. The measured `extend/stitch.py`
  (sha256 `62eddc21…`) is `accc6d59c`'s file, and the patch in `repro/fibers/` is `git diff 9c1afbb1b accc6d59c`
  byte for byte.

## Limits

1. **Cached fields from #1934's head**, as findings 106 and 109 used. villa main now fits splines with the native
   `vc_reader`; the stitching and catalogue are villa main's.
2. **Blocks of 256 and 128**, not VC3D's default 512. The 1024³ default-zone case (finding 107) is addendum 1, below.
3. **One hand tracing per cube.** Nothing here measures reading.
4. The written-twice share and the face crossings are this repository's measures, not ScrollGT's.

## Addendum 1: finding 107's 1024³ zone (described)

Registered at 6313e162 (pushed 12:33:11 PST on 11-27), before the zone ran. The run went from 12:33:19 to 13:04:03 PST,
on the CPU at nice 10, in its own systemd user unit. It used finding 107's cached per-block fields and its scan
(sha256 `63865b83…`), so nothing was predicted. Results: `reports/afv_generator_seam_repair_zone.json`.

The gate passed: main and finding 107's zone trim each reproduced finding 107's recorded row exactly.

One 1024³ zone of the Scroll-3 scan, at villa's default `--block-size 512` (8 blocks), centred on the held-out cube
`s3_04494_00994_01494_512`. The zone's three inner faces cross the cube.

| | main | trim | repaired |
|---|---|---|---|
| zone: fibers written | 5,766 | 5,326 | 5,555 |
| zone: written length, voxels | 1,031,976 | 972,804 | 1,009,458 |
| zone: written length beside a same-family copy | 0.120 | 0.052 | 0.078 |
| cube: fibers written inside | 1,052 | 904 | 1,004 |
| cube: written length beside a same-family copy | 0.247 | 0.099 | 0.175 |
| cube: ERLpen, τ = 4 | 35.79 | 41.51 | 39.44 |
| cube: ERLpen, τ = 2 | 15.11 | 15.95 | 15.93 |
| cube: merges, τ = 4 | 300 | 269 | 292 |
| cube: merges, τ = 2 | 92 | 82 | 92 |
| cube: coverage, τ = 4 | 0.4296 | 0.4138 | 0.4323 |
| cube: coverage, τ = 2 | 0.3406 | 0.3273 | 0.3418 |

In the cube, the repair raises ERLpen over main by +10.2% at τ = 4 and +5.4% at τ = 2 (the trim: +16.0% and +5.6%),
with merges at τ = 2 equal to main's and coverage at τ = 4 +0.6% (the trim: −3.7%). Over the zone, the repair
removes 0.62 of the written-twice length the trim removes. The pattern is the one on the eighteen cubes: joins and
coverage stay main's, most of the gain remains, and some seam copies remain.

After the record, villa #2711's local branch gained `53baea280`, which changes only `test_stitch.py`. It adds the
review's two cases at the default block size: main's join of copies at x 100–537 and 507–770, and a 125-voxel trace
only block 0 detects along its face at x 535. Both pass with the repair. With finding 106's trim, the first gives two
fibers and the second loses the trace. The measured `extend/stitch.py` is unchanged.

## Addendum 2: with villa #2434 in both arms (decided)

Registered at afdc78dc (pushed 00:11:19 PST on 11-28), before any run with #2434. The run went from 00:24:01 to
02:13:01 PST on 11-28, on the CPU at nice 10, in its own systemd user unit. It was run by the commands that
`repro/fibers/run_afv_generator_seam_repair_after_2434.sh` records. Results:
`reports/afv_generator_seam_repair_after_2434.json`, written once by the runner's record step.

villa merged #2434 (joins at a shared end point, `22570d2bf`) on 11-25, after finding 140's base `9c1afbb1b`. It
changes the catalogue, `cleanup.cut_sharp_joins` and `stitch._gap_ranges`, and both arms run through all three.
Inputs:
* #1934's head package with #2434's diff applied (`repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch`,
  sha256 `d4f47ea8…`). Its four changed files are `cleanup.py` (`8a488f15…`), `extend/catalog.py` (`5310073b…`),
  `extend/expander.py` (`b575b5d7…`) and `extend/stitch.py` (`ddd4cfd9…`). The last three are byte-identical to
  villa `ee9198c85`'s.
* The repaired trim, from `extend/stitch.py` at #2711's head `8a7f76803` (sha256 `60d4bc10…`).
* Finding 140's cached fields, blocks and scoring.

The gates passed. The first Scroll-3 cube (`s3_00994_00494_01994_512`) ran again as finding 140 ran it, and main,
trim and repaired each reproduced its recorded row (ERLpen at τ = 4 37.67, 46.5 and 44.18). Before each of the
nineteen runs (the eighteen cubes and the zone), the package and the repaired file had their registered sha256, and
the loaded stitcher chained two splines that meet at one shared end point into one fiber, #2434's own test case.

**Decision `GAIN_HOLDS_AFTER_2434`.** On Scroll 3, with #2434 in both arms, ERLpen at τ = 4 rose over main on 8 of 8
cubes, by a median +9.0%, and 178 crossings were lost against main's 172 (the line: 190). By the registered rule, the
"figures predate #2434" caveat can come off #2711, with these numbers. Editing the PR body or telling the review is
the owner's decision.

**#2434 changed 4 of the eighteen cubes, none by more than 0.34% in ERLpen at τ = 4.** On the other fourteen, both arms' rows equal
finding 140's in every field. No face crossing changed on any cube.

| cube | ERLpen τ = 4, main: finding 140 → with #2434 | fibers written, main | ERLpen τ = 4, repaired | fibers written, repaired | repaired over main, τ = 4 |
|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.67 → 37.72 (+0.13%) | 639 → 640 | 44.18 → 44.23 (+0.11%) | 592 → 593 | +17.3% → +17.3% |
| `s3_00994_02494_01494_512` | 29.72 → 29.82 (+0.34%) | 786 → 786 | 32.25 → 32.36 (+0.34%) | 745 → 745 | +8.5% → +8.5% |
| `s1_02494_01494_03994_512` | 34.31 → 34.31 (+0.00%) | 707 → 708 | 37.93 → 37.93 (+0.00%) | 675 → 676 | +10.6% → +10.6% |
| `s1_08994_02494_03494_512` | 46.96 → 46.86 (−0.21%) | 748 → 747 | 54.58 → 54.48 (−0.18%) | 689 → 688 | +16.2% → +16.3% |

Per cube, the repair's gain over main moved by under 0.04 percentage points.

**The figures villa #2711 quotes, before and with #2434**

These are the figures #2711's body gives for main and the repair. The first version's figures, which it quotes for
comparison, were not measured again.

| figure, as #2711 quotes it | finding 140 | with #2434 | |
|---|---|---|---|
| zone: written-twice share | 0.120 → 0.078 | 0.120 → 0.078 | same |
| zone: fibers written | 5,766 → 5,555 | 5,770 → 5,559 | moved |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | +10.2% and +5.4% | +10.2% and +5.4% | same |
| zone's cube: merges, τ = 2 | 92 → 92 | 92 → 92 | same |
| zone's cube: coverage, τ = 4 | +0.6% | +0.6% | same |
| Scroll 3: ERLpen gain, τ = 4 | +9.0% (+3.6% to +17.3%), up on 8 of 8 | +9.0% (+3.6% to +17.3%), up on 8 of 8 | same |
| Scroll 3: ERLpen gain, τ = 2 | +5.8% (+3.2% to +14.2%), up on 8 of 8 | +5.8% (+3.2% to +14.2%), up on 8 of 8 | same |
| Scroll 3: merges, τ = 2, summed | 439 → 433 | 439 → 433 | same |
| Scroll 3: written-twice share, median | 0.246 → 0.176 | 0.246 → 0.176 | same |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 → 958 / 168 / 178 | 853 / 279 / 172 → 958 / 168 / 178 | same |
| Scroll 3: coverage, τ = 4, median | 0.3287 → 0.3291 | 0.3290 → 0.3294 | moved |
| Scroll 3: fibers written, summed | 5,236 → 4,943 | 5,237 → 4,944 | moved |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | +10.2% (+4.5% to +16.2%), up on 4 of 4 | +10.2% (+4.5% to +16.3%), up on 4 of 4 | moved |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | +5.0% | +5.0% | same |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 277 → 277 | 278 → 278 | moved |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 → 0.180 | 0.251 → 0.180 | same |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | +11.7% (+4.5% to +19.5%), up on 10 of 10 | +11.7% (+4.5% to +19.5%), up on 10 of 10 | same |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | +7.2% | +7.2% | same |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 325 → 322 | 326 → 323 | moved |
| Scrolls 1 and 5, all ten: face crossings lost | 84 → 86 | 84 → 86 | same |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | 0.6% | 0.6% | same |
| all eighteen: most crossings lost beyond main's, per cube | 3 | 3 | same |

#2711 says coverage is main's "to within 0.7%" on the ten cubes; the largest change is 0.6% in both runs.

Of the 22 figures, 16 are the same at the precision #2711 quotes. Of the six that moved:
* three summed counts rose by 1 in both arms: Scroll 3's fibers written, and merges at τ = 2 on the four 512³ cubes
  and on all ten;
* the zone writes 4 more fibers in each arm;
* Scroll 3's median coverage at τ = 4 rose by 0.00025 in each arm (the table's four-place values differ by 0.0003);
* the top of the four 512³ cubes' range crossed a rounding boundary (`s1_08994_02494_03494_512`: +16.23% → +16.26%).

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (moderate to high) | `GAIN_HOLDS_AFTER_2434` | `GAIN_HOLDS_AFTER_2434` | yes |
| P2 (moderate) | median gain at τ = 4 on Scroll 3 within 2 percentage points of finding 140's +9.0% | +9.0% (finding 140: +9.0%) | yes |
| P3 (low to moderate) | #2434 moves main's ERLpen at τ = 4 by under 2% at the median over the eight Scroll-3 cubes | +0.0%; 6 of 8 unchanged, the largest +0.34% | yes |
| P4 (moderate) | the zone's written-twice share with the repaired trim at most 0.09 | 0.078 | yes |

**What it shows**
1. **On these cubes, #2434 leaves the repair's gain where it was.** P1's reason was that #2434 joins pieces whose
   ends coincide, while the trim acts on copies that overlap. With #2434, the repair's gain over main moves by under
   0.04 percentage points on every cube. The record does not count the joins #2434 made, so why it touches only four cubes is not measured here. The
   gate shows its join was live in every run.
2. **#2711's figures for main and the repair stand.** Sixteen are unchanged. The six that move change by 1 to 4 in a
   count, or by under 0.0004 in a share or a gain. None of the six bears on a conclusion #2711 draws.

**Limits**
1. The trim as first posted (finding 106) was not run again, so the first version's figures still predate #2434.
2. Finding 140's limits otherwise: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), and one
   hand tracing per cube. #2434's `expander.py` change runs only with `--extend`, which no arm uses.

## Addendum 3: the outcome-checked trim (decided)

Registered at c2f4ce05 (pushed 11:56:11 PST on 11-29), before any run of the checked trim on data. The run went from
11:56:21 to 14:53:11 PST on 11-29, on the CPU at nice 10, in its own systemd user unit. It was run by the commands that
`repro/fibers/run_afv_generator_seam_outcome_check.sh` records. Results: `reports/afv_generator_seam_outcome_check.json`,
written once by the runner's record step.

villa's review found six more zones where #2711's head `8a7f76803` writes less than main. The checked trim, on the
owner's villa branch `fiber-trim-outcome-check` at `c8c642293` (not pushed), proposes the head's trims for every block
at once and stitches the zone. It keeps the trims only if every fiber main writes lies within 3 voxels of one written
fiber. Where fibers fail, it restores the trims near them and stitches again. Inputs:
* Addendum 2's package: #1934's head with #2434's diff, behind addendum 2's package gate.
* #2711's head: `extend/stitch.py` at `8a7f76803` (sha256 `60d4bc10…`).
* The checked trim: `extend/stitch.py` at `c8c642293` (sha256 `6f73a0f5…`). It is the head's file with
  `repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch` applied.
* Finding 140's cached fields, blocks and scoring.

The gates passed on all nineteen runs (the eighteen cubes and the zone): main and #2711's head each reproduced addendum 2's row exactly, and the checked arm's own stitch of main wrote main's fibers exactly.

**Decision `CHECKED_KEEPS_THE_GAIN`.** With the checked trim, no fiber main writes was uncovered on any of the eighteen
cubes or the zone. On Scroll 3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +6.3% (the line: +6%), and
155 crossings were lost against main's 172 (the line: 190). By the registered rule, "the numbers go to the owner with
`c8c642293`. Pushing it to #2711 and replying to the review are the owner's decisions."

The margin is thin. The median (+6.28%) cleared the +6% line by 0.28 percentage points. On Scrolls 1 and 5 (described,
not deciding), the median was +5.7%, under the line, and one cube of ten fell.

**#2711's head leaves fibers main writes uncovered on every cube; the checked trim leaves none.** These counts were
made separately from `trim_zone`'s own check. A fiber main writes is uncovered when no single written fiber of its family
lies within 3 voxels of all of it.

| set | main's fibers | uncovered with #2711's head | cubes with any | their share of main's written length | farthest part from the nearest single fiber: ≤4 / ≤6 / ≤10 / >10 voxels / none within 10 | uncovered with the checked trim |
|---|---|---|---|---|---|---|
| Scroll 3 | 5,237 | 319 | 8 of 8 | 6.7% | 57 / 53 / 30 / 166 / 13 | 0 |
| Scrolls 1 and 5 | 3,018 | 224 | 10 of 10 | 8.0% | 35 / 35 / 29 / 122 / 3 | 0 |
| the zone | 5,770 | 150 | 1 of 1 | 2.9% | 41 / 21 / 17 / 64 / 7 | 0 |

179 of Scroll 3's 319 lie more than 10 voxels from the nearest single fiber of the head's, or have none within 10. The
review's cases are not confined to its six test zones. The head's coverage at τ = 4 barely moved (median +0.1% on
Scroll 3), so most of what it loses is probably continuity: a fiber of main's written in pieces, or a copy's tail
dropped where another fiber covers it. The record does not separate these.

**Per cube, the checked trim beside #2711's head**

| cube | ERLpen τ = 4: main | #2711's head (over main) | checked (over main) | main's fibers uncovered: head / checked | fibers failing `trim_zone`'s check, each round | written-twice share: main / head / checked | crossings lost: main / head / checked | seconds: main / checked |
|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.72 | 44.23 (+17.3%) | 42.47 (+12.6%) | 57 / 0 | 57, 0 | 0.247 / 0.159 / 0.198 | 29 / 30 / 26 | 59.5 / 102.8 |
| `s3_00994_01994_00494_512` | 33.3 | 37.22 (+11.8%) | 36.62 (+10.0%) | 34 / 0 | 34, 0 | 0.217 / 0.143 / 0.164 | 28 / 30 / 25 | 61.7 / 96.0 |
| `s3_00994_02494_01494_512` | 29.82 | 32.36 (+8.5%) | 31.54 (+5.8%) | 47 / 0 | 47, 0 | 0.245 / 0.187 / 0.210 | 18 / 18 / 16 | 66.6 / 106.8 |
| `s3_01994_01494_00994_512` | 33.18 | 38.22 (+15.2%) | 36.02 (+8.6%) | 36 / 0 | 36, 0 | 0.286 / 0.205 / 0.243 | 18 / 20 / 17 | 53.5 / 77.1 |
| `s3_01994_01994_01494_512` | 36.71 | 38.04 (+3.6%) | 38.0 (+3.5%) | 14 / 0 | 14, 0 | 0.175 / 0.137 / 0.147 | 15 / 14 / 14 | 56.0 / 75.3 |
| `s3_02994_02494_01994_512` | 51.89 | 56.78 (+9.4%) | 55.22 (+6.4%) | 45 / 0 | 45, 0 | 0.293 / 0.224 / 0.243 | 26 / 25 / 23 | 67.7 / 113.6 |
| `s3_03494_01494_00494_512` | 25.2 | 26.24 (+4.1%) | 26.09 (+3.5%) | 46 / 0 | 46, 0 | 0.249 / 0.210 / 0.222 | 13 / 16 / 11 | 61.5 / 96.0 |
| `s3_04494_00994_01494_512` | 32.59 | 34.8 (+6.8%) | 34.59 (+6.1%) | 40 / 0 | 40, 0 | 0.235 / 0.165 / 0.186 | 25 / 25 / 23 | 68.7 / 99.8 |
| `s1_02494_01494_03994_512` | 34.31 | 37.93 (+10.6%) | 36.43 (+6.2%) | 45 / 0 | 45, 1, 0 | 0.309 / 0.249 / 0.275 | 13 / 13 / 11 | 57.6 / 102.3 |
| `s1_08994_02494_03494_512` | 46.86 | 54.48 (+16.3%) | 51.72 (+10.4%) | 57 / 0 | 57, 0 | 0.290 / 0.202 / 0.239 | 17 / 18 / 16 | 58.4 / 88.2 |
| `s1_09997_02497_03497_256` | 39.37 | 44.44 (+12.9%) | 41.0 (+4.1%) | 11 / 0 | 11, 0 | 0.418 / 0.333 / 0.376 | 3 / 3 / 3 | 10.8 / 15.4 |
| `s5_05497_01997_02997_256` | 39.91 | 47.7 (+19.5%) | 45.17 (+13.2%) | 14 / 0 | 14, 0 | 0.504 / 0.416 / 0.460 | 2 / 2 / 2 | 10.6 / 16.5 |
| `s5_05497_02497_02497_256` | 33.36 | 35.07 (+5.1%) | 33.76 (+1.2%) | 17 / 0 | 17, 0 | 0.400 / 0.332 / 0.361 | 7 / 6 / 6 | 10.7 / 15.6 |
| `s5_08994_02994_03994_512` | 43.48 | 47.74 (+9.8%) | 45.79 (+5.3%) | 15 / 0 | 15, 0 | 0.212 / 0.157 / 0.177 | 8 / 8 / 6 | 49.9 / 62.2 |
| `s5_08997_02497_04997_256` | 43.35 | 49.66 (+14.6%) | 49.16 (+13.4%) | 11 / 0 | 11, 0 | 0.429 / 0.340 / 0.379 | 4 / 4 / 4 | 11.0 / 16.2 |
| `s5_11497_05497_03997_256` | 45.67 | 52.74 (+15.5%) | 52.2 (+14.3%) | 14 / 0 | 14, 0 | 0.521 / 0.454 / 0.465 | 2 / 3 / 2 | 12.5 / 21.1 |
| `s5_15494_04494_02494_512` | 22.18 | 23.17 (+4.5%) | 22.77 (+2.7%) | 30 / 0 | 30, 0 | 0.195 / 0.128 / 0.148 | 20 / 21 / 18 | 59.0 / 95.6 |
| `s5_16997_03497_03997_256` | 22.22 | 23.84 (+7.3%) | 22.16 (−0.3%) | 10 / 0 | 10, 0 | 0.417 / 0.310 / 0.371 | 8 / 8 / 8 | 11.6 / 17.7 |

On the zone, the number of failing fibers fell over three rounds: the zone took 150, 1, 0. The checked arm ran 821.4 s
against main's 499.1 s.

**The figures villa #2711 quotes, with the checked trim**

The head's column is addendum 2's figure. Its rows are addendum 2's on every cube and on the zone.

| figure, as #2711 quotes it | main | #2711's head | checked |
|---|---|---|---|
| zone: written-twice share | 0.120 | 0.078 | 0.090 |
| zone: fibers written | 5,770 | 5,559 | 5,615 |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | — | +10.2% and +5.4% | +7.6% and +3.4% |
| zone's cube: merges, τ = 2 | 92 | 92 | 92 |
| zone's cube: coverage, τ = 4 | — | +0.6% | +0.7% |
| Scroll 3: ERLpen gain, τ = 4 | — | +9.0% (+3.6% to +17.3%), up on 8 of 8 | +6.3% (+3.5% to +12.6%), up on 8 of 8 |
| Scroll 3: ERLpen gain, τ = 2 | — | +5.8% (+3.2% to +14.2%), up on 8 of 8 | +3.8% (+3.1% to +12.1%), up on 8 of 8 |
| Scroll 3: merges, τ = 2, summed | 439 | 433 | 438 |
| Scroll 3: written-twice share, median | 0.246 | 0.176 | 0.204 |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 | 958 / 168 / 178 | 992 / 157 / 155 |
| Scroll 3: coverage, τ = 4, median | 0.3290 | 0.3294 | 0.3316 |
| Scroll 3: fibers written, summed | 5,237 | 4,944 | 5,045 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | — | +10.2% (+4.5% to +16.3%), up on 4 of 4 | +5.7% (+2.7% to +10.4%), up on 4 of 4 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | — | +5.0% | +2.9% |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 278 | 278 | 280 |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 | 0.180 | 0.208 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | — | +11.7% (+4.5% to +19.5%), up on 10 of 10 | +5.7% (−0.3% to +14.3%), up on 9 of 10 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | — | +7.2% | +4.9% |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 326 | 323 | 326 |
| Scrolls 1 and 5, all ten: face crossings lost | 84 | 86 | 76 |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | — | 0.6% | 1.3% |
| all eighteen: most crossings lost beyond main's, per cube | — | 3 | 0 |

The checked trim's largest coverage change on the ten is a rise. Its coverage rose on every cube.

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (high) | with the checked trim, no fiber main writes is uncovered anywhere | 0 on the eighteen cubes and the zone | yes |
| P2 (moderate) | with #2711's head, at least one is uncovered on at least 6 of the 8 Scroll-3 cubes | 8 of 8 (319 fibers) | yes |
| P3 (low to moderate) | the trims stand on at least 16 of the 18 cubes | 18 of 18 | yes |
| P4 (low) | `CHECKED_PARTLY`, with the median gain at τ = 4 on Scroll 3 between +3% and the head's +9.0% | `CHECKED_KEEPS_THE_GAIN`, +6.3% | no |
| P5 (moderate) | the median written-twice share on Scroll 3 with the checked trim between the head's 0.176 and main's 0.246 | 0.204 | yes |
| P6 (moderate) | the checked trim takes at most twice main's time at the median over the eighteen cubes | 1.54× | yes |

P4 failed on the verdict. The median fell inside the predicted range but above the +6% line, which the prediction did
not expect it to reach.

**What it shows**
1. **The check holds on real data.** With the checked trim, no fiber main writes was uncovered on any of the nineteen
   runs, by a count made separately from `trim_zone`'s. The trims stood on all eighteen cubes and on the zone. Every first
   round failed (10 to 57 fibers a cube). Restoring the trims near those fibers settled seventeen cubes in one more
   round, and `s1_02494_01494_03994_512` and the zone in two.
2. **The concern written before the data held in part: restoring trims gives back joins.** Per cube, the checked trim
   keeps a median 0.79 of the head's gain (0.56 to 0.97) on Scroll 3, and 0.59 of the head's gain (−0.04 to 0.92) on
   Scrolls 1 and 5. On `s5_16997_03497_03997_256` the gain is gone (−0.3%; the head: +7.3%).
3. **It loses fewer face crossings than main, and covers more.** The checked trim lost fewer crossings than main on 8 of
   8 Scroll-3 cubes and on 5 of 10 on Scrolls 1 and 5 (as many on the other five), and more on none. The head lost
   more than main on 4 of 8 and on 3 of 10. On Scroll 3 the checked trim broke 157 crossings against the head's 168
   and main's 279, and its coverage at τ = 4 rose over main's on 8 of 8 and on 10 of 10.
4. **It takes about half again main's time.** The checked arm took 1.54 times main's at the median (1.25 to 1.78)
   over the eighteen cubes, and 1.65 times on the zone.

**Checks made after the result (not registered)**
1. `trim_zone` counts the fibers failing its check in its first round. That count equalled the registered count for
   #2711's head on all nineteen runs (10 to 57 a cube, 150 on the zone). The first round stitches every block with all
   of `trim_cut_ends`' trims at once. `trim_zone`'s check samples both fibers every 0.5 voxels and measures to the
   samples. The registered count samples main's fiber every 0.25 voxels and measures exact distance to the other
   fiber's segments. The two implementations agree on the count, but the fibers were not compared one by one.

**Limits**
1. Addendum 2's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), and one hand tracing per
   cube.
2. The verdict's margin is 0.28 percentage points, on eight cubes.
3. Which trims `trim_zone` restored, and why each was blamed, was not recorded. The cost of the restores is measured
   as a share of the gain; their cause is not.
4. The previews `generate` writes while it runs are main's at `c8c642293`, and they are not measured.

## Addendum 4: the joins-only trim (decided)

Registered at 2a8952b3 (committed 20:02 PST on 11-29), before any run of the joins-only trim on data. The run went from
02:12:21 to 05:52:30 PST on 11-30, on the CPU at nice 10, in its own systemd user unit, after finding 141's run had
stopped. It was run by the commands that `repro/fibers/run_afv_generator_seam_joins.sh` records. Results:
`reports/afv_generator_seam_joins.json`, written once by the runner's record step.

villa's review of `c8c642293` (2026-11-30) found two more ways it writes less than main: a distinct trace 2.83 voxels
away counted as the cover of a trimmed-away one, and `--extend` losing a continuation because the check ran before
the extension. The joins-only trim, on the owner's villa branch `fiber-trim-outcome-check` at `a18fa07c1` (not
pushed), checks the fibers the CLI finally writes, and lets one written fiber cover two of main's only when each
reaches 16 voxels past the other along it, as a seam join does. Inputs:
* Addendum 2's package: #1934's head with #2434's diff, behind addendum 2's package gate.
* The checked trim: `extend/stitch.py` at `c8c642293` (sha256 `6f73a0f5…`).
* The joins-only trim: `extend/stitch.py` at `a18fa07c1` (sha256 `2b184716…`). It is `c8c642293`'s file with the
  `stitch.py` part of `repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch` applied.
* Finding 140's cached fields, blocks and scoring.

The gates passed on all nineteen runs: main and the checked trim each reproduced addendum 3's row exactly, and both
trims' own stitches of main wrote main's fibers exactly.

**Decision `JOINS_PARTLY`.** With the joins-only trim, no fiber main writes was lost or absorbed on any of the eighteen
cubes or the zone. On Scroll 3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +4.0% (the line for
keeping the gain: +6%; for losing it: +3%), and 155 crossings were lost against main's 172 (the line: 190). By the
registered rule, "the numbers go to the owner with `a18fa07c1`. Pushing it to #2711 and replying to the review are the
owner's decisions."

**Each review round has cost part of the gain.** On Scroll 3, all with #2434, against the same main:

| trim | ERLpen gain, τ = 4, median (range) | face crossings lost (main: 172) | written-twice share, median (main: 0.246) | main's fibers not kept, by the count of its addendum |
|---|---|---|---|---|
| #2711's head `8a7f76803` (addendum 2) | +9.0% (+3.6% to +17.3%) | 178 | 0.176 | 319 uncovered |
| checked, `c8c642293` (addendum 3) | +6.3% (+3.5% to +12.6%) | 155 | 0.204 | 0 uncovered; 275 absorbed |
| joins only, `a18fa07c1` (this addendum) | +4.0% (+2.3% to +8.0%) | 155 | 0.231 | 0 lost or absorbed |

The checked trim's 275 absorbed fibers were counted in this run, by this addendum's measure.

**Per cube, the joins-only trim beside the checked trim**

| cube | ERLpen τ = 4: main | checked (over main) | joins only (over main) | main's fibers absorbed: checked / joins only | fibers failing `trim_zone`'s check (joins only), each round | written-twice share: main / checked / joins only | crossings lost: main / checked / joins only | seconds: main / joins only |
|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.72 | 42.47 (+12.6%) | 40.17 (+6.5%) | 36 / 0 | 97, 0 | 0.247 / 0.198 / 0.230 | 29 / 26 / 26 | 61.6 / 97.4 |
| `s3_00994_01994_00494_512` | 33.3 | 36.62 (+10.0%) | 35.97 (+8.0%) | 32 / 0 | 66, 0 | 0.217 / 0.164 / 0.189 | 28 / 25 / 25 | 61.6 / 93.8 |
| `s3_00994_02494_01494_512` | 29.82 | 31.54 (+5.8%) | 30.82 (+3.4%) | 34 / 0 | 81, 0 | 0.245 / 0.210 / 0.233 | 18 / 16 / 16 | 65.5 / 101.9 |
| `s3_01994_01494_00994_512` | 33.18 | 36.02 (+8.6%) | 35.15 (+5.9%) | 20 / 0 | 56, 0 | 0.286 / 0.243 / 0.264 | 18 / 17 / 17 | 61.3 / 78.9 |
| `s3_01994_01994_01494_512` | 36.71 | 38.0 (+3.5%) | 37.57 (+2.3%) | 20 / 0 | 36, 0 | 0.175 / 0.147 / 0.168 | 15 / 14 / 14 | 55.6 / 72.0 |
| `s3_02994_02494_01994_512` | 51.89 | 55.22 (+6.4%) | 54.32 (+4.7%) | 71 / 0 | 119, 0 | 0.293 / 0.243 / 0.271 | 26 / 23 / 23 | 64.6 / 100.5 |
| `s3_03494_01494_00494_512` | 25.2 | 26.09 (+3.5%) | 25.85 (+2.6%) | 24 / 0 | 70, 0 | 0.249 / 0.222 / 0.234 | 13 / 11 / 11 | 60.3 / 90.0 |
| `s3_04494_00994_01494_512` | 32.59 | 34.59 (+6.1%) | 33.68 (+3.3%) | 38 / 0 | 78, 0 | 0.235 / 0.186 / 0.220 | 25 / 23 / 23 | 67.5 / 107.3 |
| `s1_02494_01494_03994_512` | 34.31 | 36.43 (+6.2%) | 34.93 (+1.8%) | 42 / 0 | 93, 1, 0 | 0.309 / 0.275 / 0.299 | 13 / 11 / 11 | 64.8 / 97.1 |
| `s1_08994_02494_03494_512` | 46.86 | 51.72 (+10.4%) | 49.4 (+5.4%) | 61 / 0 | 124, 0 | 0.290 / 0.239 / 0.273 | 17 / 16 / 16 | 57.6 / 84.4 |
| `s1_09997_02497_03497_256` | 39.37 | 41.0 (+4.1%) | 39.88 (+1.3%) | 6 / 0 | 17, 0 | 0.418 / 0.376 / 0.404 | 3 / 3 / 3 | 10.1 / 15.1 |
| `s5_05497_01997_02997_256` | 39.91 | 45.17 (+13.2%) | 42.6 (+6.7%) | 8 / 0 | 24, 0 | 0.504 / 0.460 / 0.487 | 2 / 2 / 2 | 10.6 / 15.5 |
| `s5_05497_02497_02497_256` | 33.36 | 33.76 (+1.2%) | 33.09 (−0.8%) | 8 / 0 | 25, 0 | 0.400 / 0.361 / 0.390 | 7 / 6 / 6 | 10.6 / 15.3 |
| `s5_08994_02994_03994_512` | 43.48 | 45.79 (+5.3%) | 44.58 (+2.5%) | 18 / 0 | 35, 0 | 0.212 / 0.177 / 0.199 | 8 / 6 / 6 | 51.6 / 72.2 |
| `s5_08997_02497_04997_256` | 43.35 | 49.16 (+13.4%) | 47.58 (+9.8%) | 8 / 0 | 19, 0 | 0.429 / 0.379 / 0.404 | 4 / 4 / 4 | 10.3 / 16.0 |
| `s5_11497_05497_03997_256` | 45.67 | 52.2 (+14.3%) | 48.4 (+6.0%) | 14 / 0 | 28, 0 | 0.521 / 0.465 / 0.503 | 2 / 2 / 2 | 13.4 / 20.5 |
| `s5_15494_04494_02494_512` | 22.18 | 22.77 (+2.7%) | 21.96 (−1.0%) | 38 / 0 | 68, 0 | 0.195 / 0.148 / 0.186 | 20 / 18 / 18 | 55.5 / 74.4 |
| `s5_16997_03497_03997_256` | 22.22 | 22.16 (−0.3%) | 22.39 (+0.8%) | 6 / 0 | 16, 0 | 0.417 / 0.371 / 0.398 | 8 / 8 / 8 | 11.2 / 17.2 |

On the zone, the joins-only trim's failing fibers went 338, 1, 0 over three rounds (the checked trim's: 150, 1, 0), the
checked trim absorbed 180 of main's 5,770 fibers and the joins-only trim none, and the joins-only arm ran 795.1 s
against main's 486.5 s.

**The figures villa #2711 quotes, with the joins-only trim**

The checked trim's column is addendum 3's: its rows are addendum 3's on every cube and on the zone.

| figure, as #2711 quotes it | main | checked | joins only |
|---|---|---|---|
| zone: written-twice share | 0.120 | 0.090 | 0.106 |
| zone: fibers written | 5,770 | 5,615 | 5,683 |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | — | +7.6% and +3.4% | +4.2% and +1.5% |
| zone's cube: merges, τ = 2 | 92 | 92 | 93 |
| zone's cube: coverage, τ = 4 | — | +0.7% | +0.7% |
| Scroll 3: ERLpen gain, τ = 4 | — | +6.3% (+3.5% to +12.6%), up on 8 of 8 | +4.0% (+2.3% to +8.0%), up on 8 of 8 |
| Scroll 3: ERLpen gain, τ = 2 | — | +3.8% (+3.1% to +12.1%), up on 8 of 8 | +2.3% (+0.6% to +9.4%), up on 8 of 8 |
| Scroll 3: merges, τ = 2, summed | 439 | 438 | 444 |
| Scroll 3: written-twice share, median | 0.246 | 0.204 | 0.231 |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 | 992 / 157 / 155 | 988 / 161 / 155 |
| Scroll 3: coverage, τ = 4, median | 0.3290 | 0.3316 | 0.3315 |
| Scroll 3: fibers written, summed | 5,237 | 5,045 | 5,136 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | — | +5.7% (+2.7% to +10.4%), up on 4 of 4 | +2.2% (−1.0% to +5.4%), up on 3 of 4 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | — | +2.9% | +0.8% |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 278 | 280 | 282 |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 | 0.208 | 0.236 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | — | +5.7% (−0.3% to +14.3%), up on 9 of 10 | +2.2% (−1.0% to +9.8%), up on 8 of 10 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | — | +4.9% | +1.3% |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 326 | 326 | 329 |
| Scrolls 1 and 5, all ten: face crossings lost | 84 | 76 | 76 |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | — | 1.3% | 1.1% |
| all eighteen: most crossings lost beyond main's, per cube | — | 0 | 0 |

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (high) | with the joins-only trim, no fiber main writes is lost or absorbed anywhere | 0 on the eighteen cubes and the zone | yes |
| P2 (moderate) | with the checked trim, at least one fiber main writes is absorbed on at least one of the eighteen cubes or the zone | 18 of 18 cubes and the zone (664 fibers) | yes |
| P3 (low) | `JOINS_PARTLY`, with the median gain at τ = 4 on Scroll 3 between +3% and the checked trim's +6.3% | `JOINS_PARTLY`, +4.0% | yes |
| P4 (moderate) | the joins-only trim takes at most twice main's time at the median over the eighteen cubes | 1.50× | yes |

**What it shows**
1. **The joins-only check holds on real data.** No fiber main writes was lost or absorbed on any of the nineteen
   runs, by a count made separately from `trim_zone`'s. The trims stood on all eighteen cubes and on the zone. Its
   first rounds failed more fibers than the checked trim's (16 to 124 a cube against 10 to 57, and 338 on the zone
   against 150), since it also refuses absorption. Restoring the trims near them settled seventeen cubes in one more
   round, and `s1_02494_01494_03994_512` and the zone in two.
2. **The concern written before the data held: refusing absorption gives back joins.** Per cube, the joins-only trim
   keeps a median 0.68 of the checked trim's gain on Scroll 3 (0.52 to 0.80). On Scrolls 1 and 5 its median is +2.2%
   against the checked trim's +5.7%, and two cubes fell (−0.8% and −1.0%); on `s5_16997_03497_03997_256`, where the
   checked trim fell, it rose (+0.8%). Its written-twice share on Scroll 3 (median 0.231) is nearer main's (0.246) than
   the checked trim's (0.204).
3. **The checked trim's absorptions are common, and this count cannot say whether they are losses.** It absorbed 275
   of main's fibers on Scroll 3 (20 to 71 a cube), 209 on Scrolls 1 and 5 (every cube) and 180 on the zone. The count
   cannot tell a second copy of one fiber, folded into the first (the join the concern calls legitimate), from a
   distinct trace folded into a neighbour (the review's loss). The scoring does not show many distinct traces being
   merged: summed over Scroll 3, merges at τ = 2 were 439 for main, 438 for the checked trim and 444 for the
   joins-only trim. The hand tracing covers only part of each cube, so this is a hint, not a test.
4. **It loses exactly the checked trim's face crossings, and covers as much.** On every one of the eighteen cubes the
   joins-only trim lost as many crossings as the checked trim: fewer than main on 8 of 8 Scroll-3 cubes and on 5 of 10
   on Scrolls 1 and 5, and more on none. Its coverage at τ = 4 rose over main's on 8 of 8 and on 10 of 10.
5. **It costs what the checked trim costs.** The joins-only arm took 1.50 times main's time at the median (1.29 to
   1.59) over the eighteen cubes, 0.97 times the checked trim's, and 1.63 times main's on the zone.

**Checks made outside the run (not registered)**
1. **The review's 128-voxel case, rebuilt.** The registration's limits say it could not be rebuilt from the review's
   description. After registration it was: a straight trace in two blocks, and in one of them a longer trace that
   follows its course before diverging. On `c8c642293`'s own code the trim writes one fiber where main writes two in
   48 of 72 layout variants; on `a18fa07c1`, in none. It is a test on the branch (`6be48f2ea`, local, not pushed).
2. **The fuzz count, on `c8c642293`'s own code.** The registration's 28 of 1,500 random seams with an absorbed fiber
   was counted with `a18fa07c1`'s code and the absorption rule switched off. Run on a checkout of `c8c642293` itself,
   with the same seeds, the count is 28 again.

**Limits**
1. Addendum 3's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), and one hand tracing per
   cube.
2. `--extend` was not run. The extension case rests on the branch's test, which stands in for the extension.
3. Whether the checked trim's 664 absorptions were losses is not measured (point 3 above). If most were second copies
   of one fiber, the joins-only trim gives up about a third of the gain to keep fibers that are duplicates.
4. The gain left is small: a median +4.0% on eight cubes, and +2.2% on Scrolls 1 and 5 with two cubes down.

## Addendum 5: how close distinct annotated fibers run (decided)

Registered at 72b06555 (committed 08:55 PST on 11-30, pushed 08:56), before any spacing was computed. Run once from
08:56:46 to 08:57:16 PST, on the CPU, in its own systemd user unit, by `scripts/afv_generator_annotation_spacing.py run`.
Results: `reports/afv_generator_annotation_spacing.json`. The registration also records a reading of addendum 4's
record made after that addendum's decision and not registered. Read at the annotation's 4-voxel tolerance, the length
the checked trim folded away lay on annotation that its other fibers covered too.

**Decision `ANNOTATED_FIBERS_NEVER_THAT_CLOSE`.** On Scroll 3's eight cubes, 0.22% of the annotated length runs within
3 voxels of a distinct annotated fiber, within 30° of parallel, for 16 voxels or more. The line is 1%. Every cube is
under it: the largest is 0.46% (`s3_03494_01494_00494_512`), and `s3_02994_02494_01994_512` has none.

| set, radius | annotated length (voxels) | alongside a close partner | share | share without near-total pairs | close pairs (near-total) | fibers with a close partner |
|---|---|---|---|---|---|---|
| Scroll 3, r = 3 | 2,061,741 | 4,606 | 0.22% | 0.22% | 59 (0) | 115 of 5,396 |
| Scroll 3, r = 6 | 2,061,741 | 61,999 | 3.01% | 2.79% | 504 (15) | 901 of 5,396 |
| Scrolls 1 and 5, r = 3 | 1,093,277 | 1,615 | 0.15% | 0.15% | 20 (0) | 40 of 3,264 |
| Scrolls 1 and 5, r = 6 | 1,093,277 | 26,040 | 2.38% | 2.25% | 209 (4) | 382 of 3,264 |

| prediction | registered | measured | held |
|---|---|---|---|
| 1 (moderate) | `ANNOTATED_FIBERS_NEVER_THAT_CLOSE` | 0.22% | yes |
| 2 (low) | on Scroll 3, the share at r = 6 is under 5% | 3.01% | yes |
| 3 (low) | fewer than 20 near-total pairs on Scroll 3 | 0 at r = 3, 15 at r = 6 | yes |

**What it shows**
1. **By the annotation's standard, two traces this close are one fiber.** Distinct annotated fibers run within 3
   voxels of each other, nearly parallel, for 16 voxels or more along 0.22% of Scroll 3's annotated length and 0.15% of
   Scrolls 1 and 5's. Where they do, it is never along most of a fiber. No close pair is near-total, and the longest
   approach covers 39% of the shorter fiber on Scroll 3 (196 voxels) and 30% on Scrolls 1 and 5 (131 voxels). The
   review's first case, two traces 2.83 voxels apart along their whole 107 voxels, is by this standard one fiber
   written twice.
2. **The checked trim's folds were copies, as far as the annotation can tell.** That is this addendum's measurement
   together with the reading registered with it. At the annotation's 4-voxel tolerance, the length the checked trim
   folded away lay on annotation its other fibers covered: 0% (0% to 4%) on Scroll 3 and 0% (0% to 3%) on Scrolls 1
   and 5. At 2 voxels the figures are 9% (4% to 14%) and 13% (10% to 17%). So the 2.3 points the joins-only trim gives
   up on Scroll 3 mostly keep second copies of fibers already written.
3. **Within 6 voxels, distinct fibers do run alongside.** That is 3.0% of Scroll 3's annotated length, on 901 of its
   5,396 fibers. Two of main's fibers that are each within 3 voxels of one written fiber can be up to 6 voxels apart.
   So a rule that lets a written fiber absorb whatever lies within 3 voxels of it would fold distinct fibers. The
   registration's consequence names the written fiber as the reference. This measurement says the reference should be
   the other of main's fibers: one may be folded into another only where it lies within 3 voxels of that fiber along
   its whole length.
4. **A correction to addendum 4's point 3.** It says the hand tracing covers only part of each cube. ScrollGT's
   metadata for each of the eight Scroll-3 cubes says that every papyrus fiber in the cube was traced by hand.
   Addendum 4's point stands without that clause: merges at τ = 2 barely moved (439, 438, 444).

**What the verdict does.** By the registration, it gives a reason, not a proof, to offer the review a trim that folds a
copy (refined as in point 3). Writing and offering it is the owner's decision. Any such trim is measured under its own
addendum before it goes anywhere, and nothing was posted from this addendum. `6be48f2ea` (`a18fa07c1` with a test) went
to #2711 on 11-30 with addendum 4's numbers, before this addendum.

**Limits**
1. **What the annotation can show:** one team's hand tracing at 7.91 µm of what they could see.
2. **Fibers, not traces:** this measures how close distinct fibers run, not how the generator writes them. The
   generator could still write one trace that crosses from one fiber to a neighbour 3 voxels away. The 0.22% bounds how
   often there is such a neighbour.
3. **The reading of addendum 4's record is net:** it compares everything the two trims write differently, not the
   folded fibers alone.

## Addendum 6: the fold-copies trim (decided)

Registered at a0e7adfb (committed 09:46 PST on 11-30, pushed 09:48), before any run of the fold-copies trim on data.
The run went from 09:48:19 to 12:40:54 PST on 11-30, on the CPU at nice 10, in its own systemd user unit. It was run
by the commands that `repro/fibers/run_afv_generator_seam_copies.sh` records. Results:
`reports/afv_generator_seam_copies.json`, written once by the runner's record step.

Addendum 5 found that distinct hand-traced fibers almost never run within 3 voxels of each other along their length.
The fold-copies trim, on the owner's villa branch `fiber-trim-fold-copies` at `a82e0db02` (on `6be48f2ea`, not
pushed), is the joins-only trim with one exception. A written fiber may hold one of main's fibers inside another's
span, neither reaching 16 voxels past the other, when the inner one lies within 3 voxels of the other along its whole
length: a second copy of one fiber. Inputs:
* Addendum 2's package: #1934's head with #2434's diff, behind addendum 2's package gate.
* The joins-only trim: `extend/stitch.py` at `a18fa07c1` (sha256 `2b184716…`).
* The fold-copies trim: `extend/stitch.py` at `a82e0db02` (sha256 `2ff4cb05…`). It is `a18fa07c1`'s file with the
  `stitch.py` part of `repro/fibers/villa_fiber_generator_copies_a82e0db02.patch` applied.
* Finding 140's cached fields, blocks and scoring.

The gates passed on all nineteen runs: main and the joins-only trim each reproduced addendum 4's row exactly, and both
trims' own stitches of main wrote main's fibers exactly.

**Decision `COPIES_KEEPS_THE_GAIN`.** With the fold-copies trim, no fiber main writes was lost or absorbed on any of
the eighteen cubes or the zone. On Scroll 3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +6.1% (the
line for keeping the gain: +6%; for losing it: +3%), and 155 crossings were lost against main's 172 (the line: 190).
The median, +6.14%, clears the line by 0.14 points. By the registered rule, "the numbers go to the owner with
`a82e0db02`. Offering it on #2711 is the owner's decision."

**Folding copies gives back what the last round cost.** On Scroll 3, all with #2434, against the same main:

| trim | ERLpen gain, τ = 4, median (range) | face crossings lost (main: 172) | written-twice share, median (main: 0.246) | main's fibers not kept, by the count of its addendum |
|---|---|---|---|---|
| #2711's head `8a7f76803` (addendum 2) | +9.0% (+3.6% to +17.3%) | 178 | 0.176 | 319 uncovered |
| checked, `c8c642293` (addendum 3) | +6.3% (+3.5% to +12.6%) | 155 | 0.204 | 0 uncovered; 275 absorbed |
| joins only, `a18fa07c1` (addendum 4) | +4.0% (+2.3% to +8.0%) | 155 | 0.231 | 0 lost or absorbed |
| fold copies, `a82e0db02` (this addendum) | +6.1% (+3.1% to +12.4%) | 155 | 0.205 | 0 lost or absorbed; 134 folded as copies |

The joins-only trim's row is this run's, and equals addendum 4's. The checked trim's 275 absorbed fibers are
addendum 4's count, which has no copy rule.

**Per cube, the fold-copies trim beside the joins-only and checked trims**

The checked trim's column is addendum 4's record. The share is (fold copies − joins only) / (checked − joins only),
where the checked trim leads.

| cube | ERLpen τ = 4: main | joins only (over main) | fold copies (over main) | checked, addendum 4 (over main) | share of the checked trim's lead reached | main's fibers folded as copies / not kept | fibers failing `trim_zone`'s check (fold copies), each round | written-twice share: main / joins only / fold copies | crossings lost: main / joins only / fold copies | seconds: main / fold copies |
|---|---|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.72 | 40.17 (+6.5%) | 42.4 (+12.4%) | 42.47 (+12.6%) | 0.97 | 17 / 0 | 59, 0 | 0.247 / 0.230 / 0.200 | 29 / 26 / 26 | 61.8 / 94.2 |
| `s3_00994_01994_00494_512` | 33.3 | 35.97 (+8.0%) | 36.6 (+9.9%) | 36.62 (+10.0%) | 0.97 | 15 / 0 | 36, 0 | 0.217 / 0.189 / 0.165 | 28 / 25 / 25 | 60.2 / 89.3 |
| `s3_00994_02494_01494_512` | 29.82 | 30.82 (+3.4%) | 31.54 (+5.8%) | 31.54 (+5.8%) | 1.00 | 18 / 0 | 47, 0 | 0.245 / 0.233 / 0.210 | 18 / 16 / 16 | 64.0 / 98.8 |
| `s3_01994_01494_00994_512` | 33.18 | 35.15 (+5.9%) | 36.02 (+8.6%) | 36.02 (+8.6%) | 1.00 | 10 / 0 | 36, 0 | 0.286 / 0.264 / 0.243 | 18 / 17 / 17 | 53.5 / 74.0 |
| `s3_01994_01994_01494_512` | 36.71 | 37.57 (+2.3%) | 37.83 (+3.1%) | 38.0 (+3.5%) | 0.60 | 9 / 0 | 16, 0 | 0.175 / 0.168 / 0.152 | 15 / 14 / 14 | 53.7 / 70.9 |
| `s3_02994_02494_01994_512` | 51.89 | 54.32 (+4.7%) | 55.06 (+6.1%) | 55.22 (+6.4%) | 0.82 | 35 / 0 | 47, 0 | 0.293 / 0.271 / 0.245 | 26 / 23 / 23 | 64.5 / 98.7 |
| `s3_03494_01494_00494_512` | 25.2 | 25.85 (+2.6%) | 26.09 (+3.5%) | 26.09 (+3.5%) | 1.00 | 12 / 0 | 46, 0 | 0.249 / 0.234 / 0.222 | 13 / 11 / 11 | 59.9 / 88.7 |
| `s3_04494_00994_01494_512` | 32.59 | 33.68 (+3.3%) | 34.6 (+6.2%) | 34.59 (+6.1%) | 1.01 | 18 / 0 | 42, 0 | 0.235 / 0.220 / 0.188 | 25 / 23 / 23 | 62.4 / 94.4 |
| `s1_02494_01494_03994_512` | 34.31 | 34.93 (+1.8%) | 36.43 (+6.2%) | 36.43 (+6.2%) | 1.00 | 21 / 0 | 45, 1, 0 | 0.309 / 0.299 / 0.275 | 13 / 11 / 11 | 56.9 / 94.4 |
| `s1_08994_02494_03494_512` | 46.86 | 49.4 (+5.4%) | 51.06 (+9.0%) | 51.72 (+10.4%) | 0.72 | 29 / 0 | 61, 0 | 0.290 / 0.273 / 0.244 | 17 / 16 / 16 | 61.1 / 84.3 |
| `s1_09997_02497_03497_256` | 39.37 | 39.88 (+1.3%) | 41.0 (+4.1%) | 41.0 (+4.1%) | 1.00 | 3 / 0 | 11, 0 | 0.418 / 0.404 / 0.376 | 3 / 3 / 3 | 10.4 / 16.0 |
| `s5_05497_01997_02997_256` | 39.91 | 42.6 (+6.7%) | 44.44 (+11.4%) | 45.17 (+13.2%) | 0.72 | 3 / 0 | 16, 0 | 0.504 / 0.487 / 0.467 | 2 / 2 / 2 | 10.1 / 15.5 |
| `s5_05497_02497_02497_256` | 33.36 | 33.09 (−0.8%) | 33.76 (+1.2%) | 33.76 (+1.2%) | 1.00 | 4 / 0 | 17, 0 | 0.400 / 0.390 / 0.361 | 7 / 6 / 6 | 10.4 / 15.2 |
| `s5_08994_02994_03994_512` | 43.48 | 44.58 (+2.5%) | 45.79 (+5.3%) | 45.79 (+5.3%) | 1.00 | 9 / 0 | 15, 0 | 0.212 / 0.199 / 0.177 | 8 / 6 / 6 | 48.4 / 59.9 |
| `s5_08997_02497_04997_256` | 43.35 | 47.58 (+9.8%) | 49.16 (+13.4%) | 49.16 (+13.4%) | 1.00 | 4 / 0 | 11, 0 | 0.429 / 0.404 / 0.379 | 4 / 4 / 4 | 10.4 / 15.6 |
| `s5_11497_05497_03997_256` | 45.67 | 48.4 (+6.0%) | 52.2 (+14.3%) | 52.2 (+14.3%) | 1.00 | 7 / 0 | 14, 0 | 0.521 / 0.503 / 0.465 | 2 / 2 / 2 | 12.4 / 20.6 |
| `s5_15494_04494_02494_512` | 22.18 | 21.96 (−1.0%) | 22.97 (+3.6%) | 22.77 (+2.7%) | 1.25 | 17 / 0 | 34, 0 | 0.195 / 0.186 / 0.154 | 20 / 18 / 18 | 54.7 / 74.2 |
| `s5_16997_03497_03997_256` | 22.22 | 22.39 (+0.8%) | 22.42 (+0.9%) | 22.16 (−0.3%) | — | 1 / 0 | 14, 0 | 0.417 / 0.398 / 0.395 | 8 / 8 / 8 | 11.6 / 18.0 |

On the zone, the fold-copies trim's failing fibers went 166, 1, 0 (the joins-only trim's: 338, 1, 0) over three
rounds each, it folded 83 of main's 5,770 fibers as copies and lost or absorbed none, and the fold-copies arm ran
780.1 s against main's 479.2 s.

**The figures villa #2711 quotes, with the fold-copies trim**

main's and the joins-only trim's columns are addendum 4's: their rows are addendum 4's on every cube and on the zone.

| figure, as #2711 quotes it | main | joins only | fold copies |
|---|---|---|---|
| zone: written-twice share | 0.120 | 0.106 | 0.091 |
| zone: fibers written | 5,770 | 5,683 | 5,624 |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | — | +4.2% and +1.5% | +6.5% and +3.2% |
| zone's cube: merges, τ = 2 | 92 | 93 | 92 |
| zone's cube: coverage, τ = 4 | — | +0.7% | +0.7% |
| Scroll 3: ERLpen gain, τ = 4 | — | +4.0% (+2.3% to +8.0%), up on 8 of 8 | +6.1% (+3.1% to +12.4%), up on 8 of 8 |
| Scroll 3: ERLpen gain, τ = 2 | — | +2.3% (+0.6% to +9.4%), up on 8 of 8 | +3.7% (+2.4% to +11.5%), up on 8 of 8 |
| Scroll 3: merges, τ = 2, summed | 439 | 444 | 438 |
| Scroll 3: written-twice share, median | 0.246 | 0.231 | 0.205 |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 | 988 / 161 / 155 | 992 / 157 / 155 |
| Scroll 3: coverage, τ = 4, median | 0.3290 | 0.3315 | 0.3316 |
| Scroll 3: fibers written, summed | 5,237 | 5,136 | 5,050 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +5.4%), up on 3 of 4 | +5.7% (+3.6% to +9.0%), up on 4 of 4 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | — | +0.8% | +3.0% |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 278 | 282 | 280 |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 | 0.236 | 0.211 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +9.8%), up on 8 of 10 | +5.7% (+0.9% to +14.3%), up on 10 of 10 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | — | +1.3% | +4.8% |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 326 | 329 | 327 |
| Scrolls 1 and 5, all ten: face crossings lost | 84 | 76 | 76 |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | — | 1.1% | 1.3% |
| all eighteen: most crossings lost beyond main's, per cube | — | 0 | 0 |

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (high) | with the fold-copies trim, no fiber main writes is lost or absorbed anywhere | 0 on the eighteen cubes and the zone | yes |
| P2 (moderate) | the fold-copies trim folds at least one copy on at least 7 of the 8 Scroll-3 cubes | 8 of 8 | yes |
| P3 (low) | it reaches at least half of the checked trim's lead over the joins-only trim: median share at least 0.5 on Scroll 3 | 0.98 | yes |
| P4 (low) | `COPIES_PARTLY` | `COPIES_KEEPS_THE_GAIN` | no |
| P5 (moderate) | the fold-copies trim takes at most twice main's time at the median over the eighteen cubes | 1.51× | yes |

**What it shows**
1. **The copy rule holds on real data.** No fiber main writes was lost or absorbed on any of the nineteen runs, by a
   count made separately from `trim_zone`'s. The trim folded 134 of main's fibers as copies on Scroll 3 (9 to 35 a
   cube), 98 on Scrolls 1 and 5 (1 to 29 a cube) and 83 on the zone. The trims stood on all eighteen cubes and on the
   zone. Its first rounds failed fewer fibers than the joins-only trim's (11 to 61 a cube against 16 to 124, and 166
   on the zone against 338), since copies no longer fail. Seventeen cubes settled in one more round, and
   `s1_02494_01494_03994_512` and the zone in two.
2. **Folding copies recovers nearly all of the checked trim's gain.** Per Scroll-3 cube, the fold-copies trim reaches
   a median 0.98 of the checked trim's lead over the joins-only trim (0.60 to 1.01). On Scrolls 1 and 5 its median is
   +5.7% against the checked trim's +5.7% and the joins-only trim's +2.2%, and no cube fell. It rose over the
   joins-only trim on every one of the eighteen cubes. On the zone's cube it gained +6.5%, against the checked trim's
   +7.6% and the joins-only trim's +4.2%.
3. **It folds about half as many fibers as the checked trim absorbed.** It folded 134 on Scroll 3, 98 on Scrolls 1
   and 5 and 83 on the zone. Addendum 4 counted the checked trim absorbing 275, 209 and 180 there. Yet its
   written-twice share on Scroll 3 (median 0.205) is the checked trim's (0.204), and its merges at τ = 2, summed over
   Scroll 3, are the checked trim's 438. This run did not count the checked trim with the copy rule, so it cannot say
   which of those absorptions were copies. It shows that folding only fibers within 3 voxels of another along their
   whole length gets nearly the whole gain.
4. **It loses exactly the joins-only trim's face crossings, and covers as much.** On every one of the eighteen cubes
   the fold-copies trim lost as many crossings as the joins-only trim: fewer than main on 8 of 8 Scroll-3 cubes and on
   5 of 10 on Scrolls 1 and 5, and more on none. Its coverage at τ = 4 rose over main's on 8 of 8 and on 10 of 10.
5. **It costs what the joins-only trim costs.** The fold-copies arm took 1.51 times main's time at the median (1.24
   to 1.66) over the eighteen cubes, 1.00 times the joins-only trim's, and 1.63 times main's on the zone.
6. **The keep line is cleared narrowly.** The median, +6.14%, is 0.14 points over +6%, and the checked trim's +6.3%
   was the most folding copies could be expected to give back. Prediction 4 (`COPIES_PARTLY`) failed by that margin.
   One cube, `s3_01994_01994_01494_512`, gained +3.1%.

**Checks made outside the run (not registered)**
1. **villa's fifth review of #2711.** It was posted at 08:53 PST on 11-30, before this addendum was registered, and
   was not read before registering. It accepts `6be48f2ea` on the earlier nested cases and blocks on a new one: two
   same-family traces about 1.4 voxels apart through the range two blocks both read, with staggered ends. Main writes
   paths over x 300–541 and 482–760; the trim writes one path from 300 to 760. Rebuilt as tests on the owner's villa
   branch `fiber-trim-staggered` at `3abdfe78e` (on `6be48f2ea`; tests only; local, not pushed), the join is main's
   own. The catalogue joins overlapping same-family traces whose median distance is within `overlap.MAX_MEDIAN`, 1.5
   voxels. With straight ends, main writes one path at 1.4 voxels apart and two at 1.6. With ends bent where each
   block's border cuts them, main writes two. The trim drops the bends, and the catalogue then joins the pair where it
   joins it straight: at 1.4 and not at 1.6. Where one block fits both traces, the trim keeps both.
2. **The fold-copies trim on that case.** With `3abdfe78e`'s tests applied to `a82e0db02`, the stitch tests pass as on
   `6be48f2ea`: 32, and the known failure of the stub CT reader. The copy rule applies only to nested pairs, and the
   staggered pair is not nested, so `a82e0db02` joins it where `6be48f2ea` does. It does not answer the fifth review.

**What the verdict does.** By the registration, the numbers go to the owner with `a82e0db02`, and offering it on
#2711 is the owner's decision. The registration wrote that offer as a push and a reply arguing, from addendum 5, that
the review's case 1 is one fiber written twice. Since then the fifth review has accepted the nested cases and blocks
on the staggered case, which `a82e0db02` does not change (check 2). Nothing was posted from this addendum.

**Limits**
1. Addendum 4's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), and one hand tracing per
   cube. `--extend` was not run.
2. The copy rule applies the annotation's standard (addendum 5): two traces within 3 voxels of each other along their
   whole length are one fiber. The review judged its 2.83-voxel case distinct, and this run cannot settle that.
3. The checked trim was not counted with the copy rule (point 3 above).
4. The keep line is cleared by 0.14 points on eight cubes.

## Addendum 7: how far apart the trim's joins are (decided)

Registered at 556503dc (committed 22:49 PST on 11-30 and pushed), before any join distance was measured on data. The
run went from 22:50:37 to 23:25:31 PST on 11-30, on the CPU at nice 10, in its own systemd user unit. It was run by the
commands that `repro/fibers/run_afv_generator_trim_join_distances.sh` records. Results:
`reports/afv_generator_trim_join_distances.json`, written once by the runner's record step.

villa's fifth review found two traces about 1.4 voxels apart, with staggered ends, written as one fiber. The join is
the catalogue's own: it joins overlapping same-family traces whose median distance is within 1.5 voxels, once the trim
drops the bent ends (addendum 6, check 1). This addendum measures the catalogue's distance for every join the
joins-only trim (`a18fa07c1`, the source of #2711's head `6be48f2ea`) takes part in. Every catalogue each run builds
was recorded as it closed. A join of the last round with a trimmed source is the trim's.

The gates passed on all nineteen runs: main and the joins-only trim wrote addendum 6's fibers, and the trim's check
failed addendum 6's fibers round by round.

**Decision `TRIM_JOINS_TIGHT`.** On Scroll 3, 784 of the trim's 790 overlap joins (99.2%) are at or under 1.0 voxel
(the line: 90%), at a median of 0.33 voxels; the largest is 1.31.

| set | the trim's overlap joins | at or under 1.0 voxel | median distance (voxels) | 90th / 95th percentile | largest | of them, joins main does not make: count, at or under 1.0, largest | main's own overlap joins: count, at or under 1.0, median, largest |
|---|---|---|---|---|---|---|---|
| Scroll 3 | 790 | 784 (99.2%) | 0.33 | 0.54 / 0.65 | 1.31 | 393: 99.2%, largest 1.11 | 849: 96.7%, median 0.39, largest 1.47 |
| Scrolls 1 and 5 | 483 | 482 (99.8%) | 0.31 | 0.57 / 0.69 | 1.37 | 203: 99.5%, largest 1.37 | 526: 97.0%, median 0.38, largest 1.29 |
| finding 107's zone | 537 | 533 (99.3%) | 0.34 | 0.55 / 0.61 | 1.47 | 275: 99.6%, largest 1.10 | 512: 97.1%, median 0.39, largest 1.47 |

A join counts as the trim's when either of its sources was trimmed, including the joins main also makes between the
same two traces. The distance is the catalogue's median distance between the two traces over their overlap.

| prediction | registered | measured | held |
|---|---|---|---|
| 1 (moderate) | `TRIM_JOINS_TIGHT` | `TRIM_JOINS_TIGHT` | yes |
| 2 (moderate) | main's own overlap joins on Scroll 3 are as tight: at least 90% at or under 1.0 voxel | 96.7% | yes |
| 3 (low) | the median distance of the trim's overlap joins on Scroll 3 is under 0.5 voxels | 0.33 voxels | yes |

**What it shows**
1. **The trim's joins lie about a third of a voxel apart, well inside the review's 1.4.** None of the
   trim's 1273 overlap joins on the eighteen cubes reaches 1.4 voxels: the largest is 1.37. On the zone one does, at
   1.47, and main makes that join too. The trim's joins are slightly tighter than main's own: main makes 3 of its 849
   overlap joins on Scroll 3 at 1.4 voxels or more.
2. **A guard at 1.0 voxel would cost few joins.** A guard at 1.0 voxel would refuse 6 of the trim's 790 overlap joins
   on Scroll 3, 3 of them joins main does not make, and at most 2 on any cube. What that costs in ERLpen is for the
   guard's own addendum: a join is counted here, not weighted by the length it adds.
3. **Gap joins are another matter.** 32 gap joins on Scroll 3 have a trimmed source, 29 of them joins main makes too;
   their lateral offsets have a median of 0.95 voxels and reach 1.96. A distance line for overlap joins does not touch
   them, and the review's case is an overlap join.

**What the verdict does.** By the registration, a guard is written on a local villa branch on `6be48f2ea`. A join with
a trimmed source stands only where the catalogue's median distance is at most 1.0 voxel, and the review's case is a
test, kept as two paths. It is measured under its own addendum before anything goes to #2711; offering it is the
owner's decision. Nothing was posted from this addendum.

**Limits.** As registered: addendum 4's cached fields, blocks and generator. The distances are the catalogue's, not a
test of which joins are two copies of one fiber, and joins are counted, not weighted. The line, 1.0 voxel, was chosen
before the data, from the review's 1.4.

## Addendum 8: the join-distance guard (decided)

Registered at 6de9b1a2 (committed 23:35 PST on 11-30, pushed 23:36), before any run of the guard on data. The run went
from 23:36:04 PST on 11-30 to 01:34:19 PST on 12-01, on the CPU at nice 10, in its own systemd user unit. It was run by
the commands that `repro/fibers/run_afv_generator_join_guard.sh` records. Results: `reports/afv_generator_join_guard.json`,
written once by the runner's record step.

Addendum 7 found the joins-only trim's overlap joins about a third of a voxel apart, well inside the fifth review's 1.4.
The guard, on the owner's villa branch `fiber-trim-join-distance` at `cfd5ae0cf` (on `3abdfe78e`, the staggered case's
tests, on `6be48f2ea`; not pushed), is the joins-only trim with one step added. Each time `trim_zone` stitches the
zone, it first restores every trimmed spline that the catalogue joins by an overlap whose median distance exceeds 1
voxel, and stitches again. The check then runs as before. Inputs:
* Addendum 2's package: #1934's head with #2434's diff, behind addendum 2's package gate.
* The guard: `extend/stitch.py` at `cfd5ae0cf` (sha256 `7911b452…`). It is `a18fa07c1`'s file with the `stitch.py`
  part of `repro/fibers/villa_fiber_generator_guard_cfd5ae0cf.patch` applied.
* Finding 140's cached fields, blocks and scoring.

The joins-only trim was not run again: its rows are addendum 6's. The gates passed on all nineteen runs: main reproduced
addendum 6's row exactly, and the guard's own stitch of main wrote main's fibers exactly.

**Decision `GUARD_KEEPS_THE_GAIN`.** With the guard, no fiber main writes was lost or absorbed on any of the eighteen
cubes or the zone. On Scroll 3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +4.0% (the joins-only
trim's: +4.0%; the line: +3.5%), and 155 crossings were lost against main's 172 (the line: 190). By the registered
rule, "the numbers go to the owner with `cfd5ae0cf`. Offering it on #2711 is the owner's decision."

**Per cube, the guard beside the joins-only trim**

The joins-only trim's columns are addendum 6's record. Addendum 7's column lists the distances, in voxels, of the
joins-only trim's overlap joins over 1.0 voxel in its last round.

| cube | ERLpen τ = 4: main | joins only (over main) | guard (over main) | addendum 7: the trim's overlap joins over 1.0 voxel | trimmed splines the guard restored, each stitch | the guard's row is the joins-only trim's | fibers failing `trim_zone`'s check, each round: joins only / guard | written-twice share: main / joins only / guard | crossings lost: main / joins only / guard | seconds: main / guard |
|---|---|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.72 | 40.17 (+6.5%) | 40.17 (+6.5%) | 1.18 | 2, 0, 0 | no | 97, 0 / 97, 0 | 0.247 / 0.230 / 0.230 | 29 / 26 / 26 | 64.4 / 108.9 |
| `s3_00994_01994_00494_512` | 33.3 | 35.97 (+8.0%) | 35.97 (+8.0%) | none | 0, 0 | yes | 66, 0 / 66, 0 | 0.217 / 0.189 / 0.189 | 28 / 25 / 25 | 63.8 / 97.2 |
| `s3_00994_02494_01494_512` | 29.82 | 30.82 (+3.4%) | 30.81 (+3.3%) | 1.04 | 4, 0, 0 | no | 81, 0 / 80, 0 | 0.245 / 0.233 / 0.233 | 18 / 16 / 16 | 68.0 / 117.8 |
| `s3_01994_01494_00994_512` | 33.18 | 35.15 (+5.9%) | 35.15 (+5.9%) | 1.06 | 2, 0, 0 | no | 56, 0 / 56, 0 | 0.286 / 0.264 / 0.264 | 18 / 17 / 17 | 55.4 / 84.7 |
| `s3_01994_01994_01494_512` | 36.71 | 37.57 (+2.3%) | 37.57 (+2.3%) | none | 0, 0 | yes | 36, 0 / 36, 0 | 0.175 / 0.168 / 0.168 | 15 / 14 / 14 | 56.7 / 74.7 |
| `s3_02994_02494_01994_512` | 51.89 | 54.32 (+4.7%) | 54.32 (+4.7%) | none | 0, 0 | yes | 119, 0 / 119, 0 | 0.293 / 0.271 / 0.271 | 26 / 23 / 23 | 68.6 / 105.7 |
| `s3_03494_01494_00494_512` | 25.2 | 25.85 (+2.6%) | 25.87 (+2.7%) | 1.02, 1.11 | 3, 0, 0 | no | 70, 0 / 70, 0 | 0.249 / 0.234 / 0.236 | 13 / 11 / 11 | 61.5 / 100.9 |
| `s3_04494_00994_01494_512` | 32.59 | 33.68 (+3.3%) | 33.68 (+3.3%) | 1.31 | 1, 0, 0 | no | 78, 0 / 78, 0 | 0.235 / 0.220 / 0.220 | 25 / 23 / 23 | 65.5 / 109.2 |
| `s1_02494_01494_03994_512` | 34.31 | 34.93 (+1.8%) | 34.93 (+1.8%) | none | 0, 0, 0 | yes | 93, 1, 0 / 93, 1, 0 | 0.309 / 0.299 / 0.299 | 13 / 11 / 11 | 59.8 / 98.6 |
| `s1_08994_02494_03494_512` | 46.86 | 49.4 (+5.4%) | 49.44 (+5.5%) | 1.37 | 1, 0, 0 | no | 124, 0 / 124, 0 | 0.290 / 0.273 / 0.273 | 17 / 16 / 16 | 59.4 / 97.9 |
| `s1_09997_02497_03497_256` | 39.37 | 39.88 (+1.3%) | 39.88 (+1.3%) | none | 0, 0 | yes | 17, 0 / 17, 0 | 0.418 / 0.404 / 0.404 | 3 / 3 / 3 | 10.7 / 15.7 |
| `s5_05497_01997_02997_256` | 39.91 | 42.6 (+6.7%) | 42.6 (+6.7%) | none | 1, 0, 0 | yes | 24, 0 / 23, 0 | 0.504 / 0.487 / 0.487 | 2 / 2 / 2 | 11.1 / 17.7 |
| `s5_05497_02497_02497_256` | 33.36 | 33.09 (−0.8%) | 33.09 (−0.8%) | none | 0, 0 | yes | 25, 0 / 25, 0 | 0.400 / 0.390 / 0.390 | 7 / 6 / 6 | 11.0 / 15.8 |
| `s5_08994_02994_03994_512` | 43.48 | 44.58 (+2.5%) | 44.58 (+2.5%) | none | 2, 0, 0 | no | 35, 0 / 34, 0 | 0.212 / 0.199 / 0.199 | 8 / 6 / 6 | 51.6 / 66.1 |
| `s5_08997_02497_04997_256` | 43.35 | 47.58 (+9.8%) | 47.58 (+9.8%) | none | 0, 0 | yes | 19, 0 / 19, 0 | 0.429 / 0.404 / 0.404 | 4 / 4 / 4 | 10.9 / 15.9 |
| `s5_11497_05497_03997_256` | 45.67 | 48.4 (+6.0%) | 48.4 (+6.0%) | none | 1, 0, 0 | yes | 28, 0 / 27, 0 | 0.521 / 0.503 / 0.503 | 2 / 2 / 2 | 12.5 / 24.3 |
| `s5_15494_04494_02494_512` | 22.18 | 21.96 (−1.0%) | 21.96 (−1.0%) | none | 0, 0 | yes | 68, 0 / 68, 0 | 0.195 / 0.186 / 0.186 | 20 / 18 / 18 | 57.0 / 75.9 |
| `s5_16997_03497_03997_256` | 22.22 | 22.39 (+0.8%) | 22.39 (+0.8%) | none | 0, 0 | yes | 16, 0 / 16, 0 | 0.417 / 0.398 / 0.398 | 8 / 8 / 8 | 11.5 / 17.9 |

On the zone, the guard restored 5 trimmed splines at its first stitch and none after. Its check's failing fibers went
338, 1, 0, as the joins-only trim's did. It lost or absorbed none of main's 5,770 fibers and wrote 5,684 (the joins-only
trim: 5,683), and the guard arm ran 868.3 s against main's 498.7 s.

**The figures villa #2711 quotes, with the guard**

main's column is this run's and equals addendum 6's. The joins-only trim's column is addendum 6's record.

| figure, as #2711 quotes it | main | joins only | guard |
|---|---|---|---|
| zone: written-twice share | 0.120 | 0.106 | 0.106 |
| zone: fibers written | 5,770 | 5,683 | 5,684 |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | — | +4.2% and +1.5% | +4.2% and +1.5% |
| zone's cube: merges, τ = 2 | 92 | 93 | 93 |
| zone's cube: coverage, τ = 4 | — | +0.7% | +0.7% |
| Scroll 3: ERLpen gain, τ = 4 | — | +4.0% (+2.3% to +8.0%), up on 8 of 8 | +4.0% (+2.3% to +8.0%), up on 8 of 8 |
| Scroll 3: ERLpen gain, τ = 2 | — | +2.3% (+0.6% to +9.4%), up on 8 of 8 | +2.1% (+0.6% to +9.4%), up on 8 of 8 |
| Scroll 3: merges, τ = 2, summed | 439 | 444 | 444 |
| Scroll 3: written-twice share, median | 0.246 | 0.231 | 0.231 |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 | 988 / 161 / 155 | 987 / 162 / 155 |
| Scroll 3: coverage, τ = 4, median | 0.3290 | 0.3315 | 0.3315 |
| Scroll 3: fibers written, summed | 5,237 | 5,136 | 5,137 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +5.4%), up on 3 of 4 | +2.2% (−1.0% to +5.5%), up on 3 of 4 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | — | +0.8% | +0.8% |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 278 | 282 | 282 |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 | 0.236 | 0.236 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +9.8%), up on 8 of 10 | +2.2% (−1.0% to +9.8%), up on 8 of 10 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | — | +1.3% | +1.3% |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 326 | 329 | 329 |
| Scrolls 1 and 5, all ten: face crossings lost | 84 | 76 | 76 |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | — | 1.1% | 1.1% |
| all eighteen: most crossings lost beyond main's, per cube | — | 0 | 0 |

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (high) | with the guard, no fiber main writes is lost or absorbed anywhere | 0 on the eighteen cubes and the zone | yes |
| P2 (moderate) | `GUARD_KEEPS_THE_GAIN` | `GUARD_KEEPS_THE_GAIN` | yes |
| P3 (moderate) | the guard's median gain at τ = 4 on Scroll 3 is within 0.2 points of the joins-only trim's | +4.01% against +4.02% | yes |
| P4 (moderate) | the guard writes the joins-only trim's row exactly on at least 2 of the 8 Scroll-3 cubes | 3 of 8 | yes |
| P5 (moderate) | the guard takes at most twice main's time at the median over the eighteen cubes | 1.55× | yes |

Prediction 4's registration named "the two" Scroll-3 cubes where addendum 7 found no trim overlap join over the line.
Addendum 7's record has three, and they are the three on which the guard wrote the joins-only trim's row. The
prediction's line, at least 2 of 8, is unaffected.

**What it shows**
1. **The guard acts only where joins run over the line.** On Scroll 3 it restored 12 trimmed splines, all at its
   first stitch, on the 5 cubes where addendum 7 found the trim's overlap joins over 1.0 voxel. On the other 3 it
   restored none and wrote the joins-only trim's row exactly. On Scrolls 1 and 5 it restored 5 on 4 cubes, and
   addendum 7 found a join over the line on one of them (`s1_08994_02494_03494_512`, 1.37 voxels). Addendum 7 read
   only the last round's catalogue. The guard reads every stitch's, including the first, where trims the check later
   restores are still in place. On the other three, the check's first round failed one fiber fewer than the joins-only
   trim's (23, 34 and 27 against 24, 35 and 28), and on two of them the guard wrote the joins-only trim's row exactly.
   No stitch after a cube's first restored anything, and every cube took as many check rounds as with the joins-only
   trim.
2. **It keeps the joins-only trim's gain.** On each of the eighteen cubes its gain at τ = 4 is within 0.09 points of
   the joins-only trim's, and on Scroll 3 the median is +4.01% against +4.02%. It lost exactly the joins-only trim's
   crossings on every cube. At τ = 2 the Scroll-3 median fell from +2.3% to +2.1%. On `s3_03494_01494_00494_512`, one
   of the two cubes the median is taken between, the guard gained +2.2% at τ = 2 against +2.6%; the other seven are
   unchanged. On the zone's cube its gains, +4.2% at τ = 4 and +1.5% at τ = 2, are the joins-only trim's.
3. **It costs time, not gain.** The guard arm took 1.55 times main's time at the median (1.28 to 1.94) over the
   eighteen cubes, 1.08 times the joins-only trim's in addendum 6's run, and 1.74 times main's on the zone (the
   joins-only trim's, in addendum 6's run: 1.64).

**Checks made outside the run (not registered)**
1. **villa #2711.** Its comments and reviews were read after the run. Nothing has been posted since the fifth review
   (08:53 PST on 11-30), and its head is still `6be48f2ea`.

**What the verdict does.** By the registration, the numbers go to the owner with `cfd5ae0cf`. Offering it on #2711, a
push and a reply to the fifth review with the guard and its tests, is the owner's decision. Nothing was posted from
this addendum.

**Limits**
1. Addendum 4's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), and one hand tracing per
   cube. `--extend` was not run.
2. The review's own case is a test on the villa branch, not a case on these cubes. This run measures what the guard
   costs where the review's case does not arise.
3. The guard reads the catalogue's median distance. It does not tell two copies of one fiber from two distinct fibers
   lying within a voxel of each other, which addendum 5 found along under 0.22% of Scroll 3's annotated length.
4. The line, 1.0 voxel, is addendum 7's, chosen before that addendum's data and not tuned since.

## Addendum 9: which overlap statistic tells copies from distinct fibers, and the gate it makes (decided)

Registered at 8f7fc4a0 (committed 12:21 PST on 12-05, not pushed: the owner asked for the numbers before any push),
before any overlap statistic or label was computed on data. Stage 1 ran from 12:23:00 to 13:10:12 PST and stage 2 from
13:17:18 to 17:57:49 PST, each on the CPU at nice 10 in its own systemd user unit, by the commands that
`repro/fibers/run_afv_generator_join_identity.sh` and `repro/fibers/run_afv_generator_join_identity_gate.sh` record.
Records: `reports/afv_generator_join_identity.json` and `reports/afv_generator_join_identity_gate.json`, each written
once by its runner's record step.

villa's sixth and seventh reviews of #2711 block on ScrollGT fibers 777 and 261. Block 0 is given only 777's piece and
block 1 only 261's, bent opposite ways at the cut ends. Trimmed, the catalogue joins them over an overlap whose median
distance, 0.86 voxels, passes the guard's 1 voxel, and over that overlap the two traces cross. Stage 1 asked which
statistic of the overlap tells such a pair from two blocks' copies of one fiber, on the joins the trim lets the
catalogue make on finding 140's cubes, labelled by the hand traces. Stage 2 measured the gate it chose.

### Stage 1 (decided): `GATE_SEPARATES`, by crossing

The gates passed on all nineteen runs: main and the joins-only arm wrote addendum 6's fibers, and the check failed
addendum 6's fibers round by round.

| statistic | bound (at most 1% of Scroll 3's 562 `same` trim joins above it) | the replay's 777/261 join | ratio | separates (at least 1.25) |
|---|---|---|---|---|
| max | 1.90 | 1.92 | 1.01 | no |
| drift | 1.70 | 2.35 | 1.38 | yes |
| crossing | 0.70 | 1.03 | 1.47 | yes, chosen |

**Decision `GATE_SEPARATES`.** Crossing separates by the widest ratio, so the gate restores a trimmed spline joined by
an overlap whose ends cross by more than 0.7 voxels. Of Scroll 3's 918 trim joins, 566 are labelled (61.7%), and 4 of
those are `different` (0.71%).

**Per cube.** A trim join is an overlap join with a trimmed source in any of the trim's stitches, counted once by its
two ends. main's own joins are the overlap joins of main's catalogue.

| cube | trim joins | `same` | `different` | `unassigned` | crossing over 0.7 | of those, within the median guard's 1 voxel | main's own joins | main's `different` |
|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 132 | 72 | 2 | 58 | 1 | 1 | 110 | 2 |
| `s3_00994_01994_00494_512` | 131 | 89 | 2 | 40 | 1 | 1 | 106 | 2 |
| `s3_00994_02494_01494_512` | 145 | 87 | 0 | 58 | 4 | 3 | 141 | 0 |
| `s3_01994_01494_00994_512` | 72 | 46 | 0 | 26 | 0 | 0 | 67 | 0 |
| `s3_01994_01994_01494_512` | 56 | 33 | 0 | 23 | 0 | 0 | 54 | 0 |
| `s3_02994_02494_01994_512` | 155 | 93 | 0 | 62 | 0 | 0 | 138 | 0 |
| `s3_03494_01494_00494_512` (the review's cube) | 122 | 85 | 0 | 37 | 0 | 0 | 111 | 0 |
| `s3_04494_00994_01494_512` | 105 | 57 | 0 | 48 | 1 | 0 | 122 | 0 |
| Scrolls 1 and 5, ten cubes | 578 | 260 | 0 | 318 | 8 | 7 | 526 | 1 |
| finding 107's zone | 616 | 68 | 1 | 547 | 3 | 3 | 512 | 0 |

On Scroll 3, crossing over 0.7 refuses 7 of the 918 trim joins (4 `same`, 3 `unassigned`, no `different`); the median
guard already refuses 2 of them. The `same` joins' crossing is 0 at the median, 0.35 at the 90th percentile and 0.65 at
the 99th; their max distance reaches 1.27 at the 95th percentile and 2.64 at most, which is why max cannot separate.

**What the `different` joins are.** None of the five `different` trim joins (four on Scroll 3, one on the zone)
crosses: their crossing is 0, their median 0.27 to 0.78 voxels, their max 0.64 to 1.52. So the gate refuses none of
them, and no statistic of the overlap would without refusing more than 1% of the copies. main makes two of the four
Scroll-3 joins itself, and main's own overlap joins are `different` about as often (4 of 456 labelled on Scroll 3,
0.88%).

**Checked after the record (not registered).** For each annotated pair a `different` join labels, how close the two
hand-traced fibers come (a scratch script on the record's fiber ids and the annotations). The five trim joins label four
pairs (two label the same pair, 376 and 655 of `s3_00994_01994_00494_512`), and the two fibers of each never come within
5.7 voxels of each other. For three of the four, the closest points are the two fibers' ends, 5.7, 12.2 and 15.2 voxels
apart: one annotation stops and another starts, and the joined trace runs on from one to the other. The fourth pair
comes within 7.3 voxels, away from its ends. Of the two further pairs that only main's joins label on Scroll 3, one is
end to end (12.8 voxels) and one comes within 6.8. None is two annotated fibers lying side by side within a voxel, as
777 and 261 do for 25 voxels. Among the labelled joins on these cubes, the trim makes none like the review's; the
unassigned joins (352 on Scroll 3) cannot be checked this way.

### Stage 2 (decided): `GATE_KEEPS_THE_GAIN`

The gate is the guard with a second reason to restore a trimmed spline. It is on the owner's villa branch
`fiber-trim-join-identity` at `b8b66c13d` (on `05369de89`, which names the revision each review case comes from, on
`cfd5ae0cf`; not pushed). Each time `trim_zone` stitches the zone, it restores every trimmed spline that the catalogue
joins by an overlap whose median distance exceeds `JOIN_MEDIAN` (1 voxel, the guard's) or whose ends cross by more than
`JOIN_CROSSING` (0.7 voxels, stage 1's bound), and stitches again. Inputs: addendum 8's, with the gate's
`extend/stitch.py` at `b8b66c13d` (sha256 `a69dc16f…`) as a third arm.

Its tests, run on the branch after the record with villa's native readers (`vc_reader`, `vc_object_store`) stubbed:
* the replay's pair, 777 and 261 rebuilt as the review describes them, stays two fibers
  (`test_the_trim_keeps_two_distinct_fibers_crossing_at_the_seam_apart`);
* with `JOIN_CROSSING` set to infinity, the same pair is joined
  (`test_the_crossing_is_what_keeps_the_distinct_fibers_apart`);
* two straight traces crossing at 4 degrees, one per block, stay two
  (`test_the_trim_keeps_two_straight_traces_crossing_at_four_degrees_apart`);
* two blocks' jittered copies of one fiber, bent alike, are still joined
  (`test_the_trim_still_joins_two_blocks_jittered_copies_of_one_fiber`).

The first three fail on `05369de89`, the gate's parent, and the fourth passes there. Of the branch's 35 stitch tests, 34
pass. `test_a_longer_gap_is_joined_only_with_ct_at_the_join` fails under the stubs on `05369de89` too (30 of its 31
pass). The registration asked for the shallowest of 2, 3 and 4 degrees whose crossing exceeds the bound. In the test's
geometry the traces cross by 0.45 voxels at 2 degrees and 0.68 at 3, and the trim joins them; at 4 they cross by 0.91
(checked after the record by a scratch script on the test's own helpers).

The gates passed on all nineteen runs: main wrote addendum 6's row and the guard addendum 8's row exactly (the
switching-fiber counts aside, which neither addendum measured), and each trim's own stitch of main wrote main's fibers
exactly. Stage 2 took 4 h 41 min, against the registration's estimate of about two and a half hours.

**Decision `GATE_KEEPS_THE_GAIN`.** With the gate, no fiber main writes was lost or absorbed on any of the eighteen
cubes or the zone. On Scroll 3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +4.01% (the guard's:
+4.01%; the line: +3.51%), and 155 crossings were lost against main's 172 (the line: 190). By the registered rule, "the
numbers and the local branch go to the owner. A push, a reply or a body edit on #2711 is the owner's decision."

**Per cube, the gate beside the guard**

Stage 1's column counts the joins-only trim's overlap joins that cross by more than 0.7 voxels with a median distance
within the guard's 1 voxel: the joins the gate refuses and the guard does not.

| cube | ERLpen τ = 4: main | guard (over main) | gate (over main) | stage 1: trim joins crossing over 0.7 within the guard's 1 voxel | trimmed splines restored, each stitch: guard / gate | the gate's row is the guard's | fibers failing `trim_zone`'s check, each round: guard / gate | written-twice share: main / guard / gate | crossings lost: main / guard / gate | switching fibers: main / guard / gate | seconds: main / guard / gate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.72 | 40.17 (+6.5%) | 40.17 (+6.5%) | 1 | 2, 0, 0 / 4, 0, 0 | yes | 97, 0 / 96, 0 | 0.247 / 0.230 / 0.230 | 29 / 26 / 26 | 16 / 17 / 17 | 78.8 / 132.4 / 131.2 |
| `s3_00994_01994_00494_512` | 33.3 | 35.97 (+8.0%) | 35.97 (+8.0%) | 1 | 0, 0 / 1, 0, 0 | no | 66, 0 / 66, 0 | 0.217 / 0.189 / 0.189 | 28 / 25 / 25 | 8 / 8 / 8 | 78.4 / 114.7 / 128.7 |
| `s3_00994_02494_01494_512` | 29.82 | 30.81 (+3.3%) | 30.78 (+3.2%) | 3 | 4, 0, 0 / 9, 0, 0 | no | 80, 0 / 79, 0 | 0.245 / 0.233 / 0.234 | 18 / 16 / 16 | 13 / 13 / 13 | 79.5 / 140.0 / 141.7 |
| `s3_01994_01494_00994_512` | 33.18 | 35.15 (+5.9%) | 35.15 (+5.9%) | 0 | 2, 0, 0 / 2, 0, 0 | yes | 56, 0 / 56, 0 | 0.286 / 0.264 / 0.264 | 18 / 17 / 17 | 2 / 3 / 3 | 67.2 / 101.8 / 103.1 |
| `s3_01994_01994_01494_512` | 36.71 | 37.57 (+2.3%) | 37.57 (+2.3%) | 0 | 0, 0 / 0, 0 | yes | 36, 0 / 36, 0 | 0.175 / 0.168 / 0.168 | 15 / 14 / 14 | 8 / 8 / 8 | 69.8 / 93.9 / 103.6 |
| `s3_02994_02494_01994_512` | 51.89 | 54.32 (+4.7%) | 54.32 (+4.7%) | 0 | 0, 0 / 0, 0 | yes | 119, 0 / 119, 0 | 0.293 / 0.271 / 0.271 | 26 / 23 / 23 | 7 / 7 / 7 | 89.5 / 125.7 / 127.7 |
| `s3_03494_01494_00494_512` | 25.2 | 25.87 (+2.7%) | 25.87 (+2.7%) | 0 | 3, 0, 0 / 3, 0, 0 | yes | 70, 0 / 70, 0 | 0.249 / 0.236 / 0.236 | 13 / 11 / 11 | 10 / 10 / 10 | 75.5 / 126.0 / 124.0 |
| `s3_04494_00994_01494_512` | 32.59 | 33.68 (+3.3%) | 33.68 (+3.3%) | 0 | 1, 0, 0 / 1, 0, 0 | yes | 78, 0 / 78, 0 | 0.235 / 0.220 / 0.220 | 25 / 23 / 23 | 13 / 13 / 13 | 81.3 / 133.2 / 132.9 |
| `s1_02494_01494_03994_512` | 34.31 | 34.93 (+1.8%) | 34.93 (+1.8%) | 0 | 0, 0, 0 / 0, 0, 0 | yes | 93, 1, 0 / 93, 1, 0 | 0.309 / 0.299 / 0.299 | 13 / 11 / 11 | 3 / 3 / 3 | 72.5 / 123.3 / 120.8 |
| `s1_08994_02494_03494_512` | 46.86 | 49.44 (+5.5%) | 49.44 (+5.5%) | 3 | 1, 0, 0 / 5, 0, 0 | yes | 124, 0 / 123, 0 | 0.290 / 0.273 / 0.273 | 17 / 16 / 16 | 11 / 12 / 12 | 71.8 / 115.9 / 117.7 |
| `s1_09997_02497_03497_256` | 39.37 | 39.88 (+1.3%) | 39.88 (+1.3%) | 0 | 0, 0 / 0, 0 | yes | 17, 0 / 17, 0 | 0.418 / 0.404 / 0.404 | 3 / 3 / 3 | 2 / 2 / 2 | 12.5 / 18.8 / 18.9 |
| `s5_05497_01997_02997_256` | 39.91 | 42.6 (+6.7%) | 42.6 (+6.7%) | 0 | 1, 0, 0 / 1, 0, 0 | yes | 23, 0 / 23, 0 | 0.504 / 0.487 / 0.487 | 2 / 2 / 2 | 1 / 1 / 1 | 12.5 / 22.5 / 21.9 |
| `s5_05497_02497_02497_256` | 33.36 | 33.09 (−0.8%) | 33.09 (−0.8%) | 0 | 0, 0 / 0, 0 | yes | 25, 0 / 25, 0 | 0.400 / 0.390 / 0.390 | 7 / 6 / 6 | 0 / 0 / 0 | 12.6 / 19.3 / 18.5 |
| `s5_08994_02994_03994_512` | 43.48 | 44.58 (+2.5%) | 44.58 (+2.5%) | 0 | 2, 0, 0 / 2, 0, 0 | yes | 34, 0 / 34, 0 | 0.212 / 0.199 / 0.199 | 8 / 6 / 6 | 2 / 2 / 2 | 59.2 / 80.2 / 80.6 |
| `s5_08997_02497_04997_256` | 43.35 | 47.58 (+9.8%) | 47.16 (+8.8%) | 1 | 0, 0 / 2, 0, 0 | no | 19, 0 / 19, 0 | 0.429 / 0.404 / 0.405 | 4 / 4 / 4 | 0 / 0 / 0 | 13.4 / 20.4 / 22.8 |
| `s5_11497_05497_03997_256` | 45.67 | 48.4 (+6.0%) | 48.4 (+6.0%) | 1 | 1, 0, 0 / 3, 0, 0 | no | 27, 0 / 27, 0 | 0.521 / 0.503 / 0.503 | 2 / 2 / 2 | 1 / 1 / 1 | 16.0 / 29.7 / 29.4 |
| `s5_15494_04494_02494_512` | 22.18 | 21.96 (−1.0%) | 21.96 (−1.0%) | 1 | 0, 0 / 2, 0, 0 | yes | 68, 0 / 68, 0 | 0.195 / 0.186 / 0.186 | 20 / 18 / 18 | 5 / 5 / 5 | 69.4 / 92.6 / 99.6 |
| `s5_16997_03497_03997_256` | 22.22 | 22.39 (+0.8%) | 22.39 (+0.8%) | 1 | 0, 0 / 1, 0, 0 | yes | 16, 0 / 16, 0 | 0.417 / 0.398 / 0.398 | 8 / 8 / 8 | 0 / 0 / 0 | 14.5 / 21.0 / 26.7 |

On the zone, the gate restored 11 trimmed splines at its first stitch and none after (the guard: 5), where stage 1
found 3 trim joins crossing over 0.7 within the guard's 1 voxel. Its check's failing fibers went 337, 1, 0 (the
guard's: 338, 1, 0). It lost or absorbed none of main's 5,770 fibers and wrote 5,685 (the guard: 5,684). Its row on the
zone's cube is the guard's, and both write 15 switching fibers there against main's 14. The gate arm ran 1136.2 s, the
guard 1067.2 s and main 688.7 s.

**The figures villa #2711 quotes, with the gate**

main's and the guard's columns are this run's and equal addendum 8's.

| figure, as #2711 quotes it | main | guard | gate |
|---|---|---|---|
| zone: written-twice share | 0.120 | 0.106 | 0.106 |
| zone: fibers written | 5,770 | 5,684 | 5,685 |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | — | +4.2% and +1.5% | +4.2% and +1.5% |
| zone's cube: merges, τ = 2 | 92 | 93 | 93 |
| zone's cube: coverage, τ = 4 | — | +0.7% | +0.7% |
| Scroll 3: ERLpen gain, τ = 4 | — | +4.0% (+2.3% to +8.0%), up on 8 of 8 | +4.0% (+2.3% to +8.0%), up on 8 of 8 |
| Scroll 3: ERLpen gain, τ = 2 | — | +2.1% (+0.6% to +9.4%), up on 8 of 8 | +2.1% (+0.6% to +9.4%), up on 8 of 8 |
| Scroll 3: merges, τ = 2, summed | 439 | 444 | 443 |
| Scroll 3: written-twice share, median | 0.246 | 0.231 | 0.232 |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 | 987 / 162 / 155 | 986 / 163 / 155 |
| Scroll 3: coverage, τ = 4, median | 0.3290 | 0.3315 | 0.3315 |
| Scroll 3: fibers written, summed | 5,237 | 5,137 | 5,138 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +5.5%), up on 3 of 4 | +2.2% (−1.0% to +5.5%), up on 3 of 4 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | — | +0.8% | +0.8% |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 278 | 282 | 282 |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 | 0.236 | 0.236 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +9.8%), up on 8 of 10 | +2.2% (−1.0% to +8.8%), up on 8 of 10 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | — | +1.3% | +1.3% |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 326 | 329 | 329 |
| Scrolls 1 and 5, all ten: face crossings lost | 84 | 76 | 76 |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | — | 1.1% | 1.1% |
| all eighteen: most crossings lost beyond main's, per cube | — | 0 | 0 |

**Predictions**

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (moderate) | `GATE_SEPARATES` | `GATE_SEPARATES` | yes |
| P2 (moderate) | the chosen statistic is drift or crossing, not max | crossing | yes |
| P3 (moderate) | at most 2% of Scroll 3's labelled trim joins are `different` | 0.71% (4 of 566) | yes |
| P4 (low) | at least 60% of Scroll 3's trim joins are labelled | 61.7% (566 of 918) | yes |
| P5 (moderate) | `GATE_KEEPS_THE_GAIN` | `GATE_KEEPS_THE_GAIN` | yes |
| P6 (low) | on Scroll 3 the gate writes no more switching fibers in total than main | 79 against 77 | no |

**What it shows**
1. **The gate acts only where stage 1 found joins it refuses and the guard does not.** It restored more trimmed
   splines than the guard on exactly the cubes where stage 1 found such a join: 3 on Scroll 3 (20 restored against the
   guard's 12), 5 on Scrolls 1 and 5 (16 against 5), and the zone (11 against 5). On the other 10 cubes it restored what
   the guard restored and wrote the guard's row exactly. Every restoration came at a cube's first stitch, and every cube
   took as many check rounds as with the guard.
2. **Where it acts, it changes little, and on these cubes nothing it is for.** Of the 8 cubes where it acts, its row
   is the guard's on 4 and on the zone's cube. On the other 4:
   * on `s3_00994_01994_00494_512` it makes one fewer merge at τ = 2 (57 against 58);
   * on `s3_00994_02494_01494_512` it writes one more fiber and breaks one face crossing the guard keeps whole, −0.10
     points at τ = 4;
   * on `s5_08997_02497_04997_256` it breaks one crossing the guard keeps whole, −0.97 points at τ = 4 (+8.8% against
     +9.8%);
   * on `s5_11497_05497_03997_256` ERLpen at τ = 2 is 26.56 against 26.63, and at τ = 4 unchanged.

   It lost exactly the guard's crossings on every cube. On Scroll 3 its median gain at τ = 4 is the guard's, +4.01%.
   At τ = 2 the median fell from +2.11% to +2.07%: `s3_00994_02494_01494_512` is one of the two cubes the median is
   taken between. Stage 1 labelled the joins the gate refuses and the guard does not: on Scroll 3, 2 `same` and 3
   `unassigned`; on Scrolls 1 and 5, 4 `same` and 3 `unassigned`; none `different`. On these cubes it refuses copies
   and unlabelled joins. What it is for is the review's case, which is a test on the branch, not a join here.
3. **It costs almost no time over the guard.** The gate arm took 1.01 times the guard's time at the median over the
   eighteen cubes (0.96 to 1.27) and 1.06 times on the zone; against main, 1.64 times (1.36 to 1.84).
4. **Switching fibers are the guard's.** The gate writes the guard's count on every cube and on the zone. Both write
   one more than main on 2 Scroll-3 cubes, on `s1_08994_02494_03494_512` and on the zone. So prediction 6 failed by two,
   and the gate is not why: the guard writes as many on every cube.

**Checked after the record (not registered)**
1. **The extra switching fibers.** A scratch script stitched main and the gate again on the three cubes where both trims
   write one more switching fiber than main. It compared their switching fibers by the annotated fibers each follows,
   and reproduced the record's counts (16 and 17, 2 and 3, 11 and 12). On each cube, every pair of annotated fibers one
   of main's switching fibers follows, one of the gate's follows too. The gate's extra fiber:
   * on `s3_00994_00494_01994_512`, follows annotated fibers 49 and 48. Their ends are 12.2 voxels apart, the
     closest they come. Stage 1 labels a trim join of this pair `different`, and main does not make it. No fiber of
     main's follows 48 for 15 voxels or more.
   * on `s3_01994_01494_00994_512`, follows 372 for 96 voxels and, after 15 voxels on no annotation, 373 for 17. The
     two never come within 15.6 voxels of each other, and their nearest ends are 173.4 apart. No fiber of main's
     follows 372 for 15 voxels or more.
   * on `s1_08994_02494_03494_512`, follows 437 for 46 voxels, then 342 in runs of up to 33. Their ends lie 5.1 voxels
     apart, 4.0 at the closest. main follows each with a fiber of its own (46 and 34 voxels).

   None is two annotated fibers lying side by side, as 777 and 261 do. Two run from one annotation into another that
   starts near where it stops, like stage 1's `different` joins. The third leaves one annotation and reaches another
   15.6 voxels away, across 15 voxels that no annotation covers. It may be one fiber whose annotation stops short, or a
   splice of two; these data cannot tell which. The zone's extra switching fiber was not examined.
2. **villa #2711.** Its comments and reviews were read after the run. Nothing has been posted since the seventh review
   (20:43 PST on 12-01), and its head is still `cfd5ae0cf`.

**What the verdict does.** By the registration, the numbers and the local branch `b8b66c13d` go to the owner. A push,
a reply or a body edit on #2711 is the owner's decision. Nothing was pushed or posted from this addendum.

**Limits**
1. Addendum 4's: cached fields from #1934's head, blocks of 256 and 128 (the zone at 512), and one hand tracing per
   cube. `--extend` was not run.
2. The review's case is a test on the branch. Stage 1 found no labelled join like it on these cubes, so this run
   measures what the gate costs where the case does not arise, not how often it arises.
3. The gate reads the two traces the catalogue joins. Two distinct fibers lying within 1 voxel of each other over the
   whole overlap without crossing still join. So does a crossing whose ends stay within 0.7 voxels: in the tests'
   geometry, two straight traces crossing at 3 degrees.
4. The bound is set on Scroll 3's `same` joins, so by construction up to 1% of them cross by more than it: 4 of the
   562 do.
5. A switching fiber is counted by the labels' 2-voxel radius and a 15-voxel run. An annotation that stops and another
   that starts in line count as two fibers.

## Addendum 10: the 0.8-voxel join line (decided)

Registered at 36594c7e (committed 08:23 PST on 12-06, not pushed: the owner asked for the numbers before any push),
before any run of the line on data. d1ae31f1 (08:26) then changed only how the pair sweep holds its stand-ins for
villa's native readers, before either part ran. The arms ran from 08:27:12 to 11:20:40 PST, on the CPU at nice 10 in a
systemd user unit, by the commands `repro/fibers/run_afv_generator_join_line.sh` records. The pair sweep's first launch,
from the same unit at 11:20:40, stopped at its first pair's second placement without writing a record: it stitched
every placement into one catalogue directory, and a catalogue imports each block once. 0f4354ea gives each placement
its own directories, with a test that runs the sweep in villa's package; the sweep then ran from 11:23:59 to 11:28:29
PST in its own unit. Records: `reports/afv_generator_join_line.json` and
`reports/afv_generator_join_line_pairs.json`, each written once.

villa's eighth review of #2711 rebuilds ScrollGT fibers 777 and 261 as the seventh did, with the seam moved from the
cube's x 341 to 347. There the two traces keep to one side of each other over the overlap, so the crossing gate reads
0, and they lie a median 0.87 voxels apart, inside the 1-voxel line: the trim writes one path where main writes two.
The owner chose one more revision, measured here, and decided that if villa's review blocks it, #2711 is closed.

The revision is on the owner's villa branch `fiber-trim-join-identity` at `a3ada154c` (on `b8b66c13d`; not pushed). It
lowers `JOIN_MEDIAN` from 1 voxel to 0.8 and keeps `JOIN_CROSSING` at 0.7; no other code line changes. Its
`extend/stitch.py` (sha256 `12e1560b…`) ran as the `line` arm beside `main`. The gate was not run again: its rows are
addendum 9's.

Its tests, run on the branch with villa's native readers stubbed:
* the fifth review's staggered traces join 0, 0.5 and 0.7 voxels apart and stay two fibers 0.9, 1.1 and 1.4 apart
  (`test_the_trim_joins_bent_traces_only_as_close_as_two_copies_of_one_fiber`);
* at the seventh review's seam, 777 and 261 stay two fibers with either line alone and are joined with neither
  (`test_the_median_and_the_crossing_each_keep_the_distinct_fibers_apart`);
* with the seam at every x from 341 to 350, bent either way round, main writes two paths and the trim writes main's
  (`test_the_trim_keeps_the_distinct_fibers_apart_with_the_seam_anywhere_from_341_to_350`);
* with the seam at 351 and the review's bends, main itself writes the pair as one path, x 429–577
  (`test_main_itself_joins_the_distinct_fibers_with_the_seam_at_351`).

36 of the 37 stitch tests pass; `test_a_longer_gap_is_joined_only_with_ct_at_the_join` fails under the stubs, as on
every earlier revision. With `JOIN_MEDIAN` set back to 1, the seam test fails at x 347 and the median-and-crossing test
at its first case.

The gates passed on all nineteen runs: main wrote addendum 9's row exactly, its switching-fiber count included, and the
line's own stitch of main wrote main's fibers exactly. The arms took 2 h 53 min, against the registration's estimate of
about four hours.

**Decision `LINE_KEEPS_THE_GAIN`.** With the line, no fiber main writes was lost or absorbed on any of the eighteen
cubes or the zone. On Scroll 3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +4.01% (the gate's:
+4.01%; the rule's bar: +3.51%), and 155 crossings were lost against main's 172 (the bar: 190). By the registered rule,
"the numbers and `a3ada154c` go to the owner. A push, a reply to the eighth review and a body edit on #2711 are the
owner's decision. This is the last revision: if villa's review blocks it, #2711 is closed."

**Per cube, the line beside the gate**

Stage 1's column counts addendum 9's joins-only trim joins whose median distance is over 0.8 voxels and within the
gate's 1, and which do not cross by more than 0.7: the joins the line refuses and the gate does not. The gate's
columns are addendum 9's run.

| cube | ERLpen τ = 4: main | gate (over main) | line (over main) | stage 1: trim joins over 0.8 and within 1 voxel, not crossing over 0.7 | trimmed splines restored, each stitch: gate / line | the line's row is the gate's | fibers failing `trim_zone`'s check, each round: gate / line | written-twice share: main / gate / line | crossings lost: main / gate / line | switching fibers: main / gate / line | seconds: main / line |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `s3_00994_00494_01994_512` | 37.72 | 40.17 (+6.5%) | 40.17 (+6.5%) | 1 | 4, 0, 0 / 6, 0, 0 | no | 96, 0 / 96, 0 | 0.247 / 0.230 / 0.230 | 29 / 26 / 26 | 16 / 17 / 17 | 76.4 / 128.1 |
| `s3_00994_01994_00494_512` | 33.3 | 35.97 (+8.0%) | 35.97 (+8.0%) | 0 | 1, 0, 0 / 1, 0, 0 | yes | 66, 0 / 66, 0 | 0.217 / 0.189 / 0.189 | 28 / 25 / 25 | 8 / 8 / 8 | 74.5 / 120.0 |
| `s3_00994_02494_01494_512` | 29.82 | 30.78 (+3.2%) | 30.78 (+3.2%) | 0 | 9, 0, 0 / 9, 0, 0 | yes | 79, 0 / 79, 0 | 0.245 / 0.234 / 0.234 | 18 / 16 / 16 | 13 / 13 / 13 | 79.8 / 131.8 |
| `s3_01994_01494_00994_512` | 33.18 | 35.15 (+5.9%) | 35.15 (+5.9%) | 1 | 2, 0, 0 / 4, 0, 0 | yes | 56, 0 / 56, 0 | 0.286 / 0.264 / 0.264 | 18 / 17 / 17 | 2 / 3 / 3 | 62.6 / 97.6 |
| `s3_01994_01994_01494_512` | 36.71 | 37.57 (+2.3%) | 37.57 (+2.3%) | 0 | 0, 0 / 0, 0 | yes | 36, 0 / 36, 0 | 0.175 / 0.168 / 0.168 | 15 / 14 / 14 | 8 / 8 / 8 | 63.6 / 84.9 |
| `s3_02994_02494_01994_512` | 51.89 | 54.32 (+4.7%) | 54.32 (+4.7%) | 1 | 0, 0 / 1, 0, 0 | no | 119, 0 / 119, 0 | 0.293 / 0.271 / 0.271 | 26 / 23 / 23 | 7 / 7 / 7 | 79.0 / 132.6 |
| `s3_03494_01494_00494_512` | 25.2 | 25.87 (+2.7%) | 25.87 (+2.7%) | 2 | 3, 0, 0 / 5, 0, 0 | no | 70, 0 / 70, 0 | 0.249 / 0.236 / 0.236 | 13 / 11 / 11 | 10 / 10 / 10 | 70.2 / 115.6 |
| `s3_04494_00994_01494_512` | 32.59 | 33.68 (+3.3%) | 33.68 (+3.3%) | 1 | 1, 0, 0 / 2, 0, 0 | no | 78, 0 / 78, 0 | 0.235 / 0.220 / 0.220 | 25 / 23 / 23 | 13 / 13 / 13 | 74.2 / 126.2 |
| `s1_02494_01494_03994_512` | 34.31 | 34.93 (+1.8%) | 34.93 (+1.8%) | 0 | 0, 0, 0 / 0, 0, 0 | yes | 93, 1, 0 / 93, 1, 0 | 0.309 / 0.299 / 0.299 | 13 / 11 / 11 | 3 / 3 / 3 | 67.7 / 116.2 |
| `s1_08994_02494_03494_512` | 46.86 | 49.44 (+5.5%) | 49.43 (+5.5%) | 2 | 5, 0, 0 / 9, 0, 0 | no | 123, 0 / 123, 0 | 0.290 / 0.273 / 0.273 | 17 / 16 / 16 | 11 / 12 / 12 | 71.1 / 113.5 |
| `s1_09997_02497_03497_256` | 39.37 | 39.88 (+1.3%) | 39.88 (+1.3%) | 0 | 0, 0 / 0, 0 | yes | 17, 0 / 17, 0 | 0.418 / 0.404 / 0.404 | 3 / 3 / 3 | 2 / 2 / 2 | 13.2 / 18.3 |
| `s5_05497_01997_02997_256` | 39.91 | 42.6 (+6.7%) | 42.6 (+6.7%) | 0 | 1, 0, 0 / 1, 0, 0 | yes | 23, 0 / 23, 0 | 0.504 / 0.487 / 0.487 | 2 / 2 / 2 | 1 / 1 / 1 | 12.9 / 21.0 |
| `s5_05497_02497_02497_256` | 33.36 | 33.09 (−0.8%) | 33.09 (−0.8%) | 2 | 0, 0 / 3, 0, 0 | no | 25, 0 / 25, 0 | 0.400 / 0.390 / 0.390 | 7 / 6 / 6 | 0 / 0 / 0 | 13.7 / 21.6 |
| `s5_08994_02994_03994_512` | 43.48 | 44.58 (+2.5%) | 44.58 (+2.5%) | 2 | 2, 0, 0 / 6, 0, 0 | no | 34, 0 / 34, 0 | 0.212 / 0.199 / 0.199 | 8 / 6 / 6 | 2 / 2 / 2 | 58.8 / 76.3 |
| `s5_08997_02497_04997_256` | 43.35 | 47.16 (+8.8%) | 47.16 (+8.8%) | 0 | 2, 0, 0 / 2, 0, 0 | yes | 19, 0 / 19, 0 | 0.429 / 0.405 / 0.405 | 4 / 4 / 4 | 0 / 0 / 0 | 13.2 / 21.8 |
| `s5_11497_05497_03997_256` | 45.67 | 48.4 (+6.0%) | 48.4 (+6.0%) | 1 | 3, 0, 0 / 5, 0, 0 | no | 27, 0 / 27, 0 | 0.521 / 0.503 / 0.503 | 2 / 2 / 2 | 1 / 1 / 1 | 15.3 / 29.3 |
| `s5_15494_04494_02494_512` | 22.18 | 21.96 (−1.0%) | 21.96 (−1.0%) | 1 | 2, 0, 0 / 4, 0, 0 | yes | 68, 0 / 68, 0 | 0.195 / 0.186 / 0.186 | 20 / 18 / 18 | 5 / 5 / 5 | 66.1 / 98.9 |
| `s5_16997_03497_03997_256` | 22.22 | 22.39 (+0.8%) | 22.39 (+0.8%) | 0 | 1, 0, 0 / 1, 0, 0 | yes | 16, 0 / 16, 0 | 0.417 / 0.398 / 0.398 | 8 / 8 / 8 | 0 / 0 / 0 | 13.3 / 23.7 |

On the zone, the line restored 24 trimmed splines at its first stitch and none after (the gate: 11), where stage 1
found 7 trim joins it refuses and the gate does not. Its check's failing fibers went 336, 1, 0 (the gate's: 337, 1,
0). It lost or absorbed none of main's 5,770 fibers and wrote 5,687 (the gate: 5,685). Its row on the zone's cube is
the gate's, and both write 15 switching fibers there against main's 14. The line arm ran 1087.6 s and main 673.9 s (in
addendum 9's run, the gate 1136.2 s and main 688.7 s).

**The figures villa #2711 quotes, with the line**

main's column is this run's and equals addendum 9's; the gate's column is addendum 9's.

| figure, as #2711 quotes it | main | gate | line |
|---|---|---|---|
| zone: written-twice share | 0.120 | 0.106 | 0.107 |
| zone: fibers written | 5,770 | 5,685 | 5,687 |
| zone's cube: ERLpen gain, τ = 4 and τ = 2 | — | +4.2% and +1.5% | +4.2% and +1.5% |
| zone's cube: merges, τ = 2 | 92 | 93 | 93 |
| zone's cube: coverage, τ = 4 | — | +0.7% | +0.7% |
| Scroll 3: ERLpen gain, τ = 4 | — | +4.0% (+2.3% to +8.0%), up on 8 of 8 | +4.0% (+2.3% to +8.0%), up on 8 of 8 |
| Scroll 3: ERLpen gain, τ = 2 | — | +2.1% (+0.6% to +9.4%), up on 8 of 8 | +2.1% (+0.6% to +9.4%), up on 8 of 8 |
| Scroll 3: merges, τ = 2, summed | 439 | 443 | 443 |
| Scroll 3: written-twice share, median | 0.246 | 0.232 | 0.232 |
| Scroll 3: face crossings whole / broken / lost | 853 / 279 / 172 | 986 / 163 / 155 | 986 / 163 / 155 |
| Scroll 3: coverage, τ = 4, median | 0.3290 | 0.3315 | 0.3315 |
| Scroll 3: fibers written, summed | 5,237 | 5,138 | 5,138 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +5.5%), up on 3 of 4 | +2.2% (−1.0% to +5.5%), up on 3 of 4 |
| Scrolls 1 and 5, the four 512³ cubes: ERLpen gain, τ = 2, median | — | +0.8% | +0.8% |
| Scrolls 1 and 5, the four 512³ cubes: merges, τ = 2, summed | 278 | 282 | 282 |
| Scrolls 1 and 5, the four 512³ cubes: written-twice share, median | 0.251 | 0.236 | 0.236 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 4 | — | +2.2% (−1.0% to +8.8%), up on 8 of 10 | +2.2% (−1.0% to +8.8%), up on 8 of 10 |
| Scrolls 1 and 5, all ten: ERLpen gain, τ = 2, median | — | +1.3% | +1.3% |
| Scrolls 1 and 5, all ten: merges, τ = 2, summed | 326 | 329 | 329 |
| Scrolls 1 and 5, all ten: face crossings lost | 84 | 76 | 76 |
| Scrolls 1 and 5, all ten: coverage, τ = 4, largest change | — | 1.1% | 1.1% |
| all eighteen: most crossings lost beyond main's, per cube | — | 0 | 0 |

**Predictions**

| prediction | registered | measured | held |
|---|---|---|---|
| P1 (high) | with the line, no fiber main writes is lost or absorbed anywhere | 0 | yes |
| P2 (moderate to high) | `LINE_KEEPS_THE_GAIN` | `LINE_KEEPS_THE_GAIN` | yes |
| P3 (moderate) | the line's median gain at τ = 4 on Scroll 3 is within 0.2 points of the gate's | +4.01% against +4.01% | yes |
| P4 (moderate) | the gate's row exactly on the 3 Scroll-3 and 5 Scroll-1 and 5 cubes where stage 1 found no join the line newly refuses | 8 of 8 | yes |
| P5 (low) | on Scroll 3, no more switching fibers in total than the gate's 79 | 79 | yes |
| P6 (moderate to high) | at most twice main's time at the median over the eighteen cubes | 1.64 times | yes |

**What it shows**
1. **The line acts only where stage 1 found joins it refuses and the gate does not.** It restored more trimmed splines
   than the gate on exactly the cubes where stage 1 found such a join: 5 on Scroll 3 (28 restored against the gate's
   20), 5 on Scrolls 1 and 5 (31 against 16), and the zone (24 against 11). On the other 8 cubes it restored what the
   gate restored and wrote the gate's row exactly. Every restoration came at a cube's first stitch, and every cube
   took as many check rounds as with the gate.
2. **Where it acts, the output hardly moves.** Of the 10 cubes where it acts, its row is the gate's on 2 and on the
   zone's cube. On the other 8 it writes the gate's fibers in number, merges, face crossings and switching fibers;
   what moves is where a few voxels of written fiber lie, and the scores that follow from it. ERLpen at τ = 4 moves on one cube,
   `s1_08994_02494_03494_512`, from 49.44 to 49.43. On the zone it writes 2 more fibers than the gate, and the
   written-twice share goes from 0.1065 to 0.1067. Stage 1 labelled the joins the line refuses and the gate does not:
   on Scroll 3, 1 `same` and 5 `unassigned`; on Scrolls 1 and 5, 1 `same` and 7 `unassigned`; on the zone, 7
   `unassigned`; none `different`. On these cubes the line refuses copies and unlabelled joins, and buys nothing; what
   it is for is the eighth review's case.
3. **It costs the gate's time.** The line arm took 1.64 times main's time at the median over the eighteen cubes (1.30
   to 1.92) and 1.61 times on the zone; addendum 9's gate took 1.64 times (1.36 to 1.84) and 1.65 times.

### The review's construction on every close pair (described)

ScrollGT's 21 fiber cubes hold 595 pairs of distinct annotated fibers that come within 1.5 voxels of each other, and
8 whose closest 24-voxel stretch lies within 1.0 voxel. Each of the 8 was swept as the eighth review builds 777 and 261
(the script's docstring has the construction), 2,236 placements in all, in villa's own package at `a3ada154c`.

| cube | annotated fibers | closest 24-voxel median | voxels within 1 of each other | placements | main joins them | the trim splices them: at 1.0 | at 0.8 |
|---|---|---|---|---|---|---|---|
| `s1_00497_02497_02997_256` | 44 and 3 | 0.323 | 136 | 304 | 41 | 44 | 26 |
| `s1_00497_02497_02997_256` | 70 and 12 | 0.335 | 84.5 | 260 | 57 | 22 | 18 |
| `s1_00497_02497_02997_256` | 45 and 17 | 0.368 | 166 | 270 | 81 | 34 | 30 |
| `s1_00497_02497_02997_256` | 31 and 76 | 0.419 | 165 | 320 | 91 | 97 | 88 |
| `s1_00497_02497_02997_256` | 69 and 19 | 0.474 | 55 | 240 | 29 | 3 | 1 |
| `s1_00997_02497_02997_256` | 170 and 137 | 0.631 | 59 | 268 | 0 | 0 | 0 |
| `s3_00994_00494_01994_512` | 1408 and 648 | 0.575 | 17.5 | 262 | 0 | 0 | 0 |
| `s3_03494_01494_00494_512` | 777 and 261 | 0.712 | 22.5 | 312 | 17 | 4 | 0 |

* **777 and 261:** with the line at 1 voxel, the trim spliced the pair at 4 of 312 placements, the eighth review's
  seams 347 to 350 with its bend order; at 0.8, at none. main itself joins the pair at 17 placements, with the seam at
  x 308, 345 to 355 and 368 in one role and bend order or another.
* **648 and 1408, 137 and 170:** never spliced at either line, and never joined by main, though their closest
  24-voxel stretches lie a median 0.575 and 0.631 voxels apart (17.5 and 59 voxels of them within 1 voxel of each
  other).
* **The five pairs in `s1_00497_02497_02997_256`:** the trim joins them at both lines (200 placements at 1 voxel, 163
  at 0.8), and main joins them itself at 29 to 91 placements each.
  Each is one annotator's trace and a second trace 3 to 11 days later, by the annotation's names and dates, with 55 to
  166 voxels of them within 1 voxel of each other: most likely one fiber traced twice, which the trim is meant to
  join. Whether they are is not something these data settle.

So with the line at 0.8, no pair of distinct annotated fibers in ScrollGT's cubes that is not most likely one fiber
traced twice is spliced in the review's construction; at 1 voxel, 777 and 261 were the only one. The construction is
one: one fiber per block, opposing 1.6-voxel bends over the last 4 voxels, 2-voxel smoothing, the seam swept across
each pair's closest stretch. Its splice counts match the scratch sweep's for the Scroll-3 pairs both swept and for 137 and 170; on the Scroll-1
re-traces they differ a little (the scratch sweep: 204 of 1,358 placements at 1 voxel), since the scratch sweep took each
fiber's longest chain and this one the two chains that come closest.

**Limits**
1. Addendum 9's.
2. The line was chosen after the eighth review, not by addendum 9's 1% rule (which gives 1.0), and was then measured
   on the cubes it was not chosen on. On Scroll 3 it refuses 6 of the 562 `same` trim joins (the 1-voxel line: 5).
3. Two distinct traces lying parallel within 0.8 voxels over the whole overlap, without crossing, still join; the
   pair sweep found none among ScrollGT's annotations except the five likely re-traces.
4. The pair sweep tests one construction on ScrollGT's annotated pairs only. Other bends, smoothing, fits and
   unannotated fibers are not swept.
