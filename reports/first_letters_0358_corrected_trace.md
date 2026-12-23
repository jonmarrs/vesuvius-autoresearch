A trace of PHerc. 0358 corrected by eye does not help: it reaches 7% of the winners' letter zone, and scores what the same trace scores uncorrected (2026-12-23)

Finding 153. At PHerc. 0358's letters our surface is what costs us (finding 151), and villa's tracers jump sheets when left
alone (finding 152). This asked whether watching the trace in CT sections, and pulling it back when it leaves its sheet,
closes the gap. Claude did the watching.

Registered before anything was traced near the letters:
`docs/preregistration/2026-12-22_first_letters_0358_corrected_trace.md` (commit `0da41522`). The trace was frozen, with its log, notes
and hashes, before any reach or score (commit `78dd79ed`). Record: `reports/first_letters_0358_corrected_trace.json`. The maps
stay on this machine.

**Verdict: `TRACE_DOES_NOT_HELP`,** the outcome I thought most likely (about 55%). All checks passed.

| Z: r with the winners' map over their whole zone, unreached counting as blank | |
|---|---|
| the winners' surface | 0.9502 |
| halfway | 0.707 |
| our nine windings | 0.4639 |
| **the corrected trace** | **0.2832** |
| the same trace, uncorrected | 0.2832 |

The gain over our windings is −0.1807 (95% interval −0.3244 to −0.0781). The largest control is 0.1093.

## The corrections added nothing

| | corrected | uncorrected |
|---|---|---|
| zone reached | 7.2% | 12.0% |
| r where it reaches | 0.7977 | 0.7093 |
| **r on the 17,341 cells both reach** | **0.8012** | **0.8375** |

The equal Z is a coincidence (0.283229 and 0.283223, from different pages and maps). The corrected trace is smaller, because I left out what
I could not vouch for, and reads better over what remains. On the same cells the uncorrected trace reads better.

## Why: right where sheets are apart, wrong at the creases

After the freeze, each corrected place was graded against the winners' surface where that surface lies alongside: 54 of 74
places. "Closer" and "further" mean by more than 2 voxels.

| round | closer | same | further | median distance before → after, voxels |
|---|---|---|---|---|
| 2 | 0 | 3 | 7 | 4.0 → 10.9 |
| 3 | 0 | 0 | 5 | 4.5 → 16.8 |
| 5 | 3 | 0 | 0 | 8.9 → 1.4 |
| 6, second pass | 7 | 0 | 0 | 11.8 → 0.9 |
| 7, first pass | 10 | 1 | 0 | 9.5 → 1.8 |
| 8, last pass | 0 | 2 | 6 | 4.0 → 7.6 |
| the other three passes | 4 | 4 | 2 | |
| **all** | **24** | **10** | **20** | |

- **Right:** all 17 graded places along the left edge in rounds 5 to 7. The sheets there have open gaps between them, and the
  trace had slipped onto a neighbour. It went from about 10 voxels off the winners' surface to about 1.
- **Wrong:** all 9 graded places at the crease in rounds 2 and 3. I read three neighbouring sheets as stepping down together by
  about 22 voxels, saw what looked like the steep limbs joining them, and took that as strong evidence. The trace had been
  within about 5 voxels of the winners' surface. I moved it 10 to 21 voxels off.

Which readings to trust was not visible to me at the time. My notes call the crease as confidently as the left edge.

## Most of the zone was never beside the trace

- **73% of the zone does not lie beside the trace at all.** 70% of that is nearest to the trace's left edge. The start, in the
  middle of our winding's two high-ranked windows, sits at one end of the letters, and the rest is past the torn, folded papyrus I
  left out.
- **Where the kept part lies beside the zone, it is on the winners' sheet:** 71% within 4 voxels, median 2.4. So the start was
  on the right sheet, which I had given about 45%.

So this run was limited by crossing the damage, not by choosing among neighbouring sheets.

## What it took

One trace: 8 rounds, 9 passes, 74 places, 352 points and 38 looks, in 1 hour 2 minutes. Of 18,769 nodes grown, 6,177 were kept.

**Predictions.** The verdict, as above. That the trace would reach a tenth of the zone (about 50%): it did not. That it
would lie on the winners' sheet for more of the zone beside it than its twin (about 65%): it did, 64% against 22%, but
because of what was left out and not because of the points.

## Deviations

As recorded in the registration:
- the prediction's outlines were also read as numbers and as a map;
- one cut-out cost most of a round;
- some columns were looked at up to 8 nodes apart, and rows below the fold were not looked at late on;
- **the second trace was not made.** Its start turned out to lie on the first trace's sheet, 0.5 voxels from it. The plan should have
  checked that.

## What this does and does not say

- **One place, one trace, one corrector.** It does not show that an expert would fail here. The winners' surface is itself
  corrected.
- **The grades are against the winners' surface,** which is not proof of the true sheet. At the crease the reader's agreement
  points the same way as the grades.
- **For our eligible bands:** correcting a trace is worth trying where sheets have open gaps, and not at creases on this kind of
  evidence. A person would have to do it, because those scrolls' images are not for me to view.
