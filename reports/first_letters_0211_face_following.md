Following the papyrus's edge makes our read worse, not better, where PHerc. 211's prize was won (2026-12-25)

Finding 157. Finding 156 moved our fit's windings onto the nearest air-to-papyrus edge in the CT, and that read PHerc. 0358's letters better. It was exploratory. This is the
registered test of the same frozen method at a place whose answer key was not made that way: `docs/preregistration/2026-12-25_first_letters_0211_face_following.md`
(commit `511ee995`, pushed before any new surface was flattened, rendered, read or compared with the winner's). Record: `reports/first_letters_0211_face_following.json`.
The surfaces, renders and maps stay on this machine.

**Verdict: `FOLLOWING_HURTS`.** I had given that about 15%. All checks passed, and finding 124's r came out again.

| Z: r with the winner's map over all of their text, unreached counting as blank | |
|---|---|
| the winner's surface, our render | 0.9745 |
| halfway | 0.8707 |
| our four windings | 0.7669 |
| **the same four windings, moved onto the edge** | **0.7038** |

The change is −0.0631 (95% interval −0.0815 to −0.0440). The rule needed −0.05 or worse with the interval below 0. The controls are 0.0992 (slid by 64 pixels) and −0.0584 (reversed planes).

**So, as registered, the method is not used, and no eligible band is read again on the strength of finding 156.**

## Described

| | ours | on the edge |
|---|---|---|
| share of the text reached | 0.8309 | 0.7430 |
| share within 2 voxels | 0.4445 | 0.3045 |
| r where it reaches | 0.8200 | 0.8018 |
| r on the 70% that both reach | 0.8365 | 0.8059 |

- **It loses more than it finds.** 13.1% of the text is reached only by our surfaces, and 4.3% only by the new ones.
- **Every winding gets worse.** Each of the four has fewer of the winner's nodes within 2 voxels, and a lower r, than our own surface of the same winding.
- **The method still does what it was built to do.** On w035, its share within 2 voxels is 0.2518, against 0.0895 when it follows the other face of the sheet, and 0.1466 and 0.2073 from starts
  8 voxels further out and in. The edge is real. Our own surface is simply closer, at 0.3210.
- **In the image,** the two maps show mostly the same letters. The new one has more gaps, most of all at the right of the first two rows.

## Why (measured after the verdict, and changing nothing)

`posthoc_offsets.py` asks whether the new surfaces left the sheet or lie beside it.

| winding | offset from the winner's sheet, ours | on the edge | scatter, ours | on the edge | within 2 voxels, each offset taken off: ours | on the edge |
|---|---|---|---|---|---|---|
| w033 | −0.85 | −1.78 | 2.10 | 2.08 | 0.2915 | 0.2923 |
| w034 | −1.10 | −1.90 | 3.68 | 2.61 | 0.2860 | 0.3513 |
| w035 | −0.97 | −1.74 | 2.73 | 2.58 | 0.3510 | 0.3461 |
| w036 | 0.17 | −1.06 | 3.76 | 3.70 | 0.1865 | 0.1661 |

(Voxels along the winner's normal, minus being towards the scroll's axis. Scatter is the distance between the quartiles.)

- **They mostly lie beside it.** The new surfaces are 0.8 to 1.2 voxels further in than ours. With each surface's constant offset taken off, the two are about even: one winding clearly better, one a little worse, two the same.
- **There was little scatter to remove here.** At PHerc. 0358 the method cut w053's scatter from 4.37 to 1.63 voxels, and only about a quarter of what it gained within 2 voxels was a constant offset. So finding
  156's gain was mostly real there. Here our surfaces were already tight.
- **What I got wrong.** I had measured this offset before registering and called it harmless, because Studio's r hardly changes over one layer. I did not count two other things: the score drops
  any place more than 4 voxels off, and our surfaces were already about a voxel further in than the winner's, so the two add up.
- **Would correcting the depth rescue it?** I think it would bring about a tie, not the gain the test asked for (moderate confidence, from the table above). It was not read again.

## Predictions

1. `FOLLOWING_NOT_SHOWN`, about 60%: wrong.
2. A gain above 0, about 60%: wrong.
3. That the new surfaces would reach more of the text, about 55%: wrong, 74.3% against 83.1%.
4. Each control below 0.2 in size, about 90%: held.

## What it means

- **Two known places now disagree.** The method helped where our surfaces scatter widely around the sheet, and hurt where they do not. Two places cannot show that this is the reason.
- **If it is taken up again,** the question is whether that scatter can be seen without an answer key, so that the method is used only where it is needed. That needs a third known place and its own registration.
- Our own snapped surfaces remain what we read with.

## Limits

- One place on one scroll, four windings chosen by the answer, and one reader.
- The winner's surface is where Studio showed letters after editing by hand. It is not a measurement of where the papyrus is, so "closer to it" means closer to a surface that reads well.
- Our maps were made with Studio at batch 32 and the new ones at batch 8. On one of our own inputs the two differ by at most 0.0031.

## Cost

About 28 minutes for the read, beside the training loop: flattening 6 min 57 s, rendering 7 min 34 s, Studio 11 min 59 s, the rest under 2 minutes. Before it, a cut took 12 to 44 seconds a winding.

Scripts, in `repro/first_letters/face_follow/`: `run_0211.sh`, `face_follow.py`, `compare_0211.py`, `geometry_0211.py`, `posthoc_offsets.py`. Tests: `tests/test_first_letters_0211_face_following.py`,
`tests/test_first_letters_0211_face_following_report.py`.
