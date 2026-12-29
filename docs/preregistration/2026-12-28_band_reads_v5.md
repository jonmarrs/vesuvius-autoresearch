# Pre-registration: PHerc. 0125, 0191, 0257 and 0813 read again, by Reader V5 from villa's new volumes

**Written 2026-12-28, before any layer of these four scrolls was read by Reader V5.** Approved by the owner the same day.
Finding 163.

## The question

Findings 129, 139, 142 and 144 read bands of these scrolls with Studio from the first reconstructions, and made pages for
the owner's eye. Two things have changed since. Villa published new reconstructions of all four on 2026-12-23, and a
reader we never trained reads better from new volumes of two other scrolls (finding 158). Reader V5 (Domenico Russo,
2026-12-22) beats Studio on PHerc. 1447's hand-made labels by 0.031 of ROC AUC on the new volume (finding 162). **Read by
the better reader from the new volume, on the same surfaces, does any winding of these bands show letters to the owner's
eye?**

## What was checked before this was written

- **The surfaces:** `work/final_fulldense` of each band, as the first reads left them: 98, 115, 104 and 110 windings,
  13.5 billion pixels of canvas, 7.7 billion on a surface.
- **The move onto the new volumes.** HARMOS's published transforms (AndreasHad04/vctomo-align a257f104, MIT), read as
  data by our port (`moved.py`). On that project's own test points the port misses by 0.048 to 0.051 voxels in the median
  on the four scrolls (90% under 0.149 to 0.370), its published figures; unmoved, the places are 22 to 30 voxels off.
- **The placement on our own surfaces,** tried on 8 tiles of PHerc. 0125: old and new layers agree to 0.03 voxels.
- **The layer order.** The labelled windings of PHerc. 1447, drawn by the same program, want the layers from the outer
  face inward (finding 160). The kept windings of these bands have the same normals, inward on 81% to 97% of the nodes
  of six windings looked at, so the same drawing gives the same order. It is also the order Studio read them in.
- **Speed and memory:** V5 at batch size 2 needs 4.4 GB of GPU memory beside the training loop, and differs from batch
  size 6 by at most 0.004 of probability. One winding of PHerc. 0125 (w068) was drawn in part to time the drawing; the
  file was deleted unread. The page steps were run once on made-up maps.

## Procedure

`repro/new_reconstruction/run_band_v5.sh PHerc0125 PHerc0257 PHerc0813 PHerc0191`, once, beside the training loop, which
is not paused. PHerc. 0125 goes first (published scroll axis, the highest fit score of the four), PHerc. 0191 last (its
fit is only partly on the sheets). A run that is interrupted goes on where it stopped. Per scroll:

1. **Placement check:** 40 random tiles (seed 163) drawn from the old and the new volume and matched by phase
   correlation. The scroll is read only if at least 90% of the measured tiles match, the median miss is at most 0.5
   voxels and the 90th percentile at most 1.5.
2. **The read:** 21 layers, one new voxel apart, around the moved surface; Reader V5 as released, one pass, overlap 0.5.
   Every winding is read in the order geometry gives (**reading**) and turned round (**reversed**).
3. **The pages,** from the reading order only: every winding in reading orientation, and the look-first list by the PHerc.
   306B team's glyph network, made by the programs and flags of the first reads.
4. **The record** (`band_v5_record.py`): numbers only.

## What decides

**The owner's eye.** There is no automatic verdict, as in the first reads.

- **Letters seen:** that place is a candidate. Before anything is claimed it is drawn and read again on its own, from both
  volumes, under a registration of its own.
- **None seen:** these surfaces show no letters under the best reader and the best volumes we have. Another read of the
  same surfaces is then not worth making; better surfaces or another scroll would be.

## Described, and what it is worth

- **The reversed read is the control.** V5's author writes that the wrong order shows mostly noise. The record counts the
  windows the glyph network puts above every reversed window. If the two orders were alike that count would be one on
  average, and five or more would come up about once in 32 times; windows overlap, so by chance it happens more often
  than that. (On made-up noise it was three.) Five or more is reported as "stands above the control", which is a reason
  to look and not evidence of text.
- How often V5's own finder of the layer order agrees with geometry. It chose the wrong order on one of PHerc. 1447's two
  windings (finding 160), so disagreement does not overrule geometry.
- Agreement with the first read: the maps' correlation, the glyph ranking's, and how many of the first ten windows are the
  same. Reader and volume change together, so a difference cannot be put down to either.

## Predictions, fixed now

- All four scrolls pass the placement check: 95%.
- The owner sees a readable run of three or more letters in any of the four: 7%.
- At least one scroll "stands above the control": 35%.
- The median correlation of V5's maps with Studio's lies between 0.2 and 0.6 on PHerc. 0125: 65%.

## What the result cannot do

- **It does not test the surfaces.** At PHerc. 0358's letters the same reader read far better from the winners' surface
  than from ours (finding 151); these surfaces were made the way ours was.
- **The look is the weak step.** At PHerc. 0358 a place with known letters did not stand out on such a page (findings 149
  and 150), and the glyph network was never tested on V5's maps.
- **One band per scroll,** 1,500 slices high; the axes of PHerc. 0191 and 0257 are estimates, and PHerc. 0125's winding
  direction is declared, not known.
- **Privacy and licence.** The maps and pages stay on this machine. I do not open them: the report carries numbers only.
  Reader V5's weights and the glyph network's are CC BY-NC 4.0.

## Cost

About 4 to 6 hours a scroll, 16 to 24 in all, on the GPU and three processor threads beside the training loop, which it
will slow. The new volume is streamed, roughly 10 to 20 GB a scroll,
and not kept. The raw maps (up to 20 GB) are removed when a scroll's pages
and record are made; the pages keep the reading order's maps at 8 bits. A scroll is not started with less than 35 GB
free.
