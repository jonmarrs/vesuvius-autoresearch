At PHerc. 0358's letters, Reader V3 on our own band render agrees with the winners' map at r 0.72 against Studio's 0.55, but on the look page the place still does not stand out in two of three windows (2026-12-21)

Finding 150 asks whether the gap between our pages and the winners' letters at PHerc. 0358's place is the reader.
Finding 149 found that Studio's map of our band read agrees with the winners' map there (r 0.5478). After its record,
it also found that on the look page's own pixels the place looks like the texture around it. The winners' reader is
Reader V3 (MIT), and their map of the place shows letters. So Reader V3 was run on our renders of the nine windings
that carry the place, and compared in Studio's place.

Registered before any Reader V3 map of PHerc. 0358 existed: `docs/preregistration/2026-12-21_first_letters_0358_v3_vs_winners.md`
(commit `4ce55b07`, 2026-12-20 23:28 PST, two minutes before the run started; the file name carries the 21st). Record:
`reports/first_letters_0358_v3_vs_winners.json`. Scripts:
`repro/first_letters/pherc0358_winner/run_v3_vs_winners.sh`, `run_reader_v3_band.sh` and `v3_vs_winners.py` (as
registered), and `posthoc_v3_top.py` (after the record).

**The run:** once, 1 h 1 min in all. Reader V3 took 53 min on the GPU beside the loop: 18 runs, 121 to 266 s each,
3.65 GB peak RSS.

**Licences and what stays here:**
- **Reader V3's maps:** MIT.
- **Studio's:** CC BY-NC 4.0.
- **The winners':** MIT.
- **On this machine:** all the maps and images. This report carries numbers.

**Verdicts: `V3_CLOSER` and `V3_PLACE_DOES_NOT_STAND_OUT`.**
- **Question 1:** I predicted `V3_CLOSER` (about 55%), and it held.
- **Question 2:** I gave `V3_PLACE_STANDS_OUT` about 45%. It did not stand out.
- **Checks:** every one passed.
  - finding 148's reproduction check and X5c's chart check;
  - the same 135,041 cells as finding 149;
  - Studio's r recomputed on them, 0.5478 as finding 149 recorded;
  - all 36 maps at the render's size.

## The reading order

The order came from our own maps only. Over 5.07 million lattice cells of the nine windings outside the zone's box
widened by 64 voxels, it compared each V3 order's map with Studio's. The reversed layer order agrees with Studio at r
0.5361 and the forward order at 0.068, so the order is `reverse`. That is the convention of findings 120 and 121, as I
predicted (about 85%).

## Question 1: Reader V3 against the winners' map, beside Studio

| | value |
|---|---|
| **r, V3's carried map against the winners' map** | **0.7159** |
| Studio on the same cells | 0.5478 |
| difference | +0.1681 (line: +0.10) |
| control: V3 slid 64 voxels, largest absolute of four | 0.1124 (right; down 0.0843, up 0.0148, left 0.0654) |
| control: the winners' reversed-depth map | −0.007 |
| control: our other layer order | −0.0267 |

### Described, not deciding

| | V3 | Studio |
|---|---|---|
| overlap (finding 120's Dice) | 0.5833 | 0.4859 |
| sign boxes, row 2 (the line they read), 19,540 cells | 0.849 | 0.7054 |
| sign boxes, row 3, 12,705 cells | 0.682 | 0.6487 |
| sign boxes, row 4, 8,923 cells | 0.7371 | 0.6008 |
| all sign boxes, 41,168 cells | 0.7836 | 0.669 |
| outside the sign boxes, 93,873 cells | 0.524 | 0.4294 |
| w053, 59,429 cells | 0.7509 | 0.5459 |
| w054, 40,363 cells | 0.7608 | 0.6078 |
| w055, 19,455 cells | 0.621 | 0.4848 |
| w052, 9,353 cells | 0.4484 | 0.4678 |
| w056, 4,901 cells | 0.0507 | 0.0554 |

**Other numbers:**
- **V3's overlap slid:** at most 0.3156.
- **V3 with the background left in:** r 0.6271.
- **Each depth alone:** −1 gives 0.7105 and 0 gives 0.7118.
- **V3 against Studio** on the cells, both without background: 0.5711.

## Question 2: does the place stand out on the page?

The measure is the place's share of the window's brightest 5% of surface pixels, over its share of the surface. The
windows are finding 149's three, the look-first windows that hold the place and rank in the first 5% of 886.

| rank | winding, x0 | place's share of the surface | V3: share of the brightest 5% | V3 ratio | Studio ratio |
|---|---|---|---|---|---|
| 19 | w053, 1300 | 0.0276 | 0.0282 | 1.023 | 1.129 |
| 29 | w053, 0 | 0.0587 | 0.0493 | 0.84 | 0.853 |
| 32 | w054, 1300 | 0.0761 | 0.17 | 2.235 | 2.497 |

V3 reaches 2.0 in one window of three, as Studio does, so the verdict is `V3_PLACE_DOES_NOT_STAND_OUT`. Studio's
recomputed ratios are within 0.01 of finding 149's post hoc values. The registered place pixels are all carried cells
of the window's winding, while finding 149's also required the winners' map to be valid there (place share 0.0276
against 0.0275).

