# Pre-registration: does finding 163's ranking find PHerc. 211's known letters in Reader V5's maps?

**Written 2026-12-29, before any layer of PHerc. 211 was read by Reader V5.** Finding 164, the positive control of
finding 163. Two of finding 163's four bands had been read when this was written: 0 of 766 windows of PHerc. 0125 and
1 of 563 of PHerc. 0257 score above every window of the reversed control.

## The question

Finding 163 ranks the windows of each band with the PHerc. 306B team's glyph network, and counts how many stand above
every window of the same band read with the layers turned round. Its registration says that the network was never tested
on Reader V5's maps. So a low count can mean that there is no text, or that this ranking cannot see text in these maps.
**On a band whose letters are known, read and ranked in the same way, does the place with the letters come first, and
does it stand above the control?**

## The band

PHerc. 211, z 7650 to 9150: the 80 windings of finding 138, kept as `work/final_fulldense`, 1.8 billion pixels. Its
First Letters prize was awarded on 2026-11-15, so the place may be viewed. V5's author lists the scroll among those never
used in its training. Finding 138 recorded which windows hold the winner's text: 11 of 467, by at least 1,000 cells of
the winner's mask. In Studio's maps of the old volume the best of them ranked 2nd.

## What was checked before this was written

- **The layer order.** Finding 163's drawing puts the layers from the outer face inward on its four scrolls: 81% to 100%
  of the normals of the windings looked at point inward, and the first reads kept the drawn order on all 427 windings.
  **On PHerc. 211 the normals point outward** (2% inward), and the first read turned all 80 windings round. The same
  program would have read it the wrong way round, so its layers are now turned as they are drawn, and the program
  refuses a scroll whose normals disagree with the order it is drawn in. All five scrolls pass that check.
- **The placement,** on 6 tiles: old and new layers agree to 0.03 voxels.
- **The canvases** of the 80 windings equal those of Studio's maps, so the windows are the same.

## Procedure

`repro/new_reconstruction/run_known_text_v5.sh`, once, after finding 163's run has ended, beside the training loop. The
placement check, the drawing, both layer orders, the reader's settings and the glyph network's are finding 163's.

## What is measured, and the verdict

The windows are ranked by the glyph score of the reading order, ties by winding and place. The place's rank is that of
the best window holding it.

| verdict | when |
|---|---|
| `RANKING_FINDS_IT_ABOVE_THE_CONTROL` | the rank is within the first 10 or the first 5% of the windows, whichever is more, and that window scores above every reversed window |
| `RANKING_FINDS_IT_WITHIN_THE_CONTROL` | the rank is within that line, and the window does not score above every reversed one |
| `RANKING_MISSES_THE_TEXT` | the rank is below that line |

Also reported: whether the band "stands above the control" by finding 163's line (5 windows or more).

**What follows for finding 163's report:**

- **Above the control:** a band with no window above its control lacks what PHerc. 211's band has. That is weak evidence
  against text of that kind on the surfaces read, from one place on one scroll.
- **Within the control:** the order of the look-first pages has some support. The count above the control has none, and
  the report must say that a low count is no evidence against text.
- **Missed:** neither has support on V5's maps. The report must say so, and the owner is told to go by the pages of every
  winding and not by the first ten.

If "stands above the control" is not met here, finding 163's line of five is reported as one that known text does not
reach, whatever the verdict.

## Described only

The rank in Studio's maps beside it (reader and volume change together); the place windows' scores in both orders; the
share marked as ink in both orders, beside those of finding 163's bands; and a look at the best place window in V5's and
Studio's maps.

## Predictions, fixed now

- The place ranks within the first 10: 50%; within the line of the verdict: 70%.
- `RANKING_FINDS_IT_ABOVE_THE_CONTROL`: 45%; `RANKING_FINDS_IT_WITHIN_THE_CONTROL`: 25%; `RANKING_MISSES_THE_TEXT`: 30%.
- The band stands above the control (5 or more): 40%.

## What the result cannot do

- **One place on one scroll.** The rank is one number, and finding 138's margins were thin: 0.09 between the 2nd and 3rd.
- **It is an easy case.** PHerc. 211's letters were found with a reader on this very volume's first version. Fainter text
  could be missed where this is found.
- **The place's best window need not show its letters:** a window holds the place by its columns.
- **The surfaces are ours,** as in finding 163, so a miss does not say which of surface, reader or ranking failed.
- **The glyph network's training data are not public.** Its negatives may include windows of PHerc. 211.
- **Licences:** V5's weights and the network's are CC BY-NC 4.0; maps stay on this machine.

## Cost

About 3 hours on the GPU and three processor threads, 7 GB for the raw maps.
