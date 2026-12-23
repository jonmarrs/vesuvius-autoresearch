On PHerc. 0358, villa's automatic tracers jump between sheets or stop short: the pilot for a local trace of the winners' letters missed its mark, and the run was not registered (2026-12-22)

Finding 151 showed that at PHerc. 0358's letters our surface is what costs us. The next question was whether villa's own
tracers, started from our windings in the windows the look-first order ranks high, give a better surface there without
any hand correction. The owner approved the experiment on 2026-12-22. This is its pilot, finding 152.

**The run was not made.** No window near the letters was traced, and nothing here is scored against the winners' map
except the known-answer check. The pilot used one window far from the letters, `w029:1300`.

Record: `reports/first_letters_0358_local_trace_pilot.json`, written by
`repro/first_letters/pherc0358_winner/trace_pilot.py`. The tracers are villa's at commit `75c79ac5f`
(`Dockerfile.tracer`), on the published surface prediction and its normal grids. All surfaces stay on this machine.

## What was tried

| design | largest surface, million square voxels | one sheet? |
|---|---|---|
| one long trace per seed, 100 generations | 39,204 nodes each | two on one winding agree within 2 voxels on 18% |
| patches of 20 generations, joined, 4 rounds | 4.24 | no: the worst pair lies a sheet apart on 28% of what it shares |
| the same with stricter agreement (5/2 and 10/2) | not compared | no: 28% again |
| the same with a patch filter, from the first seeds | 0.53 | too small to say; stopped after its first round |
| patches of 11 generations, seeds about four times as many, filter, 4 rounds | 1.79 | yes, where two can be compared |

"Joined" is villa's documented method: many short patches (`vc_grow_seg_from_seed`), then a surface grown where they
agree (`vc_grow_seg_from_segments`), then new seeds from that surface.

**The mark for the last design** was set before its result, in the working notes and not in a registration: a surface of
at least 2.5 million square voxels, and no two surfaces that share a sheet in one place and part in another. The
winners' zone is 4 cm², about 4.5 million. The largest surface grew 1.18, 1.54, 1.79, 1.79 over the four rounds. The
tool's own estimate, which also counts the rim, ends at 2.27. It misses on size and had stopped growing.

## Why the first joined surfaces looked right and were not

Their area grew every round and most of their nodes lay on the prediction. Neither shows a jump, because the next sheet
is also on the prediction. Comparing the surfaces with each other does: after four rounds the worst pair coincides on 69%
of its shared area and lies more than 10 voxels apart on 28%, on the same turn of the scroll.

The patches carry the jumps. Of 310, 303 are in at least one pair that touches in one place and parts in another.

## The filter works, and it costs reach

`trace_filter.py` leaves out patches until no such pair is left. To test it, the 310 patches were split at random into
halves, three times, and each half was filtered and joined by itself.

| pairs of surfaces from separate halves | filtered | unfiltered |
|---|---|---|
| on one sheet all along | 17 | 3 |
| partly on one sheet, partly apart | **0** | **39** |
| neither: mostly on different sheets, or on one with small departures | 14 | 6 |

It keeps 107 of the 310 patches, and 35% of the area traced. Patches cut back to 10 rings from their seed conflict less
(17% of pairs, against 36%) and keep 77%, which is why the last design uses short patches. Its surfaces are consistent
and stop in pieces.

**Consistent is not correct.** A jump that every patch makes passes the filter. Only a reference surface can show that,
and the pilot window has none.

## Would the letters' place be easier?

Probably not (moderate confidence). Along the normals of our windings, the gap from one predicted sheet to the next is:

| window | median gap, voxels | gaps of 3 voxels or less |
|---|---|---|
| `w029:1300` (pilot) | 8 | 4% |
| `w053:0` (letters) | 9 | 7% |
| `w053:1300` (letters) | 9 | 7% |
| `w054:1300` (letters) | 9 | 6% |

The place has one advantage: two of its windows lie side by side on one winding, so a surface there could grow wider.

## What was checked and is ready

- **The page pipeline.** The winners' own surface, laid out, rendered and read as a trace would have been, scores 0.90
  over the whole zone. Read directly it scores 0.9502, our nine windings score 0.4639, and halfway is 0.707. So a good
  surface would have been recognised.
- **villa's joining tool can run without end.** On some starts it grows and drops the same edge until memory runs out.
  `run_consensus.sh` stops it at 5000 steps.

## What this does and does not say

- **It is a pilot on one window of one scroll,** and its designs were changed after looking at results. It is not a
  registered test, and it does not show that local tracing fails at the letters.
- **It says nothing about tracing with a person correcting it.** The winners' surface was corrected by its authors for
  this place.
- **Why the filtered surfaces stop was not measured.** That they stop where sheets touch is a guess.

## Recommendation

Do not make the run in this form. It would trace 867 seeds before its first join, about two hours, and then its rounds,
the render and the reader. I put the chance of reaching the halfway line under 5%, and a miss would not say whether
the tracer, the seeds or the filter was at fault. `run_local_trace.sh` holds the run as it stood, if it is wanted.

What the winners had and this does not is correction by hand. Tracing one high-ranked window in VC3D, with a person
stopping the jumps, is the version most likely to work, and it needs the owner's time.
