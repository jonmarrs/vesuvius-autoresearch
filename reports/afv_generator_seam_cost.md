# What did the extra stitching time buy on the same cubes?

December 26, 2026 · Villa #2711 · Secondary analysis of finding 140, addendum 10

**All 18 cubes gained whole crossings. Three also gained a switching
path.** On the eight Scroll 3 cubes the reviewed trim took an extra
356.5 seconds for a net increase of 133 whole crossings. That works
out to 2.68 extra seconds per net additional whole crossing. A user
reusing predictions pays the extra processing time even on cubes
where switching increases.

## Same inputs, with and without trimming

Read each arrow from untrimmed to the reviewed 0.8-voxel line. The
first four measurements are totals. The next two count cubes with
more whole crossings, then the subset with no increase in switching
paths. Both use all cubes in that row as the denominator.

| Scrolls, size | Seconds | Whole | Lost | Switches | More whole | Also no more switches | s/net gain | Drop one (s) | Undefined drops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 580.3 → 936.8 | 853 → 986 | 172 → 155 | 77 → 79 | 8/8 | 6/8 | 2.68 | 2.44–3.09 | 0 |
| 1 and 5, 512³ | 263.7 → 404.9 | 374 → 430 | 58 → 51 | 21 → 22 | 4/4 | 3/4 | 2.52 | 2.31–2.91 | 0 |
| 1 and 5, 256³ | 81.6 → 135.7 | 199 → 214 | 26 → 25 | 4 → 4 | 6/6 | 6/6 | 3.61 | 3.12–4.01 | 0 |

The [registered prediction](../docs/preregistration/2026-12-25_seam_cost.md)
held for both 512³ groups. Removing any one cube left a positive net
gain. The 256³ group also passed that check. We made no prediction
for it. The ranges show how the pooled cost changes when omitting
each cube in turn. They measure sensitivity to cube choice. We have
only one timing per arm per cube, with main first, rounded to 0.1 s.

## How much time went into trimming?

On Scroll 3 the trim stage used **2.83 seconds per net additional
whole crossing**. The observed extra wait was **2.68 seconds** per
net gain. Each candidate run first produced the same untrimmed paths
as main. That initial pass took 560.3 seconds across the eight cubes,
compared with 580.3 seconds for main.

Times below are sums in seconds. Extra is the recorded candidate
total minus main. The gap compares the trim timer with that extra
time. The three counts classify cubes by the sign of the gap after
allowing for rounding.

| Scrolls, size | Main | Initial | Trim | Extra | Trim − extra | Positive / unresolved / negative | Trim s/net gain |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 580.3 | 560.3 | 376.6 | 356.5 | +20.1 ± 1.20 | 7 / 0 / 1 | 2.83 |
| 1 and 5, 512³ | 263.7 | 255.7 | 149.1 | 141.2 | +7.9 ± 0.60 | 4 / 0 / 0 | 2.66 |
| 1 and 5, 256³ | 81.6 | 77.0 | 58.5 | 54.1 | +4.4 ± 0.90 | 5 / 1 / 0 | 3.90 |

Both [registered checks](../docs/preregistration/2026-12-25_seam_stage_time.md)
held. On Scroll 3 the pooled gap remained positive after rounding,
and seven of eight cubes had a positive gap. We predicted at least
six. On the remaining cube the trim timer fell 1.0 second short of
the observed increase. One 256³ cube had no detectable gap.

The [recorder](../scripts/afv_generator_seam_repair.py) rounds each
stage and the total separately. For Scroll 3 the stages sum to 936.9
seconds while the runs total 936.8. Allow ±0.05 seconds each for trim,
candidate total and main, or ±0.15 per cube. The bounds cover rounding
only. Main ran first. Its timer includes scratch directory cleanup,
which the candidate charges to the trim stage. We cannot attribute the
initial timing difference to faster fitting or predict how much time
a change to the trim algorithm would save.

## Which cubes should get the extra stitching pass?

**Choosing the four Scroll 3 cubes with the highest untrimmed duplicate
share kept 79 of 133 additional whole crossings but missed the time
budget.** Those four used 191.4 of 376.6 trim seconds, 3.1 seconds over
half. They also accounted for both additional switching paths. The
[registered rule](../docs/preregistration/2026-12-26_seam_priority.md)
passed the gain test and failed the time test in all three groups.
The result held using the extra time between complete cached runs.

Rank separate jobs by the [share of untrimmed length](../scripts/afv_generator_block_seams.py)
within 1.5 voxels of another fiber of the same family. Use the recorded
four decimals and break ties by ascending cube ID. This requires no
labels. On Scroll 3 the cutoff fell between 24.75% and 24.48%. In the
512³ comparison group the rule selected both Scroll 1 cubes and left
out both Scroll 5 cubes, so scroll and rank are confounded there.

Each pair below gives the selected half first and the remaining half
second. Gains, losses avoided and switching changes compare the reviewed
line with main on the same jobs. The earlier gate supplies only a
crossing check against main. The second table counts **all** ways to
choose half the jobs, including the two halves in the first table.

| Scrolls, size | Whole gain | Losses avoided | Switch change | Gate whole gain | Trim s | Extra s |
|---|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 79 / 54 | 9 / 8 | +2 / +0 | 79 / 54 | 191.4 / 185.2 | 185.7 / 170.8 |
| 1 and 5, 512³ | 40 / 16 | 3 / 4 | +1 / +0 | 40 / 16 | 94.4 / 54.7 | 90.9 / 50.3 |
| 1 and 5, 256³ | 9 / 6 | 0 / 1 | +0 / +0 | 9 / 6 | 32.5 / 26.0 | 30.7 / 23.4 |

| Scrolls, size | Choices | Trim pass / unresolved / also no more switches | Extra pass / unresolved / also no more switches |
|---|---:|---:|---:|
| 3, 512³ | 70 | 11 / 1 / 4 | 11 / 2 / 5 |
| 1 and 5, 512³ | 6 | 1 / 0 / 0 | 1 / 0 / 0 |
| 1 and 5, 256³ | 20 | 0 / 0 / 0 | 0 / 2 / 0 |

A pass requires at least half the net whole gain and at most half the
time. Compare the selected jobs with the remaining jobs. Each timer
enters the difference once. Allow ±0.05 seconds per job for trim and
±0.10 for extra time. The middle count meets the gain test but the
time comparison is unresolved under these conservative rounding limits.
The last count is a subset of definite passes with no net increase in
switching paths.

On Scroll 3 only four of 70 choices definitely met both targets on
the trim timer without increasing the switch count. These counts tell
us what was possible in hindsight. The choices overlap and supply no
independent trials. On the 256³ cubes no choice passed on trim time.
Using extra time instead left two choices unresolved and no definite
passes. The ranking itself would take additional unmeasured work.
This replay treats each cube as a separate job. It cannot tell
us what would happen if we skipped parts of a connected zone.

## Do affordable crossing gains carry over to hand traces?

