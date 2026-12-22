At PHerc. 0358's letters, our renderer and Reader V3 agree with the winners' map at r 0.95 on the winners' surface and 0.72 on ours: at this place the surface is what costs us (2026-12-22)

Finding 151 asks how much of the gap that finding 150 left is our surface. There, Reader V3 on our band renders agreed
with the winners' map at r 0.7159, and nothing said how high r could go. Here the same reader, with the same call,
reads the winners' own surface X5c, rendered by our renderer.

Registered before X5c was rendered or read by us:
`docs/preregistration/2026-12-22_first_letters_0358_v3_on_winner_surface.md` (commit `7db336a3`). Record:
`reports/first_letters_0358_v3_on_winner_surface.json`. Scripts, in `repro/first_letters/pherc0358_winner/`:
- **as registered:** `run_v3_on_winner_surface.sh`, `run_render_x5c.sh`, `run_reader_v3_x5c.sh` and
  `v3_on_winner_surface.py`;
- **after the record, not registered:** `posthoc_turned_x5c.py` and `posthoc_v3_surroundings.py`.

**The run:** once, 27 min in all: the render 5 min 43 s, Reader V3 12 min 18 s for 16 maps.

**What stays here:** all maps and images (Reader V3's and the winners', both MIT). This report carries numbers.

**Verdict: `OUR_SURFACE_COSTS`,** as I predicted (about 90%). Every check passed:
- finding 148's reproduction check and X5c's chart check;
- finding 150's 135,041 cells and its r of 0.7159, reproduced;
- 135,022 of those cells kept;
- X5c rendered without a flip, as its normals required;
- our map lies best on the winners' chart moved by 1 pixel or less (0 rows; 0 and 1 columns tie at r 0.9702, as the
  half pixel between the two conventions would give).

## The registered comparison

| | value |
|---|---|
| **r, V3 on X5c through our renderer, against the winners' map** | **0.9463** |
| V3 on our surface, same cells | 0.7159 |
| **difference** | **+0.2304** (line: +0.10) |
| its 95% interval over 80 blocks | 0.1724 to 0.3094 |
| control: X5c's map slid 64 voxels, largest absolute of four | 0.1184 |
| control: the winners' reversed-depth map | 0.0226 |
| control: our other layer order | −0.0073 |

Both maps are read with the same sideways error: X5c's at the offsets that finding 149's transfer made.

## Not registered, but needed: our pages are mirrored

The registration says that only the surface differs. That was wrong. Our band renders show the sheet mirrored against
X5c's chart, and turned by a further 2° to 23° depending on the winding. The look pages are turned back for the eye;
the reader's input is not. So the 0.2304 could have been the surface or the way the page faces.

X5c was therefore laid out as our render lays it out, rendered by our renderer and read by the same call. The surface
is then theirs and the layout ours.

| map | r with the winners' map |
|---|---|
| X5c in its own layout | 0.9463 |
| X5c mirrored, turned 3° (the mean layout of our cells) | 0.9338 |
| X5c mirrored, turned 23° (the most turned winding) | 0.899 |
| our surface | 0.7159 |

- **What the layout costs:** 0.0125 when only mirrored (95% interval 0.0043 to 0.023), and 0.0473 when also turned by 23°
  (0.0303 to 0.0742). So the turn costs more than the mirror.
- **What is left for the surface:** at least 0.1831 (95% interval 0.1324 to 0.2525), from the lower of the two pages.

The verdict's line of 0.10 is passed either way. The two windings that carry most cells, w053 and w054, are turned by
12°, between the two pages.

## Where the agreement is lost

Described, not deciding. All r are against the winners' map on the same cells.

| cells | our surface | X5c |
|---|---|---|
| sign boxes, row 2 (the line they read), 19,540 cells | 0.849 | 0.9632 |
| sign boxes, row 3, 12,700 cells | 0.682 | 0.9463 |
| sign boxes, row 4, 8,918 cells | 0.737 | 0.9665 |
| all sign boxes, 41,158 cells | 0.7836 | 0.9589 |
| outside the sign boxes, 93,864 cells | 0.524 | 0.871 |
| our surface 0 to 5° from X5c, 30,880 cells | 0.787 | 0.9522 |
| 5 to 10°, 40,814 cells | 0.7761 | 0.9537 |
| 10 to 20°, 38,843 cells | 0.7127 | 0.9455 |
| 20° and more, 22,848 cells | 0.4156 | 0.9184 |
| our surface 0 to 1 voxel from X5c along the normal, 41,014 cells | 0.6935 | 0.9476 |
| 1 to 2 voxels, 40,020 cells | 0.7283 | 0.9444 |
| 2 to 3 voxels, 34,903 cells | 0.7375 | 0.9455 |
| 3 voxels and more, 19,085 cells | 0.7002 | 0.9499 |

