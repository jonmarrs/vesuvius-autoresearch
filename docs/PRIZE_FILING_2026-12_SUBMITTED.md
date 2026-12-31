# December 2026 Progress Prize — filed entry

**Submitted by the owner; verified by the Google Forms response receipt.**
The emailed copy is dated **December 31, 2026 at 3:34:10 p.m. Pacific**
(**December 31 at 23:34:10 UTC**), before the December 31, 11:59 p.m. Pacific
deadline. This is the receipt's delivery time; the receipt supplies no separate
form-submission timestamp or response ID. The owner's email was recorded with
the response and the terms were agreed.

The entry is one bundle. It claims the one December villa merge, **#2880**, and
names three supporting items done here as such: the axis tolerance at PHerc. 211,
which volume and reader to read from, and ScrollGT's first outside submission.
The received URL and contribution answers are byte-identical to the prepared
text after CRLF-to-LF normalization, with paragraphs preserved. The contribution
answer is **1,107 words**.

**No changes from the draft.** The answer is the
[draft](PRIZE_FILING_2026-12_DRAFT.md)'s "What is your contribution?" section
with its required disclosure, as plain text.

**For the next filing: keep the prefilled link short.** With the contribution in
it the link was 7,376 characters. Google read it back correctly without a sign-in,
but on the owner's phone, signed out, it stopped at Google's sign-in page with an
HTTP 400 error. The entry was received minutes after the owner was given a
300-character link with every answer but the contribution, and that text to paste.

The [redacted record](../reports/evidence/december_prize_submission_2026-12-31.json)
keeps the receipt times, the public submitted fields, the filing-day checks,
those not run among them, and the hashes of the submitted text and the draft it
came from. The email address, full name, Discord name and the receipt itself
stay in the owner's inbox.

No villa PR of ours was open at filing.

## URL field as received

```text
https://github.com/ScrollPrize/villa/pull/2880
```

## Contribution as received