**Only two of four choices kept half the gain against hand traces
at four voxels.** The [prediction that all four would pass](../docs/preregistration/2026-12-26_seam_budget_erl.md)
failed. Two choices each gained 72 whole crossings without adding
switching paths. One kept 39% to 40% of the improvement in
[merge-penalized expected run length](#how-much-of-the-run-length-gain-survived-the-merge-penalty)
(ERL), the other 55% to 57%. Counting whole crossings alone would
give both the same credit.

These are all four Scroll 3 choices that definitely used at most half
the trim seconds, kept at least half the net whole crossing gain and
did not increase switching paths in total. Jobs are numbered from
highest to lowest duplicate share on main, as above.

| Job ranks | Trim s | Whole gain | Switch change | Share of penalized ERL gain | Merge changes in rank order |
|---|---:|---:|---:|---:|---|
| 1, 3, 5, 8 | 185.8 | 81 | +0 | 39% to 40% | +0, +0, -4, +0 |
| 1, 3, 6, 8 | 182.7 | 72 | +0 | 39% to 40% | +0, +0, +0, +0 |
| 1, 3, 7, 8 | 177.3 | 84 | +0 | 54% to 55% | +0, +0, +2, +0 |
| 1, 6, 7, 8 | 185.1 | 72 | +0 | 55% to 57% | +0, +0, +2, +0 |

The separate prediction about the four highest duplicate shares
held. Together they kept 54% to 55% of the ERL gain at four voxels,
but exceeded half the trim time and added two switching paths.
The first two percentage columns below compare these ranked halves
within each group. The last two columns instead count choices from
the earlier budget screen, using the trim or extra timer. A dash
means no choice qualified. The gate control scores the same jobs
selected using the reviewed line and its timers.

| Scrolls, size | Tolerance | Score | High share jobs | Remaining jobs | Trim pass / unresolved / fail | Extra pass / unresolved / fail |
|---|---:|---|---:|---:|---:|---:|
| 3, 512³ | 4 | line | 54% to 55% | 45% to 46% | 2 / 0 / 2 | 3 / 0 / 2 |
| 3, 512³ | 4 | gate | 54% to 55% | 45% to 46% | 2 / 0 / 2 | 3 / 0 / 2 |
| 3, 512³ | 2 | line | 67% to 69% | 31% to 33% | 4 / 0 / 0 | 5 / 0 / 0 |
| 3, 512³ | 2 | gate | 67% to 69% | 31% to 33% | 4 / 0 / 0 | 5 / 0 / 0 |
| 1 and 5, 512³ | 4 | line | 93% to 95% | 5% to 7% | — | — |
| 1 and 5, 512³ | 4 | gate | 93% to 95% | 5% to 7% | — | — |
| 1 and 5, 512³ | 2 | line | 81% to 88% | 12% to 19% | — | — |
| 1 and 5, 512³ | 2 | gate | 81% to 88% | 12% to 19% | — | — |
| 1 and 5, 256³ | 4 | line | 95% to 97% | 3% to 5% | — | — |
| 1 and 5, 256³ | 4 | gate | 95% to 97% | 3% to 5% | — | — |
| 1 and 5, 256³ | 2 | line | 86% to 89% | 11% to 14% | — | — |
| 1 and 5, 256³ | 2 | gate | 87% to 89% | 11% to 13% | — | — |

At two voxels all four Scroll 3 choices passed. Using extra processing
time instead of the trim timer gave three passes out of five at four
voxels and five out of five at two. The choices share jobs and were
identified in hindsight. Ranking jobs by duplicate share needs only
main predictions. Checking the switch count requires hand traces
and both outputs. These four choices therefore cannot tell an
operator which jobs to trim in advance.

For each job multiply its change in penalized ERL by its hand-traced
length. Keep unselected jobs on main. The full annotated length
cancels when comparing gains. For selected and remaining sums A and B,
bound A/(A+B) at all four corners of their ranges, allowing ±0.01
for each score change and ±0.05 for each length. Round percentages
outwards. Compare A directly with B before rounding. A tie passes,
and overlapping ranges that allow both outcomes are unresolved.
These bounds cover display rounding only. A better run length on
hand traces does not establish a better fitted surface.

## Can we avoid adding merges on each job?

**No Scroll 3 selection kept half of both gains without adding
merges or switching paths on at least one cube.** Removing the
time limit did not help. At four voxels only jobs 1, 3, 5, 6 and 8
avoided increases in both counts. Trimming all five gained 89 of
133 whole crossings but kept only 47% to 49% of the length-weighted
gain in merge-penalized ERL. Each job contributed a positive ERL
gain, so dropping any of the five could only reduce that share.

Pooling the counts hid this tradeoff. Jobs 1, 5 and 7 used 164.2
of 376.6 trim seconds, gained 72 whole crossings and kept 50% to 52%
of the ERL gain. Switches stayed flat. Job 5 removed four merges
while job 7 added two. This was the only selection that definitely
passed the pooled tests within half the trim time. Adding job 8
brought the recorded time to 188.2 seconds, too close to the 188.3
second limit to decide after rounding. Both four-job selections
that passed the [earlier ERL check](#do-affordable-crossing-gains-carry-over-to-hand-traces)
at four voxels added two merges on job 7.

The [prediction of a per-job pass](../docs/preregistration/2026-12-26_seam_merge_budget.md)
failed. The prediction of fewer passes than the pooled screen without
a time limit held (zero versus nine). At two voxels even the pooled
screen had no Scroll 3 passes. A switch uses a sample threshold.
The [merge count](#did-the-trim-reduce-fragmentation-along-hand-traces)
measures how many additional hand traces share a predicted instance.
Penalizing those instances in ERL still allows a gain from longer runs
elsewhere.

Read each cell as **any budget, half budget, minimum trim seconds**.
Each count pair gives definite passes / additional possible passes
under rounding. The minimum uses definite passes at any budget.
A dash means none passed. Enumerate all subsets, including none and
all, with 256, 16 and 64 choices in the respective groups.

* Original requires at least half the net gain in whole crossings
  and half the weighted gain in penalized ERL with no net increase
  in switching paths.
* Pooled merges also forbids a net increase in merges.
* Per job forbids either count from increasing on any selected cube.

Use the same selected-versus-remaining bounds as above, including
±0.05 seconds per trim timer. The gate replaces only the ERL scores.
These schedules use hindsight and exclude fitting and selection time.
They cannot identify individual false joins or predict surface quality.

| Scrolls, size | Tolerance | ERL arm | Original | Pooled merges | Per job |
|---|---:|---|---:|---:|---:|
| 3, 512³ | 4 | line | 13 / 0, 3 / 1, 164.2 | 9 / 0, 1 / 1, 164.2 | 0 / 0, 0 / 0, — |
| 3, 512³ | 4 | gate | 13 / 0, 3 / 1, 164.2 | 9 / 0, 1 / 1, 164.2 | 0 / 0, 0 / 0, — |
| 3, 512³ | 2 | line | 19 / 0, 7 / 1, 153.3 | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — |
| 3, 512³ | 2 | gate | 19 / 0, 7 / 1, 153.3 | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — |
| 1 and 5, 512³ | 4 | line | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — |
| 1 and 5, 512³ | 4 | gate | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — |
| 1 and 5, 512³ | 2 | line | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — |
| 1 and 5, 512³ | 2 | gate | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — | 0 / 0, 0 / 0, — |
| 1 and 5, 256³ | 4 | line | 25 / 0, 0 / 0, 29.7 | 25 / 0, 0 / 0, 29.7 | 25 / 0, 0 / 0, 29.7 |
| 1 and 5, 256³ | 4 | gate | 25 / 0, 0 / 0, 29.7 | 25 / 0, 0 / 0, 29.7 | 25 / 0, 0 / 0, 29.7 |
| 1 and 5, 256³ | 2 | line | 19 / 0, 0 / 0, 30.0 | 19 / 0, 0 / 0, 30.0 | 19 / 0, 0 / 0, 30.0 |
| 1 and 5, 256³ | 2 | gate | 19 / 0, 0 / 0, 30.0 | 19 / 0, 0 / 0, 30.0 | 19 / 0, 0 / 0, 30.0 |

## Does screening before a second fit save time?

**In the replay, screening all eight Scroll 3 jobs and refitting
the four with the highest duplicate shares took 117.4 seconds more
than trimming all eight once.** Both schedules start with cached
prediction fields. The earlier 191.4 seconds covered just the
selected trim stages. The [two runs](../scripts/afv_generator_join_line.py)
fit splines separately. Running main to rank all eight takes 580.3
seconds. Running the full reviewed line on the chosen four adds
473.9 seconds. That totals 1,054.2 seconds against 936.8 for the
line alone on all eight. If main has already run and its outputs
are available, only the 473.9 seconds remain before ranking costs.

The [line's first pass](../scripts/afv_generator_seam_repair.py#L1154-L1203)
produced identical untrimmed outputs and held fitted blocks for
trimming. If all jobs could keep those blocks until selection, the
same four jobs would bring the total to an estimated 751.6 seconds.
This hypothetical schedule omits scratch directory cleanup on
unselected jobs because the recorder includes it in the trim stage.
That leaves about 185 seconds for cleanup, ranking and retaining the
fits before the saving disappears. We did not measure these costs
separately or establish whether memory could hold all fitted blocks.

Both [ranked predictions](../docs/preregistration/2026-12-26_seam_refit.md)
held. High and Low select opposite halves by main duplicate share.
Rerun is the selected jobs' complete line time. Refit adds main on
all jobs. Reuse adds only the line's initial pass on unselected jobs.
Each Δ compares the total with the line on every job. Positive means
slower. The selected line timers cancel, leaving ±0.05 seconds per
uncancelled timer. The ranges cover rounding alone.

The second table allows **any number of jobs**. A quality pass
requires at least half the net whole crossing gain, at least half the
length-weighted gain in merge-penalized ERL, and no net increase in
switching paths. Use the [same bounds](#do-affordable-crossing-gains-carry-over-to-hand-traces)
and replace only ERL in the gate control. Count definite passes
that save time and additional choices that could meet all tests
under rounding. A tie in time saves nothing. The final column bounds
the smallest overhead among definite quality passes. A dash means
none qualified.

| Scrolls, size | Half | Rerun s | Refit total s | Refit Δ s | Reuse total s | Reuse Δ s |
|---|---|---:|---:|---:|---:|---:|
| 3, 512³ | High | 473.9 | 1054.2 | +116.80 to +118.00 | 751.6 | -185.60 to -184.80 |
| 3, 512³ | Low | 462.9 | 1043.2 | +105.80 to +107.00 | 745.5 | -191.70 to -190.90 |
| 1 and 5, 512³ | High | 229.7 | 493.4 | +88.20 to +88.80 | 350.2 | -54.90 to -54.50 |
| 1 and 5, 512³ | Low | 175.2 | 438.9 | +33.70 to +34.30 | 310.4 | -94.70 to -94.30 |
| 1 and 5, 256³ | High | 72.1 | 153.7 | +17.55 to +18.45 | 109.5 | -26.50 to -25.90 |
| 1 and 5, 256³ | Low | 63.6 | 145.2 | +9.05 to +9.95 | 103.2 | -32.80 to -32.20 |

| Scrolls, size | Tolerance | ERL arm | Choices | Quality passes | Savings definite / possible only | Least refit Δ s |
|---|---:|---|---:|---:|---:|---:|
| 3, 512³ | 4 | line | 256 | 13 | 0 / 0 | +27.25 to +28.55 |
| 3, 512³ | 4 | gate | 256 | 13 | 0 / 0 | +27.25 to +28.55 |
| 3, 512³ | 2 | line | 256 | 19 | 0 / 0 | +11.05 to +12.35 |
| 3, 512³ | 2 | gate | 256 | 19 | 0 / 0 | +11.05 to +12.35 |
| 1 and 5, 512³ | 4 | line | 16 | 0 | 0 / 0 | — |
| 1 and 5, 512³ | 4 | gate | 16 | 0 | 0 / 0 | — |
| 1 and 5, 512³ | 2 | line | 16 | 0 | 0 / 0 | — |
| 1 and 5, 512³ | 2 | gate | 16 | 0 | 0 / 0 | — |
| 1 and 5, 256³ | 4 | line | 64 | 25 | 0 / 0 | +14.05 to +14.95 |
| 1 and 5, 256³ | 4 | gate | 64 | 25 | 0 / 0 | +14.05 to +14.95 |
| 1 and 5, 256³ | 2 | line | 64 | 19 | 0 / 0 | +14.85 to +15.75 |
| 1 and 5, 256³ | 2 | gate | 64 | 19 | 0 / 0 | +14.85 to +15.75 |

The third prediction held. At four voxels 13 of 256 Scroll 3 choices
definitely met the quality tests. Even the least costly of those
added at least 27.25 seconds before ranking. At two voxels the lower
bound fell to 11.05 seconds. No choice could meet all tests and save
time even allowing for rounding. This rules out savings under this
accounting on these recorded runs. It cannot predict live timings or
justify selectively refitting parts of a connected zone.

## How many fitted cubes need to stay available?

**In the replay, two retained fits plus the active cube left at least
40.8 seconds for overhead in all 40,320 Scroll 3 orders.** With only one retained
fit, 576 orders lost time. The worst required up to 22.85 seconds
more than trimming every cube once. With no retention, 18,816 orders
(46.7%) saved time. Both [registered predictions](../docs/preregistration/2026-12-26_seam_retained_fits.md)
held for the high half. The same four jobs still gained 79 whole
crossings and added two switching paths.

The [earlier refit estimate](#does-screening-before-a-second-fit-save-time)
waited for all scores before refitting. Here each job starts with the
reviewed line's initial pass. Keep its duplicate share even if its fit
is discarded. Once four jobs rank below a cube, that cube must be in
the top four. Trim it immediately if available. Otherwise refit and trim
it once at the end. Release any cube with four jobs ahead of it. Fill
the slots in rank order from the remaining available fits.
Even with zero slots, a late arrival can qualify immediately.

For example, if the four highest shares arrive first, two slots keep
the top two fits and the next two require refitting. In the opposite
order the four winners qualify on arrival. Neither order requires
knowing future scores. Each slot holds one job's fitted blocks between
arrivals. Actual sizes and peak memory use are unknown.

Charge the full line total for each selected job. Add the initial
timer for each skipped job and each discarded fit that must be
repeated. Subtract the cost of trimming all jobs, cancelling selected
line totals. The worst difference bounds the largest overhead across
orders with ±0.05 seconds per remaining timer. The two counts show
definite savings and additional orders where rounding allows savings.
A tie saves nothing. At full retention the difference matches the
earlier reuse estimate.

High uses the original ranking. Low reverses it, including ties.
For Scrolls 1 and 5, the first limit with savings in every order was
two slots for High and one for Low at 512³, and one for either at
256³. These are modeled margins before scoring, storing fits and
cleaning up discarded or skipped runs. On the smaller cubes the
margin for High could be just 1.10 seconds. Permutations reuse single
timings. They give no live speedup estimate or evidence for applying
the policy within a connected zone.

| Scrolls, size | Half | Slots | Orders | Savings definite / possible only | Most refits | Worst Δ s |
|---|---|---:|---:|---:|---:|---:|
| 3, 512³ | High | 0 | 40320 | 18816 / 0 | 4 | +96.80 to +98.00 |
| 3, 512³ | Low | 0 | 40320 | 18816 / 0 | 4 | +85.80 to +87.00 |
| 3, 512³ | High | 1 | 40320 | 39744 / 0 | 3 | +21.75 to +22.85 |
| 3, 512³ | Low | 1 | 40320 | 39744 / 0 | 3 | +24.95 to +26.05 |
| 3, 512³ | High | 2 | 40320 | 40320 / 0 | 2 | -41.80 to -40.80 |
| 3, 512³ | Low | 2 | 40320 | 40320 / 0 | 2 | -45.90 to -44.90 |
| 3, 512³ | High | 3 | 40320 | 40320 / 0 | 1 | -110.65 to -109.75 |
| 3, 512³ | Low | 3 | 40320 | 40320 / 0 | 1 | -117.55 to -116.65 |
| 3, 512³ | High | 4 | 40320 | 40320 / 0 | 0 | -185.60 to -184.80 |
| 3, 512³ | Low | 4 | 40320 | 40320 / 0 | 0 | -191.70 to -190.90 |
| 1 and 5, 512³ | High | 0 | 24 | 4 / 0 | 2 | +80.20 to +80.80 |
| 1 and 5, 512³ | Low | 0 | 24 | 16 / 0 | 2 | +25.70 to +26.30 |
| 1 and 5, 512³ | High | 1 | 24 | 20 / 0 | 1 | +12.85 to +13.35 |
| 1 and 5, 512³ | Low | 1 | 24 | 24 / 0 | 1 | -38.55 to -38.05 |
| 1 and 5, 512³ | High | 2 | 24 | 24 / 0 | 0 | -54.90 to -54.50 |
| 1 and 5, 512³ | Low | 2 | 24 | 24 / 0 | 0 | -94.70 to -94.30 |
| 1 and 5, 256³ | High | 0 | 720 | 396 / 0 | 3 | +12.95 to +13.85 |
| 1 and 5, 256³ | Low | 0 | 720 | 558 / 0 | 3 | +4.45 to +5.35 |
| 1 and 5, 256³ | High | 1 | 720 | 720 / 0 | 2 | -1.90 to -1.10 |
| 1 and 5, 256³ | Low | 1 | 720 | 720 / 0 | 2 | -7.80 to -7.00 |
| 1 and 5, 256³ | High | 2 | 720 | 720 / 0 | 1 | -13.95 to -13.25 |
| 1 and 5, 256³ | Low | 2 | 720 | 720 / 0 | 1 | -20.95 to -20.25 |
| 1 and 5, 256³ | High | 3 | 720 | 720 / 0 | 0 | -26.50 to -25.90 |
| 1 and 5, 256³ | Low | 3 | 720 | 720 / 0 | 0 | -32.80 to -32.20 |

## Can a different eviction rule save a slot?

**One slot cannot guarantee a saving on the eight Scroll 3 jobs.**
When the four selected cubes arrive first, even keeping the most
expensive fit costs at least 21.75 seconds more than trimming every
cube once. With two slots the rank rule still saves at least **23.70
seconds** in every order when we charge addendum 10's complete main
run for each skipped or discarded fit. The [earlier main timings](#does-the-saving-survive-a-second-untrimmed-timing)
erase that clear margin.

Both [registered predictions](../docs/preregistration/2026-12-26_seam_discard_cost.md)
held for the high half. Keep the same four jobs and the same tradeoff
of 79 net additional whole crossings and two more switching paths.
The smaller jobs give a warning about using the original margin. On
the 256³ high half with one slot, a saving of at least 1.10 seconds
in the worst order became a loss of at least 2.30 seconds.

### Why the first four arrivals matter

At halfway no cube has four others ranked below it. Under the
[existing rule](#how-many-fitted-cubes-need-to-stay-available) none
can be trimmed yet. If all four eventual winners have arrived, one
slot forces at least three refits. Even knowing which fit would cost
most to repeat cannot avoid that expense. This bound requires keeping
the selection fixed, with no speculative trims, partial fits or
offloading.

With two slots, the two highest ranked jobs can never be evicted.
Each has at most one better competitor. When the four winners arrive
first, the rank rule discards the other two. This is the worst case
because every discarded fit costs time. Replaying all orders gives
the same bounds.

### What happens if discarded work includes cleanup?

The initial timer stops [before scratch cleanup](../scripts/afv_generator_seam_repair.py#L1154-L1203).
As a sensitivity check, replace it with the same cube's
[main run](../scripts/afv_generator_join_line.py#L73-L76), which
[removes its scratch directory](../scripts/afv_generator_cross_block_duplicates.py#L145-L173).
Main ran first and the implementations differ. The change cannot
isolate cleanup time or bound actual performance.

For example, under the main proxy, the four skipped runs cost 292.1
seconds. The two discarded fits add 70.2 and 76.4 seconds. The four
selected full runs cancel against the same runs in the baseline.
Subtract the skipped cubes' full runs (462.9 seconds) to get −24.2
seconds. The ten remaining timers each contribute ±0.05 seconds.

Each cell below gives the difference from trimming all jobs once,
in seconds, with rounding limits. Positive values cost extra time.
**Best** gives the lower bound on worst cost by keeping the most
expensive selected fits in hindsight. **Rank** gives the worst cost
of keeping the highest ranked undecided fits. Initial and Main use
the two charges above. Low reverses the ranking including ties.
Neither calculation measures peak memory or live speedup.

| Scrolls, size | Half | Slots | Initial best | Initial rank | Main best | Main rank |
|---|---|---:|---:|---:|---:|---:|
| 3, 512³ | High | 0 | +96.80 to +98.00 | +96.80 to +98.00 | +116.80 to +118.00 | +116.80 to +118.00 |
| 3, 512³ | High | 1 | +21.75 to +22.85 | +21.75 to +22.85 | +37.85 to +38.95 | +37.85 to +38.95 |
| 3, 512³ | High | 2 | -53.20 to -52.20 | -41.80 to -40.80 | -38.50 to -37.50 | -24.70 to -23.70 |
| 3, 512³ | High | 3 | -122.05 to -121.15 | -110.65 to -109.75 | -108.65 to -107.75 | -94.85 to -93.95 |
| 3, 512³ | High | 4 | -185.60 to -184.80 | -185.60 to -184.80 | -171.20 to -170.40 | -171.20 to -170.40 |
| 3, 512³ | Low | 0 | +85.80 to +87.00 | +85.80 to +87.00 | +105.80 to +107.00 | +105.80 to +107.00 |
| 3, 512³ | Low | 1 | +11.65 to +12.75 | +24.95 to +26.05 | +26.05 to +27.15 | +42.25 to +43.35 |
| 3, 512³ | Low | 2 | -60.00 to -59.00 | -45.90 to -44.90 | -48.40 to -47.40 | -32.20 to -31.20 |
| 3, 512³ | Low | 3 | -130.85 to -129.95 | -117.55 to -116.65 | -122.55 to -121.65 | -106.35 to -105.45 |
| 3, 512³ | Low | 4 | -191.70 to -190.90 | -191.70 to -190.90 | -186.10 to -185.30 | -186.10 to -185.30 |
| 1 and 5, 512³ | High | 0 | +80.20 to +80.80 | +80.20 to +80.80 | +88.20 to +88.80 | +88.20 to +88.80 |
| 1 and 5, 512³ | High | 1 | +12.45 to +12.95 | +12.85 to +13.35 | +17.15 to +17.65 | +20.55 to +21.05 |
| 1 and 5, 512³ | High | 2 | -54.90 to -54.50 | -54.90 to -54.50 | -50.50 to -50.10 | -50.50 to -50.10 |
| 1 and 5, 512³ | Low | 0 | +25.70 to +26.30 | +25.70 to +26.30 | +33.70 to +34.30 | +33.70 to +34.30 |
| 1 and 5, 512³ | Low | 1 | -38.55 to -38.05 | -38.55 to -38.05 | -32.35 to -31.85 | -32.35 to -31.85 |
| 1 and 5, 512³ | Low | 2 | -94.70 to -94.30 | -94.70 to -94.30 | -91.10 to -90.70 | -91.10 to -90.70 |
| 1 and 5, 256³ | High | 0 | +12.95 to +13.85 | +12.95 to +13.85 | +17.55 to +18.45 | +17.55 to +18.45 |
| 1 and 5, 256³ | High | 1 | -1.90 to -1.10 | -1.90 to -1.10 | +2.30 to +3.10 | +2.30 to +3.10 |
| 1 and 5, 256³ | High | 2 | -14.45 to -13.75 | -13.95 to -13.25 | -10.85 to -10.15 | -10.55 to -9.85 |
| 1 and 5, 256³ | High | 3 | -26.50 to -25.90 | -26.50 to -25.90 | -23.70 to -23.10 | -23.70 to -23.10 |
| 1 and 5, 256³ | Low | 0 | +4.45 to +5.35 | +4.45 to +5.35 | +9.05 to +9.95 | +9.05 to +9.95 |
| 1 and 5, 256³ | Low | 1 | -8.70 to -7.90 | -7.80 to -7.00 | -4.60 to -3.80 | -4.60 to -3.80 |
| 1 and 5, 256³ | Low | 2 | -20.95 to -20.25 | -20.95 to -20.25 | -17.85 to -17.15 | -17.85 to -17.15 |
| 1 and 5, 256³ | Low | 3 | -32.80 to -32.20 | -32.80 to -32.20 | -31.00 to -30.40 | -31.00 to -30.40 |

## Does the saving survive a second untrimmed timing?

**Two slots no longer give a clear saving on Scroll 3.** The
[registered prediction](../docs/preregistration/2026-12-28_seam_repeat_cost.md)
for two slots failed. The one-slot prediction held. With the four
highest duplicate shares selected, one slot costs at least 37.55 extra
seconds in the worst order under the rank policy. Three slots plus
the active job leave at least 74.35 seconds before ranking and storage
costs across these timing choices. The selection still gains 79 whole
crossings and adds two switching paths.

With two slots and all four winners first, charge two discarded fits
and four skipped jobs. Their six untrimmed runs took 438.7 seconds in
[addendum 10](afv_generator_join_line.json) and 463.3 seconds in
[addendum 9](afv_generator_join_identity_gate.json). The four skipped
line runs took 462.9 seconds in addendum 10. The selected line runs
cancel. With ten timers rounded to tenths, the earlier charges give
a difference of +0.4 ± 0.5 seconds. Even the sign is uncertain.

Both studies timed the same untrimmed operation first. We checked the
cube IDs, geometry and full main score rows before substituting times.
All line times and scores come from addendum 10. We vary only the
time charged for skipped jobs and discarded fits. Each column gives the worst order's
difference in seconds from trimming all once. Negative means faster.
The last column allows either recorded main time separately on each
charged cube. The extremes use the cheaper and costlier choices on
every charge, including rounding.

| Scrolls, size | Half | Slots | Main 10 | Main 9 | Either per job |
|---|---|---:|---:|---:|---:|
| 3, 512³ | High | 0 | +116.80 to +118.00 | +156.50 to +157.70 | +116.50 to +158.00 |
| 3, 512³ | High | 1 | +37.85 to +38.95 | +67.05 to +68.15 | +37.55 to +68.45 |
| 3, 512³ | High | 2 | -24.70 to -23.70 | -0.10 to +0.90 | -25.00 to +1.20 |
| 3, 512³ | High | 3 | -94.85 to -93.95 | -75.55 to -74.65 | -95.15 to -74.35 |
| 3, 512³ | High | 4 | -171.20 to -170.40 | -154.30 to -153.50 | -171.50 to -153.20 |
| 3, 512³ | Low | 0 | +105.80 to +107.00 | +145.50 to +146.70 | +105.50 to +147.00 |
| 3, 512³ | Low | 1 | +42.25 to +43.35 | +75.75 to +76.85 | +41.95 to +77.15 |
| 3, 512³ | Low | 2 | -32.20 to -31.20 | -2.60 to -1.60 | -32.50 to -1.30 |
| 3, 512³ | Low | 3 | -106.35 to -105.45 | -83.85 to -82.95 | -106.65 to -82.65 |
| 3, 512³ | Low | 4 | -186.10 to -185.30 | -163.30 to -162.50 | -186.10 to -162.50 |
| 1 and 5, 512³ | High | 0 | +88.20 to +88.80 | +97.40 to +98.00 | +88.20 to +98.00 |
| 1 and 5, 512³ | High | 1 | +20.55 to +21.05 | +24.95 to +25.45 | +20.55 to +25.45 |
| 1 and 5, 512³ | High | 2 | -50.50 to -50.10 | -46.80 to -46.40 | -50.50 to -46.40 |
| 1 and 5, 512³ | Low | 0 | +33.70 to +34.30 | +42.90 to +43.50 | +33.70 to +43.50 |
| 1 and 5, 512³ | Low | 1 | -32.35 to -31.85 | -26.45 to -25.95 | -32.35 to -25.95 |
| 1 and 5, 512³ | Low | 2 | -91.10 to -90.70 | -85.60 to -85.20 | -91.10 to -85.20 |
| 1 and 5, 256³ | High | 0 | +17.55 to +18.45 | +17.45 to +18.35 | +15.35 to +20.55 |
| 1 and 5, 256³ | High | 1 | +2.30 to +3.10 | +1.50 to +2.30 | +0.10 to +4.50 |
| 1 and 5, 256³ | High | 2 | -10.55 to -9.85 | -10.95 to -10.25 | -12.35 to -8.45 |
| 1 and 5, 256³ | High | 3 | -23.70 to -23.10 | -24.30 to -23.70 | -25.50 to -21.90 |
| 1 and 5, 256³ | Low | 0 | +9.05 to +9.95 | +8.95 to +9.85 | +6.85 to +12.05 |
| 1 and 5, 256³ | Low | 1 | -4.60 to -3.80 | -3.60 to -2.80 | -5.70 to -1.70 |
| 1 and 5, 256³ | Low | 2 | -17.85 to -17.15 | -18.05 to -17.35 | -18.95 to -16.25 |
| 1 and 5, 256³ | Low | 3 | -31.00 to -30.40 | -30.50 to -29.90 | -31.40 to -29.50 |

The reversed ranking still saved at least 1.30 seconds with two slots
on Scroll 3. On both confirmation groups the high half needed two
slots for a clear saving across these choices. The 256³ high half
with one slot lost at least 0.10 seconds in the worst order.

The two runs can differ in machine load or cache state. Matching
scores cannot verify historical field bytes. The range covers the
two observed charges per job and display rounding only. It gives no
bound on future timings, peak memory or surface quality.

## Can a duplicate share cutoff decide one job at a time?

**Selecting jobs at or above a duplicate share cutoff never kept
half the crossing gain within half the trim time on Scroll 3.** A
fixed cutoff could let each job decide after its initial pass,
before releasing its fitted blocks. It would avoid
holding multiple jobs in memory or [fitting them again](#does-screening-before-a-second-fit-save-time).
But the three highest duplicate shares gained only 60 of 133 whole
crossings in 138.2 trim seconds. Including the fourth reached 79
crossings and took 191.4 seconds, over the budget of 188.3 seconds.
Every cube contributed a positive gain and took positive time.

The [registered cutoff](../docs/preregistration/2026-12-26_seam_cutoff.md)
was 25.12%, the median untrimmed share on the four 512³ jobs from
Scrolls 1 and 5. It selected two of eight Scroll 3 jobs and passed
only the time test at four voxels. They used 91.5 trim seconds,
gained 40 whole crossings, retained 30% to 31% of the penalized ERL
gain against hand traces and added one switching path. The joint
prediction failed. At two voxels the ERL test passed, but the
crossing and switching failures remained.

High selects shares at or above the cutoff. Low takes the rest.
Compare four-place shares to the exact midpoint of the two central
calibration values. In the other direction use the Scroll 3 median
for both sizes. This selected every 256³ job. Trim seconds and whole
gains show selected versus full totals. Margin is the time available
for measuring duplicate share and cleaning up skipped jobs before
the estimated saving disappears, using the reuse calculation above.
The recorded runs did not time this selection.

The ERL percentages show how much of the gain from trimming every
job each selection retains. The four tests, in order, require at
most half the trim time, at least half the net whole gain, at
least half the length-weighted
penalized ERL gain and no net increase in switches. An unresolved
test would appear as `?`. Use the earlier rounding bounds before
displaying percentages. The gate replaces only the ERL scores.
The last column counts distinct High selections across all cutoffs,
definite joint passes and additional possible passes. Include none
and all, and keep equal shares together.

| Scrolls, size | Cutoff | Rule | Jobs | Trim s | Whole gain | Switch change | Margin s |
|---|---:|---|---:|---:|---:|---:|---:|
| 3, 512³ | 0.25120 | High | 2/8 | 91.5 / 376.6 | 40 / 133 | +1 | +284.40 to +285.60 |
| 3, 512³ | 0.25120 | Low | 6/8 | 285.1 / 376.6 | 93 / 133 | +1 | +91.30 to +91.70 |
| 1 and 5, 512³ | 0.24615 | High | 2/4 | 94.4 / 149.1 | 40 / 56 | +1 | +54.50 to +54.90 |
| 1 and 5, 512³ | 0.24615 | Low | 2/4 | 54.7 / 149.1 | 16 / 56 | +0 | +94.30 to +94.70 |
| 1 and 5, 256³ | 0.24615 | High | 6/6 | 58.5 / 58.5 | 15 / 15 | +0 | +0.00 to +0.00 |
| 1 and 5, 256³ | 0.24615 | Low | 0/6 | 0.0 / 58.5 | 0 / 15 | +0 | +58.10 to +59.30 |

| Scrolls, size | Tolerance | ERL arm | High share of ERL gain | High tests | Low share of ERL gain | Low tests | Choices / pass / possible only |
|---|---:|---|---:|---|---:|---|---:|
| 3, 512³ | 4 | line | 30% to 31% | pass fail fail fail | 69% to 70% | fail pass pass fail | 9 / 0 / 0 |
| 3, 512³ | 4 | gate | 30% to 31% | pass fail fail fail | 69% to 70% | fail pass pass fail | 9 / 0 / 0 |
| 3, 512³ | 2 | line | 50% to 53% | pass fail pass fail | 47% to 50% | fail pass fail fail | 9 / 0 / 0 |
| 3, 512³ | 2 | gate | 50% to 53% | pass fail pass fail | 47% to 50% | fail pass fail fail | 9 / 0 / 0 |
| 1 and 5, 512³ | 4 | line | 93% to 95% | fail pass pass fail | 5% to 7% | pass fail fail pass | 5 / 0 / 0 |
| 1 and 5, 512³ | 4 | gate | 93% to 95% | fail pass pass fail | 5% to 7% | pass fail fail pass | 5 / 0 / 0 |
| 1 and 5, 512³ | 2 | line | 81% to 88% | fail pass pass fail | 12% to 19% | pass fail fail pass | 5 / 0 / 0 |
| 1 and 5, 512³ | 2 | gate | 81% to 88% | fail pass pass fail | 12% to 19% | pass fail fail pass | 5 / 0 / 0 |
| 1 and 5, 256³ | 4 | line | 100% to 100% | fail pass pass pass | 0% to 0% | pass fail fail pass | 7 / 0 / 0 |
| 1 and 5, 256³ | 4 | gate | 100% to 100% | fail pass pass pass | 0% to 0% | pass fail fail pass | 7 / 0 / 0 |
| 1 and 5, 256³ | 2 | line | 100% to 100% | fail pass pass pass | 0% to 0% | pass fail fail pass | 7 / 0 / 0 |
| 1 and 5, 256³ | 2 | gate | 100% to 100% | fail pass pass pass | 0% to 0% | pass fail fail pass | 7 / 0 / 0 |

None of the groups had a passing High selection, even allowing for
rounding. These are retrospective checks on independent jobs. They
do not measure peak memory, predict live costs or test a connected
zone. The [other selections](#do-affordable-crossing-gains-carry-over-to-hand-traces)
that passed on Scroll 3 used hand traces to check switching and
cannot be recovered by a duplicate share cutoff.

## What counts as a gain?

* The [reference](../scripts/afv_generator_join_line.py) comes from
  single-block predictions. At a block face, one output of the same
  family must cover at least 95% of the samples within two voxels
  over a window extending 40 voxels each way along the reference.
  A [lost crossing](../scripts/afv_generator_block_seams.py) has
  less than 80% coverage even pooling outputs. The remainder are broken.
* A [switch](../scripts/afv_generator_join_identity_gate.py) counts
  one written path that follows at least two hand traces for runs of
  15 samples or more each. We cannot assign these warnings to
  particular crossing gains from the totals. Unchanged counts can
  hide changes in which paths switch.
* For each row, divide extra seconds by the net change in whole
  crossings. A zero or negative denominator leaves the ratio undefined.
  The same output can cover several windows. The difference in totals
  cannot identify individual repairs, distinct fibers or correct
  sheet assignments.

## How much did lost crossings fall?

On Scroll 3, 1,304 reference windows were scored in each arm.
The net gain of 133 whole crossings balances 116 fewer broken windows
and 17 fewer lost windows. The same extra 356.5 seconds therefore cost
20.97 seconds per net reduction of one lost window. Do not add this
to the cost per whole crossing. We cannot tell which windows changed
category or how many previously covered windows became lost.

| Scrolls, size | Windows | Broken | Net fewer lost | Fewer / tied / more lost | s/net fewer lost | Drop one (s) | Undefined drops |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 1304 | 279 → 163 | 17 | 8 / 0 / 0 | 20.97 | 20.09–22.21 | 0 |
| 1 and 5, 512³ | 603 | 171 → 122 | 7 | 4 / 0 / 0 | 20.17 | 16.47–24.74 | 0 |
| 1 and 5, 256³ | 307 | 82 → 68 | 1 | 1 / 5 / 0 | 54.10 | 40.10–49.00 | 1 |

The [registered check](../docs/preregistration/2026-12-25_seam_losses.md)
compares losses per cube. Both 512³ groups had fewer losses on every
cube and retained a net reduction after every single omission. On
256³ cubes, all six gained whole crossings but five tied on losses.
Omitting the sole improving cube left no net reduction, so that ratio
is undefined. The range includes only defined omissions. These single
timings cannot establish a difference in efficiency between cube sizes.

## Which windows became whole?

**At least 16 broken windows on Scroll 3 became whole.** The saved
counts allow zero previously lost windows to have become whole.
They also allow new losses in every group despite the net improvement.
The extra seconds per net gain cannot be read as time per repair.

| Scrolls, size | Lost → whole | Broken → whole | No longer whole | Newly lost |
|---|---:|---:|---:|---:|
| 3, 512³ | 0–172 | 16–279 | 0–318 | 0–155 |
| 1 and 5, 512³ | 0–58 | 10–171 | 0–173 | 0–51 |
| 1 and 5, 256³ | 0–26 | 3–82 | 0–93 | 0–25 |

Each range gives the possible count from the recorded totals alone.
“No longer whole” includes broken and lost. “Newly lost” includes
windows that started whole or broken. The columns overlap and their
extremes need not occur together. These are logical limits, with no
estimate of how likely any count is.

For example, if a cube starts with 20 broken windows and ends with
only 15 windows outside the whole category, at least five broken
windows became whole. At most all 20 could, if there are enough
whole windows. Apply the [same calculation](../docs/preregistration/2026-12-25_seam_transitions.md)
within each cube before summing. Pooling Scroll 3 first would give
a lower bound of zero instead of 16. The frozen rows lack the window
identities needed to [measure the transitions](../docs/REPOSITORY_AUDIT.md#pair-crossings-on-the-same-reference-windows).

## How often did written paths switch?

The switch **count** rose on two Scroll 3 cubes. The **share** rose
on all eight. On the other six, trimming wrote fewer paths while the
number flagged stayed the same. The 15-sample rule above flags each
path at most once. These shares describe the output a reviewer would
receive. They cannot distinguish a new bad join from a change in how
many pieces the generator writes.

| Inputs | Untrimmed | Earlier gate (1.0) | Reviewed line (0.8) | Share up / tied / down | Up with unchanged count |
|---|---:|---:|---:|---:|---:|
| Scroll 3 | 77/5237 (1.470%) | 79/5138 (1.538%) | 79/5138 (1.538%) | 8 / 0 / 0 | 6 |
| Scrolls 1 and 5 | 25/3018 (0.828%) | 26/2964 (0.877%) | 26/2964 (0.877%) | 7 / 3 / 0 | 6 |
| Default zone | 14/5770 (0.243%) | 15/5685 (0.264%) | 15/5687 (0.264%) | 1 / 0 / 0 | 0 |

The last two columns compare the reviewed line with untrimmed output
using unrounded fractions on each input. All three ties had zero
switches. The zone uses every path written across 1,024³, but only
the inner cube supplies annotations. Keep it separate from the cubes.
The two trimmed zone percentages round alike despite different totals.

This [secondary check](../docs/preregistration/2026-12-25_seam_switches.md)
also compared complete rows with the [earlier gate](afv_generator_join_identity_gate.json).
Including switches preserved the original ten exact matches and the
original verdict. Equal summary rows cannot establish path identity.
See the [reproduction](../docs/REPOSITORY_AUDIT.md#count-switching-fibers-against-the-paths-written).

## How much more of the hand traces did the trim cover?

**On Scroll 3 the extra 356.5 seconds bought a net gain of 3,782
to 4,195 voxel lengths at a four-voxel tolerance.** The eight cubes
contain about 2.06 million voxel lengths of hand tracing. Applying
the recorded coverage fractions gives about 704,000 covered before
and 708,000 after. The increase costs **84 to 95 extra seconds per
1,000**. Tightening the tolerance to two voxels leaves a smaller
positive gain on every Scroll 3 cube.

| Scrolls, size | Tolerance | Up / unresolved / down | Same as gate | Net covered length | Extra s | s/1,000 |
|---|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 4 | 8 / 0 / 0 | 8/8 | 3,782–4,195 | 356.5 | 84–95 |
| 3, 512³ | 2 | 8 / 0 / 0 | 7/8 | 2,784–3,198 | 356.5 | 111–129 |
| 1 and 5, 512³ | 4 | 4 / 0 / 0 | 3/4 | 1,779–1,966 | 141.2 | 71–80 |
| 1 and 5, 512³ | 2 | 4 / 0 / 0 | 3/4 | 891–1,078 | 141.2 | 130–159 |
| 1 and 5, 256³ | 4 | 6 / 0 / 0 | 5/6 | 255–289 | 54.1 | 185–215 |
| 1 and 5, 256³ | 2 | 5 / 0 / 1 | 4/6 | 126–160 | 54.1 | 334–433 |

The distinction matters on Scroll 5 cube `s5_11497_05497_03997_256`.
Whole crossings rose from 39 to 44, yet two-voxel coverage of hand
traces fell from 50.51% to 50.47%. This was the only decrease at
either tolerance. The earlier 1.0 gate scored 50.52% there. “Same as
gate” counts cubes where the 0.8 line and that earlier gate have the
same reported coverage. Equal fractions can cover different locations.

For each cube multiply the paired change in [coverage](../src/vesuvius_autoresearch/fibers/eval_trace.py)
by its annotated length. Sum these changes, including losses, before
dividing the extra seconds by net gain in thousands of voxel lengths.
The [registered limits](../docs/preregistration/2026-12-25_seam_coverage_cost.md)
allow ±0.00005 in each fraction, ±0.05 in each shared length and ±0.05
seconds per arm. The bounds round outward to whole units. They address
recording precision only. Both tolerances use the same timed runs.

Coverage credits any output reaching the hand trace within tolerance,
even a path that switches identities. The net change cannot identify
newly covered locations or prove that a fitted surface improved.

## Did the trim reduce fragmentation along hand traces?

**All 18 cubes had fewer splits at both tolerances.** On Scroll 3
at four voxels, splits fell from 30,903 to 28,927. The same 356.5
extra seconds amount to 0.18 seconds per net split avoided. The
[registered prediction](../docs/preregistration/2026-12-25_seam_splits.md)
also required six of eight cubes to have fewer splits without adding
merges or switching paths. Only five qualified at four voxels and
three at two voxels.

Read each of the three count columns as **untrimmed / earlier gate
(1.0) / reviewed line (0.8)**. The remaining columns compare the
reviewed line with untrimmed output. The two “also” columns narrow
the set of cubes with fewer splits, applying each condition in turn.
The cost uses every cube in the group. The drop-one range omits each
cube in turn from both the split reduction and the extra seconds.

| Scrolls, size | Tolerance | Splits | Merges | Shared instances | Fewer / tied / more splits | Also no more merges | Also no more switches | s/net split avoided | Drop one (s) | Undefined drops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 4 | 30,903 / 28,927 / 28,927 | 1,610 / 1,612 / 1,612 | 1,193 / 1,184 / 1,184 | 8 / 0 / 0 | 5 | 5 | 0.18 | 0.17–0.19 | 0 |
| 3, 512³ | 2 | 49,407 / 47,867 / 47,864 | 439 / 443 / 443 | 398 / 401 / 401 | 8 / 0 / 0 | 4 | 3 | 0.23 | 0.22–0.26 | 0 |
| 1 and 5, 512³ | 4 | 15,954 / 15,345 / 15,348 | 760 / 765 / 765 | 569 / 573 / 573 | 4 / 0 / 0 | 1 | 1 | 0.23 | 0.20–0.34 | 0 |
| 1 and 5, 512³ | 2 | 28,465 / 28,069 / 28,074 | 278 / 282 / 282 | 248 / 252 / 252 | 4 / 0 / 0 | 2 | 1 | 0.36 | 0.30–0.53 | 0 |
| 1 and 5, 256³ | 4 | 6,249 / 5,953 / 5,957 | 128 / 126 / 126 | 106 / 102 / 102 | 6 / 0 / 0 | 6 | 6 | 0.19 | 0.17–0.21 | 0 |
| 1 and 5, 256³ | 2 | 7,963 / 7,718 / 7,716 | 48 / 47 / 47 | 44 / 42 / 42 | 6 / 0 / 0 | 6 | 6 | 0.22 | 0.20–0.26 | 0 |

The [v3 scorer](../src/vesuvius_autoresearch/fibers/eval_trace.py)
counts a split between consecutive covered runs on the same observed
stretch of a hand trace. Either a gap or a change of predicted ID can
break a run. A predicted instance covering three distinct hand traces
counts as one shared instance and two merges. This explains how the
number of shared instances can fall while merges rise. Switches use
the separate 15-sample rule above.

A split can disappear when coverage is lost. The [Scroll 5 example](#how-much-more-of-the-hand-traces-did-the-trim-cover)
had fewer splits despite lower two-voxel coverage. These counts cannot
tell us how many edits a reviewer would make. The timings overlap the
crossing and coverage measurements and must not be added to them.

## Did the number of predictions far from hand traces fall?

**No.** On Scroll 3 the trim added a net 1,558 occupied prediction
voxels to the original 1,026,961. At four voxels, 1,168 to 1,361 of
the net increase lay near a hand trace and 197 to 390 lay farther
away. The [prediction](../docs/preregistration/2026-12-25_seam_voxels.md)
that the far count would fall while the near count held or rose failed.
These are the same runs that took 356.5 extra seconds.

“Near” includes the stated tolerance. Each net column subtracts
untrimmed main from the reviewed 0.8 line. Precision counts compare
the recorded fractions per cube. “Up but fewer near” counts increases
in precision accompanied by a definite loss of near voxels. “Same as
gate” requires both the occupied count and the recorded precision to
match the earlier 1.0 gate.

| Scrolls, size | Tolerance | Main voxels | Net total | Net near | Net far | Precision up / tied / down | Up but fewer near | Same as gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3, 512³ | 4 | 1,026,961 | +1,558 | +1,168 to +1,361 | +197 to +390 | 3 / 1 / 4 | 0 | 5/8 |
| 3, 512³ | 2 | 1,026,961 | +1,558 | +911 to +1,099 | +459 to +647 | 2 / 2 / 4 | 0 | 5/8 |
| 1 and 5, 512³ | 4 | 480,359 | +922 | +654 to +741 | +181 to +268 | 0 / 0 / 4 | 0 | 2/4 |
| 1 and 5, 512³ | 2 | 480,359 | +922 | +300 to +388 | +534 to +622 | 0 / 1 / 3 | 0 | 2/4 |
| 1 and 5, 256³ | 4 | 118,783 | -86 | -274 to -260 | +174 to +188 | 2 / 0 / 4 | 1 | 4/6 |
| 1 and 5, 256³ | 2 | 118,783 | -86 | -239 to -227 | +141 to +153 | 1 / 0 / 5 | 1 | 4/6 |

On the six smaller cubes the trim covered more hand-traced length
at four voxels on every cube, yet the total number of nearby prediction
voxels fell by 260 to 274. On Scroll 1 cube `s1_09997_02497_03497_256`,
precision rose from 91.85% to 91.90% while occupied voxels fell from
16,716 to 16,686. The near count fell by 18 to 20. The same cube
lost near voxels at two voxels despite higher precision.

The [scorer](../src/vesuvius_autoresearch/fibers/eval_trace.py)
counts each occupied prediction voxel once in `pred_length` and
reports the fraction near any sampled hand trace to four decimal
places. For each cube and arm, find the lowest and highest integer
near counts that round to the recorded fraction using the scorer's
float arithmetic. Subtract opposite endpoints across arms. For the
far range subtract the upper and lower near changes respectively
from the total change. Sum over cubes. The limits reflect rounding
only and the two upper endpoints cannot occur together when the
near count is uncertain.

These counts measure the prediction grid. Coverage measures length
along the traces. Removing parallel copies can reduce occupied voxels
without reducing coverage. Net changes cannot identify which voxels
moved or whether distant predictions are wrong.

## How many occupied locations had to change?

**At least 421 locations lost predictions and at least 1,979 gained
them** across the eight Scroll 3 cubes. The net increase of 1,558
hides changes in both directions. Cube totals alone require only
152 removals. On `s3_02994_02494_01994_512`, for example, the net
increase was 33, yet the distance counts require at least 120 removals
and 153 additions.

Each row compares the reviewed line or the earlier gate with main.
“Both required” counts cubes where even the greatest possible overlap
leaves some removals and some additions. Both [registered predictions](../docs/preregistration/2026-12-26_seam_turnover.md)
held for the reviewed line on Scroll 3. The distance bands raised the
minimum removal count and four of eight cubes required both changes.

| Scrolls, size | Arm | Net | Min removed from totals | Min removed from bands | Min added from bands | Both required |
|---|---|---:|---:|---:|---:|---:|
| 3, 512³ | line | +1,558 | 152 | 421 | 1,979 | 4/8 |
| 3, 512³ | gate | +1,554 | 151 | 423 | 1,977 | 4/8 |
| 1 and 5, 512³ | line | +922 | 173 | 256 | 1,178 | 2/4 |
| 1 and 5, 512³ | gate | +928 | 171 | 251 | 1,179 | 2/4 |
| 1 and 5, 256³ | line | -86 | 315 | 358 | 272 | 3/6 |
| 1 and 5, 256³ | gate | -79 | 307 | 346 | 267 | 3/6 |

For each cube, split occupied locations by distance to the same
sampled hand traces. The bands cover up to two voxels, over two
through four, and over four. A location occupied in both runs stays
in the same band. Within a band the two runs can share at most the
smaller count. Sum those three minima, then maximize that sum over
all nested integer counts compatible with both rounded precisions.
Subtract this maximum overlap from the old and new totals to get the
two lower bounds. The totals-only calculation uses one band per cube.
Sum over separate cube runs. A location in overlapping crops counts
once per run.

The counts cannot tell us where a particular path moved. A removal
can reflect a shift by one voxel or the elimination of a duplicate.
The bounds also miss any change in path identity at a location that
remains occupied. They do not count lost fibers or proofreading edits.

## How much of the run-length gain survived the merge penalty?

**Less than half at four voxels on Scroll 3.** The 356.5 extra
seconds of cached processing coincided with a raw expected run length
(ERL) gain of 3.50 to 3.53 voxels, weighted by annotated length. After
the merge penalty the gain was 1.59 to 1.62 voxels. That leaves 45% to
46% of the raw gain. The [prediction of at least half](../docs/preregistration/2026-12-25_seam_merge_penalty.md)
failed even allowing for rounding. At two voxels the fraction rose to
76% to 82%, although the absolute penalized gain was smaller.

The [scorer](../src/vesuvius_autoresearch/fibers/eval_trace.py) sums
squared run lengths and divides by the full hand-traced length. The
penalty removes all runs assigned to an instance that touches more
than one hand trace. A merge involving two long runs can therefore
cost more than one involving shorter runs, even at identical coverage.

Both arms compare against untrimmed main. The reviewed 0.8 line
uses the timings above. The earlier 1.0 gate is a score control only.
“Gain to loss” counts cubes where a definite raw gain became a
definite penalized loss. “Uncertain sign” counts cubes where rounding
could leave either change at zero.

| Scrolls, size | Tolerance | Arm | Raw gain | Penalized gain | Penalized / raw gain | Gain to loss | Uncertain sign |
|---|---:|---|---:|---:|---:|---:|---:|
| 3, 512³ | 4 | line | +3.50 to +3.53 | +1.59 to +1.62 | 45% to 46% | 0 | 0 |
| 3, 512³ | 4 | gate | +3.50 to +3.53 | +1.59 to +1.62 | 45% to 46% | 0 | 0 |
| 3, 512³ | 2 | line | +0.71 to +0.74 | +0.56 to +0.59 | 76% to 82% | 0 | 0 |
| 3, 512³ | 2 | gate | +0.71 to +0.74 | +0.56 to +0.59 | 76% to 82% | 0 | 0 |
| 1 and 5, 512³ | 4 | line | +3.11 to +3.14 | +0.96 to +0.99 | 30% to 32% | 1 | 0 |
| 1 and 5, 512³ | 4 | gate | +3.11 to +3.14 | +0.97 to +1.00 | 31% to 32% | 1 | 0 |
| 1 and 5, 512³ | 2 | line | +0.21 to +0.24 | +0.13 to +0.16 | 55% to 70% | 0 | 0 |
| 1 and 5, 512³ | 2 | gate | +0.21 to +0.24 | +0.13 to +0.16 | 56% to 71% | 0 | 0 |
| 1 and 5, 256³ | 4 | line | +3.52 to +3.55 | +1.64 to +1.67 | 46% to 48% | 1 | 0 |
| 1 and 5, 256³ | 4 | gate | +3.63 to +3.66 | +1.64 to +1.67 | 45% to 46% | 1 | 0 |
| 1 and 5, 256³ | 2 | line | +1.10 to +1.13 | +0.59 to +0.62 | 52% to 56% | 1 | 0 |
| 1 and 5, 256³ | 2 | gate | +1.10 to +1.13 | +0.59 to +0.62 | 52% to 56% | 1 | 0 |

At four voxels both reversals were on Scroll 5. On
`s5_15494_04494_02494_512` the reviewed line gained 1.20 raw voxels
and lost 0.22 penalized voxels. On `s5_05497_02497_02497_256`
it gained 0.45 and lost 0.27 even though both arms recorded 16 merges.
At two voxels the reversal was on `s5_16997_03497_03997_256`.
The other two-voxel loss, on `s5_05497_01997_02997_256`, was already
a loss before applying the penalty.

For each cube multiply the paired score difference by its annotated
length. Sum across cubes, retaining losses, and divide by the group's
total annotated length. That denominator cancels in the ratio of gains.
Use all endpoint combinations with ±0.005 per recorded score and ±0.05
per shared length. Bound the sums separately and round the final limits
outward. These conservative ranges reflect display precision only.
The ratio measures the change in score. It cannot establish the
share of correct joins or whether the trim improved a fitted surface.

## Scope and reproduction

Both [timers](../scripts/afv_generator_join_line.py) start from cached
predictions and include spline fitting, stitching and cleanup. They
exclude inference, scoring and final AFV export. Keep the separate
1,024³ zone timing in the [draft](../docs/PRIZE_FILING_2026-12_DRAFT.md).
That zone has no corresponding crossing count here. These ratios
cannot estimate proofreading time or the effect on a fitted surface.

Run `python repro/fibers/seam_cost.py` from the repository root to
rebuild the cost tables and transition bounds from the [frozen results](afv_generator_join_line.json)
and check the [earlier gate](afv_generator_join_identity_gate.json).
The calculation uses only the Python standard library. The original
[study](afv_generator_seam_repair.md) and its verdict are unchanged.
