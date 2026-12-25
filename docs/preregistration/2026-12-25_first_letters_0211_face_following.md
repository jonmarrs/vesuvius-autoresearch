# Pre-registration: does following the papyrus's edge from our own fit read the text better at PHerc. 211's winner place too?

**Written 2026-12-25, before any of the new surfaces was compared with the winner's surface, flattened, rendered or read.** Finding 157.

PHerc. 211's First Letters prize was awarded on 2026-11-15, so the place is a positive control and may be viewed.
Studio's weights and outputs are CC BY-NC 4.0 and stay on this machine.

## The question

Finding 156 moved our fit's windings onto the nearest air-to-papyrus edge in the CT, as one unbroken surface each. At
PHerc. 0358's letters that raised our score Z from 0.4639 to 0.5974. It was exploratory: the idea and the answer key both came from the
winners of that place, whose own surface was fitted to the same edge, and it took a second read. **Does the same method, frozen, also raise the
score at a place whose answer key was not made that way?**

If yes, it is a candidate for re-reading the bands of the scrolls that are still eligible, which costs days of machine time. If no, it is not.

**Why PHerc. 211.** It is another scroll, read by another reader (Studio) on another team's surface. That surface came from a villa spiral fit and
was edited by hand in VC3D; its records name no step that snaps it to a CT edge. We have our own fit there (finding 119), our own read of it with the same
reader (finding 124, r 0.8247), and Studio's map of the winner's surface on our render (0.9745).

**It is a harder place to show a gain than PHerc. 0358.** Our windings already reach 83% of the text there, against 48%.

## What is frozen

`repro/first_letters/face_follow/face_follow.py`, with every constant as in finding 156: nodes about 8 voxels apart, heights up to 16 voxels either way,
neighbours at most 4 voxels apart, 0.3 a voxel between neighbours, 0.05 a voxel from the fit, edge distances capped at 4.

**One thing must depend on the scan: the two brightness levels.** The rule was fixed from PHerc. 0358 alone, before any PHerc. 211 profile was looked at. AIR is the
first level above the darker class of Otsu's split, over the profiles of the four windings together, and PAPYRUS is 8 above it. On PHerc. 0358 the rule gives
92 and 100 exactly, the levels finding 156 used. On PHerc. 211 it gives **93 and 101**.

**The depth Studio reads is not adjusted.** It reads the same 16 layers as in finding 124, around the new surface. The new surfaces lie on the papyrus's
edge and our snapped ones on villa's predicted sheet, and these could differ. They hardly do: villa's sheet lies a median 0.78 voxels further out (quartiles −0.85 and 2.35), over the 76% of nodes
where the two are within 6 voxels of each other. Finding 135 measured that a shift of one layer changes r by at most 0.0103.

## Reachability, checked before this was written

- **The four surfaces exist.** Each covers the whole band (70,996 to 77,287 nodes), and 69% to 73% of its nodes lie on an edge (71% to 80% at PHerc. 0358). No two neighbours
  differ by more than 4 voxels, and at most 0.4% of nodes sit at the 16-voxel limit. The median move is 2 voxels for w033 and w035, and 6 for w034 and w036.
- **They leave our sheet in places.** Of the nodes of w033 and w035, 86% and 88% stay within 6 voxels of our snapped surface; of w034 and w036, 73% and 60%. Finding 119 had
  found those two lying mostly between predicted sheets.
- **Whole windings, not a cut-out.** At PHerc. 0358 the surfaces were made only within 60 voxels of the winners' sheet. Here they follow each winding through the whole band.
- **The scorer reproduces finding 124.** On our own arm it gives r 0.8247 again.
- **Studio beside the training loop.** At batch 8 it uses 4.6 GB of GPU memory. On finding 124's w035 input it gives the map saved at batch 32 to
  within 0.0031 (r above 0.9999999).

## The two arms

| arm | windings | surface | read by |
|---|---|---|---|
| ours (finding 124) | w033, w034, w035, w036 of finding 119's fit | snapped to villa's prediction, flattened | Studio, finding 124's maps |
| new | the same four raw windings | moved onto the CT's edge, flattened the same way | Studio, the same command at batch 8 |

The four windings were chosen in finding 121 as the raw windings nearest the winner's surface, so the choice uses the answer, equally for both arms.

## The registered number and the verdict

