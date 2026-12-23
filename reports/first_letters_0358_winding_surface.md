Surfaces grown by villa's winding surface model do not help at PHerc. 0358's letters: the best reaches 15% of the zone, and they jump between sheets (2026-12-23)

Finding 154. On 2026-12-09 villa published a model that predicts papyrus sheets with their winding identity from the CT, with a grower
that refuses a step onto another winding. At PHerc. 0358's letters our surface is what costs us (finding 151), villa's older tracers jump
sheets or stop short (finding 152), and correcting a trace by eye did not help (finding 153). This asked whether the new model,
uncorrected, does better from the same starts.

Registered before the model was run near the letters: `docs/preregistration/2026-12-23_first_letters_0358_winding_surface.md`
(commit `bbea2a5f`). The surfaces were frozen, with their hashes, before any was compared with the winners' (commit `d7cecd3e`). Record:
`reports/first_letters_0358_winding_surface.json`. The maps and surfaces stay on this machine.

**Verdict: `TRACE_DOES_NOT_HELP`,** the outcome I thought most likely (about 50%). All checks passed.

| Z: r with the winners' map over their whole zone, unreached counting as blank | |
|---|---|
| the winners' surface | 0.9502 |
| halfway | 0.707 |
| our nine windings | 0.4639 |
| all the model's surfaces together, nearest first (described) | 0.3599 |
| **the surface that reaches the most, `w053_r100_c100`** | **0.2337** |

The gain over our windings is −0.2302 (95% interval −0.3645 to −0.1071). The largest control is 0.0507. The rule for choosing the surface did not
decide this: the highest Z of any single surface is 0.312.

## What was grown

Nine of the 23 starts were grown, and 14 were skipped because they lay within 4 voxels of a surface already grown. Each surface stopped
at the limit of 1,300 cubes, at 5.2 to 5.6 million square voxels. That is about three times what the older tracers reached with their
filter, and more than the zone's 4.5 million. It took 3.4 hours.

| surface | zone reached | zone beside it | of that, on the winners' sheet | r where it reaches | Z |
|---|---|---|---|---|---|
| `w053_r100_c100` | 15.4% | 54% | 32% | 0.6699 | 0.2337 |
| `w054_r060_c140` | 10.1% | 18% | 64% | 0.8121 | 0.2977 |
| `w053_r060_c140` | 9.2% | 14% | 76% | 0.8122 | 0.312 |
| `w054_r140_c140` | 8.3% | 32% | 28% | 0.4069 | 0.1018 |
| `w054_r100_c100` | 4.2% | 53% | 10% | 0.3931 | 0.05 |
| `w053_r100_c060` | 4.1% | 80% | 6% | 0.4465 | 0.0556 |
| `w053_r100_c140` | 1.1% | 29% | 5% | 0.5083 | 0.0394 |

The other two, `w053_r020_c180` and `w053_r060_c180`, reach none of it.

## Why: size is no longer the limit, the sheet is

- **They jump.** Before any comparison, I found that no two of the nine keep to one sheet together, and that 15 of the 36 pairs share a sheet
  in one part and lie on different sheets in another. The chosen surface is on the winners' sheet for 32% of the zone beside it and off it for the rest.
- **Most of the zone has a surface beside it, on the wrong sheet.** Taking all nine together, 42% of the zone is on some surface, 48% is beside at least one but
  on none, and 10% is beside none. Our nine windings have 51% on some surface.
- **Where a surface is on the right sheet, the read is good but not much better than ours.** On the cells both reach, the two best read r 0.8424 and
  0.823, against 0.7825 and 0.7881 for our windings. All nine together read worse than ours on shared cells (0.6755 against 0.7214).

In the image, the chosen surface fills only the strip along the bottom of the zone. A few marks there match the winners' map, and I cannot read a
letter in it.

## Two things found afterwards

Not registered, and measured with the winners' surface in hand (`posthoc_atlas_traces.py`, record
`reports/first_letters_0358_winding_surface_posthoc.json`).

- **One surface crosses the damage, on what looks like the neighbouring sheet.** `w053_r100_c060` lies beside 82% of the zone, and 93% of that is on one side of the
  winners' sheet by more than 4 voxels (median 10, about one sheet). Finding 153's trace did not get past the torn fold. The spread, 5 to
  20 voxels, does not rule out a change of sheet on the way.
- **My skip rule left out the best starts.** Four of the 23 starts lay on the winners' sheet. Three of them were skipped, because `w053_r060_c140`
  passed within 4 voxels of them. I had written "its sheet is done", but that surface covers only 14% of the zone, and spent the rest of
  its cubes elsewhere.

So this run says little about what the model does from a start on the right sheet. The fourth such start sits just past the edge of the
winners' surface, and its surface is on their sheet for only 5% of the zone beside it.

## Predictions

1. The verdict: as above.
2. That the best surface would reach more of the zone than finding 153's 7.2% (about 80%): it did, 15.4%.
3. That it would lie on the winners' sheet for at least half of the zone beside it (about 55%, and about 35% once I had seen the pairs): it did not, 32%.
4. That all surfaces together would score above our nine windings (about 40%): they did not, 0.3599 against 0.4639.

## What follows

The registration says what to do in this case, jumps or other sheets: **the model does not solve this place, and we stop here with it.**
I am keeping to that. The two later findings are a reason to ask one more question, not a result: does a surface started on the winners' sheet
hold it across the zone? That start would be chosen with the answer in hand, so it could only show what the grower can do. It would not
give a method for an eligible scroll.

## What this does and does not say

- **One place on one scroll, at villa's default settings.** The sheets here are torn and folded, and lie close together.
- **Agreement is with the winners' surface and map,** which are not proof of the true sheet.
- **The training list is not published.** No public label lies on the winners' sheet in their zone.
- **The model's repository states no licence.** Only numbers leave this machine.
