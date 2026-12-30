# Research strategy: First Letters and biting fixes on one RTX 4090

**December 25: the First Letters prize is closed.** villa archived it on December 24 Pacific, with up to four awards still unmade
([villa #3133](https://github.com/ScrollPrize/villa/pull/3133), merge `54e1f07ad`; [record](../reports/evidence/first_letters_prize_closed_2026-12-25.json)). The change gives no reason.
**This strategy's first rank was that prize, so the ranking below is out of date until the owner chooses a new one.** The dated records are left as they were written.
- **Still open:** the 2027 Grand Prize (June 25, 2027), 3D Ink Detection (January 10, 2027; our route to it was closed on December 9), PHerc. Paris. 4's title (June 25, 2027), and the monthly Progress
  Prizes, whose text did not change.
- **The scrolls we read are still Grand Prize scrolls:** PHerc. 0125, 0191, 0257, 0800, 0813 and 0826. That prize asks for a whole scroll, unrolled and readable.
- **Text found there still stays private.** villa asks that new text found while competing for the open prizes is not shared until it announces the prize. The rule below on renders, predictions and notes stands.

**November 16 status and independent assessment:** [dated strategy review](STRATEGY_REVIEW_2026-11-16.md).
PHerc. 211 has since received its First Letters award; the announcement says seven prizes remain.
**December 20:** villa's site now records First Letters awards for PHerc. 211, 846A and 846B (November) and for
PHerc. 358 (December, the Greek Library Team; villa #3041, merged December 17), and allows at most 4 more. PHerc.
358 was one of our band reads (finding 126): it stays on the Grand Prize list, and the local look page now lists it
last, marked off the First Letters list.
The review proposes updated readers, validation gates and bounded compute allocation. It does not adopt
new experiments, alter frozen records or resume paused work. The November 10 decision record below is retained.

**Reviewed November 10, 2026 UTC and accepted by the owner that day.** This replaces the October 28 strategy,
whose first rank (Villa #2141, #2258 and #2259) has merged. [FINDINGS](../FINDINGS.md), published measurements
and registrations remain the record of results. The budgets, dates and gates below are proposals for new work,
not registrations or measured runtimes. The probabilities are judgements, not measurements. No new experiment
was run for this review.

The owner's goal is a Progress Prize every month while working towards a milestone prize. The record below
bounds the first half: September's confirmed award for merged fixes was \$250; comparable work by
others earned \$250 to \$1,000, and the \$20,000 awards went to whole unwrapping capabilities shown at scale.
More of the same work reaches neither goal. The one five-figure prize whose published winning method fits this
machine is First Letters. So the main line is a
First Letters campaign on unread scrolls with the public PHerc. 343 recipe, and the monthly submissions are
what running it produces: fixes where Villa's tools break on consumer hardware, a documented workflow, meshes,
and nulls. The measured fiber-generator fixes are landed alongside.

The strongest argument against this ordering is that the chance of letters on any one scroll is low. A
community survey rendered 971 cm² across 21 scrolls and found none, and other contributors already run the same
recipe on eligible scrolls. The campaign ranks first anyway because its kill test is cheap, its by-products are
the kind of work the monthly prize has paid for, and nothing else measured here has a route to more than about
\$1,000.

## Operating workflow — November 22, 2026

Use this strategy as the common entry point for Villa contributions and milestone research.
The [November 12 roadmap](PRIZE_ROADMAP_2026-11-12.md) supplies candidate work and its gates;
the [November 16 review](STRATEGY_REVIEW_2026-11-16.md) supplies the later assessment;
the [November filing draft](PRIZE_FILING_2026-11_DRAFT.md) holds the evidence for owner review.
The [dated GPU-worker handoff](LAB_NOTEBOOK.md#2026-11-22-gpu-worker-handoff-prize-evidence-and-execution-gates)
records the next worker's evidence, prerequisites and owner decisions in the existing notebook.
Their dated proposals, historical tables, frozen reports and registrations remain intact.
This section connects those records to the existing engineering workflow; it creates no new
schedule, experiment registration, filing or permission to resume held work.

### Monthly Progress Prize: evidence from useful shipped work

The [September filing](PRIZE_FILING_2026-09_SUBMIT.md) lists five upstream Villa merges.
The [first October receipt](PRIZE_FILING_2026-10_SUBMITTED.md) and
[second October receipt](PRIZE_FILING_2026-10_SECOND_SUBMITTED.md) together record five more,
with both submissions received before the October deadline. Three October fixes were
documentation (#2022, #2155 and #2259). #2044 also completed actual Scroll 1 scoring at a
recorded 13.8 GB peak after stock scoring ran out of memory. Keep that measured run's
recorded settings, cost and limitations.
The [award record](PROGRESS_PRIZE_AWARDS.md) and
[official winners page](https://scrollprize.org/winners) credit
September's \$250 to useful merged Villa PRs. October's practical-contribution comparables
include Liam Warner, Giovanni Pellerano and Eugenio Giuseppe Nerelli. The checked public
awards and filing records contain no private judging rationale. A merge, a timely filing
or a comparable award does not establish scientific validation, reviewer endorsement,
prize qualification or a future payment for our work.

For November, keep Villa #2258 in the filing as supporting CPU seed-placement evidence;
it establishes neither tracing nor reading gain.
[#2463](https://github.com/ScrollPrize/villa/pull/2463) merged on November 24
(06:10 Pacific, merge commit `bcbb7e4c`): both FlowSnap presets had failed before
optimizing (villa #2458). At the November 24 upstream check (12:36 Pacific),
[#2465](https://github.com/ScrollPrize/villa/pull/2465) and
[#2501](https://github.com/ScrollPrize/villa/pull/2501) were open and unmerged.
Record an exact merge commit and date before changing their credit to merged; review
activity alone is insufficient. The filing draft remains subject to owner review and
the official rules checked on filing day.

For December, give first consideration to the existing measured multi-block fiber seam
trim/deduplication lane, findings 106–109 (see the
[seam confirmation](../reports/afv_generator_seam_confirmation.md) and roadmap).
First check current upstream overlap and ownership, then obtain fresh native validation
of the actual consumer path. Preserve the registered comparisons, coverage losses and
the distinction between generated crossing diagnostics and hand-traced ERL evaluation.
The one-block default is unaffected by the trim. These findings justify investigating
an integration candidate; they establish neither reading gain nor current PR readiness.

### Milestone research: one controlled campaign

First Letters remains the priority on the single RTX 4090 with 24 GB VRAM: one GPU
campaign at a time, only when the card is available and existing owner gates permit it.
Use the existing preregistration, positive and negative controls, clean held-out data
and separation of training, selection and final evaluation. Retain the campaign's
existing continue/stop gates and the [existing kill criterion](#the-first-letters-campaign);
a failed control or exhausted gate returns the work to owner review rather than an
unbounded search. Possible letter candidates, identifying locations, renders and
predictions stay private under the existing disclosure restrictions. Release and filing
decisions remain with the owner. Title work is opportunistic within those gates;
the Grand Prize is a possible team contribution, not a separate solo campaign.

### Route campaign failures through normal engineering

1. **Capture the failure before coding.** Keep the command, input provenance and license,
   upstream revision, environment, resource limit, expected behavior and actual failure.
   Prefer reproducible failures in tools being used on public, licensed inputs. Separate
   synthetic reproduction, real-input execution and scientific performance in the log.
2. **Check overlap and route to the existing worker.** Inspect current issues, PRs and
   ownership before assigning a fix. Reuse the active Villa or AutoResearch lane instead
   of opening a competing effort. Preserve other workers' branches and frozen studies.
3. **Verify a narrow change.** Reproduce the baseline failure, compare the fixed behavior
   on the same inputs, add relevant regressions and obtain independent review. Record
   exact commits, commands, resource costs, regressions and unavailable checks. CPU
   contracts do not substitute for required native, GPU or real-data validation.
4. **Return evidence to the shared record.** Link the result from the existing findings,
   reports and filing draft as appropriate. Distinguish local, posted, merged, adopted
   and scientifically validated work; preserve negative and null results. Bundle shipped
   small fixes for the existing monthly owner review instead of treating each as a prize.

Keep the existing limits of **three open Villa PRs and two code-fix PRs per week**, plus
the owner decision for posting and the required user-facing explanation of actual use,
before/after behavior and limits. These are the existing weekly and owner gates, not
a new quota to fill. The monthly and milestone tracks share failures and evidence;
neither bypasses publication holds, competing ownership or validation requirements.

### Villa report checklist for agents

For a Villa-facing lab/test report, use the [existing test-report sections](../.github/TEST_REPORT_TEMPLATE.md)
with the fields below. Keep one evidence record and link it from the notebook and filing draft as appropriate.

- **Issue and real user impact:** link the issue, identify the actual workflow and expected behavior,
  and explain the observed failure, who it affects and the useful outcome the change should enable.
- **Pinned comparison:** name exact baseline and candidate commits and relevant dependency/native-reader
  versions. Use the identical licensed public input in both arms; record source URL/version, SHA-256,
  crop origin/shape, axes and pyramid level where applicable. State any controlled difference explicitly.
- **Reproduction:** give runnable commands, settings, seeds and resource bounds for both arms, plus
  the expected and observed before/after behavior. Link captured outputs/logs and their hashes;
  report the measured useful outcome with units, scope and any cost or regression.
- **Checks and attribution:** list passed, failed, skipped and unrun required checks separately.
  Distinguish synthetic fixtures from real inputs, Python metadata checks from native pixel/reader
  execution, and reported evidence from tests independently run by the reviewer. State who ran what.
- **Limits and decision:** state what the result establishes and what remains unverified, including
  whether tracing or reading was evaluated. Preserve the owner, overlap and publication gates.

Retain all required checks. Link existing receipts once and reuse evidence only for its verified
commits, inputs and settings; repeat validation when those change or a required gate calls for it.
Omit duplicate screenshots, logs and restatements that add no distinct evidence.

## Current rules and our local experimental contracts

The [official prize rules][prizes], read at Villa commit
`740f0103b9574e9e88bbb24a8438dbe1d5a1a0c0` (November 9, 2026), say:

> Large windows are fine, but you must demonstrate that the text is not
> hallucinated — for example by finding plausible text on held-out regions.

That quotation is from the Grand Prize false-positive requirement; First
Letters makes the same allowance and asks for different, plausible letters
on a held-out region. These rules require no training/prediction overlap,
reproducible inputs and methods, held-out validation and evidence of genuine
letterforms. They do **not** impose our historic 64-pixel / 0.5-mm cap.
The July plan wrongly treated that local restriction as current
eligibility policy and used it to dismiss larger-context research.

The detector and submission tools still impose their own conservative window
contracts. Their pass/fail results are local checks, not prize eligibility or
scientific validation. This strategy does not relax those runtime contracts,
change trained models or revise frozen experiments. A larger-window study
needs a separate explicit configuration, evidence contract and untouched
validation regions. Check the current official rules again before filing.

(Closed on December 24, 2026; see the top of this page. Kept as reviewed on November 10.)
First Letters pays \$50,000 per scroll to the first team that shows 10 legible letters within a single 4 cm²
area of an eligible volume, for at most 8 more scrolls, with a deadline of June 25, 2027 at 11:59 p.m. Pacific.
A submission needs the tifxyz mesh with its flattening, one programmatically generated image with a 1 cm scale
bar and annotated rows, a reproducible method, false-positive mitigation and held-out validation. The winner
must open-source code, data, model weights and results under a permissive license after winning. The same
section says:

> As with the Grand Prize, you **must not** make your discovery public until the prize is officially announced.

This repository is public. Renders, predictions and notes that show or locate possible text on an eligible
volume therefore stay out of it, out of Villa issues and PRs, and out of Discord, until the organizers announce
a result or the owner decides to publish a null. Until the owner chooses a private location, they stay on local
disk.

For Progress Prizes, the same source favors work that is released early, actually used, improves real-data
results, fixes bugs in tools people use, or is well documented. Since Villa [#2450][criteria] (merged
November 5) it also says:

> We discourage standalone analytic, auditing or evaluation tools, and instead encourage work that directly
> **advances unwrapping or ink detection**.

and that fixes for issues that are "theoretically wrong but rarely or never cause problems in practice are
unlikely to be awarded". Small fixes should be bundled. Prizes remain at the organizers' sole discretion; a
merged PR is not an award. The November deadline is November 30 at 11:59 p.m. Pacific; the
[November filing draft](PRIZE_FILING_2026-11_DRAFT.md) holds what will be filed.

## What the prize record shows

Read from the [winners page][winners] at the same commit. October's Progress Prizes were not announced at this
review.

| Award | What won it, July to September 2026 |
| --- | --- |
| \$20,000 | A whole unwrapping capability shown at scale: the ScrollFiesta automatic surface mesher (July), patch-based unwrapping with about 365 cm² of PHerc. 1667 (August), automated fiber extraction integrated with VC3D and the spiral fitter (September, Villa #1930). |
| \$2,500 to \$5,000 | Continued work on those pipelines, a 9 µm surface model, the reader-v2 ink model. |
| \$1,000 | One coherent enabling capability or documented study: spiral fitting on consumer GPUs, `fit_spiral` fixes, Zarr 3 read fixes, and an end-to-end First Letters attempt on PHerc. 0826 published with its commands, failures and costs. |
| \$250 to \$500 | A bundle of merged fixes, or one fix that bites: a renderer memory fix (\$500), a shared disk cache (\$250), spiralising PHerc. 0211 (\$250). |

Our [local award record](PROGRESS_PRIZE_AWARDS.md) confirms September's \$250 for merged Villa PRs.
It does not record July or August totals, so those months are unverified here rather than recorded as zero.
The September award shows that this kind of work can be recognized. It does not establish an award probability.

Three further facts set the ranking:

- **The automated fiber generator we are fixing is September's \$20,000 winner.** Fixes to it are fixes to a
  tool VC3D ships, not a new capability.
- **Two First Letters prizes were awarded in October 2026**, for PHerc. 306B and PHerc. 343. The
  [PHerc. 343 repository][recipe] publishes its whole method. The PHerc. 306B method was not read for this
  review.
- **The wishlist is empty.** Villa issues #191, #192 and #193 were closed on November 1. On November 10 no open
  issue carried `help wanted`, `good first issue` or `VC3D`. The [open problems page][problems] is the only
  live list of what the organizers want.

## Ranked work

| Rank | Direction and next deliverable | Bounded first step | Continue / stop decision |
| --- | --- | --- | --- |
| 1 | **A First Letters campaign on unread scrolls with the published PHerc. 343 recipe.** Next deliverable: the first band on an eligible scroll, read as a detection test. | The kill test passed on November 10 for the chain from the published windings to the image: 99.95% of the published image's pixels rebuilt identically, none off by more than 5 of 255 ([report](../reports/first_letters_343_reproduction.md)). The mesh step (distance field, spiral fit, snap, flatten) ran here on November 12: windings fitted on this machine lie on the published sheets (76% and 81% of nodes within 2 voxels) and carry the published ink (r = 0.86 over the letter boxes against controls of 0.17), in about 3.5 hours, 3 h 09 min of it the fit ([report](../reports/first_letters_343_mesh_step.md)). The first eligible band is fitted: on PHerc. 0211 (z 10250 to 11750) the recipe's fit, unchanged, put its windings on predicted sheets on November 13 (`ON_SHEETS`: median excess 0.086 against 0.000 for an unconverged fit and 0.140 on PHerc. 343; [report](../reports/first_letters_0211_band_fit.md)). Next, a registered ink read of a subsample of that band's windings, kept on this machine. One band of one scroll at a time, with no training on the target. | The stop condition on the mesh step did not fire: it runs here and its windings show the published ink. From here the controls and the kill criterion in [the campaign section](#the-first-letters-campaign) decide. Judged chance of letters on a given scroll: low, a single-digit percentage. Confidence that the by-products are prize-eligible work: high. |
| 2 | **Land the measured fiber fixes in Villa:** the seam trim (findings 106 and 107), cross-block duplicates (108), link splice (105) and seed heading (100 and 103). The aim is unchanged: fibers that reach farther without switching. | No new GPU work. Finding 109, the registered confirmation of both seam changes on ten cubes of Scrolls 1 and 5 that ScrollGT does not ship, returned `CONFIRMED` on November 10. Each Villa PR or issue is posted on the owner's decision, inside the limits of three open PRs and two code-fix PRs a week. | Propose only what held up on held-out cubes, and say where it does nothing: VC3D's default zone is one block, where the trim changes nothing, so the case rests on multi-block zones. Promise no reading gain; no geometry change measured here has produced one. Finding 109 confirmed both seam changes, so a PR can state both scrolls' figures: lead with the cubes cut at Scroll 3's block size, and state the coverage cost. Confidence of a merge: moderate. Of more than \$250 to \$500: low to moderate. |
| 3 | **Fix the defects the campaign hits on a 4-core, 31 GB, one-4090 machine.** Deliverable: each fix as a small Villa PR with before/after logs from the real run, bundled monthly. | CPU only. A fix starts from a failure reproduced here on current Villa main, never from reading code. At most two code-fix PRs a week. | No queue exists in advance: of eight open issues checked as starting candidates on November 10, six already had an open PR that references them (see [reuse](#where-to-reuse-existing-work)). Do not compete with an open patch; validate it on real data if that is what its author asks for. Confidence: moderate, conditional on rank 1 running at all. |
| 4 | **Dense winding inputs for scrolls other than PHerc. Paris 4.** | Parked, with no budget. | Start only if rank 1 shows that these inputs are the binding constraint on a fit. Two attempts argue for caution: a contributor's CT peak count was wrong on a quarter to a third of segments, and our ink-derived constraints were circular. Confidence: low. |

Rank 2 addresses the official request for conservative fiber tracing, and rank 4 the request for automated
prior information for the spiral fit ([open problems][problems]). Rank 1 also serves the larger prize: the
prize page calls the Grand Prize's ink stage the same problem as First Letters and says to start there, and
twelve of the thirteen Grand Prize volumes are also First Letters volumes.

## The First Letters campaign

**Eligible volumes.** `prizeEligibility.json` at the same commit lists 20: PHerc. 0125, 0175A, 0175B, 0191,
0211, 0257, 0268, 0358, 0483A, 0483B, 0490A, 0490B, 0800, 0813, 0826, 0846A, 0846B, 1203, 1218 and 1545. The
Grand Prize list has 13; all but PHerc. 1447 are among the 20.

**The recipe.** The [PHerc. 343 repository][recipe] (commit `e8370f1f`, MIT, read on November 10; steps 2 to 5
run here the same day, at one depth) describes five steps. Villa's spiral chain at commit `0fb38c45` is run on
the band z 9500 to 11000 with the author's own scroll axis, and the windings are snapped onto the m7 surface
prediction and flattened with lasagna. Two adjacent windings are joined into one segment. VC3D `41701aa` renders
66 layers one voxel apart. Four released 9 µm ink models (dense_native, ink_9um seeds 42 and 43, Hecate 9.6 µm),
none trained on that volume, run at every depth from −15 to +15. The image is the mean of the four models'
z-scores. It asks for Linux and one 24 GB NVIDIA GPU.

**What we already have.** A converged `fit_spiral` run and a lasagna render path on Scroll 1
([`repro/spiral_render/`](../repro/spiral_render/README.md)). Nothing on an eligible volume.

**What is published for other scrolls.** The community's eligible-spiral-dataset reports tracks for 9 of the 13
Grand Prize scrolls and an umbilicus for 3. At our September 7 read the umbilicus was published for PHerc.
0125, 0211 and 0826, and the dense winding inputs (`winding_inference/`, `outer_shell/`) for PHerc. Paris 4
only. Recheck both before choosing a scroll.

**Evidence against.**

- The first-letters-survey grew 65 patches (971 cm²) on the 21 First Letters scrolls that had no catalogue
  segments and found no letters. Its own calibration on PHerc. 0841, a scroll the models never saw, showed ink
  only at blob level on the team's surfaces, and its automatically grown patches left the text-bearing sheet.
  The catalogue's summary is that a null from that pipeline says little. It does say that released models may
  show less than letters even on a correct surface of an unseen scroll.
- The spiral-winding-audit found that the recipe's snap step stacked 15 to 17% of consecutive windings onto one
  surface on PHerc. 0175A and 0800 fits, against 1.7% on the awarded PHerc. 343 pair. A band can therefore
  render the same papyrus twice and look like a result.
- We are not first on these scrolls. The catalogue and winners page show recipe fits on PHerc. 0175A and 0800,
  an end-to-end attempt on PHerc. 0826 and a spiral fit of PHerc. 0211.
- The PHerc. 343 author reports rented RTX 4090/5090 machines and a local RTX 3090. The render and the ink models
  fit this host (8 minutes, and 17 minutes for the eight jobs of one depth, at a peak of 3,174 MiB of GPU
  memory). The mesh step subsequently ran on this host in about 3.5 hours
  ([finding 110](../reports/first_letters_343_mesh_step.md)); that establishes capacity on the PHerc. 343 band,
  not on other scrolls or larger bands.

**Controls, fixed before any eligible-scroll result is read.**

1. The PHerc. 343 image reproduced here (the kill test). Passed on November 10 from the published windings
   onward ([report](../reports/first_letters_343_reproduction.md)), and on November 12 for the mesh step
   ([report](../reports/first_letters_343_mesh_step.md), finding 110).
2. PHerc. 0841 as a hard positive control: record what the recipe shows where text is known and the models
   are unseen. The ink half ran on November 13 on the team's three published, labelled surfaces
   ([report](../reports/first_letters_0841_surface_control.md), finding 111): `BLOB_LEVEL_SIGNAL`. At a depth and
   side chosen with labels on one segment, the four-model ensemble scores AUC 0.75 and 0.72 against the labels on
   the other two, with a slid-map floor of 0.53 and the team's own model at 0.92 and 0.87. The maps show strokes
   where the letters are and no readable letter. The mesh half cannot run on PHerc. 0841 from public inputs: its
   lasagna normal and gradient volumes are not published.
3. A stacked-winding check on every band before its image is read.
4. Depth-shuffled renders through the same models, as the negative control for model-invented letterforms.
5. No training on the target until a band shows row-aligned signal. If iterative labelling starts, training
   and prediction regions stay disjoint, as the rules require.

**What the PHerc. 0841 control changes.** A band on an eligible scroll is a detection test: it is read with a
depth sweep on both sides (on PHerc. 0841 one side scored 0.76 and the other at most 0.56), a blank band is weak
evidence of no ink, and strokes are not letters until a sharper ink step than these four models says so.

**Which scrolls the fit can run on.** Read on November 13: of the 26 scrolls with published spiral tracks, 14
also have the lasagna volumes the fit requires. The eligible ones among them are PHerc. 0125, 0191, 0211, 0257,
0268, 0358, 0800, 0813 and 0826.

**Which scroll went first, and why.** PHerc. 0211, not PHerc. 0125. The fit must be told which way the spiral
turns going outward, and villa derives that from two orientation flags in the open-data catalog
(`metadata.json`). They give anticlockwise for PHerc. 0211 and 0826; PHerc. 0125 has no z direction there, so
its direction is unknown, and a 1,000-step trial fit does not tell the two directions apart (measured on
PHerc. 343). PHerc. 0125's inputs are on disk for when its direction is known.

**PHerc. 0826, fitted on November 14.** The same fit and score on PHerc. 0826's band gave `NOT_ON_SHEETS`
(median excess 0.004; [report](../reports/first_letters_0826_band_fit.md)). The cause is villa's default of 130
windings: in this band the papyrus ends near the 80th, and the 50 windings past it are not near any predicted
sheet. The 60 windings before the edge score like PHerc. 0211's (median 0.083, unregistered). There is no ink
read of that fit; the next step there is a fit with the winding count set to what the band holds, registered
separately. A score taken over all 130 windings mixes "do the windings follow sheets" with "is 130 the right
number", so later registrations score the windings the fit is asked for.

**PHerc. 0826, refitted with 80 windings on November 15.** With villa's outer winding set to 80 the same band
gave `PARTLY_ON_SHEETS` (median excess 0.103, 78.6% of 70 windings positive;
[report](../reports/first_letters_0826_winding_count.md)). That is 0.020 above the same windings in the
130-winding fit, enough for the registered `HELPS` and not enough to tell from seed noise (one seed each; 42 of
70 windings higher, sign test p = 0.12). The band has 45 windings at 0.07 or above that can be read for ink once
finding 113 has shown whether the blinded protocol works. A new scroll needs its winding count before its fit
is scored; so far that has taken a first fit with the default.

**The sheet-following score fails its control (November 15).** The same band fitted with the spiral declared to
turn the wrong way scored a median excess of 0.099 against 0.103, and would have passed finding 112's table as
`ON_SHEETS` (`SCORE_BLIND_TO_DIRECTION`; [report](../reports/first_letters_0826_wrong_hand_control.md)). A
wrong-handed spiral has to cross sheets twice a turn, so the score sees "near a predicted sheet, locally" and not
"follows one sheet round the scroll". The `ON_SHEETS` and `PARTLY_ON_SHEETS` verdicts of findings 112 and 115 mean
that and no more. No further band is read for ink on this score alone: the next step is a second instrument that
a wrong-handed spiral fails, checked first on PHerc. 343, where published windings exist. Finding 113's read
stands, with that caveat. The score cannot find PHerc. 0125's direction either.

**The same score works per tile, on PHerc. 343 (November 15).** Taken over tiles of 3.6 mm within finding 110's
raw fitted windings, the excess picks out the tiles that lie on the published windings (`LOCAL_GATE_WORKS`: AUC
0.895 against a floor of 0.777; all 32 tiles at 0.07 or above right, against 76% of all tiles;
[report](../reports/first_letters_343_tile_gate.md)). Every wrong tile scored below zero, and none lay on a
neighbouring sheet. So the score fails at how the turns join and works at the scale a First Letters tile read
needs, on one round scroll. Choosing tiles of PHerc. 0826's band by tile excess is the next read, registered
separately, if the owner agrees.

**PHerc. 0211 was awarded on November 15 and is now a positive control.** On the winner's published surface our
four ink models put ink where the winning reader put it (`READER_AGREES`: r 0.53 against controls of 0.09 and
below, the same at every depth tried; [report](../reports/first_letters_0211_reader_control.md), finding 118), and
no letter can be read from our map, where the winner's shows letters. Our reader finds ink and does not draw
letters; a reader that does is the missing piece, and whether the winning reader's CC BY-NC weights may be used in
a submission is the owner's question. Whether the recipe's own fit lands on the winner's sheet is finding 119.

**The recipe's fit reaches the winner's sheet in two pieces (November 16).** Fitted unchanged on a band around the
winner's surface and snapped, the chosen winding has 31% of the winner's nodes within 2 voxels (`PARTLY_ON_IT`, as
predicted; [report](../reports/first_letters_0211_winner_band.md), finding 119). Described after the verdict: 88%
of the winner's nodes lie within 2 voxels of some winding. One winding follows the winner's sheet for 34 mm, at
finding 110's line, and a winding two further in follows the rest. The two windings between them sit between
predicted sheets. So a read of one unrefined winding can follow a text-bearing sheet for a few centimetres and
then leave it, and a blank read of one winding says little about the next. Which of the two surfaces changes sheets
is not settled. The next step is our fit and reader together at this known place, registered separately.

**Reader V3, an MIT reader, is closer to the winning map and still not legible (November 16).** On the same render
and cells it beats the four models in r by 0.097 and in overlap with the winner's ink by 0.10, at every depth tried,
short of the registered r margin of 0.10 (`V3_NO_CLOSER`; [report](../reports/first_letters_0211_reader_v3.md),
finding 120). Its map has a clean ground and a few letter shapes where the winner's has letters, and no word can be
read from it. So the ensemble stays as the registered reader, Reader V3's map is cheap to make beside it (8
minutes a surface), and the winning reader, CC BY-NC, is the only reader known to draw letters on this surface.
Whether it may be used in a submission is the owner's decision.

**End to end at the known place, our pipeline finds the ink and our geometry costs almost nothing (November 16).**
Our own fit's four windings nearest the winner's surface were snapped, flattened, rendered and read, then carried
onto the winner's surface. They give r 0.52 against the winning map (`E2E_AGREES`, as predicted;
[report](../reports/first_letters_0211_end_to_end.md), finding 121), on 83% of its cells. On the same cells the
same models on the winner's own surface give 0.54, and Reader V3 loses nothing (0.629 against 0.627). So a band read
with this pipeline is a working detection test where its windings lie on sheets, and on the known text what
separates it from letters is the reader. Neither reader we have draws a readable word there; the winning reader
(CC BY-NC) is the owner's decision.

**The 2023 Grand Prize TimeSformer is the weakest of the three permissive readers there (November 16).** On the
winner's surface it gives r 0.24 against the four models' 0.53 (`GP_FARTHER`, as predicted;
[report](../reports/first_letters_0211_gp_timesformer.md), finding 122): it finds the ink, weakly, and draws no
letter shape. Of the permissive readers on this machine Reader V3 is the best, and none draws a readable word on
this surface. The reader question rests on the owner's decision about the winning reader.

**The owner approved the winning reader, and it runs here (November 16).** Studio (code MIT, weights CC BY-NC
4.0) reproduces the winner's PHerc. 211 map on this RTX 4090 from the winner's own weights and input: r 1.0 over
8.8 million pixels, differences of bfloat16 rounding (`REPRODUCED`, as predicted;
[report](../reports/first_letters_0211_studio_reproduction.md), finding 123). It took 75 seconds at 14.5 GB of GPU
memory. Next it reads our own geometry at the same place.

**Our own fit, read by Studio, draws the winner's letters at the known place (November 16).** Finding 121's four
windings of our unrefined fit, read by Studio and carried onto the winner's surface, give r 0.82 against the
winner's map (`STUDIO_E2E_CLOSE`, as predicted; [report](../reports/first_letters_0211_studio_e2e.md), finding 124).
The controls are −0.05 (reversed planes) and 0.11 (slid). In my reading the image shows the winner's letters in all
three lines. Our renderer costs almost nothing (r 0.97 on the winner's own surface); the geometry costs the rest.
On one RTX 4090 the recipe's fit with Studio is a pipeline that draws letters where letters are known. The next
step reads every winding of a still-eligible band that way, for the owner to inspect.

**Studio draws PHerc. 343's published letters too, so a blind Studio band read tests the band (November 20).** On
the recipe's published surface of PHerc. 343, a scroll it was not trained on, Studio's map gives r 0.6238 against the
recipe's ensemble map, above every one of the ensemble's four models against the other three (0.41 to 0.6195), with
controls of 0.10 (reversed planes) and 0.21 (slid) (`STUDIO_343_AGREES`, as predicted;
[report](../reports/first_letters_343_studio.md), finding 127). In my reading it draws both published rows of
letters, more legibly than the ensemble. Its training did include a fragment that may come from the same roll.
Studio stays the reader of the blind band reads, and the ensemble is not needed beside it. Studio's published
tiling would read 2.4 times faster but differs from the winner's command (r 0.94, short of 0.98), so the reads keep
the winner's command (`WINNERS_TILING_KEPT`, not as predicted; [report](../reports/studio_published_tiling.md),
finding 128).

**Studio also draws PHerc. 343's letters on our own fit of the place (November 22).** Finding 110's own windings
w047 and w048, read by Studio and carried onto the published surface, give r 0.8999 against Studio's map of that
surface (`STUDIO_343_OWN_CLOSE`, as predicted; [report](../reports/first_letters_343_studio_own.md), finding 136).
Against the published ensemble image they give 0.6042, where Studio on the published surface gives 0.6286 on the
same cells. So the whole route (fit, snap, flatten, render, Studio) is checked at two places with known text, one
crushed and anticlockwise (PHerc. 211) and one clockwise (PHerc. 343). A blank band of PHerc. 0813, which is
clockwise, would carry the same weight as one of PHerc. 0826 or 0358.

**All 70 windings of PHerc. 0826's fitted band read by Studio; the images wait for the owner (November 20).** Every
winding of finding 115's fit was snapped, flattened, rendered and read with no failure, in 8 h 48 min against the
registered four hours, because this band's render canvases are more than three times the size of finding 124's
([report](../reports/first_letters_0826_studio_band.md), finding 125). No automatic verdict was registered: the
images stay on this machine and the owner reads them. Described from the geometry alone: the registered render rule
(normals against the band's centre) kept the two innermost windings, which the scroll's axis says should have been
flipped, so their maps read the other side; the inner windings w010 to w026 are stacked; and in the median winding
two thirds of the rendered nodes lie within 2 voxels of the predicted sheet, falling from 0.79 at the inner third of
radii to 0.54 at the outer, where the snap's grid is coarsest. Later band reads orient against the axis and snap on
a denser grid.

**PHerc. 0358's band fits on the sheets, and all 111 selected windings were read; the images wait for the owner
(November 21).** (Since December 17 PHerc. 358 is awarded to another team and off the First Letters list; see the
note at the top.) The recipe's fit of z 8872 to 10372 at villa's defaults is `ON_SHEETS` by finding 112's table
(median excess 0.0863, 0.925 of windings positive), one line better than predicted. The outermost third fits best
([report](../reports/first_letters_0358_studio_band.md), finding 126). The 111 windings with positive excess were
subdivided twice, oriented against the axis and read by Studio with no failure, in 17 h 56 min against the
registered eight hours. Described from the geometry alone: every render points outward; 7 of 104 neighbouring pairs
are stacked, all inside w037; and the rendered share within 2 voxels of the predicted sheet holds from 0.73 at the
inner third of radii to 0.71 at the outer. That fits finding 130, though another scroll is not a controlled
comparison. No automatic verdict was registered: the images stay on this machine and the owner reads them.

**Our PHerc. 0358 read reached part of the face where the winners found letters (December 20).** PHerc. 358 was
awarded to another team on December 17, and their awarded surface and 4 cm² letter zone are public. Read winding
w053 holds 41.7% of that zone inside Studio's slab, parallel to it, and 57.7% of the sign area of the line they read
(`READ_REACHED_PART`; I predicted a miss; [report](../reports/first_letters_0358_winner_coverage.md), finding 148,
geometry only). It is the second awarded surface our fit reached (finding 119 on PHerc. 211). Whether Studio drew
ink there, and where the look-first order put those windows, is the next registration.

**At that place, Studio's map of our band read drew the winners' ink, and the look-first order put it 19th of 886
(December 20).** Carried onto the winners' zone, Studio's map agrees with their Reader V3 map at r 0.55, against
controls of 0.12 (slid) and 0.02 (their reversed-depth map). Agreement is highest on the letters: 0.67 on the sign
boxes and 0.71 on the read line (`STUDIO_AGREES`; I predicted `STUDIO_DISAGREES`;
[report](../reports/first_letters_0358_studio_vs_winners.md), finding 149). The best window holding the place ranks
19th of 886 in the glyph order (`TRIAGE_RANKS_THE_TEXT_HIGH`; I predicted a miss).
- **The rank:** inside the first 5%, and outside the first ten that the look page shows each band.
- **Legibility:** no letter is legible in Studio's map alone. On the look page's own pixels the place looks like
  the texture around it (post hoc).

So a band read like ours can carry real text into the right places, but on our page it need not look like text. The
winners' reader here, Reader V3, draws letters at this place; whether it does on our render is the next question.

**Reader V3 on our own PHerc. 0358 render agrees with the winners' map at r 0.72, against Studio's 0.55, but the
place still does not stand out on the page (December 21).** Over the same cells as finding 149, the winners' reader
run on our renders gives 0.7159, and 0.849 on the line they read. The controls are under 0.12 (`V3_CLOSER`, as
predicted; [report](../reports/first_letters_0358_v3_vs_winners.md), finding 150). So at this place changing the reader
closes part of the gap to their map. This run does not measure how much of the rest is our geometry; finding 151,
below, does.
- **On the look page's windows:** the place's share of V3's brightest 5% reaches twice its area in one window of three,
  as with Studio (`V3_PLACE_DOES_NOT_STAND_OUT`; I gave standing out 45%).
- **w054's window:** V3 draws letter-like strokes on the read line.
- **w053's two windows,** which the look-first order ranked higher: it does not.

As registered, no band is re-read with V3 on this result. The weak step is the look itself.

**At that place, our surface is what costs us: on the winners' surface, our renderer and Reader V3 agree with their map
at r 0.95, against 0.72 on ours (December 22).** The same reader and call, on X5c rendered by our renderer, give 0.9463
on the same cells (difference 0.23, 95% interval 0.17 to 0.31; `OUR_SURFACE_COSTS`, as predicted;
[report](../reports/first_letters_0358_v3_on_winner_surface.md), finding 151). On X5c our own pipeline draws letter
shapes, and on our surface it draws fragments.
- **Little of it is depth or the page's layout.** Our surface's depth costs 0.02. Our renders reach the reader mirrored
  and turned by up to 23°, which costs up to 0.05 (post hoc) and needs no new surface to fix.
- **Partly tilt and the surroundings.** Our r is 0.79 within 5° of X5c and 0.42 beyond 20°. About 0.15 is not explained.
- **The place is a fold.** Pieces of nine of our windings cover the one sheet, and reach 48% of the zone.

The proposal was to trace the sheet locally from the CT alone, at windows the look-first order ranks high, instead of
relying on the band fit, tested first on this awarded scroll with X5c as the reference. Its pilot is next.

**Traced without hand correction, villa's tracers jump between PHerc. 0358's sheets or stop short, so the local-tracing
run was not registered (December 22).** On a window away from the letters, surfaces joined from short patches reached
4.24 million square voxels, but the worst pair lay a sheet apart on 28% of what it shared
([report](../reports/first_letters_0358_local_trace_pilot.md), finding 152). Leaving out patches that contradict each
other removed the jumps between random halves (0 of 31 pairs, against 39 of 48), and the largest surface then stopped at
1.79 million square voxels, below the 2.5 set for going on. The letters' zone is about 4.5.
- **Not tested:** the letters' place itself, and tracing with a person correcting it, as the winners' surface was.
- **The place is probably no easier:** its predicted sheets lie as close together as the pilot window's.

**Correcting the trace by eye did not help either (December 23).** From one start on our own winding, with Claude reading CT
sections and giving the tracer 352 points over 8 rounds, the trace reaches 7% of the letters' zone and scores Z 0.2832, against
0.4639 for our windings (`TRACE_DOES_NOT_HELP`, as predicted; [report](../reports/first_letters_0358_corrected_trace.md), finding 153).
On the cells both reach, it reads worse than the same trace uncorrected (0.8012 against 0.8375).
- **The corrections were right where sheets have open gaps and wrong at creases.** Graded afterwards against the winners' surface, all
  17 along the left edge brought the trace closer, and all 9 at a crease moved it off.
- **It was on the winners' sheet, but most of the letters lie past a torn fold** that it did not cross.

**villa's new winding surface model grows large enough surfaces there, but they jump sheets (December 23).** From 23 starts fixed
beforehand it grew nine surfaces of 5.2 to 5.6 million square voxels with no correction. The one that reaches the most of the letters'
zone reaches 15% and scores Z 0.2337; all nine together score 0.3599, against 0.4639 for our windings (`TRACE_DOES_NOT_HELP`, as
predicted; [report](../reports/first_letters_0358_winding_surface.md), finding 154). As registered, we stop here with this model.
- **No two of the nine keep to one sheet together,** which needs no answer key to see. 48% of the zone is beside a surface but on none.
- **Two things found afterwards:** one surface lies along 82% of the zone, about one sheet off, so the damage can be crossed. And the
  rule for skipping starts left out three of the four that lay on the winners' sheet.

**villa's default winding model would not fix our fit there either (December 24).** None of our band fits has used it. Before paying for a
refit, a check on 3,769 rays through the winners' sheet asked whether its sheet counts give that sheet one winding number. They give a less steady one
than our fit already does, at every distance up to 12 sheets, so there is no refit (`NO_GO`;
[report](../reports/first_letters_0358_winding_model_check.md), finding 155). The check's premise was partly wrong, and the report says how.
- **Our fit has the right winding on about 70% of the zone,** within half a winding. What we lose there is mostly the last few voxels to the sheet.

**Moving our own fit onto the papyrus's edge in the CT reads those letters better, in an exploratory test (December 24).** Each winding is moved by at most 16
voxels onto the nearest place where air turns to papyrus, as one unbroken surface found by a minimum cut. Z rises from 0.4639 to 0.5974 with all surfaces together
(gain 0.0664 to 0.2147), and from 0.3011 to 0.4536 for one winding alone
([report](../reports/first_letters_0358_face_following.md), finding 156).
- **It is not a confirmation.** The idea and the answer key both come from the winners of this place, and it took a second read after a layout fault of mine.
- **It did not hold at a second place.** Frozen and registered, the same method made our read worse at PHerc. 211: Z 0.7038 against 0.7669 (`FOLLOWING_HURTS`, interval of the change −0.0815 to −0.0440;
  [report](../reports/first_letters_0211_face_following.md), finding 157). So it is not used, and no eligible band is read again because of it.
- **The likely reason, not shown:** at PHerc. 0358 our surfaces scatter widely around the sheet and the method removes that. At PHerc. 211 they are already tight, and it only shifts them inward by about a voxel.

**villa's new reconstructions read better, for an existing reader, and it is not just sharpness (December 25).** villa published new reconstructions of 19 scrolls and pieces on December 23. On PHerc. 0009B and
0343P, scored against a separate finer scan, `ink_9um` agrees 46% better with that scan's ink on the new volume (mean r 0.1178 to 0.1716, 25 of 26 surfaces); Reader V3, which was trained on the old volumes of both, about the
same (0.4225, 0.4242). Sharpening the old volume recovers 7.5% of the gain ([report](../reports/new_reconstruction_ink.md), finding 158). Surfaces must be mapped across, not copied: the new volumes are 0.3% longer in z. Use AndreasHad04's published
files for that (vctomo-align, all 19). keethesh found a smaller gain on PHerc. 1447 with Reader V3 and V4, against labels drawn by people, the same day.

**A reader trained from nothing on a new volume finds more ink than one trained on the old (December 25).** Six pairs of runs, alike in all but the CT, trained on half of PHerc. 0009B and scored on the other half: mean r
0.3665 on the old volume, 0.4091 on the new (`NEW_TEACHES_MORE`, +0.0427, intervals +0.0360 to +0.0484 over papyrus and +0.0372 to +0.0481 over training runs; [report](../reports/new_reconstruction_training.md), finding 159).
All 36 scored parts improved. On PHerc. 0343P, which no run trained on, the gain is +0.0250 and leans on one surface. So readers for these scans should be trained on the new volumes. The step it supports is one trained on
several scrolls' new volumes and tested on PHerc. 1447, which Reader V3, Reader V4 and Argus V3 were not trained on, by their authors' or keethesh's account. No scroll is read again because of these two findings alone.

**Reader V5 gains little from the new volume of PHerc. 1447, and the test cannot settle it (December 26).** Reader V5 (Domenico Russo) as released, scored on the ink labels people drew for windings w058 and w060: mean AUC 0.850 on
the old volume, 0.857 on the new (`NOT_SETTLED`, +0.0072, interval -0.0025 to +0.0173; [report](../reports/reader_v5_on_1447.md), finding 160). Reader V3 gains +0.0101 and `ink_9um` +0.0312; only the last is clear of 0. V5's own
finder of the layer order turns w058 the wrong way round, where it reads at chance: run it with `--direction both`. Next, finding 161 tunes V5 on the new volumes of four scrolls and pieces and must beat 0.857 here.

**Tuning Reader V5 on the new volumes made it worse on a scroll it had not seen (December 28).** On PHerc. 1447 the tuned readers score 0.0347 below V5 as released (interval -0.0525 to -0.0175, `SECOND_READS_BETTER`;
[report](../reports/tuned_reader_v5.md), finding 161). The same tuning on the old volumes also hurts, by 0.0210, so the cause is the tuning and not the new CT. On a held-out winding of a scroll it was tuned on it gained 0.0125. So V5 is used as
released, on the new volume, and any later tuning must choose its settings on a scroll it leaves out.

**Reader V5 finds hand-labelled ink better than Studio, the reader of our band reads (December 28).** On PHerc. 1447, which neither was trained on, Reader V5 leads by 0.0308 in AUC on the new volume (interval +0.0160 to +0.0473) and by
0.0278 on the old ([report](../reports/studio_vs_reader_v5.md), finding 162). Studio's own gain from the new volume is not settled (+0.0041). The owner approved reading PHerc. 0125, 0191, 0257 and 0813 again
with Reader V5 from the new volumes, on the surfaces we have; that is finding 163, below.

**The four bands are read again with Reader V5, and the ranking of their windows has no support (December 29).** No scroll stands above the reversed control: 0, 1, 0 and 0 windows of 766, 563, 699 and 821 on PHerc. 0125, 0257, 0813 and
0191, where five were needed ([report](../reports/band_reads_v5.md), finding 163). That is no evidence against text: PHerc. 211's band, whose letters are known, has none of 452 above it either, and its letters rank no better than luck
could put them (p = 0.122; [report](../reports/known_text_v5.md), finding 164). The letters themselves show in Reader V5's maps of PHerc. 211 as level rows of strokes, to an eye that knew where to look. So the owner's look goes winding by
winding and not by the first ten, and it is still to be made. A lead, seen only afterwards: the two windings with the letters rank 3rd and 6th of 80 in how well Reader V5 and Studio agree. It needs a registered test on another scroll with
known letters before it orders any page.

**Both of these findings used ink labels that were 7 pixels out of place (found December 26).** villa's finer ink maps, shrunk to a coarse canvas, lie 7.2 to 7.6 pixels too far down and right (villa issue #2243). With the key
in its place finding 158 stands: 0.1307 to 0.1898, +0.0591; sharpening the old volume recovers 8.4% of it. Finding 159's readers had learned from the wrong place too, so all 12 were
trained again (December 28), and it stands: 0.3916 on the old volume, 0.4436 on the new (`NEW_TEACHES_MORE`, +0.0520, intervals +0.0458 to +0.0573 and +0.0416 to +0.0624). On PHerc. 0343P the gain is
+0.0355, or 0.027 without the surface it leans on. These replace the numbers given for both above. **Anyone who shrinks these maps to make labels should place them first:** `repro/new_reconstruction/place_label.py`.

**The twice-denser snap reads the same as the fit's own grid at the known place (November 21).** At PHerc. 211's
winner surface, finding 121's four windings subdivided twice before the snap give r 0.8168 against 0.8267 for the
same route on the fit's grid (`DENSE_READS_SAME`, as predicted; change −0.0099, margin 0.02;
[report](../reports/first_letters_0211_dense_read.md), finding 131). Yet they sit more on the predicted sheet: +0.0343
at the median within 2 voxels. So that geometric gain did not buy a better read here. The band reads keep the denser
snap, as registered, on geometry alone.

**Studio skips the windows with no CT and gives the same map in under 0.6 of the time (November 21).** Run with
the winner's command, the winner's loop without those windows gives maps within 0.00075 of the full loop's on two
of PHerc. 0826's windings and PHerc. 211's input. No pixel crosses 0.5, and the full loop's maps are identical to
the references. The skip took 0.5918 and 0.5781 of the time (`SKIP_ADOPTED`, as predicted;
[report](../reports/studio_skip_empty_windows.md), finding 132). Band reads registered after it use the skip, so
Studio, the slowest step, shrinks by about two fifths.

**A three-pass snap reads the same as one pass at the known place, and sits more on the sheet (November 21).** At
PHerc. 211's winner surface, finding 131's densified windings snapped three times give r 0.8217 against 0.8188
snapped once (`SNAP3_READS_SAME`, as predicted; change +0.0029, margin 0.02;
[report](../reports/first_letters_0211_snap_passes.md), finding 134). Their geometry gain is +0.0357 at the median,
so three passes are adopted by the registered tie-break, and finding 133 uses them. As with the denser grid
(finding 131), the gain on the sheet did not show in the read.

**Studio reads our geometry best at the depth the band reads already use (November 22).** At PHerc. 211's winner
surface, Studio's 16 planes were moved from 8 layers in to 8 layers out. Both geometries swept, finding 121's and
finding 134's, read best with no shift: they give r 0.8247 and 0.8135 at D = 0 (`DEPTH_ZERO_BEST`, as predicted;
[report](../reports/first_letters_0211_depth_sweep.md), finding 135). So the band reads keep layers 41 to 26. Over
±2 layers r changes by at most 0.0407. It halves 6 layers outward but stays above half 8 layers inward, and on the
recipe's PHerc. 343 surface it also falls faster outward. This measures a uniform depth error only, not a sheet
switch or an uneven surface.

**A submission image can be made from a band read the same day (November 22).** The PHerc. 343 recipe's MIT
`make_submission_image.py` draws the image the rules ask for: the area in cm², a 1 cm scale bar, the row lines, a
letter-size table and a sidecar. `repro/first_letters/submission/` feeds it a band read's mesh, 66-layer render
and Studio map. It also adds a reversed-plane control drawn with the same stretch, and a check of the flattening's
distortion ([README](../repro/first_letters/submission/README.md)). Dry runs at PHerc. 343 (our w047, 14 carried
letters in 4.00 cm²) and PHerc. 211 (our w035, at the winner's crop) show the known letters in reading order.
Our flattenings are as near isometric as the accepted meshes: 0.93 to 0.98 of edges within 10% of their flat
length, against 0.89 to 0.98. The script's own orientation rule holds only in PHerc. 343's frame. On PHerc. 211 it
turned the image by 180 degrees, so the flips now come from the catalog's flags, as on the band pages. PHerc. 0358
shares PHerc. 211's flags.

**PHerc. 0813's band fits on the sheets, and all 110 selected windings were read; the outermost lie past the
papyrus, and the images wait for the owner (November 23).** The recipe's fit of z 9996 to 11496 at villa's defaults
is `ON_SHEETS` by finding 112's table (median excess 0.091, 0.9167 of windings positive), one line better than
predicted. The middle third fits best ([report](../reports/first_letters_0813_studio_band.md), finding 129). The 110
windings with positive excess were subdivided twice, oriented against the axis (none flipped: the scroll is
clockwise) and read by Studio with no failure, in 17 h 48 min. Described from the geometry alone: 2 of 102
neighbouring pairs are stacked; the rendered share within 2 voxels of the predicted sheet is 0.6983 over w010 to w110
but 0.3157 over w111 to w129; and at the band's middle slice the windings from w115 outward lie past the outermost
predicted sheet. Villa's fit writes 130 windings whatever the scroll's size. No automatic verdict was registered: the
images stay on this machine and the owner reads them.

**A fit declared to turn the wrong way reads the known text as well as the published direction (November 23).**
Finding 119's fit of PHerc. 211's band was run again declared clockwise. Studio's read of its windings matches the
winner's map at r 0.841 on 0.8337 of the mask cells, against 0.8247 on 0.8309 for the published direction
(`WRONG_HAND_READS_ALIKE`; `WRONG_HAND_READS_PARTLY` was predicted;
[report](../reports/first_letters_0211_wrong_hand.md), finding 137). Checks written after the result show the fit
did turn the other way in the scan. Its windings still lie on the sheets, stepping across a net 1.78 to 1.89 of
them a turn. So a PHerc. 0125 band read may be registered with either direction declared. Its pages would carry
each sheet's text in pieces, broken where a winding changes sheet. The read waits for disk after findings 133 and
138.

**PHerc. 0800's band fits partly on the sheets, a quarter of its windings run between them, and the images wait for
the owner (November 23).** The recipe's fit of z 10250 to 11750 at villa's defaults is `PARTLY_ON_SHEETS` by finding
112's table (median excess 0.1802, 0.75 of windings positive), at the registered line
([report](../reports/first_letters_0800_studio_band.md), finding 133). The 30 windings left out lie between the
sheets: moved half a sheet spacing, they lie more on the sheet. The 90 with positive excess were subdivided twice,
snapped three times, kept unflipped by the axis rule and read by Studio with no failure, in 8 h 19 min, the renders
and Studio overlapped (the read took 0.68 of its steps' time). Described from the geometry alone: 4 of 66
neighbouring pairs are stacked; a median 0.907 of the rendered nodes lie within 2 voxels of the predicted sheet and
no winding's trusted share is under 0.8; and at the band's middle slice the outermost winding still has a median of 19
predicted-sheet runs outside it, so the papyrus outside it was not read. The first start was killed by systemd-oomd
and the chain ran again from the start; the second crossed oomd's 50% line twice, for about 6 s and 18 s, under its
20 s. No automatic verdict was registered: the images stay on this machine and the owner reads them.

**The PHerc. 306B team's glyph network puts PHerc. 211's known text 2nd in a band read, among windows of texture
(November 24).** Finding 119's band of PHerc. 211 was read the way finding 133 read PHerc. 0800 (80 windings), and
every window was scored by the network the PHerc. 306B team used to find their line
([report](../reports/first_letters_0211_band_triage.md), finding 138). The best window on the winner's text ranks 2nd
of 467 (`TRIAGE_FINDS_THE_TEXT`); on the team's own window grid, 9th of 400. The window ranked above it and those just
below show no letters, and their scores lie within a fraction of a logit of the text's: the ranking orders a look, it
does not detect text. As registered, the eligible bands' pages get their windows in glyph order, the first 10 first.

**PHerc. 0125's band, declared clockwise, fits on the sheets, and the images wait for the owner (November 25).** Its
winding direction is not published, so the recipe's fit of z 10250 to 11750 was declared clockwise, villa's default,
as finding 137 allowed. It is `ON_SHEETS` by finding 112's table (median excess 0.1269, 0.8167 of windings positive)
([report](../reports/first_letters_0125_studio_band.md), finding 139), which says nothing about the direction: the
score is blind to it. The 98 windings with positive excess were read by Studio with no failure, in 8 h 21 min.
Described from the geometry alone: 16 of 78 neighbouring pairs are stacked, more than at the other bands; and at the
band's middle slice the papyrus ends near w110 to w115, so the outermost windings read lie past it. Memory pressure
peaked at 49.84%, under systemd-oomd's line. No automatic verdict was registered: the images stay on this machine and
the owner reads them, with a look-first page in the glyph network's order.

**A fit whose scroll axis is 15 sheets off still reads PHerc. 211's known text, alike along the crush and partly
across it (November 30).** PHerc. 0191, 0257 and 0268 are eligible but have no published scroll axis, and villa's
estimator lands 8 to 50 sheets off on two of the seven scrolls that have one. Finding 119's fit was run with the
published axis moved 15 sheets along the crush and across it. Studio's read matches the winner's map at r 0.8161 on
0.7552 of the mask cells along it and r 0.8362 on 0.6496 across it, against 0.8247 on 0.8309
(`TOLERATES_15_SHEETS_PARTLY`, as predicted; [report](../reports/first_letters_0211_axis_tolerance.md), finding 141).
Windings 1,000 to 1,500 voxels from the centre follow the sheets at least as well as the published fit's; within 500
voxels they do not. As registered, a band read of PHerc. 0191 or 0257 on the estimated axis may be registered with
the windings within 1,000 voxels of it marked unreliable in advance. It waits for disk, which the owner decides.

**PHerc. 0257's band, fitted on the estimated axis, fits on the sheets, and the images wait for the owner (December
5).** With room freed by the owner, the recipe's fit of z 10250 to 11750 on `vc_gen_umbilicus`'s estimate is
`ON_SHEETS` by finding 112's table (median excess 0.093, 0.8667 of windings positive)
([report](../reports/first_letters_0257_studio_band.md), finding 142). Nothing measures the axis, and the score cannot
see a winding step between sheets. The 104 windings with positive excess were read by Studio with no failure, in 8 h
38 min. The 38 read windings within 1,000 voxels of the estimated axis are marked unreliable on both pages, as
registered; as predicted, the raw windings there follow the sheets less well than those farther out, narrowly (median
excess 0.0832 against 0.1028, distances weighted by area; corrected on December 5 from a split that counted nodes and
reversed it). At the band's middle slice the papyrus ends near w100 to w105. No automatic
verdict was registered: the images stay on this machine and the owner reads them, now six eligible bands.

**A 3D ink model taught at 9 µm by Reader V3 on PHerc. 0125's windings does not clear the kill line on PHerc0841
(December 7).** For villa's 3D Ink Detection prize, villa's `stos` was fine-tuned on 2.77 million points of Reader
V3's reading of five boxes of PHerc. 0125's band, then scored on #2877's PHerc0841 benchmark at 9.366 µm. Its mean AUC
at the mesh point is 0.588, against stos's 0.550 and the registered line of 0.65: `STUDENT_BELOW`
([report](../reports/ink3d_v3_student.md), finding 143). On a held-out sixth box of PHerc. 0125 it agrees with its
teacher at AUC 0.837, so it learned the teacher's reading of that scroll, but it gains little on another. As
registered, nothing further on this route without a new decision. The loop was paused for 2 h 17 min. **On December
9 the owner closed the route.** The prize asks for legible text in at least five reserved regions, read from CT
crops alone, and the model here stopped below its own 0.65 kill line. No further 3D-ink compute; its re-downloadable
data was deleted with manifests.

**PHerc. 0191's band, fitted on the estimated axis, fits partly on the sheets, and the images wait for the owner
(December 8).** The second eligible scroll with no published axis, z 10250 to 11750 on `vc_gen_umbilicus`'s estimate,
whose repeats agree less well in this band than PHerc. 0257's did. The fit is `PARTLY_ON_SHEETS` by finding 112's table
(median excess 0.0694, 0.0006 short of the higher line, 0.9583 of windings positive)
([report](../reports/first_letters_0191_studio_band.md), finding 144). Nothing measures the axis. The 115 windings with
positive excess were read by Studio with no failure, in 11 h 9 min; the 42 read windings within 1,000 voxels of the
estimated axis are marked unreliable, and, as predicted, the raw windings there follow the sheets less well (median
excess 0.0449 against 0.0782, by area). At the middle slice the papyrus runs to the fit's last winding and beyond it at
some angles. Seven eligible bands now wait for the owner's reading, linked from one local page.

**A band fit does not reliably flag a wrong scroll axis (December 13).** PHerc. 0813's and 0826's bands were refitted
on `vc_gen_umbilicus`'s estimates, which miss their hand-placed axes by up to 1,400 voxels within the band. The
registered sign was the median excess of the windings within 500 voxels of the axis the fit used, at or below zero.
It flagged PHerc. 0826 by a hair (−0.003, 28 windings) and not PHerc. 0813 (0.0249, against 0.0245 on its published
axis): `CHECK_FLAGS_ONE`, against the predicted `CHECK_FLAGS_BOTH`
([report](../reports/first_letters_axis_check.md), finding 145). As registered, the check is not used. No fit-only
test stands before a read on an estimated axis, PHerc. 0268's included, and windings near such an axis stay marked
unreliable in advance. PHerc. 0826's fit was rerun once after systemd-oomd killed its first attempt before any step;
with the kill unnoticed, the loop was paused for 3 d 16 h.

**A band's winding count cannot be read off its surface prediction by counting sheets from the axis (December
19).** villa's fit writes windings out to index 130, and on four bands the papyrus ended 15 to 50 windings sooner.
Counted before any fit, the predicted-sheet runs along rays from the axis at the band's middle slice fall 19 to 33
windings short of the default fit's index of the outermost sheet on all seven eligible scrolls, and 25 short on
PHerc. 343 (`ESTIMATE_FAILS`, against the predicted `ESTIMATE_PARTLY`;
[report](../reports/first_letters_winding_count.md), finding 147). The gap grows outward: the fit's index advances
about 1.3 windings per predicted-sheet run. As registered, a new scroll keeps its first fit at the default. Post hoc,
the count scaled by the other scrolls' median ratio lands within 10 on 6 of 8. That is a test to register on the next
new scroll's default fit, at no extra cost, not a result.

**Kill criterion.** If three scrolls show nothing by the end of February 2027 with the positive control
reproduced, stop, publish the nulls and meshes, and reassess.

## Proposed timeline

- **November (to the 30th).** Finding 109 was reported on November 10. The kill test ran on November 10; the recipe's
  mesh step on the PHerc. 343 band ran on November 12. Both reproduced. File November with Villa #2258
  and whatever else has merged; expect \$0 to \$250.
- **December.** The PHerc. 0841 ink control ran on November 13 (blob-level signal). The first band on an eligible scroll, PHerc. 0211, was fitted on November 13 and its windings
  follow predicted sheets; read a subsample of it for ink as a detection test, then 0826 or 0125. Turn each obstacle
  into a Villa fix. Submit the workflow as run on this machine, with scripts, costs, fixes and meshes.
- **January and February.** Automate more bands and scrolls overnight. Apply the kill criterion at the end of
  February.
- **March to June.** Only if a band shows row-aligned signal: iterative labelling with strict separation, kept
  private, then a submission before June 25.

## Not recommended

- **The 64-pixel training loop as a prize path.** No lever has improved its reading under a control. It holds
  about 13 GB of the card during a cycle with the GPU mostly idle (4% and 13% busy in two samples on
  November 10). Confidence that it has produced nothing prize-relevant so far: high. That it will not:
  moderate.
- **New ink architectures or pretraining** on one GPU, and label sets that need annotator hours we do not have.
- **More evaluation tools.** ScrollGT, inkdelta and inkagree stay maintained as our own instruments; the
  current rules discourage submitting such tools.
- **The Title prize as a primary goal, and a solo Grand Prize.** A solo Grand Prize win is judged well under
  1%. The realistic route there is supplying components to a leading team.

## Decisions that remain the owner's

Accepting this strategy did not settle these:

1. Whether the training loop is paused or shrunk for campaign GPU runs. Answered on November 10: yes. The kill
   test stopped it for 22 minutes.
2. Where eligible-scroll outputs are kept, since this repository is public.
3. Whether and when to post the Villa seam PR (with or without the duplicate change), the splice issue and the
   seed-heading proposal.
4. How many hours a week are available for hand refinement in VC3D. The survey's failure was unrefined
   surfaces.

Not verified for this review: how PHerc. 306B was won, and the organizers' First Letters workflow post.

## Evidence that constrains these pilots

- The [seed-heading study](../reports/neural_tracer_steep_heading.md) already
  found 1.11× and 1.28× coverage for the proposed signed-axis rule on two
  Scroll-5 cubes. The stronger `sheet` arm is a different rule; its failed
  Scroll-3 prediction remains a failure. The existing 21-cube corpus has
  already informed development and cannot be recycled as unseen confirmation
  for a new tweak. Keep model-training exposure separate from researcher
  selection exposure.
- [Finding 101](../reports/neural_tracer_confidence_stops.md) (2026-11-01, registered) closes premature confidence
  stops as a coverage lever for villa's neural tracer. Perfect continuation from every confidence stop whose
  hand-traced fiber goes on would add at most a median 8.3% of held-out coverage. 65% of those stops are splits that
  another trace already continues, so continuity is a separate question. Two-thirds of the tracer's interior
  confidence stops lie off the reference, most of them already off it 20 voxels before they stop.
- [Finding 102](../reports/neural_tracer_continuity_ceiling.md) (2026-11-01, registered after finding 101 and
  because of it) keeps that line open as a continuity lever. The same perfect continuation, joining split traces
  where neither merges, would raise held-out ERLpen by up to a median 31%. But it reaches only 6.1% within 20 voxels
  of each stop, and a rule that continued every confidence stop would extend about two off-reference traces for each
  on-reference one. A development pilot needs the owner's GPU decision.
- [Finding 104](../reports/neural_tracer_refit_retry.md) (2026-11-03, registered) ran that pilot with the one
  continuation rule villa's tracer already has, its refit retry. It cut confidence stops by 21% and raised coverage on
  every held-out cube, but only 0.202 of the length it added lies on the reference, merges rose by 219 against the
  floor's 35, and the median held-out ERLpen gain is 0.003 against the 0.10 bar. It closes as a continuation rule; the
  confidence-stop line needs a rule that tests whether a continuation is on the fiber before keeping it. Presence,
  checked afterwards and not registered, is too weak a test: it separates the retry's on- from off-reference
  additions with a median AUC of 0.71, no better than on the stock trace.
- [Finding 105](../reports/neural_tracer_link_splice.md) (2026-11-05, registered) joins the tracer's own pieces
  instead of continuing them. villa's tracer keeps short overlaps "for joining" and records which fiber each piece's
  ends touch, but nothing joins them. Splicing each piece to the fiber whose end it overlaps raised held-out ERLpen on
  all ten cubes, by a median 30% at tolerance 4 and 6.3% at tolerance 2 (under the 0.10 bar there), with summed merges
  +1.2%. The polyline tool and its VC3D export are untested, and any villa proposal is the owner's decision.
- [Finding 106](../reports/afv_generator_block_seams.md) (2026-11-07, registered) measured villa's automated fiber
  generator (#1934, VC3D's **Generate automated fibers…**) across block borders. Where a block's border cuts a fiber,
  the block's spline bends, and both blocks' copies fail the stitcher's tests and are written. Trimming 16 voxels at
  each cut end raised held-out ERLpen on all eight Scroll-3 cubes, by a median 13% at tolerance 4 and 7.1% at
  tolerance 2, with summed merges at tolerance 2 −12.1%. More crossings at the block faces are lost (172 to 278 of
  1,304). A diagnosis after the verdict found that 176 of the 178 crossings the trim improves gain a join, and 63 of
  the 198 it worsens lose one. At 125 more of those, never chained, a trimmed copy stops 16 voxels sooner past the
  face. VC3D's default zone is one block, where the trim changes nothing, and any villa PR is the owner's decision.
- [Finding 107](../reports/afv_generator_default_zone.md) (2026-11-09, registered) ran finding 106's trim at villa's
  default block size: one 1024³ zone of the Scroll-3 scan in 8 blocks of 512, centred on a held-out cube. On main,
  0.120 of the zone's written length lies beside a same-family copy, and 0.052 with the trim. In the cube, ERLpen rose
  16.0% at tolerance 4 and 5.6% at tolerance 2, with merges at tolerance 2 92 → 82 and coverage −3.7% at tolerance 4.
  Decision `BITES_AT_DEFAULTS`: the villa PR's real-use example, whose posting is the owner's decision.
- [Finding 108](../reports/afv_generator_cross_block_duplicates.md) (2026-11-09, registered) found the rest of the seam
  defect. With the trim, copies of a fiber fitted by two neighbouring blocks still lay along each other, and the
  catalogue kept both: its own `compare()` calls them duplicates, but only the sub-voxel strict test could suppress
  them. Suppressing such a copy, only between sources of different blocks, scored on finding 106's held-out cubes from
  their cached fields (ERLpen at τ = 4 up on 8 of 8, median +5.7%; merges at τ = 2 386 → 384; median duplicated share
  0.104 → 0.032): `SUPPORTED`. With both changes, eight blocks reach 0.905 to 1.026 of one block's ERLpen at
  tolerance 4 (main: 0.703 to 0.923). The change adds 18 lines to villa's `catalog.py` and removes 2; any villa PR is
  the owner's decision.
- [Finding 109](../reports/afv_generator_seam_confirmation.md) (2026-11-10, registered) ran both seam changes on the
  ten hand-traced cubes of Scrolls 1 and 5 that ScrollGT does not ship, which no step of the generator work had used
  (ERLpen at τ = 4 above main's on 10 of 10, median +31.2%, and +23.0% on the four cubes at blocks of 256; above the
  trim's alone on 10 of 10; merges at τ = 2 325 → 297; median duplicated share 0.409 → 0.043): `CONFIRMED`. The six
  256³ cubes, cut in blocks of 128 that no villa user runs, carry the ten-cube median; the four at Scroll 3's block
  size are the comparable figure. Coverage at τ = 4 is below main's on all ten, by a median 2.3%, and more face
  crossings are lost than on main (125 against 84 of 910). No cube ran at villa's default block size of 512, and
  nothing here measures reading. Any villa PR is the owner's decision.
- [Finding 140](../reports/afv_generator_seam_repair.md) (2026-11-27, registered) measured the seam trim repaired as
  villa's review of #2711 asked. A cut end is dropped only against a neighbouring block's matching copy, and only if
  the two copies keep the catalogue's overlap. The measurement used findings 106's and 109's cached fields. On Scroll
  3, ERLpen at τ = 4 rose over main on 8 of 8 cubes, by a median +9.0% (the posted trim: +12.8%), with 178 face
  crossings lost against main's 172 (the posted trim: 278): `REPAIR_KEEPS_THE_GAIN`. Coverage was main's to within
  0.7% on all eighteen cubes. On Scrolls 1 and 5 the gain was 10 of 10, median +11.7%. The repair keeps a median 0.72
  and 0.57 of the trim's gain, and more same-family copies (written-twice share 0.176 on Scroll 3; P3's 0.15 failed).
  Addendum 1 (described) ran finding 107's 1024³ zone at the default block size. The cube's ERLpen at τ = 4 rose
  +10.2% (the trim: +16.0%), and the zone's written-twice share fell from 0.120 to 0.078 (the trim: 0.052). On a
  multi-block zone, VC3D's live previews wait until a block's neighbours are fitted. The repair went to #2711 on
  11-27. Addendum 2 (registered) ran main and the repair again with villa #2434 (joins at a shared end point) in both
  arms: `GAIN_HOLDS_AFTER_2434`. #2434 changed 4 of the eighteen cubes, none by more than 0.34%, and 16 of the 22
  figures #2711 quotes are the same (written-twice share 0.078 on the zone); the other six move by 1 to 4 in a count
  or by under 0.0004. Taking #2711's "figures predate #2434" caveat off is the owner's decision. Addendum 3
  (registered) ran the outcome-checked trim (the owner's local villa commit `c8c642293`), which keeps the head's trims
  only if every fiber main writes stays within 3 voxels of one written fiber: `CHECKED_KEEPS_THE_GAIN`. With it, no
  fiber main writes was uncovered on any cube or the zone, and ERLpen at τ = 4 rose over main on 8 of 8 Scroll-3 cubes,
  by a median +6.3% on Scroll 3 (the head: +9.0%), clearing the +6% line by 0.28 points, with 155 crossings lost against
  main's 172. #2711's head leaves 319 of main's fibers on Scroll 3 uncovered, on 8 of 8 cubes, so the review's cases
  occur on real data. On Scrolls 1 and 5 the checked median was +5.7% (9 of 10 up). `c8c642293` went to #2711 on
  11-29; villa's review then found a distinct trace counted as a trimmed one's cover. Addendum 4 (registered) ran the
  joins-only trim (`a18fa07c1`), which also refuses one written fiber covering two of main's unless each
  reaches 16 voxels past the other: `JOINS_PARTLY`. With it, no fiber main writes was lost or absorbed anywhere, and
  ERLpen at τ = 4 rose on 8 of 8 Scroll-3 cubes by a median +4.0% (checked: +6.3%), with the checked trim's 155
  crossings lost; on Scrolls 1 and 5, +2.2% (8 of 10 up). The checked trim absorbed 275 of main's fibers on Scroll 3;
  addendum 4 could not say whether those were second copies or distinct traces. With the owner's approval, `6be48f2ea`
  (`a18fa07c1` and a test) went to #2711 on 11-30 with these numbers. Addendum 5 (registered) measured how close
  distinct hand-traced fibers run: within 3 voxels, nearly parallel, for 16 voxels or more, along 0.22% of Scroll 3's
  annotated length (`ANNOTATED_FIBERS_NEVER_THAT_CLOSE`). By the annotation's standard the review's 2.83-voxel pair
  is one fiber written twice, and at 4 voxels the checked trim's folds covered no annotation its other fibers did not.
  Within 6 voxels 3.0% of the length runs alongside a distinct fiber, so a trim may fold one of main's fibers only into
  another lying within 3 voxels of it along its whole length. Addendum 6 (registered) ran that fold-copies trim
  (`a82e0db02`): `COPIES_KEEPS_THE_GAIN`. With it, no fiber main writes was lost or absorbed anywhere. ERLpen at τ = 4
  rose on 8 of 8 Scroll-3 cubes by a median +6.1% (joins only: +4.0%; checked: +6.3%), clearing the +6% line by 0.14
  points, with 155 crossings lost; on Scrolls 1 and 5, +5.7% (10 of 10 up). It folded 134 of main's fibers on Scroll 3
  as copies. villa's fifth review of #2711, posted before addendum 6 was registered, blocks on a different case: two
  traces 1.4 voxels apart with staggered ends, joined by the catalogue's own 1.5-voxel median distance once the trim
  drops the bent ends. `a82e0db02` does not change that case. Offering it, and answering the review, are the owner's
  decisions. Addendum 7 (registered) measured the catalogue's distance for the joins the trim takes part in:
  `TRIM_JOINS_TIGHT`, 784 of 790 on Scroll 3 at or under 1.0 voxel (median 0.33), and none of the eighteen cubes' at
  1.4 voxels or more. Addendum 8 (registered) measured a guard at that line (`cfd5ae0cf`), which restores a trimmed
  spline the catalogue joins more than 1.0 voxel apart and keeps the review's pair as two fibers in a test:
  `GUARD_KEEPS_THE_GAIN`. With it, no fiber main writes was lost or absorbed anywhere. ERLpen at τ = 4 rose on 8 of 8
  Scroll-3 cubes by a median +4.01% (joins only: +4.02%), with 155 crossings lost; it restored 12 trimmed splines on 5
  of the 8 cubes. `cfd5ae0cf` went to #2711 on 12-01. villa's sixth and seventh reviews then blocked on ScrollGT fibers
  777 and 261: two distinct traces that the trimmed catalogue joins 0.86 voxels apart at the median, crossing over the
  overlap. Addendum 9 (registered) chose the overlap statistic that tells such a pair from two blocks' copies of one
  fiber, on the trim's joins labelled by the hand traces: `GATE_SEPARATES`, by crossing (bound 0.7 voxels; the replay:
  1.03). Of Scroll 3's 566 labelled trim joins, 4 are `different`, and none of those crosses. The gate (`b8b66c13d`)
  also restores a trimmed spline joined over an overlap whose ends cross by more than the bound: `GATE_KEEPS_THE_GAIN`.
  ERLpen at τ = 4 rose on 8 of 8 Scroll-3 cubes by a median +4.01% (the guard: +4.01%), with 155 crossings lost, and
  the gate wrote the guard's row on 14 of the eighteen cubes. On these cubes it refuses copies and unlabelled joins
  only; the review's case is a test on the branch. `b8b66c13d` went to #2711 on 12-05, with a reply to both reviews.
  villa's eighth review moved the 777/261 seam to x 347, where the traces do not cross and lie 0.87 voxels apart.
  Addendum 10 (registered) lowered the distance line to 0.8 voxels (`a3ada154c`, local): `LINE_KEEPS_THE_GAIN`. ERLpen
  at τ = 4 rose on 8 of 8 Scroll-3 cubes by a median +4.01% (the gate: +4.01%), with 155 crossings lost, and the line
  wrote the gate's row on 10 of the eighteen cubes. Swept over every pair of distinct ScrollGT fibers within 1 voxel
  (8 pairs, 2,236 placements), the review's construction splices 777/261 at 4 placements at 1 voxel and at none at
  0.8; at 0.8 only five pairs in one Scroll-1 cube, most likely one fiber traced twice, still join. The owner decided
  this is the last revision: if villa's review blocks it, #2711 is closed.
- [Finding 103](../reports/seed_heading_confirmation.md) (2026-11-03, registered) traced the queued seed-heading fix
  on the ten fiber-skeletons cubes that ScrollGT does not ship. None skipped 20% of its dots (the most, 0.167), so
  the coverage gain went untested and still rests on finding 100's two Scroll-5 cubes. The fix cost at most 0.013
  precision and 2.7% of ERLpen on each cube at tolerance 2. At tolerance 4 one cube lost 6.2%. Seven of the ten
  have in-sample presence, where skips are rare; a test of the gain needs cubes that skip often.
- The [reference audit](../reports/fiber_reference_provenance_2026-10-23.md)
  distinguishes human control points from tracer-generated line points.
  Following a reference generated by the same tracer can favor that tracer;
  separately report click-based and line-based evaluations. The upstream
  [sheet-plane proposal #2265][sheet-plane] likewise reports a line-score gain
  without a resolved human-click gain. Do not duplicate its intervention.
- [ScrollGT's CPU reproduction](../reports/scrollgt_corpus_reproduction_2026-10-27.md)
  verifies the existing scorer on all 21 targets under a 7 GiB address-space
  cap. Extend it when a real user needs an additional contract or baseline;
  another audit of unchanged numbers is not the next scientific result.
- The clean distilled students' held-out Scroll-1 ROC AUC of approximately
  0.731–0.746 is close to the teacher's 0.753, not proof that they outperform it
  ([measurement](../reports/detector/registered_gt_heldout_validation.md)).
  **A constant predictor's ROC AUC is 0.500.** The legacy detector's measured
  0.518 is not an all-positive mathematical floor. Prior strategy text used
  the wrong label. Detection metrics do not establish legible letters, and
  historical registration uncertainty still limits interpretation.

## Where to reuse existing work

The [community catalogue][catalogue], read on November 10, lists ScrollFiesta, eligible-spiral-dataset,
spiral-winding-audit and first-letters-survey among others. For the campaign, reuse them before writing a
wrapper: the dataset assembler for `fit_spiral` inputs, the winding audit for control 3, the survey's patches as
a record of where automatic growth failed. States below were rechecked on November 10.

- Six of the eight issues checked as rank-3 candidates already have an open PR that references them:
  [#2371][downloader] (#2379), [#2294][render-memory] (#2446), #2320 ([#2321][import]), #2104 (#2389),
  #2080 (#2081) and the canvas shift in [#2370][canvas] (#2447). Do not duplicate them. #2478 and #2346 are
  questions about rendering, not reproduced defects.
- [#2370][canvas] is the defect our canvas-shift tool measures. Its reporter offered to add the drift term to
  Villa's `transfer`; the Villa fix is theirs.
- [#2265][sheet-plane] (open) tests a sheet-plane penalty in the fiber tracer. [#2248][fiber-qa] and
  [#2311][loader] were closed unmerged, and [#2205][plain-zarr] merged.

These are source observations, not endorsements of unmerged code. The owner had two Villa PRs open at this
review (#2463 and #2465); no further merged credit or maintainer adoption is assumed.

## Resource and release discipline

Use one RTX 4090 with 24 GB VRAM, 4 cores, 31 GB of RAM and the project's existing 500 GB storage budget.
Stream bounded crops, cap cache sizes and profile memory before a larger run. Run one heavy side job at a
time, each in its own systemd user unit, and stop or start the training loop only through `./stop.sh` and
`./start.sh`. The owner allowed the loop to be stopped for campaign GPU runs (November 10); restart it as soon as
the run ends.

A completed campaign step should leave a pinned input/model/code manifest, the commands, both successful and
failed cases, time and memory costs, and output that a Villa or VC3D user can consume. For an eligible volume
that record is written at once and published only under the confidentiality rule above. Ask whether a result
changes a real user's decision or removes an obstacle. Measured adoption and real pipeline improvement are the
route to stronger future prize submissions.

[prizes]: https://github.com/ScrollPrize/villa/blob/740f0103b9574e9e88bbb24a8438dbe1d5a1a0c0/scrollprize.org/docs/34_prizes.md
[winners]: https://github.com/ScrollPrize/villa/blob/740f0103b9574e9e88bbb24a8438dbe1d5a1a0c0/scrollprize.org/docs/15_winners.md
[problems]: https://github.com/ScrollPrize/villa/blob/740f0103b9574e9e88bbb24a8438dbe1d5a1a0c0/scrollprize.org/docs/37_2026_open_problems.md
[catalogue]: https://github.com/ScrollPrize/villa/blob/740f0103b9574e9e88bbb24a8438dbe1d5a1a0c0/scrollprize.org/docs/20_community_projects.md
[criteria]: https://github.com/ScrollPrize/villa/pull/2450
[recipe]: https://github.com/Nieuwlaar/pherc343-first-letters
[canvas]: https://github.com/ScrollPrize/villa/issues/2370
[downloader]: https://github.com/ScrollPrize/villa/issues/2371
[sheet-plane]: https://github.com/ScrollPrize/villa/pull/2265
[fiber-qa]: https://github.com/ScrollPrize/villa/pull/2248
[render-memory]: https://github.com/ScrollPrize/villa/issues/2294
[plain-zarr]: https://github.com/ScrollPrize/villa/pull/2205
[loader]: https://github.com/ScrollPrize/villa/pull/2311
[import]: https://github.com/ScrollPrize/villa/pull/2321
