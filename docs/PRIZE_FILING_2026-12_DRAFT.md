# December 2026 Progress Prize — DRAFT (started 2026-12-07; not submitted)

**The December round opened 2026-12-03 17:56 UTC (2026-12-03 Pacific)** with villa
[#2858](https://github.com/ScrollPrize/villa/pull/2858) (merge `6d96303ad`):
* **deadline 11:59pm Pacific, December 31st, 2026**;
* form `https://docs.google.com/forms/d/e/1FAIpQLSf79zOCx905RYLP0LnlKZpOrlQfCu1oI7hApFwiQAPDJSwiew/viewform`.

`scripts/check_prize_form_rollover.py` passed on 2026-12-07 at 15:16 UTC: the form is titled “December 2026 Progress
Prizes”, answers HTTP 200 and accepts responses
([record](../reports/evidence/december_form_rollover_2026-12-07.json)). Read the same day, it asks what November's
did: full name, team description, an optional Discord display name, the URL list (required), "What is your
contribution?" with the same four parts (required), and the terms. These personal fields and consent are the owner's.

**For pasting, open this file. Never copy from terminal output.**

## The criteria have not changed since November

The rollover changed two lines of `scrollprize.org/docs/34_prizes.md`: the deadline and the form. The rest of the
Progress section is the text November's round opened with (villa `9c343a164`), so villa #2450's sentences still
apply:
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
  * **How often:** the config went without an init mode for 215 days, from villa #900 (merged 2026-05-15), which made
    `cylinder_seed` the default and added the check that raises the error, to #2880
    ([record](../reports/evidence/villa_init_snap_window_2026-12-18.json)). VC3D's panel lists every `.json` in the
    chosen config's folder by name (35 in `lasagna/configs`) and preselects none. No villa issue or PR quotes the
    error except #2880 and #2673, which fixed another config, so how many runs it stopped is not known.

villa's PR time limits closed two of ours unmerged:
* villa #2465 (the instance-label dtype note) on 2026-12-05, after 14 days without activity;
* villa #2501 (ink detection: refuse a coarse pyramid level whose depth contradicts its declared Z scale, fixes villa
  #2107) on 2026-12-09, once it was 28 days old. villa's review had recommended merging it on 2026-11-21 Pacific, and
  a community member's test against the real bucket on 2026-12-06 found no false positives. Neither counts for this
  round unless it is reopened and merged.

## Open, recommended for merging by villa's review

villa's PR time limits close a PR after 14 days without activity or once it is 28 days old, at a daily run scheduled
for 00:00 UTC. No nudges: each goes above only once it merges, with its date.

* [villa #2711](https://github.com/ScrollPrize/villa/pull/2711), recommended 2026-12-06 Pacific at head `a3ada154c`:
  the fiber generator's seam trim, so VC3D's **Generate automated fibers** joins copies of one fiber that a block
  border cut.
  * **Its case in practice:** multi-block zones in VC3D. The review ran main and the PR on the same Scroll 3 crop with
    the pinned model: near-duplicate length fell from 9.5% to 6.4%, and two pairs of overlapping predictions each
    became one path along one hand trace. Those figures are the review's.
  * **Ours** ([finding 140](../reports/afv_generator_seam_repair.md), addendum 10,
    [record](../reports/afv_generator_join_line.json), `LINE_KEEPS_THE_GAIN`): on the default zone the written-twice
    share falls from 0.1202 to 0.1067; on the eight Scroll 3 cubes, penalised ERL against the hand traces at τ = 4
    rises on 8 of 8 (median +4.01%). The cost is 1.61 times main's run time on the zone, and the zone's fitted splines
    are held in memory.
  * Without further activity it closes at the first daily run after 2026-12-20 20:26 UTC (14 days idle), and in any
    case after 2026-12-23 17:36 UTC (28 days), unless it merges.

## Done here since the November filing, not in villa

* **A scroll axis 15 sheets off still reads PHerc. 211's text** (finding 141, 2026-11-30, after November's filing on
  2026-11-29; [report](../reports/first_letters_0211_axis_tolerance.md),
  [record](../reports/first_letters_0211_axis_tolerance.json)). At the place PHerc. 211's First Letters prize was
  won, the band fit with the published axis moved 15 sheets reads the winner's map at r 0.8161 on 0.7552 of the mask
  cells along the crush and r 0.8362 on 0.6496 across it, against r 0.8247 on 0.8309 with the published axis
  (`TOLERATES_15_SHEETS_PARTLY`). It is what lets a band of a scroll with no published axis be fitted on villa's
  estimated axis, with the windings near it marked unreliable in advance.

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

Not drafted yet. Write it once the month's merges are known, from the sections above, with each item's measured
before → after on real data and how often the problem occurs.

## Filing-day checklist

1. Re-read the **whole** Progress section at current upstream: deadline, form and criteria.
2. Run the rollover check. Exit 1 means stop. If January's rollover has merged, file at the December form above.

   ```sh
   python3 scripts/check_prize_form_rollover.py \
     --form https://docs.google.com/forms/d/e/1FAIpQLSf79zOCx905RYLP0LnlKZpOrlQfCu1oI7hApFwiQAPDJSwiew/viewform \
     --expected-title 'December 2026 Progress Prizes'
   ```
3. List every villa PR of ours merged in December in the URL field and in "Merged in December", each with its
   "(merged YYYY-MM-DD Pacific)" date, then run
   `scripts/check_filing_upstream_claims.py --month 2026-12 --filing docs/PRIZE_FILING_2026-12_DRAFT.md`; it must pass.
4. For each item, state the measured before → after on real data and how often the problem occurs.

## URL field

```text
https://github.com/ScrollPrize/villa/pull/2880
```