**The glyph order, described.** Among the 64 windows of the nine windings, by the glyph CNN's score:
- **V3:** the best place window ranks 7th.
- **Studio:** it ranks 5th.

The 306B team's network does not rank V3's place windows higher.

**The orientation of V3's pages, checked after the record.** Only V3's crops pass through the script's turns, so the
saved images were compared with Studio's look-page images (Pearson r over the surface, background removed at sigma 64
px). As made: 0.452, 0.490 and 0.488 for ranks 19, 29 and 32. Mirrored left to right, upside down or both: between
−0.122 and 0.023. The crops are the right way round.

**Two registered checks are recorded but not enforced by the script; both held on this run.**
- **The same cells as Studio:** `same_cells_as_studio` is written to the record, but the verdict does not read it. It
  is true here.
- **The order step:** with fewer than 1,000 cells it writes a null order, and the later steps would then read the
  forward maps instead of stopping. Here 5.07 million cells qualified and the order is `reverse`.

The script is pinned by the registration, so it is left as run. Any reuse should add both guards first.

## Predictions

1. **`V3_CLOSER` (about 55%): held.** +0.1681, with every control under 0.12.
2. **`V3_PLACE_STANDS_OUT` (about 45%): did not happen.** One window of three, as with Studio.
3. **The reading order is `reverse` (about 85%): held.** 0.5361 against 0.068.
4. **V3's r on the sign boxes exceeds Studio's 0.669 (about 60%): held.** 0.7836.

## The images, looked at after the record as registered

V3's map of the three windows, beside Studio's look-page image of each. Then w054's read line at full resolution, beside
the winners' map painted on the same pixels.

- **The ground.** V3's maps are a dim, soft ground with a few bright features. Studio's are bright blobs across every
  window.
- **w054's window (rank 32).** The read line carries the window's sharpest bright features: a horizontal stroke with a
  descender, and a crescent. The winners' map has strokes in both places, and Studio has blobs there. The crescent
  has the form of a lunate letter, but I cannot name either form as a letter with confidence.
- **w053's windows (ranks 19 and 29).** V3's sharpest feature is a wavy stroke just above the place's carried cells,
  at the same reading columns in both windows. The place itself shows only soft blobs. These are the two windows the
  look-first order ranked higher.

## Post hoc, not registered: smaller brightest shares

Thin strokes are far fewer pixels than 5% of a window, so the ratio was repeated at the brightest 1% and 0.5%
(`posthoc_v3_top.py`, same windows, pixels and surface). It changes no verdict.

| rank | winding | V3 at 5% / 1% / 0.5% | Studio at 5% / 1% / 0.5% |
|---|---|---|---|
| 19 | w053 | 1.023 / 0.475 / 0.011 | 1.129 / 0.625 / 0.503 |
| 29 | w053 | 0.84 / 0.24 / 0.169 | 0.853 / 0.41 / 0.309 |
| 32 | w054 | 2.235 / 5.355 / 7.959 | 2.497 / 3.66 / 3.982 |

In w054's window, V3's very brightest pixels gather on the place: at 0.5% the place holds them 8 times as often as its
area predicts. In w053's two windows they lie elsewhere, and the place holds fewer than its area predicts.

## What this means

**On our own geometry and render, changing the reader closes part of the gap at this place.** With Reader V3 in
Studio's place, our band read agrees with the winners' map at 0.72, against 0.55: 0.85 on the line they read, and 0.78
on all their sign boxes. Every window and cell is unchanged from finding 149, so the rise is the reader's. How much of
what remains is our surface or render is not measured. That needs a ceiling: Reader V3 on the winners' own surface,
through our renderer. V3 is also favoured here, because it made the map it is compared with.

*Corrected after the merge of #1154:* this paragraph said that most of what separated Studio's map from theirs was the
reader, not where our surface lies. The run does not show that. The rise is 0.17 of the 0.45 between Studio's r and full
agreement, and full agreement may not be reachable from our surface. No verdict changes.

**On the page, the place is still not plain.** In w054's window V3 draws letter-like strokes on the read line, and
they are the window's sharpest features. In w053's two windows, which the look-first order put in front of w054's,
the place shows only soft blobs. Neither reader makes the place stand out in two of three windows. The glyph CNN
ranks V3's place windows no higher than Studio's.

What it does not show:
- that a person would read a letter on a V3 page;
- that V3 would draw letters on the six eligible bands;
- anything about other places: this is one place on one scroll, compared against a map made by the same reader.
- how the rest of the gap divides between our surface, our render and the map's own noise.

## Next

The registered consequence of `V3_CLOSER` without the place standing out applies:
- **No band is re-read with Reader V3 on this result.** V3 draws the winners' ink better, but on the page the hit is
  still hidden in the windows the look-first order ranked first.
- **The look is the weak step.** The look itself, not the reader alone, is what stands between these maps and a
  found letter.

w054's window is a post hoc observation. Using it, for example by testing V3 pages on PHerc. 211's place as well,
would need its own registration.