- **Not depth.** Reading X5c at our surface's depth as well as its offsets gives 0.9288, a fall of 0.0175. Nor does our
  r fall with the distance from X5c.
- **Partly tilt.** Agreement falls with the angle between the surfaces. But even within 5° it is 0.17 below X5c's.
- **Partly the surroundings** (post hoc). Reader V3 reads patches of 384 pixels. With less than a quarter of the
  260 voxels around a cell on the sheet (carried by the cell's own winding, within 2 voxels of X5c), our r is 0.5745.
  With a quarter to a half it is 0.8078, and with half to three quarters 0.8065. X5c's r on the same cells is 0.9312,
  0.9522 and 0.9674.
- **Not explained:** most of the last 0.15. The page's turn can account for up to about 0.05 of it. Almost no cell has
  more than three quarters of its surroundings on the sheet, so this place cannot show whether the rest would close
  there.

**The render path.** Our X5c map falls 0.05 short of the winners' four-pass mean, and agrees with their single pass at
depth 0 at 0.9485. Their own single pass agrees with their mean at 0.9961. Averaging our eight depths gives 0.9568. Over
the whole zone, 280,941 cells, it is 0.9502. So our renderer and our call of the reader reproduce their map closely, not
exactly. Their passes average mirrored copies of the input, and ours do not.

## Predictions

1. **`OUR_SURFACE_COSTS` (about 90%): held.**
2. **X5c's r at the offsets is 0.90 or more (about 80%): held.** 0.9463.
3. **At our depth too, X5c's r falls by less than 0.05 (about 85%): held.** 0.0175.
4. **Our surface's r falls as the angle grows (about 75%): held.** 0.787 to 0.4156.

## The images, looked at after the record as registered

- **X5c through our renderer.** The map shows clean, separate strokes on a dark ground, and looks like the winners'.
  Several forms are plain letters to my eye: an omicron, a nu and an upsilon on the first of the zone's three lines,
  an iota and an alpha on the second. I had seen the winners' map before, so this is not an independent reading.
- **Our surface, on the carried cells.** The strongest strokes of the read line are there as pieces, with holes where
  no winding comes within 4 voxels. The left of the zone, where a letter pair and a long horizontal stroke stand on
  X5c, shows a faint blur.

## What this means

**At this place, our renderer and Reader V3 are good enough to draw the letters. Our surface is not.** With the winners'
surface in place of ours, our pipeline draws letter shapes. On our own surface it draws fragments.

**The r understates the cost.** It covers only the 48% of the zone that our read windings come within 4 voxels of. The
other 52% has no value at all from our read.

**The shape of the failure matters for the fix.** One continuous sheet, X5c, is covered here by pieces of nine of our
windings, w051 to w059, with w053 giving 44% and w054 30%. The place is a fold in the crumpled core, and a spiral of
windings crosses it instead of following it. These windings had already been subdivided twice before the snap. So a
denser grid on the same windings is unlikely to be the answer here (moderate confidence).

What it does not show:
- **That the same holds elsewhere.** This is one place on one scroll. On PHerc. 211, reading through our geometry cost
  nothing measurable (finding 121: 0.6286 against 0.6271).
- **That an automatic surface could do as well.** X5c was followed and corrected by its authors for this place.
- **That every difference is lost ink.** The reference is the same reader on the same surface as the X5c map, which
  favours X5c. The letters in the images are the evidence that ink is lost.

## Next

**A cheap one first.** Our band renders reach the reader mirrored and turned. Laying each page out along the papyrus's
own directions before reading could recover up to 0.05 of r at this place, and needs no new surface. It may recover
less: the winners' map was read in X5c's own layout, so part of that cost may be a different map and not a worse one.
Whether it helps on other scrolls is not measured.

By the turns recorded for the look pages, all 111 of PHerc. 0358's pages reached the reader mirrored. Of the six
eligible bands, only PHerc. 0826's did (70 of 70). The other five bands' pages reached it upside down, not mirrored.
Those bands were read with Studio, whose response to either was not tested.

**The larger one.** As registered, the surface is worth work at this place before the reader or the render. I would
propose, as its own registration, a test on this awarded scroll with X5c as the reference:
1. from the windows our look-first order ranks high, trace the sheet locally from the CT alone, instead of relying on
   the band fit's windings there;
2. read it with Reader V3 and measure it as here.

If that recovers letters at this known place, it would be a second step for the eligible bands' high-ranked windows. No
eligible band is re-read on this result.
