# November 2026 Progress Prize — filed entry

**Submitted by the owner; verified by the Google Forms response receipt.**
The emailed copy is dated **November 29, 2026 at 7:39:52 a.m. Pacific**
(**November 29 at 15:39:52 UTC**), before the November 30, 11:59 p.m. Pacific
deadline. This is the receipt's delivery time; the receipt supplies no separate
form-submission timestamp or response ID. The owner's email was recorded with
the response and the terms were agreed.

The entry is one bundle: the two November villa merges, **#2258 and #2463**, and
the First Letters route on one RTX 4090, checked at PHerc. 211 and PHerc. 343.
The received URL and contribution answers are byte-identical to the prepared
text after CRLF-to-LF normalization, with paragraphs preserved. The contribution
answer is **723 words**. The Discord field, prepared blank, was filled in by the
owner at submission.

**Two changes from the draft.** The answer is the
[draft](PRIZE_FILING_2026-11_DRAFT.md)'s "What is your contribution?" section
with its required disclosure, as plain text, with two lines written for the owner
changed:

* the "Left out on purpose" paragraph is removed: it names an eligible scroll's
  windings and the owner's decision;
* "CC BY-NC 4.0, used with the owner's approval" became "CC BY-NC 4.0
  (non-commercial), and we use them under that licence": in the draft the owner
  is this repository's owner, and in the form it would read as the licensor's
  approval.

The [redacted record](../reports/evidence/november_prize_submission_2026-11-29.json)
keeps the receipt times, the public submitted fields, the filing-day checks and
the hashes of the submitted text and the draft it came from. The email address,
full name, Discord name and the receipt itself stay in the owner's inbox.

Villa #2465, #2501 and #2711 were open at filing and are not claimed. If one
merges before the deadline, a second response can add it, as October's did.

## URL field as received

```text
https://github.com/ScrollPrize/villa/pull/2258
https://github.com/ScrollPrize/villa/pull/2463
```

## Contribution as received

```text
(1) Which scroll data.
- PHerc. 211, at the place where its First Letters prize was won (announced 2026-11-15): the winner's published surface, probability map and CT image (CC BY-NC 4.0), and our own band fit of the public CT, surface prediction, lasagna and spiral tracks around it.
- PHerc. 343: the First Letters recipe's published surface and windings, and our own fit of its band.
- PHerc. 0841: the recipe team's three labelled surfaces.
- villa: the lasagna FlowSnap presets and the fiber volume's seed planes.

All of it on one RTX 4090, on a 4-core, 31 GB host.

(2) How it increases the probability of reading.
- Merged into villa this month:
  - villa #2463, merged on 2026-11-24. Both lasagna FlowSnap presets failed before optimizing with an unknown loss-term error (villa #2458). They are used by fit.py and offered in VC3D's config picker, and now load.
  - villa #2258, merged on 2026-11-01, keeps fractional seed planes on the fiber volume's global grid. Its effect is small (seed counts change by at most 0.34%), so it is supporting work.
- The First Letters route, end to end on one consumer GPU, checked at two places with known text. Our unrefined spiral fit, read by the winning reader (Studio), draws the winner's letters at PHerc. 211: r = 0.82 against the winner's map, reversed planes −0.05. At PHerc. 343 our fit's windings give r = 0.90 and draw the same letters. With the recipe's released readers the same place gives r = 0.53 and no readable letter, so the reader was the missing piece, not the geometry.
- Choices for reading a band, each tested at the known place:
  - a fit declared to turn the wrong way reads the text as well as the published direction (r 0.841 against 0.8247), so a scroll whose winding direction is not published can still be read band by band;
  - Studio reads best at the depth the band reads use, with no shift;
  - subdividing and re-snapping the windings puts more of them on the sheet but reads no better;
  - the PHerc. 306B team's glyph network ranks a window on the known text 2nd of 467 in a whole band read, so it can order where to look first. It does not separate text from texture.
- Submission images: our wrapper around the recipe's make_submission_image.py adds a reversed-plane control and a flattening check. A defect in that script's reading orientation is reported upstream: on 36 of the 57 catalogued volumes with both flags set, it would turn the image by 180 degrees.

(3) What it enables that was not possible before.
- Reading a whole band of a scroll with the winning reader on one RTX 4090, with every step's cost published: at PHerc. 211, a 1,500-slice band fitted in 3 h 32 min and 80 windings read.
- Reading a band of a scroll whose winding direction is not published.
- A short list of where to look first in a band read.

(4) Evidence.
- Registered studies were pre-registered before their data; checks added after a result are labelled as such. Reports, records and scripts: https://github.com/jonmarrs/vesuvius-autoresearch (reports/first_letters_0211_*.md, reports/first_letters_343_*.md, reports/first_letters_0841_surface_control.md, reports/studio_published_tiling.md, repro/first_letters/).
- Every figure in those reports is bound by a test to the record that produced it.
- villa #2463's case: the review reproduced the error on main and loaded both presets at the PR's head.

Required disclosure.

- Predictions that failed this month, as each report states:
  - the reader control: READER_PARTLY predicted, READER_AGREES found;
  - Reader V3: V3_CLOSER predicted, V3_NO_CLOSER found, short of its margin;
  - Studio's published tiling: adoption predicted, the winner's tiling kept;
  - the wrong-direction fit: a partial read predicted, an equal one found;
  - the glyph network: a high rank on w035 predicted, 2nd found, on w033.
- Our own addition raised a rank: the glyph network's best window on the text is one our version adds at each winding's end. On the team's own window grid the text ranks 9th of 400.
- Licences: Studio's weights and outputs and the glyph network's weights are CC BY-NC 4.0 (non-commercial), and we use them under that licence. Studio's training includes a fragment, PHerc0343P, that may come from the same roll as PHerc. 343.
- ScrollGT, inkdelta and inkagree are evaluation tools and are not claimed here.
```
