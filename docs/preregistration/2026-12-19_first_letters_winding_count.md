# Pre-registration: can a band's winding count be read from its surface prediction before fitting?

**Written 2026-12-19, first saved before 17:30 PST, before any estimate below was computed.** Finding 147 (146 was
reserved for a 3D-ink check the owner dropped on December 9). Begun on the owner's "Continue with the research and
engineering work" of 2026-12-19, after I listed this as the machine-side option with the most bearing on the First
Letters campaign. Geometry only: no CT, ink, render or image is read; no GPU; no download.

## The question

villa's spiral fit writes windings out to index 130 whatever the scroll's size. On our bands that was too many four
times: the papyrus ended near winding 80 (PHerc. 0826), 100 to 105 (0257), 110 (0813) and 110 to 115 (0125), and
Studio spent hours reading windings past it. On PHerc. 0191 the papyrus ran past the last winding. villa already
takes a per-scroll `num_windings` in the scroll spec (`spiral-fitting/fit_session.py`), which becomes the outer
winding index. So far each new scroll has needed a first fit at the default to learn it.

**At a band's middle slice, does the number of predicted-sheet runs along rays from the axis (median over 360 rays),
computed from the distance field the fit is prepared from and nothing else, match the fit's index of the outermost
predicted sheet to within 10 windings?** Ten is villa's default `shell_outer_winding_margin`.

## What was seen before this was written

- The band reports' statements on where the papyrus ends, quoted above, and that PHerc. 0800's outermost read
  winding has a median of 19 sheet runs beyond it (finding 133).
- In the committed `outer_sheets.py` records, two values: winding 50 has a median of 54 sheet runs beyond it on
  PHerc. 0813 and 51 on PHerc. 0125. The other recorded values were not looked at.
- The shapes of three distance fields (PHerc. 0125, 0826 and 343), to check that they open.
- `winding_count.py` was run only on the synthetic rings in `tests/test_first_letters_winding_count.py`.

No estimate has been computed for any scroll.

## Inputs

All under `FL_ROOT=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters`, kept from the band fits. Each
band's distance field is `work/surf_sdt/<scroll>_surf_sdt.ome.zarr` (level 1), its axis `dataset/umbilicus.json`
(the axis its fit used), its fit `work/fit_full/<date>_<scroll>_slice-<z0>-<z1>_0-patch/meshes/fitted`, windings
`w010` to `w129`, the raw fitted windings, not snapped or spliced. The middle slice is (z0 + z1) / 2.

| scroll | band z | middle slice | axis | axis SHA-256 |
|---|---|---|---|---|
| PHerc. 0125 | 10250–11750 | 11000 | published | `51093ffdcb28f6bac606ba582994e1ce6978152ae9852235dd8cef0818407d36` |
| PHerc. 0191 | 10250–11750 | 11000 | `vc_gen_umbilicus` estimate | `98270e624d035ebfdfe3f5d96b72b39fc6fb85733444419b07ef76ebca100b5f` |
| PHerc. 0211 | 10250–11750 | 11000 | published | `b6da51b5e37a68aa3ac80c03a60d168480bf9a10a9bd48ec7126b25e2e3f6824` |
| PHerc. 0257 | 10250–11750 | 11000 | `vc_gen_umbilicus` estimate | `0d181aed803505fe30425482bc9ad4a0075db981e1e5536a995f264eb610f372` |
| PHerc. 0800 | 10250–11750 | 11000 | published | `b23e1b009ad915523b12cd00329db1a7a4e472e2f1ecc72e57c3805056e933ba` |
| PHerc. 0813 | 9996–11496 | 10746 | published | `aef3351569472bf4f3bc623631d2fd402488fac3ddcda5b9ac3dfea85371fde0` |
| PHerc. 0826 | 10250–11750 | 11000 | published | `fc9c54cdc0ea7f0e0bcdbe4e1a94e4a9017e044e2fd7f371531f12c9e6b21fe1` |
| PHerc. 343 (control) | 9500–11000 | 10250 | published | `e05a0a6237462de6f1930e7c7c2f468846869f3617a1798a528c69c047cd0ebe` |

PHerc. 0826's fit is finding 114's, at the default outer index; PHerc. 343's is finding 110's (`work/fit_recipe`),
whose w047 and w048 lie on the two published windings (76% and 81% of nodes within 2 voxels). PHerc. 0358 is left
out: its distance field was deleted.

## Procedure

For each scroll, in `repro/first_letters/eligible_band/`, with the repository's venv at nice 19 beside the loop:

```sh
python winding_count.py "$SDT" "$AXIS" "$Z_MID" "$FITTED" winding_count_<scroll>.json
```

`winding_count.py` cuts the rays exactly as `outer_sheets.py` does (SHA-256
`c1e181f8e97cf2cf74dfa762bc64cce98160f6218fcae9b892bf620931338910`, not changed); the tests check its runs beyond a
winding against that script on the same data.

**Reproduction check, first.** For the five scrolls whose `outer_sheets.py` records sit at the same slice (PHerc.
0125, 0191, 0257 and 0800 at 11000, 0813 at 10746), the nine recorded windings' median runs beyond must be
reproduced exactly. If any differs, the inputs have changed since: stop, report the differences, no verdict.

## Measures

- **Estimate** N, before any fit: the median over the 360 rays of the sheet runs on the whole ray.
- **Reference** R, from the fit: for each raw fitted winding k with at least one run beyond it, k plus its median runs
  beyond; R is the median over those windings. If the fit's windings follow the sheets one to one, every such k
  gives the same R, and N − R equals the runs inside a winding minus its index.
- **D = N − R** per scroll.

## Verdict (the seven eligible scrolls)

- `ESTIMATE_WITHIN_MARGIN`: |D| ≤ 10 on at least 6 of the 7.
- `ESTIMATE_PARTLY`: on 4 or 5.
- `ESTIMATE_FAILS`: on 3 or fewer.

**Control.** PHerc. 343 must have |D| ≤ 10 for the estimate to be used at all, whatever the verdict. If it does not,
the verdict is reported with the control failed.

**Prediction: `ESTIMATE_PARTLY`** (within the margin 35%, partly 40%, fails 25%). The expected miss is N below R,
on the scrolls whose sheets lie closest together near the axis (PHerc. 0125's winding 50 sits at about half PHerc.
0813's radius): at level 1 (2 voxels a grid step) neighbouring sheets that touch become one run.

## What follows

- **Within the margin, control passing:** the next band fitted on a new scroll sets the scroll spec's `num_windings`
  from N, registered with that fit; no default fit first.
- **Partly:** not adopted. The report says which scrolls miss and in which direction.
- **Fails, or the control fails:** closed; new scrolls keep the first fit at the default.

## Described, not registered

Per winding, the runs inside it minus its index, by radius, to show where along the radius any miss arises; the
spread of N over rays (10th and 90th percentiles).

## What this cannot say

- One slice per band. The papyrus's edge moves with z.
- R is the fit's own numbering, not a hand count, and N and R share the distance field. The test is whether
  counting from the axis reproduces the numbering a default fit gives; only PHerc. 343's numbering is tied to
  published windings.
- PHerc. 0191's and 0800's fits only partly follow the sheets, so their R is less sure. PHerc. 0191 and 0257 use
  estimated axes, and N depends on the axis.
- Nothing about ink or reading.

Output: `reports/first_letters_winding_count.md` and `.json`.
