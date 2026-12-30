# Reader V5 on villa's new volumes: four scrolls read, and the ranking cannot say which show text (2026-12-29)

Finding 163. Registration: `docs/preregistration/2026-12-28_band_reads_v5.md`, commit `33a94480`, pushed before any layer of these scrolls was read by Reader V5. Record: `reports/band_reads_v5.json`. The scrolls are eligible for prizes, so the maps and pages stay on this machine, this report carries numbers only, and I have not opened a page.

**There is no automatic verdict: the owner's eye decides.** The owner has not looked yet, so whether any letters show is open.

**No scroll stands above the control, and that says nothing about text.** The same ranking was then tried on PHerc. 211, whose letters are known, and did not find them better than luck (finding 164).

The surfaces are those of the first band reads (findings 129, 139, 142 and 144). They were carried onto villa's new reconstructions of 2026-12-23 and read by Reader V5, which beats Studio on hand-made labels of another scroll (finding 162). Every winding was read in the order geometry gives ("reading") and turned round ("reversed", the control).

| scroll | windings | windows | above the control | best window, reading / reversed | ink share, reading / reversed | agreement with Studio's map (r) |
|---|---|---|---|---|---|---|
| PHerc. 0125 | 98 | 766 | 0 | 14.664 / 14.766 | 2.1% / 2.0% | 0.684 |
| PHerc. 0257 | 104 | 563 | 1 | 15.562 / 14.828 | 3.2% / 1.6% | 0.731 |
| PHerc. 0813 | 110 | 699 | 0 | 14.891 / 15.289 | 3.8% / 3.4% | 0.712 |
| PHerc. 0191 | 115 | 821 | 0 | 15.062 / 15.812 | 1.5% / 1.6% | 0.657 |

- **The surfaces landed where they should.** On all four scrolls every measured tile matched between the old and new volumes, with a median miss of 0.022 to 0.033 voxels.
- **"Windows above the control"** are those the glyph network scores above every window of the reversed read. If the two orders were alike, one would be expected on average, and five or more about once in 32 times. Five was the registered line for "stands above the control". No scroll reaches it: PHerc. 0257 has one such window, the other three have none.
- **Reader V5's own finder of the layer order** prefers the reading order on 353 of 427 windings. It is known to choose wrongly at times (finding 160), so the rest do not show that the order is wrong.
- **The first ten windows are new.** On none of the four scrolls does V5's first ten share a window with the first ten from Studio's maps. Reader and volume changed together, so the difference cannot be put down to either.

## What the control on PHerc. 211 says about these numbers

PHerc. 211 was read and ranked in the same way ([report](known_text_v5.md), finding 164).

- **The counts above the control are no evidence against text.** PHerc. 211's band has known letters, and none of its 452 windows scores above the control either.
- **The shares of ink are no evidence for it.** PHerc. 0257 marks twice as much ink in the reading order as in the reversed one. PHerc. 211's band, with its letters, marks 5.3% and 5.2%.
- **Nothing shows that the first ten windows are a better place to start than any others.** The windings with the letters ranked where luck could have put them (p = 0.122).
- **The letters could be seen on PHerc. 211,** as level rows of strokes of one size, by someone who knew where they were.

**So the look goes winding by winding, and not by the first ten.**

## Predictions

| prediction | given | came true |
|---|---|---|
| all four scrolls pass the placement check | 95% | yes |
| at least one stands above the control | 35% | no |
| median agreement with Studio's map on PHerc. 0125 between 0.2 and 0.6 | 65% | no (0.684, closer than predicted) |
| the owner sees a readable run of three or more letters on any of the four | 7% | open: the owner has not looked yet |

## Where to look

On this machine, in `spiral_out/first_letters/`, for each of `pherc0125_band`, `pherc0257_band`, `pherc0813_band` and `pherc0191_band`:

- `work/v5_new_volume/reading/summary/index.html`: every winding. **Start here.**
- `work/v5_new_volume/reading/summary/look_first.html`: every window in the glyph network's order. That order has no support (finding 164).

On PHerc. 0191 and 0257 the windings near the scroll's axis are marked as unreliable, because the axis is an estimate.

## Limits

- **The surfaces were not tested.** At PHerc. 0358's letters Reader V3 read far better from the winners' surface than from one made the way these were (finding 151).
- **One band per scroll,** 1,500 slices high. The axes of PHerc. 0191 and 0257 are estimates, and PHerc. 0125's winding direction is declared, not known.
- **If no letters are seen, these surfaces should not be read again** with the readers and volumes we have. Better surfaces, or another scroll, would be the next step.
- Reader V5's weights and the glyph network's are CC BY-NC 4.0.
