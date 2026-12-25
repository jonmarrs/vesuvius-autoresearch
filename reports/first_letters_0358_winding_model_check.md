villa's winding model does not count sheets well enough at PHerc. 0358's letters to be worth a refit, by a check whose premise was partly wrong (2026-12-24)

Finding 155. villa's spiral fit is by default steered by a neural winding model, `scrollprize/winding_model_9um`: along rays cast from a
first fit, it counts how many sheets apart two points are. None of our First Letters band fits has used it. They all follow the
PHerc. 343 recipe's older setting (`dense_spacing_mode: phase`). The model needs no person, so if it helped at PHerc. 0358's letters it could
be used on a scroll that is still eligible. It is not the model of finding 154.

A refit costs hours of GPU with the training loop paused, so a cheap check came first. Its rule was written before the model was run
on this scroll (kept with the run as `PLAN_zone_check.md`, and in full in the record; it was not committed beforehand). Record:
`reports/first_letters_0358_winding_model_check.json`.

**Decision: `NO_GO`, no refit.** The rule gave it, but the rule could hardly have given anything else (below). A fairer comparison, made
after the score was seen, agrees.

## The check

The winners' sheet is one winding, so its winding number should be one number over their letter zone. From 3,769 rays through that sheet,
the model says where the sheets 1 to 12 away lie. Our fit's winding number there, less the count, estimates the number of
the winners' sheet. S is the share of rays whose estimates agree within half a winding.

| | S |
|---|---|
| our fit, on the sheet itself | 0.6989 |
| best at 6 to 12 sheets away (needed: 0.50, and 0.20 above our fit) | 0.3208 |
| best at any level | 0.6357 |

**The tool was checked first.** On 16 of villa's own published rays on PHerc. Paris 4, our version finds all 152 crossings, with the same
sheet counts and at most 0.66 voxels apart.

## What was wrong with the check

- **The premise.** I expected our fit to give the winners' sheet many winding numbers, because nine of our windings touch the zone. It
  does not: 70% of the rays lie within half a winding of one value, and 14% are more than one off.
- **So a pass was out of reach.** It needed 0.90, and at most 80% of the rays have a crossing 6 to 12 sheets away at all.
- **Some rays pointed the wrong way.** I turned them away from the scroll's axis. Where the sheet is folded, that is not the way the windings
  grow, and the count then has the wrong sign. 284 rays were affected.

## The fairer comparison (not registered)

On the same rays at each level, with those rays turned the right way, the count from any level is less steady than our fit on
the sheet. The closest is one sheet outward, 0.6896 against 0.706.

- **Where our fit is wrong, the count puts at most 34% of the rays right,** at seven sheets inward. There it also
  loses half of the rays our fit has right.
- **It cannot say whose error this is.** An estimate from k sheets away needs both the model's count and our fit to be right there.

## What it does say about our surface

Our fit is on the right winding, within half a winding, for about 70% of the zone. Half a winding is about 8 voxels, and a read needs the
sheet itself. By finding 148, the fit lies within 2 voxels of the winners' sheet on 24% of the zone, and our final surfaces on 30%. So at this
place most of what we lose is lost in the last few voxels, more than in the count of the windings.

## Limits

- One place on one scroll, with the winners' surface as the answer key. Nothing here was used in a fit.
- **A refit was not run.** It uses all rays together, and could do better than these estimates one at a time. I think it unlikely to reach the
  mark of findings 152 to 154 (Z 0.707, against 0.4639 now): about 5%.
- The model's repository states no licence. It is used for research, and only numbers leave this machine.

Scripts, in `repro/first_letters/pherc0358_winner/`: `winding_rays.py` (the model along given rays) and `winding_zone_check.py`. Tests:
`tests/test_first_letters_0358_winding_rays.py`.
