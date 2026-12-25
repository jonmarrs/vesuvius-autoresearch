Following the papyrus's edge in the CT from our own fit reads PHerc. 0358's letters better than our surfaces do, in an exploratory test at the place the idea came from (2026-12-24)

**It did not hold at a second place, and the method is not used.** The registered test at PHerc. 211 (finding 157, `reports/first_letters_0211_face_following.md`) found that it makes our read worse there:
Z 0.7038 against 0.7669 (`FOLLOWING_HURTS`). What follows is the exploratory result as it was measured at PHerc. 0358.

Finding 156. Our surfaces miss the sheet at PHerc. 0358's letters by a few voxels (findings 151 and 155), and tracers that choose
their own way jump to the next sheet (findings 152 to 154). This keeps our fit's winding and moves each part of it, by at most 16 voxels, onto
the nearest place where air turns to papyrus in the CT. The result is one unbroken surface, found exactly and not step by step.

**Not a registered test.** The idea came from the method notes of the winners of this very place (`l-pommeret/PHerc0358-first-letters`,
commit `30375c2e`), and their surface, the answer key here, was fitted to the same edge. Their method needs a starting point picked by hand. This one
starts from our fit and needs none. None of their code was run. Record: `reports/first_letters_0358_face_following.json`.

| Z: r with the winners' map over their whole zone, unreached counting as blank | ours | new | gain (95% interval) |
|---|---|---|---|
| all surfaces together, nearest first | 0.4639 | **0.5974** | 0.0664 to 0.2147 |
| the same winding alone, w053 | 0.3011 | 0.4536 | 0.0653 to 0.2603 |
| our best single winding, w054, against the new w053 | 0.3314 | 0.4536 | −0.0843 to 0.3084 |

For scale, the winners' own surface scores 0.9502, and halfway to it is 0.707. The new surfaces do not reach halfway.

- **They reach more of the zone,** 56% against 48%. On the 20% of the zone that only they reach, r is 0.7702.
- **Where both reach, they read about as well as ours:** r 0.7387 against 0.7239, as finding 152's scorer measures it. The gain is mostly reach.
- **The controls are near zero:** 0.0809 slid by 64 pixels, 0.0014 against the winners' map of the reversed depth, −0.0584 with our pages' layers in the other order.

## It took two reads

The first read was worse than ours: 0.3523 for all surfaces together, and 0.3126 for w053. I had laid the pages out without flattening them, so nodes that the
reader and the scorer take to be 20 voxels apart were 11 to 51 apart. I then flattened the same surfaces as our band reads are flattened, and read them again.
The surfaces were not changed. But this is a second look taken after a poor first score, and it should be read as one.

**Finding 152's own rule still says `TRACE_DOES_NOT_HELP`.** That rule compares the one new surface that reaches most with our nine windings together, 0.4536
against 0.4639.

## The surface itself

Shares of the winners' letter zone (15,084 nodes), for winding w053 alone:

| | within 2 voxels of their sheet | within 4 voxels | largest connected piece within 4 |
|---|---|---|---|
| our fit, as fitted | 0.1267 | 0.2523 | 0.1034 |
| our final surface | 0.1478 | 0.2880 | 0.1443 |
| **following the edge** | **0.3612** | **0.3929** | **0.3109** |
| control: the other face of the sheet | 0.0392 | 0.1834 | 0.0169 |
| control: started 8 voxels further out | 0.3120 | 0.3500 | 0.1491 |
| control: started 8 voxels further in | 0.3203 | 0.3420 | 0.3112 |

Taking the nearest of many surfaces is not a fair measure of this. Starts moved by 8 voxels, half a sheet, score about as well by it as the true start, because some surface is then
near everywhere. So the table uses one surface.

## The method, as frozen

`repro/first_letters/face_follow/face_follow.py`. Nodes about 8 voxels apart. The CT along each outward normal, smoothed by 1.5 voxels in the plane. An edge is where brightness rises through 100, with
less than 92 two voxels before. A height costs its distance to the nearest edge (at most 4), and 0.05 for each voxel from the fit. Neighbours may differ by
at most 4 voxels, and each voxel of difference costs 0.3. A minimum cut gives the cheapest surface under those limits. It took 2.5 to 4.6 minutes a winding on one CPU core.

- **How the settings were chosen.** A limit of 4 voxels between neighbours, over 2, because it keeps more of the surface on an edge (0.795 against 0.714) with no
  tears. That needs no answer key. 92 and 100 are the winners' own levels for this scan. The other settings are the first ones tried.
- **A faster approximate method came first and was dropped.** Its surfaces were torn over 43% to 51% of their area, and the most any of them reached was 4.7% of the zone.
- **The level 92 is not special to this answer.** It is where Otsu's method splits air from papyrus in these profiles (91 to 93 in all six windings). So another scan's levels
  can be found without its answer.
- **The script is a rewrite of the trial's code.** It gives w052, w053 and two of the three controls again exactly, node for node.

## Limits

- One place on one scroll, where the idea, two brightness levels and the answer key all come from the same team.
- Six windings, w051 to w056, chosen because they pass the zone. Five were read; w051 reaches 0.1% of it.
- "Together, nearest first" picks each cell's surface with the winners' surface in hand. It does so for ours too, but a blind read cannot.
- The surfaces were made only within 60 voxels of the winners' sheet. A blind read would follow whole windings.

## What followed

The same method, frozen, was registered and read at a place whose answer key was not made this way, PHerc. 211 (finding 157). It hurt there. Finding 157 also measured that at PHerc. 0358 only about a quarter of
what w053 gained within 2 voxels is a constant offset. The rest is less scatter around the winners' sheet.

Scripts: `face_follow.py` and `compare_0358.py` in `repro/first_letters/face_follow/`, and finding 152's chain. Tests: `tests/test_first_letters_face_follow.py`,
`tests/test_first_letters_0358_face_following_report.py`. The surfaces, renders and maps stay on this machine.
