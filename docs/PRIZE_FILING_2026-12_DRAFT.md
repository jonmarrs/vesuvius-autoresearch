# December 2026 Progress Prize — DRAFT (started 2026-12-07; not submitted)

**The December round opened 2026-12-03 17:56 UTC (2026-12-03 Pacific)** with villa
[#2858](https://github.com/ScrollPrize/villa/pull/2858) (merge `6d96303ad`):
* **deadline 11:59pm Pacific, December 31st, 2026**;
* form `https://docs.google.com/forms/d/e/1FAIpQLSf79zOCx905RYLP0LnlKZpOrlQfCu1oI7hApFwiQAPDJSwiew/viewform`.

`scripts/check_prize_form_rollover.py` passed on 2026-12-07 at 15:16 UTC: the form is titled “December 2026 Progress
Prizes”, answers HTTP 200 and accepts responses
([record](../reports/evidence/december_form_rollover_2026-12-07.json)), and again on 2026-12-24 at 21:59 UTC
([record](../reports/evidence/december_form_rollover_2026-12-24.json)). Read on both days, it asks what November's
did: full name, team description, an optional Discord display name, the URL list (required), "What is your
contribution?" with the same four parts (required), and the terms. These personal fields and consent are the owner's.

**For pasting, open this file. Never copy from terminal output.**

## The criteria changed on December 14

The rollover changed two lines of `scrollprize.org/docs/34_prizes.md`: the deadline and the form. The rest was the text
November's round opened with (villa `9c343a164`). Then [villa #3012](https://github.com/ScrollPrize/villa/pull/3012)
(merge `e1fc3e432`, 2026-12-14 Pacific) changed what villa favours
([record](../reports/evidence/december_criteria_change_2026-12-23.json)):
* **new:** "Show side-by-side comparisons with existing methods" on real data, as images, "on diverse real data, not just
  on one cherry-picked region";
* **changed:** results should improve "quantitatively" on real data, where it said "quantitatively and/or qualitatively";
* **unchanged:** the line for bug fixes, which asks for "before/after screenshots, logs, etc."

Read again on 2026-12-25, the Progress section is the text #3012 left, byte for byte. The page has changed twice since, both times
elsewhere: villa #3041 (2026-12-17) changed the number of First Letters prizes left, and [villa #3133](https://github.com/ScrollPrize/villa/pull/3133)
(2026-12-24 Pacific) closed that prize ([record](../reports/evidence/first_letters_prize_closed_2026-12-25.json)). Nothing below was filed for it, so
the text to paste is unchanged.

For what is claimed here: villa #2880 is a bug fix, so the unchanged line applies to it. Finding 141 is one place on one
scroll and has no side-by-side images, so it is weak evidence by the new line.

Villa #2450's sentences still apply:
* standalone analytic, auditing or evaluation tools are discouraged; work that directly advances unwrapping or ink
  detection is encouraged;
* fixes for issues that rarely or never cause problems in practice are unlikely to be awarded;
* small contributions in one month go in one bundled submission.

villa's 3D Ink Detection prize (#2830, opened 2026-12-01, deadline 2027-01-10) is a milestone prize with its own form.
It is not part of this round.

## Merged in December

* [villa #2880](https://github.com/ScrollPrize/villa/pull/2880) (merged 2026-12-16 Pacific by hendrikschilling, merge
  `801e4cc82`): lasagna, `init_snap.json` sets `model-init` and `init-mode`. Without them `fit.py` and VC3D's Lasagna
  panel stop at load with `stages_json: cylinder_seed missing required stage role(s): ['cyl_init']`. villa's review
  reproduced the error on main and recommended merging on 2026-12-13 Pacific at head `a2c170e`. The PR made no
  real-data run.
  * **On real data here** (PHerc. 211, no longer eligible: villa's published lasagna prediction and axis, and a seed on
    the winner's sheet; [record](../reports/evidence/villa_2880_init_snap_real_data_2026-12-18.json),
    [protocol and scripts](../repro/villa_2880_init_snap/README.md)): before #2880 the config stops at load in 2 s with
    that error. After it, the config loads and runs its first two stages, `init` and `opt` (1,500 steps in 49 s), then
    stops at the third, `snap` (`active loss 'pred_dt' missing forward artifact(s)`). That stage weights a `pred_dt`
    channel, and none of the 23 lasagna prediction sets villa publishes carries one
    ([listing](../reports/evidence/villa_published_lasagna_channels_2026-12-18.json), 2026-12-18). The weight is
    intended: of the same stage in `offset_snap.json`, hendrikschilling wrote on villa #2418 (2026-11-24 Pacific) "We
    are intentionally keeping `pred_dt` active in the final `snap` stage." With villa's own data the config now runs two
    of its three stages, and it still writes no surface. Given a `pred_dt` channel we built with villa's own builder
    from villa's published surface prediction, it runs all three and writes a surface in 209 s, a median 68 voxels
    from the winner's surface, with 6.9% of its 924 vertices within 10
    ([record](../reports/evidence/villa_2880_init_snap_pred_dt_2026-12-18.json)): it runs end to end, and at this
    seed its surface is not on the winner's sheet.
  * **A defect in that builder, found doing this:** villa's `_compute_pred_dt_slab` gives every voxel outside the
    predicted surfaces the same value, 80, the farthest distance the channel encodes, because it measures the outside
    distance on the bitwise inverse of a `uint8` mask, in which no voxel is background (since villa #836, 2026-04-27).
    One line fixes it. With it fixed, the same run writes its surface in 144 s, a median 107 voxels from the winner's
    surface (same record): at this seed the corrected channel pulls the surface further from the winner's sheet. From
    four more seeds about 200 voxels away it did so at all four
    ([record](../reports/evidence/villa_2880_init_snap_pred_dt_seeds_2026-12-19.json), protocol 4), so by the rule
    fixed before those fits, the defect went to villa as an issue, not as a fix:
    [villa #3069](https://github.com/ScrollPrize/villa/issues/3069), opened 2026-12-19.
  * **How often:** the config went without an init mode for 215 days, from villa #900 (merged 2026-05-15), which made
    `cylinder_seed` the default and added the check that raises the error, to #2880
    ([record](../reports/evidence/villa_init_snap_window_2026-12-18.json)). VC3D's panel lists every `.json` in the
    chosen config's folder by name (35 in `lasagna/configs`) and preselects none. No villa issue or PR quotes the
    error except #2880 and #2673, which fixed another config, so how many runs it stopped is not known.

## Closed without merge

Villa closed four PRs under its time limits, which close a PR after 14 days without activity or once it is 28 days old,
at a daily run scheduled for midnight Pacific unless labelled `keep-open`
([workflow](https://github.com/ScrollPrize/villa/blob/de139a60576dc1912442a7add451f553fecb4eb9/.github/workflows/pr-time-limits.yml#L5-L6)).
All four remain outside the December merge list. No villa PR of ours is open as of 2026-12-24.

* [villa #2465](https://github.com/ScrollPrize/villa/pull/2465) (the instance-label dtype note)
  on 2026-12-05, after 14 days without activity.
* [villa #2501](https://github.com/ScrollPrize/villa/pull/2501) (the ink detection check for a coarse pyramid level
  whose depth contradicts its declared Z scale, villa #2107) on 2026-12-09, once it was 28 days old. villa's review had recommended merging it on 2026-11-21 Pacific, and
  a community member's test against the real bucket on 2026-12-06 found no false positives. The same
  change was opened again as villa #2933 (below), which closed too.
* [villa #2711](https://github.com/ScrollPrize/villa/pull/2711), recommended 2026-12-06 Pacific at head `a3ada154c`:
  the fiber generator's seam trim, so VC3D's **Generate automated fibers** joins copies of one fiber that a block
  border cut.
  * **Its case in practice:** multi-block zones in VC3D. The review ran main and the PR on the same Scroll 3 crop with
    the pinned model: near-duplicate length fell from 9.5% to 6.4%, and two pairs of overlapping predictions each
    became one path along one hand trace. Those figures are the review's.
  * **Ours** ([finding 140](../reports/afv_generator_seam_repair.md), addendum 10,
    [record](../reports/afv_generator_join_line.json), `LINE_KEEPS_THE_GAIN`): on the default zone the written-twice
    share falls from 0.1202 to 0.1067; on the eight Scroll 3 cubes, penalised ERL against the hand traces at τ = 4
    rises on 8 of 8 (median +4.01%). Weighting the cubes by hand-traced length, the
    [merge penalty](../reports/afv_generator_seam_cost.md#how-much-of-the-run-length-gain-survived-the-merge-penalty)
    leaves 45% to 46% of the raw gain in expected run length at that tolerance.
  * **Cost on the default zone.** Starting from [cached predictions](../scripts/afv_generator_join_line.py),
    spline fitting, stitching and cleanup took 1,087.6 seconds against 673.9 for main (1.61×).
    The 1,087.6 seconds include 468.7 seconds in the trim stage, which can repeat stitching.
    This comparison excludes model inference and final AFV export. The trim holds the zone's fitted
    splines in memory. For a repeat, [verify the cached fields](REPOSITORY_AUDIT.md#resuming-the-default-zone)
    before comparing the two runs. The original timings predate the
    [field checks on both reads](REPOSITORY_AUDIT.md#checking-the-join-line-comparison).
    A repeat includes that work in both arms for the zone and the
    [individual cubes](REPOSITORY_AUDIT.md#paired-cube-reads-for-the-join-line-comparison).
    Loading the one-block crossing reference falls outside both arm timers.
  * **Cost and effect on the same inputs.** On the [eight Scroll 3 cubes](../reports/afv_generator_seam_cost.md),
    cached processing took 936.8 seconds against 580.3. Whole crossings rose from 853 to 986
    and [lost crossings](../reports/afv_generator_seam_cost.md#how-much-did-lost-crossings-fall)
    fell from 172 to 155. The extra 356.5 seconds work out to 2.68 seconds per net additional
    whole crossing or 20.97 seconds per net loss avoided. The
    [trim stage](../reports/afv_generator_seam_cost.md#how-much-time-went-into-trimming)
    took 376.6 seconds (2.83 per net additional whole crossing). The candidate's initial
    pass took 20.0 seconds less than main. Separate rounding accounts for the other 0.1 second.
    In a [replay of separate jobs](../reports/afv_generator_seam_cost.md#which-cubes-should-get-the-extra-stitching-pass),
    trimming the four cubes with the highest untrimmed duplicate share kept 79 of 133 net additional
    whole crossings but used 191.4 of 376.6 trim seconds, over half even before computing the ranking.
    Starting from cached fields, [running main to rank the jobs and refitting those four](../reports/afv_generator_seam_cost.md#does-screening-before-a-second-fit-save-time)
    would take 580.3 + 473.9 = 1,054.2 seconds before ranking costs, 117.4 seconds more than
    trimming all eight once. This assumes the first run discards the fitted splines.
    In a [replay with room for two fitted cubes plus the active job](../reports/afv_generator_seam_cost.md#how-many-fitted-cubes-need-to-stay-available),
    trimming those same four jobs cost at least 40.8 seconds less than trimming all eight
    once across all 40,320 orders, before ranking, storage and extra cleanup.
    [Charging a complete untrimmed run](../reports/afv_generator_seam_cost.md#can-a-different-eviction-rule-save-a-slot)
    for each skipped or discarded fit reduced that margin to 23.7 seconds.
    [Using the earlier untrimmed timings](../reports/afv_generator_seam_cost.md#does-the-saving-survive-a-second-untrimmed-timing)
    for the four skipped jobs and two discarded fits left the worst order
    between a 0.1-second saving and a 0.9-second loss. Allowing either timing
    per job widened that range to a 25.00-second saving through a 1.20-second
    loss. Two slots under the rank rule give no clear saving.
    Three slots plus the active job left at least 74.35 seconds before
    ranking and storage costs across those timing choices. With one slot,
    even keeping the most expensive fit lost time when the selected four
    arrived first.
    To test whether the time already spent preparing a fit can guide
    [which fits to keep](REPOSITORY_AUDIT.md#compare-seam-fit-eviction-by-rank-and-preparation-time),
    keep the same trim selection and compare costs within each arrival order.
    [Vary the preparation times used to decide eviction](REPOSITORY_AUDIT.md#vary-preparation-times-without-changing-the-price-of-refits)
    separately from the charges for repeating discarded work.
    The replay leaves actual overhead and peak memory unmeasured. Ranking includes
    [finding nearby fibers](REPOSITORY_AUDIT.md#time-the-duplicate-share-used-to-rank-fiber-jobs)
    on every cube. A [deferred trim](REPOSITORY_AUDIT.md#defer-a-seam-trim-without-fitting-the-blocks-again)
    lets the ranking use cleaned paths while retaining the fitted blocks. The selected four still added two switching paths.
    To avoid refits, [release fitted blocks as soon as each decision is certain](REPOSITORY_AUDIT.md#release-a-fit-when-its-rank-is-settled).
    For four selections out of eight this can still require four pending fits plus
    the active job. In a [check of the ranked runner](REPOSITORY_AUDIT.md#limit-pending-fits-in-the-ranked-seam-runner)
    with the recorded shares and synthetic paths, three slots required one
    refit in 576 of 40,320 arrival orders and none in the rest. The number
    of fits alone cannot establish peak memory. [Count the array storage](REPOSITORY_AUDIT.md#count-array-storage-in-pending-seam-fits)
    for the active and pending fits together, including shared buffers only once.
    [Check whether those arrays survive](preregistration/2026-12-30_fit_buffer_lifetime.md)
    after releasing a fit. A small view can keep the whole allocation alive.
    When repeating a discarded fit,
    [check the splines and exterior mask used for trimming](REPOSITORY_AUDIT.md#check-the-splines-before-trimming-a-refitted-job).
    Matching ranking paths can hide changes to short traces or to the CT
    mask used to remove fibers near the exterior. The timing replay excludes
    verification costs, including [saving a digest of the paths at ranking time](preregistration/2026-12-29_ranking_paths.md)
    when the slot limit can force a refit. In that case, also count the
    [cost of checking the scored paths](preregistration/2026-12-30_ranked_outputs.md)
    before trimming a retained fit and again for every job at return.
    A later job can overwrite even a skipped job's coordinates.
    Before treating a faster schedule as equivalent, [check the fitter response](REPOSITORY_AUDIT.md#check-fitter-response-before-skipping-a-trim)
    on every job, including those left untrimmed. Path counts alone cannot show
    whether the same points reach the fitter.
    [No rule selecting jobs at or above a duplicate share cutoff](../reports/afv_generator_seam_cost.md#can-a-duplicate-share-cutoff-decide-one-job-at-a-time)
    kept half the net crossing gain within half the trim time on Scroll 3.
    Looking back at the timings and hand traces, four sets of four cubes kept at least half
    the crossing gain in at most half the trim time without adding switching paths in total. Of those,
    [only two kept half the penalized ERL gain](../reports/afv_generator_seam_cost.md#do-affordable-crossing-gains-carry-over-to-hand-traces)
    at four voxels. All four did at two voxels. Both four-voxel passes added two merges on the same cube.
    [Even without a time limit](../reports/afv_generator_seam_cost.md#can-we-avoid-adding-merges-on-each-job),
    the five cubes with no increase in merges or switching paths together kept only 47% to 49%
    of the penalized ERL gain at four voxels.
    The [per-cube counts](../reports/afv_generator_seam_cost.md#which-windows-became-whole)
    imply that at least 16 broken windows became whole. They leave open whether any lost window
    became whole. All eight cubes gained whole crossings and had fewer losses,
    but the [share of written paths switching between hand traces](../reports/afv_generator_seam_cost.md#how-often-did-written-paths-switch)
    rose on all eight, from 77 of 5,237 (1.47%) to 79 of 5,138 (1.54%) overall. A whole crossing
    measures how well one path covers a window on a single-block prediction. Against
    [hand traces](../reports/afv_generator_seam_cost.md#how-much-more-of-the-hand-traces-did-the-trim-cover),
    the trimmed paths covered a net 3,782 to 4,195 more voxel lengths out of 2.06 million on
    those cubes at a four-voxel tolerance (84 to 95 extra seconds per 1,000, allowing for rounding).
    [Splits along hand traces](../reports/afv_generator_seam_cost.md#did-the-trim-reduce-fragmentation-along-hand-traces)
    fell from 30,903 to 28,927 at that tolerance. Only five of the eight cubes had fewer splits
    without more merges or switching paths. The [prediction grid](../reports/afv_generator_seam_cost.md#did-the-number-of-predictions-far-from-hand-traces-fall)
    gained a net 1,558 occupied voxels on Scroll 3, with a net increase of 197 to 390 beyond four voxels
    from any hand trace. Combining the [two distance tolerances](../reports/afv_generator_seam_cost.md#how-many-occupied-locations-had-to-change)
    shows that at least 421 locations lost predictions and at least 1,979 gained them, counting each cube separately.
    Distance alone cannot establish an error, and the counts cannot identify lost fibers.
    A [local fit check](REPOSITORY_AUDIT.md#check-whether-a-strip-weight-change-can-reproduce-a-fitted-tilt)
    asks whether changing the fiber weight alone can reproduce a tilt selected after a trim.
    In the separate constructed pair tests, [check both traces inside each path](REPOSITORY_AUDIT.md#check-both-traces-inside-a-seam-path)
    before interpreting an endpoint warning as a switch. A path can stay near the pair while
    leaving each individual trace. [Check the whole path against one trace at a time](REPOSITORY_AUDIT.md#check-whether-one-trace-stays-close-to-the-whole-path).
    For the fitter, [check whether a single hand trace supports all retained points](REPOSITORY_AUDIT.md#check-retained-fitter-points-against-one-hand-trace).
    Different traces can account for different points on the same strip.
    When [separating fitter losses by trace support](REPOSITORY_AUDIT.md#separate-fitter-losses-by-hand-trace-support),
    keep the original point weights. Longer strips can contribute more samples.
    Equal counts can also hide [gains and losses along the hand traces](REPOSITORY_AUDIT.md#measure-hand-traced-length-near-retained-points)
    when the retained points move.
    Even one trace can pass near the retained points and leave the
    [straight line between them](REPOSITORY_AUDIT.md#check-the-chords-between-retained-fitter-points)
    unsupported. This interpolation is a separate diagnostic.
    To isolate point placement, [hold the strip endpoints and point count fixed](REPOSITORY_AUDIT.md#hold-strip-endpoints-and-point-count-fixed)
    and [check both spacing rules](REPOSITORY_AUDIT.md#check-which-point-placements-meet-the-fitter-spacing).
    A corner that closes a gap can be too close to the preceding point.
    Preserve [the starting end of each fiber](REPOSITORY_AUDIT.md#check-which-end-starts-fiber-thinning)
    when comparing trims. Reversing the same path before thinning can change the samples.
    If the starting end varies by job, [check mixed directions](REPOSITORY_AUDIT.md#bound-the-trim-response-across-fiber-directions)
    before interpreting the mean loss change for a trim schedule.
    A [plane estimated from fiber directions](REPOSITORY_AUDIT.md#compare-a-fitted-plane-orientation-with-hand-traced-directions)
    can agree with hand-traced directions even on the wrong sheet.
    For [local estimates near the seam](REPOSITORY_AUDIT.md#check-local-plane-estimates-near-the-seam),
    compare the same reference edges even where only one arm resolves a plane.
    Check [distance along the hand trace](REPOSITORY_AUDIT.md#check-plane-position-against-the-hand-trace)
    separately. Matching the direction leaves the plane's offset unknown.
    A search centered on a hand trace uses its location. Also
    [fit at fixed sites before assigning the traces](REPOSITORY_AUDIT.md#fit-planes-before-assigning-hand-traces).
    [Split hand edges at grid boundaries](REPOSITORY_AUDIT.md#split-hand-edges-at-plane-grid-boundaries)
    to check whether the midpoint score depends on trace sampling.
    [Move the grid at fixed spacing](REPOSITORY_AUDIT.md#move-the-plane-grid-without-moving-the-trace)
    to check whether the direction of the trim effect depends on placement.
    [Check for projection jumps](REPOSITORY_AUDIT.md#check-projection-jumps-between-fitted-planes)
    where a trace crosses cells. Equal distances can hide disagreement about its position.
    [Compare positions along the same edges](REPOSITORY_AUDIT.md#compare-projected-positions-along-the-same-edge)
    to see how much the grid alone moves the projections compared with trimming.
    [Measure hand-traced length gained and lost near the planes](REPOSITORY_AUDIT.md#measure-hand-traced-length-near-fitted-planes)
    at the same locations across grids. Equal distances can hide a change in coverage.
    [Check direction on those same stretches](REPOSITORY_AUDIT.md#check-direction-on-the-same-length-near-the-plane).
    A trace can stay within four voxels while crossing the plane at right angles.
    For the timed shortcut, [separate gains retained from losses avoided](REPOSITORY_AUDIT.md#check-which-coverage-gains-survive-a-skipped-trim).
    Equal totals can cover different parts of the same trace.
    We have no evidence of a better fitted surface.
  * Villa closed it on 2026-12-21, after 14 days without activity (00:16 Pacific,
    [December 21 UTC snapshot](../reports/evidence/villa_open_prs_2026-12-21.json)).
    The [upstream stitcher at 728f25be](https://github.com/ScrollPrize/villa/blob/728f25be9a086c530cfaed82836b3da0036dc1db/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py)
    lacks the trim stage. These measurements describe the reviewed branch.
* [villa #2933](https://github.com/ScrollPrize/villa/pull/2933), recommended 2026-12-09 Pacific at head `56a19c6`:
  when Villa's group reader supplies the reference depth and declared Z scales, ink detection refuses a coarse
  level whose depth contradicts those scales (fixes villa #2107, reported by EhimenNathan). It resubmits #2501
  (above) with the same five files and lines, after the 28-day limit closed it. The rule is Bryant Le's, from the
  closed villa #2256.
  * For [flat inference](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1255-L1257),
    open the pyramid group and select the level with `--resolution`. Opening a coarse level as a
    standalone array skips the depth check because the [loader](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/volume_io.py#L93-L156)
    cannot compare it with the reference. If the group rejects the coarse level, select level 0 or
    rebuild the pyramid from the full stack. The check does not restore missing slices.
  * **Retrying with `--folder`.** A [matching TIFF](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1556-L1587)
    in `preds/` skips that direction before the depth check. Changing `--resolution` or rebuilding
    the input under the same name can leave the old prediction in place. Keep it for comparison.
    Give each retry an unused `--output-prefix` ([options](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1650-L1655)),
    for example `--output-prefix native01` with `--resolution 0`. Express `--roi` bounds in pixels at the
    requested resolution to cover the same area. Check `segments_ran` and `segments_skipped` in
    the completion log and look for the new TIFF. For an ROI run, verify `input_resolution`
    and `layer_indices` in the new [ROI sidecar](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1461-L1470).
    For a reverse run check that the indices descend. Reversing a truncated stack still uses
    the same stored planes. With a short stack, [check the padding and direction together](REPOSITORY_AUDIT.md#check-reverse-ink-runs-against-the-correct-native-planes).
    With `--direction both`, verify two new TIFFs **per segment**. A single folder run can
    skip one direction and write the other. Even at the same resolution, a retained map can
    use different layers. [Check both ROI sidecars](REPOSITORY_AUDIT.md#check-both-ink-directions-after-a-folder-retry)
    against the intended depth window before comparing maps.
    When checking a rebuild with two checkpoints, [compare signed changes at the same pixels](REPOSITORY_AUDIT.md#compare-ink-prediction-changes-across-checkpoints).
    Both can agree while [reducing contrast between labeled ink and bare papyrus](REPOSITORY_AUDIT.md#check-shared-changes-against-ink-labels).
    A small net change in ROC AUC can also hide reversals. On the same labeled cells,
    [count ink–bare pairs that switch order](REPOSITORY_AUDIT.md#count-ink-ranking-gains-and-losses-separately)
    in each direction before averaging across checkpoints.
    When pooling regions, [separate comparisons within and across regions](REPOSITORY_AUDIT.md#separate-local-ink-ranking-from-comparisons-across-regions).
    A higher pooled AUC can reflect differences in typical prediction scores
    between regions even when ink ranks worse within each one.
    Even within a region, better ranking of distant cells can mask a
    reversal [where labeled ink and bare cells share an edge](REPOSITORY_AUDIT.md#check-ink-ranking-across-adjacent-labeled-cells).
    If label placement is uncertain, [test small offsets](REPOSITORY_AUDIT.md#test-ink-ranking-at-small-offsets)
    using the same labeled cells throughout. A higher score at one offset
    does not establish where the labels belong.
    A lower squared error can also come from a shift in the mean prediction.
    [Separate that shift from changes in spatial error](REPOSITORY_AUDIT.md#separate-mean-shifts-from-spatial-ink-error)
    on the same labeled cells before attributing a gain to better localization.
    For a native retry, averaging each 4 × 4 footprint can hide misplaced ink.
    [Check the individual pixels](REPOSITORY_AUDIT.md#check-ink-detail-within-each-coarse-cell)
    against native labels, especially where ink and bare papyrus share a cell.
  * **Budgeting for level 0.** Flat inference [defaults to 50% overlap](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1685-L1698)
    with Hann blending. For 128 × 128 patches, a 512 × 512 crop takes 49 patches before occupancy filtering,
    compared with 16 patches at `--overlap 0`. The same area centered in a 1024 × 1024 input takes
    81 patches at the default because [the parent grid](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L303-L335)
    includes patches crossing the ROI boundary. Check the [selected patch count](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1346-L1356)
    and record stride and blend mode alongside runtime. Changing overlap can change the prediction.
    For a collection, [check the reader and count dense patches](REPOSITORY_AUDIT.md#count-the-dense-patches-affected-by-an-ink-depth-refusal)
    at each resolution. A group's share of the work depends on its dimensions and the final patch at each edge.
    When reducing overlap, [check for jumps at patch boundaries](REPOSITORY_AUDIT.md#check-for-jumps-at-native-ink-patch-boundaries)
    on the same area. Where labels exist, [check ink ranking across those boundaries](REPOSITORY_AUDIT.md#check-ink-ranking-across-patch-boundaries)
    separately. Smoother boundaries alone do not establish better ink detection.
  * **Preserving patch context.** Prefer `--roi` on the original input. Cropping the scan first can
    change the prediction even at the same resolution and overlap. For a dense 512 × 512 level-0
    input with 128-pixel patches and stride 64, `--roi 128 384 128 384` uses 25 patch origins.
    Extracting just that square retains only 9. To preserve all 25, extract [64, 448) on both axes
    with all depth planes and use `--roi 64 320 64 320` on the 384 × 384 extract. Record the crop
    origin and compare [patch positions](REPOSITORY_AUDIT.md#preserve-the-patch-grid-when-retrying-ink-inference)
    in original pixels. Equal counts alone can hide a shifted grid.
    For other dense inputs, [dense_roi_crop](../repro/sota_data/ink_roi.py) gives the full patch
    extent and translated ROI. Keep the final patch aligned too. Ending an extract early can move
    that patch even when the first patch and total count agree. The sidecar's `parent_grid_retained`
    refers to the input opened for that run. For an extract, [check the grid against the original scan](REPOSITORY_AUDIT.md#check-an-ink-extract-against-the-original-scan)
    using its saved offset and local ROI. Check occupancy separately.
  * Even with `--resolution 0`, flat inference on a group [checks occupancy](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L411-L437)
    to decide which patches to run. It prefers [level 3](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L56).
    In a partial local copy, a missing scan chunk can read as zero. Even a nonzero patch count
    can hide omissions. [Bound the selected patch count](REPOSITORY_AUDIT.md#bound-ink-patch-counts-with-missing-scan-chunks)
    using the verified portion of the scan. Even with a complete scan, [check the native layers under skipped patches](REPOSITORY_AUDIT.md#check-native-input-under-skipped-ink-patches)
    and whether overlapping patches still cover the same positions. Even with full coverage, dropping a patch
    can change blending. When comparing native retries over overlapping regions, [count each parent pixel once](REPOSITORY_AUDIT.md#count-changed-ink-predictions-once-per-parent-pixel).
    For a label check, verify supervision as well as the validation mask. Where labels are missing,
    [bound the change in error](REPOSITORY_AUDIT.md#bound-ink-error-when-validation-labels-are-missing)
    before drawing conclusions from changes in the TIFF.
    For binary masks, [test the existing cutoff](REPOSITORY_AUDIT.md#check-whether-an-ink-cutoff-transfers-after-a-depth-rebuild)
    on both maps before adjusting it. Keep the scored region out of cutoff selection.
    Report ink recall alongside [false positives on bare papyrus](REPOSITORY_AUDIT.md#check-false-positives-on-bare-papyrus-after-an-ink-rebuild).
    A limit set on other regions can fail on the region being scored.
    After recording the held-out result, [check whether any cutoff can meet both targets](REPOSITORY_AUDIT.md#check-whether-any-ink-cutoff-can-meet-both-targets).
    Keep that retrospective calculation separate from the held-out score.
    If two checkpoints must flag the same cell, [test their joint cutoffs](REPOSITORY_AUDIT.md#check-joint-ink-cutoffs-on-the-same-cells)
    on held-out regions. Report how many regions meet both targets.
    Pooled recall and false positive rates can hide regional failures.
    To check what the second score adds, [give both rules the same calibration labels](REPOSITORY_AUDIT.md#match-calibration-labels-when-comparing-one-ink-score-with-two).
    Optimizing for ink hits within the same false positive budget can change which cells a single map flags.
    After scoring, [check whether one cutoff pair could meet the targets across regions](REPOSITORY_AUDIT.md#check-whether-one-pair-of-ink-cutoffs-can-work-across-regions).
    A different pair might work in each region even when no single pair works everywhere.
    At that shared ceiling, [count how many other regions must exceed the false positive cap](REPOSITORY_AUDIT.md#count-false-positive-cap-violations-at-shared-ink-cutoffs).
    A region with too few hits can still respect the cap.
    Before reusing cutoffs after a rebuild, [check the same regions on both inputs](REPOSITORY_AUDIT.md#check-the-same-ink-cutoffs-on-the-same-regions-after-a-rebuild).
    Equal success counts can hide a change in which regions pass.
    Test whether [counting training regions meeting both targets](REPOSITORY_AUDIT.md#select-ink-cutoffs-by-the-number-of-regions-meeting-both-targets)
    when selecting cutoffs helps on held-out regions. Report ink hits forgone.
    Separately [require the false positive cap in every calibration region](preregistration/2026-12-30_ink_regional_cap.md).
    Count held-out regions above the cap and those with no calls on known cells.
    To check whether two half-map shifts give a representative control,
    [score all circular shifts](REPOSITORY_AUDIT.md#check-ink-decisions-across-circular-shifts)
    with the same cutoffs and fixed labels. Keep the original alignment for reporting.
    For [small offsets without wrapping](REPOSITORY_AUDIT.md#check-ink-decisions-at-small-offsets-without-wrapping),
    require support across the full window. Compare gains and losses on the same labeled cells.
    To check whether one region drives the comparison, [remove it from
    calibration as well as scoring](REPOSITORY_AUDIT.md#remove-a-region-from-ink-calibration-and-scoring).
    Its labels can change calls in the remaining regions.
    When recalibrating, [apply both cutoff pairs to both sets of maps](REPOSITORY_AUDIT.md#separate-changed-ink-maps-from-changed-cutoffs).
    A new cutoff can undo a change on the same cell.
    To check sensitivity to local placement, [pair false positives with adjacent misses](REPOSITORY_AUDIT.md#bound-ink-errors-from-one-cell-moves).
    Keep exact hits fixed and count each missed cell at most once.
    Before discarding small detections, [measure connected areas](REPOSITORY_AUDIT.md#check-the-size-of-connected-ink-detections)
    on the full prediction. Masking unlabeled calls first can split a detection.
    To [bound what rejecting whole detections can fix](REPOSITORY_AUDIT.md#bound-what-rejecting-whole-ink-detections-can-fix),
    count ink hits and false positives in each detection separately.
    If the log shows zero patches on a known nonempty region, the [all-zero TIFF](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1447-L1458)
    can come from scheduling alone. Restore the scan chunks or read the verified level-0 array directly
    to bypass the group scan. This is a local cache precaution. The depth check does not verify occupancy.
  * **Its case in practice:** flat ink inference and the ink dataset, on villa's published ink surface volumes. A
    community member's test of the same change against the real bucket (on #2501, 2026-12-06) opened all 32 published
    `ink/` surface volumes: the 17 that still have #2107's defect are refused at levels 1 to 5 and open at level 0,
    and the other 15 open at every level. Those figures are the community member's.
  * Villa closed it on 2026-12-24, after 14 days without activity (00:13 Pacific,
    [December 24 snapshot](../reports/evidence/villa_open_prs_2026-12-24.json)). villa's main lacks the check: the
    notes above describe the closed branch.

## Done here since the November filing, not in villa

* **A scroll axis 15 sheets off still reads PHerc. 211's text** (finding 141, 2026-11-30, after November's filing on
  2026-11-29; [report](../reports/first_letters_0211_axis_tolerance.md),
  [record](../reports/first_letters_0211_axis_tolerance.json)). At the place PHerc. 211's First Letters prize was
  won, the band fit with the published axis moved 15 sheets reads the winner's map at r 0.8161 on 0.7552 of the mask
  cells along the crush and r 0.8362 on 0.6496 across it, against r 0.8247 on 0.8309 with the published axis
  (`TOLERATES_15_SHEETS_PARTLY`). It is what lets a band of a scroll with no published axis be fitted on villa's
  estimated axis, with the windings near it marked unreliable in advance.
* **Which volume and which reader to read from** (findings 158, 161 and 162, 2026-12-25 to 2026-12-28; reports on
  [the volumes](../reports/new_reconstruction_ink.md), [tuning](../reports/tuned_reader_v5.md) and
  [the readers](../reports/studio_vs_reader_v5.md)). They measure villa's volumes and other people's readers, and add no
  reader or volume of our own.

**Not filed: what limits reading at PHerc. 0358's letters** (findings 148 to 154, 2026-12-20 to 2026-12-23). PHerc.
0358's First Letters prize was awarded on 2026-12-17 (villa #3041), so work on it may be filed. At the winners' letters:
* the community's Reader V3 agrees with the winners' map at r 0.9463 on the winners' surface and 0.7159 on ours, on the
  same cells (finding 151, [report](../reports/first_letters_0358_v3_on_winner_surface.md)), so our surface is what costs
  us there;
* villa's automatic tracers jumped between sheets or stopped short on a test window (finding 152,
  [report](../reports/first_letters_0358_local_trace_pilot.md));
* correcting a trace by eye did not help: over the whole letter zone, with unreached cells counted as blank, it scores
  Z 0.2832 against 0.4639 for our windings (finding 153, [report](../reports/first_letters_0358_corrected_trace.md));
* surfaces grown by villa's winding surface model did not help either: they jump between sheets, and the one that
  reaches the most scores Z 0.2337 (finding 154, [report](../reports/first_letters_0358_winding_surface.md)).

It says where the loss is, at one place, and gives no better surface. The criteria discourage analytic work that does not
itself advance unwrapping, so the recommendation is to leave it out of (1) to (4).

**Not filed: villa's 3D Ink Detection prize pilot** (finding 143, 2026-12-07;
[report](../reports/ink3d_v3_student.md)). villa's `stos` 3D U-Net, fine-tuned at 9 µm on Reader V3's reading of
PHerc. 0125's band, scores 0.588 mean AUC on villa #2877's public PHerc0841 benchmark at 9.366 µm, against 0.550 for
`stos`. That is below the 0.65 line we registered, so the route stopped, and on 2026-12-09 the owner closed it.
It would not be filed in any case:
* it was trained on a still-eligible scroll's read, which the line below excludes;
* its checkpoint is not released, and the criteria favour released weights.

Not for this filing: anything made from a still-eligible scroll. That includes the band reads of eligible scrolls,
their costs and geometry among them (finding 142, PHerc. 0257; finding 144, PHerc. 0191), the fits of finding 145
(PHerc. 0813 and 0826), and any ranking of their windows.

## "What is your contribution?"

A draft for the owner's review; paste from this file, from **(1)** to the end of **(4)**. It claims only what merged
in December, villa #2880, and names three supporting items as such. Every number below comes from a record, and a test
holds them to the same values.

**For the owner, not for pasting.** As of 2026-12-28 December's case is thin. The criteria say fixes for issues that
rarely cause problems are unlikely to be awarded, and how often #2880's error stopped anyone is not known. On villa's
published data alone the config still writes no surface. Whether to file this month is the owner's decision. No villa
PR of ours is open, so waiting for the deadline adds nothing already under way. The `pred_dt` builder defect is
reported, as villa #3069 on 2026-12-19, but as an issue, not a fix, so (1) to (4), which claim only what merged, leave
it out; the #2880 section above names it. The item on volumes and readers was added on 2026-12-28. Its gains are
measured on real data, which the criteria ask for, but it compares other people's work, and they discourage evaluation
that stands alone. They also ask for side-by-side images, and here those do not help: by a rule fixed before looking
([script](../repro/new_reconstruction/side_by_side.py)), the crops show no readable letter from either volume. So none
is attached, and (2) says so.

**(1) Which scroll data.**
* PHerc. 211, whose First Letters prize has been awarded, at the place it was won: villa's published lasagna
  prediction set, surface prediction and scroll axis for it, and the winner's published surface (CC BY-NC 4.0) as the
  reference.
* villa's lasagna config `init_snap.json`, before and after #2880.
* Scrolls 1, 3 and 5, through ScrollGT's 21 fiber cubes, for the outside submission in (2).
* For finding 141: our band fit of PHerc. 211's public CT, surface prediction, lasagna and spiral tracks, read by
  Studio, the ink reader that won there.
* For findings 158, 161 and 162: villa's old and new reconstructions of PHerc. 0009B, 0343P and 1447, with villa's
  published surfaces, ink maps and hand-refined ink labels.

All of it on one RTX 4090, on a 4-core, 31 GB host.

**(2) How it increases the probability of reading.**
* **Merged into villa this month:** [villa #2880](https://github.com/ScrollPrize/villa/pull/2880), merged on
  2026-12-16. `init_snap.json` is one of the lasagna configs that `fit.py` runs and VC3D's Lasagna panel offers. For
  215 days it stopped at load. On real data at PHerc. 211, before #2880 it stops in 2 s; after it, it runs its first
  two stages on villa's published data, and, given a `pred_dt` channel built with villa's builder from villa's
  published surface prediction, all three, writing a surface in 209 s. From the five seeds tried with that
  channel, the surfaces are a median 19 to 68 voxels from the winner's, so the fix lets the config run; it does not
  show a good surface.
* **Supporting, done here:** at the place PHerc. 211's prize was won, a band fit on the published axis moved 15 sheets
  still reads the winner's map, at r 0.8161 along the crush and r 0.8362 across it, against r 0.8247 with the
  published axis (finding 141). It covers less of the text: 0.7552 and 0.6496 of the mask cells, against 0.8309. So a
  band of a scroll with no published axis can be fitted on villa's estimated axis where that estimate is within about
  15 sheets, the one offset tested, with the windings near the axis marked unreliable in advance.
* **Supporting, done here: which volume and which reader to read from.** On 2026-12-23 villa published new
  reconstructions of 19 scrolls and pieces. villa's reader `ink_9um`, never trained on PHerc. 0009B or 0343P, agrees
  better with villa's ink map of a separate, finer scan when it reads their 26 published surfaces from the new volumes:
  mean r 0.1898 against 0.1307, a gain of 0.0591 (95% interval 0.0524 to 0.0656), on 25 of 26 surfaces (finding 158).
  Sharpening the old volume recovers 0.084 of that gain. Both scores are low: in a crop of the surface with the median
  gain of each piece, neither map shows a readable letter. Reader V3, trained on parts of both pieces, gains 0.0043,
  which is not clear of zero. On PHerc. 1447, against hand-refined labels, the community's Reader V5 beats Studio, the
  reader that won PHerc. 211's prize, by 0.0308 of ROC AUC on the new volume (0.0160 to 0.0473; finding 162). Training
  Reader V5 further on the new volumes lowered it there by 0.0347 (finding 161). So: read from the new volumes, with
  Reader V5 as released. Others asked about the volumes too: keethesh found a gain on PHerc. 1447, LynnHenry no clear
  difference on PHerc. 0172.
* **Supporting, used by others:** ScrollGT, our benchmark, received its first leaderboard submission from outside this
  project on 2026-12-17, on its 21 fiber cubes: Loomline, a fiber tracer whose author says an AI agent prepared it
  ([issue #19](https://github.com/jonmarrs/scrollgt/issues/19)). Its unmodified code gave the submitted scores here on
  all 21 cubes, and its rows are now published beside villa's neural tracer and ours. Against connected components, its
  merge-penalized expected run length is higher on 21 of 21 cubes and its raw one is lower on 21 of 21, so it does not
  clear the benchmark's bar, which is both.

**(3) What it enables that was not possible before.**
* Running villa's `init_snap.json` from VC3D's Lasagna panel or `fit.py`: before #2880 it never got past load. On
  villa's published data it now runs two of its three stages; given a `pred_dt` channel, it writes a surface.
* Fitting a band of a scroll with no published axis on villa's estimated axis, within the limits in (2).
* Choosing the reconstruction and the ink reader for a new read from measurements, on the pieces named in (2).

**(4) Evidence.**
* villa #2880: villa's review reproduced the error on main and recommended merging on 2026-12-13 Pacific. In our run
  before the fix, the log ends in `stages_json: cylinder_seed missing required stage role(s): ['cyl_init']`, with no
  stage completed. Our runs before and after it on real data, each with its protocol written before it ran:
  `repro/villa_2880_init_snap/` and the records in `reports/evidence/` (`villa_2880_init_snap_real_data_2026-12-18.json`,
  `villa_2880_init_snap_pred_dt_2026-12-18.json`, `villa_2880_init_snap_pred_dt_seeds_2026-12-19.json`,
  `villa_published_lasagna_channels_2026-12-18.json`, `villa_init_snap_window_2026-12-18.json`).
* Finding 141, registered before either fit ran: `reports/first_letters_0211_axis_tolerance.md` and its record.
* Findings 158, 161 and 162, each registered before its maps were scored: `reports/new_reconstruction_ink.md`,
  `reports/tuned_reader_v5.md`, `reports/studio_vs_reader_v5.md` and their records.
* The ScrollGT submission: `reports/evidence/scrollgt_issue19_loomline_2026-12-24.json`, and ScrollGT's
  `baselines/BASELINES.md`, which also says what was not checked.
* Every figure is bound by a test to the record that produced it:
  https://github.com/jonmarrs/vesuvius-autoresearch

## Required disclosure — include it

* **Predictions that failed this month**, as each protocol or report records them:
  * #2880 with a `pred_dt` channel (protocol 2): a median within the opt stage's 13.28 voxels of the winner's
    surface, predicted at about 50%, not held (67.56). Its other prediction, that a surface is written (about 65%),
    held;
  * the same run with a defect in villa's `pred_dt` builder fixed (protocol 3; reported as villa #3069): a surface nearer the winner's than 67.56 voxels, predicted at about 75%, and a
    median within 13.28, about 50%, neither held (106.92);
  * finding 141: arm long `AXIS_READS_PARTLY` predicted, `AXIS_READS_ALIKE` found;
  * finding 158: no real difference between the volumes predicted at 50%, a gain at 20%; a gain found;
  * finding 161: a tuned Reader V5 that beats the released one predicted at 40%, one that loses to it at 13%; it lost.
* **A correction:** finding 158 was first published with its answer key 7 pixels out of place (villa issue #2243,
  reported by evilaliv3). The figures in (2) are the corrected ones; the first gain was 0.0538.
* **Licences:** the winner's surface, Studio's weights and outputs, and Reader V5's weights are CC BY-NC 4.0
  (non-commercial), and we use them under that licence.
* **ScrollGT, inkdelta and inkagree** are evaluation tools and are not claimed here. ScrollGT is named in (2) only for
  its use by others.

## Filing-day checklist

1. Re-read the **whole** Progress section at current upstream: deadline, form and criteria.
2. Run the rollover check. Exit 1 means stop. If January's rollover has merged, file at the December form above.

   ```sh
   python3 scripts/check_prize_form_rollover.py \
     --form https://docs.google.com/forms/d/e/1FAIpQLSf79zOCx905RYLP0LnlKZpOrlQfCu1oI7hApFwiQAPDJSwiew/viewform \
     --expected-title 'December 2026 Progress Prizes'
   ```
3. Re-record the PRs (`python3 -I scripts/record_villa_pr_facts.py reports/evidence/villa_open_prs_YYYY-MM-DD.json
   --since 2026-12-01 2880 2711 2933 2501 2465`, then point `tests/test_december_prize_draft.py` at it). List every
   villa PR of ours merged in December in the URL field, in "Merged in December" and in the contribution, each with its
   "(merged YYYY-MM-DD Pacific)" date, then run
   `scripts/check_filing_upstream_claims.py --month 2026-12 --filing docs/PRIZE_FILING_2026-12_DRAFT.md`.
   It must pass. It also checks the linked top-level entries under Open and Closed without merge.
4. For each item, state the measured before → after on real data and how often the problem occurs.

## URL field

```text
https://github.com/ScrollPrize/villa/pull/2880
```
