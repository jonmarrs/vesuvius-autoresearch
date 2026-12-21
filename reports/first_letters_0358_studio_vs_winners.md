Where PHerc. 0358's letters were found, Studio's map of our band read put ink where the winners' reader did (r 0.55), and the look-first order ranked the place 19th of 886 windows: inside the first 5%, outside the first ten that our look page shows (2026-12-20)

Finding 149, the registered consequence of finding 148's `READ_REACHED_PART`. Finding 148 found that our PHerc. 0358
band read (finding 126) reached part of the face on which the Greek Library Team found the awarded letters. This
finding asks two things:

1. **Ink.** Over the zone cells our read windings carry, does Studio's map agree with the winners' Reader V3 map?
2. **Look-first.** Where did our glyph order, which the look-first page shows, rank the windows holding the place?

Registered before any ink value was compared and before any rank of a place window was read:
`docs/preregistration/2026-12-20_first_letters_0358_studio_vs_winners.md` (commit `2c46827a`). Record:
`reports/first_letters_0358_studio_vs_winners.json`. Scripts: `repro/first_letters/pherc0358_winner/studio_vs_winners.py`
(as registered) and `posthoc_image.py` (after the verdicts). It ran once, on the CPU, in 4 min 5 s.

**Licences and what stays here.**
- **Studio's maps:** CC BY-NC 4.0.
- **The winners' maps:** MIT, from github.com/l-pommeret/PHerc0358-first-letters at `30375c2e`.
- **On this machine:** the maps and both images. This report carries numbers.

**Verdicts: `STUDIO_AGREES` and `TRIAGE_RANKS_THE_TEXT_HIGH`.** I predicted `STUDIO_DISAGREES` and
`TRIAGE_MISSES_THE_TEXT`; both predictions failed. Finding 148's reproduction check passed, and so did the chart
check: X5c's grid at 4 pixels a node, every zone node's pixel on the winners' surface.

## Question 1: Studio's map against the winners' map