```text
(1) Which scroll data.
- PHerc. 211, whose First Letters prize has been awarded, at the place it was won: villa's published lasagna prediction set, surface prediction and scroll axis for it, and the winner's published surface (CC BY-NC 4.0) as the reference.
- villa's lasagna config init_snap.json, before and after #2880.
- Scrolls 1, 3 and 5, through ScrollGT's 21 fiber cubes, for the outside submission in (2).
- For finding 141: our band fit of PHerc. 211's public CT, surface prediction, lasagna and spiral tracks, read by Studio, the ink reader that won there.
- For findings 158, 161 and 162: villa's old and new reconstructions of PHerc. 0009B, 0343P and 1447, with villa's published surfaces, ink maps and hand-refined ink labels.

All of it on one RTX 4090, on a 4-core, 31 GB host.

(2) How it increases the probability of reading.
- Merged into villa this month: villa #2880 (https://github.com/ScrollPrize/villa/pull/2880), merged on 2026-12-16. init_snap.json is one of the lasagna configs that fit.py runs and VC3D's Lasagna panel offers. For 215 days it stopped at load. On real data at PHerc. 211, before #2880 it stops in 2 s; after it, it runs its first two stages on villa's published data, and, given a pred_dt channel built with villa's builder from villa's published surface prediction, all three, writing a surface in 209 s. From the five seeds tried with that channel, the surfaces are a median 19 to 68 voxels from the winner's, so the fix lets the config run; it does not show a good surface.
- Supporting, done here: at the place PHerc. 211's prize was won, a band fit on the published axis moved 15 sheets still reads the winner's map, at r 0.8161 along the crush and r 0.8362 across it, against r 0.8247 with the published axis (finding 141). It covers less of the text: 0.7552 and 0.6496 of the mask cells, against 0.8309. So a band of a scroll with no published axis can be fitted on villa's estimated axis where that estimate is within about 15 sheets, the one offset tested, with the windings near the axis marked unreliable in advance.
- Supporting, done here: which volume and which reader to read from. On 2026-12-23 villa published new reconstructions of 19 scrolls and pieces. villa's reader ink_9um, never trained on PHerc. 0009B or 0343P, agrees better with villa's ink map of a separate, finer scan when it reads their 26 published surfaces from the new volumes: mean r 0.1898 against 0.1307, a gain of 0.0591 (95% interval 0.0524 to 0.0656), on 25 of 26 surfaces (finding 158). Sharpening the old volume recovers 0.084 of that gain. Both scores are low: in a crop of the surface with the median gain of each piece, neither map shows a readable letter. Reader V3, trained on parts of both pieces, gains 0.0043, which is not clear of zero. On PHerc. 1447, against hand-refined labels, the community's Reader V5 beats Studio, the reader that won PHerc. 211's prize, by 0.0308 of ROC AUC on the new volume (0.0160 to 0.0473; finding 162). Training Reader V5 further on the new volumes lowered it there by 0.0347 (finding 161). So: read from the new volumes, with Reader V5 as released. Others asked about the volumes too: keethesh found a gain on PHerc. 1447, LynnHenry no clear difference on PHerc. 0172.
- Supporting, used by others: ScrollGT, our benchmark, received its first leaderboard submission from outside this project on 2026-12-17, on its 21 fiber cubes: Loomline, a fiber tracer whose author says an AI agent prepared it (issue #19 (https://github.com/jonmarrs/scrollgt/issues/19)). Its unmodified code gave the submitted scores here on all 21 cubes, and its rows are now published beside villa's neural tracer and ours. Against connected components, its merge-penalized expected run length is higher on 21 of 21 cubes and its raw one is lower on 21 of 21, so it does not clear the benchmark's bar, which is both.

(3) What it enables that was not possible before.
- Running villa's init_snap.json from VC3D's Lasagna panel or fit.py: before #2880 it never got past load. On villa's published data it now runs two of its three stages; given a pred_dt channel, it writes a surface.
- Fitting a band of a scroll with no published axis on villa's estimated axis, within the limits in (2).
- Choosing the reconstruction and the ink reader for a new read from measurements, on the pieces named in (2).

(4) Evidence.
- villa #2880: villa's review reproduced the error on main and recommended merging on 2026-12-13 Pacific. In our run before the fix, the log ends in stages_json: cylinder_seed missing required stage role(s): ['cyl_init'], with no stage completed. Our runs before and after it on real data, each with its protocol written before it ran: repro/villa_2880_init_snap/ and the records in reports/evidence/ (villa_2880_init_snap_real_data_2026-12-18.json, villa_2880_init_snap_pred_dt_2026-12-18.json, villa_2880_init_snap_pred_dt_seeds_2026-12-19.json, villa_published_lasagna_channels_2026-12-18.json, villa_init_snap_window_2026-12-18.json).
- Finding 141, registered before either fit ran: reports/first_letters_0211_axis_tolerance.md and its record.
- Findings 158, 161 and 162, each registered before its maps were scored: reports/new_reconstruction_ink.md, reports/tuned_reader_v5.md, reports/studio_vs_reader_v5.md and their records.
- The ScrollGT submission: reports/evidence/scrollgt_issue19_loomline_2026-12-24.json, and ScrollGT's baselines/BASELINES.md, which also says what was not checked.
- Every figure is bound by a test to the record that produced it: https://github.com/jonmarrs/vesuvius-autoresearch

Required disclosure.

- Predictions that failed this month, as each protocol or report records them:
  - #2880 with a pred_dt channel (protocol 2): a median within the opt stage's 13.28 voxels of the winner's surface, predicted at about 50%, not held (67.56). Its other prediction, that a surface is written (about 65%), held;
  - the same run with a defect in villa's pred_dt builder fixed (protocol 3; reported as villa #3069): a surface nearer the winner's than 67.56 voxels, predicted at about 75%, and a median within 13.28, about 50%, neither held (106.92);
  - finding 141: arm long AXIS_READS_PARTLY predicted, AXIS_READS_ALIKE found;
  - finding 158: no real difference between the volumes predicted at 50%, a gain at 20%; a gain found;
  - finding 161: a tuned Reader V5 that beats the released one predicted at 40%, one that loses to it at 13%; it lost.
- A correction: finding 158 was first published with its answer key 7 pixels out of place (villa issue #2243, reported by evilaliv3). The figures in (2) are the corrected ones; the first gain was 0.0538.
- Licences: the winner's surface, Studio's weights and outputs, and Reader V5's weights are CC BY-NC 4.0 (non-commercial), and we use them under that licence.
- ScrollGT, inkdelta and inkagree are evaluation tools and are not claimed here. ScrollGT is named in (2) only for its use by others.
```