**Z is finding 152's score:** Pearson r with the winner's map over every cell of the winner's mask, after finding 118's background removal, a cell no surface reaches
within 4 voxels counting as blank. The nearest surface gives each cell. The lines were measured before this was written, from existing maps only (`before.json`):

| | Z |
|---|---|
| our own four windings | 0.7669 |
| the winner's own surface, our render, Studio | 0.9745 |
| halfway | 0.8707 |

The gain is Z(new) − Z(ours). Its 95% interval is finding 120's block bootstrap (64-cell blocks). The controls are the new map slid by 64 pixels (the largest of four
directions) and Studio on the same planes in reversed order.

| verdict | rule |
|---|---|
| `FOLLOWING_HELPS` | gain at least 0.05, the interval above 0, and Z at least twice each control |
| `FOLLOWING_HURTS` | gain at most −0.05 and the interval below 0 |
| `FOLLOWING_NOT_SHOWN` | anything else |
| `DOES_NOT_RUN` | a step fails, finding 124's r or our arm's score does not come out again, or a render samples against the winner's normals |

**Why 0.05.** It is finding 152's smallest change that counts, and a quarter of the 0.21 between our surface and the winner's. Repeating our own flatten, render and read
changed r by 0.0037 (finding 131), so it is well above what repeating alone does.

**Described, deciding nothing:** for each arm the share of cells reached, the share within 2 voxels, r where it reaches, and each winding; r on the cells both reach and
on those only one reaches; and, for winding w035, the geometry of three control surfaces (the other face of the sheet, and starts 8 voxels further out and in).

## Predictions

1. **`FOLLOWING_NOT_SHOWN`, about 60%.** `FOLLOWING_HELPS` about 25%, `FOLLOWING_HURTS` about 15%. For a gain: at PHerc. 0358 it was mostly reach, and 17% of the text is unreached
   here. Against: our surfaces already lie close here, 0.05 is a quarter of all there is to gain, and where the edge is wrong the method moves a good surface off.
2. The gain is above 0: about 60%.
3. The new arm reaches more of the text than ours (83.1%): about 55%.
4. Each control is below 0.2 in size: about 90%.

## What each verdict does

- **`FOLLOWING_HELPS`:** the method is used beside our own surfaces in the next band read of an eligible scroll. That read is registered separately, and pausing
  the training loop or freeing disk for it is the owner's decision.
- **`FOLLOWING_NOT_SHOWN`:** no eligible band is read again on the strength of finding 156. What the described numbers show may suggest one further question, which would need its own
  registration.
- **`FOLLOWING_HURTS`:** the method is not used, and finding 156's report says so at its top.
- **`DOES_NOT_RUN`:** the failure is fixed and the run repeated under an amendment.

No setting is changed after the read. A second read of these surfaces, however good the reason, does not change the verdict.

## What I knew when writing this

Everything in findings 118 to 141 about this place. That includes where our windings lie against the winner's surface, that our loss there is at gaps and at seams between
windings and not in depth, and the winner's map itself. The method's constants were frozen on PHerc. 0358 before this place was considered. The new surfaces' own reports
(nodes, share on an edge, moves) and their distance from our snapped surfaces were seen. Nothing about them against the winner's was.

## Limits

1. One place on one scroll, with four windings chosen by the answer. It says nothing on how a blind read picks its surfaces.
2. The winner's map is Studio's, and the surface was edited until letters showed under Studio. Z measures agreement with that.
3. PHerc. 211 and 0358 were scanned with the same settings (9.362 µm, 113 keV). PHerc. 0800 and 0268 were not.
4. The sheets must have air between them somewhere for an edge to exist. Where two sheets touch, the method only keeps the surface smooth.

## How it is run

`repro/first_letters/face_follow/run_0211.sh surfaces` before this was committed, and `run_0211.sh read` once after it is pushed, beside the training loop. Run directory:
`pherc0211_face_follow_f157`; arm name `facefollow` in finding 119's band directory. The surfaces' SHA-256 values:

| surface | SHA-256 |
|---|---|
| `w033` | `5b1358546f5456232a336b8fcb3863db5f21949e36e6ea124a69a05e595a2c39` |
| `w034` | `ba968c55f46abee8aa11e39eacbcc42ab197c735579aeff4349ec0a279a766a9` |
| `w035` | `eaf12bdb96a092e6ee886b1338a675d012486499566abd2d4d391253a683277b` |
| `w036` | `afbdc91b41abadc96dd1ec1ad3bb5f93e9fedca94841a349c516871f1f513807` |
