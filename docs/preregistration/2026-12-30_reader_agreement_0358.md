# Pre-registration: do two readers agree more where PHerc. 358's known letters are?

**Written 2026-12-30, before any layer of PHerc. 358's new volume was drawn or read here.** Finding 165. It tests, on a
second scroll, a lead that finding 164 found after the fact on PHerc. 211.

## The question

The owner looks for letters in 2,849 windows of four eligible scrolls (finding 163). The glyph network's order of those
windows has no support: finding 164 tested it on PHerc. 211's known letters (p = 0.12, the line was 0.05). Afterwards,
one of four other numbers tried there put the letters near the top: how well Reader V5's map of the new volume agrees
with Studio's map of the old one. **On another scroll with known letters, does that agreement put them near the top
again?** If it does, it can order the windows for the look. If not, nothing here can.

## The band

PHerc. 358, z 8872 to 10372: the 111 windings of finding 126, kept as `work/final_fulldense`, 3.8 billion pixels. Its
First Letters prize was awarded on 2026-12-17, so the place may be viewed. Finding 149 recorded how many cells of the
winners' letter zone each of the 886 windows holds. Five windings hold at least 1,000 cells in a window (w052 to w056),
and w053 and w054 hold 74% of all.

## The measure

**The agreement of a window** is Pearson's r of Reader V5's map and Studio's map over the window, on means of 8 by 8
pixels that lie wholly on the sheet (finding 163's comparison of maps, for a window instead of a winding). The windows
are the glyph network's: 2,600 pixels wide, a new one every 1,300. They are ranked by r, highest first.

**The place's mean rank** is the mean over all windows, each counted by the cells of the letters it holds.

**p** is the share of starts at which the place would rank as high or higher if it lay elsewhere: the same pattern of
cells is moved along the spiral, window by window, to every one of the starts, its own included. That keeps the overlap
of neighbouring windows and the way agreement drifts along the scroll.

The program is `repro/new_reconstruction/reader_agreement.py`.

| verdict | when |
|---|---|
| `AGREEMENT_FINDS_THE_PLACE` | p is at most 0.05 |
| `AGREEMENT_DOES_NOT_FIND_THE_PLACE` | p is above 0.05 |
| `NOT_READ` | the reading order's median r with Studio is not above the reversed order's (the layers were read the wrong way round), or a window with at least 1,000 cells of the letters was not scored |

## What follows

- **Finds the place:** the lead holds on two scrolls. The windows of the four eligible scrolls are ordered by the same
  number and the owner gets that order to start from, on this machine only. Every winding is still looked at: two places
  do not show that text always agrees.
- **Does not find it:** the lead is closed. The pages keep the order of the windings, and no further number is tried on
  these two places to order them.
- **Not read:** no verdict, and the reason is reported.

## Procedure

`repro/new_reconstruction/run_reader_agreement.sh`, once, beside the training loop. The placement check, the drawing, both
layer orders, the reader's settings and the glyph network's are those of findings 163 and 164. The new volume is
20261223203033 and the transform is HARMOS's.

## What was known and checked before this was written

- **On PHerc. 211, where the lead comes from:** by winding, r ranked the two windings of the letters 3rd and 6th of 80.
  That measure is not used here, because PHerc. 358's zone covers at most 3% of a winding, against 28% and 35% there. By
  window, the measure above was tried once on PHerc. 211 before this was written: mean rank 47 of 452, p = 0.007, first
  window of the place 20th.
- **A second form failed on PHerc. 211.** Because the zone here is small, each window was also scored by its best tile of
  640 pixels (6 mm) instead of the whole of it. That gave mean rank 138, p = 0.12, first window 76th. So agreement seems
  to belong to a region of the sheet more than to the letters themselves, which weakens the lead. The form that worked
  is the one registered. No third was tried.
- **The way p is computed was chosen on PHerc. 211 too.** It gives the glyph network's order there p = 0.04, where finding
  164's registered test gave 0.12. Finding 164's result stays as registered. Here the glyph order is described only.
- **On PHerc. 358:** no map of Reader V5 exists. At the place, Studio's map has r 0.55 with the winners' map (finding 149)
  and Reader V3's 0.72 (finding 150). Over nine windings, w051 to w059, outside the place, Reader V3's map has r 0.54 with
  Studio's (finding 150). That has not been measured by window or at the place, and will not be before the verdict.
- **The layer order:** as on PHerc. 211 the normals point outward (4% inward), so the drawn layers are turned round.
- **The canvases** of the 111 windings equal those of Studio's maps, so the windows are the same.
- **Training:** V5's author does not list PHerc. 358 among the scrolls never used. The label sets that the author names
  have no folder or entry for it. If V5 did see it, its map there would be better than on an unread scroll.

## Described only

The same test of the glyph network's order, of the reversed order's agreement, and of the glyph network's order of
Studio's maps; finding 164's verdict on this band; the first window of the place in the ranking, with at least 1,000 and
at least 10,000 cells; the ranks of the place's windows.

## Predictions, fixed now

- `AGREEMENT_FINDS_THE_PLACE`: 25%; `AGREEMENT_DOES_NOT_FIND_THE_PLACE`: 72%; `NOT_READ`: 3%.
- A window with at least 1,000 cells ranks within the first 5% (45 of 886): 40%.
- Finding 164's verdict here: misses the text 40%, within the control 40%, above the control 20%.

The lead is a number picked from four, its form by tiles failed, the place is small in its windows, and readers may agree
on damage as well as on ink. That is why the first is low.

## What the result cannot do

- **The place is small.** The letters' zone covers 9% of its fullest window, or 17% of the papyrus in it. So a failure may
  say only that the measure is too coarse for a place like this one. It would still be of no use for finding such a place.
- **Known letters are letters that a reader showed.** PHerc. 211's were found with Studio's reader and PHerc. 358's with
  Reader V3. Letters that neither reader shows are not tested here.
- **Agreement may mark well preserved papyrus,** not text. Letters are found where papyrus is well preserved, so the order
  could help the look without telling text from blank papyrus.
- **Two places on two scrolls.** Even with p at most 0.05 on both, the share of places it would miss is unknown.
- **The surfaces are ours,** and at this place they cost much of what a reader could show (finding 151).
- **Licences:** V5's weights and the glyph network's are CC BY-NC 4.0; the maps stay on this machine.

## Cost

About 6.5 hours on the GPU and three processor threads, 16 GB for the raw maps.