**The cells.** Each node of X5c in the zone (281,373, 4 voxels apart) took the nearest 4 × 4-pixel cell of our read
windings within 4 voxels (finding 110's transfer).
- **Compared:** 135,041 cells (48.0% of the zone).
- **Transfer distance:** median 2.43 voxels, 95th percentile 3.81.
- **Where they came from:** nine windings, mostly w053 (59,429 cells) and w054 (40,363).

**Theirs** is `cons_rv3tta`: the map of their submitted images, Reader V3, the mean of four passes. **Ours** is
Studio's map from finding 126, unchanged. Both had their broad background taken off (sigma 64 voxels).

| | value |
|---|---|
| **r, Studio's carried map against the winners' map** | **0.5478** |
| control: carried map slid 64 voxels, largest absolute of four | 0.1244 (left; down 0.0707, up 0.0406, right 0.0493) |
| control: the winners' reversed-depth map (`cons_rv3tta_FORWARD`) against ours | 0.0199 |
| lines | `STUDIO_AGREES` at r ≥ 0.30 and ≥ 2 × each control |

r is 4.4 times the larger control.

### Described, not deciding

**Agreement:**
- **Overlap** (finding 120's Dice of their 12,127 ink cells, p ≥ 0.5, against as many of our strongest cells):
  0.4859, against at most 0.2688 slid.
- **r with the background left in:** 0.6193.
- **Their own map against their reversed control:** 0.0264.

**By where the cells are:**

| | cells | r |
|---|---|---|
| sign boxes, row 2 (the line they read) | 19,540 | 0.7054 |
| sign boxes, row 3 | 12,705 | 0.6487 |
| sign boxes, row 4 | 8,923 | 0.6008 |
| all sign boxes | 41,168 | 0.669 |
| outside the sign boxes | 93,873 | 0.4294 |

| giving winding | cells | r |
|---|---|---|
| w054 | 40,363 | 0.6078 |
| w053 | 59,429 | 0.5459 |
| w055 | 19,455 | 0.4848 |
| w052 | 9,353 | 0.4678 |
| w056 | 4,901 | 0.0554 |
| w051, w057, w058, w059 | 580, 782, 154, 24 | under 1,000 cells, not computed |

**Against each of the winners' other published maps.** Studio's carried map matches every map read in depth order,
and none read in reversed order:

| their maps | r with ours |
|---|---|
| Reader V3, single passes, depth order (depths 0, ±2, ±4, and turned 90°) | 0.4976 to 0.5478 |
| the other three readers, depth order (trace, tube, u3d) | 0.4951 to 0.5249 |
| `geo4` (geometric mean of four readers) | 0.5621 |
| `min5_rv3` | 0.5072 |
| the same readers on reversed planes (`_forward`) | −0.0039 to 0.0419 |
| Reader V3 on shuffled planes | 0.1414 |

**Where their face sits in our render.** Along our render normal, at the carried cells, the winners' face is at
−3.68 / −2.35 / −0.97 / 0.76 / 3.09 voxels (5th / 25th / 50th / 75th / 95th percentile). So it falls near Studio's
plane 9 of 0 to 15, and 99.7% of the cells fall within Studio's planes.

## Question 2: the look-first rank

Sixteen windows hold the place (at least 1,000 carried cells), all 16 scored:
- w052: five windows;
- w053: five windows;
- w054, w055, w056: two each.

| | value |
|---|---|
| **best place window: w053 at x0 1300** | **rank 19 of 886** (glyph 13.109) |
| lines | first 10 → `TRIAGE_FINDS_THE_TEXT`; first 45 (5%) → `TRIAGE_RANKS_THE_TEXT_HIGH` |
| next place windows | w053 x0 0 (29), w054 x0 1300 (32), w054 x0 0 (46), w056 x0 1300 (51), w052 x0 6900 (75) |
| the place windings' ranks by their best window | w053 12, w054 20, w056 30, w052 39, w055 57 (of 111) |
| the row score's rank of the best place window (described) | 11 of 886 |
| the glyph scores of the band | median 10.402, 90th percentile 12.02, 99th 13.603, max 14.062 |
| look-first file's order is the glyph order | yes |

**Against chance.** With 16 place windows among 886, a random order would put one in the first 10 with probability
0.167 and in the first 45 with 0.569, if the windows were independent. They overlap in five groups, so the real
chance is lower. Rank 19 is a better rank than a random order's median for the best of 16, but the band's own
scores are close together near the top: rank 19 is 0.95 below the maximum.

The 18 windows above the place lie on w047, w058, w061, w062, w063, w073, w094, w095, w098, w115 and w122. w058 is
the only one of these that touches the place (154 cells). I did not look at any of them: the registration opened only
the zone's box.

## Predictions

1. **`STUDIO_DISAGREES`: did not hold.** Studio agrees with their map at 0.55, close to finding 120's 0.63 for
   Reader V3 against Studio on PHerc. 211's own surface.
   - I had expected the 4-voxel cells and the 2 to 4 voxels between the two surfaces to blur faint strokes below
     agreement. They did not.
2. **`TRIAGE_MISSES_THE_TEXT`: did not hold.** The best place window is 19th, inside the 5% line (45) and outside
   the first ten.
3. **r on the sign boxes exceeds r outside them by at least 0.05: held** (0.669 against 0.4294). Agreement is
   highest where the letters are.

## Post hoc, not registered: the images

**The registered image** (`studio_vs_winners.png`, on this machine) shows both maps without their background. Every
cell we did not carry is black there, and the shared black mask is most of what the eye sees. It cannot show
letters.

**A second image** (`posthoc_tone.png`, `posthoc_image.py`), cropped to the zone's box like the first, shows three
panels:
- Studio's raw carried map, toned to match the winners' map by quantile (0.0588 to 0.8631);
- the winners' map on the same cells, in their published tone (0.20 to 0.70);
- the winners' map over the whole zone.

**What I see:**
- **The winners' map:** clear letter forms on rows 2, 3 and 4.
- **Studio's map:** dark over most letter positions of the read line, and over the strokes at the left and middle
  of row 4. It is also dark over blank papyrus in the right half of the zone, with a regular checked texture there.
- **Legibility:** I cannot recognise a letter in Studio's panel by itself.

This is a carried view at 4 voxels a cell; Studio's own map of w053 at 1 voxel a pixel was not opened.

## After the record, post hoc: the place on the look page's own pixels

Finding 149's images were on X5c's grid at 4 voxels a cell. The owner's look is at the look page's own pixels, so I
drew the place there (`posthoc_example.py`, after the record was written, not registered). This opened the three
windows of PHerc. 0358's look-first order that hold the place and rank in the first 5%. PHerc. 358 is awarded, so
viewing is allowed; the images stay on this machine (`FL_ROOT/pherc0358_winner_f149/example/example.html`).

- **What the page draws:** the look page draws ink bright on dark.
- **Self-check:** at every place cell, the image's 4 × 4 block follows Studio's value exactly (Spearman 1.0 in
  magnitude), so the cells land on their own pixels.

| rank | winding, x0 | place cells | place's share of the window's surface | its share of the window's brightest 5% | text lines, above horizontal | pixels a voxel |
|---|---|---|---|---|---|---|
| 19 | w053, 1300 | 11,055 | 0.0275 | 0.0311 | 31.5° | 1.21 |
| 29 | w053, 0 | 14,671 | 0.0585 | 0.0500 | 16.7° | 1.01 |
| 32 | w054, 1300 | 30,239 | 0.0759 | 0.1900 | 24.5° | 1.04 |

The text-line angle is the direction of the winners' chart rows in our reading image, from one affine fit per window.
The fits leave 96 to 151 pixels RMS, because the surface curves, so the angles are rough.

**What I see:**
- **The place does not stand out.** In each window the place takes the right third. Studio draws the same kind of
  thick bright blobs across the whole window, inside and outside it. On w053's two windows the brightest pixels fall
  in the place no more often than its area predicts (1.13 and 0.85 times). On w054's window they fall there 2.5 times
  as often.
- **Told where to look, the strokes are there.** At full resolution in w054's window, Studio's two largest bright
  blobs in the place sit on the first two strokes of the line the winners read. The curved letters after them are
  not resolved.
- **The lines are tilted.** The text runs at 17° to 32° to the image's rows. The reading orientation turns each image
  by the fit's angle and height, not by the writing.
- **No letter:** I cannot recognise a letter in any of the three windows.

This changes point 1 below. On the look page's own pixels this hit looks like the texture around it. A person who did
not know where the letters were would very likely not have found them here, even at rank 19.

## What this means

At the one place where letters were later found on a scroll we read, our pipeline did three things:
- the geometry reached it (finding 148);
- Studio drew ink where the winning reader drew it, at r 0.55, and highest on the letters (0.67 on the sign boxes,
  0.71 on the read line);
- the look-first order put the place 19th of 886.

These calibrate the owner's look in three ways:

1. **A band read like ours can carry real text.** Read with Studio, it carries it into the right places, at a
   strength the triage ranks in the band's top 2.1%. On the page, though, it looks like texture (above). So a blank
   look at a band still says little.
2. **The look page shows each band's first ten windows; this place was 19th.** A look at the first ten of PHerc.
   0358 would have missed it. The first 5% (45 windows here) would have held it, as would a ranking by row score
   (11th). At finding 138's PHerc. 211 control the first ten were enough (rank 2 of 467); on PHerc. 0358 they were not.
3. **Agreement is not legibility.** Studio's ink is in the right places, and no letter is legible in it, either in
   the carried view or on the look page's own pixels (post hoc, above). This differs from PHerc. 211, where Studio
   on our fit drew the winner's letters (finding 124). There the winner's reader was Studio. Here it is Reader V3,
   whose map of this place shows letters.

What it does not show:
- that a person looking at our page for PHerc. 0358 would have read a letter;
- that the six eligible bands' fits lie on written faces;
- that the triage ranks text this high on other scrolls (two places now: PHerc. 211 rank 2, PHerc. 0358 rank 19).

## Next

The registered consequence applies: the owner's look at the six eligible bands is the campaign's next step, and
the image of this place goes to the owner as the example of what to look for. That image is the post hoc page above,
`example.html`, on this machine. It shows that a hit on our page can look like texture.

Two changes follow, each needing the owner's decision:
- **Show more of each band:** the first 5% of each band's windows, not the first ten. That is about 45 a band, a
  much longer look, and its value is limited if a hit looks like texture.
- **Read the place with Reader V3:** the reader whose map of this place shows letters, run on our render (it ran on
  PHerc. 211's in finding 120). If it draws letters here on our geometry, the six bands could be read with it too.
  That needs its own registration.
