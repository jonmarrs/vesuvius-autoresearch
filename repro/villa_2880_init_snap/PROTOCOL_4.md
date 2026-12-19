# Protocol 4: four more seeds, villa's `pred_dt` builder against the fixed one

Written 2026-12-19, first saved 07:28:50 PST, after PROTOCOL_3.md's run, before any fit below. The file's modification time
is its record.

## Why

PROTOCOL_2.md and PROTOCOL_3.md ran villa #2880's `init_snap.json` once each, from one seed, with `pred_dt` built by
villa's `_compute_pred_dt_slab` (every outside voxel encodes 80) and by the same builder with its one-line fix. The
fixed channel's surface ended further from the winner's sheet (median 106.92 voxels against 67.56). On 2026-12-19 the
owner accepted the recommendation to measure more seeds before deciding how to report the builder's defect to villa,
with this rule: if the fixed builder is not worse at 3 or more of 4 new seeds, the fix goes to villa as a PR (the
one-line fix and a regression test); otherwise as an issue with the numbers, leaving the fix and any retuning to the
maintainers. Either text is shown to the owner before anything is posted.

## Fixed

* Fit code: villa 801e4cc82 (`villa-wt-init-snap`, no local changes), run2.sh's environment and fit command,
  `fit.py configs/init_snap.json --input M --seed X Y Z --model-w 2048 --model-h 1024 --init-shell-dir run/shells
  --device cuda --out-dir OUT`, with only `--input`, `--seed` and `--out-dir` changing.
* Arms: `villa` = run2/data/PHerc0211.lasagna.json (villa's builder); `fixed` = run3/data/PHerc0211.lasagna.json (the
  fixed builder). Both built on 2026-12-18 and unchanged since; the two manifests and their axis files are byte for byte
  the same, and the grad_mag/nx/ny links point to the same arrays. Only the `pred_dt` array differs. run4.sh records a
  digest of each `pred_dt` array's chunk list (path and size) before the first fit.
* Seeds: the PHerc. 0211 winner's v9 surface vertices at grid rows 43 and 47 and columns 141 and 161 (rows 2 and
  columns 10 from the original seed's row 45, column 151: about 40 voxels in z and 200 along the sheet), rounded;
  every one has all eight grid neighbours valid and lies about 201 voxels from the original seed:
  * s1, row 43 column 141: 3335 4056 8471
  * s2, row 43 column 161: 2953 3963 8443
  * s3, row 47 column 141: 3329 4061 8551
  * s4, row 47 column 161: 2945 3969 8522
* Why so close: the data box (lasagna channels z 7552-9216, `pred_dt` region y 3328-4608 and x 1792-4480) is barely
  larger than one fit. The first two fits moved up to 925 voxels in z from their seed, and run 3's surface ends 22
  voxels from the box's bottom face. Seeds further away would run fits off the data in either arm. So this measures how
  much the outcome depends on where the fit starts, at this one location; it is not a sample of the scroll.
* Order: s1 villa, s1 fixed, s2 villa, s2 fixed, and so on; each step once (a step whose output folder exists is
  refused). No fit starts while a training run of the autoresearch loop holds the GPU (run4.sh checks before each
  step): the loop's cycles hold up to 22 of the GPU's 24.5 GiB, and a fit needs about 1.3 GiB.

## Measures

* `compare_winner.py` unchanged (sha256 4c3f0b88af39f8af...): the median distance of our vertices to the winner's
  surface, the shares within 5, 10 and 20 voxels, and the vertices compared.
* Also recorded: exit code, seconds, valid vertices, vertices within 64 voxels of the data box's faces, and the
  nearest vertex to the seed.

## Decision rule, fixed now

A seed counts for the fixed builder if both arms write a surface and the fixed builder's median is at most villa's
builder's median. PR if 3 or 4 of the 4 seeds count; otherwise, including 2 of 4, an issue. The original seed (67.56
against 106.92) is reported beside them; it is not one of the four.

## Wording rule, fixed now

PROTOCOL_2.md's rules hold (a 924-vertex mesh cannot meet "on the winner's sheet"). Results are stated as "at this
location, from four starting points about 200 voxels apart", never as general.

## Expectation, recorded before running

The fixed builder's median is larger at 3 or more of the 4 seeds (so: an issue): about 65%. Reason: the 12-18 post hoc
found the corrected channel pulls every vertex within 48 voxels toward the nearest predicted sheet at the config's
weight, while villa's builder's channel is flat (80) away from the predicted surfaces, and seeds this close should
mostly repeat the original's outcome.
