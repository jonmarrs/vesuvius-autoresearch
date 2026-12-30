# The ranking does not find PHerc. 211's known letters in Reader V5's maps better than luck, though the letters are there to see (2026-12-29)

Finding 164, the positive control of finding 163. Registration: `docs/preregistration/2026-12-29_known_text_v5.md`, commit `7e2e5a9c`, amended in commit `a3f0f33b`; both were pushed before any layer of PHerc. 211 was read by Reader V5. Record: `reports/known_text_v5.json`.

**Verdict: `RANKING_FINDS_IT_WITHIN_THE_CONTROL`** (I had given it 25%). The best window holding the letters ranks 6th of 452, but it scores 14.266 and the best window of the reversed read 14.852.

**The added test against luck fails: p = 0.122, and 0.05 was needed** (I had given 65% to passing). The six windows of the two windings that hold 98% of the letters rank 29, 37, 102, 109, 122 and 444, a mean of 140.5. Of 43,775 pairs of like windings elsewhere in the band, 12.2% rank as high or higher.

So, as registered:

- **The order of the look-first pages has no support on Reader V5's maps.** The owner is told to go by the pages of every winding, and not by the first ten.
- **A low count above the control is no evidence against text.** This band has known letters, and none of its 452 windows scores above every reversed one.
- **Finding 163's line of five windows is one that known text does not reach here.**

## Why the 6th place is not a find

- The window that ranks 6th is on w032, which holds 0.5% of the letters' cells. If the windows were ranked at random, the best of the 11 that hold any would come 6th or better in 14% of draws.
- The windows with most of the letters rank far lower. One of w033's fell from a score of 13.039 in Studio's maps to 4.410 here.
- In Studio's maps of the old volume the same six windows rank 2nd to 40th of 467, with p = 0.0004 (finding 138's scores). Reader and volume changed together, so the difference cannot be put down to either.

## The letters are in Reader V5's maps

I looked at the maps of w032, w033 and w035 in both layer orders, beside Studio's. PHerc. 211's prize has been awarded, so its maps may be viewed. **This look was not blind: I knew which windings hold the letters.**

- On w033 and w035 Reader V5 shows level rows of strokes of letter size, three to a winding, some of them whole letters. They lie in the same rows and places as in Studio's maps.
- In the reversed order the strokes fall elsewhere and make no such rows.
- w032 shows one row in the same place in both readers.

**In numbers, looked for only after the ranking had failed** (`reports/known_text_v5_agreement.json`): Reader V5's map agrees with Studio's at r 0.820 on w033 and 0.813 on w035, against a median of 0.732 over the 80 windings. They come 3rd and 6th. Two windings drawn at random would both come that high in 0.5% of draws, but I tried four such numbers, and the other three do not pick these windings out. It is a lead that needs a test on another scroll with known letters, and not a result.

So on this band the reader does its part, and the network that ranks the windows does not pick its maps out. The network was made for another reader's maps, and that may be why, but it was not tested.

## What this says about finding 163

- **Its counts (0, 1, 0 and 0 windows above the control) say nothing about whether the four scrolls have text.**
- **Nor do its shares of ink.** This band marks 5.3% as ink in the reading order and 5.2% reversed. PHerc. 0257's 3.2% against 1.6% is therefore no sign of letters by any test made here.
- **The look is worth making, by winding.** What showed on PHerc. 211 was level rows of strokes of one size, and not single letters.

## Predictions

| prediction | given | came true |
|---|---|---|
| the place ranks in the first ten | 50% | yes |
| it ranks within the verdict's line | 70% | yes |
| `RANKING_FINDS_IT_ABOVE_THE_CONTROL` | 45% | no |
| `RANKING_FINDS_IT_WITHIN_THE_CONTROL` | 25% | yes |
| `RANKING_MISSES_THE_TEXT` | 30% | no |
| the band stands above the control (five windows or more) | 40% | no |
| p at most 0.05 | 65% | no |

## A departure from the registration

It says the windows are the same as finding 138's 467. **452 were ranked.** The other 15, on six windings from w098 to w109, have less than 30% of their area inside the new volume, and the ranking skips such windows. None of them holds any of the letters, and all 11 windows that do were ranked. Adding windows cannot improve the 6th place. With the 15 put back at finding 138's scores or at the bottom of the ranking, p is 0.11, so the test fails either way.

## Limits

- **One place on one scroll.** p = 0.122 does not show that the ranking is useless. It shows no support for it, and the test can miss a weak effect.
- **An easy case for the eye.** These letters were first found by a reader on this scroll's old volume. Fainter text might not show as rows.
- The glyph network's training data are not public, and its negatives may include windows of PHerc. 211.
- Reader V5's weights and the glyph network's are CC BY-NC 4.0, and the maps stay on this machine.
