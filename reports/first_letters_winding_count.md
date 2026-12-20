Counting predicted-sheet runs from the axis does not give a band's winding count: 19 to 33 windings short on every scroll (2026-12-19)

Finding 147. villa's spiral fit writes windings out to index 130 whatever the scroll's size, and on four of our
bands the papyrus ended 15 to 50 windings sooner. villa takes a per-scroll `num_windings`, but so far each new scroll
has needed a default fit first to learn it. The question was whether the predicted-sheet runs along rays from the
axis at a band's middle slice, counted before any fit, give the default fit's index of the outermost sheet to within
villa's margin of 10 windings. Registered before any estimate existed:
`docs/preregistration/2026-12-19_first_letters_winding_count.md` (commit `2382082a`). Record:
`reports/first_letters_winding_count.json`. Script: `repro/first_letters/eligible_band/winding_count.py`, which
cuts the rays as `outer_sheets.py` does. Geometry only, from files kept from the band fits: no CT, ink or image was
read, and nothing was downloaded or run on the GPU.

**Verdict `ESTIMATE_FAILS`**, against the prediction `ESTIMATE_PARTLY`: within 10 windings on none of the seven
eligible scrolls, and the PHerc. 343 control misses by 25. **As registered, the estimate is not used:** a new scroll
keeps its first fit at the default. The predicted direction held (the count falls short on every scroll); its size
did not. The reproduction check passed first: the 45 windings already recorded by `outer_sheets.py` on five of the
scrolls gave the same runs beyond and the same radii, on the same axes.

## The registered numbers

N: median sheet runs over the 360 rays, before any fit. R: the fit's index of the outermost sheet, the median of
(winding index + runs beyond it) over the raw fitted windings with at least one run beyond.

| scroll | middle slice | axis | N (p10 to p90) | R (windings used) | D = N − R |
|---|---|---|---|---|---|
| PHerc. 0125 | 11000 | published | 74.5 (67 to 95) | 106 (106) | −31.5 |
| PHerc. 0191 | 11000 | estimated | 98 (77 to 117) | 117.25 (120) | −19.25 |
| PHerc. 0211 | 11000 | published | 75 (66 to 87) | 96 (99) | −21 |
| PHerc. 0257 | 11000 | estimated | 78.5 (56.9 to 90) | 99 (94) | −20.5 |
| PHerc. 0800 | 11000 | published | 105 (82.9 to 121) | 138 (120) | −33 |
| PHerc. 0813 | 10746 | published | 82 (62 to 111.1) | 104 (102) | −22 |
| PHerc. 0826 | 11000 | published | 48 (37 to 77.1) | 73 (70) | −25 |
| PHerc. 343, control | 10250 | published | 103 (89 to 114) | 128 (120) | −25 |

## Where the shortfall arises (described, as registered)

For each fitted winding, the runs between the axis and it minus its index, medians by range of index:

| scroll | w010–w029 | w030–w059 | w060–w089 | w090–w129 |
|---|---|---|---|---|
| PHerc. 0125 | −14 | −25 | −34 | −39.2 |
| PHerc. 0191 | −11.8 | −18 | −26.5 | −33 |
| PHerc. 0211 | −11.5 | −19 | −25 | −37.5 |
| PHerc. 0257 | −14 | −19 | −22 | −49 |
| PHerc. 0800 | −12 | −23 | −34 | −42 |
| PHerc. 0813 | −13 | −21 | −28 | −34 |
| PHerc. 0826 | −17 | −26 | −31 | −54.5 |
| PHerc. 343 | −14 | −20 | −29 | −37 |

On every scroll the gap is already 12 to 17 among the innermost fitted windings and keeps growing outward. So it is
not a fixed number of inner turns the prediction lacks: the fit's index advances faster than the predicted-sheet
runs it crosses, about 1.3 windings for each run (R / N, below). These data cannot say which side is off: the
prediction may miss sheets along a ray, or the fit may place more windings than there are sheets. The registration
expected instead that touching sheets merge into one run at level 1; a check after the verdict (below) found that
counting at full resolution adds at most one run on the one band that can show it. The table's last column also
counts windings past the papyrus's edge, where a winding's own runs beyond are zero or near it.

## Post hoc, not registered

The ratio R / N is steadier than D: 1.20 to 1.52, median 1.27. Predicting each scroll with the median ratio of the
other seven puts 6 of 8 within 10 windings; the two misses are PHerc. 0125 (−11.5) and 0826 (−12.1), both short.
The ratio was chosen after seeing these results and is fitted to these eight scrolls, so this shows only that a
scaled count is worth a registered test, not that it works. Such a test costs nothing extra: before a new scroll's
default fit, which the current practice runs anyway, record N × 1.27, and compare with that fit's R afterwards.

**Resolution is not the cause on the one band that can show it** (also after the verdict). Only PHerc. 0211's band
at z 7650 to 9150, finding 119's control and not one of the eight above, still has the surface prediction at full
resolution on disk; the two 192-slice layers of it this check reads were first completed from the server (30
chunks). At the band's middle slice, z 8400, the same 360 rays cross 77 sheet runs at full resolution (p10 to p90:
70 to 86) and 76 on the level-1 distance field, against the default fit's outermost index of 94 (88 windings;
D = −18). At z 7800, the slice first checked, they cross 75 and 74, against 94 (86 windings; D = −20). Counted only
where the distance field has data, the full-resolution rays cross 77 and 74. Every level-1 sheet voxel has
full-resolution sheet in its 2 × 2 block, and most of the full-resolution sheet outside the level-1 sheet lies where
the masked CT is zero, which the distance field leaves out as no-data. So full resolution adds at most one run of
the 18 to 20 missing: the merging the registration expected does not explain the shortfall there. Missed sheets and
extra windings remain, and these data do not separate them. Script: `winding_count_full_resolution.py`.

## What this cannot say

One slice per band; R is the default fit's own numbering, not a hand count, and shares the distance field with N.
Only PHerc. 343's numbering is tied to published windings, and only at w047 and w048. PHerc. 0191's and 0800's fits
follow the sheets only partly, and PHerc. 0191 and 0257 use estimated axes. Nothing here bears on ink or reading.
