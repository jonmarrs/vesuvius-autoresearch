# villa #2880 on real data: protocol, written 2026-12-18 before any fit ran

Question. On a real scroll, does villa's `lasagna/configs/init_snap.json` stop at load before villa #2880 and fit a
surface after it, run the way VC3D's Lasagna panel runs a new model (config + seed + size, no `--init-mode`)?

Data (not prize-eligible: PHerc. 0211's First Letters prize was awarded on 2026-11-15). Already on this machine:
* villa's published lasagna prediction `PHerc0211/representations/predictions/lasagna/20250821151803-lasagna-20260419180421`,
  groups nx, ny and grad_mag for z 7650-9150 plus margin (inputs of finding 121's band);
* villa's published scroll axis `20250821151803-umbilicus-20260808112626.json`;
* the seed: the central valid vertex (row 45, column 151) of the PHerc. 0211 winner's v9 surface, x 3138.5,
  y 4020.2, z 8499.3, rounded to (3139, 4020, 8499). It lies on the sheet the winner read, 403 voxels from the axis.

Code. villa `578541278` (before, #2880's parent) and `801e4cc82` (#2880's squash merge), clean worktrees. One
environment for both: villa's vc_reader at 801e4cc82 (unchanged by #2880), built CPU-only, over the PHerc. 343 mesh
step's torch 2.12.1 environment.

Steps, each run once:
1. Start shells, at 801e4cc82: `cyl_init_tool.py configs/init_cyl.json` (villa's shell config: cyl_init, cyl_grow,
   cyl_grow_refine, 6 shells) on the manifest with the axis, z 7700-9100. Shells are an input both runs share.
2. Before, at 578541278: `fit.py configs/init_snap.json --input M --seed 3139 4020 8499 --model-w 2048 --model-h 1024
   --init-shell-dir S --out-dir D`. Width is the panel's default; height is 1024 because the band holds 1,500 slices.
3. After, at 801e4cc82: the same command.

Recorded: each exit code and the last error line; for the after run, wall time, peak GPU memory of all processes,
and the written surface. On the surface, against the winner's v9 surface: for each valid vertex of ours within the
winner's footprint, the distance to the winner's surface; the median and the shares within 5, 10 and 20 voxels.

Wording rule, fixed now. "Fits a surface" needs exit 0 and a written tifxyz with valid vertices. "On the winner's
sheet" needs a median distance of 10 voxels or less on at least 1,000 compared vertices; otherwise the distances are
reported as measured, without that phrase. If step 1 fails, nothing is claimed about real data, and the reason is
reported.

## Amendment 1, 2026-12-18 12:47:29 PST (file time), before any fit ran

Attempt 1 stopped at lasagna's first CUDA kernel (no ninja); attempt 2 at the second shell (no libigl/Eigen headers),
after writing shell 1. Shell 1 lies at a median 1,561 voxels from the axis (953 to 2,634), its nearest vertex 760
voxels from the seed and at least 595 from every vertex of the winner's surface, and villa's `init_cyl.json` grows
the other shells outward. A crop of those shells cannot start near the seed, which is 403 voxels from the axis.
Changed, with the seed and everything else as written: step 1 runs villa's same config with villa's own `--inwards`
and `--shell-count 15` (at the config's grow_factor 1.1, 1,561/1.1^14 is about 410 voxels). If the step stops after
writing shells, the fit uses the shells written, and the stop is reported. Attempts 1 and 2 are kept as
run.attempt1-no-ninja and run.attempt2-no-libigl.
