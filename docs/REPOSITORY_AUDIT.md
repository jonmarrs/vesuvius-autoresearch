# Repository audit and remaining decisions

## Project review of December 28, 2026

Base `7c6926fd`. The inventory read and hashed 4,015 regular files and
checked the Villa submodule at `ccb43181`. All 1,378 Python sources compiled
and 269 shell files passed Bash syntax checks. The YAML and TOML files and
the lock parsed. Four of 534 JSON files failed strict numeric parsing.
They match the [historical catalogue](../reports/HISTORICAL_ARTIFACTS.md).
The manual review focused on scoring, data loading, reproducibility and
publication. File coverage does not establish scientific validity.

### Corrections and evidence

| Workflow | Reproduction | Change |
| --- | --- | --- |
| [Ink offsets](../tests/test_ink_offset_coherence.py) | Moving only the last slice left one lag vector constant. Comparing every shuffled correlation to NaN returned p = 0. With four usable slices the CLI also indexed a missing field. | Keep every pair in the report. Write JSON null for undefined statistics and withhold significance unless the observation and all 1,000 registered draws are defined. Keep the draw order for later pairs. |
| [Ink depth](../tests/test_ink_depth_profile.py) | A disjoint window gave −19 slices of overlap. For a 16-bit TIFF at 60,000, a CT slice at 234 beat the exact match because only the TIFF had been shifted to bytes. An absent class produced nonfinite scores. | Count zero overlap, reject missing classes and ambiguous matches, and compare layers on the same high-byte scale. Keep contrast on the original scale. Reject missing chunks when Zarr has no defined fill. |
| Depth profile cost | Sampling both classes from the same three strips read and filtered six strips. | Filter each occupied strip once. The synthetic check reads three strips and compares the sampled means and AUC to full-plane filtering with the original seed and two-row halo. |
| [Calibration and ablation](../tests/test_ink_ablation.py) | Clipping converted infinity to a valid input. An implausible home rate returned success. A zero home rate without a reference yielded a ratio using a fabricated denominator. | Share preprocessing, check finiteness before clipping and exit unsuccessfully on failed calibration or an undefined ratio. |
| [Validation pooling](../tests/test_pooled_seg_metrics.py) | Reshaping a patch or splitting just the predictions into two patches could leave identical flat lengths and a plausible score. | Check pair counts, shapes and values before scoring. Keep the shared ScrollGT metric source unchanged. |
| [Research entry points](../tests/test_research_script_imports.py) | Four modules read arguments, loaded local study dependencies or wrote artifacts at import. A missing corpus could replace the audit report with an empty list. | Run only on explicit invocation. The corpus audit accepts `--spiral-out` and refuses an empty scan. |
| [Default-zone smoke](../tests/test_afv_generator_default_zone.py) | Smoke and real jobs used the same context and field names. A partial smoke setup could invoke real prediction. The verdict command accepted a synthetic record. | Start smoke preparation in an empty directory, mark it before writing, and require all eight fields. The real launcher and verdict step refuse marked work. Direct smoke scoring labels its result. A cache hit no longer requires loading the network. |

These are synthetic checks. No historical score, filing claim, model weight or
registered comparison changed. Use separate work directories for different
inputs. A marker cannot identify older work or files copied without it.

### Resuming the default zone

On December 28, the [synthetic zone tests](../tests/test_afv_generator_default_zone.py)
reproduced reuse of eight predictions after changing a single CT voxel outside
the labeled cube. The core check still passed. The runner could report the
new context hash beside scores from the old fields.

The [default-zone runner](../scripts/afv_generator_default_zone.py) now records
`zone-fields.json` in each new real work directory. It checks the full CT
hash, model revision and snapshot files, CLI and predictor source, ordered
crop bounds, device and mirroring. It checks each loaded array's shape,
dtype and digest before spline extraction. Keep inputs fixed and run one
writer per directory. A complete synthetic resume loaded no network. Removing
one field before a resume cost one prediction. Both controls reproduced both
score rows. Losing a field between variants stops the comparison.

Use a fresh `WORK` if provenance is missing or differs. Preserve the old
directory for review. Do not infer its origin from the current inputs.
This adds hashing work to future runs. It does not validate the archived
fields, change the registered decision or measure GPU cost or surface quality.

### Checking the join-line comparison

Finding 140's [addendum 10](../scripts/afv_generator_join_line.py) loads each
zone field twice, once per arm. In a [synthetic test](../tests/test_afv_generator_join_line.py)
the second read saw a different prediction of the same shape and type while
the stand-in scorer returned unchanged control rows. The zone command marked
the comparison reproduced. A local scan with a matching local record could
also reach stitching before the final record check rejected the scan.

For a new run, the default-zone result now includes a digest of the field
manifest. The join-line command checks the scan against finding 107 before
stitching and verifies the ordered crops and prediction hashes on reuse.
It refuses smoke inputs. If a previous run has a manifest without a digest
in its result, repeat the default-zone run with the same inputs to check
the cache and write the digest. Keep the original work directory intact
by using a copy.

Only the published finding 107 result can be replayed without a manifest.
The first arm then supplies the field hashes for the second. This checks
agreement between reads and cannot establish what was originally predicted.
The zone comparison records the hashes with a null manifest digest in this
case. The final report retains those hashes. On a saved row it can check
their format and completeness without rereading the arrays. Older rows
have no such evidence. The two positive controls passed. The nine changed-input
cases stopped before producing a zone result. No original study was rerun.
Field hashing takes place inside each arm's timed reads on future runs.

### Paired cube reads for the join-line comparison

The [cube command](../scripts/afv_generator_join_line.py) used to reopen
each prediction for the second arm without checking that its values matched
the first read. [Synthetic checks](../tests/test_afv_generator_join_line.py)
for both the Scroll 3 and confirmation sets changed one field while keeping
the score rows fixed. Both comparisons passed on the old code. They now
stop before writing a result. New rows record all eight field hashes.
The final report checks their names and format when present, and checks
the cube and block sizes against the registered cube name.

The single-block reference supplies the denominator for the crossing count.
The loader checks offsets and families and reads the point array once.
Removing a whole fiber while keeping the offsets consistent still passed
both synthetic comparisons during review. The loader now checks the fiber
count against the original one-block row for each cube. This catches a
missing fiber but cannot authenticate a same-length replacement.

The old loader accessed the entire array once per fiber and retained
each copy through a slice. The synthetic three-fiber case went from three
array reads to one. For the [eight Scroll 3 cubes](../reports/afv_generator_block_seams.json)
and [ten confirmation cubes](../reports/afv_generator_seam_confirmation.json)
in [addendum 10](../reports/afv_generator_join_line.json), summing
`rows["one/main"]["written"]` gives 4,055 and 2,158 fibers respectively.
For references of those sizes, the old code would request the point array
6,213 times across 18 jobs. The new code requests it 18 times. These are
array access counts. No disk throughput or wall time was measured.

Reference loading precedes the arm timers. Checking field hashes runs inside
both timers on new runs. The original timing and score records are unchanged.
Paired reads cannot establish the origin of historical predictions.

### Recheck the cost of retaining two fitted cubes

The [second timing check](../reports/afv_generator_seam_cost.md#does-the-saving-survive-a-second-untrimmed-timing)
reproduced the 23.70-second margin with addendum 10 main times. Replacing
six untrimmed charges with their addendum 9 counterparts added 24.6 seconds.
The two-slot prediction failed. The [test](../tests/test_seam_cost.py)
checks all timing combinations against the calculated limits for both
rankings and all three groups. Measure ranking, storage and peak memory
on the same jobs before recommending a schedule.

### Limit pending fits in the ranked seam runner

The [three-slot timing estimate](../reports/afv_generator_seam_cost.md#does-the-saving-survive-a-second-untrimmed-timing)
assumed that a discarded winner could be fitted again. The previous
[runner](../scripts/afv_generator_seam_repair.py) could keep four fits
between arrivals and had no refit path. For independent jobs with
reproducible inputs, use the optional limit.

```python
outputs, scores = ranked_joins(order, prepare, count=4, fit_slots=3)
```

When the limit would be exceeded, the runner drops the lowest ranked
available undecided fit and keeps the score and cleaned paths. It
refits discarded winners once, after all arrivals. Use a fresh mask
and the same verified inputs and deterministic fitter on each call.
Do not mutate returned paths or hold extra references to the callbacks.
A change in the ordered families or coordinates stops the refit before
trimming. When the slot limit can force a refit, the runner records
each path list's digest at scoring and
checks the saved list against it before and after preparing a refit.
Checking only across the refit missed an earlier overwrite. In a
[four-job test](../tests/test_afv_generator_seam_repair.py), the
second job overwrote the first job's coordinates. This dropped the
first job's duplicate share from one to zero, below both skipped
jobs at two thirds. A replacement that
matched those overwritten points reached trim whether the overwrite
came before eviction or after it. Both cases now stop before the
affected trim.

[Checking the other jobs](preregistration/2026-12-30_ranked_outputs.md)
caught three more synthetic overwrites. A skipped job scored zero but
returned paths with duplicate share one. A winner kept in memory
scored one but returned paths with share zero whether the overwrite
came before or after trim. In batches where the cap can force a refit,
the runner now checks a retained winner before trim and all original
paths again before returning. All three cases now raise an error.
Keep buffers independent. These checks cover the ranking inputs only.
They cannot detect a change to a separate trimmed output or undo a
trim that already ran. Batches with enough slots still skip hashing.

The [verification timing study](preregistration/2026-12-29_ranking_paths.md)
counts path checks and fitted input checks separately, including
work on eventual losers. Keep timings private for owner review.
Also [check the fitted splines](#check-the-splines-before-trimming-a-refitted-job).
Omit the limit to avoid refits.

The [registered comparison](preregistration/2026-12-28_ranked_refits.md)
used the eight published Scroll 3 duplicate shares at recorded precision
and synthetic paths. Both predictions about refit limits held. Across
all orders the selected jobs, paths, scores and checks matched the
default runner. The refitted jobs matched the [cost replay](../repro/fibers/seam_cost.py).
The [test](../tests/test_afv_generator_seam_repair.py) tracked live trim
callbacks by weak reference. None remained at return.

| Pending limit | Peak including active | Orders with zero refits | One refit | Two refits |
| --- | ---: | ---: | ---: | ---: |
| Default | 5 | 40,320 | 0 | 0 |
| 3 | 4 | 39,744 | 576 | 0 |
| 2 | 3 | 30,528 | 9,216 | 576 |

These counts describe permutations of the same eight scores. Live jobs
use the full precision of their own scores. Retained outputs still take
space. Verify real refits and fitter responses and measure peak resident
memory and total time on the original jobs before relying on the estimate.

### Compare seam fit eviction by rank and preparation time

The [hindsight estimate](../reports/afv_generator_seam_cost.md#why-the-first-four-arrivals-matter)
can identify the most expensive winners. At eviction the runner knows
only the scores and initial times of jobs that have already arrived.
Test a rule that keeps the slower preparations, with rank breaking
ties. Keep two pending slots and settle winners and losers first.

```python
from repro.fibers.seam_cost import eviction_table

print(eviction_table())
```

The replay compares both rules on identical orders. Read the histogram
from zero refits through the number of winners. A definite saving beats
trimming all even at the upper cost bound. The worst interval takes
the maximum of each endpoint across orders. The last column compares
time retention with rank retention, canceling common charges before
applying the two main timings and rounding. A change in refit sets
that could tie counts as unresolved.

Keep the [comparison](preregistration/2026-12-30_timed_eviction.md)
for owner review. The replay leaves the runner unchanged. Measure
ranking, verification and storage costs before claiming a live saving.

### Vary preparation times without changing the price of refits

The [time rule](#compare-seam-fit-eviction-by-rank-and-preparation-time)
uses a single preparation timer for each job. Changing the two main
timings used to price discarded work leaves those decisions fixed.
To check the decisions themselves, assign each job an inclusive range
of integer ticks. Use one consistent value for every comparison of
that job.

```python
from repro.fibers.seam_cost import refit_scenarios

order = (0, 1, 4, 5, 2, 3, 6, 7)
bounds = [(2, 2), (1, 3), (1, 1), (1, 1), (4, 4), (1, 1), (1, 1), (1, 1)]
scenarios = refit_scenarios(order, bounds)
assert set(scenarios) == {(0, 2), (1,)}
assert scenarios[0, 2][1] == 3
```

Ranks start at zero, best first. If job 0 loses its slot at the
third arrival, job 1 must have taken at least three ticks to beat
it. Job 1 therefore cannot lose to job 5 at the fourth arrival.
Allowing its time to change between decisions would admit an
impossible pair of refits.

Each key lists the jobs to repeat. Its value gives one feasible timer
per rank. The search branches at evictions, so use small batches.
Price each set separately and keep the [sensitivity check](preregistration/2026-12-30_eviction_timer_sensitivity.md)
for owner review. This tests the replay only. Actual overhead and
peak memory on the larger cubes remain open.

### Count array storage in pending seam fits

A slot limits the number of fits waiting for a trim decision. It does
not specify how many bytes those fits retain. Summing array sizes can
miss a large buffer behind a small view or count a shared buffer twice.

```python
from types import SimpleNamespace
import numpy as np
from repro.fibers.fit_storage import FitBufferTracker, fit_storage

points = np.zeros((100, 3), dtype=np.float32)
mask = np.zeros(8, dtype=bool)
black = SimpleNamespace(any_zero=mask[::2], all_zero=mask[1::2])
block = ("block", None, None, [(0, points[:2])], None)
trim = SimpleNamespace(black=black, held=[block])
size = fit_storage([trim])
assert (size.spline_bytes, size.mask_bytes) == (24, 8)
assert size.backing_bytes == 1208

tracker = FitBufferTracker()
assert tracker.sample([trim]) == (size, 0)
view = points[:1]
del trim, block, black, mask, points
assert view.nbytes == 12
assert tracker.sample([]) == (fit_storage([]), 1200)
del view
assert tracker.sample([]) == (fit_storage([]), 0)
```

Pass the live callbacks returned by `prepare_joins` together so each
NumPy owner counts once across the batch. Record sizes just before
preparing a job and again when the new fit is ready, before releasing
a winner or loser. Track callbacks by weak reference so measurement
does not keep fits alive.

A 12-byte view above keeps 1,200 bytes alive after the callback is
gone. Use one tracker per batch and sample again at return while the
outputs are still in scope. Add the second value to `size.backing_bytes`
for that sample. It counts previously seen owners still alive outside
the current set of fits, using weak references.

The tracker sees only sampled spline and exterior grid allocations.
Measure peak process memory separately to include independent paths,
inputs, scratch space and work inside each fit. Keep the
[paired storage](preregistration/2026-12-29_fit_array_storage.md) and
[buffer lifetime](preregistration/2026-12-30_fit_buffer_lifetime.md)
results private for owner review.

### Check the splines before trimming a refitted job

The reviewed trim uses every block's fitted splines. Cleanup can drop
short traces from the paths used to rank jobs. In a [constructed check](../tests/test_afv_generator_seam_repair.py),
both runs returned the same empty cleaned list. Changing a fitted
point, family, trace order, block origin, core or zone reach still
allowed the replacement fit to reach the trim in all six cases.

The [runner](../scripts/afv_generator_seam_repair.py) now hashes the
ordered splines and their geometry when it discards an undecided fit.
It retains the digest and releases the callback. If that job wins, the
new fit must match before trimming. All six changes stopped and the
unchanged control passed. Jobs kept in memory need no spline hash.

The digest now covers the exterior mask used at cleanup. Four tests
held splines and cleaned paths fixed while changing the mask origin,
the grid marking cells with any zero voxels, the grid marking cells
with only zero voxels, or the grid shape. The previous runner trimmed
all four replacements. Each now stops before trim. The [mask experiment](preregistration/2026-12-29_seam_refit_mask.md)
tests changes to copied CT blocks with fixed prediction fields.

Return the pair from `prepare_joins` directly. Plain callbacks used
to simulate scheduling expose no fitted blocks and only get the path
checks. The digest cannot verify source provenance or detect changes
that leave the mask, geometry, splines and paths intact. Keep the same
pinned inputs, code and fresh masks.

The [three-job comparison](preregistration/2026-12-28_seam_refit_identity.md)
checks this path on cached jobs. Keep the measurements private for
owner review. Large-cube performance and surface accuracy remain open.

### Rebuild displaced sheet-switch patches

On January 1, 2027, the [probe tests](../tests/test_inject_sheet_switches.py)
reproduced a stale cache on `8fa34781` with Villa `ccb43181`. A radial
move onto the invalid vertex marker erased the only valid quad.
The probe swallowed the initialization error and returned six valid
vertices with eight cached coordinates and one cached quad.

Both [displacement paths](../scripts/inject_sheet_switches.py) now
reject nonfinite coordinates and the invalid vertex marker. They
reconstruct the patch through its dataclass constructor and propagate
initialization errors. CPU tests warmed the original caches, moved
selected points from radius five to seven, and checked the original
and displaced coordinates, anchor column, masks and indices.
The [pilot](../reports/sheet_switch_injection_pilot_void.md) remains
void. This check tests geometry bookkeeping only. Whether an injected
displacement produces a satisfied neighboring winding remains open.

### Validate loop targets before selecting ink patches

On January 1, 2027, the [regression tests](../tests/test_loop_sample_targets.py)
on `d3cc952b` showed that [candidate spread](../scripts/loop_candidate_spread.py)
and [depth offset](../scripts/loop_model_depth_offset.py) could turn a NaN
into background and omit its patch from the ink sample. The
[full sample](../scripts/detector_on_full_v2_sample.py) also trusted a
second read after checking the incumbent. The [shared scorer](../src/vesuvius_autoresearch/detector/metrics.py)
has rejected invalid selected labels since `a9b98a8f`, but the scripts
had already converted the labels to binary by then.

All three now [validate targets](../src/vesuvius_autoresearch/core/checkpoint_tools.py)
against the probabilities before filtering or thresholding. The synthetic
control preserves the raw patch sum gate (`>= 1`) and pixel threshold
(`> 0.5`). The scorer, mask rules and historical reports are unchanged.
Rechecking original scores still requires the research inputs and checkpoints.

### Share the same-winding ink decision

On January 1, 2027, comparing the two scripts at `ebf7f251` confirmed
identical verdict functions, endpoints and significance thresholds.
The [pinned](preregistration/2026-09-06_same_winding_ablation.md) and
[current](preregistration/2026-09-11_decoupling_on_current_code.md)
registrations both use a two-sided Welch test on recovered ink.
They now [share that decision](../scripts/same_winding_ink.py).
The arms, design estimates and geometry predictions stay in each study.

Replaying the published counts before and after extraction reproduced
the [nine-fit](../reports/samewinding_verdict.json) and
[six-fit](../reports/samewinding_current_verdict.json) JSON files byte
for byte. Both ink results remain `NULL`. The [boundary tests](../tests/test_analyse_same_winding_current.py)
check that p = 0.05 stays in the null branch and NaN stops the decision.

### Synchronize shutdown tests with the supervised processes

On January 1, 2027, delaying supervised Python startup by 1.7 seconds on
`ab631917` reproduced the missing second interrupt from
[PR #1408](https://github.com/jonmarrs/vesuvius-autoresearch/pull/1408).
Two related [lifecycle tests](../tests/test_loop_lifecycle.py) also failed.
One read a missing leader PID and the other interrupted the leader before
worker cleanup. Fixed timers could fire before the child was ready.

The test leaders now request the initial interrupt after installing their
TERM handler and publishing their PID by rename. Delaying a direct write
had allowed the worker's leader to exit on an empty PID file. The child
signals the test from its TERM handler during cleanup.

The [descendant timeout case](#final-review-verification) also lost its
worker before setup under load. The test now waits up to 15 seconds for
the worker's PID after the supervisor registers the leader. It then runs
the original one-second wait. The [supervisor](../scripts/process_supervisor.py)
and its cleanup deadlines are unchanged.

### Checking the historical Villa copies

The [copy check](../scripts/check_villa_copy_tree.py) counted absent paths
as matches even when the entire checkout was missing. A failed metadata
request could also look like an absent file. Use
`python scripts/check_villa_copy_tree.py --copy FIT_TREE --spiral-out RENDER_PARENT`
to select the source trees on another host. The original defaults still work.
The command checks the fit and matching render directories before calling
`gh` and uses one comparison for all copies. Import and help work offline.

[Offline tests](../tests/test_check_villa_copy_tree.py) reproduce the false
matches with synthetic files. The [historical report](../reports/control_sensitivity.md)
and its recorded counts remain unchanged. Verifying those counts again requires
the original fit and render copies.

### Reusing control scores within a sensitivity report

The [control sensitivity script](../scripts/analyse_control_sensitivity.py)
loaded 15 arms 72 times. A score updated between reads could contribute
different values to the control spread and the interval in one report.
Each invocation now reads each arm once. Import and help work without
inkdelta. On another host, put the inkdelta source directory on
`PYTHONPATH` and pass `--spiral-out RUN_ROOT --json OUTPUT`.

With the [documented inkdelta revision](preregistration/2026-09-27_inkdelta_registered_intervals.md),
a replay using temporary metrics files built from the
[archived counts](../reports/corpus_integrity_audit.json) reproduced the
[saved JSON](../reports/control_sensitivity.json) byte for byte in 15 loads.
This checks the arithmetic. Verifying render freshness and scorer identity
still requires the original inputs.

### Include exact strip-area limits in the same-winding checks

With a control mean of 1,000 pixels, the [post-hoc check](../scripts/samewinding_extension_posthoc.py)
rejected both 950 and 1,050. The [registered analysis](../scripts/analyse_samewinding_extension.py)
also rejected 1,100. Subtracting one from a floating-point ratio put each
deviation just beyond its inclusive limit. Both checks now compare integer
pixel counts against the sum of the six control areas. The [September
registration](preregistration/2026-09-28_samewinding_extension.md) still
uses the amended 10% limit for the verdict. Only the sensitivity check uses 5%.

[Regression tests](../tests/test_samewinding_area.py) cover both limits,
one-pixel differences and a fractional control mean. Replaying the published
foreground counts with inkdelta 0.3.0 and synthetic areas at the reported
rounded deviations reproduced the [null verdict](../reports/samewinding_extension_verdict.md)
and the sensitivity intervals. This checks the calculation. The original
areas, logs and render provenance remain unverified in this replay.

### Stop the Studio depth sweep sampler on failure

The [original reproduction](../tests/test_studio_depth_sweep.py) on
`e4237a82` left the stand-in GPU sampler running after a step exited with
status 3. The registered driver stops it only after the repeat step.

For a separately authorized reproduction, use
[run_depth_sweep_v2.sh](../repro/first_letters/pherc0211_control/run_depth_sweep_v2.sh)
in its own Bash process. It sources the unchanged driver, stops and reaps
its sampler on exit and preserves the step status. The original
[one-run rule and resource limits](preregistration/2026-11-22_studio_depth_sweep.md)
still apply. [Portable tests](../tests/test_depth_sweep_launcher.py) use
empty inputs and stand-ins for the GPU and inference commands. No original
sweep was repeated.

### Publish band TIFFs together

On `6bfb3aaf`, a synthetic 4×5 control for a 4×4 render left the
reading TIFF behind and blocked a retry. The [standalone v2 converter](../repro/first_letters/submission/README.md#standalone-tiff-conversion-for-new-local-checks)
runs the registered writer in staging and publishes the pair by directory
rename. [Regression tests](../tests/test_band_ink_tiffs_v2.py) cover retries,
a failed second write, a competing writer and exact float32 round trips.
The registered driver and its strict expected failure remain unchanged.

### Verify Mutex channel windows before training

On `de148061`, a simulated CPU probe could omit the patch dimensions or
report 4×4×8 for a 4×4×4 request and still reach the training process
stand-in. The [launcher](../scripts/training/launch_mutex.py) now requires
the exact dimensions and [probe contract 2](MUTEX_DATA.md#plan-or-execute-training).
The pinned loader failed the new synthetic window check on CPU. It read
two of six channels and all nine X positions. The [strict reproduction](../tests/test_mutex_data_contracts.py)
remains in place. No training ran and the Villa pin is unchanged.

### Run the pinned seam diagnostic in isolation

On `ccb597af`, even `python -I scripts/afv_generator_seam_diag.py --help`
failed to import the block seam helper outside the historical worktree.
The [launcher](../scripts/run_afv_generator_seam_diag.py) checks the
diagnostic's SHA-256 and loads the adjacent helper in an isolated interpreter
before the diagnostic parses arguments. Import the launcher for programmatic
use and call `main(argv)`. The original diagnostic still runs at import.

For finding 106, use the generator environment and the matching cached
fields, CT cubes, generator source and patched stitch module. On `ee458f00`,
an existing `cache/cube_2/same_0.npz` made the diagnostic skip extraction
from a synthetic field. The launcher now gives each invocation a temporary
directory, so it recomputes traces and leaves earlier caches untouched.
Use a single directory name for the cube. Different cubes and arms can share
`--out`. The launcher publishes only the finished `CUBE_ARM.json` by hard
link and refuses to replace an existing report. Use a new output directory
for another run of the same pair on a filesystem that supports hard links.

```sh
python -I scripts/run_afv_generator_seam_diag.py "$CUBE" "$ARM" \
  --work "$WORK" --ct "$CT" --pr "$PR_SRC" --patched-stitch "$PATCHED_STITCH" --out "$OUT"
```

Use `real` or `same` for the arm. The [launcher tests](../tests/test_research_script_imports.py)
cover import, argument handling, helper selection, script integrity, cache
isolation and competing report writers.
The original study was not repeated. The hash covers the diagnostic alone.
Record the checkout revision and external inputs for any new run.

### Validate default-zone smoke inputs before conversion

On `8fb06730`, smoke preparation always opened the original workstation's
one-block field. A synthetic 16-bit CT value of 256 and field values of 257
became 0 and 1 in the byte arrays, and the script still marked the work ready.

Pass `--afv-root DIR` to [smoke preparation](../scripts/afv_generator_default_zone_smoke.py)
and the [zone runner](../scripts/afv_generator_default_zone.py) to select
`DIR/zarr/<cube>.zarr` and `DIR/block_seams/<cube>/prob_one.npy`.
The runner's fetch and run commands use the CT path. The historical default
remains available. ScrollGT, generator and model inputs are still separate.

[Preparation tests](../tests/test_research_script_imports.py) check the CT
and three-channel field on a small grid before any smoke files are written.
[Runner tests](../tests/test_afv_generator_default_zone.py) also check that
invalid cached fields stop smoke scoring without prediction. These checks
cover shape and dtype. Verify original field provenance separately before
reuse. No study was repeated.

### Checking the join identity inputs

On `855d5dfe`, both stages of finding 140's addendum 9 reported reproduction
with a substituted zone field when the [synthetic controls](../tests/test_afv_generator_join_line.py)
returned unchanged scores. The [gate](../scripts/afv_generator_join_identity_gate.py)
also accepted a change between the guard and gate reads.

The [identity measurement](../scripts/afv_generator_join_identity.py) and
gate now share [addendum 10's checks](../scripts/afv_generator_zone_inputs.py).
They verify the scan and each field as it is loaded, reject smoke inputs
and retain the eight hashes in new records. When the prior gate supplies
hashes, addendum 10 also requires the same fields for a fresh run or a
resumed comparison. Only the exact published
finding 107 result can run without a manifest. In that case the hashes
document the first read and detect later changes within the run. They
cannot establish the original predictions. No historical scores were rerun.

### Checking the join identity cubes

At `3f259adf`, the [synthetic cube checks](../tests/test_afv_generator_join_line.py)
held the scores fixed for Scroll 3 and confirmation cubes. Both identity
stages accepted a shortened scan. The gate also reported reproduction
after a prediction changed between arms or a whole reference fiber was
removed. Its three-fiber control loaded the full points array three times.

Both stages now share [the cube loader](../scripts/afv_generator_cube_inputs.py)
with addendum 10. It checks the scan dimensions and eight prediction
fields, and reads the reference points once when scoring crossings.
New cube records retain the field hashes. When the gate supplies them,
the line comparison requires identical hashes on fresh and resumed runs.
These checks cannot authenticate the first read of a historical field or
detect every same-count reference substitution. No study was rerun.

### Checking the join-distance guard

At `cf220a85`, [synthetic controls](../tests/test_afv_generator_join_line.py)
held the scores fixed while changing one prediction between arms. The
[guard](../scripts/afv_generator_seam_repair.py) in finding 140's addendum 8
reported reproduction for the zone and for both cube sets. It also
accepted a smoke zone and a cube missing a whole reference fiber.

The guard now checks the same inputs as the identity gate and saves all
eight field hashes per run. When those hashes are available, the gate
checks them before reporting reproduction and again when assembling the
record. The three-fiber control now reads the reference points once instead
of three times. Published rows predate the hashes and remain readable.
The checks cannot authenticate the first read of an unmanifested field.
No original study was rerun.

### Checking trim join distances

At `b56fbf50`, [synthetic controls](../tests/test_afv_generator_join_line.py)
held the scores fixed while [addendum 7](../scripts/afv_generator_trim_join_distances.py)
of finding 140 accepted a smoke zone, a prediction that differed from its
manifest and shortened cube scans. The [recorder](../tests/test_afv_generator_trim_join_distances.py)
also kept `TRIM_JOINS_TIGHT` after a saved reproduction flag changed to false.

The measurement now verifies the zone against finding 107, checks cube
dimensions and saves hashes of all eight prediction fields for each run.
The recorder checks the saved input metadata and reproduction flags.
Published rows still rebuild unchanged. Without independent hashes we
cannot authenticate the first read of historical predictions. No study
was rerun.

### Checking the fold-copies comparison

At `c604f044`, [synthetic controls](../tests/test_afv_generator_join_line.py)
held scores fixed for finding 140's addendum 6. The
[comparison](../scripts/afv_generator_seam_repair.py) accepted a smoke
zone, a prediction changed before the third arm and a crossing reference
missing one fiber. A failed reproduction flag with an empty problem list
still yielded `COPIES_KEEPS_THE_GAIN`.

The comparison now checks the producer and scan against finding 107,
checks each prediction read and saves the eight hashes per run. The cube
reader loads the reference points once and checks the fiber count and
offsets. Addenda 6 and 8 share these cube checks and recheck saved
metadata and reproduction flags before issuing a verdict. The published
records rebuild unchanged. No measurement was rerun. Historical fields
lack independent hashes for the first read.

### Checking the outcome-checked and joins-only trims

At `7045ae4d`, [synthetic controls](../tests/test_afv_generator_join_line.py)
held scores fixed while finding 140's addenda 3 and 4 accepted a smoke
zone, a changed prediction between arms and a missing reference fiber.
Both recorders retained their verdicts when a saved control failed.

The [two comparisons](../scripts/afv_generator_seam_repair.py) now check
the zone against finding 107 and verify all eight prediction fields across
arms. Each cube loads the reference points once and checks the fiber count
and offsets. The recorder validates saved inputs and carries the field
hashes into new reports. Both published records rebuild unchanged.
Historical predictions still lack independent hashes for the first read.
No measurement was rerun.

### Checking the original seam comparison and first two addenda

At `316e7569`, [synthetic controls](../tests/test_afv_generator_seam_repair.py)
held scores fixed and changed the eighth prediction on the last arm.
All four commands accepted it. Both zone commands accepted smoke inputs
and both cube commands accepted a reference missing one fiber.

The [runner](../scripts/afv_generator_seam_repair.py) now uses the same
cube and zone readers as the later comparisons. New runs save all eight
prediction hashes. The addendum 2 gate compares all three control rows
and checks the rerun against available field hashes. Review also found
that the recorder accepted a cube or zone from the original study in
place of the rerun. It now checks the addendum and package hashes and
accepts a zone without metadata only for the published rows. The zone
keeps the original score layout with field hashes alongside it. Rebuilding
the original and addendum 2 reports from published rows reproduced both
records unchanged. No study was rerun.

### Compare seam predictions across addenda

At `f87793dc`, [synthetic comparisons](../tests/test_afv_generator_join_line.py)
changed one prediction hash in the prior record while holding control scores
fixed. The eight cube comparisons and four zone comparisons in addenda 3,
4, 6 and 8 still reported reproduction. Each recorder also retained its
verdict after a saved control score changed.

The [runner](../scripts/afv_generator_seam_repair.py) now compares the
registered control rows and any prior prediction hashes at run time and
again when recording. Review found that addendum 4 could stand in for
addendum 6 because both contain the same main and joins scores. The
runner checks the prior finding and addendum number and refuses failed
reports. For `recordjoins`, pass the same `--a3` file used
for the runs. Omitting it selects the published addendum 3 report.
Separately written zone manifests may differ if the prediction arrays
match. Published reports without hashes still allow score comparison alone.
This check cannot authenticate their first prediction reads. No original
measurements changed.

### Decisions still open

| Priority | Review item | Recommended next step |
| --- | --- | --- |
| High | Historical zone fields predate the [resume checks](#resuming-the-default-zone). The join-line comparison checks [zone](#checking-the-join-line-comparison) and [cube](#paired-cube-reads-for-the-join-line-comparison) reads. Both [join identity stages](#checking-the-join-identity-inputs) check zone and [cube](#checking-the-join-identity-cubes) reads. Both checks also cover the [join-distance guard](#checking-the-join-distance-guard), [trim join distances](#checking-trim-join-distances), [fold-copies comparison](#checking-the-fold-copies-comparison) and [outcome-checked and joins-only trims](#checking-the-outcome-checked-and-joins-only-trims). The [original comparison and first two addenda](#checking-the-original-seam-comparison-and-first-two-addenda) now check repeated reads. Historical first reads still lack independent hashes. | Keep those work directories intact. Verify their inputs independently before making a new comparison. |
| High | The [December draft](PRIZE_FILING_2026-12_DRAFT.md) still lacks independent surface-quality evidence for the seam change and a production incidence estimate for the depth refusal. The [strategy](RESEARCH_STRATEGY.md) flags the closure of First Letters. | Select a new research priority. Register independent controls before new measurements and retain the disclosure limits. |
| High | [Training reads](../scripts/training/config.py) default to permissive recovery. The local Fr47 and Fr143 volumes and labels were absent. The [proofreader workflow](PROOFREADER_SESSION_RECORDS.md) still needs an agreed mapping from reviewed regions to training labels. | Test strict reads on pinned originals and settle label semantics, coordinate registration and the allowed failure budget before changing defaults. |
| Medium | Three expected failures document a [partial TIFF pair](../tests/test_band_submission.py), a [sampler left running](../tests/test_studio_depth_sweep.py) in the original driver and an [upstream channel-axis error](../tests/test_mutex_data_contracts.py). | Use the [v2 launcher](#stop-the-studio-depth-sweep-sampler-on-failure) for sampler cleanup. Use the [v2 converter](#publish-band-tiffs-together) for standalone pairs. Verify a compatible upstream loader against [both CPU checks](#verify-mutex-channel-windows-before-training). Keep the original reproductions. |
| Medium | The [seam diagnostic](../scripts/afv_generator_seam_diag.py) runs at import and is pinned by hash. | Use the [isolated launcher](#run-the-pinned-seam-diagnostic-in-isolation) and verify the study inputs separately. |
| High | GitHub reported ten default-branch dependency alerts on push, three critical and three high. The alert API returned HTTP 403, so affected packages and applicability remain unverified. | Triage the [dependency alerts](https://github.com/jonmarrs/vesuvius-autoresearch/security/dependabot) by affected manifest and runtime. Test updates on the intended CUDA host. Representative GPU memory, production throughput and the full image remain unverified. |
| Lower | The base scan found absolute machine path strings in 94 non-archive scripts and package files, including comments. | See the [default-zone input fix](#validate-default-zone-smoke-inputs-before-conversion). Continue checking other commands. |
| Lower | Twelve groups of nonempty files were byte-identical. They include licenses, Zarr headers, submission copies, retired launchers, two spiral smoke scripts and candidate 009/010 fiber labels. The tracked `run.log.old` is about 11 MiB. | Verify label provenance and set a retention policy for old logs and copies. No duplicate was deleted solely on a hash match. |

See also the [December 12 integrated review](#integrated-project-review-2026-12-12-utc)
and [earlier owner decisions](#items-for-owner-review) for the original evidence.

The first pass started at `cc9dda42acdacaea39769ea56d0e8edd29d630b3`. The
follow-up includes main `f00cfc45` (the accepted November strategy and canvas
registration work). Villa remains pinned to
`ccb431818fa68059138f2c964ae299fc474ff116`.

This is a repository-wide inventory and automated scan, with focused manual
review of the training, inference, data, artifact-publication, developer and
proofreading workflows. It is not a claim that every line of research code,
every historical result or every possible defect has been independently verified.
No study data, model scores, frozen upstream sources or running research state
were changed. No new GPU experiment was run.

## December filing check (2026-12-21 UTC)

Villa [closed #2711 without merging](../reports/evidence/villa_open_prs_2026-12-21.json)
after 14 idle days. The live December check printed only #2933 as open but
passed the draft listing both PRs as open. It compared merge dates alone.
The monthly checker now verifies each linked top-level PR in the Open and
Closed without merge sections. The previous draft fails on #2711 and the
[revised draft](PRIZE_FILING_2026-12_DRAFT.md) retains the review, branch
measurements and cost separately from merged work.

Before filing, refresh the snapshot and rerun the live check. Only #2880
has merged this month so far. A production surface improvement from #2711
and the frequency of the #2933 failure in real inference remain unestablished.

## Coverage

The starting tree contains 3,227 tracked files: 999 Python files (213,528 lines),
158 shell scripts, 444 JSON files and nine YAML files, plus documentation,
images, patches and other artifacts. All tracked Python files parsed, all shell
scripts passed `bash -n`, and all JSON/YAML files parsed with their respective
loaders. Bash syntax checking does not establish POSIX-sh compatibility or
shell runtime correctness. Python's JSON loader accepts nonstandard NaN tokens;
the separate finite-value scan found four historical files containing them.

Mypy initially reported `Success: no issues found in 943 source files`. Its
configuration disables several error categories and ignores missing third-party
imports; this is useful coverage, not proof of type safety. Ruff initially
reported 95 findings: 66 in byte-preserved Villa sources, 18 in the retained
GP-winner reproductions and 11 elsewhere. The preserved sources must not be
reformatted just to obtain a green global lint result.

The curated runner originally selected 197 of 449 test modules. The two new
regression modules are now registered. Historical report/data tests outside that
registry were also attempted; their missing inputs and checkout-history
requirements are recorded below. Verification results and exact commands are
in the final section.

## Fixed in this change

| Problem | Evidence and resulting behavior |
| --- | --- |
| Regional inference could destroy inputs or corrupt its own artifacts. | Four new regressions initially failed: both single and ensemble commands accepted a checkpoint or the ink NPY as `--metadata_out`, then replaced it with JSON. Shared planning now protects checkpoints, the CT group and selected array, and the complete output family. It rejects path/inode/ancestor aliases and unsafe existing entries before inference and rechecks before invalidating old metadata. |
| Unrecordable checkpoint settings failed only after outputs had been replaced. | A NaN or set in an otherwise usable checkpoint configuration now fails finite-JSON preflight. The new tests require no inference or filesystem changes in these cases. |
| The proofreader launcher did not match pinned Villa. | It supplied `[16, 64, 64]` where Villa expects one integer cubic patch edge, inherited Villa's z=2500 default, looked up Villa relative to the caller's directory, overwrote a fixed config file and swallowed child failures. It now uses an explicit scalar edge, z=0, checkout-relative launch, a temporary config and the child exit code. Metadata-only checks reject mismatched 3D shapes, floating-point labels, oversized patches, overlapping output paths and nonempty previous sessions. These checks do not prove physical registration. |
| Developer checks depended on undeclared tools. | The default locked dev group now declares pytest, Ruff and Mypy; the existing no-sync Mypy hook can use the project tool. The augmentation pipeline's missing `fft-conv-pytorch` dependency is now declared; Numba and jsonschema are explicit rather than only transitive. These declarations retained existing runtime versions; the separate Lightning patch is recorded below. A launcher test now uses the active Python instead of assuming a checkout-local `.venv`. `make validate` and `make test-all` make the distinction from the existing smoke alias visible. |
| An unused partial-loading helper and stale documentation contradicted current inference/training. | Removed the prediction module's uncalled `load_compatible_state_dict` and its helper-only test; real inference continues to require strict weights. Corrected the pseudo-label docstring that still claimed PNG 128 had residual BCE/Dice weight. Regional CLI help now accurately requests a local volume. |

Path checks are snapshots, not locks. Regional publication remains a sequence of
writes with metadata last; interruption can leave incomplete outputs without a
success sidecar. No multi-writer or power-loss guarantee is added.

## Follow-up fixes against current main

- **Canvas publication:** the new correction CLI could replace either input,
  follow output links, leave a partial previous result after a write failure,
  or write `corrected.NPY.npy` when asked for `corrected.NPY`. Four input-alias
  cases, a failed-write case and the uppercase-filename case reproduced these
  defects. It now validates input/output separation before measurement and
  publication and stages encoded output before replacing an existing result.
  It preserves replacement permissions and returns the documented error status
  on encoding/storage failures. Direct and module launches use this checkout's
  helper modules when another editable checkout is on the import path.
- **Canvas value integrity:** nearest-neighbor warp and resize converted 64-bit
  categorical IDs through float64, changing IDs above 2^53. Linear interpolation
  could also wrap a saturated int64/uint64 value to the opposite endpoint.
  Categorical gathering now retains the original integer dtype and linear
  conversion assigns saturated endpoints before casting. Geometry is compared
  with OpenCV, including fractional offsets and zero-filled boundaries. Complex
  and nonnumeric input planes are rejected rather than cast to real intensities.
- **Tile planning:** regional inference now returns a sized lazy sequence,
  preserving row-major order, interleaved shards, indexing and slicing. The
  61,009-tile fixture allocated 5,489,925 traced bytes before this fix; a fresh
  measurement with the correct checkout allocated 1,012 bytes afterward.
  Production dry-run and regional planning share the same axis-count formula.
  These figures concern Python tile planning, not model or GPU peak memory.
- **Dependency patch:** PyTorch Lightning 2.6.1 was updated to 2.6.6, removing
  advisory `PYSEC-2026-3967` from the root lock's PyPI lookup. The other existing
  package versions were retained. The [dependency audit](../reports/dependency_audit.json)
  records the remaining versions, advisory IDs, aliases and known fixes; counts
  are advisory records and can include duplicates, not distinct exploitable bugs.
- **Operational messages and cleanup:** a forced exclusivity-guard override
  now reports that Villa jobs are still running. Removed the unreferenced
  [legacy augmentation wrapper](https://github.com/jonmarrs/vesuvius-autoresearch/blob/6320a32f818caa61dd1d67ecd07c617b09c73c13/scripts/training/vesuvius_augmentations.py), which could silently
  substitute an identity transform. The maintained augmentation path remains in
  `scripts/training/train.py`. Fixed eleven non-preserved Ruff findings; the
  remaining 84 are in preserved Villa or retained GP-winner reproductions. The
  native-retry record guard still verifies the same source URL and supports
  both dictionary spellings instead of depending on formatting.
- **Lifecycle regression stability:** the repeated-stop test used a two-second
  child write deadline, so suite scheduling delays could let the child write
  before either stop. It now gates the write on actual loop settlement and
  still requires the process to be dead at settlement. Supervisor behavior
  was unchanged.

Main's accepted November strategy resolves the previous audit's stale-strategy
item. This is an upstream change included in the follow-up, not a newly measured
research result. Historical scientific artifacts and frozen Villa files were
kept unchanged.

## Labeling and registration follow-up

This pass continues from `41f55bf7`, on the same audit branch.

- **Prediction-to-label handoff:** inference writes `REGION_meta.json` beside
  `REGION_ink.zarr`, but the label generator looked only for
  `REGION_ink_meta.json`. Real producer fixtures reproduced acceptance of partial
  prediction records and failure to record complete ones. The generator now
  checks the canonical and legacy sidecars plus any explicitly selected record.
  Contradictory or broken sidecars fail; recognized producer outputs require a
  run sidecar, including after interrupted publication. Bare external map names
  retain their documented caller-declared contract. Valid local file URIs are
  normalized for source comparison, and all checked records are retained in label
  provenance. These checks do not attest pixel contents or physical registration.
- **Prediction input preflight:** incorrect shape or unsupported dtype could be
  discovered after loading CT and the prediction. Metadata-only fixtures with
  100,000-by-100,000 prediction planes now reject before either payload is read.
  The labeling algorithm and intensity gates for supported inputs are unchanged.
- **Skeleton work outside the cube:** edges wholly outside any cube axis are
  skipped before recursive interpolation. Crossing and boundary-touching fixtures
  retain the existing voxelization. One synthetic 1,000-pixel disjoint edge on a
  3-by-4-by-5 cube allocated 2,571,721 traced Python bytes before culling and 4,073
  afterward, both producing no labeled voxels. This is not a real-data throughput
  or GPU measurement. A later pass below adds a budget for crossing edges.
- **Placement gates:** the standalone tool could return zero offset with a NaN
  score when every evaluation crop lacked foreground, and could report a reduced
  search boundary as an interior peak. Both implementations now reject nonfinite
  inputs and peaks pinned to requested/refinement bounds. The standalone tool
  also enforces coarse/crop checks already present in the registration gate, and
  uses the gate's nearest-neighbor resize lattice for odd dimensions. The gate's
  existing OpenCV sampling is retained. Unsupported search geometry is named;
  the standalone CLI returns status 2 without a score when placement is unknown.
  The gate's deliberate `strict=False` diagnostic boundary behavior remains.
  Existing historical placements were not remeasured.
- **Portable regression coverage:** the retirement inverse test now uses a
  sentinel fetch instead of slow live requests for a nonexistent segment. The
  handoff, standalone placement, implementation-parity and synthetic registration
  modules are included in the curated registry. With the later frame checks
  below it contained 207 modules; CLI retirement brought it to 208. The later
  regional resource checks bring the current registry to 210.

## Numeric diagnostics and skeleton resource limits

This pass continues from `5a6870a8` and resolves two entries from the review list.

- **Frame diagnostics:** oversized voxel-size strings could parse as infinity,
  optional bbox metadata could retain NaN/Infinity, and an oversized optional
  scale could raise instead of being omitted. Bbox squaring also overflowed for
  large but representable diagonals. Parsed voxel sizes now require finite
  positive values; optional invalid values are omitted, and `math.hypot` avoids
  intermediate square overflow. Output uses strict JSON. Unrepresentable derived
  ratios return an error status without a partial report, in both output modes.
  Ten regressions failed before these changes; all 47 frame-tool tests pass.
- **Crossing skeleton edges:** the previous disjoint-edge culling did not bound
  a long edge passing through the cube. Each edge now has an explicit
  `max_edge_samples` limit, default 65,537. A geometric preflight rejects clearly
  over-budget edges with ordinary pixel precision before recursive sampling,
  while an exact interval counter handles shallow recursion limits, coarse
  floating-point spacing and norm underflow. Exceeding the
  limit fails the whole run before label publication. No edge is silently
  omitted or sampled at a different spacing. Plans and label metadata record
  the limit; the CLI passes it through the process pool.
- **Compatibility:** 32 sample sequences and 32 voxel grids matched the parent
  commit exactly on synthetic edges within the default budget. Golden dyadic
  samples, recursion-limit boundaries and a real-SDK CLI refusal also have
  regression coverage. These checks do not establish real-data annotation
  quality or a total worker/volume memory bound.

## Archived launchers and portable CI

This pass continues from `c45acbec` and resolves two more review-list entries.

- **Retired v3 CLI:** both `v3_training/run_v3.py` and
  `v3_training/trainer.py` now explain the maintained training command and refuse
  execution with status 2 before importing ML packages or reading configuration.
  Direct and module launches, including `--help`, are checked from another
  working directory with import traps and an unchanged dummy configuration.
  The archived class implementation and YAML files remain for reference;
  retiring the CLI does not repair or validate its historical training methods.
  See the [archive contract](../v3_training/README.md).
- **Bounded CPU CI:** the [root workflow](../.github/workflows/cpu.yml) checks
  maintained-source lint and a nine-module portable profile, selected by the
  existing validation runner. The default remains the full curated registry.
  Profile-scoped globs fail if unmatched and cannot silently expand to research
  tests. A fresh Linux/Python 3.10 environment uses a small hashed dependency
  lock, pinned Actions, read-only repository permissions, no submodule checkout
  and explicit installation/test/job time limits. Frozen Villa and GP-winner
  sources retain their lint exclusions. Required-status branch protection and
  opt-in data/GPU jobs remain owner decisions; adding a workflow does not make
  its status a merge requirement.
- **CI dependency scope:** the [CI advisory snapshot](../reports/ci_dependency_audit.json)
  binds the requirements hash and records zero public PyPI advisory records
  across its ten pinned dependencies, with no skipped packages. This does not
  cover bootstrap tools, Actions, OS packages or the GPU research environment.
  The root-lock advisory migrations below remain unresolved.

## Regional resources and historical artifact disposition

This pass continues from `e38d2d6f`.

- **Independent accumulator limit:** both regional predictors now require
  `width * height * 12` bytes for three explicitly float32 blend planes to fit
  `--max_accumulator_bytes`, default 512 MiB. Preflight runs before model
  construction or CT reads, including default-z inference, skipped uncertainty
  export and tile shards. Checkpoints deserialize on CPU and the saved state
  is released after loading each model. Successful metadata records the byte
  plan. This caps persistent blend planes, not peak RAM/VRAM; model residency,
  activations, normalization, decoding and export temporaries are additional.
  The 4090 profiling/streaming decision remains open below. The
  [inference guide](VOLUME_INFERENCE.md#regional-output-planning) records the
  arithmetic, override and limitations.
- **Historical invalid fields:** the four identified JSON artifacts are retained
  unchanged as historical evidence, with explicit status in the
  [catalogue](../reports/HISTORICAL_ARTIFACTS.md) and its strict-JSON
  [digest/pointer record](../reports/historical_artifact_status.json).
  It identifies all 30 nonfinite fields. The old queue is unusable as a ranking;
  the other artifacts contain partial historical metrics with undefined fields.
  No value was filled with zero or regenerated. Unaffected finite fields keep
  their original scope and were not newly validated. New measurements need
  separate versioned outputs and retained source inputs. This resolves the
  review-list choice about retaining versus regenerating these four files.
- **Portable coverage:** the allocation-free byte arithmetic is included in the
  portable profile, which now has ten modules. The new predictor preflight
  regressions require the separate research review environment. Default full
  selection remains the 210-module curated registry.

## Research-test prerequisites and recovery checks

This pass continues from `1d1465fb` and resolves the classification/provisioning
decision for the missing-input failures identified above.

- **Explicit prerequisites:** corpus-dependent tests in fifteen probe modules
  now name `spiral_patches` or `spiral_rays`. Historical render and preserved
  source comparisons name their immutable Villa commits. Missing declared inputs
  skip by default with the missing paths/refs; `--require-research-inputs` makes
  them fail for selected checks. It does not require inputs for deselected tests
  or change unrelated legacy skip policies. All numerical test-function bodies
  in those probe modules are unchanged. Three source-inspection guards no longer
  depend on the patch corpus and now execute without it.
- **Strict history checks:** prerequisites require Villa's own repository, so a
  hash resolving in the parent cannot satisfy the gate. Read-only probes prohibit
  transport and have timeouts; marked tests disable implicit lazy fetch. After
  commit preflight, a missing preserved-source blob fails instead of skipping
  the remaining byte comparisons. Temporary-repository tests cover these failure
  modes without presenting synthetic history as original-study evidence.
  Git probes and temporary-repository operations ignore inherited repository/index
  selectors from hooks while retaining authentication and guard configuration.
- **Portable recovery precheck:** ref acceptance now uses a temporary Git
  repository, and absence uses a temporary missing path rather than a developer's
  home directory. Every precheck test forces an unattainable capacity threshold,
  preventing an accidental render on a large host. The validation registry now
  includes 212 modules; its portable profile includes twelve.
- **Provisioning and scope:** the [research-test guide](RESEARCH_TESTS.md) lists
  the original corpus paths, historical commit requirements, explicit history
  provisioning and strict/selective commands. Skips are unavailable coverage,
  not scientific passes. These declarations do not certify payload provenance,
  provide missing originals, migrate all legacy skips or establish that every
  research test is portable. Data onboarding and new scientific runs remain
  separate review items below.

## Items for owner review

The seven remaining items below are in suggested work order, not a claim that
each has caused a measured scientific failure.

| Priority | Finding and source | Recommended decision / next check |
| --- | --- | --- |
| High | **Remaining dependency advisories need applicability review.** The [December 3 lock review](#update-the-dependency-review-after-the-python-311-migration-2026-12-03-utc) records the completed Python 3.11 and dependency migrations and removal of Windows resolution. The current review focuses on Torch, Accelerate and alerts associated with the preserved Villa requirements. | Confirm the live GitHub alert list with authorized access. Evaluate applicable Torch fixes against CUDA and model compatibility, track an Accelerate fix, and assess alerts from the preserved Villa requirements using that manifest's role. Review scope and earlier advisory snapshots are linked below. |
| High | **The human-feedback loop is incomplete.** Regional uncertainty describes a single plane with a source offset, and the proofreader expects aligned 3D categorical labels. Opt-in [session records and export checks](PROOFREADER_SESSION_RECORDS.md) bind input bytes, check each approved TIFF pair against the log and CT, and can verify agreement between approved label TIFFs and their edited Zarr crops. | Choose whether feedback will use 2D ink windows or 3D segmentation labels, then define coordinate transforms, label semantics and ingestion into the [training inputs](../scripts/training/input_paths.py). Resume needs a separate contract for Villa's grid snapping, pending entries and incomplete GUI-setting history. Physical alignment and label correctness require their own review. |
| Medium | **Regional peak memory and ensemble residency still need representative GPU measurements.** [Single](../scripts/inference/predict.py) and [ensemble](../scripts/inference/ensemble_predict.py) cap three persistent float32 blend planes and load saved state on CPU. The opt-in [regional profiler](VOLUME_INFERENCE.md#regional-memory-observations) now records process RSS, OS lifetime high-water RSS and selected-device PyTorch allocator peaks through the latest metadata observation. Synthetic CPU checks preserve output probabilities exactly; the CUDA path has only mocked API coverage. Whole-region arrays and all ensemble members remain resident during tiling. Both regional commands release model references before normalization. | Run `--profile_memory` on the 4090 with representative source/model/export settings before choosing streaming accumulators or sequential member residency. The 512 MiB cap remains an acceptance policy. CPU lifetime peaks include earlier process work; CUDA allocator peaks exclude other allocators/processes and device-context overhead, and are not independent phase peaks or fit guarantees. The [scratch CUDA probe](VRAM_PROBE.md) is a separate forward/backward path. [Production](../scripts/production_predict.py) now supports the same observation schema with `--profile-memory`. Representative GPU and full-scroll measurements remain open. |
| Medium | **Broader scientific validation is still needed after earlier correctness changes.** The [registered renderer-v2 check](../reports/render_revalidation_review_2026-11-17.md) now supplies a new real-source compatibility measurement: one fixed PHerc1667 interior crop, center-plane NCC 0.78897, complete depth support, and a bitwise offline replay. This is not a repeat of the historical whole-segment/depth experiments. The [surface-renderer guide](SURFACE_RENDERER.md) and [confidence-analysis guide](CONFIDENCE_REPRODUCIBILITY.md) retain those limits. Placement gates now decline additional boundary-limited results. | Use the new reading only within its fixed-crop compatibility scope. Rerun the confidence analysis and any broader renderer/placement comparison before using its historical number to justify a research direction. Preserve original artifacts and register new methods separately. No accuracy, independent registration, depth-direction or whole-scroll claim follows from the crop check. |
| Medium | **Training read-failure defaults and recovery still need a decision.** The trainer supports `strict_training_reads: true` for labeled and active UA-MT inputs, and records the selected policy. Validation checks the bytes it parses for explicit catalogs and decodes for labels and masks. The [Frag1 failure exercise](#validation-image-identity-and-frag1-read-failures-2026-11-22-utc) shows that strict reads catch a short encoded chunk and that [prepared fragment verification](TRAINING_DATA_IMPORT.md#verify-a-prepared-fragment) also catches missing chunks. | Decide whether to adopt strict training by default after a source-pinned real-data run, or add bounded retries/skips with an explicit failure budget. The default uses counted legacy fallbacks for CT read failures. Review copied or overlapping crops and remote source identities separately when establishing split independence. |
| Medium | **The prepared precision contract needs adoption in a future registration.** The as-run [Finding 111 calculator](../repro/first_letters/pherc0841/surface_control.py) rounds AUC before its decision. The new [v2 calculator and contract](SURFACE_CONTROL_V2.md) retain full precision for sweep selection, stored metrics and P1/P2, with presentation-only rounding. Synthetic CPU checks reproduce and correct the boundary case without changing the published study. | Pin v2 and its helper sources in a new registration before a new measurement. Preserve the as-run code/records; historical rounded sweeps cannot be used as v2 inputs. The published held-out verdict is unchanged, and no original-data v2 run has been performed. |
| Lower | **Dependency and archive maintenance need a scope decision.** The default environment includes CUDA, notebook and broad research dependencies. The [command inventory](COMMANDS.md) records runtime, checkout/wheel, Villa and side-effect requirements for 28 reviewed entry points and modes. The maintained Ruff findings are fixed; preserved/upstream reproductions retain their historical lint backlog. The two root demo/evidence generators now refuse execution before scientific imports or writes; their [original source](../scripts/archive/legacy_figures/README.md) is retained byte for byte. | Use the inventory and current Python/platform scope to design and test dependency closures before splitting CPU/GPU/research extras. Review upstream synchronization/releases for the placement-check and scroll-frames subtree fixes, required-status branch protection for the CPU job, and opt-in data/GPU CI provisioning. The [unimplemented registration/nnUNet launchers](UNSUPPORTED_LAUNCHERS.md) now refuse execution and retain their original source. Keep byte-preserved sources and measured reproduction scripts distinct from maintained code; do not bulk-delete reports, logs or reproductions solely because they are not imported. |

The new First Letters image, mesh and surface controls are recorded in the
[current strategy](RESEARCH_STRATEGY.md). They supply real-data evidence for
that campaign; they do not rerun the older surface-renderer/confidence studies
or validate the separate training-data importer. Broader remote-URI identity
normalization also remains a source-contract decision: the Python volume
wrapper currently supports local inputs, and version/query distinctions must
be considered before remote training is enabled.


## Verification record

Validation uses Python 3.10.21 and Torch 2.9.1 CPU in the isolated review
environment. Scientific training inputs and a GPU were unavailable. The local
review environment initially lacked some locked dependencies, and its AWS SDK
versions differed from the lock; those were corrected before the curated rerun.
Socket-based checks needed network-capable sandbox execution even though the
SDK tests stub the service and no live S3 test was opted into.

The complete 199-module curated run finished with
`6 failed, 5307 passed, 41 skipped, 1 xfailed` in 665.71 seconds. Four failures
were missing review-environment jsonschema/imagecodecs, one exposed the missing
augmentation dependency chain, and one exposed a test hardcoding
`.venv/bin/python`. That interpreter assumption and the undeclared FFT package
were fixed; the failing modules were rerun after installing their locked
requirements. The final recheck results are recorded below.

The 252 outside-registry modules were attempted separately, with an interrupted
run reporting `37 failed, 2098 passed, 104 skipped`. The failures require missing
local measurements or old Git revisions. The remaining research modules ran as
`1 failed, 271 passed, 5 skipped` (the additional failure was the absent
preserved-source commit), and the registration selection passed `33 passed`.
These are partial/split runs and must not be described as one passing full
research suite.

The changed-workflow selection passed `368 passed` in 100.59 seconds across
nine curated modules. Mypy passed on 948 source files. The documentation guards
passed `138 passed, 1 skipped` (the skip needs the original spiral corpus).
Ruff passed on the changed Python files. The final failed-module recheck passed
`209 passed` in 39.40 seconds; smoke passed `9/11 passed, 2 skipped, 0 failed`
in 19.4 seconds. Its two skips need local training CT/ink labels. All six failures
from the completed curated run are resolved, but the whole suite was not repeated
after these fixes. No GPU, GUI interaction, full-scroll throughput, standalone
wheel installation or missing-corpus/historical-commit integration was verified.

Commands used for the completed curated run and final workflow checks (the
absolute interpreter/cache paths identify the review environment):

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py -- --tb=short -o faulthandler_timeout=90

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py --match '*regional_artifact_plan*' --match '*proofreader_launcher*' --match '*volume_inference_contracts*' --match '*uncertainty_handoff*' --match '*predict_checkpoint_loading*' --match '*production_artifact_plan*' --match '*candidate_ranking_contracts*' --match '*ranked_inference_planning*' --match '*validation_runner*' -- --tb=short

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_geometry_handoff_contracts.py tests/test_interpolation_drivers.py tests/test_autoresearch_measurement.py -q --tb=short

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/smoke_test.py

/workspace/.vesuvius-review-env/bin/python -m mypy . --explicit-package-bases --namespace-packages --python-executable /workspace/.vesuvius-review-env/bin/python

env UV_CACHE_DIR=/workspace/.vesuvius-review-cache/uv uv lock --check --offline --python /workspace/.vesuvius-review-env/bin/python
```

Interpretation: path/metadata preservation and launcher behavior have regression
coverage; resolved integration/dependency failures were rerun; smoke exercised
both augmentation backends and loaded all 288 checkpoint tensors. The lock check
passed, with no pre-existing package version/source changes. These checks do not
supply the missing real-data evidence identified in the review table.

## Follow-up validation

The earlier verification section describes the first pass. Against current
main, the full **202-module curated suite** completed with
`2 failed, 5402 passed, 41 skipped, 1 xfailed` in 847.32 seconds. One failure
was the wall-clock lifecycle assertion described above. The other was the
temporary-file mode guard reading the deleted wrapper from `git ls-files`
before its deletion was staged; the final index resolves that mismatch.

The final six-module recheck passed `126 passed` in 33.43 seconds, covering
both failed modules, canvas publication/value contracts, lazy tiles, the
exclusive guard message and the retry record guard. After the lifecycle
assertion was changed, its entire module also passed `38 passed` in 20.23 seconds,
and the repeated-stop case passed ten separate isolated runs.
All failures from the completed curated run are resolved; the whole suite
was not repeated after these final changes. A separate six-module workflow
selection passed `269 passed` in 39.95 seconds. Results from overlapping runs
are not additive.

Smoke passed `9/11 passed, 2 skipped, 0 failed` in 17.3 seconds and loaded all
288 checkpoint tensors; the skips still require local CT/ink labels. The
documentation guard selection passed `138 passed, 1 skipped` in 74.58 seconds.
The skipped guard needs the original spiral corpus.

Configured Mypy passed on 952 source files. Ruff check and format passed on all
27 changed Python files. The whole-repository Ruff scan has 84 findings, all in
the preserved Villa and retained GP-winner reproductions. The offline lock
consistency check passed (255 packages); Lightning is the only pre-existing
package whose version changed. The advisory report's lock hash and record
totals were checked against the final lock and report contents.

Exact commands for the full run and final failed-module/workflow recheck:

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py -- --tb=short -o faulthandler_timeout=90

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_loop_lifecycle.py tests/test_file_modes.py tests/test_canvas_artifact_contracts.py tests/test_region_tile_iteration.py tests/test_guard_heavy_analysis.py tests/test_check_retry_cycle.py -q --tb=short

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_loop_lifecycle.py -q --tb=short
```

The [advisory report](../reports/dependency_audit.json) is a dated public PyPI
lookup of the exported non-dev root lock on Linux/Python 3.10. The before/after
raw advisory record counts were 198 and 197 after the Lightning patch. Neither
those counts nor the supplementary Torch lookup establish exploitability.
The lookup used `pip-audit 2.10.1`; export and audit commands were:

```sh
env UV_CACHE_DIR=/workspace/.vesuvius-review-cache/uv UV_PYTHON_INSTALL_DIR=/workspace/.vesuvius-review-python uv export --python /workspace/.vesuvius-review-env/bin/python --locked --no-dev --no-hashes --no-emit-project --format requirements-txt --output-file /tmp/vesuvius-audit-runtime-requirements-after.txt

env UV_CACHE_DIR=/workspace/.vesuvius-review-cache/uv UV_PYTHON_INSTALL_DIR=/workspace/.vesuvius-review-python UV_TOOL_DIR=/workspace/.vesuvius-review-cache/tools uv tool run --python /workspace/.vesuvius-review-env/bin/python --from pip-audit pip-audit --cache-dir /workspace/.vesuvius-review-cache/pip-audit -r /tmp/vesuvius-audit-runtime-requirements-after.txt --no-deps --disable-pip --progress-spinner off --timeout 15 --format json --output /tmp/vesuvius-pip-audit-after.json
```

The audit command returned status 1 because advisory records remain; this is
not a passing security check.
The GPU, missing data/history, GUI, wheel and real-data limitations above
still apply.

## Labeling and registration verification

The final curated selection covers ten of the 206 registered modules and passed
`320 passed, 10 skipped` in 19.12 seconds. The skips are the optional WebKnossos
checks in the base review environment. A separate SDK run using WebKnossos 3.4.1
and lock-constrained dependencies passed the entire fiber-label module:
`67 passed` in 11.67 seconds, including those ten checks. An additional isolated
retirement regression run passed `4 passed` in 0.91 seconds. These overlapping
counts are not additive.

The SDK dependencies were installed in a separate temporary directory. Combining
that directory with the base review environment's newer Pydantic caused an
import-time typing-extensions conflict, so the base and SDK checks were run
separately. This does not constitute validation of a complete GPU lock install.

Configured Mypy passed on 953 source files; Ruff check and format passed on all
ten Python files changed in this pass. Smoke passed
`9/11 passed, 2 skipped, 0 failed` in 13.0 seconds. Its skips still require local
CT/ink labels. The full curated suite was not repeated for this pass. GPU,
real-data placement remeasurement and standalone upstream publication remain
outside the verified scope.

The final documentation guards passed `138 passed, 1 skipped` in 30.80 seconds
(the skip requires the original spiral corpus). File-mode guards passed
`11 passed` in 3.45 seconds. Ruff check and format also passed across all 36
Python files in the cumulative PR.

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py --match '*volumetric_label_contracts*' --match '*pseudo_label_prediction_handoff*' --match '*fiber_label_generation*' --match '*label_edit_proposals*' --match '*placement*' --match '*sota_register.py' --match '*sota_registration_gates*' --match '*sota_gt_register*' --match '*validation_runner*' -- --tb=short -o faulthandler_timeout=90

env PYTHONPATH=src:/tmp/vesuvius-review-sdk OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_fiber_label_generation.py -q -rs --tb=short

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /workspace/.vesuvius-review-env/bin/python -m pytest tools/placement_check/test_placement_check.py tests/test_placement_impl_parity.py tests/test_sota_register.py tests/test_sota_registration_gates.py tests/test_sota_gt_register.py tests/test_retirement_shared.py -q --tb=short
```

The last command passed `92 passed` in 18.81 seconds. All scientific fixtures in
these new regression checks are synthetic; no eligible scroll imagery or
research measurement was produced or published.

## Numeric and resource-limit verification

The final six-module curated selection passed `292 passed, 11 skipped` in 8.10 seconds.
The eleven optional SDK checks in the base environment were covered separately:
the complete fiber-label module passed `81 passed` in 10.06 seconds using the
lock-constrained WebKnossos SDK directory. Counts overlap and are not additive.
The new frame suite passed all 47 tests, including ten cases that failed before
the numeric fixes. The sample-budget regressions initially reported ten failures
and one SDK-dependent skip before implementation.

Author review also reproduced three false rejections in the first geometric
preflight: adjacent large float64/float32 coordinates and a tiny custom-step
case whose legacy norm underflows. The fast estimate now applies only to
ordinary pixel precision and uses a conservative margin. All other cases use
the exact counter, preserving those within-budget legacy samples without
removing the hard limit. The final counts above include the three regressions.

Configured Mypy passed on 953 source files, and Ruff check/format passed on all
38 Python files in the cumulative PR. Smoke passed
`9/11 passed, 2 skipped, 0 failed` in 10.3 seconds; the skipped dataloader checks
need local CT/ink labels. The full 207-module curated registry was not rerun.
GPU, Windows process pools, real-data label quality and independent upstream
releases remain unverified.

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py --match '*scroll_frames*' --match '*fiber_label_generation*' --match '*label_edit_proposals*' --match '*volumetric_label_contracts*' --match '*pseudo_label_prediction_handoff*' --match '*validation_runner*' -- --tb=short -o faulthandler_timeout=90

env PYTHONPATH=src:/tmp/vesuvius-review-sdk OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_fiber_label_generation.py -q -rs --tb=short

/workspace/.vesuvius-review-env/bin/python -m pytest tools/scroll_frames/test_scroll_frames.py -q --tb=short
```

The differential check compiled only `_interpolate_adaptive` and
`_fill_volume_for_tree` from parent `5a6870a8`, with NumPy in their namespace. For
32 endpoint pairs from `default_rng(17).uniform(-3, 8, (2, 3))`, both the sample
sequences and 3-by-4-by-5 voxel grids matched the current implementation exactly.
This check uses synthetic geometry and does not replace a corpus measurement.

The final documentation guard selection passed `138 passed, 1 skipped` in 33.03
seconds (the skip needs the original spiral corpus). File-mode guards passed
`11 passed` in 3.90 seconds, and `git diff --check` passed.

## Portable CI and retirement verification

The new launcher/profile regression selection passed `44 passed` in 2.00
seconds, after initially reproducing eleven failures. A separate source
snapshot, without Villa's checkout or research data, installed only the ten
hashed CI dependencies into a new Python 3.10 environment. The portable profile
passed `234 passed` in 24.06 seconds with plugin autoload disabled and no skips.
Torch, CuPy, SciPy, Zarr and the Villa package were absent. Maintained-source
lint also passed there. This local run exercises the workflow commands; it is
not evidence of a completed hosted GitHub run.

`actionlint 1.7.12` accepted the workflow. Configured Mypy passed on 955 source
files. Inventory/coverage checks passed `19 passed` in 35.41 seconds, file-mode
guards passed `11 passed` in 29.95 seconds, and smoke passed
`9/11 passed, 2 skipped, 0 failed` in 15.1 seconds. The smoke skips still require
local CT/ink labels. The full 208-module curated registry was not repeated.
No training, GPU, corpus or historical-method claim follows from these checks.
The documentation guard selection passed `138 passed, 1 skipped` in 30.53
seconds; that skip still requires the original spiral corpus. Ruff format
accepted all 42 Python files in the cumulative PR, and `git diff --check` passed.

Reproduction commands for the isolated snapshot and the profile regressions:

```sh
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-portable-ci-env/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60

/tmp/vesuvius-portable-ci-env/bin/ruff check . --extend-exclude repro/villa_preserved,repro/gp_winner

/workspace/.vesuvius-review-env/bin/python -m pytest tests/test_v3_retirement.py tests/test_validation_runner.py -q --tb=short

/tmp/vesuvius-actionlint/actionlint .github/workflows/cpu.yml
```

The snapshot commands run from `/tmp/vesuvius-portable-ci-checkout`; the others
run from the audit checkout. The CI advisory lookup used the same `pip-audit`
options documented above, with `requirements/ci-cpu.txt` as the input and a
separate report. It returned status 0; the root-lock audit still returns 1.

## Regional resource and historical-status verification

The nine-module inference/production/runner selection passed `329 passed` in
155.42 seconds. After adding two more fixtures for checkpoint-derived default
dimensions, the complete ten-case preflight module and registry/file-mode
guards passed `28 passed` in 66.83 seconds. These overlapping counts are not
additive. The refusal fixtures use synthetic checkpoint/volume inputs and
traps for CT reads and model construction; they do not allocate the requested
oversized arrays or reproduce a physical GPU OOM.

The ten-module portable profile passed `254 passed` with no skips in 53.71
seconds in a separate source snapshot and the existing minimal hashed CI
environment. Its twenty resource-planning tests need no ML dependencies.
Maintained-source lint passed there too. Configured Mypy passed on 958 source
files. Smoke passed `9/11 passed, 2 skipped, 0 failed` in 45.9 seconds; the two
skips still need local CT/ink labels. Documentation guards passed
`138 passed, 1 skipped` in 91.51 seconds; that skip needs the original spiral
corpus. The full 210-module curated registry was not repeated.

The four original historical files were compared byte for byte with `e38d2d6f`,
and their hashes and all 30 catalogue pointers were checked against those
bytes. The new catalogue parsed as strict JSON. This verifies its disposition
record, not scientific validity or strict interchange of the original files.
No GPU measurement, full-scroll memory/throughput claim or regenerated metric
was produced.

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py --match '*regional_*' --match '*volume_inference_contracts*' --match '*uncertainty_handoff*' --match '*predict_checkpoint_loading*' --match '*production_predict*' --match '*production_artifact_plan*' --match '*validation_runner*' -- --tb=short -o faulthandler_timeout=90

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_regional_resource_preflight.py tests/test_validation_suite_covers_the_loop.py tests/test_file_modes.py -q --tb=short

env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-portable-ci-env/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60
```

The last command ran from `/tmp/vesuvius-portable-budget-checkout`; the others
ran from the audit checkout. This local portable run is separate from hosted
GitHub verification recorded on the PR.

## Research prerequisite verification

The nineteen-module affected selection passed `95 passed, 65 skipped` in 21.15
seconds. The skips explicitly name unavailable original study files or historical
Villa commits; they are not passing scientific comparisons. After adding the
late-blob regression, the complete prerequisite-policy module passed
`15 passed` in 4.84 seconds. Recovery, runner, registry and file-mode controls
passed `58 passed` in 10.90 seconds. These selections overlap.

Strict mode was exercised on the real patch-presence and preserved-source
tests: both missing prerequisites correctly produced setup errors and status 1,
with neither claim counted as passing. A temporary repository also reproduced
the parent commit's late skip when a source blob was missing after valid commit
preflight. The new regression requires failure instead. AST comparison against
`1d1465fb` confirms identical numerical test-function bodies across all fifteen
changed probe modules.

The twelve-module portable profile passed `274 passed`, with no skips, in
43.74 seconds from a separate source snapshot and the unchanged minimal hashed
CI environment. No Villa checkout, research corpus or ML dependency was needed.
Maintained-source lint passed there. Configured Mypy passed on 960 source files;
Ruff check and format passed on all 66 cumulative Python files. The offline lock
consistency check passed (255 packages); no runtime dependency version changed.

Smoke passed `9/11 passed, 2 skipped, 0 failed` in 23.8 seconds; the skips still
need local CT/ink labels. Documentation guards passed `138 passed, 1 skipped`
in 45.35 seconds; that separate legacy skip needs the original spiral corpus.
The full 212-module curated registry and full research tree were not repeated.
No original-corpus measurement, historical render equivalence or GPU result
was established in this pass.

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_probe_best_case_dr.py tests/test_probe_correlated_scatter.py tests/test_probe_cross_estimator_consistency.py tests/test_probe_exceedance_denominator.py tests/test_probe_is_corrected_scatter_physical.py tests/test_probe_nonparametric_surrogate.py tests/test_probe_onset_at_matched_correlation.py tests/test_probe_radial_span_mismatch.py tests/test_probe_real_patch_satisfaction.py tests/test_probe_real_patch_scatter.py tests/test_probe_real_residual_exceedance.py tests/test_probe_scatter_estimator_calibration.py tests/test_probe_self_consistent_exceedance.py tests/test_probe_spiral_satisfaction_empirical_transform.py tests/test_probe_spiral_satisfaction_onset.py tests/test_research_prerequisites.py tests/test_check_render_equivalence.py tests/test_villa_preserved.py tests/test_recover_arm_precheck.py -q -rs --tb=short -o faulthandler_timeout=90

/workspace/.vesuvius-review-env/bin/python -m pytest tests/test_research_prerequisites.py -q --tb=short

env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-portable-ci-env/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60
```

The last command ran from `/tmp/vesuvius-prerequisites-ci-checkout`; the others
ran from the audit checkout. The first command documents the affected selection;
its recorded count preceded the final late-blob test, which was covered by the
complete policy-module recheck.

Author review additionally covered inherited Git hook selectors: they must not
redirect a temporary test repository's commands into another index or object
store. After adding that regression, the final twelve-module portable run passed
`275 passed` with no skips in 33.35 seconds. It includes all sixteen policy tests
and the five recovery prechecks. Configured Mypy again passed on 960 files.

## Pre-merge review corrections

Review against main `f00cfc45` confirmed that commit `47ff96ec` on the existing
data-loss follow-up branch contained two fixes not yet incorporated here. Both
defects were reproduced against `538bb067`: its focused regressions reported
`25 failed, 8 passed` before the fixes. The commit was incorporated as `282f62fe`.

- **Actual image destination:** Matplotlib could append a default extension to
  a filename the artifact planner had validated, overwriting a checkpoint or
  sibling preview outside that plan. Planning now resolves the appended suffix
  and trailing-dot behavior, protects that actual path and supplies the planned
  format explicitly to both regional writers. Tests exercise the real savefig
  statement, aliases, case/default-format changes and both entrypoints.
- **Proofreader label IDs:** integer dtype alone did not prevent pinned Villa
  from truncating existing negative or greater-than-255 IDs when saving uint8.
  Wide/signed input labels now receive a complete bounded-block range scan;
  bool/uint8 inputs remain metadata-only. Valid wide labels are not rewritten.
  This does not restrict later human edits or establish physical registration.
  Both affected modules passed `70 passed` in 7.76 seconds after incorporation.
- **Zero-agreement placement:** a 136-by-135 synthetic fixture with a five-pixel
  displacement could produce a coarse four-pixel peak with zero full-resolution
  agreement when `refine=0`. The standalone tool returned it as located while
  the registration gate already refused. It now also requires positive final
  agreement. Two regressions failed before that guard; the 68-check standalone,
  parity and registration-gate selection passes, including a positive control
  that locates the true displacement with sufficient refinement.

The earlier and intermediate full-suite attempts were intentionally interrupted
when these fixes became necessary. They are not passing full-suite evidence.
The completed-run and follow-up verification are recorded below.

## Final review verification

The completed 212-module curated run reported
`1 failed, 5652 passed, 42 skipped, 1 xfailed` in 857.22 seconds. The failure
was `test_supervisor_reaps_term_resistant_descendants[True]`: its three-second
deadline expired while the leader waited for its worker's startup file. That
successful-exit test now allows fifteen seconds for interpreter/worker startup.
Its timeout-path case, descendant-liveness assertions and cleanup deadlines are
unchanged. The full lifecycle module passes in the final recheck.

Review also reproduced an immutable-ref gap in the new test prerequisites: a
hexadecimal branch named `deadbeef` could satisfy the gate while resolving to a
different commit. The fixture now requires the resolved hash to start with the
declared commit prefix. Both default and strict-mode regressions failed before
the fix and pass afterward.

The complete lifecycle and prerequisite modules passed `56 passed` in 25.13
seconds after those final changes. All failures from the completed curated run
are resolved; the whole registry was not repeated after the startup-test and
commit-prefix corrections. Counts from overlapping selections are not additive.
The separate lock-constrained WebKnossos SDK run passed all `81` fiber-label
tests in 68.19 seconds, including the optional SDK coverage absent from the
base environment. This is not a complete CUDA-lock or original-corpus run.

Configured Mypy passed on 960 source files. Maintained-source lint and the
cumulative 66-file format checks passed. Smoke passed
`9/11 passed, 2 skipped, 0 failed` in 16.5 seconds; skips need local CT/ink
labels. The documentation guards passed `138 passed, 1 skipped`; the skip needs
the original spiral corpus. Offline lock consistency passed (255 packages),
and dependency-report bindings plus the retained historical-artifact hashes
were verified. No historical artifact bytes changed relative to main.

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py -- --tb=short -o faulthandler_timeout=90

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_research_prerequisites.py tests/test_loop_lifecycle.py -q --tb=short

env PYTHONPATH=src:/tmp/vesuvius-review-sdk OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_fiber_label_generation.py -q -rs --tb=short
```

The seven remaining owner-review items, GPU/data/history limitations, and
non-transactional publication limits above still apply. The final hosted CPU
check and reviewed head are linked in the PR before merging.

## Local training-data import and figure retirement

This follow-up starts from merged main `90a1f029`. The new
[CPU local importer](TRAINING_DATA_IMPORT.md) accepts consecutive uint16 TIFF
planes and explicitly aligned binary PNG labels/masks. Planning captures and
decodes every source; building verifies those hashes again, writes and reads
back one CT plane at a time, and publishes a new directory only after success.
The parsed plan and its hash use the same captured bytes. Source/manifest changes,
shape/type mismatches, insufficient budgets and write failures refuse publication.
Build limits cannot be raised through the manifest. Planning also enforces the
reader's manifest-size limit before publishing a plan.

Output preserves uint16 values and original label PNG bytes. It records source
Z origin, but training coordinates remain output-relative. Geometry/chunk-storage
caps are acceptance limits rather than measured peak-memory or free-space
guarantees. Inputs must remain stable and writers serialized; the shared staged
publisher is not a crash-durable or concurrent-writer transaction. No data source
was downloaded, and no checkpoint/configuration or historical scientific result
was updated. A source-pinned download and verified real-fragment example remain
open in the onboarding item above.

The two unused root figure generators now refuse execution before scientific
imports or writes and direct callers to the maintained fiber workflow. Copies
under [legacy figures](../scripts/archive/legacy_figures/README.md) were compared
byte for byte with the originals at `90a1f029`; both SHA256 comparisons match.
Existing figures, measurements and reports are unchanged. Retaining historical
source does not validate its evidence.

Verification in the same isolated Python 3.10.21 CPU environment:

- Importer, retired entrypoints, existing converter and validation-runner tests:
  **140 passed** in 20.35 seconds. Synthetic fixtures cover direct command-line
  plan/build, the real volume reader and training dataset, uint16 extrema and
  endianness, binary-label rules, budgets, changed captures, aliases and cleanup.
- Loader, file-mode, validation-coverage and Villa component guards:
  **33 passed, 3 skipped** in 19.51 seconds. The skips need original local CT.
- The dependency-minimal portable profile: **283 passed** in 32.42 seconds.
  It now selects thirteen modules; the full curated registry selects 214.
  Importer tests require the full CPU scientific dependencies and are outside
  that portable profile. These selections are not a full curated rerun.
- Configured Mypy: **967 files**, no issues. Maintained-source Ruff and changed
  source formatting pass; the archived copies already match formatting without
  being rewritten. Offline lock consistency passes; dependencies are unchanged.
- Required nine-module documentation guards: **138 passed, 1 skipped** in 33.42
  seconds; the skip needs the original spiral corpus. Five additional/overlapping
  documentation and snapshot modules passed **60 tests** in 18.94 seconds.
  After staging all new files and completing this record, the documentation
  guards plus file-mode checks passed **149 passed, 1 skipped** in 33.88 seconds.
- Smoke: **9/11 passed, 2 skipped, 0 failed** in 13.2 seconds. Both skips need
  original CT/labels. No GPU, training, real-fragment conversion or new scientific
  measurement was performed.

Representative exact commands (all from the audit checkout):

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_surface_volume_import.py tests/test_legacy_figure_retirement.py tests/test_detector_conversion_contracts.py tests/test_convert_fragment.py tests/test_validation_runner.py -q --tb=short

env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-portable-ci-env/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60

/workspace/.vesuvius-review-env/bin/python -m mypy . --explicit-package-bases --namespace-packages --python-executable /workspace/.vesuvius-review-env/bin/python

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/smoke_test.py
```

The seven owner-review items remain, with local conversion and root-generator
disposition resolved and the corresponding rows narrowed. Dependency migrations,
human-feedback semantics, original-source onboarding, GPU profiling, packaging,
fresh scientific validation and the remaining maintenance decisions are still open.

## PR 403 review corrections

Review reproduced an undeclared TIFF transform: Pillow automatically applies
EXIF orientation, and orientation 3 rotated an 8×10 uint16 plane by 180° while
preserving its shape. Dimension checks and CT readback could therefore pass
while CT no longer matched the declared label grid. The new importer now requires
absent or identity orientation metadata on both TIFF CT and PNG labels/masks,
after header/pixel-budget checks and before accepting the image. Both planning
and building enforce this, including when a
rotated input has an updated, matching hash. The shared decoder's existing
converter defaults remain unchanged; this does not rerun historical conversions.

The input guide also clarifies that the optional binary mask guides thresholded
patch selection. Selected patches can overlap zero-mask pixels, ink-based
selection or patch catalogues can override the mask, and it is not a per-pixel
loss exclusion map.

The five-module affected selection above passed **150 tests** in 25.41 seconds,
including ten orientation regressions for CT, labels and masks, explicit
identity metadata and a re-hashed rotated build input. Configured Mypy passed
on **967 files**, and maintained Ruff passed. Final publication checks and
hosted CPU results are recorded on the PR. Missing original data and GPU
validation remain as stated above.

## Repeated whole-tree audit after PR 403

This pass starts from main `b1b9c365`. The tracked baseline contains **3,261
files**, including **1,021 Python**, **158 shell**, **447 JSON** and **10 YAML**
files. Every tracked Python file parsed, every shell file passed `bash -n`, and
JSON/YAML parsing found no syntax failures. The single script declaring POSIX
`sh` also passed `dash -n`; neither syntax check proves runtime correctness.
The same four historical JSON files still contain non-finite tokens; their
previous disposition and original artifact bytes remain unchanged.

The review combined those whole-tree scans with the full curated baseline and
manual checks of configuration, training/validation inputs, checkpoints, data
conversion, source imports, output publication and developer commands. An AST
reference scan followed by a project search found one unused private helper.
This is not a line-by-line certification of all historical experiments or the
pinned upstream repository, and no new GPU or real-fragment result was produced.

### Corrections

| Finding | Evidence and fix |
| --- | --- |
| Main training accepted its held-out volume as labeled input, and the UA-MT filter only compared literal strings. | A CPU probe of the real trainer reached validation construction with identical labeled/validation paths. A trailing-slash validation alias also survived the existing filter. A new stat-only split preflight refuses observable local aliases, ancestry and existing inode equality, plus matching remote resource identifiers. It runs before labels/GPU setup and is shared with workspace diagnostics. Disabled UA-MT inputs are not inspected. Copies, physically overlapping crops and different remote addresses remain unverified. |
| An experiment could replace the incumbent or other input while claiming the loop was untouched. | `save_cycle_checkpoints` accepted `best_model.pt` as `checkpoint_out`. New path checks protect loop weights/config/log/lock paths and named CT, label, mask, catalogue, pseudo-label, foundation and active-config inputs. The checks run before training and final saving; periodic CSV/step snapshots receive the active config path and are checked before evaluation/writing. Symlinks, hard links and special output files are refused. Ordinary experiment checkpoint replacement remains supported. These checks require serialized writers and are not filesystem locks. |
| The older uint16-to-uint8 detector converter still allowed Pillow's automatic TIFF orientation changes. | Source decoding now requires absent/identity orientation for CT and PNG labels/masks; failure preserves the preceding output generation. Readiness also rejects oriented converted images, even when manifest hashes match. New manifests record `source_orientation_policy`. Existing baked rotations cannot be inferred from output hashes; original-source review is still required. No old conversion or scientific score was rewritten. |
| The evidence-chain module retained an unused private numeric parser. | Removed `_as_float` after the AST scan and a project-wide reference search found only its definition. Existing evidence-chain and submission tests cover the maintained paths. No report or reproduction was deleted. |

The current owner table now lists **eight** items. It adds the explicit decision
about permissive training read/preprocessing failures. The other seven decisions
remain open, with dependency alert counts labeled as the latest observed banner
rather than a fresh applicability assessment.

### Verification

The complete, unchanged **214-module tracked baseline** passed **5,701 tests**,
with **42 skipped and one expected failure**, in 602.37 seconds. An initial
restricted-sandbox attempt was interrupted at an SDK fixture after
`1 failed, 2324 passed, 21 skipped, 1 xfailed`; its spawn/socket check also failed.
The successful rerun used socket-capable execution for SDK stubs, with no live
S3 test opted into. This was an environment requirement, not a product fix.

After corrections:

- Eleven affected modules passed **413 tests** in 58.40 seconds, including the
  real trainer's early refusal, checkpoint/periodic-save integration and
  read-only diagnostics. After the readiness follow-up, eight converter/evidence/
  submission/registry modules passed **309 tests** in 49.38 seconds. These
  selections overlap and are not a passing full-suite claim for the final tree.
- The minimal CPU profile passed **325 tests** in 31.47 seconds, with fifteen
  modules. The full registry now selects 216 modules. No CI dependency change
  was needed for the two new standard-library guard modules.
- Configured Mypy passed on **971 files**. Maintained Ruff, changed-file
  formatting and offline lock consistency pass; dependency versions are unchanged.
- Smoke passed **9/11, with 2 skipped and 0 failed**, in 12.7 seconds. Skips need
  the original local CT/labels. Final documentation/file-mode checks and hosted
  CI are recorded with the reviewable change before publication.

Final entrypoint review also propagated the active config path through the noise
probe and augmentation-ablation wrappers. Seven training/probe modules then
passed **311 tests** in 61.62 seconds, including actual ablation entrypoint refusal
before GPU setup. Mypy remained clean on 971 files. The documentation/file-mode
selection passed **149 tests with 1 missing-corpus skip** in 40.52 seconds.

Representative exact commands, from the audit checkout (the first and affected
training integration command used socket-capable sandbox execution):

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py -- --tb=short -o faulthandler_timeout=90

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_training_split.py tests/test_training_checkpoint_paths.py tests/test_training_data_sources.py tests/test_workspace_status.py tests/test_detector_conversion_contracts.py tests/test_convert_fragment.py tests/test_surface_volume_import.py tests/test_training_step_contracts.py tests/test_autoresearch_measurement.py tests/test_confidence_weighted_loss.py tests/test_validation_runner.py -q --tb=short

env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-portable-ci-env/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60

/workspace/.vesuvius-review-env/bin/python -m mypy . --explicit-package-bases --namespace-packages --python-executable /workspace/.vesuvius-review-env/bin/python
```

The baseline still leaves tests outside the curated registry, original study
inputs/history and GPU behavior with the previously documented coverage gaps.
Source-pinned scientific reruns, full-scroll performance and standalone-wheel
validation were not supplied by these CPU checks.

## Training read-policy follow-up

This follow-up continues PR 404 from `f549f4ac`. It narrows the training
read-failure review item without choosing a new default or recovery strategy.

Five synthetic regressions reproduced a strict-read propagation gap: the labeled
dataset was configured strict, but its underlying CT reader was permissive.
NaNs, float32 overflow, short depth/height and unsupported returned dtypes could
therefore pass the initial validation sample probe. All five tests failed before
the fix. Strict labeled datasets now pass the boolean policy to their volume
reader; normal strict reads still support CPU preprocessing. Worker serialization
retains the setting. This restores the intended validation preflight boundary;
it does not establish that a historical real-data run encountered these defects.

The optional `strict_training_reads` configuration field now selects strict
behavior for labeled and active UA-MT training readers. It defaults to `false`,
retaining legacy fallbacks; the new field is appended to preserve positional
configuration arguments. Invalid non-boolean values are rejected. Strict UA-MT
with unsupported Lasagna preprocessing is rejected before training begins.
Validation stays strict independently of the training setting.

Successful final and periodic checkpoints, run results and read-only workspace
diagnostics record `data_read_policy`; permissive-mode warning counts remain
available. Strict reads check returned chunks and requested preprocessing, not
physical registration, acquired-source completeness or holdout independence.
Aborting does not roll back earlier artifacts. The current configuration,
checkpoint, study reports and original evidence were not rewritten.

Verification in the existing CPU review environment:

- Nine affected loader/training/probe modules passed **391 tests, 4 skipped**
  in 123.12 seconds, including the five regression cases and worker serialization.
- Four compatibility modules passed **92 tests, 3 skipped** in 122.38 seconds,
  covering periodic checkpoint policy metadata, training steps and the importer.
- The dependency-minimal fifteen-module profile passed **331 tests** in 39.99
  seconds. An earlier concurrent run hit a 30-second subprocess startup timeout
  in an unchanged research-prerequisite fixture. The fresh rerun passed without
  modifying its timeout or prerequisite behavior.
- Mypy passed on **971 files**; maintained Ruff, changed-file formatting and
  offline lock consistency pass. No dependency versions changed.
- Documentation/file-mode guards passed **149 tests with 1 original-corpus
  skip** in 35.22 seconds.
- Smoke passed **9/11, 2 skipped, 0 failed** in 52.6 seconds. Original-data,
  optional GPU and original-corpus gaps remain; these selections are not a full
  final-tree curated rerun or a real-data failure-rate measurement.

Representative exact commands (the integration selection used socket-capable
sandbox execution for existing spawn/SDK tests):

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_preprocessing_contracts.py tests/test_volume_read_contracts.py tests/test_training_data_sources.py tests/test_workspace_status.py tests/test_autoresearch_measurement.py tests/test_noise_probe_contracts.py tests/test_noise_probe_pooled.py tests/test_loader_workers.py tests/test_vesuvius_loader.py -q --tb=short

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python -m pytest tests/test_confidence_weighted_loss.py tests/test_training_step_contracts.py tests/test_surface_volume_import.py tests/test_config_depth_band_fits_fragments.py -q --tb=short

env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-portable-ci-env/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60
```

The eight owner items remain, with strict training now an implemented option.
Adopting a different default, bounded retries/skips and real-data validation
remain decisions for a separate experiment; no GPU profiling was performed.

## PR 404 review corrections

The pre-merge review reproduced eighteen failing cases across three remaining
path-guard gaps, then corrected them:

- Existing local volume names containing colons, including URI-like names, now
  take precedence over URL interpretation, matching `FastVesuviusVolume`.
  Observable split aliases and checkpoint destinations inside those CT trees
  are therefore checked as local resources. Workspace diagnostics use the same
  precedence.
- Checkpoint protection derives annotation paths from the configured volume
  spelling. A volume symlink no longer shifts label, mask or catalogue guards
  to the CT target's parent while training reads beside the visible URI.
  The shared collision validator still resolves the CT tree itself.
- Reserved loop paths now include journals, temporary/recovery files, log files
  and the `sprint_logs` directory. Experiment checkpoints cannot replace this
  state; ordinary experiment checkpoint replacement remains supported.

A follow-up relative-checkout probe exposed a base-directory duplication in
annotation protection. Normalizing the explicit checkpoint-check base to an
absolute path fixes it; a regression checks both refusal and an allowed output
without creating directories. An actual trainer regression also verifies that
visible symlink labels are protected before GPU setup.

Review validation in the existing Python 3.10.21 / CPU Torch 2.9.1 environment:

- The thirteen-module affected selection passed **563 tests, 1 skipped** in
  74.71 seconds. After the relative-base follow-up, the final split/checkpoint/
  workspace selection passed **96 tests** in 0.91 seconds.
- The complete 216-module curated CPU run passed **5802 tests, 42 skipped,
  1 xfailed** in 594.99 seconds, using the full-suite command recorded above.
  That run collected/imported its tests before the final relative-base
  correction; the 96-test final selection covers that correction separately.
- Documentation/file-mode guards passed **149 tests, 1 original-corpus skip**
  in 69.39 seconds.
- Mypy passed on **971 files**. Maintained Ruff, formatting of all seven changed
  Python files and offline lock consistency pass. No dependencies changed.
- Smoke passed **9/11, 2 skipped, 0 failed** in 11.7 seconds; the skips require
  original local CT/labels.

These checks do not supply original-data or GPU validation. The eight owner
items remain; the live research checkout, original study files and checkpoints
were not modified.

## Whole-tree follow-up, November 13, 2026

This pass starts at main `9fa747c5f96a77481fc75d88292742ba15930218`, including
the First Letters reproduction and the recent canvas/fiber boundary fixes.
The isolated audit checkout keeps the original research checkout unchanged.

### Coverage and reproduced defects

The starting tree has **3279 tracked regular files**, including **1031 Python
files (222455 lines), 162 shell scripts, 448 JSON files and 10 YAML files**.
All Python files parsed, shell scripts passed `bash -n`, and JSON/YAML parsed.
There were no duplicate top-level Python definitions or JSON object members.
The same four previously catalogued historical JSON files retain non-finite
tokens. Header/structure checks passed for 245 images and ten NPY payloads,
and both ZIP archives passed CRC checks. These scans read the tracked tree;
manual review focused on maintained training, inference, data loading,
publication, configuration, developer and newly merged reproduction workflows.
They do not establish every historical result or exhaustively verify every line.

Six defects were reproduced with **29 initially failing regressions**:

| Defect | Correction |
| --- | --- |
| Unknown training architectures silently selected Gated UNet while retaining another architecture name in the configuration. | Shared architecture choices now reject unsupported names during config construction and before training/model setup. The known training-only names remain explicit. |
| Unknown augmentation modes silently used Albumentations. | Supported mode names are checked at config and augmentation boundaries, including configs mutated after construction. |
| The batchgenerators pipeline cache used only patch geometry, retaining the previous run's four configured scroll-transform probabilities. | The cache key includes those probabilities. Stand-in pipelines verify their effect on actual output tensors and reuse for an identical configuration. |
| Four-dimensional backbone logits became a seven-dimensional projection input. | Planar logits receive one depth axis; scalar and volumetric paths retain their behavior. Projection tests check finite outputs and gradients for all three ranks. |
| The default unused skeleton-distance limit was Infinity, making newly trained checkpoint configurations unpublishable by either regional predictor's finite-JSON guard. | Its inactive default is `null`; loading the legacy positive-infinity sentinel normalizes it to `null` for new runs. Finite legacy values remain recorded. Existing checkpoint bytes are not rewritten. |
| Depth-band matching disagreed with split checks for existing URI-like local paths, encoded file paths and remote level-zero aliases with queries. | Both now share a standard-library volume-location classifier. Local resources cannot also match the remote spelling under an alternate checkout base. Copies, physically overlapping crops and different remote resources remain unverified. |

Removed the redundant augmentation-cache initialization and the noise probe's
now-obsolete special-case omission of the unused infinity default. The strategy
and proposed roadmap now distinguish September's confirmed award from unrecorded
July/August totals, and distinguish the passed image-chain kill test from the
unrun mesh stage. No roadmap decision was adopted and no scientific figure changed.

### Verification and remaining limits

The pre-fix 216-module curated CPU baseline passed **5817 tests, 42 skipped,
1 xfailed** in 727.92 seconds. Before the shared path follow-up, six affected
modules passed **313 tests, 1 skipped** in 66.25 seconds. The shared-path
selection then passed **271 tests** in 48.28 seconds. These overlapping subset
runs do not substitute for the final complete validation record.

Final validation:

- The complete 216-module curated CPU suite passed **5849 tests, 42 skipped,
  1 xfailed** in 597.03 seconds, including all 32 added regression/control cases.
- The other 250 `tests/` modules passed **2528 tests, 155 skipped** in 564.68
  seconds. Their selection began before the final shared-identity extraction;
  the final curated run above covers the affected paths. Missing original
  spiral inputs, historical Villa revisions, ScrollGT targets and external
  checkouts remain skipped coverage. One real TimeSformer inference emitted the
  90-second faulthandler diagnostic and subsequently passed; the diagnostic was
  not a test failure or an enforced time limit.
- A new dependency-minimal environment, installed from the hash-pinned CPU
  requirements, passed **360 portable tests** in 27.76 seconds. Torch and Zarr
  were absent; the profile still contains fifteen modules.
- Documentation/file-mode guards passed **149 tests, 1 original-corpus skip**
  in 32.96 seconds. Maintained Ruff, formatting of all eleven changed Python
  files and offline lock consistency pass.

Exact final curated and minimal-profile commands, from this checkout:

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py -- --tb=short --junitxml=/tmp/vesuvius-nov13-curated-final.xml -o faulthandler_timeout=90

env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /tmp/vesuvius-nov13-portable/bin/python scripts/run_validation_tests.py --profile portable -- --tb=short --maxfail=1 -o faulthandler_timeout=60
```

The outside selection is every `tests/**/test_*.py` module absent from
`VALIDATION_TESTS`; it used the same CPU environment and `pytest -q`, with
`--tb=short --continue-on-collection-errors`, a JUnit report and the 90-second
faulthandler diagnostic. It recorded no collection errors or failing tests.

Mypy passed on **978 files**; maintained Ruff passed. Smoke passed **9/11,
2 skipped, 0 failed** in 12.3 seconds, with original-data skips. No new dependency
versions, running research state, measured artifacts or frozen sources changed.

At that stage there were nine owner-review items; the current table includes
later findings. This pass supplied no original-fragment/GPU runs,
full-scroll resource profiles, standalone-wheel support and historical-artifact
migrations were not supplied by this pass. In particular, old checkpoints whose
stored configs contain Infinity are retained unchanged; normalizing a new
training config is not a rewrite of an older artifact.

## Current-main integration and detector-loader follow-up

This pass integrated main `2a80588c` with the preceding audit fixes, yielding
review baseline `761e24c5`. Main adds the recorded PHerc. 343 mesh reproduction,
PHerc. 0841 surface control and further sampler/input tests. The roadmap now
identifies those completed controls and the next eligible-scroll detection
test. The strategy's older statement that the mesh stage's hardware capacity
was unmeasured now points to finding 110. Existing registrations, as-run
scripts, scientific records and the live research checkout were preserved.

### Inventory and confirmed corrections

The integrated starting tree contains **3328 tracked regular files**, including
**1043 Python files (226526 lines), 184 shell scripts, 450 JSON files, two
notebooks and ten YAML files**. Parsing, shell syntax, duplicate-definition and
duplicate-JSON-member checks found no new structural failures. The same four
catalogued historical JSON files retain NaN tokens. Structure/header checks
passed for 247 images, ten NPY payloads and both ZIP archives. This remains a
whole-tree inventory with focused manual workflow review, not independent
verification of every historical result or every line of upstream code.

Three defects were corrected:

- The detector padded an aligned axis by a whole extra tile. It now pads only
  to the next tile boundary. Original CT clipping, usable training tiles,
  label values, probability maps and coverage match the former recipe in the
  regression comparisons, including inputs aligned on one or both axes.
- The loader retained every padded CT plane while allocating a second stacked
  volume. It now fills one final zero-padded stack with per-plane temporaries.
  The full padded CT still resides in host RAM; this is not streaming inference.
- Coherence imports could select an already installed `vesuvius` module and
  depended on import order. The diagnostic now uses the shared private leaf
  loader for this checkout's Villa file. A missing pin raises ImportError for
  the optional diagnostic rather than falling back to another implementation.
  Ordinary imports preserve other callers' module/path state. Direct launches
  bootstrap this checkout, and the CLI adds explicit `--device cpu` support.

Seven new regression/feature cases failed before these changes; ten compatible-
output controls already passed. After correction, seven affected modules passed
**292 tests, 1 skipped** in 49.06 seconds. The detector-data module is now in the
curated registry, raising it to 217 modules; the portable profile stays at fifteen.

The [captured synthetic checks](../reports/repository_audit_2026-11-13_integrated.json)
bind the baseline/current loader source hashes and describe the input recipe:

| Input Y/X | Final CT array bytes, before → after | Traced peak bytes, before → after |
| --- | --- | --- |
| 256 × 256 | 6815744 → 1703936 | 13665025 → 1910991 |
| 264 × 264 | 6815744 → 6815744 | 13654475 → 7227323 |

The trace covers Python/NumPy allocations during loading. Package imports,
OpenCV/native allocations, whole-process RSS and GPU memory are outside its
scope. It is not a throughput measurement or a real-data GPU fit guarantee.

### Research-method observation retained for review

A valid synthetic rank-score field gives AUC **0.74996**. Finding 111's as-run
calculator records **0.75** before evaluating P2 and therefore reports
`LETTER_LEVEL_SIGNAL`; evaluating the threshold at raw precision gives
`BLOB_LEVEL_SIGNAL`. Its slid floor is 0.5083, so P1 holds in either case. The
published held-out AUCs, 0.7478 and 0.7194, remain below 0.75 and are unaffected
by this boundary example. The frozen method and its result were not rewritten.
The precision owner item calls for a versioned precision contract before a new
registered run uses this logic; the follow-up below prepares that successor.

### Verification

- All **217 curated modules** passed: **5933 tests, 42 skipped, 1 xfailed** in
  732.99 seconds.
- The other **253 test modules** passed: **2607 tests, 155 skipped** in 658.04
  seconds, with no collection errors. Original data, historical revisions and
  external checkouts remain unavailable coverage. These checks include the
  newly merged reproduction/analysis tests; they are not reruns of those studies.
- Mypy passed on **989 files**. Maintained Ruff, all five changed Python files'
  formatting and offline lock consistency pass. Dependency versions are unchanged.
- A fresh hash-pinned minimal environment passed **380 portable tests** in
  30.00 seconds, with Torch and Zarr absent. Smoke passed **9/11, 2 skipped,
  0 failed** in 15.8 seconds; skips require original local CT/labels.

The complete curated command used the existing CPU review interpreter:

```sh
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= MPLCONFIGDIR=/workspace/.vesuvius-review-cache/matplotlib XDG_CACHE_HOME=/workspace/.vesuvius-review-cache /workspace/.vesuvius-review-env/bin/python scripts/run_validation_tests.py -- --tb=short --junitxml=/tmp/vesuvius-integrated-curated.xml -o faulthandler_timeout=90
```

The outside selection used every `tests/**/test_*.py` absent from
`VALIDATION_TESTS`, with the same CPU/thread settings, `pytest -q --tb=short
--continue-on-collection-errors`, a JUnit report and the 90-second faulthandler
diagnostic. The ten current owner items above distinguish these software checks
and the newly merged campaign evidence from remaining real-data/GPU, interface,
dependency and future-method decisions.

## Review-item follow-up (2026-11-14 UTC)

This pass integrates main `bfbcae29`, including the owner's already measured
Finding 109 seam-confirmation record. That integration is separate from the
new engineering checks below. The live research checkout, historical
registrations, as-run calculators and measured scroll artifacts remain unchanged.

Two owner-review items advanced:

- **Precision:** the separate [v2 surface-control calculator](SURFACE_CONTROL_V2.md)
  compares full-precision AUCs for both sweep selection and P1/P2. JSON retains
  those floats; only sweep console rows round them. It rejects historical sweeps,
  recomputes the chosen row, binds the parsed choice bytes to their hash and
  recalculates verdict flags. Missing step records fail before data loading;
  invalid scores, undersized held-out classes and duplicate segment/gate names
  cannot produce a successful measurement. Exclusive output creation preserves
  an existing result even if it appears during calculation. Snapshot checks
  preserve historical geometry/constants and guard the original calculator's
  hash. This is a tested candidate for a new registration, not adoption or a
  remeasurement of Finding 111.
- **Dependencies:** the universal lock changes only Pillow **12.1.1 → 12.3.0**.
  The [migration review](../reports/dependency_migration_review_2026-11-14.json)
  binds both lock hashes and records a fresh, version-specific PyPI lookup:
  **93 → 58 raw Pillow advisory records**, with 35 removed IDs and no added IDs.
  Aliases can represent the same vulnerability. The November 10 whole-lock
  snapshot used an earlier advisory feed and must not be arithmetically combined
  with these counts. Remaining Pillow records include fixes requiring Python
  3.11. No new exploitability or full-lock advisory result is claimed.

The migration review also captures Python/platform blockers and the failed
Virtualenv 20.36.1 universal solve. Windows' selected WEBKNOSSOS/cluster-tools
requires typing-extensions below 4.13, while the candidate needs at least
4.13.2 on Python 3.10. Newer WEBKNOSSOS requires Windows tensorstore 0.1.76,
conflicting with this project's minimum 0.1.78. No markers, platform support or
SDK constraints were removed to force a resolution. A scratch cryptography
upgrade removed that package and downgraded its consumer instead of validating
the proposed major release; that scratch result was discarded.

### Verification

- Method, boundary, launcher and newly integrated Finding 109 tests passed
  **148 tests, 7 skipped** in 12.60 seconds. The missing study-input skips are
  unavailable coverage, not reruns of the scientific studies.
- Pillow 12.3.0 passed **486 workflow tests, 11 skipped** in 52.18 seconds and
  **133 importer/artifact tests** in 14.44 seconds. The skips need the optional
  WEBKNOSSOS SDK. Header/container checks passed for **247 tracked images**;
  they do not establish complete pixel decoding or scientific image validity.
- Mypy passed on **994 files**. Maintained Ruff and all three changed Python
  files' formatting pass. Offline universal lock consistency passes with only
  Pillow changed. The curated registry now has **218 modules**, with its
  portable profile unchanged at fifteen.
- The final v2, documentation/claim and file-mode guard selection passed
  **191 tests, 1 original-corpus skip** in 34.32 seconds. These selections
  overlap; their pass counts are not additive.
- Smoke passed **9/11, 2 skipped, 0 failed** in 10.8 seconds; skips require
  original CT/labels. The review interpreter uses Python 3.10.21, Torch 2.9.1
  CPU and Pillow 12.3.0. No GPU experiment, original-data v2 measurement, or
  Windows/macOS runtime validation was performed.

The new method and dependency changes use focused checks; the previous full
curated/outside-registry runs above remain the broader baseline. The ten owner
items now distinguish completed engineering preparation from adoption, migration,
physical registration, GPU profiling and new scientific measurements.

## Fresh audit after PR 422 (2026-11-14 UTC)

This pass starts at main `73c741a2`. It repeats the whole-tree structural
inventory and manually reviews data conversion/label preparation, detector
measurement/reporting, fiber tools, checkpoint cleanup, command launchers and
diagnostic scope. The [captured review](../reports/repository_audit_2026-11-14.json)
records the starting tree and reproducible defects. This is not a claim that
every line or historical scientific conclusion has been independently verified.

The initial tree contains **3341 tracked regular files**, including **1048
Python files (228725 lines), 185 shell scripts, 454 JSON files, two notebooks
and ten YAML files**. Python/shell/JSON/YAML structural checks passed, including
duplicate JSON members and duplicate top-level Python definitions. Header or
payload checks passed for **247 images, ten NPY files and two ZIP archives**.
Only the four already catalogued historical JSON files contain NaN constants;
they remain preserved. The scientific inputs and live research checkout were
not changed.

### Confirmed corrections

- **False registration success:** the cross-scan launcher imported an alignment
  function but never called it or wrote a transform. With importable dependencies
  it printed “Transform saved” and returned successfully; it also created the
  output directory before dependency checks. It now refuses execution with
  status 2 and directs users to the separate upstream manual-alignment workflow.
- **Unsafe, unintegrated nnUNet bridge:** the command only wrote a fixed temporary
  YAML. Evolving one parameter discarded unrelated template settings, and using
  that temporary path as input overwrote the input. Trainer generation and
  training existed only as comments; its default input was absent. It now
  refuses before reads/writes rather than presenting a working loop integration.
  Both launchers keep their flags, dependency-free help and
  [byte-preserved original source](../scripts/archive/legacy_launchers/README.md).
- **Invented CPU memory capacity and stale GPU peaks:** the memory search returned
  True without CUDA and printed batch 128/patch 384 as passing sizes. The
  [repaired probe](VRAM_PROBE.md) now requires CUDA, selects the requested device,
  resets each trial's peak, releases failed trial objects before cleanup, and
  distinguishes typed CUDA OOMs from other errors. Its scratch gated_unet
  forward/backward result excludes optimizer/data-pipeline costs and cannot
  establish production capacity or prize eligibility. No CUDA trial ran here.
- **Scope corrections:** the archived sprint board no longer repeats the obsolete
  global 64-pixel prize cap or treats the scratch probe as a production-capacity
  measurement. The archived nnUNet status now identifies the missing integration.
  Other historical results, registrations and measured artifacts are unchanged.

Fifteen regression/feature cases initially failed, including retirement/help
and preservation guards rather than fifteen distinct bugs. The focused
post-change selection passed **61 tests** in 5.08 seconds. It includes a real
small CPU model's forward/backward and controlled allocator/device/OOM tests;
the latter are software-lifecycle checks, not physical CUDA measurements.

### Verification and decisions still open

Mypy passes on **998 files**, and maintained Ruff passes. The validation
registry now has **220 curated modules** and **16 portable modules**; the new
launcher checks need only the minimal CPU test tools. Broader final checks are
recorded with the completion results below.

The ten owner items above still require their stated decisions or measurements.
This pass adds explicit scope for the unused random-feature volumetric ink
demo; it was not promoted into training or deleted merely because it has no
caller. The current limits remain original-data onboarding/reruns, human-label
semantics, Python/platform/SDK migrations, package scope and representative GPU
profiling. Fixing the scratch probe does not supply those measurements.

Completion results for this pass:

- All **220 curated modules** passed: **6001 tests, 42 skipped, 1 xfailed** in
  550.67 seconds. Skips remain unavailable coverage, including original inputs,
  history and optional dependencies.
- A fresh hash-pinned minimal environment passed **392 portable tests** in
  28.56 seconds, with Torch and Zarr verified absent. Maintained Ruff also passes
  with that environment's pinned 0.9.10 tool.
- Documentation, historical-claim and newly integrated research-source guards
  passed **98 tests** in 20.17 seconds. These do not rerun the scientific studies.
- Smoke passed **9/11, 2 skipped, 0 failed** in 11.7 seconds; skips need original
  local CT/labels. Mypy passes on **998 files**; changed Python formatting and
  offline lock consistency pass. No dependency version changed in this pass.
- The final staged-tree inventory covers **3349 regular files** and **1052 Python
  files (229188 lines)**, including the new tests and retained launcher sources.
  Python/shell/JSON/YAML/TOML/CFF/SVG parsing, duplicate checks, image headers,
  NPY payloads and ZIP CRC checks found no new failures. The same four historical
  JSON files retain their catalogued NaN values.

The curated command and captured source hashes are in the
[review record](../reports/repository_audit_2026-11-14.json). Selections overlap;
their counts are not additive. The other research modules retain the earlier
broader baseline; they were not all rerun in this pass. No GPU capacity result,
GUI registration, nnUNet training, original-data scientific rerun or production
training performance improvement is claimed.

### PR 424 review and current-main integration

The PR integrates main `04c36b46`, which adds the owner's Finding 112 band-fit
record and scripts. These are upstream research artifacts, not new measurements
performed by this software review. They remain unchanged in the PR diff.

Review found that the four retained legacy Python snapshots were still selected
by pre-commit auto-fix hooks and default Ruff discovery. They happen to match
the current formatter; no formatting drift was observed. The preservation rule
is now enforced by excluding the two frozen archive directories from default
Ruff discovery and their Python files from hooks. Active code, other archives
and the explanatory README files retain checks. Source bytes were preserved.

Five policy guards failed before the correction and ten coverage controls
already passed. The combined preservation, launcher, memory-probe and runner
selection then passed **81 tests** in 5.20 seconds. The curated registry now
contains **221 modules**, with **16 portable modules**. The review record retains
the initial audit hashes separately from the updated registry/configuration
hashes; the earlier full-run figures above retain their original scope.

The final integration selection passed **188 tests, 7 skipped** in 28.73
seconds, including Finding 112's source/report checks. Mypy passes on **1003
files**, maintained Ruff/format checks pass, and offline lock consistency
passes without changing dependency versions. These checks do not rerun
Finding 112 or measure GPU capacity.

## Dependency-review follow-up (2026-11-15 UTC)

This pass starts from main `bf6e9596`. The first owner-review item advances
without changing Python support, the TensorStore minimum or the live research
environment. The [migration record](../reports/dependency_migration_review_2026-11-15.json)
binds the before/after manifests and locks, platform export comparisons, public
metadata responses and validation commands.

The non-Windows WEBKNOSSOS floor is now 4.3.3. Its cluster-tools dependency
allows typing-extensions 4.15.0, unblocking the following selected versions:

| Package | Before | After (non-Windows) |
| --- | --- | --- |
| WEBKNOSSOS / cluster-tools | 3.4.1 | 4.3.3 |
| aiohttp | 3.10.11 | 3.14.5 |
| python-dotenv | 1.0.1 | 1.2.4 |
| cryptography | 45.0.7 | 50.0.2 |
| typing-extensions | 4.12.2 | 4.15.0 |
| yarl | 1.23.0 | 1.25.1 |

The SDK no longer brings in scm-pims on these platforms; slicerator is also
absent from their resolved export. No maintained project caller imports either
package. Torch, NumPy, TensorStore, Google Auth and the AWS SDK retain their
locked versions. A marker-evaluated Windows export has **no selected package
version changes**. This is a resolver comparison, not Windows execution.

An upgrade request alone was insufficient: scratch resolutions removed
cryptography and downgraded its consumer, or selected the old SDK everywhere.
Those results were discarded. The explicit non-Windows SDK floor keeps the
consumer chain present; Google Auth remains 2.49.2.

Today's version-specific PyPI lookup reports **89 → 0 raw advisory records**
across the compared aiohttp, dotenv and cryptography versions. The record keeps
their IDs and response hashes. These are service records that can include
aliases, not a count of distinct reachable vulnerabilities or a fresh whole-lock
audit. Windows retains its older aiohttp/dotenv versions. Do not combine these
figures arithmetically with the November 10 or November 14 snapshots.

### Verification and remaining work

- A clean Python 3.10.21 environment installed the SDK/auth/data dependencies
  constrained to the candidate lock. Its dependency check passed on **87
  packages**. Four maintained modules passed **291 tests with no skips** in
  9.55 seconds, including all **81 fiber-label tests** with the real SDK,
  nested NML round trips, CLI publication and stubbed AWS transport failures.
- A separate six-module selection passed **323 tests with no skips** in 43.52
  seconds, including surface rendering, model construction, training-step and
  volume-inference checks. This run appended the existing CPU ML environment
  after the isolated environment's packages; the new SDK/auth/typing packages
  remained selected, while Torch 2.9.1 CPU came from that read-only fallback.
  It is not a fully installed CUDA environment. Initial setup failures from
  missing OpenCV and ML imports are retained in the migration record.
- A local native compatibility probe passed PKCS8 RSA signing, X509 PEM
  round trips, Google Auth signature/JWT verification and tampered-message /
  wrong-audience rejection with cryptography 50.0.2 and OpenSSL 4.0.3. It used
  an ephemeral key, no real credentials and no service requests. The report
  retains the probe source for replay.
- Maintained Ruff and offline universal lock consistency pass. No GPU, original
  data, Windows/macOS runtime, live WEBKNOSSOS service or optional microscopy
  image reader was validated. The complete curated suite was not repeated.

The owner-review row remains open for applicability and the other migrations.
Windows' SDK/TensorStore conflict remains; Virtualenv's newer Python 3.10
typing-extensions requirement also exceeds the new cluster-tools pin. The
previously inspected full-fix Tornado, Pillow and Filelock candidates require
Python 3.11. No unsupported constraint overrides or platform removals were used.

## Installed-package follow-up (2026-11-15 UTC)

This pass continues from `aef38996`. It closes the package-boundary item with an
explicit [wheel/checkout contract](PACKAGING.md). The research loop and pinned
Villa integrations use an editable checkout; the wheel supplies the library
modules, model definitions, augmentation module and local-volume wrapper.

A wheel built from the previous configuration reproduced three failures from
an empty directory: the inference factory could not import `vesuvius_model`,
the volume wrapper was absent, and the TIFF/PNG importer could not import
checkout-only `scripts`. Package configuration now includes the missing runtime
sources. The importer uses shared publication helpers under `core`; script
callers retain their existing import names. The five moved helper functions'
ASTs match their prior implementations, preserving path checks, rollback,
publication permissions and the requirement to serialize writers.

The [installation regression](../tests/test_wheel_installation.py) builds an
sdist, builds its wheel, installs into a fresh environment and launches isolated
Python from an empty directory. It requires project modules to resolve inside
that installation and verifies that `scripts` is unavailable. Raw third-party
CPU dependency directories are appended without loading their editable-install
hooks. The wheel's payload includes all runtime Python sources and the license;
checkout scripts, reports, datasets, reproductions and Villa are excluded.

The five installed-wheel checks passed in **16.85 seconds**. They exercise a
small CPU model forward, strict uint16 CT reads, lossless TIFF/PNG import, the
fiber CPU CLI and detector CLI help. An earlier focused selection passed
**251 tests** in 17.40 seconds. These overlapping runs are not additive. Mypy
passes on **1005 files**. The curated registry now contains **222 modules**;
the portable profile remains at **16**.

The [packaging review record](../reports/packaging_review_2026-11-15.json)
retains artifact/source hashes, the old wheel's failures, validation scope and
the final curated result. No dependency version, model architecture, research
registration, original dataset or live research environment changed in this
packaging pass. GPU execution, real-data scientific validation and broader
CPU/GPU dependency extras remain separate work.

The complete 222-module run finished with **6031 passed, 31 skipped, 1 xfailed
and 1 failed** in 584.74 seconds. The failure was the source-preservation check
invoking Ruff through the scratch interpreter: its Python module was visible
through the CPU dependency fallback, but its executable was absent from that
environment. After provisioning the locked Ruff 0.9.10 there, the final policy,
wheel and publication-mode selection passed **31 tests** in 22.41 seconds.
No product code changed after the full run; the full suite was not repeated.
The skips and expected failure retain their original coverage limits.

An sdist built directly from the actual checkout also builds a wheel. Its
Python payload hashes match the installed-test wheel, and its 48 declared
runtime requirements match the project manifest. These build/installation
checks close the packaging defect within the documented library scope; the
nine owner-review decisions above remain open.

### PR 428 review and current-main integration

The PR integrates main `c0eeecca`, including the accepted canvas-shift estimator
fix from PR 426. The combined wheel/importer/publication, checkout-import and
canvas selection passed **215 tests** in 38.28 seconds. Maintained Ruff, Mypy
on **1005 files** and offline lock consistency pass.

A separate fresh editable installation also resolves the model, augmentation,
volume and core helpers from its source tree when launched outside that tree.
An explicitly selected sibling checkout's `src` still takes precedence. Review
found no additional code defects within this scope. The packaging guide now
calls separately supplied trained checkpoints by name. The report retains this
review separately from the earlier complete-run and wheel evidence.

## Regional-memory follow-up (2026-11-15 UTC)

This pass starts from merged main `3581fe40`. The regional resource item now
has an opt-in [measurement path](VOLUME_INFERENCE.md#regional-memory-observations)
for both single-model and ensemble commands. `--profile_memory` adds phased
observations to the existing protected metadata sidecar. Default runs do not
initialize the profiler or gain a memory-profile field. No allocation policy,
probability recipe, model residency or scientific registration changed.

The profiler starts after first-checkpoint configuration and accumulator-budget
preflight, before constructing a model. It records process RSS and the OS's
process-lifetime high-water RSS, keeping their distinct sources and units. On
CUDA it records the selected device's name/capacity and Torch build, resets that
device's PyTorch peak counters once, and synchronizes at phase observations.
Those allocator peaks are cumulative and include already-live allocations;
they exclude other allocators, device-context overhead and other processes.
Sampling ends before the latest metadata JSON serialization. This is an
observed-counter record, not a capacity estimate or fit guarantee.

The [review record](../reports/regional_memory_review_2026-11-15.json) retains
source/lock hashes, scope, commands and the raw synthetic CPU observations:

- The regional/artifact/queue/runner/wheel selection passed **371 tests** in
  77.62 seconds. The final memory-profile/production selection passed **60
  tests** in 10.87 seconds, including optional uncertainty/coherence and the
  production callers of the shared metadata writer. These selections overlap.
- Tests verify opt-in behavior, unchanged probability arrays, byte units,
  CPU lifetime-peak scope, null unavailable peaks, selected-device CUDA calls
  with a single reset, unchanged memory refusal and absence of success metadata
  after a primary measurement failure. CUDA behavior uses mocked APIs.
- Fresh CPU CLI processes ran a small single-model case and two-member ensemble
  with synthetic uint16 CT and random, untrained `gated_unet` checkpoints.
  Profiling on/off produced exactly equal ink/fiber probability arrays. The
  recorded RSS values validate the collection path, not representative capacity.
- Mypy passes on **1007 files**; maintained Ruff, changed Python formatting and
  offline lock consistency pass. Psutil is now a direct dependency; its locked
  version remains **6.0.0**, and all resolved package versions are unchanged.
  The curated registry now has **223 modules**, with **16 portable modules**.

The nine owner-review items remain open. Actual CUDA counters and representative
4090 source/model/export settings still need a GPU run before choosing streaming
accumulators, sequential member residency or different limits. No full curated
suite repeat, real-data accuracy measurement, production-path memory profile,
Windows/macOS runtime check or GPU throughput result is supplied by this pass.

## Experimental-interface follow-up (2026-11-15 UTC)

This pass continues from local memory-profile commit `cd4a085f`. The interface
scope decision is now explicit in [Experimental interfaces](EXPERIMENTAL_INTERFACES.md):
retain the optional scalar-field TTA adapter and untrained shape demo, keep
legacy names training-only, and keep the primary regional recipe unchanged.
This closes that owner-review item; eight remain in the current list above.

The [review record](../reports/experimental_interface_review_2026-11-15.json)
captures before/after reproductions and source hashes:

- **TTA geometry:** batched TTA accepted a `[B,1,1,4]` output for a `[B,1,2,2]`
  input because the element counts matched, silently restoring the wrong grid.
  Sequential TTA also turned two global-head values `[1.5, 5.5]` into `[3.5,
  3.5]` by flipping the batch dimension. The adapter now validates spatial rank
  and batch size before deaugmentation and the full grid for batched mirroring.
  Valid sequential/coarser fields and axis-transpose paths are preserved.
- **Task contract:** homogeneous scalar heads can still concatenate, with one
  unsplit tensor returned. Mixed ink/fiber/global-QC ranks fail clearly without
  broadcasting. Per-view shape records preserve upstream model/concatenator
  call order, including custom callbacks and typed OOM fallback. Directional
  vector/tensor reorientation remains outside this scalar-field contract.
- **Gaussian safety:** zero/nonfinite or negative sigma and noninteger/nonpositive
  patch edges now fail explicitly; unrepresentable float32 windows cannot cache
  zeros/NaNs. Implicit CUDA cache keys resolve the current index, fixing reuse of
  a previous GPU's tensor. The cache-routing check uses mocked device selection.
  Default window arithmetic and all eight synthetic regional probability-array
  files remain byte-identical; no speed or accuracy improvement is claimed.
- **Volumetric demo:** a head declaring three layers previously returned four
  when given that depth. It now validates channels/depth and retains its class,
  parameter names, valid convolution and gradients. The smaller CPU demo prints
  untrained logits shapes and no longer presents random outputs as an ink result.
  `resnet3d`/`i3d` remain training-only names with unchanged inference rejection.

The nine-module regression selection passed **437 tests, 1 skipped** in 70.88
seconds. The skip requires CUDA for Villa's existing uint8-warp check; it is
unavailable coverage. New cases compare valid scalar TTA exactly with the
unchanged pinned implementation. Mypy passes on **1008 files**; maintained
Ruff, changed Python formatting and offline lock consistency pass. The curated
registry now has **224 modules**, with **16 portable modules**.

The pinned Villa TTA file, model definitions, primary probability recipe,
architecture dispatch/trainer and lock remain unchanged. No full curated suite,
real CUDA execution, legacy-model training, original-data measurement or trained
volumetric detector was supplied by this pass.

## Proofreader-input record follow-up (2026-11-16 UTC)

This pass starts from main `72dcb445`, after the memory/interface PR and the
concurrent PHerc. 0826 research merges. It advances the human-feedback provenance
subtask without deciding between 2D ink review and 3D categorical-label feedback.
All eight owner-review items remain open.

The [session-record guide](PROOFREADER_SESSION_RECORDS.md) and
[review record](../reports/proofreader_session_review_2026-11-16.json) describe
the opt-in `--record-session` launch and read-only checker. New sessions can now
retain hashes of every encoded file in their selected CT/label directories,
initial settings and the pinned proofreader source. Recorded launches use
explicit progress and edited-label paths. Source/entry/file budgets are checked
before receipt publication or GUI launch; normal launches remain unchanged.
Receipts precede the child and do not attest that the GUI ran or work completed.

Executing the unchanged pinned `load_progress` in isolation reproduces its
acceptance of a log naming different CT. The new checker rejects that mismatch,
changed chunks/metadata/inventories, malformed records, invalid progress entries
and changed proofreader source. Receipt/progress digests bind the exact captured
bytes that are parsed. It reports logged pending/approval counts without
authenticating approvals or verifying the TIFFs/edited-label output.

Resume stays disabled. Pinned Villa snaps the last logged coordinate to a new
grid, and its progress metadata omits complete GUI-setting history. Source
fingerprints cannot establish a safe resume position or approved-patch contents.
No regional window mask is broadcast through CT depth or adopted as an ink label.

An eight-module integration selection passed **332 tests** in 75.10 seconds,
including installed-wheel and regional inference/uncertainty checks. After
adding exact JSON-capture hashes and two additional reproduction/snapshot tests,
the final focused selection passed **62 tests** in 1.24 seconds. The document
and claim guards gave **138 passed, 1 skipped** in 39.89 seconds; the skip needs
absent local arm artifacts. These selections overlap. A fresh checker subprocess
from outside the checkout exits zero without changing files on matching synthetic
inputs and exits one after a CT chunk changes. Mypy passes on **1014 files**,
maintained Ruff and changed-file formatting pass, and offline lock consistency
resolves **258 packages** without dependency changes. The curated registry now
contains **225 modules**, with **16 portable modules**.

After staging the new sources, the registry, file-mode and preserved-source
guards passed **33 tests** in 11.64 seconds. Extracted repository-path references
in all three changed Markdown documents exist, and all six final source hashes
in the review record match their captured files.

Validation used the existing separate Python 3.10 CPU environments. No full
curated-suite repeat, hosted CI, Napari/interactive edit, original annotation
data, GPU measurement or automatic training ingestion was supplied by this pass.

## Official-fragment onboarding follow-up (2026-11-16 UTC)

This pass starts from main `798a546d`. The bounded source/example onboarding
item is closed by a [pinned Frag1 recipe](OFFICIAL_FRAGMENT_EXAMPLE.md), its
[download manifest](../configs/data/fr47_two_layers.json) and a
[real-data review record](../reports/official_fragment_example_review_2026-11-16.json).
Seven owner-review items remain. Scientific validation, independent physical
registration and the training read-policy decision remain separate work.

Five original files from the public PHercParis2Fr47 surface export total
**207,294,186 bytes**: TIFF slices 16 and 17, labels, mask and metadata. HTTPS
response sizes/digests are pinned; these are retrieved-file hashes, not separately
published upstream checksums. The new acquisition command rejects partial,
changed, oversized or redirected responses and publishes a new directory only
after complete checks. It preserves all original file bytes.

The actual official labels and mask are **palette PNGs** with indices 0/1 for
black/white. The generic importer correctly refuses them. A separate explicit
adapter verifies used palette RGB colors and prepares grayscale 0/255 labels;
it refuses transparency, intermediate colors and invalid image contracts. Its
synthetic reversed-palette case confirms that colors define classes, not index
nonzeroness. The generic palette refusal remains unchanged.

The real files passed the maintained importer plan/build and strict CPU reader:

- Every CT value in the prepared **[2, 8181, 6330]** uint16 array equals its
  original big-endian TIFF value. The stored array is little endian; both source
  planes retain the full 0..65535 range. The decoded CT digest is in the record.
- Both canonical PNGs match the original palette colors at every pixel, and
  surface metadata and all image dimensions agree on the supplied export grid.
  This does not independently prove physical registration or annotation truth.
- A single explicitly label-conditioned 64×64 fixture patch passes the strict
  labeled dataset, returning CT **[1, 2, 64, 64]**, matching binary labels and the
  documented zero fiber placeholder. CT normalization agrees exactly with the
  strict reader on this patch. This is a compatibility check, not a performance
  estimate or independent scientific sample.
- Source TIFF indices **[16, 18)** map to output depth **[0, 2)**, with origin
  `[16, 0, 0]`. Passing the source indices as the output depth band is rejected.
  The existing loop configuration and full-depth research recipe were not changed.

The six-module synthetic integration selection passed **189 tests** in 44.72
seconds. The final focused set, including bundled-manifest preflight, passed
**95 tests** in 5.51 seconds. These overlapping counts are not additive. The live
HTTP fetch preceded the final additional staged-byte readback check; that final
helper was then verified on all five actual files, and the final acquisition
path is covered by synthetic publication/failure tests. No extra full download
was needed. The curated registry now contains **226 modules**, with **16 portable
modules**. No dataset images or Zarr stores are committed.

The source example has only two slices. It does not provide the default model's
depth/context and must not replace the live loop's dataset. Source/grid provenance
does not establish training/validation independence. No training, GPU run, accuracy
measurement, full curated-suite repeat or Windows/macOS runtime check was supplied.

The configured document/claim guards passed **138 tests, 1 skipped** in 38.98
seconds; the skip requires absent local arm artifacts. After staging, registry,
file-mode and preserved-source guards passed **33 tests** in 11.02 seconds.
Mypy passes on **1021 files**, maintained Ruff and all four changed Python files'
formatting pass, and the unchanged offline lock resolves **258 packages**.
The real-data checks used Python 3.10.21, NumPy 2.2.6, Pillow 12.3.0, Zarr 2.18.3
and Torch 2.9.1 CPU in the separate SDK/CPU dependency view. This is not a fully
installed CUDA environment. All nine final source bindings match; extracted
repository-path references in the four changed Markdown documents exist.

## Command/runtime inventory follow-up (2026-11-17 UTC)

This pass starts from main `ee38dc92`. The dependency-scope item now has a
[reviewed command inventory](COMMANDS.md) and a
[review record](../reports/command_inventory_review_2026-11-17.json). All seven
broader owner-review items remain open. No dependency extra, Python/platform
policy, live environment or scientific default changed.

The new stdlib-only discovery command lists 27 primary entrypoints/modes and
their declared stacks, checkout/wheel layout, Villa requirements, side effects
and usage guides. It validates a bounded JSON capture and reports the hash of
the same bytes it parsed. It does not import targets, execute commands or check
experiment readiness. A fresh `python -S` subprocess from another directory
confirms discovery works without site packages and without file writes.
Production prediction still requires Torch for dry-run imports; the live
scroll-frames list CLI needs s3fs. These distinctions are recorded explicitly.

The inventory review exposed unnecessary NumPy imports in repeatability
planning: protocol metadata came through the array-based promotion module, and
output-path validation came through the labeling wrapper. The planner now
imports a stdlib-only metadata module and the existing core path helper directly.
The moved protocol function is AST-identical to its original; all four constants
are unchanged, and promotion reexports the existing API. Planning binds the new
metadata source among its selected input hashes and refuses execution if it
changes. This is not a fingerprint of the entire dependency/source closure.
A fresh `python -S` subprocess now produces an actual dry-run plan without
NumPy, a GPU, training data or output publication.

The planning/promotion/inventory integration passed **251 tests** in 60.51 seconds.
The portable profile passed **408 tests** across **17 modules** in 28.82 seconds.
The configured document/claim guards gave **138 passed, 1 skipped** in 34.61
seconds; the skip needs absent local arm artifacts. These selections overlap.
The existing multiprocessing spawn check required local IPC permission in the
sandbox; its initial EPERM was resolved without changing or skipping the test.
CPU smoke from a new empty directory gave **8 passed, 3 skipped, 0 failed** in
10.9 seconds. Its skips require a checkpoint or training CT/ink labels; the
review checkout's checkpoint was not loaded.

After staging, registry, file-mode, preserved-source and document-reference
guards passed **46 tests** in 33.91 seconds. All ten recorded source hashes match,
and 161 extracted local links exist across the six changed Markdown documents.
Mypy passes on **1035 files**. Maintained Ruff, all eight changed Python files'
formatting and offline lock consistency pass; the unchanged lock resolves
**258 packages**. The curated
registry now contains **227 modules**, with **17 portable modules**. Dependency
closures, Windows/macOS execution, real-data scientific reruns, GPU capacity,
interactive GUI behavior and a full curated-suite repeat remain unverified by
this pass. Historical sources and scientific records were preserved.

## Renderer-v2 real-source follow-up (2026-11-17 UTC)

This pass starts from main `57a849d8`. It advances the scientific-validation
item with a [new registered compatibility check](preregistration/2026-11-17_renderer_v2_1667_compatibility.md),
[result](../reports/render_revalidation_review_2026-11-17.md) and
[complete receipt/review](../reports/render_revalidation_review_2026-11-17.json).
The seven broader owner-review items remain open; the separate confidence
analysis and historical whole-segment/depth renderer experiments were not rerun.

The old comparison scripts use geometry validity when scoring, while the
corrected sampler exposes full-depth support. They and their historical
reports remain byte-identical. The new runner compares the same full-depth
mask at every fixed reference depth, refuses insufficient/constant comparisons,
captures exact source objects through an optional chunk-reader transport and
publishes only after source and plan rechecks. Default renderer transport and
numerical behavior remain unchanged.

Registration, source pins and tested runtime were committed as `f5612360`
before geometry/CT/reference payload acquisition and scoring. The fixed
128 × 128 PHerc1667 crop achieved maximum NCC **0.7889665783396356** against the
released surface volume, above the registered **0.60** gate. All **16,384**
pixels have full-depth support. One live attempt captured **82 objects**,
**175,582,829 bytes**, inside the **192 MiB** source budget. The receipt records
all five depth correlations and exact source/array identities. An offline replay
with a transport that forbids network access reproduces the three arrays bit
for bit and the same sampling/comparison records; independent NumPy correlations
agree within **1e-14**. This is replay of the same data, not independent replication.

The crop lies inside a historically selected interior region. Its full support
means boundary exclusion is verified by the synthetic regression, not this real
crop. Agreement with a released render does not establish ink accuracy,
independent physical registration, depth direction/spacing, OBJ auto-scale,
whole-scroll coverage or a 4090 capacity measurement. No raw payload or array
is committed, and no live research configuration, checkpoint or process changed.

The final synthetic integration passed **121 tests** in 10.38 seconds, including
the **23 new revalidation tests** and all **80 surface-contract** and **18 renderer**
checks. Registry, mode, preservation and configured document/claim guards gave
**171 passed, 1 skipped** in 50.92 seconds; the skip requires absent local arm
artifacts. Mypy passes on **1037 files**, maintained Ruff and all four changed
Python files' formatting pass, and offline lock consistency still resolves
**258 packages**. CPU smoke from a separate empty working directory gave
**8 passed, 3 skipped, 0 failed** in 14.7 seconds; its skips need a checkpoint
or training CT/ink labels. These selections overlap. The curated registry now
contains **228 modules**, with **17 portable modules**.

After adding the actual receipt and report, configured document/claim guards
passed **138 tests, 1 skipped** in 38.66 seconds. All fifteen selected source,
historical and additional file hashes match; 68 extracted local links exist
across the four changed Markdown documents. The old scientific scripts and
reports were checked byte for byte against the main baseline.

## Approved proofreader export verification (2026-11-17 UTC)

The input checker could report an approved log entry even when the image or
label TIFF was missing or the image came from a different crop. The opt-in
`--verify-approved-patches` check links the log to the complete saved TIFF pairs
and verifies each image voxel and dtype against the recorded CT crop. The
label check enforces the cubic patch shape and categorical range `0..255`.
The report includes each pair's ZYX origin and hashes of the bytes it decoded.
Repeated approvals at one origin fail because Villa uses one pair of filenames
for that origin. The check also refuses unlisted files and incomplete TIFFs.
The command and limits are in the [session-record guide](PROOFREADER_SESSION_RECORDS.md).

The check runs after the GUI closes. It applies the existing receipt limits to
the combined export directories and bounds the decoded TIFF, CT patch and CT
chunk sizes. Source and export state checks detect ordinary changes during
verification. The pinned Villa writer and serializer produced the TIFFs and
progress JSON in the regression fixture. The fixture uses synthetic CT and an
edited categorical patch. Approval authenticity, the edited-label Zarr and
physical alignment remain outside this verification. Resume and reviewed-label
ingestion still need design work. All seven broader audit items remain open.

The CPU integration selection passed **193 tests** across proofreader sessions
and launches, command discovery, volume reading and patch dataset artifacts.
The portable profile passed **408 tests**. Registry, file-mode, preservation
and document/claim guards passed **171 tests**, with one skip for absent local
arm artifacts. CPU smoke passed **8 checks**, with three skips requiring a
checkpoint or training inputs. Ruff, formatting and Mypy passed, and the offline
lock resolved **258 packages**.

PR review found that a contiguous TIFF could decode despite an incorrect
strip byte count. The checker now requires declared bytes to match the stored
page dimensions, including row padding for packed boolean images. The revised
integration selection passed **194 tests**. A separate check decoded **24**
default-writer TIFFs across packed boolean and numeric dtypes.

## Training patch catalog validation (2026-11-17 UTC)

The labeled loader on `b4702312` accepted an explicit origin `(10000, -200)`
on an 8 × 32 × 32 synthetic volume. Even with strict reads enabled, jitter
clamped it to the edge and returned a full patch. Explicit catalogs now
require a nonempty list and integer YX origins that fit the full patch. The
checker also validates producer count and size fields when present and caps
input at 16 MiB. It reports the file and invalid entry before sampling.

The loader hashes the captured JSON bytes it parses. Validation checks this
digest against the catalog in its existing input fingerprint. A regression
rewrites the catalog during dataset construction and restores it before the
final disk check. The run stops because the dataset parsed the other bytes.
An unchanged valid catalog produces the same fingerprint and patch tensors
as the baseline on the synthetic comparison, including repeated origins and
both jitter settings. The [catalog guide](TRAINING_DATA_IMPORT.md#supply-an-explicit-patch-catalog)
documents the geometry, ordering and file limits.

This advances the input validation part of the training read review. All
seven owner items remain open. A wider CT read-policy change still needs
real-data evidence on failures and a decision about retry or skip behavior.

The integration selection passed **525 tests**, with one CuPy-dependent skip.
It covered the real validation builder, labeled readers, patch selection,
checkpoint tools and spawned training workers. Registry, file-mode, source
preservation and document guards passed **171 tests**, with one skip for absent
local arm artifacts. CPU smoke passed **8 checks**, with three skips requiring
a checkpoint or training inputs. Ruff, formatting and Mypy passed. The offline
lock check resolved **258 packages**.

## Prepared fragment verification (2026-11-22 UTC)

The importer checked CT as it wrote it, and stored a decoded digest in
`import.json`. The reader could still substitute zeros for a chunk missing
from a later copy. In the padded-grid fixture, removing one all-zero chunk
left the entire decoded Zarr array identical. The new verifier rejected the
copy and named the missing chunk. It also rejects short chunks, altered CT,
changed layout or origin, and differences in the original label and mask
files. A relocated fragment passed through the CLI with its original sources
and separate manifest absent. [Verification usage](TRAINING_DATA_IMPORT.md#verify-a-prepared-fragment)

A fresh download using the pinned Frag1 example was imported and then checked
through the verifier. The two planes have shape `[2, 8181, 6330]` with 6,400
physical chunks and 209,715,200 bytes of padded CT storage. The decoded CT hash
`81844e156f8360062e8ab462f4bcb91ae64baeb6e7382e9e60455681053b3f59`
and both PNG hashes match the November 16 reference. This is an integrity check
on a two-slice import. Training read policy and representative failure-rate
measurements remain open. [Reference receipt](../reports/official_fragment_example_review_2026-11-16.json)

The CPU integration selection passed **267 tests** across the importer, pinned
fragment acquisition, volume and labeled readers, and command inventory. The
acquisition tests use local socket permission for the existing HTTP fixture.
The portable profile passed **432 tests**. Registry, file-mode, source and
document guards passed **171 tests**, with one skip for missing arm artifacts.
CPU smoke passed **8 checks**, with three skips requiring a checkpoint or
training inputs. Ruff, formatting, Mypy and the offline lock check passed.

PR review reproduced a failure when a copied receipt used source paths from
another operating system. Verification now accepts absolute Windows and POSIX
paths as provenance. The build command still requires paths it can open on the
host. The regression passed with the full **268-test** integration selection.
The revised verifier also repeated the Frag1 check with the same 6,400 chunks
and hashes.

## Validation image identity and Frag1 read failures (2026-11-22 UTC)

This pass starts from `d170b3b6` and advances the training read review. Two
regressions temporarily replaced the selected validation label or mask PNG,
let the real dataset load the replacement, then restored the original. The
previous before-and-after disk checks accepted the original fingerprint with
changed targets or patch coordinates. The validation reader now checks and
decodes the same captured bytes for each selected image. A third regression
changes the file after capture and checks that the decoder still uses the
captured bytes. The existing fingerprint format and catalog check are retained.
See [validation image checks](TRAINING_DATA_IMPORT.md#choose-the-training-read-policy).

PR review found that the initial fingerprint could read an oversized image in
full before the loader refused it. Both checks now use the same 512 MiB encoded
file limit. Fingerprinting inspects the opened file's size and hashes in blocks.
The added regressions cover both image roles and file changes during hashing.

On a temporary copy of the [two-slice Frag1 import](OFFICIAL_FRAGMENT_EXAMPLE.md),
the selected labels and mask produced the same validation fingerprint as the
parent implementation and identical CT, label and fiber tensors. The explicit
catalog origin was YX `(424, 3541)`. With seed 42 and the existing jitter the
reader sampled YX `(443, 3523)` with CT shape `[1, 2, 64, 64]`.

- Removing chunk `0.3.27` changed **3,904 of 8,192** CT voxels to fill values
  even under strict reads. Prepared-fragment verification rejected the missing
  chunk.
- Shortening that chunk by one byte made the strict patch read fail. Permissive
  mode returned a zero patch and counted one `labeled_zero_patch` warning.
  Restoring the chunk restored the original tensors.

These controlled failures show when strict reads can help and when the separate
receipt check is needed. They leave the training default and all seven owner
items open. The exercise measured neither a natural failure rate nor model
performance.

The eleven-module CPU integration selection passed **531 tests**, with one
skip. It covered validation, checkpoint re-evaluation, training inputs,
spawned workers, volume reading and fragment import. The portable profile
passed **432 tests**. Maintained Ruff, changed-file formatting and Mypy
passed. Mypy checked 1,090 files.

## Edited proofreader labels (2026-11-22 UTC)

This pass starts from main `2d7463cd`. The pinned Villa writer saves the
approved TIFF pair before writing its edited-label Zarr crop, and catches Zarr
write exceptions. An injected write failure produced a valid progress log and
TIFFs, while the Zarr still returned zero for the approved crop of category 42.
The TIFF-only checker accepted that pair within its scope.

The opt-in `--verify-edited-labels` mode checks each approved TIFF against the
corresponding edited Zarr crop after the standard CT and TIFF checks. It
rejects the failed write at the recorded ZYX origin. A normal write and an
approved all-zero sparse crop pass without changing the session files. The
edited Zarr's layout and byte limits are checked before crop reads, and a
second inventory checks for ordinary changes during verification.
[Verification usage](PROOFREADER_SESSION_RECORDS.md#compare-approved-labels-with-the-edited-zarr)

PR review reproduced a traceback from zero-sized chunks, acceptance of
wrong-rank chunk geometry until crop decoding, and an uncaught error from
incomplete Zarr metadata. It also reproduced acceptance of a source-label
change during export checks. The preflight now checks chunk geometry and
reports unreadable metadata. Both input directories are rechecked before
reporting export verification success.

The fixtures execute Villa's pinned writer and progress serializer without
opening the GUI. The report compares approved crop values. The category
semantics, physical alignment, values outside those crops, resume behavior and
training ingestion still need their own review.

The checker also ran from a separate working directory against a fixture
approved at ZYX `(0, 8, 0)`. It passed after the pinned write and exited 1 when
one edited voxel was changed. Both invocations kept all session bytes intact.
The nine-module integration selection passed **250 tests**. The final
proofreader selection passed **87 tests**, and the portable CPU profile passed
**436 tests**. Ruff, formatting and Mypy passed.
With the PR review fixes, the nine-module selection passed **254 tests** and
the CLI returned status 1 for all three malformed metadata fixtures.

## Training and validation crop depth (2026-11-22 UTC)

This pass starts from main `bd85f8e9`. The readers can return fewer context
slices than a trainer requests when a volume is shallow. The trainer drew
offsets as if every read had the full context. In a 21-slice fixture, offset
7 yielded 14 layers for a 16-layer model. A separate fixture scored an
11-slice validation read as complete for an eight-layer model with a fixed
offset of four.

Training now bounds the shared offset to the available labeled and UA-MT
read depths. It rejects sources shallower than the model window and groups
whose differing buffered depths would prevent batch collation. Validation
checks for enough slices to keep its fixed offset. Short runtime reads count
as failed batches, and the periodic AUC path uses the same fixed-window check.
[Depth requirements](TRAINING_DATA_IMPORT.md#check-depth-for-training-and-validation)

PR review found that zero, negative, boolean and fractional `num_layers`
values could reach the crop code. Training configuration, direct reader
construction and validation scoring now use the shared positive-integer
check. Training configuration can still load without Torch.

On CPU, 128 full-context cases matched the parent crop tensors and the next
random draw exactly across 32 seeds, augmentation on and off, and with and
without an unlabeled batch. The 21-slice fixture now yields 16 layers. These
checks exercise crop geometry. A representative failure-rate measurement
and the strict-training policy decision remain open.

The twelve-module CPU integration selection passed **576 tests**. Two skips
require CuPy and the local PHercParis2Fr143 volume, respectively. The portable
profile passed **436 tests**, and repository guards passed **46 tests**.
Ruff, formatting and Mypy passed.

## Selected training images (2026-11-22 UTC)

This pass starts from main `ca063025`. The trainer selected each labeled
source's image before model setup. When the selected file disappeared before
dataset creation, the loader skipped it and returned zero targets. Losing a
selected mask similarly removed the patch-selection constraint. The real
trainer fixture reproduced both behaviors in strict and permissive CT modes,
including with a conventional label file still beside a source whose selected
refined or pseudo-label file disappeared.

Supervised training now requires the selected label and any selected mask to
open. A missing selected image fails during dataset construction with its
path. An explicit training patch catalog replaces mask-based discovery, so
the trainer skips the unused mask. A real trainer fixture with an unreadable
unused mask reached the loader using its catalog coordinates. Sixteen
synthetic patch tuples matched exactly with and without requiring selected
images, across both read policies and with or without a mask. This checks
readability during setup. Read-failure frequency on representative CT and the
default CT read policy remain open.
[Training input behavior](TRAINING_DATA_IMPORT.md#choose-the-training-read-policy)

PR review reproduced automatic patch discovery silently ignoring a dangling
`mask.png` symlink. The trainer now treats that directory entry as a selected
mask, so opening it reports the broken path. Explicit catalogs still reach
the loader with their saved coordinates when the unused mask is unreadable
or a dangling link.

The twelve-module integration selection passed **666 tests**. Two skips
require the local PHercParis2Fr143 volume and CuPy, respectively. The
portable profile passed **613 tests** and repository guards passed
**46 tests**. Ruff, formatting and Mypy passed.

## File URI training inputs (2026-11-24 UTC)

This pass starts from main `edf8fc37`. The CT reader accepted local file URIs,
but the trainer and validator searched for annotations beside the literal URI.
A path containing spaces and `#` reproduced missing labels and patch catalogs.
The checkpoint guard also missed a pseudo-label whose decoded segment name
matched the configured checkpoint output. The regression stops before model
setup and checks that the label bytes are intact.

Training, validation, checkpoint protection and workspace status now use the
decoded local path. Sidecar lookup keeps a volume symlink's visible parent.
The same held-out data supplied as a path or a `file://localhost` URI produced
identical validation fingerprints, coordinates and patch tensors with both
automatic and explicit patch selection. The real trainer fixture loaded a
pseudo-label and catalog beside a visible alias whose CT lives elsewhere.
Remote source identity and registration remain open review items.
[Local volume identifiers](TRAINING_DATA_IMPORT.md#local-volume-identifiers)

PR review found a second lookup of URI-shaped local paths using the process's
working directory. A literal matching path there made workspace setup status
unknown and let the checkpoint guard miss the decoded pseudo-label. Both
lookups now use the inspected checkout. The two regressions simulate another
caller directory and preserve the selected pseudo-label.

The twelve-module CPU integration selection passed **732 tests**. Two skips
require CuPy and the local PHercParis2Fr143 volume. The final focused URI
selection passed **10 tests**, including the URI form of the UA-MT band
fixture. The portable profile passed **623 tests** and repository guards
passed **46 tests**. Workspace status ran under `python -S` from a separate
working directory and preserved the fixture files. Ruff, formatting and
Mypy passed.

## Per-run training fallback counts (2026-11-24 UTC)

This pass starts from main `fe6c25ba`. Two calls to the trainer in one Python
process shared cumulative warnings and augmentation fallback counts. A CPU
fixture with one previous loader warning and one new CT read failure
reported two fallbacks for the new run.

`run_result.json` now records the difference from the counters at the start
of each run, plus warnings from the run's workers. Review reproduced a
training worker still running during final validation. The trainer now
releases the training loaders and workers before final validation, then
reports the counts after validation. Console throttling still uses the
process counters. The report includes validation and any worker prefetch.
A CT read-failure rate still requires an attempted-read count and a
representative workload.
[Training read policy](TRAINING_DATA_IMPORT.md#choose-the-training-read-policy)

## Finished training CT backend reads (2026-11-24 UTC)

This pass starts from main `9fbab54a`. The training result reported zero-patch
fallbacks without a read denominator. The same warning could come from the CT
backend, normalization, or downstream patch construction. The report now
counts returned and raised backend calls separately for labeled and UA-MT
training. Each spawned worker writes to its own counters, and the trainer
reads them after worker shutdown. The counts include finished prefetches.

The CPU trainer fixture truncates a stored CT chunk, restores it, and repeats
the run. It checks that labeled reads move from raised exceptions to returned
results, that the UA-MT read is counted separately, and that validation reads
are excluded. The incomplete-return fixture confirms that returned values
can still fail the strict CT checks. A representative real-data failure-rate
measurement and a default read policy decision remain open.
[Training read counts](TRAINING_DATA_IMPORT.md#choose-the-training-read-policy)

## Validation predictions and targets (2026-11-24 UTC)

This pass starts from main `cbbfd25a`. A CPU model fixture returned infinite
logits with the correct sign at every pixel. Sigmoid mapped them to 0 and 1,
so final validation accepted the sample and the promotion decision accepted
its F1 of 1.0. The same pattern produced a periodic AUC of 1.0. Malformed
probability tensors and targets could also reach the metrics.

The trainer now uses the checkpoint tools' ink-logit check before sigmoid.
Both final validation and periodic AUC check the shape and range of
probabilities and their targets before scoring. A failed final batch marks
the sample incomplete and blocks promotion. A failed periodic measurement
records a missing AUC and lets training continue.

PR review reproduced a negative validation batch size yielding an empty
sample marked complete. A negative periodic sample limit also read nearly
the full catalog and reported AUC. Both settings now require positive
integers at the evaluation boundary.

## Proofreader input stability during verification (2026-11-24 UTC)

This pass starts from main `9895bbed`. The default proofreader check hashed
each source and then parsed the progress log. In two CLI fixtures, a CT or
label voxel changed during the progress read and the command still reported
`input_record_matches: true`. Both export verification modes already checked
their input inventories again before reporting success.

The checker now repeats both input inventories in the default mode as well.
The fixtures report the changed source and exit 1. These inventory checks
detect ordinary file changes during verification. The broader decisions on
coordinate alignment, resuming sessions and training ingestion remain open.
[Proofreader session verification](PROOFREADER_SESSION_RECORDS.md#what-verification-establishes)

PR review reproduced late changes to the receipt in the default mode and to
the pinned proofreader source in both default and export verification. These
files are now rechecked before either mode reports success.

## Recorded proofreader launch input stability (2026-11-24 UTC)

This pass starts from main `f067c111`. One launcher fixture changed a CT
voxel while the label tree was being hashed. Another inserted category 300
after label preflight and before source capture. Both published receipts and
reached the GUI subprocess boundary.

The recorded launcher now checks geometry and categorical values between
source capture and a final inventory check. It also rechecks the pinned
proofreader file before publishing. Both fixtures refuse the launch before
creating a session directory or receipt. Physical alignment, resume and
training ingestion remain separate audit items.
[Recorded launch](PROOFREADER_SESSION_RECORDS.md#what-is-recorded)

PR review found that path selection still opened Zarr metadata ahead of the
recorded source file limit. It now resolves the selected local arrays without
opening their metadata. A fixture with over-budget metadata checks that the
launcher refuses it before either array opens. A two-level OME fixture still
selects level 0 and produces a verifiable receipt.

## Local Zarr metadata at volume open (2026-11-24 UTC)

This pass starts from main `4fd33125`. The shared local reader accepted
zero-sized and wrong-rank chunks. It silently truncated fractional sizes and
converted booleans to integers. It also accepted a chunk separator that did
not match either supported local Zarr v2 convention. Malformed metadata could
raise a parser exception through the proofreader launcher.

The reader now checks the opened array's three positive integer shape and
chunk dimensions and its resolved chunk separator. Metadata parse failures
report the selected array path. Both recorded and normal proofreader launches
refuse malformed metadata before opening the GUI or publishing a receipt.
This checks geometry and layout. A standard Zarr read can still substitute
fill values for absent chunks. Use the separate receipt check for prepared
training stores.
[Prepared fragment verification](TRAINING_DATA_IMPORT.md#verify-a-prepared-fragment)

PR review reproduced a separate path in the edited-label verifier. An invalid
separator made the reader return zero fill for stored nonzero edits, and the
comparison accepted two all-zero TIFFs. The edited-label verifier now uses the
same separator check before reading the approved crops.

## Volume benchmark report destinations (2026-11-24 UTC)

This pass starts from main `13f06abb`. The benchmark promised to publish its
optional JSON report outside both the declared source and the selected array.
Its CLI checked the declared root alone. A local file URI selecting a group
with a linked level 0 successfully wrote a report into the selected array.

The CLI resolves both paths before timing reads and refuses report destinations
in either directory. Path planning uses the same selector as the reader and
avoids opening the array an extra time before timing. The fixture now exits
with an overlap diagnostic and leaves the input directory intact.
[Volume-read benchmark](LOCAL_VOLUME_READS.md#comparable-repeated-read-timings)

PR review retargeted the level-0 link between planning and the benchmark
open. The first fix still wrote into the array actually read. The publisher
now also checks the resolved root and array recorded by the measurement.

## Linked Zarr arrays in training split checks (2026-11-24 UTC)

This pass starts from main `9c62e57e`. Two configured Zarr groups could point
their level-0 links at one array while passing the holdout split check. Real
trainer fixtures using a linked group as labeled or active UA-MT input reached
Torch setup even though the reader would use the holdout array.

The split check and volume wrapper now use the same stat-only array selection.
Setup compares both the configured roots and the resolved arrays before the
trainer opens labels or initializes the device. A bare array still takes
precedence over any unused level-0 link. Copied or physically overlapping crops
still require split review.
[Workspace split diagnostics](WORKSPACE_STATUS.md)

PR review reproduced the same path gap in checkpoint preflight. A checkpoint
destination could name a chunk in an external level-0 array while the guard
protected only the configured group. The guard now also protects the selected
array for training, validation and active UA-MT inputs. The real-trainer
fixture confirms refusal before Torch setup and preserves the chunk bytes.

## Depth bands for linked Zarr arrays (2026-11-24 UTC)

This pass starts from main `8fe5d55c`. The depth-band matcher inferred local
array identity by removing a trailing `0`. A linked level 0 could read the
same array while losing the recorded band. In a CPU prediction fixture the
linked view started at Z=2 instead of the band's Z=1. A UA-MT fixture read the
same CT over its whole depth. The old matcher also conflated separate bare
arrays when one was stored in a directory named `0` under the other.

The matcher now uses the same local array selector as the volume reader.
The inference and UA-MT fixtures recover the band, and distinct bare arrays
keep separate depth decisions. Remote version identity and the offline
spelling fallback remain supported. Copied volumes and physically overlapping
crops still need independent alignment and split review.
[Regional inference depth selection](VOLUME_INFERENCE.md)

Review found that live UA-MT could borrow the band from an unrelated array
when the training path also existed in another checkout, or when a stale
deprecated `uri` coexisted with `uris`. Live matching now uses the normalized
labeled list and the same working directory as the actual reads. Both
fixtures keep the valid band's read range and return to full-depth sampling
for the unrelated array.

## Single-model regional CT bounds before model setup (2026-11-24 UTC)

This pass starts from main `2d054b63`. The single-model command checked
the region's fit against the CT shape after model construction and device
transfer. Three CPU fixtures reached model construction for out-of-bounds
regions with explicit or automatic depth selection.

The command now checks the selected CT dimensions after path preflight and
before building the model. The fixtures stop before model setup or output
publication. Representative GPU peak memory and ensemble residency
measurements remain open.
[Regional inference](VOLUME_INFERENCE.md)

Review found that automatic depth selection opened a second CT reader. A
retargeted level-0 link could therefore combine the first array's depth
choice with a different array's voxels. The command now uses one strict
reader and checks that its selected array agrees with the artifact plan.
The stable-link fixture opens once, and the retargeted fixture stops before
model construction.

## Ensemble member preflight (2026-11-24 UTC)

This pass starts from main `1a542772`. The ensemble previously constructed
and transferred members before checking compatibility. CPU fixtures reached
construction for rejected patch-size, voxel-scale, ridge-sigma and ridge-depth
combinations. A missing later checkpoint also allowed earlier construction.

The command checks every checkpoint path first. It then loads checkpoints one
at a time on CPU and compares each configuration with the preceding members
before constructing that model. Earlier compatible members can already be on
the inference device when a later configuration fails. Representative memory
and ensemble residency measurements remain open.
[Regional memory observations](VOLUME_INFERENCE.md#regional-memory-observations)

Review reproduced a device transfer before strict weight loading reported
a tensor shape mismatch. Each ensemble member's state is now loaded
strictly on CPU before transfer. The mismatch fixture tracks the transfer
calls, and the successful mixed-depth fixture covers both member orders.

## Single-model checkpoint state preflight (2026-11-24 UTC)

This pass starts from main `33b771fd`. The ensemble's mismatch fixture also
reproduced a device transfer in single-model prediction before strict state
loading rejected the checkpoint. The single-model command now checks the
complete weights on CPU and releases the checkpoint before transferring the
model. The regression covers both regional commands. Representative GPU
memory and ensemble residency measurements remain open.

## Checkpoint symlinks during regional prediction (2026-11-24 UTC)

This pass starts from main `86aec0f6`. When a checkpoint symlink moved after
single-model prediction loaded its weights, artifact planning protected the
new destination alone. A CPU fixture overwrote the loaded checkpoint with
`--metadata_out`. With a separate metadata destination, the recorded path
described the replacement while the hash described the loaded file.

The command resolves the input before reading it and binds artifact protection
and the metadata path to that selected file. Both fixture variants now preserve
the loaded checkpoint and the new link target. Path checks remain snapshots.
The ensemble's checkpoint identity and representative GPU peak measurements
remain open.

PR review reproduced a second collision when the link moved during inference.
The final publication check also resolves the requested checkpoint path again,
so it protects the new target and preserves the prior metadata in that case.

## Ensemble checkpoint symlinks (2026-11-24 UTC)

This pass starts from main `f493d6bc`. Three ensemble fixtures reproduced
the remaining checkpoint identity problem. Moving a link after loading
changed the recorded member path or let metadata overwrite the file that
supplied the weights. Moving the link during inference also let metadata
overwrite its new target.

The ensemble resolves its checkpoint paths before loading models and uses
one open file per member for signature checking and CPU loading. It protects
those paths and checks the requested links again before replacing outputs.
The metadata lists the selected members in their loading order. The checks
are filesystem snapshots. Representative GPU peak memory and ensemble
residency measurements remain open.

## Ensemble region and output preflight (2026-11-24 UTC)

This pass starts from main `adfc912d`. Seven invalid geometry fixtures and
two output collisions reached ensemble model construction. The command now
validates geometry, shard settings and artifact destinations as soon as it
knows the first checkpoint's patch size, before building or transferring any
model. Compatibility checks still precede opening the CT reader, and actual
volume bounds use the deepest compatible member.

The early plan checks the declared CT and selected array again before opening
the reader and before publication. Retargeted level-0 link fixtures stop
without replacing prior outputs. Representative GPU peak and ensemble
residency measurements remain open.

PR review found that a valid shard index assigned zero tiles could still
reach model setup. The command now builds the lazy tile plan during preflight,
and that fixture stops before constructing a member.

## Single-model CT selection before publication (2026-11-24 UTC)

This pass starts from main `0c0c2da8`. A linked level 0 moved to the planned
ink export while an explicit-Z command opened the original reader or ran
inference. Both runs overwrote the newly selected CT array, replacing its
`6 × 24 × 24` shape with `1 × 11 × 13` in the CPU fixtures.

Single-model prediction now checks the opened reader against the output plan
and reuses the ensemble's CT selection checks before model setup and before
publication. Both cases preserve the existing Zarr tree and metadata. The
checks are filesystem snapshots. Representative GPU measurements remain open.

PR review found that automatic Z could accept a changed group link when both
groups pointed to the same array. The fixture overwrote the original group's
`.zattrs`. The command now binds the group as well as the array before opening
the reader, so this case stops before model setup and preserves the attributes.

## Single-model empty shard preflight (2026-11-25 UTC)

This pass starts from main `1095695d`. The empty-shard check added for the
ensemble also applies to single-model inference. The single-model fixtures
reached the CT reader before detecting an in-range shard with no assigned
tiles, with either an explicit Z or automatic depth selection.

Argument validation and lazy tile planning now run before CT setup. Only an
omitted automatic Z is deferred, and the final region still uses the opened
array's bounds. Both CPU fixtures reject the shard before opening CT or
building a model. Representative GPU peak measurements remain open.

## CT preview reads before regional publication (2026-11-25 UTC)

This pass starts from main `cf9250f9`. A one-tile shard could finish inference
and replace outputs before its full-width CT preview reached a malformed
chunk outside the shard. CPU fixtures for both regional commands reproduced
changed Zarr metadata and a removed shard sidecar on the failed rerun.

Both commands capture the preview slice before the final source and output
checks and any publication. The fixtures now preserve all prior output bytes.
The float32 preview plane stays in memory during export. Publication still
uses separate writes, and representative GPU and host memory measurements
remain open.

## Regional preview format preflight (2026-11-25 UTC)

This pass starts from main `b1d9e8c3`. Both regional commands accepted an
unsupported preview format from the filename or Matplotlib's default. They
replaced artifacts and removed the old sidecar before savefig reported the
format error. Four CPU reruns reproduced the lost sidecar and changed outputs.

The shared output plan now checks the format before model construction and
passes it separately from the filename. Dot-only names still resolve to the
default extension, and the explicit format lets savefig write that dotfile.
The failed reruns preserve prior outputs. Runtime rendering failures and
representative GPU and host memory measurements remain open.

PR review reproduced a refusal for a writer registered during the active
backend's import. The plan checks the updated registry after loading that
backend. A synthetic backend fixture confirms its registered writer can save.

## Regional preview figure cleanup (2026-11-25 UTC)

This pass starts from main `e545623b`. Both regional commands leaked a
Matplotlib figure when layout or saving raised. Four CPU fixtures reproduced
the retained figure after a failed call in a process with another open figure.

The preview now closes its own figure on success or failure. Layout and saving
use that figure directly. The interrupted-publication checks still exercise
sidecar invalidation after arrays have been replaced. Staging runtime rendering
before publication and measuring representative peak memory remain open.

## Stage regional preview rendering before publication (2026-11-25 UTC)

This pass starts from main `bc01ce5c`. A layout or save failure could still
invalidate the old sidecar and replace arrays. Four reruns reproduced this;
the save fixtures also wrote an incomplete preview at the final path.

Both commands render in a private temporary directory with the planned
filename and format. They validate the main preview and any regular sibling
files emitted by the renderer before replacing outputs. Tests verify failed
renders preserve prior files, published companions keep their names, and a
companion that aliases metadata is refused. The sidecar still comes last;
errors during publication can leave partial outputs. Representative peak
memory measurements remain open.

## Atomic prediction sidecar publication (2026-11-25 UTC)

This pass starts from main `9ac5af50`. An interrupted first sidecar write
left truncated JSON. When the optional coherence update was interrupted,
the command logged a warning and reported completion with its valid sidecar
replaced by truncated JSON. Both single-model CPU fixtures reproduced this.

The shared prediction writer now stages the JSON beside its destination and
publishes it by rename after the write completes. An interrupted first write
leaves no success record, and a failed optional update preserves the valid
record without coherence. This protects the sidecar as an individual file.
The output family still uses separate writes, and peak memory remains open.

## Atomic regional preview file replacement (2026-11-25 UTC)

This pass starts from main `7682fed0`. After preview staging, both commands
copied each file directly over its destination. Four CPU reruns interrupted
the copy after writing partial bytes. The old preview or companion file was
truncated in every case.

The shared preview publisher copies to a sibling temporary file, rechecks the
destination and renames the completed file into place with its output mode.
The reruns preserve the particular file whose copy failed, remove the temporary
file and leave the completion sidecar absent after publication has begun.
The output family still uses separate writes. Peak-memory measurements remain
open.

## Atomic regional NumPy array replacement (2026-11-25 UTC)

This pass starts from main `7b39a255`. Six CPU shard reruns interrupted the
NumPy writer while replacing ink, fiber or blend weights. Both regional
commands left the targeted NPY truncated in all three cases.

The commands now use the same guarded staging as their sidecars and previews.
Each float32 NPY is written to a sibling temporary file and renamed over the
destination after a final path check. An interrupted write preserves the
targeted file and leaves no success sidecar for the current run. PNG and Zarr
export writes and representative peak-memory measurements remain open.

## Staged VC3D Zarr export replacement (2026-11-25 UTC)

This pass starts from main `d963652b`. Four CPU reruns interrupted the writer
after it changed the level-0 chunk of an ink or fiber export. Both regional
commands left the previous Zarr directory with changed pixels.

The shared VC3D writer now builds the array and metadata in a sibling staging
directory before installing it. Existing sibling entries are copied, the
destination is checked again, and replacement preserves the output root and
metadata modes. The staged-directory publisher restores the old directory if
installation fails. Directory replacement uses two renames, and the regional
output family still publishes separately. Representative peak memory remains
open.

PR review reproduced a stale level-0 shape when opening the replacement
through a copied `.zmetadata` index. The staged writer regenerates that index
for already-consolidated stores and preserves its permission mode. The fixture
reads the new shape and the retained sibling level through the index.

## Atomic regional grayscale PNG replacement (2026-11-25 UTC)

This pass starts from main `05aef8ab`. Four CPU reruns interrupted Pillow
after it wrote partial bytes for an ink or fiber PNG. Both regional commands
left the targeted export truncated.

The commands now stage each grayscale PNG beside its destination and pass
the format explicitly to Pillow. The shared path check and rename publish
the complete file with its output mode. The targeted file survives a failed
encode, and the success sidecar stays absent after publication begins. Zarr
export writes and representative peak-memory measurements remain open.

## Prepare regional Zarr exports before publication (2026-11-25 UTC)

This pass starts from main `21f35420`. An interrupted Zarr encode preserved
the individual destination after the staged-directory fix, but four CPU
reruns still lost the prior completion sidecar and changed NumPy or PNG files.
The two fiber failures had already installed the replacement ink store.

Both regional commands now build the requested ink and fiber stores before
invalidating the prior sidecar. They recheck source selection and artifact
paths after encoding, then write the arrays and PNGs, install the prepared
stores and finish with a new sidecar. The fixtures retry with changed model
weights and verify the full prior output tree survives each encoding failure.
The regional output family still publishes separately. Preparing both stores
can require disk space for both staged copies at once. Representative GPU and
host peak-memory measurements remain open.

## Prepare regional NumPy, PNG and preview files before publication (2026-11-25 UTC)

This pass starts from main `b6d89ab4`. Interrupted array saves, PNG encodes
and preview copies preserved the particular file being written, but removed
the prior completion record in all 14 single-model and ensemble reruns.
Later failures also left files from two different runs in the output folder.

Both commands now prepare the NumPy arrays, grayscale PNGs, preview files
and VC3D stores on the destination filesystem before invalidating the prior
sidecar. They recheck the source and output plan after staging. The reruns
use changed weights and confirm that all previous output bytes survive a
preparation failure. The four existing interrupted-Zarr cases still pass.

Staged payloads need additional disk space alongside the previous run. After
publication begins, each artifact still installs separately and metadata
comes last. Optional proofreader export and representative GPU and host
peak-memory measurements remain outside this verification.

Review moved the four stale-sidecar checks to the final file replacement.
The tests confirm both canonical and custom records are invalidated before a
new prediction file appears, including when installation stops after a rename.

## Prepare the regional proofreader mask before publication (2026-11-25 UTC)

This pass starts from main `3c5dbd30`. Two single-model reruns interrupted a
proofreader mask chunk or attribute write. The old mask survived, but the
command had already installed new prediction files and removed the previous
completion sidecar.

The mask writer now supports preparing a store before committing it. Regional
prediction prepares the mask alongside the other outputs, then checks the
source and output plan again before replacing artifacts. Standalone mask
exports still install immediately after preparation. The changed-weights
reruns verify byte-for-byte preservation of the full prior output tree.

The published files, stores and completion record still install separately.
Staging the mask also requires space for its replacement alongside the old
store. Proofreader coordinate alignment, training ingestion and representative
GPU and host peak-memory measurements remain open.

Review reproduced a filename-length error for a valid 239-character stem.
The mask now uses a short staging prefix, and the regression opens the mask
at its final path and checks the completion record and staging cleanup.

## Prepare regional completion metadata before publication (2026-11-25 UTC)

This pass starts from main `65a9cd01`. Four CPU reruns with changed weights
interrupted JSON encoding or a temporary metadata write. Both commands had
already removed the old completion record and installed the new payloads.

Both commands now serialize and write the completion record while the
regional outputs are staged. A final source and artifact check precedes
invalidation. The completed record installs after the payloads. The four
regressions compare the entire previous output tree. Optional memory
profiling now collects its initial metadata observation after output
preparation and before installation, and a failed observation preserves
the prior run. Optional coherence still adds a later observation.

After installation starts, the individual replacements remain separate.
The completion record is absent if an installation fails before it can be
published. Representative GPU and host peak-memory measurements remain open.

## Restore the first regional sidecar if invalidating the second fails (2026-11-25 UTC)

This pass starts from main `df213ccf`. A rerun with both the canonical and
selected custom sidecar present could remove one record and then fail to
remove the other. Two CPU fixtures reproduced a missing record even though
all previous prediction payloads survived.

Both regional commands now retain the first record in the same filesystem
while removing the second. A failed removal restores the first record at
its original path. If restoration itself fails, the error names the backup
so it can be recovered. A single previous record still requires only one
removal. The fixtures check both records, their modes and all previous
payload bytes after the injected failure.

Once payload installation starts, each replacement still runs separately.
The new completion record is installed only after the payloads succeed.
Representative GPU and host peak-memory measurements remain open.

Review added recovery checks for a failed restore in both commands. They
verify the backup location in the error, the private directory mode and the
original record's mode and bytes. The file-mode audit now lists this private
workspace with the other temporary directories that never become outputs.

## Reduce blend normalization allocations (2026-11-25 UTC)

This pass starts from main `62f9705c`. A Torch CPU allocation trace on a
4096-by-4096 float32 plane showed that both complete and partial
normalization allocated 64 MiB for an all-ones fallback and another 64 MiB
for the selected denominator. The division result also allocated 64 MiB.

Complete predictions now divide by their validated weights directly. Shards
use a four-byte scalar of the weights' dtype and device when constructing the
denominator. In the repeated CPU trace, complete normalization dropped both
64 MiB temporaries. Partial normalization replaced the 64 MiB fallback with
the scalar and retained the denominator. The fixtures compare exactly with
the previous formula on strided weights and verify both inputs are unchanged.

These measurements describe operator allocations for one plane. The memory
cap covers the same three persistent accumulators. Representative end-to-end
GPU and host peak-memory measurements and ensemble residency remain open.

## Reduce regional coverage-count allocations (2026-11-25 UTC)

This pass starts from main `a8ef90e2`. The coverage statistic for a
4096-by-4096 float32 weight plane allocated a 16 MiB boolean mask and cast it
to a 128 MiB int64 tensor in the Torch CPU trace. Complete predictions had
already validated that every weight was positive, so their count was
redundant.

Both regional commands now report full coverage after successful complete
normalization. Shards count nonzero entries in the positive-weight mask
directly, retaining the same fraction. The repeated CPU trace recorded no
tensor allocation for complete coverage reporting. The shard kept its
16 MiB mask and eliminated the 128 MiB conversion. The synthetic count
agreed exactly for a plane containing positive, zero and negative weights.

The ten complete-region and shard CLI fixtures guard against summing a
region-sized boolean tensor and still verify the published coverage. These
measurements describe the CPU coverage operation. Representative end-to-end
GPU and host peak-memory measurements and ensemble residency remain open.

## Bound probability-to-image conversion allocations (2026-11-25 UTC)

This pass starts from main `2a6ab7bb`. Quantizing a 4096-by-4096 float32
probability plane allocated separate full-size clipped and scaled arrays.
The original expression peaked at 128.00 MiB of traced allocations with the
source already resident.

Regional and production exports now share a blockwise conversion. Each
iteration applies the same clipping, scaling and truncation to at most
262,144 elements, writing into the final uint8 image. The repeat trace
peaked at 18.01 MiB, including the 16 MiB result, and matched every original
pixel. Fixtures compare contiguous and strided read-only inputs, verify the
block bound and confirm that regional PNGs and Zarr arrays agree with the
original formula applied to the saved NumPy planes.

These figures are for one CPU conversion, with the source excluded from the
trace. Representative whole-run CPU and GPU peaks and ensemble residency
remain open.

## Skip unused regional fiber accumulators (2026-11-25 UTC)

This pass starts from main `b0695294`. Three CPU fixtures traced a full
float32 fiber allocation even when the run published ink alone. They cover
single-model and ensemble models without a fiber head and a mixed ensemble.
Each old 11-by-13 fixture allocated a 572-byte fiber plane alongside ink and
weights and then normalized and copied a fiber result that was discarded.

Both commands now accumulate and normalize regional fiber only when the
run publishes it. The fixtures confirm that the only full-size zeroed copy
of the ink plane is for blend weights. Omitting one float32 accumulator
saves 64 MiB of persistent storage at 4096 by 4096. Models still go through
the same output validation and the no-fiber preview retains its placeholder.

The preflight policy and recorded resource plan continue to budget for
three planes before model construction. Representative whole-run CPU and
GPU peak-memory measurements and ensemble residency remain open.

## Bound empty fiber preview allocations (2026-11-25 UTC)

This pass starts from main `50e18884`. Ink-only previews built a full-size
black image for the empty fiber panel. Constructing the old 4096-by-4096
float32 placeholder and adding it to Matplotlib peaked at 144.04 MiB of
traced CPU allocations.

A shared helper now draws one zero pixel across the original source
extent, respecting Matplotlib's upper and lower image origins. The repeat
trace peaked at about 21 KiB. Four regional CLI fixtures preserve the
visible bounds and verify the placeholder has one pixel. Twelve Agg
comparison renders matched pixel-for-pixel across both origins, multiple
aspect ratios and two interpolation settings, including a scale-bar patch.

These figures cover the empty panel's construction. Whole-run CPU and GPU
peak-memory measurements and ensemble residency remain open.

## Prepare production prediction artifacts before installation (2026-11-25 UTC)

This pass starts from main `e105b766`. An interrupted production Zarr
chunk write removed the previous completion record. An interrupted JSON
write also left the new Zarr installed. Both failures were reproduced in
CPU reruns with changed checkpoint weights.

Production now uses the regional writers' staging contexts for both the
Zarr and completion record. It rechecks the output plan after staging and
installs the completion record last. Both preparation-failure fixtures
preserve the prior output tree byte-for-byte. The installation-failure
fixture confirms a failed final metadata rename leaves the record absent.

Preparation needs space for the replacement store alongside the previous
one. The store and completion record still install separately. Production
and regional whole-run peak-memory measurements remain open.

## Recheck production input aliases before publication (2026-11-25 UTC)

This pass starts from main `8fb90d88` and extends the regional input
safety checks to production. Three CPU reruns retargeted the requested CT
group link, its level-0 link, or the checkpoint link during export staging.
The existing plan still described the original resolved inputs and accepted
publication over the newly selected Zarr or metadata path.

Production now verifies the requested CT group and array selection and
checks the current checkpoint alias for output collisions before staging and
again before installation. All three fixtures refuse the changed selection
or collision, preserve the previous outputs byte-for-byte, and clean staging.
Checkpoint metadata continues to identify the bytes captured for the run.

These checks observe the filesystem at explicit points in the run. Keep
input paths stable and serialize writers. Whole-run peak-memory measurements
remain open.

## Bind opened production inputs to the artifact plan (2026-11-25 UTC)

This pass starts from main `35630d83`. The production command rechecked
requested input paths before publication, but it accepted a CT reader or
checkpoint capture whose resolved path differed from the plan. CPU fixtures
substituted a reader for a different array and a checkpoint capture from a
different file. In the dry-run fixture, the plan reported the original CT
path alongside dimensions from the other array.

Production now compares the captured checkpoint path before decoding and
the opened CT array path before checking geometry or returning a dry-run
plan. The three fixtures refuse the mismatch and preserve prior outputs.
Keep paths and source data stable for the run. The checks compare resolved
paths at the points where inputs are captured or opened. Whole-run
peak-memory measurements remain open.


## Profile memory in production inference (2026-11-25 UTC)

This pass starts from main `98600d5c`. The production CLI rejected
`--profile-memory` in three fixtures and had no way to emit the same memory
observations as regional inference.

The production flag now records the shared memory schema before model
construction, after loading, after inference and after the Zarr has been
staged. The final observation is part of the staged completion record.
Dry runs with the flag still return the metadata-only plan, and default
inference creates no profiler. CPU fixtures verify byte-identical output
pixels and preservation of the previous result if final sampling fails.

The available tests exercise production on CPU and use the shared profiler's
mocked CUDA coverage. Representative 4090 and full-scroll measurements,
including ensemble residency, remain open.

## Release production blend planes before export (2026-11-26 UTC)

This pass starts from main `7dcaa085`. A CPU fixture tracked both production
blend accumulators through normalization using weak references. They were
still live when uint8 conversion started, even though the normalized host
array was the only result needed by export.

Production now drops both accumulator references after creating the host
array and before the `inference_complete` observation. The fixture verifies
that neither tensor is still resident as quantization starts and compares
every exported pixel with the existing expected value. Two float32 planes
at 4096 by 4096 account for 128 MiB of storage. Representative GPU allocator
peaks and whole-run process peaks remain open.

## Release ensemble members before blend normalization (2026-11-26 UTC)

This pass starts from main `3d79c62f`. Complete and sharded CPU fixtures
tracked two ensemble models and their parameters with weak references.
The command still held both members during blend normalization, after their
last tile prediction.

The command now drops the model list and the final loop reference before
normalizing the blend. The fixtures confirm both models and their parameters
are gone at that point and compare every saved ink and fiber value with the
expected result. Shards still export their blend weights. All members remain
resident during tiled prediction. Representative GPU allocator and process
peaks still need measurement.

## Release regional blend buffers before preview rendering (2026-11-26 UTC)

This pass starts from main `68b57123`. Four CPU fixtures found that both
regional commands still held their blend-weight tensors at the
`inference_complete` observation. The ensemble also retained both raw
probability accumulators at that point. Single-model prediction had
already replaced its raw probability buffers during normalization.

The ensemble now releases each raw probability accumulator after copying
its normalized result to the host. Both commands drop the weight tensor
after reporting coverage. Only shards retain a host array of weights for
export. The fixtures check the reference lifetimes before preview rendering
and compare saved probabilities and shard weights exactly.

Each float32 plane accounts for 64 MiB of storage at 4096 by 4096. Complete
ensemble runs with a fiber head release three such buffers before the
preview, and complete single-model runs release one additional buffer. On
CPU, a shard's weight array shares the original weight storage. On CUDA,
shards transfer their weights to host memory before the preview rather
than during export. Representative GPU and whole-process peaks remain open.

## Release production checkpoint storage after loading (2026-11-26 UTC)

This pass starts from main `ef623869` and applies the regional
checkpoint lifetime fix to production. CPU fixtures for both
`model_state_dict` and the legacy `model` entry found that production
held unused optimizer storage when it opened the CT and still held the
saved weight storage when it transferred the initialized model.

Production now keeps only the configuration and selected weights after
checkpoint preflight. After strict weight loading it drops the saved state
before moving the model to the inference device. The fixtures track actual
tensor storage and confirm that the loaded weights produce the expected
pixels, including the remainder batch. The memory saved depends on the
checkpoint contents. Representative GPU and whole-process peaks remain open.

## Release single-model predictors before blend normalization (2026-11-26 UTC)

This pass starts from main `d4d1da0b` and applies the ensemble's model
lifetime fix to single-model regional and production inference. Three CPU
fixtures found the model and its parameter storage still live when blend
normalization began, after the last tile or batch.

Both commands now drop the model before normalization. Production passes
it into the batch helper and releases it after flushing the remainder.
The fixtures verify release for complete and sharded regional predictions
and batched production. Saved probabilities, production pixels and the
remainder batch are checked, alongside the existing two-model ensemble
cases. Representative GPU and whole-process peaks remain open.

## Release rendered preview image arrays before export (2026-11-26 UTC)

This pass starts from main `15b8dad4` and follows up on preview figure
cleanup. CPU fixtures for both regional commands found that Matplotlib
still held the four image arrays when numeric artifact staging began.
Closing the figure removed it from pyplot while the local axes still
held the images.

The preview context now clears the figure after rendering and closes
it on both success and failure. In a 2048-by-2048 Agg render, the two CT
images and the ink and fiber images held 64 MiB of float32 array storage
after the previous cleanup. All four image arrays and their backing
arrays were released after the change, and the PNG matched byte for byte.
The CLI fixtures check the release before export. Representative process
and GPU peaks remain open.

## Bound proofreader mask staging allocations (2026-11-26 UTC)

This pass starts from main `03bca83f` and follows up on proofreader mask
staging. Both supported encodings reproduced a full numeric copy and
whole-mask validation before construction of the boolean publication snapshot.

The writer now captures and validates at most 262,144 elements at a time.
It writes each block into one boolean snapshot and tracks which encoding
remains valid across the complete mask. Noncontiguous arrays and both
encodings produce the same decoded voxels, and a mixture across blocks
still preserves the prior store.

A sparse 4096-by-4096 float32 mask staged on CPU peaked at approximately
97 MiB of traced allocations before the change and 18 MiB afterward,
with the input already allocated. The exported Zarr store matched byte
for byte. These figures cover mask staging. Coordinate alignment,
training ingestion and representative whole-run peaks remain open.

## Reduce uncertainty entropy allocations (2026-11-26 UTC)

This pass starts from main `669e51f3` and follows the proofreader mask
staging review back to the entropy calculation. The previous formula
formed two identical probability complements and allocated separate
full-size entropy negation and subtraction results.

The scorer now uses one complement and reuses the fresh entropy output
for negation and subtraction. Mask generation releases the entropy tensor
after thresholding and before converting the mask to float32. The formula,
endpoint behavior and input validation are preserved. Fixtures compare
strided float32 and float64 inputs exactly and check the gradients.

For a 4096-by-4096 float32 CPU probability map, PyTorch's allocator trace
during uncertainty mask generation peaked at 256 MiB before the change
and 128 MiB afterward. The input was already resident and the masks matched
exactly. These figures describe mask generation. Representative GPU and
whole-process peaks remain open.

## Release the preview CT slice after its last use (2026-11-26 UTC)

This pass starts from main `28c735ee` and follows up on regional preview
array cleanup. Both regional commands kept the original CT slice through
numeric export after rendering released the figure's image copies.
Single-model prediction also held it while staging the coherence metadata
after scoring.

Ensemble and default single-model prediction now release the slice before
numeric staging. With optional coherence enabled, single-model prediction
uses the original slice for scoring and releases it before staging the
updated metadata. The fixtures observe the slice's backing array and verify
one full-slice read, the original scoring input and the published score.
A 4096-by-4096 float32 slice accounts for 64 MiB of host array storage.
Representative whole-process and GPU peaks remain open.

## Release normalized regional tensors after their last device use (2026-11-26 UTC)

This pass starts from main `9ffd963c` and follows up on regional blend
buffer lifetime. Three CPU fixtures simulated host transfers with distinct
storage and found that the single-model command held both normalized
probability tensors through metadata staging.

The command drops the fiber tensor after copying it to the host. It holds
the original ink tensor only when uncertainty scoring is planned, then
drops it before mask staging or after a handled import failure. The fixtures
cover skipped uncertainty, a complete mask, and a shard. They verify the
original scoring tensor and exact saved probabilities.

Each 4096-by-4096 float32 plane accounts for 64 MiB of storage when the
device and host copies are distinct. On CPU the NumPy outputs continue
to share the normalized tensor storage. Representative GPU allocator
and whole-process peaks remain open.

## Release the uncertainty mask tensor before Zarr staging (2026-11-26 UTC)

This pass starts from main `c77ea39c` and follows up on device tensor
lifetime during regional uncertainty export. A CPU fixture simulated a
host transfer with distinct storage. The original mask tensor remained
live during proofreader Zarr staging, which reads only the host array.

Single-model prediction now releases the mask tensor after the transfer.
The fixture verifies release before staging and release of the host array
before completion metadata is prepared. A 4096-by-4096 float32 mask
occupies 64 MiB on the inference device when host and device storage are
distinct. CPU inference still shares the storage through the NumPy array.
Representative GPU allocator and whole-process peaks remain open.

## Release production export arrays after their last use (2026-11-26 UTC)

This pass starts from main `1cf3a9ea` and follows up on production blend
buffer lifetime. A CPU fixture observed the normalized probability array
and quantized image still live when completion metadata was staged.

Production now computes the mean and maximum from the normalized array
before preparing the Zarr store and drops that array after computing the
statistics. It releases the uint8 image after store preparation, before
metadata staging. The fixture checks the lifetimes, published statistics
and exact output pixels. At 4096 by 4096 the float32 and uint8 arrays
account for 64 MiB and 16 MiB of host storage, respectively.
Representative whole-process and GPU peaks remain open.

## Reduce CT normalization allocations (2026-11-26 UTC)

This pass starts from main `7d0cd1c6` and follows up on regional peak
memory. The CT reader allocated a float32 conversion and a separate
scaled array. Nonnative uint16 CT also used a full byte-order copy.

The reader now classifies the dtype in native byte order, casts the
samples directly to native float32 and scales that output in place.
The regression covers read-only strided uint8 and uint16 inputs in both
byte orders and verifies exact values and unchanged source bytes.
The strict-read checks and legacy normalization fallback still apply.

For a 4096-by-4096 slice with decoded input already resident, peak
traced CPU allocations for normalization fell from 128 MiB to 64 MiB
for uint8 and native uint16, and from 160 MiB to 64 MiB for nonnative
uint16. Every normalized sample matched. These figures cover conversion
and scaling. Representative whole-process and GPU peaks remain open.

## Remove full-chunk temporaries from strict CT validation (2026-11-26 UTC)

This pass starts from main `f608fd59` and follows up on CT normalization
memory. Strict reads previously allocated an array-wide finiteness
check for every accepted dtype. Floating-point reads also allocated a
full absolute-value array and comparison mask.

The dtype check already establishes that uint8 and uint16 values are
finite and fit within float32. Floating-point reads now check the
minimum and maximum, which propagate NaN. Exact float32 endpoints still
pass, and a single NaN, infinity or out-of-range value still fails.
The fixtures verify this behavior on strided and nonnative inputs.

For a 4096-by-4096 read with decoded input already resident, traced CPU
validation allocations fell from about 16 MiB for uint8 and nonnative
uint16, 80 MiB for float32, and 144 MiB for nonnative float64 to at most
0.13 MiB across those cases. This measures decoded-chunk validation.
Representative whole-process and GPU peaks remain open.

## Bound blend validation allocations (2026-11-28 UTC)

This pass starts from main `b7f02e43` and follows up on
[blend normalization](#reduce-blend-normalization-allocations-2026-11-25-utc).
The shared regional and production normalizer allocated full-plane
finiteness checks, plus a full-plane coverage check for complete blends.
It now checks the minimum and maximum of each supported floating-point
plane. Complete blends verify positivity from the weight extrema.
Partial blends still use a per-pixel coverage mask for division.

On a 4096-by-4096 float32 plane with inputs already resident, Torch CPU
operator allocations during normalization fell from about 304 MiB to
64 MiB for complete predictions, and from 368 MiB to 144 MiB for shards.
These are cumulative allocations including the result. Regression tests
cover exact division on strided inputs, nonfinite values, and nonpositive
weights. Representative process and GPU peak measurements remain open.

## Release logits between regional mirror passes (2026-11-29 UTC)

This pass starts from main `c15bef4a` and follows up on regional inference
memory. During mirrored test-time augmentation, the shared prediction
loop retained the previous ink and volumetric fiber logits until after
the next model forward began.

The per-mirror forward now validates and converts its logits within one
call. Only the planar probabilities return to the mirror averaging loop.
A CPU fixture with a 16-by-256-by-256 float32 tile observed 4.25 MiB of
previous logits at the start of each later forward before the change and
zero afterward. Ink and fiber probabilities matched exactly. This measures
retained output storage. Representative GPU and process peaks remain open.

## Bound tile validation and strided blend allocations (2026-11-29 UTC)

This pass starts from main `202d2b6a` and follows up on blend validation
and regional inference memory. Input tiles and model logits used full
elementwise finiteness checks. The combined minimum and maximum reduction
also copied each noncontiguous blend plane into a contiguous buffer.

The shared validation now checks scalar extrema for supported floating
tensors. Contiguous inputs use the combined reduction. Strided views use
separate reductions that operate directly on their layout. The checks
continue to reject NaN and infinity.

Torch 2.9.1 CPU traces with inputs already resident measured cumulative
operator allocations of 15.69 MiB before and 1.25 MiB after for preparing
one 16-by-256-by-256 float32 tile and converting its supplied logits to
probabilities. A complete 4096-by-4096 strided blend fell from about 192 MiB
to 64 MiB. Outputs matched exactly in both fixtures. Representative GPU
and process peak measurements remain open.

## Reuse the production host batch buffer (2026-11-29 UTC)

This pass starts from main `6938cc5b` and follows up on
[production memory](#profile-memory-in-production-inference-2026-11-25-utc).
Production retained the prepared CPU tiles while stacking and running
each batch. The runner now copies each tile directly into a reusable host
buffer sized to the smaller of the requested batch size and tile count.
The final forward uses only the filled rows, and the buffer is released
before blend normalization.

A synthetic local Zarr run with sixteen 16-by-256-by-256 float32 input
tiles observed 128 MiB of host input storage at model entry before the
change and 64 MiB afterward. The exported pixels matched exactly. The
regression covers complete and remainder batches and a batch size larger
than the tile count. These observations cover input storage. Representative
GPU and process peak measurements remain open.

## Bound strict normalization and production output checks (2026-11-29 UTC)

This pass starts from main `fbe913bb` and follows up on
[tile validation](#bound-tile-validation-and-strided-blend-allocations-2026-11-29-utc).
The strict loader still used a full elementwise finiteness check after
conversion to float32. Production also used these checks on its batched
ink logits and probabilities. Those paths now share the existing
scalar-extrema validation. The checks still catch overflow introduced by
conversion, nonfinite logits before sigmoid, and nonfinite probabilities
after resizing.

In a synthetic local Zarr run with sixteen 16-by-256-by-256 input tiles
and one production batch, cumulative Torch CPU operator allocations fell
from 218.25 MiB to 92.25 MiB. Every exported pixel matched. Regression
coverage includes full and remainder batches and the interpolated
output path. Representative GPU and process peak measurements remain open.

## Release regional tile buffers after their last use (2026-11-29 UTC)

This pass starts from main `a889113e` and follows up on regional input
and blend memory. Both prediction loops kept the previous tile's source,
prepared input and probability tensors through the next source read.
The final tile and blend window also stayed live during normalization.

The loops now release each tile's buffers after the corresponding
transfer, prediction or accumulation. They release the window before
normalization. The fixtures verify these lifetimes and exact probabilities
for single and ensemble predictions, complete regions and shards, and
Hann and Gaussian blending.

A synthetic local Zarr run with 16-by-256-by-256 float32 tiles and a
separate simulated device copy observed 8.50 MiB of previous tile storage
at the next read and 8.75 MiB of tile and window storage at normalization.
Both counts fell to zero. These measurements cover the tracked tensors.
Representative GPU and process peak measurements remain open.

## Reuse the shard blend denominator for normalized output (2026-11-29 UTC)

This pass starts from main `2c087160` and follows up on
[blend normalization](#reduce-blend-normalization-allocations-2026-11-25-utc).
Shard normalization allocated a selected denominator and a separate
result of the same size. When the inputs are nonempty contiguous float32 tensors
of the same shape and device with no gradients, division now writes into
the temporary denominator. The source values and weights keep their
storage, and empty, broadcast, promoted and differentiable inputs retain their
original division behavior.

On a 4096-by-4096 float32 shard with inputs already resident, cumulative
Torch CPU operator allocations fell from 144 MiB to 80 MiB. The fixture
includes positive, zero and negative weights. Its normalized values
matched exactly and both source planes matched their original contents.
Representative GPU and process peak measurements remain open.

## Bound the shard coverage mask (2026-11-29 UTC)

This pass starts from main `2c3ea570` and follows up on
[coverage-count allocations](#reduce-regional-coverage-count-allocations-2026-11-25-utc).
Large contiguous shard weight planes used a full-size boolean mask to
count positive weights. Coverage reporting now reuses one comparison
buffer of at most 1 MiB and sums the block counts on the weights' device.
Complete predictions still report full coverage directly. Small inputs
and noncontiguous views use the direct count.

On a 4096-by-4096 float32 weight plane, cumulative Torch CPU operator
allocations fell from about 16 MiB to 1 MiB. The positive, zero and
negative samples produced the same fraction, and the inputs were
unchanged. This measures the coverage calculation. Representative GPU
and process peak measurements remain open.

## Bound the production checkpoint snapshot in memory (2026-11-29 UTC)

This pass starts from main `fe462eaf` and follows up on
[production checkpoint storage](#release-production-checkpoint-storage-after-loading-2026-11-26-utc).
Production held the complete serialized checkpoint in Python memory
while Torch deserialized its tensors. It now captures large files in
1 MiB blocks into temporary storage, hashing the same blocks that the
decoder will read. The descriptor checks and byte budget still apply
before decoding. Captures up to 8 MiB stay in memory, and both snapshot
types close after the load.

Loading a synthetic 128 MiB checkpoint reduced traced peak Python
allocations from about 128 MiB to 2 MiB. The digest, size, configuration,
and decoded tensors matched. The trace excludes native tensor allocations
and the filesystem cache. Large snapshots require temporary file space
for one checkpoint copy. Whole-process and GPU peak measurements remain open.

## Bound the single-model regional checkpoint snapshot (2026-11-29 UTC)

This pass starts from main `618c46ff` and applies the
[production snapshot](#bound-the-production-checkpoint-snapshot-in-memory-2026-11-29-utc)
to single-model regional inference. The previous path kept the entire
serialized file in Python memory through Torch decoding. It now hashes and
decodes the same checked snapshot, with temporary-file backing for archives
over 8 MiB. Artifact checks still protect the captured path and the current
requested alias. The snapshot closes before model setup.

In a synthetic regional prediction with a 128 MiB checkpoint, traced peak
Python allocations through decoding fell from about 128 MiB to 2.6 MiB.
Checkpoint identity, configuration, ink and fiber probabilities matched.
Fixtures verify the digest after replacement of the original file and
protection after checkpoint symlink retargeting. Large archives require
temporary space for one copy. Whole-process and GPU peaks remain open.

## Release unused regional checkpoint tensors before setup (2026-11-29 UTC)

This pass starts from main `7c34cdf0` and applies the
[production checkpoint lifetime fix](#release-production-checkpoint-storage-after-loading-2026-11-26-utc)
to the regional commands. Single-model inference kept unused checkpoint
tensors through CT open and model construction. Ensemble inference kept
each member's unused tensors through that member's construction.

Both commands now keep the validated config and the model state after
checkpoint preflight. They release the saved state after strict loading
on CPU and before device transfer. The regressions check the single and
two-member paths and verify probabilities from the saved weights.

In a synthetic single-model run, tracked optimizer storage at CT open
and model construction fell from 128 MiB to zero. Both exported probability
planes matched exactly. The tensors are still decoded, and whole-process
and GPU peak measurements remain open.

## Release regional export arrays before metadata staging (2026-11-29 UTC)

This pass starts from main `60fa0b12` and applies the
[production export lifetime fix](#release-production-export-arrays-after-their-last-use-2026-11-26-utc)
to regional inference. Both commands held their host probability planes
and any shard weights after staging the numeric artifacts. They now
release the export references and keep scalar statistics for metadata
and the optional fiber coherence update. Uncertainty scoring retains
its input until the mask is computed.

A synthetic 1024-by-1024 shard held 12 MiB of tracked ink, fiber and
weight storage at metadata staging before the change and zero afterward.
The saved arrays, coverage fraction and statistics matched exactly.
Fixtures cover complete and sharded predictions in both commands.
Whole-process and GPU peak measurements remain open.

## Release the original preview CT slice before rendering (2026-11-29 UTC)

This pass starts from main `81edfee7` and follows up on
[preview CT slice cleanup](#release-the-preview-ct-slice-after-its-last-use-2026-11-26-utc).
Both regional commands kept the original normalized slice through layout
and image rendering after Matplotlib had copied it for the two CT panels.
They now release it after the second CT image call. Single-model inference
keeps the original only when requested fiber coherence still needs it.

In a synthetic 4096-by-4096 Agg preview, original CT array storage at
layout fell from 64 MiB to zero and the PNG matched byte for byte. Both
CLI fixtures check the source lifetime at layout and export. The optional
coherence fixture verifies that scoring receives the original slice.
Whole-process and GPU peak measurements remain open.

## Reuse ensemble tile sums during blending (2026-11-29 UTC)

This pass starts from main `8c7e3b59` and follows up on
[regional tile buffers](#release-regional-tile-buffers-after-their-last-use-2026-11-29-utc).
The ensemble divided each sum by the member count and multiplied it by
the window, allocating a tile-sized result for each operation. It now
averages and weights each sum in place after the final member has
contributed. The window and the operation order are preserved.

In a synthetic three-member float32 CPU blend with 256-by-256 tiles,
the ink and fiber division and multiplication outputs allocated 1 MiB
per tile before the change and zero after. This is cumulative output
allocation across four operations. The accumulated values and window
matched exactly. The CLI fixtures check buffer reuse and exported
probabilities for a complete Hann region and a Gaussian shard.
Representative whole-process and GPU peak measurements remain open.

## Bound regional uncertainty scoring scratch space (2026-11-29 UTC)

This pass starts from main `ea2b3c1c` and follows up on
[uncertainty entropy allocations](#reduce-uncertainty-entropy-allocations-2026-11-26-utc).
Optional regional mask export still scored the complete probability
plane at once. Large contiguous float32 planes on CPU and CUDA now
validate the probability range once, score at most 262,144 pixels at a
time, and write into the final float32 mask. The existing entropy formula,
normalization and strict threshold apply to each block. Channel maps
continue to average entropy across channels before thresholding.

With a synthetic 4096-by-4096 CPU probability plane already resident,
peak traced Torch allocations fell from 128 MiB to 66 MiB, including
the 64 MiB output mask. Every mask element matched. The regression checks
the block bound, a short final block, source preservation and rejection of
a nonfinite value in the last block. Representative GPU and whole-process
peaks remain open.

## Bound the shard normalization mask (2026-11-29 UTC)

This pass starts from main `516ebe2c` and follows up on
[denominator reuse](#reuse-the-shard-blend-denominator-for-normalized-output-2026-11-29-utc).
Large contiguous float32 shard planes still allocated a full-size
boolean comparison before selecting the denominator. CPU and CUDA now
write each selection directly into the denominator through a reusable
mask of at most 1 MiB. Division reuses the denominator when gradients
are absent. Validation reads detached operands, and forward-mode
gradients use the ordinary differentiable division path.

On a synthetic 4096-by-4096 float32 CPU shard with inputs already
resident, peak traced Torch allocations fell from 80 MiB to 65 MiB,
including the 64 MiB output. Normalized values matched exactly. The
regression checks repeated mask use, a short final block, unchanged
inputs and output storage reuse. Representative whole-process and GPU
peaks remain open.

## Keep regional uncertainty masks boolean until staging (2026-11-29 UTC)

This pass starts from main `066348c1` and follows up on
[bounded uncertainty scoring](#bound-regional-uncertainty-scoring-scratch-space-2026-11-29-utc).
Single-model inference expanded its binary mask to float32 on the device
and transferred the expanded array to the host before the writer built its
boolean snapshot. The regional command now requests a boolean mask and
passes it through to the existing writer. The scorer's default return
type and the proofreader store's float32 encoding are preserved.

On a synthetic 4096-by-4096 CPU map, the returned mask went from
64 MiB to 16 MiB, and peak traced Torch allocations during scoring fell
from 66 MiB to 18 MiB. The mask decisions and every file in the staged
Zarr output matched. A CLI regression checks the dtype after a simulated
separate device-to-host transfer. Representative whole-process and GPU
measurements remain open.

## Capture boolean proofreader masks in one pass (2026-11-29 UTC)

This pass starts from main `4cf60fb1` and follows up on
[boolean regional masks](#keep-regional-uncertainty-masks-boolean-until-staging-2026-11-29-utc).
Proofreader staging ran the numeric encoding checks on boolean inputs.
It now captures their logical values into an independent snapshot in
one pass. Numeric inputs still use bounded validation for 0/1 and 0/255.

On a synthetic sparse 4096-by-4096 boolean input, peak traced allocations
during the CPU snapshot fell from 19.51 MiB to 16.00 MiB. Median capture
time over nine runs fell from about 170 ms to 4 ms. The staged float32
Zarr stores matched byte for byte. The regression covers a strided mask
and mutation of its source during chunk writing. The timing covers
snapshot capture. Whole-process and GPU peak measurements remain open.

## Reuse numeric proofreader mask validation buffers (2026-11-29 UTC)

This pass starts from main `70e3ff42` and follows up on
[bounded proofreader staging](#bound-proofreader-mask-staging-allocations-2026-11-26-utc).
The old numeric path allocated membership-test arrays for each block.
The first nonzero sample now determines whether the mask uses 0/1 or
0/255. A bounded capture buffer and comparison buffer are reused across
blocks. The writer still rejects mixed encodings and nonfinite values
before publication.

Median CPU capture time over nine synthetic 4096-by-4096 runs fell
from about 80 ms to 28 ms for sparse float32 0/1 input and from 106 ms
to 7 ms for mixed foreground and background uint8 0/255 input. Peak
traced allocations fell from 18.00 MiB to 17.25 MiB and from 19.25 MiB
to 16.50 MiB respectively. Both snapshots matched exactly. The
float32 fixture's published Zarr files matched byte for byte. These
measurements cover the snapshot operation. Representative end-to-end
memory and timing measurements remain open.

## Release the host uncertainty mask after snapshot capture (2026-11-29 UTC)

This pass starts from main `d0d9b22d` and follows up on
[uncertainty mask lifetime](#release-the-uncertainty-mask-tensor-before-zarr-staging-2026-11-26-utc).
The regional caller and staging context both kept references to the
original host mask while the writer used its independent boolean
snapshot. The caller now hands the array to the context before entering
it, and staging releases the original immediately after capture.

A synthetic 4096-by-4096 boolean mask retained 16 MiB of original host
array storage at Zarr creation before the change and zero afterward.
All staged Zarr files matched byte for byte. The CLI fixture checks
release before destination validation and publication. Capture still
needs both arrays for its duration. Representative whole-process and
GPU peak measurements remain open.

## Reuse float32 probability quantization scratch (2026-11-29 UTC)

This pass starts from main `c11fae89` and follows up on
[bounded export quantization](#bound-probability-to-image-conversion-allocations-2026-11-25-utc).
Each float32 block allocated separate clipping and scaling arrays.
Regional and production exports now reuse one buffer of at most 1 MiB
for both operations. The buffer uses the original float32 precision,
and the uint8 assignment retains the existing truncation behavior.

With a synthetic 4096-by-4096 input already resident, peak traced CPU
allocations fell from 18 MiB to 17 MiB, including the 16 MiB image.
The pixels matched exactly for contiguous and strided inputs, including
values around quantization thresholds. The regression verifies buffer
reuse and a short final block. Representative whole-process and GPU
peak measurements remain open.

## Release aligned probabilities between mirror passes (2026-11-29 UTC)

This pass starts from main `a37523f0` and follows up on
[per-mirror logit lifetime](#release-logits-between-regional-mirror-passes-2026-11-29-utc).
The regional TTA loop held each aligned probability pair after adding
it to the running sums. It now releases those references before the
next forward. The summation order and averaging are preserved.

On a synthetic 16-by-256-by-256 float32 CPU tile, 512 KiB of previous-view
probability storage was still live at the third and fourth forwards.
That storage fell to zero, and both averaged planes matched exactly.
The regression checks that the logits and aligned probabilities have
been released. Representative whole-process and GPU peaks remain open.

## Skip probability division for single-view regional inference (2026-11-30 UTC)

This pass starts from main `abe0b5ea` and follows up on
[mirror-pass probability storage](#release-aligned-probabilities-between-mirror-passes-2026-11-29-utc).
With augmentation disabled, the shared regional predictor copied both
validated probability planes by dividing by one. The command now returns
views of those planes directly. Augmented inference starts with the same
unmirrored view and adds the same three mirrors in their original order.

A synthetic 16-by-256-by-256 float32 CPU tile avoided 512 KiB of output
allocation from division. Both probability planes and the test gradients
matched exactly with augmentation enabled and disabled. A regression checks
the single forward and reused probability storage. Representative
whole-process and GPU peaks remain open.

## Skip fiber probability work for ink-only regional exports (2026-11-30 UTC)

This pass starts from main `f125fced` and follows up on
[fiber accumulator allocation](#skip-unused-regional-fiber-accumulators-2026-11-25-utc).
Ink-only runs skipped the regional fiber accumulator but still reduced
and averaged fiber probabilities on every tile. Both regional commands
now request fiber probabilities only when the run will publish them.
The model forward and validation still check both logits.

For a synthetic 16-by-256-by-256 float32 CPU tile, cumulative allocations
for the measured operators fell by 512 KiB with a single view and
3.75 MiB with four views. All requested probabilities matched exactly.
The CLI fixtures cover single-model, ensemble and mixed-ensemble
ink-only runs. Representative GPU and whole-process peaks remain open.

## Reuse regional mirror sums during inference (2026-11-30 UTC)

This pass starts from main `0acec2ab` and follows up on
[mirror-pass probability storage](#release-aligned-probabilities-between-mirror-passes-2026-11-29-utc).
With gradients disabled, the first view's probability planes now hold
the running sums and final averages. An addition that needs dtype
promotion still creates its result at the promoted precision. Runs with
gradients enabled retain the existing out-of-place arithmetic.

A synthetic four-view 16-by-256-by-256 float32 CPU tile avoided 2 MiB
of cumulative output-plane allocations from addition and division with
both heads, or 1 MiB for ink alone. Probabilities and the tested gradients
matched exactly. Regressions cover retained sum storage, scratch release
and dtype promotion across views. Representative GPU and whole-process
peak measurements remain open.

## Reuse blend accumulators in complete predictions (2026-11-30 UTC)

This pass starts from main `fdb821a7` and follows up on
[blend normalization allocations](#reduce-blend-normalization-allocations-2026-11-25-utc).
Complete predictions still allocated one output plane per division.
The regional single-model, regional ensemble and production commands
now divide into their own accumulators after validating the weights.
The shared normalizer's default keeps inputs intact, and shards still
retain their weights for export.

On a synthetic 4096-by-4096 float32 CPU plane, division allocations fell
from 64 MiB to zero and every normalized value matched. The CLI fixtures
verify storage reuse, weight lifetime and exact published outputs.
Coverage errors still fail before the accumulator is mutated.
Representative whole-process and GPU peak measurements remain open.

## Reuse blend accumulators in regional shards (2026-11-30 UTC)

This pass starts from main `b8e87eed` and follows up on
[shard denominator storage](#bound-the-shard-normalization-mask-2026-11-29-utc).
The shard commands previously allocated a full denominator plane. Their
owned contiguous float32 accumulators now normalize in place on CPU and
CUDA, using a reusable denominator and mask of at most 5 MiB combined.
Both input planes are validated before any mutation. The original weights
remain intact for coverage and export. Gradient, broadcast and promoted
inputs keep their existing arithmetic.

For a synthetic 4096-by-4096 CPU plane containing positive, negative and
zero weights, cumulative Torch operator allocations fell from about
65 MiB to 5 MiB. Normalized values and weights matched exactly. The
fixtures check both regional commands, scratch reuse, and validation of
the final block before mutation. Representative whole-process and GPU
peak measurements remain open.

## Bound volume benchmark hash allocations (2026-11-30 UTC)

This pass starts from main `ac7259b5` and follows up on the memory budget
in the [local volume benchmark](LOCAL_VOLUME_READS.md#comparable-repeated-read-timings).
Verification previously serialized every read into a new byte string and
also made a full layout copy for Fortran-order arrays. It now hashes
C-contiguous reads directly and uses at most 1 MiB of scratch voxel storage
for other layouts. The report still hashes raw bytes in C index order, with
verification outside the read samples.

On synthetic 64 MiB float32 Zarr reads, the traced peak allocations during
hashing fell from 64 MiB to about 1 KiB for C-order data and from 128 MiB to
about 1 MiB for Fortran-order data. Both digests matched the previous
implementation exactly. Tests exercise both stored layouts and verify raw
big-endian values across blocks. The trace starts after decoding. End-to-end
process memory and representative real-data throughput remain unmeasured.

## Release decoded regions between benchmark reads (2026-11-30 UTC)

This pass starts from main `af6786b1` and follows up on the
[benchmark memory audit](#bound-volume-benchmark-hash-allocations-2026-11-30-utc).
The benchmark retained the previous region until the next read returned.
A regression that observes real Zarr reads found the previous array still
live at the next decode. Each iteration now releases its payload after
verification, outside the measured read interval. The regression covers
both readers during warmup and measured rounds.

For synthetic 64 MiB Zarr regions, traced peak allocations across the
benchmark fell from 128.49 MiB to 64.49 MiB in C order and from 128.46 MiB
to 65.14 MiB in Fortran order. The SHA-256 digests matched exactly. This
trace covers benchmark allocations on the fixture. Process RSS and
representative real-data throughput remain open.

## Reuse production batch probabilities for blending (2026-11-30 UTC)

This pass starts from main `eb5e0d92` and follows up on
[production output validation](#bound-strict-normalization-and-production-output-checks-2026-11-29-utc).
The production command kept the batch logits through blending and
allocated a weighted result for each tile. It now releases the logits
after sigmoid and applies the window to the owned probability batch
in place when the product retains its dtype. A product that promotes
precision still uses the original per-tile operation.

In a synthetic local Zarr run with sixteen 256-by-256 float32 tiles,
weighted multiplication used one operation and zero output allocation,
down from sixteen operations and 4 MiB of cumulative output allocation.
The fixture also observed the 4 MiB logit buffer released before
probability validation. Normalized values and exported pixels matched
exactly. Regressions cover full and remainder batches and the float16
promotion path. Representative GPU and whole-process peaks remain open.

## Bind ensemble checkpoint digests to loaded weights (2026-11-30 UTC)

This pass starts from main `a8f2ba97` and follows up on
[ensemble checkpoint symlinks](#ensemble-checkpoint-symlinks-2026-11-24-utc).
The ensemble recorded resolved paths but lacked hashes of the loaded
checkpoints. One fixture replaced valid weights at the same paths during
decoding and the command silently used the replacements. Another redirected
a resolved member path after preflight and the command still published a
prediction.

The ensemble now captures one member at a time and decodes the snapshot
whose SHA-256 it records. A capture that resolves to a different path
fails before decoding that member. The fixtures cover in-memory and temporary
file backing, ordered digests, and snapshot closure. Existing alias collision
checks still protect publication. Inputs should stay stable across the run.
Large checkpoints need temporary space for one archive, and representative
GPU memory and checkpoint load-time measurements remain open.

## Stream proofreader source fingerprints (2026-11-30 UTC)

This pass starts from main `1af55d13` and follows up on
[proofreader input verification](#proofreader-input-stability-during-verification-2026-11-24-utc).
The receipt builder and checker read entire encoded source files into
memory to hash them. The previous file's bytes also stayed live during
the next read. Both commands now stream the source hashes in 1 MiB blocks
and record the count from the same read. Per-file stability checks and
the before-and-after inventory still apply. Existing receipts use the
same tree fingerprint.

A synthetic uncompressed Zarr tree with two 64 MiB encoded chunks
produced the same SHA-256, file count and byte total. Peak traced Python
allocations during fingerprinting fell from 128.02 MiB to 2.02 MiB.
The regression also covers an empty file and a final short read. Tree
inventory memory still depends on the number of entries. Decoded crop
memory, representative whole-process peaks and GUI behavior remain open.

## Bound proofreader TIFF snapshot memory (2026-11-30 UTC)

This pass starts from main `058c729d` and follows up on
[approved proofreader export verification](#approved-proofreader-export-verification-2026-11-17-utc).
TIFF verification kept the full encoded file in Python memory through decoding.
It now decodes and identifies the same seekable snapshot, which uses temporary
disk space for encoded TIFFs over 8 MiB. The encoded size still bounds strip
offsets and byte counts, and both snapshot types close after decoding.

A synthetic uncompressed 320-by-320-by-320 uint16 TIFF used 125.18 MiB of peak
traced allocations before the change and 63.19 MiB afterward. The encoded
byte count, SHA-256 and decoded voxel bytes matched exactly. The regression
checks each backing type with an original path that changes after capture.
The export inventory still detects ordinary changes during verification.
Decoded crops still occupy memory. Representative process RSS and GUI
behavior remain unmeasured.

## Release decoded proofreader crops after comparison (2026-11-30 UTC)

This pass starts from main `5e27af96` and follows up on
[proofreader TIFF snapshot memory](#bound-proofreader-tiff-snapshot-memory-2026-11-30-utc).
The checker held the image TIFF, label TIFF and source CT arrays during the
same comparison and across patch iterations. It now checks the image against
CT and releases both arrays before reading the label. It releases each label
after checking its range and any edited-Zarr comparison. The report keeps the
same metadata and TIFF digests.

On two synthetic 256-by-256-by-256 crops with uint16 CT and uint8 labels,
peak traced allocations fell from 144.26 MiB to 96.23 MiB for TIFF pair
verification and from 144.18 MiB to 96.16 MiB with edited-Zarr verification.
Both reports matched exactly. Regressions observe crop lifetimes in both modes.
Decoded arrays and comparison temporaries still contribute to the peak.
Representative process RSS and interactive GUI behavior remain unmeasured.

## Bound proofreader crop comparison allocations (2026-11-30 UTC)

This pass starts from main `1c8ff3e5` and follows up on
[decoded crop lifetimes](#release-decoded-proofreader-crops-after-comparison-2026-11-30-utc).
Both image and edited-label equality checks allocated a crop-sized boolean
array. They now compare at most 262,144 voxels at a time with NumPy's exact
equality semantics. The regression observes bounded comparisons on both
paths and detects an edited-label mismatch in the last block. It exercises
a strided, nonnative-endian CT crop and a label TIFF with wider integers
than the edited Zarr.

With two resident 256-by-256-by-256 uint16 arrays, peak traced comparison
allocations fell from 16.01 MiB to 0.25 MiB for two C-order inputs and from
16.02 MiB to 0.75 MiB for mixed C and Fortran layouts. Decoded crop storage
and Zarr read buffers remain part of the full verification workload.
Representative process RSS and interactive GUI behavior remain unmeasured.

## Bound decoded label chunks during recorded proofreader launch (2026-11-30 UTC)

This pass starts from main `fb1e13de` and follows up on
[recorded launch input checks](#recorded-proofreader-launch-input-stability-2026-11-24-utc).
The recorded launch enforced its byte limit on encoded files, then the
range scan for wide or signed labels could decode a larger storage chunk.
A compressed uint16 fixture passed a 4 KiB file limit and reached the GUI
subprocess with a 16 KiB decoded chunk.

The launcher now checks the declared chunk shape and dtype against
`max_file_bytes` before the range scan. The regression refuses the
oversized chunk before voxel decoding, receipt publication, or subprocess launch.
It also accepts the exact 16 KiB limit and verifies the metadata-only
path for uint8 labels. The cap applies to the recorded preflight scan.
Interactive GUI allocation and real-source process RSS remain unmeasured.

## Scan recorded proofreader labels on storage chunk boundaries (2026-11-30 UTC)

This pass starts from main `f8f6138a` and follows up on the
[recorded range scan budget](#bound-decoded-label-chunks-during-recorded-proofreader-launch-2026-11-30-utc).
The scan used at most 64 voxels per axis, so a larger storage chunk could
be decoded repeatedly. Recorded launches now use the checked storage
shape for each read. The scan releases a validated block before reading
the next one. Regressions verify the request boundaries, buffer lifetimes
and acceptance of label 255 and refusal of 256 at a partial edge.

For a synthetic 129-by-131-by-133 uint16 Zarr with eight Zlib-compressed
96-by-96-by-96 chunks, decoder calls fell from 64 to eight. Peak traced
allocations during the range scan rose from 8.19 MiB to 8.73 MiB with the
larger read buffers. The per-file budget caps the decoded storage chunk.
Codec scratch space and the returned block can coexist. Representative
real-source scan time, process RSS and GUI allocation remain unmeasured.

## Compare approved CT crops one storage chunk at a time (2026-11-30 UTC)

This pass starts from main `40c6d411` and follows up on
[proofreader crop comparison allocations](#bound-proofreader-crop-comparison-allocations-2026-11-30-utc).
The checker requested the entire CT crop, allowing Zarr to hold the
encoded chunks for that request and assemble a full decoded crop.
It now requests each intersection of the crop and a CT storage chunk,
compares it with the corresponding TIFF slice and releases the result.
The regression covers a patch that crosses chunk boundaries on every
axis and rejects a difference at its last voxel.

In a synthetic uncompressed uint16 Zarr with 96-by-96-by-96 storage
chunks, checking a 256-by-256-by-256 TIFF pair reduced peak traced
allocations from 109.71 MiB to 35.53 MiB. The verification report matched
exactly. TIFF and edited-label crop storage, real-source scan time and
whole-process RSS remain open.

## Compare edited-label crops one storage chunk at a time (2026-11-30 UTC)

This pass starts from main `191ea1fa` and follows up on
[chunk-by-chunk CT comparison](#compare-approved-ct-crops-one-storage-chunk-at-a-time-2026-11-30-utc).
The edited-label check still read each full crop from Zarr. It now uses
the same chunk-intersection logic as the CT check, with the edited store's
own chunk geometry. The regression verifies that a uint16 label TIFF can
match a uint8 store, that each read buffer is released before the next
read, and that a discrepancy at the last voxel is rejected.

For a synthetic 256-by-256-by-256 TIFF pair and an uncompressed edited-label
Zarr with 96-by-96-by-96 chunks, peak traced allocations fell from 55.09 MiB
to 18.00 MiB and the verification report matched exactly. The verifier still
decodes one complete TIFF at a time. Representative real-source scan time
and whole-process RSS remain unmeasured.

## Map contiguous proofreader TIFF snapshots for verification (2026-11-30 UTC)

This pass starts from main `acdd6113` and follows up on
[edited-label crop verification](#compare-edited-label-crops-one-storage-chunk-at-a-time-2026-11-30-utc).
Large contiguous TIFFs already had a disk-backed snapshot for hashing.
The checker also copied all voxels to a heap array. It now maps that
snapshot read-only when tifffile can use the validated bytes directly.
Packed Boolean and noncontiguous layouts still use the ordinary decoder.
The tests compare the old and new backing behavior, verify big-endian
samples after changing the original path and exercise both fallback layouts.

Reading and hashing the decoded contents of a synthetic 320-by-320-by-320
uint16 TIFF used 2.02 MiB of peak traced allocations, down from 63.20 MiB.
Encoded size, encoded SHA-256 and decoded SHA-256 matched exactly.
The file-backed mapping can still contribute to process RSS and uses the
snapshot's temporary disk space. Real-source runtime, process RSS and
interactive GUI behavior remain unmeasured.

## Stream proofreader source inventory rechecks (2026-11-30 UTC)

This pass starts from main `280c2dda` and follows up on
[streamed source fingerprints](#stream-proofreader-source-fingerprints-2026-11-30-utc).
The checker rebuilt a full inventory to compare it with the first.
It now compares each observed entry with the saved inventory while
walking the source again. The entry, file type and byte limits still
apply to every pass. The fingerprint keeps its existing sorted file order.
The same comparison handles the late CT, source-label and edited-Zarr checks.

A synthetic source tree with 20,000 files had the same count, byte total
and SHA-256. Peak traced allocations fell from 23.97 MiB to 17.18 MiB.
The regression counts live states on both inventory passes. The initial
inventory and the walk's pending paths still scale with the number of
entries. Real-source runtime and process RSS remain unmeasured.

## Read proofreader source files as the directory walk discovers them (2026-11-30 UTC)

This pass starts from main `81c93d6d` and follows up on
[streamed inventory rechecks](#stream-proofreader-source-inventory-rechecks-2026-11-30-utc).
Even a flat directory previously queued all paths before validating any
files. The walk now validates each file during directory iteration. It
queues only subdirectories and checks each one before opening it. The
same budgets apply, including the root and subdirectories in the entry
count. A nested fixture checks the unchanged fingerprint order.

For a flat 20,000-file tree with the original inventory already resident,
incremental traced allocations during recheck fell from 4.130 MiB to
0.002 MiB. The fingerprint, byte total and count matched. The initial
inventory and the pending directory paths still use memory proportional
to their size. Real-source runtime and process RSS remain unmeasured.

## Avoid sorting the edited-label preflight inventory (2026-11-30 UTC)

This pass starts from main `3ced6edc` and follows up on
[proofreader directory traversal](#read-proofreader-source-files-as-the-directory-walk-discovers-them-2026-11-30-utc).
The edited-label check built and sorted a full list of paths even though
it used only the file states. It now records the states directly from
the bounded tree walk. Receipt fingerprints still hash files in their
established sorted order. The edited-label check retains its end-of-run
comparison against the initial states.

With 20,000 uncompressed chunks, peak traced allocations during edited
Zarr preflight fell from 12.911 MiB to 8.625 MiB. Both runs retained
20,002 entries and opened the same shape and dtype. The initial state
dictionary still scales with tree size. Real-source runtime and process
RSS remain unmeasured.

## Stream proofreader TIFF export inventory rechecks (2026-11-30 UTC)

This pass starts from main `c5173113` and applies the
[source inventory comparison](#stream-proofreader-source-inventory-rechecks-2026-11-30-utc)
to TIFF exports. The final export check previously built a second state
dictionary. It now compares each entry against the saved inventory and
still finishes the walk after a state mismatch to check filenames, file
types and resource limits. The late-change regression also checks that
an unlisted TIFF is reported after an earlier file state changed.

With 2,000 synthetic export pairs, peak traced allocations during the
inventory recheck fell from 2.082 MiB to 0.285 MiB with the initial
inventory already resident. Both runs matched all 4,002 entries.
The saved inventory and approved filename sets still grow with approval
count. Real-source runtime and process RSS remain unmeasured.

## Skip redundant proofreader label TIFF range scans (2026-11-30 UTC)

This pass starts from main `ff614f58` and follows up on
[decoded proofreader crop lifetimes](#release-decoded-proofreader-crops-after-comparison-2026-11-30-utc).
Approved label TIFFs were scanned for both extrema even when their dtype
guaranteed values in 0..255. The verifier now reuses the launcher's dtype
check and scans only signed or wider integer labels. TIFF layout and
digest validation still apply, and edited-label mode still compares
each voxel against the edited Zarr.

On a synthetic mapped 256³ uint8 label TIFF, the old check ran two
reductions over 16,777,216 voxels each. The new check ran zero and
produced the same verification report. The regression also covers packed
Boolean TIFFs. Signed and wider integer cases still check their values.
Real-source runtime and whole-process memory remain unmeasured.

## Align regular proofreader label scans with storage chunks (2026-11-30 UTC)

This pass starts from main `d668e467` and follows up on
[recorded launch scan alignment](#scan-recorded-proofreader-labels-on-storage-chunk-boundaries-2026-11-30-utc).
The regular launch used a fixed sub-block grid that could straddle
storage chunks. It now subdivides each storage chunk independently,
preserving the 64-voxel per-axis request limit. The launcher test checks
request boundaries and verifies that value 255 passes and 256 is refused
at the final voxel of a partial chunk. Recorded launches still request
one storage chunk at a time within their decoded-byte limit.

For a synthetic 129-by-131-by-133 uint16 Zarr with eight Zlib-compressed
96³ chunks, decoder calls fell from 64 to 27. Peak traced allocations
during the range scan went from 7.699 MiB to 7.550 MiB. The regular
launcher can still decode one large chunk repeatedly and its request
size limits the returned array. Real-source runtime and process RSS
remain unmeasured.

## Check only the proofreader label bounds each dtype can exceed (2026-12-01 UTC)

This pass starts from main `8e4f508c` and follows up on
[skipping redundant label TIFF scans](#skip-redundant-proofreader-label-tiff-range-scans-2026-11-30-utc).
Valid int8 and wider unsigned label arrays still went through two full
reductions. Launch and TIFF verification now share the same bound checks.
Signed integers check for negative values and integers wider than one
byte check for values above 255.

The regression observes one full-array reduction for valid int8 and
uint16 TIFFs, down from two. Wider signed TIFFs still check both bounds.
The tests cover Boolean and uint8, plus rejection of negative signed and
above-255 wider labels at the last voxel. The launch read geometry and
the edited Zarr comparison retain their existing checks. Real-source
runtime and process RSS remain unmeasured.

## Measure proofreader verification resources (2026-12-01 UTC)

This pass starts from main `28580b46` and follows up on the
[unmeasured process peak](#map-contiguous-proofreader-tiff-snapshots-for-verification-2026-11-30-utc).
The checker returned verification results alone, and this environment lacked
GNU time for a process-level measurement. The checker now accepts
`--profile-resources` and uses the same OS RSS units as regional inference.
The optional diagnostic goes to stderr, so the verification report remains
suitable for JSON consumers on stdout.

A fresh Linux process verified one synthetic 192³ approved crop against CT
and edited labels in 1.625 seconds with 78,573,568 bytes of lifetime peak RSS.
The profiled and plain reports matched byte for byte. The fixture includes
uncompressed sources and a disk-backed CT TIFF snapshot. This is one
synthetic observation. Representative real-source timing, RSS and GUI
measurements remain open.

## Generate proofreader label scan regions on demand (2026-12-01 UTC)

This pass starts from main `a9640251` and follows up on
[regular launch scan alignment](#align-regular-proofreader-label-scans-with-storage-chunks-2026-11-30-utc).
The aligned scanner materialized every axis span before its first read.
It now generates regions in scan order as needed. The regressions verify
that both modes reject an out-of-range first block before enumerating
later spans. Request sizes, chunk alignment and partial-edge coverage use
the existing span calculation.

For a sparse uint16 Zarr with shape 262,144 by 8 by 8, chunks of 1 by 8 by 8
and one stored chunk, peak traced allocations before rejection fell from
23.162 MiB to 0.024 MiB. Valid sparse volumes still require a full range
scan. Dense-source runtime and real-source process RSS remain unmeasured.

## Skip known fill chunks in recorded proofreader label scans (2026-12-01 UTC)

This pass starts from main `3b4ba742` and follows up on
[on-demand label scan regions](#generate-proofreader-label-scan-regions-on-demand-2026-12-01-utc).
A recorded scan can now use the fingerprinted Zarr v2 inventory when it
has fewer entries than the logical grid has chunks and the declared fill
value is in 0..255. It reads canonical stored chunks within the array
bounds. The final inventory check detects additions before publication.
Undefined or out-of-range fill values use the full scan, as do regular
launches. Decoded chunk budget checks still precede all scans.

For a synthetic uint16 array with a nonzero fill, 16,384 logical chunks
and two stored chunks, receipt creation went from 16,384 label reads
to two. The label fingerprint matched exactly. One local invocation of
each version took 1.148 seconds and 0.003 seconds respectively. These are
synthetic observations. Real-source timing, process RSS and GUI behavior
remain unmeasured.

## Reject known out-of-range proofreader fill before voxel reads (2026-12-01 UTC)

This pass starts from main `96e61b28` and follows up on
[recorded sparse label scans](#skip-known-fill-chunks-in-recorded-proofreader-label-scans-2026-12-01-utc).
When a captured Zarr v2 inventory has fewer entries than logical chunks,
at least one chunk is absent. A defined fill outside 0..255 now rejects
that recorded launch before voxel decoding and names the invalid fill.
The scan still checks stored voxels when the inventory count cannot
prove a chunk is missing. A dense array with an unused invalid fill can
therefore pass when its stored labels are valid.

A synthetic array with 1,024 valid stored chunks before its first missing
chunk went from 1,025 voxel reads before rejection to zero. Receipt
creation still hashes source files before validating their voxel array.
Tests cover both out-of-range bounds and dense acceptance. Undefined
fills retain the full scan. Real-source timing and process RSS remain
unmeasured.

## Verify coverage for recorded labels with undefined fill (2026-12-01 UTC)

This pass starts from main `0956565e` and follows up on
[sparse fill preflight](#reject-known-out-of-range-proofreader-fill-before-voxel-reads-2026-12-01-utc).
Zarr leaves the destination buffer untouched for a missing chunk when
`fill_value` is undefined. A fixture showed the same missing voxel
returning 17 or 197 depending on the destination buffer. The recorded
launcher previously published a receipt and launched its child for an
incomplete uint8 array with undefined fill.

Recorded label preflight now requires complete canonical chunk files
when fill is undefined, including for Boolean and uint8. The regression
covers dot and slash keys and a near-dense tree with a directory and
noncanonical key at the missing chunk index. Fully stored arrays with
undefined fill still pass when their labels are otherwise valid.
Regular launch input checks and representative real-source timing
remain separate from this change.

## Verify coverage for regular labels with undefined fill (2026-12-01 UTC)

This pass starts from main `a180591b` and follows up on
[recorded launch coverage](#verify-coverage-for-recorded-labels-with-undefined-fill-2026-12-01-utc).
The regular launcher invoked the child for incomplete Boolean and uint8
labels with undefined fill. Signed labels reached voxel decoding before
the missing chunk could be diagnosed.

Regular preflight now checks for canonical chunk files and reports the first
missing key before reading voxels or launching the child. The regression
covers both separators, complete arrays, and a partial edge chunk replaced
by a directory. Representative real-source timing remains open.

## Read regular proofreader label chunks within the voxel budget (2026-12-01 UTC)

This pass starts from main `3fa05461` and follows up on
[regular scan alignment](#align-regular-proofreader-label-scans-with-storage-chunks-2026-11-30-utc).
The regular scan subdivided any storage chunk with an axis longer than 64
voxels, even when the whole chunk fit within the 64³-voxel read budget.
It now reads chunks that fit in one request. Larger chunks still use the
existing subdivisions and recorded scans still use their decoded-byte limit.

A synthetic uint16 array with shape 129 by 95 by 131 and Zlib-compressed
80-by-48-by-64 storage chunks required 12 decodes, down from 18. The
regression checks reads below, at and above the voxel limit and verifies
the last voxel of a partial chunk. Larger chunks can still decode more
than once. Real-source timing and process RSS remain unmeasured.

## Check canonical coverage for recorded labels with invalid fill (2026-12-01 UTC)

This pass starts from main `c18f230d` and follows up on
[out-of-range fill preflight](#reject-known-out-of-range-proofreader-fill-before-voxel-reads-2026-12-01-utc).
Counting every inventory entry could miss incomplete coverage when metadata,
directories or unused keys made the count reach the number of logical chunks.
The launcher now uses the same canonical coverage check for out-of-range
and undefined fills. Fully stored arrays with unused invalid fill still
undergo the voxel range scan.

For two synthetic eight-chunk grids with the final chunk missing, preflight
went from eight voxel reads to zero. The regression covers negative and
above-255 fills, dot and slash keys, a directory in place of the last chunk,
and unused keys. Source fingerprinting still precedes voxel validation.
Representative real-source timing and process RSS remain unmeasured.

## Stream recorded stored label chunks with valid fill (2026-12-01 UTC)

This pass starts from main `903af293` and follows up on
[recorded sparse label scans](#skip-known-fill-chunks-in-recorded-proofreader-label-scans-2026-12-01-utc).
The stored-chunk scan previously fell back to the full grid when metadata,
directories or unused keys brought the inventory count up to the number
of logical chunks. With a valid declared fill, the scanner now visits the
canonical stored chunks in inventory order and skips every missing chunk.
The receipt still hashes files in sorted order and rechecks the inventory.

Two synthetic three-chunk grids with one missing chunk went from three
label reads to two. The regression covers both separators, a noncanonical
key and a partial edge chunk. Range failures still stop the scan on the
first invalid stored block it visits. Real-source timing and process RSS
remain unmeasured.

## Reject missing regular label chunks with invalid fill (2026-12-01 UTC)

This pass starts from main `ca127402` and follows up on
[recorded invalid fill coverage](#check-canonical-coverage-for-recorded-labels-with-invalid-fill-2026-12-01-utc).
Regular launches previously waited for the voxel range scan to encounter
an out-of-range fill. They now check the expected chunk files before
decoding, using the same coverage walk as for undefined fill.

For each synthetic 12-chunk grid with the last chunk missing, rejection
went from 12 voxel reads to zero and now identifies the missing key and
fill value. Tests cover signed and unsigned labels, dot and slash keys,
and fully stored arrays with unused out-of-range fill. Timing and peak
process memory on real inputs remain unmeasured.

## Skip regular label reads for missing chunks with valid fill (2026-12-01 UTC)

This pass starts from main `f6900901` and follows up on
[recorded stored-chunk scans](#stream-recorded-stored-label-chunks-with-valid-fill-2026-12-01-utc).
The regular launch checked values for every logical chunk, even when a
missing chunk had a declared fill already in range. It now checks expected
files as it goes and reads only stored chunks. The check runs once per
logical chunk, including when a large stored chunk needs several reads.

Four synthetic sparse cases went from 129 voxel reads to two. They cover
zero and nonzero fill, dot and slash keys, and rejection of an invalid
value in the final partial chunk. The per-read voxel budget still applies.
Regular scans still visit every expected key. Real-source timing and peak
process memory remain unmeasured.

## Walk stored regular label chunks with valid fill (2026-12-01 UTC)

This pass starts from main `c0ad7967` and follows up on
[regular fill reads](#skip-regular-label-reads-for-missing-chunks-with-valid-fill-2026-12-01-utc).
For a valid fill, regular scans now enumerate canonical stored chunks on
demand. Slash keys descend only through in-grid directories up to the
chunk depth. If a directory cannot be listed, the scan falls back to
checking expected paths so directly readable chunks can still be validated.
Undefined and out-of-range fills still require complete chunk coverage.

Four synthetic sparse cases went from 129 expected-path probes to zero.
Passing scans still read the two stored chunks, and failing scans stop
when they reach the invalid chunk in directory order. The tests cover
noncanonical and out-of-grid keys, both separators, case-specific fallback
for denied listings, and stored reads at the partial edge. Real-source
timing and peak process memory remain unmeasured.

## Read partial stored label chunks within the voxel budget (2026-12-01 UTC)

This pass starts from main `843665ca` and follows up on the
[regular chunk read budget](#read-regular-proofreader-label-chunks-within-the-voxel-budget-2026-12-01-utc).
When a regular scan walks stored chunks with valid fill, it now checks
the in-bounds extent of an oversized partial chunk against the voxel
budget before subdividing it.

For a synthetic Zlib-compressed uint16 chunk declared as 64 by 128 by 128,
a 16-by-128-by-128 edge went from four decodes to one. An edge one plane
larger still took four decodes. Both cases accept 255 and reject 256 at
the last voxel. The budget applies to returned voxels, and a codec can
still decode the full storage chunk to serve the read. Real-source
timing and peak process memory remain unmeasured.

## Reduce regular label decodes with bounded slabs (2026-12-01 UTC)

This pass starts from main `4e052780` and follows up on
[partial label reads](#read-partial-stored-label-chunks-within-the-voxel-budget-2026-12-01-utc).
For a stored chunk that exceeds the read budget, the regular valid-fill
scan compares the existing block grid with a split along the longest
in-bounds axis. It uses that split only when it needs fewer requests.
Every request stays within the chunk and within 64³ returned voxels.

The synthetic 17-by-128-by-128 edge now takes two Zlib decodes, down from
four. The 16-plane edge retains one decode. Both paths accept 255 and
reject 256 at the final voxel. Read requests are bounded, and each may
still decode the full storage chunk. Real-source timing and peak process
memory remain unmeasured.

## Share bounded regular label reads across fill values (2026-12-01 UTC)

This pass starts from main `06a9f79e` and follows up on
[bounded slabs](#reduce-regular-label-decodes-with-bounded-slabs-2026-12-01-utc).
Complete regular arrays with undefined or out-of-range fill still used
the older 64-voxel-per-axis grid. After checking complete coverage,
preflight now uses the same clipped extent and slab planning as for
in-range fills.

For fully stored synthetic Zlib chunks with either exceptional fill, the
16-plane edge went from four decodes to one and the 17-plane edge went
from four to two. The tests accept 255 and reject 256 at the last voxel
across all three fill policies. Recorded launches still use their
decoded-byte budget. Real-source timing and peak process memory remain
unmeasured.

## Compare slab axes by proofreader read count (2026-12-01 UTC)

This pass starts from main `b2f26f26` and follows up on
[bounded slabs](#reduce-regular-label-decodes-with-bounded-slabs-2026-12-01-utc).
Splitting the longest axis minimizes the cross-section but can require
more reads once slab widths are rounded down to whole voxels. The
planner now compares each feasible axis with the existing block grid
and retains the earlier choice on ties.

A synthetic 75-by-76-by-91 uint16 Zarr chunk previously decoded three
times with slabs up to 45 voxels along X. It now decodes twice with
two 38-voxel slabs along Y, each within the 64³-voxel cap. The regression
checks all three fill policies and rejects an invalid final voxel.
This comparison is limited to uniform blocks and one-axis splits.
Representative startup time and peak process memory remain unmeasured.

## Measure proofreader launcher preflight resources (2026-12-01 UTC)

This pass starts from main `b3373dd2` and follows up on
[verification resource measurement](#measure-proofreader-verification-resources-2026-12-01-utc).
The launcher previously had no timing or peak RSS diagnostic for input
checks and receipt preparation. It now accepts `--profile-resources`
and uses the checker's JSON fields on stderr before the GUI starts.

Two fresh Linux launcher processes used the same synthetic 65-by-96-by-96
CT and uint16 label Zarrs, with Zlib compression and 64-by-96-by-96 chunks.
With the GUI child stubbed, the regular run reported 0.175 seconds and
44,044,288 bytes of lifetime peak RSS. The recorded run reported 0.195
seconds and 44,994,560 bytes. These are individual synthetic observations.
Real-scroll timing, peak process memory, and interactive behavior remain open.

## Run proofreader preflight without a GUI child (2026-12-01 UTC)

This pass starts from main `9b0614f3` and follows up on
[launcher preflight measurement](#measure-proofreader-launcher-preflight-resources-2026-12-01-utc).
The original measurement required a Python harness to stub the GUI
subprocess. The launcher now exposes `--preflight-only` for both regular
and recorded setup. Both recorded paths use the same receipt preparation,
including source hashes, label checks and final inventory rechecks.
Preflight-only exits before GUI launch or receipt publication.

Two direct CLI runs used synthetic 65-by-96-by-96 Zlib-compressed arrays
with uint8 CT and uint16 labels. Regular preflight reported 0.211 seconds
and 43,397,120 bytes of process lifetime peak RSS. Recorded preflight
reported 0.361 seconds and 44,240,896 bytes. Both kept their output paths
absent. These individual measurements exclude GUI and receipt publication.
Representative real-scroll and interactive measurements remain open.

## Require complete proofreader CT coverage when fill is undefined (2026-12-01 UTC)

This pass starts from main `62339ef6` and follows up on
[undefined label fill coverage](#verify-coverage-for-recorded-labels-with-undefined-fill-2026-12-01-utc).
The same Zarr behavior affects the CT source. Reading one missing CT voxel
into buffers initialized to 17 and 197 left those values untouched. Both
launcher modes previously accepted that incomplete source. The recorded
mode also published a receipt.

Both modes now check canonical CT chunk coverage when fill is undefined.
Recorded setup uses the captured inventory and regular setup checks the
expected files. Four synthetic incomplete inputs now fail before receipt
publication or GUI launch, across dot and slash keys. Complete inputs
with undefined fill and sparse inputs with defined fill still pass.
Real-scroll startup and interactive behavior remain unmeasured.

## Require defined CT values for approved export comparisons (2026-12-01 UTC)

This pass starts from main `7abdcf86` and follows up on
[CT coverage at launch](#require-complete-proofreader-ct-coverage-when-fill-is-undefined-2026-12-01-utc).
An older matching receipt could include a CT store with undefined fill and
missing chunks. When the missing chunk intersected an approved crop, both
export checks could accept the TIFF if the decoder's initial output buffer
already matched its voxels.

The verifier now checks the canonical CT key before reading a crop
intersection when fill is undefined. Both export checks reject the
synthetic seeded-buffer case and name the missing key. A chunk missing
outside the approved crop still permits comparison, and a receipt-only
check still reports matching bytes. Representative real-scroll and GUI
behavior remain unmeasured.

## Honor an explicit decoded label chunk limit in regular proofreader preflight (2026-12-01 UTC)

This pass starts from main `b34e4c67` and follows up on
[the recorded label scan budget](#bound-decoded-label-chunks-during-recorded-proofreader-launch-2026-11-30-utc).
Regular preflight previously accepted `--max-file-bytes 4096` and decoded
the same 2 MiB uint16 storage chunk twice, because both bounded slab reads
needed that chunk. It now rejects that input before the first decode.
The exact 2 MiB limit still permits the bounded reads. Regular preflight
without the flag retains its voxel limit, and uint8 labels still satisfy
the range check by dtype. Encoded file and inventory budgets apply during
recorded setup. Real-scroll startup and GUI memory remain unmeasured.

## Check each declared strip in proofreader TIFF exports (2026-12-01 UTC)

This pass starts from main `9508b361` and follows up on
[approved TIFF verification](#approved-proofreader-export-verification-2026-11-17-utc).
The page-wide sum allowed incorrect strip lengths that canceled out. A
contiguous uint16 fixture decoded to identical voxels despite that metadata.
Tifffile also trimmed extra offset and byte-count entries, so the verifier
accepted fixtures with those extra entries for both uint16 and packed Boolean.

The verifier now checks the declared strip tables against page geometry
before reading samples. It rejects both malformed layouts and accepts valid
nine-voxel cubes with a short final strip and packed Boolean row padding.
Representative verification timing and process RSS remain unmeasured.

## Check approved CT coverage before decoding proofreader crops (2026-12-01 UTC)

This pass starts from main `e5923400` and follows up on
[defined CT values in approved exports](#require-defined-ct-values-for-approved-export-comparisons-2026-12-01-utc).
Both export checks previously decoded the image TIFF and read one CT chunk
before they reached the missing final chunk in an older receipt's crop.
The checker now verifies coverage for all approved crops with undefined CT
fill up front, using the captured inventory for the recorded array. Both
checks refuse the incomplete crop without TIFF or CT decoding and still
name the missing key. They recheck each chunk before its read. A missing
chunk outside the approved crops still permits verification.
Representative real-scroll verification time and peak RSS remain unmeasured.

## Reject undefined missing CT chunks in strict reads (2026-12-02 UTC)

This pass starts from main `04e4d216` and follows up on the
[Frag1 read-failure exercise](#validation-image-identity-and-frag1-read-failures-2026-11-22-utc)
and [defined values in proofreader crops](#require-defined-ct-values-for-approved-export-comparisons-2026-12-01-utc).
With `fill_value: null`, Zarr can leave output voxels untouched when a chunk
is absent. Strict CT reads accepted the resulting, correctly shaped patch.
In the synthetic regression, a missing edge voxel retained the seeded value
197 for both dot and slash chunk keys.

The strict local Zarr v2 reader now requires every requested chunk at fetch
time when fill is undefined. It names the missing key and counts the failed
backend call. Reads outside the missing chunk still pass. A declared fill
continues to support sparse arrays, and permissive mode remains the training
default. Whole-fragment integrity and representative failure-rate measurements
remain open.

## Refuse missing proofreader label chunks at fetch time (2026-12-02 UTC)

This pass starts from main `008b794e` and follows up on
[regular label coverage](#verify-coverage-for-regular-labels-with-undefined-fill-2026-12-01-utc)
and [strict CT reads](#reject-undefined-missing-ct-chunks-in-strict-reads-2026-12-02-utc).
A uint16 label chunk with undefined fill disappeared after coverage was checked
but before Zarr fetched its bytes. The regular launcher accepted the seeded
buffer and started the child. The recorded launcher flagged the change at its
final inventory check after the label scan had already consumed the buffer.

Both launchers now open their label reader with the existing strict chunk
fetch option. In the dot and slash fixtures, setup stops at the missing key
without starting Villa or writing a receipt. The coverage checks still catch
chunks missing at the outset. Validation reads remain separate from the GUI's
own reads, and representative real-scroll startup remains unmeasured.

## Refuse missing proofreader CT chunks at fetch time (2026-12-02 UTC)

This pass starts from main `dea66192` and follows up on
[approved CT coverage](#check-approved-ct-coverage-before-decoding-proofreader-crops-2026-12-01-utc)
and [strict CT reads](#reject-undefined-missing-ct-chunks-in-strict-reads-2026-12-02-utc).
An undefined-fill CT chunk disappeared after the presence check and before
Zarr fetched it. Both export checks compared the seeded buffer with the TIFF
and only rejected the source change at the final inventory check.

Both export checks now enable the existing strict chunk fetch on the CT
reader. The dot and slash fixtures name the missing key before decoding the
label TIFF. The verifier still checks approved-crop coverage up front and
rechecks the source inventory after successful comparisons. Representative
real-scroll verification time and peak RSS remain unmeasured.

## Reject a proofreader image dtype mismatch before decoding (2026-12-02 UTC)

This pass starts from main `e111ada4` and follows up on
[approved TIFF verification](#approved-proofreader-export-verification-2026-11-17-utc).
A uint8 TIFF with the same values as the uint16 CT crop was rejected only
after one TIFF decode and one CT chunk read in each export mode.

The verifier now compares the dtype in the captured TIFF metadata with the
CT dtype before decoding. Both export modes reject the mismatched file with
zero TIFF decodes and zero CT voxel reads. Equivalent byte orders still pass,
and the verifier retains its dtype check on returned CT values.

A 64³ crop at local ZYX `(17, 33, 49)` from the cached Scroll 1 cube
`s1_00497_01497_03997_256` produced identical reports on main and the branch
in both modes with synthetic labels. The CT tree SHA-256 was
`bdf20e238a55b6c2e72fe1af2bfe648aaf753a5bb983a805a9477633239e6679`.
Widening just the TIFF from uint8 to uint16 reduced the rejection path
from one TIFF decode and one CT read to zero of each. These counts cover
voxel decoding. Representative verification time and peak process memory
remain open.

## Check level-0 label coverage in receipts configured with an OME group (2026-12-02 UTC)

This pass starts from main `4fd79473` and follows up on
[recorded label coverage](#verify-coverage-for-recorded-labels-with-undefined-fill-2026-12-01-utc).
The CLI selects level 0 before creating a receipt. The receipt API also
accepts the enclosing OME group, whose captured keys include the `0/`
prefix. That API path skipped the coverage check. It wrote a receipt for an
incomplete uint8 array with undefined fill and read eight regions before
rejecting an incomplete uint16 array with fill 256.

When the captured inventory cannot supply array-relative keys, receipt
creation now checks the selected array's canonical files before inspecting
voxel values. Both dot- and slash-keyed fixtures name the missing level-0
chunk without a voxel read or receipt publication. Complete stores pass and
retain the group fingerprint. Representative startup time remains unmeasured.

## Scan stored level-0 label chunks for grouped receipts with valid fill (2026-12-02 UTC)

This pass starts from main `7cf0ca0f` and follows up on
[stored-chunk scans](#stream-recorded-stored-label-chunks-with-valid-fill-2026-12-01-utc)
and [grouped receipts](#check-level-0-label-coverage-in-receipts-configured-with-an-ome-group-2026-12-02-utc).
The receipt builder fell back to scanning every logical label chunk when
the captured inventory was rooted at an OME group. A synthetic 65-chunk
grid with two stored level-0 chunks and fill 7 made 65 voxel requests.

The scanner now streams canonical stored keys under the selected array's
prefix for a fill in range, using the captured group inventory. The dot
and slash fixtures make two reads when labels are valid and still reject
256 in the final partial chunk. Unrelated levels and noncanonical keys
remain part of the group fingerprint. Invalid or undefined fill still
requires complete coverage. Representative startup time remains unmeasured.

## Retain relative paths for proofreader source fingerprints (2026-12-02 UTC)

This pass starts from main `d193333f` and follows up on
[streamed inventory rechecks](#stream-proofreader-source-inventory-rechecks-2026-11-30-utc).
The sorted file list retained the common absolute root in every path while
the inventory already tracked relative names. The list now retains relative
paths, and the reader resolves each against the source root as it hashes it.
Sorting still uses path components, which preserves the order of existing
receipt fingerprints for mixed dot keys and nested directories.

A synthetic source tree with 100 slash-key directories, 20,000 small
chunks and one metadata file used 11.671 MiB of peak traced Python
allocations on main and 9.835 MiB on the branch. Both runs reported
20,001 files, 640,017 encoded bytes and the same tree SHA-256. The cached
Scroll 1 CT tree from the [dtype check](#reject-a-proofreader-image-dtype-mismatch-before-decoding-2026-12-02-utc)
also matched its recorded hash across 130 files. The inventory still scales
with the number of entries. Representative runtime and peak process RSS
remain unmeasured.

## Reuse the inventory for grouped proofreader label coverage (2026-12-02 UTC)

This pass starts from main `fd097637` and follows up on
[level-0 label coverage](#check-level-0-label-coverage-in-receipts-configured-with-an-ome-group-2026-12-02-utc).
When fill is undefined or outside the label range, grouped receipts now
check the selected level's canonical keys against the captured file states.
The coverage check still names the first missing key. A directory at the
key or a file with the same key in another level cannot satisfy coverage.
Regular setup uses filesystem probes when no inventory is available.
Receipt creation still rechecks the source inventory before publication.

On synthetic dot- and slash-keyed arrays with 2,048 chunks, grouped setup
went from 2,048 coverage file probes to zero for each separator. The
complete inputs produced byte-identical receipts. Replacing the last chunk
with a directory produced identical errors. These counts measure the
coverage step. End-to-end timing, peak RSS and real-scroll behavior remain
unmeasured.

## Reuse the inventory for grouped proofreader CT coverage (2026-12-02 UTC)

This pass starts from main `95368625` and follows up on
[CT coverage with undefined fill](#require-complete-proofreader-ct-coverage-when-fill-is-undefined-2026-12-01-utc).
Receipt preparation now derives the selected CT array's inventory prefix
the same way it does for labels. A grouped CT with undefined fill uses
captured file states for coverage and still names the first missing key.
The selected level must contain a regular file at that key. Receipt
preparation still rechecks the complete captured sources before publication.

On synthetic grouped CT arrays with 2,048 chunks, coverage went from
2,048 filesystem probes to zero with either key separator. Complete arrays
produced byte-identical receipts. Both versions named the same missing
final chunk in incomplete arrays. Grouped CT export verification still
uses filesystem probes. Real-scroll startup time and peak process memory
remain unmeasured.

## Reuse the grouped CT inventory in approved export verification (2026-12-02 UTC)

This pass starts from main `a0a5e6a0` and follows up on
[grouped CT coverage during receipt preparation](#reuse-the-inventory-for-grouped-proofreader-ct-coverage-2026-12-02-utc).
Both export modes now check coverage for an undefined-fill CT crop against
the captured inventory of the selected level. A missing chunk in the crop
still stops verification before TIFF or CT decoding. The live checks
immediately before and during chunk reads still catch files that disappear
after inventory capture.

For one synthetic approved crop spanning two CT chunks, both export
modes produced identical reports, with preflight filesystem probes
falling from two to zero and both live checks retained. The fixtures cover
dot and slash keys, a missing chunk outside the crop, and a matching key
in another level. Representative verification time and peak process memory
remain unmeasured.

## Defer path construction for queued proofreader directories (2026-12-02 UTC)

This pass starts from main `7c05d57b` and follows up on the
[streamed directory walk](#read-proofreader-source-files-as-the-directory-walk-discovers-them-2026-11-30-utc).
The walk now queues directory path strings from `scandir` and constructs a
`Path` when it visits each directory. It checks the directory type before opening
it and still validates files while iterating each directory.

On a synthetic tree with 12,000 sibling directories and one four-byte
file in each, incremental traced Python allocations during the inventory
recheck fell from 2.121 MiB to 0.919 MiB with the initial inventory resident.
Both revisions returned the same file count, byte count and tree hash.
The cached 130-file Scroll 1 CT tree also matched its recorded hash.
The walk still retains one string per queued directory. Representative
runtime and peak process RSS remain unmeasured.

## Reject a proofreader image dtype mismatch before strip validation (2026-12-02 UTC)

This pass starts from main `a7d979e4` and follows up on
[early image dtype validation](#reject-a-proofreader-image-dtype-mismatch-before-decoding-2026-12-02-utc).
Both export modes previously checked every page's strip table before
reporting an image series dtype that could never match the CT. The reader
now compares the dtype after the series shape and size checks, before the
per-page validation and voxel decoding.

On the cached Scroll 1 CT crop at ZYX `(17, 33, 49)`, a 64³ uint16 TIFF
containing the original uint8 voxel values went from 64 page strip checks
to zero and produced the same dtype error. The matching uint8 TIFF passed
all 64 checks and returned identical voxels and encoded identity. The
counts cover the explicit strip checks after the snapshot and series
metadata reads. Representative verification time and peak RSS remain
unmeasured.

## Map large decoded proofreader TIFFs that need the fallback decoder (2026-12-02 UTC)

This pass starts from main `696c41a0` and follows up on
[contiguous TIFF snapshot mapping](#map-contiguous-proofreader-tiff-snapshots-for-verification-2026-11-30-utc).
Large packed Boolean and noncontiguous TIFFs used a full heap array for
decoded values. The verifier now decodes more than 8 MiB of samples into
a temporary mapping when the system can reserve the required disk space.
It keeps the existing decoder for smaller arrays and when reservation
is unavailable. Encoded and decoded temporary storage can coexist.

In synthetic captures, traced Python allocations fell from 18.770 MiB
to 3.048 MiB for a packed Boolean 256³ TIFF and from 22.062 MiB to
2.013 MiB for a noncontiguous big-endian uint16 224³ TIFF. Both fixtures
returned identical voxels and encoded file identities. The tests also
simulate a failed reservation and check the heap decode. These counts
omit mapped pages. Representative runtime, peak process RSS and
behavior on native Windows remain unmeasured.

## Reuse the bounded file capture buffer (2026-12-02 UTC)

This pass starts from main `24ce1b40` and follows up on
[streamed proofreader source fingerprints](#stream-proofreader-source-fingerprints-2026-11-30-utc).
The shared capture helper now reads into one buffer of up to 1 MiB.
Hashing and snapshot writes consume each view before the next read, and
the snapshot yields only after releasing the buffer. The original captured
size plus one byte still bounds the read for file-growth detection.

On a synthetic 64 MiB file with a 17-byte tail, peak traced Python
allocations fell from 2.010 MiB to 1.009 MiB for hashing and from 2.015 MiB
to 1.014 MiB for a disk-backed snapshot. Both revisions reported the same
byte count and SHA-256, and hashing the captured snapshot returned the
same digest. The regression checks short reads against a fixed byte limit.
These figures cover capture only. Representative throughput and whole-process
memory remain unmeasured.

## Validate both volume benchmark opens before timing reads (2026-12-02 UTC)

This pass starts from main `4a87d652` and follows up on the
[paired local volume benchmark](LOCAL_VOLUME_READS.md#comparable-repeated-read-timings).
Changing a sparse array's shape, chunk sizes or chunk-key separator between
reader opens produced matching fill voxels. The benchmark published a report
describing the first reader's metadata even though the second read from a
different layout. A dtype change was caught after one voxel read.

The two opens now compare the reported shape, chunk geometry, dtype and key
separator before any warmup or timed reads. All four fixture changes fail
with a diagnostic and no report. A cached Scroll 1 64³ crop at local ZYX
`(17, 33, 49)` retained the source geometry and payload SHA-256
`4933e796b5a9a3b75ad779b4e1910844b6ce7fbcfd7ead1a98308a2f9fea399a`,
with four timed reads per path. The benchmark still depends on stable
source files throughout the run. Representative throughput and process
memory remain unmeasured.

## Compare decoding settings for both volume benchmark opens (2026-12-02 UTC)

This pass starts from main `21afb71c` and follows up on
[geometry checks at benchmark open](#validate-both-volume-benchmark-opens-before-timing-reads-2026-12-02-utc).
Changes to memory order, compressor, filters or fill value between opens
still allowed a report when the selected voxels matched. The benchmark now
compares these settings alongside the geometry before the first read.
It compares fill scalars in the source dtype, including matching NaNs.

The four changed-setting fixtures now fail before any voxel read or
report publication. The stable nonfinite-fill cases pass. The same
64³ crop from the cached Scroll 1 cube retains its digest and geometry
with four timed reads per path. Representative throughput and peak
process memory remain unmeasured.

## Require defined voxels in both volume benchmark readers (2026-12-02 UTC)

This pass starts from main `3e25f4e0` and applies the
[strict local CT read check](#reject-undefined-missing-ct-chunks-in-strict-reads-2026-12-02-utc)
to the paired benchmark. With undefined fill, a missing edge chunk left a
seeded value of 197 untouched in both readers. Their payload hashes matched,
and the benchmark published a report.

Both paths now use the existing strict local Zarr opener. For dot and slash
keys, removal at either reader's fetch reports the selected array and chunk
key and leaves the output absent. Reads outside the missing chunk still
pass. A cached Scroll 1 64³ crop with declared fill retains its payload
SHA-256 and four timing samples per reader. This checks the requested
regions. Whole-source integrity, representative throughput and process
memory remain open.

## Bound decoded storage chunks in the volume benchmark (2026-12-02 UTC)

This pass starts from main `0bae92c1` and follows up on the
[volume benchmark memory budget](#bound-volume-benchmark-hash-allocations-2026-11-30-utc).
The region limit accepted a one-byte request that decoded a 72 MiB storage
chunk. The benchmark now checks the declared full decoded chunk size
against a separate 64 MiB default before opening the direct reader.
The report records the decoded chunk size and effective limit.

In a synthetic one-voxel array backed by a 329,457-byte Zlib chunk,
the default went from four 72 MiB codec decodes to zero. Setting the
chunk limit to exactly 72 MiB preserved the one-byte payload and digest.
A cached Scroll 1 64³ crop passed the defaults with 131,072 bytes per
decoded chunk and the previously recorded payload digest. The limit is
per chunk. Total process memory and representative throughput remain open.

## Measure process resources during the volume benchmark (2026-12-02 UTC)

This pass starts from main `cf04f896` and follows up on the
[decoded chunk budget](#bound-decoded-storage-chunks-in-the-volume-benchmark-2026-12-02-utc).
The benchmark exposed read timings and byte budgets, without an OS memory
observation for the run. It now accepts `--profile-resources`, matching the
proofreader CLI. The diagnostic records elapsed wall time through verification
and process lifetime peak RSS as JSON on stderr. The timing report schema and
sampling boundaries stay the same.

Fresh Linux processes made four timed reads per path of cached Scroll 1
CT crops at local ZYX `(17, 33, 49)`. The 64³ crop returned 262,144 bytes
per read and took 0.074 seconds with 43,147,264 bytes of lifetime peak RSS.
The 192³ crop returned 7,077,888 bytes per read and took 0.432 seconds with
63,098,880 bytes of lifetime peak RSS. Stdout matched the saved report byte
for byte in both runs, and the 64³ crop retained its previous digest. These
are individual process observations that include both readers and startup
memory. Per-reader memory, cold-cache and representative throughput remain
unmeasured.

## Stream proofreader crop intersections as they are checked (2026-12-02 UTC)

This pass starts from main `e8c9a86f` and follows up on
[chunk-wise CT comparisons](#compare-approved-ct-crops-one-storage-chunk-at-a-time-2026-11-30-utc)
and [approved CT coverage checks](#check-approved-ct-coverage-before-decoding-proofreader-crops-2026-12-01-utc).
The comparison built every axis intersection up front, and the coverage check
pooled every axis start. Both now traverse the same ZYX chunk ranges on demand
and stop planning immediately when a check fails.

In a synthetic 256³ crop with 1-by-64-by-64 chunks, a first-block value
mismatch and a missing first key each reduced the number of enumerated axis
starts from 264 to three. The comparison still made one voxel request and
the coverage check named the same missing key. Peak traced Python allocations
fell from 45,651 to 13,490 bytes for the comparison and from 5,430 to
3,802 bytes for coverage. Both export modes returned identical reports
for a cached Scroll 1 CT crop at local ZYX `(17, 33, 49)`, using synthetic
label TIFF and edited Zarr data. Representative runtime, GUI behavior and
process peak RSS remain open.

## Validate edited-label Zarr memory order before crop reads (2026-12-02 UTC)

This pass starts from main `673d45c5` and follows up on
[local Zarr layout validation](#local-zarr-metadata-at-volume-open-2026-11-24-utc).
The edited-label verifier accepted four invalid memory orders when the log
had no approvals. With one approval, it began decoding TIFFs even when
the edited Zarr declared order `A`.

The verifier now shares the local volume reader's `C` or `F` check and
names the incompatible Zarr before decoding a TIFF. The no-approval checker
fixture with order `A` went from exit 0 to exit 1 with a path-specific error
and no success report. The tests cover
invalid string, numeric and null orders, and compare a nonuniform TIFF
to a genuinely Fortran-order Zarr across chunk boundaries. The report
continues to check approved crops. Category correctness and interactive
Villa behavior remain separate review items.

## Check the edited-label chunk budget before inventorying the store (2026-12-02 UTC)

This pass starts from main `f27ac9d3` and follows up on the
[edited-label preflight inventory](#avoid-sorting-the-edited-label-preflight-inventory-2026-11-30-utc).
The verifier now checks bounded array metadata and the decoded chunk size
before walking the tree. Successful preflight still captures the full
inventory and checks that the root and metadata file states agree with
the initial observation. The final inventory recheck still detects later
changes during verification.

A synthetic store with 2,048 compressed 32³ uint8 chunks exceeded the
decoded limit by one byte. The verifier scanned 2,050 entries on main
and zero with the fix. Peak traced Python allocations fell from 792,224
to 8,728 bytes in that rejection path. Raising the limit to exactly
32 KiB gave identical inventory states and sampled voxels. The tests
also check encoded metadata limits before open and a metadata rewrite
before inventory capture. Representative verification time and process
peak RSS remain open.

## Keep proofreader slash-key listing fallback within the denied directory (2026-12-02 UTC)

This pass starts from main `1f4c61f9` and follows up on
[walking stored regular label chunks](#walk-stored-regular-label-chunks-with-valid-fill-2026-12-01-utc).
A denied directory listing restarted the scan over the entire logical
grid, including chunks the scan had already read. The fallback now checks
the canonical paths within the denied directory and descends through its
accessible children.

A Linux fixture with execute-only access to the final chunk's parent
directory had 516 logical chunks and two stored chunks. Expected-key
probes fell from 516 to two and voxel reads fell from three to two.
The launcher tests exercise both an accepted label 255 and a rejected
label 256 in the last stored partial chunk. Representative startup time,
peak process RSS and native Windows behavior remain open.

## Check the launcher's decoded label limit before coverage (2026-12-02 UTC)

This pass starts from main `76b12f26` and follows up on the
[regular launch chunk budget](#honor-an-explicit-decoded-label-chunk-limit-in-regular-proofreader-preflight-2026-12-01-utc).
Both launch modes checked chunk coverage before rejecting label chunks
that were too large for the configured range scan. They now apply that
budget immediately after confirming compatible input geometry and dtype.

With an undefined-fill CT array and a decoded label chunk one byte over
the limit, both validation paths went from examining 2,048 CT chunk
coverage entries to zero. The CLI regression confirms that both modes
still perform coverage checks and accept the exact limit. Recorded setup
still captures and verifies encoded source bytes. Representative startup
time and GUI memory remain open.

## Require a single RowsPerStrip value in proofreader TIFFs (2026-12-03 UTC)

This pass starts from main `80250a0b` and follows up on
[declared TIFF strip validation](#check-each-declared-strip-in-proofreader-tiff-exports-2026-12-01-utc).
Tifffile substituted the image length when a `RowsPerStrip` tag contained
multiple values. The checker now tests the declared tag count before using
the interpreted strip geometry.

Tests with uint16 and packed Boolean data reject the malformed tag on the
first or last page before decoding. A cached Scroll 1 64³ crop at local
ZYX `(17, 33, 49)` passed with the original TIFF metadata. After adding a
second `RowsPerStrip` value to the last page, the previous verifier still
accepted all 262,144 matching voxels. The updated verifier refused the
file. Representative runtime and process peak RSS remain open.

## Name unreadable metadata on the benchmark's second open (2026-12-03 UTC)

This pass starts from main `2fcad1e1` and follows up on
[validating both benchmark opens](#validate-both-volume-benchmark-opens-before-timing-reads-2026-12-02-utc).
If the selected level's metadata became unreadable after the wrapper
opened it, the direct open could raise a traceback or omit the selected
path from its diagnostic. Both readers now use the same metadata error
handling.

With a synthetic OME group, an empty object, a null document and invalid
JSON now return status 1 with the level-0 path, before either reader
requests voxels or publishes a timing report. Stable metadata still
passes the paired read and digest checks. Whole-source integrity and
representative throughput remain open.

## Record the decoding settings used by the volume benchmark (2026-12-03 UTC)

This pass starts from main `9ee130c1` and follows up on
[comparing decoding settings between readers](#compare-decoding-settings-for-both-volume-benchmark-opens-2026-12-02-utc).
Re-encoding a region at the same path could leave its payload hash and
the storage information in the report identical. The report now records
the settings from the matching opened readers before measuring reads.

A synthetic uint16 fixture preserved its values while switching memory
order, compressor level, filters and fill value. With a fixed timer, the
previous reports were identical. The updated reports distinguish both
layouts and retain the same payload digest. Tests cover undefined fill,
signed zero and JSON-safe nonfinite settings. Whole-source integrity and
representative throughput remain open.

## Distinguish signed zeros when comparing benchmark codecs (2026-12-03 UTC)

This pass starts from main `56179b67` and follows up on
[recording the decoding settings](#record-the-decoding-settings-used-by-the-volume-benchmark-2026-12-03-utc).
Codec equality treated a filter offset of positive zero as equal to
negative zero. When that offset changed between the two opens on a sparse
array, the benchmark made four reads and saved a report with only the
second value. Both readers returned the same declared fill.
On a stored float32 negative zero, the codec also decodes to different
bit patterns for the two offsets (`0x00000000` and `0x80000000`).

The comparison and report now use the same opened codec configurations.
Comparing their sorted Zarr encoding preserves the sign of zero. The fixture
now returns status 1 and names the source before reading voxels or publishing
a report. Stable signed zero, NaN and infinity still produce reports.
Whole-source integrity and representative throughput remain open.

## Hash prepared CT voxels once during fragment verification (2026-12-03 UTC)

This pass starts from main `f916214f` and follows up on
[prepared fragment integrity](TRAINING_DATA_IMPORT.md#verify-a-prepared-fragment).
The verifier hashed each encoded CT chunk and discarded that hash before
adding its voxels to the digest checked against the receipt. It now
captures and size-checks each expected chunk before hashing the assembled
voxel planes. Zarr metadata still receives structural checks, and the
receipt and PNGs still receive individual hashes. All captures retain the
file-state checks, including the final check after digest verification.

On one synthetic 32-by-1024-by-1024 fragment with 2,048 stored chunks,
bytes passed to individual SHA-256 calls fell from 67,118,309 to 8,942.
Both revisions hashed the same 67,108,864 bytes of decoded voxels and
returned identical verification reports. This measures work submitted to
SHA-256. Real-fragment throughput and training failure rates remain open.

## Keep the Villa pin checklist runnable after retiring tracked predictions (2026-12-03 UTC)

This pass starts from main `5334e5bd` and follows up on the
[Villa pin checklist review](DESIGN_ARCHITECTURE_REVIEW_2026-10-18_VILLA_PIN_REVIEW.md).
The Volume Cartographer and prize-docs sections still generated a validator
command for a prediction file removed in PR #759. Both commands failed on a
clean checkout because the metadata could not be loaded. The retained
fixture represents an older incomplete artifact, so that case still belongs
in the verifier's rejection tests.

Both sections now generate the same local artifact tests. They exercise
valid synthetic metadata and reject the legacy fixture, with coverage for
paired ink and fiber Zarrs and train/predict mask overlap. Validation of
actual candidates, current prize eligibility, and compatibility with a new
Villa revision remain separate checks.

## Require stored CT chunks before publishing a prepared fragment (2026-12-03 UTC)

This pass starts from main `5fab5bc9` and follows up on
[prepared fragment verification](TRAINING_DATA_IMPORT.md#verify-a-prepared-fragment).
Removing the final partial chunk from an all-zero 131-by-139 CT plane after
the write let the builder publish a fragment and receipt. The normal Zarr
read substituted zero for the missing chunk. The verifier subsequently
reported missing key `0.1.1`.

The builder now reads each expected uncompressed chunk at its declared
length and compares its in-bounds voxels with the decoded source plane.
It shares the verifier's chunk capture checks. On the same fixture, building
reports the missing key and leaves the output and staged directory absent.
Tests cover a short chunk, a changed edge voxel and intact partial edges.
A second fixture with two 257-by-261 planes, including big-endian input,
produced byte-identical artifacts on both revisions and verified all 18
stored chunks. Real-fragment throughput and training failure rates remain open.

## Avoid copying decoded CT planes for the import digest (2026-12-03 UTC)

This pass starts from main `b61531eb` and follows up on
[prepared fragment memory limits](TRAINING_DATA_IMPORT.md#resource-and-publication-limits).
After writing and reading back each decoded CT plane, the builder copied
it to a Python bytes object solely for SHA-256. It now normalizes the
plane to contiguous little-endian uint16 and hashes a view of that buffer.
The receipt still uses the same C-order voxel byte sequence, including
when the input TIFF is big-endian.

On a synthetic 4,096-by-4,096 plane, traced allocations between the end
of readback and the digest update fell from 33,554,465 bytes to 608 bytes.
Each run hashed the same 33,554,432 voxel bytes, and all 1,028 output
files had matching hashes. The updated fragment passed verification.
These figures cover preparing the hash input. Whole-process peak memory
and throughput on real fragments remain unmeasured.

## Bound production blend accumulators before opening CT (2026-12-03 UTC)

This pass starts from main `55d756bb` and follows up on the
[regional accumulator budget](VOLUME_INFERENCE.md#regional-output-planning).
With a sparse local Zarr declaring an 8193-by-8193 plane, production
reported 4,194,304 planned tiles and an execution reached model
construction. Its two float32 blend buffers would require 537,001,992
bytes. The reproduction stopped execution before allocating them.

Production now budgets both full-region buffers at their planned dtype
and enforces a 512 MiB default in planning and execution. The same fixture
reports the required bytes and exits 2 before opening the CT reader or
constructing a model. Raising the limit to the exact required value
preserves the dry-run tile count. Plans and completed metadata record the
budget. The cap covers the two buffers. Representative GPU memory, model
activations and whole-process peaks remain unmeasured.

## Bound production input batches before opening CT (2026-12-03 UTC)

This pass starts from main `c2f5bbe1` and follows up on the
[reusable host batch](#reuse-the-production-host-batch-buffer-2026-11-29-utc).
A 1024-by-1024 sparse CT fixture needed only 8 MiB for blending, but a
request for 64 tiles with 64 layers and 256-pixel patches would allocate
784 MiB for the effective 49-tile input batch. The dry run returned
`PLANNED` and execution reached model construction. The reproduction
stopped before allocating the batch.

Both paths now apply an independent 512 MiB limit before opening the CT
reader. The calculation uses the effective tile capacity and counts the
ridge channel when requested. An explicit override at 822,083,584 bytes
preserves the 49-tile plan. Tests check exact-size buffers for full and
partial batches, plus recorded bytes for ridge inputs. The limit covers
one input buffer. CUDA transfers, model activations and whole-process
peaks still require representative measurements.

## Bound decoded production CT storage chunks (2026-12-03 UTC)

This pass starts from main `9fca7f3d` and follows up on the
[volume benchmark's storage chunk limit](#bound-decoded-storage-chunks-in-the-volume-benchmark-2026-12-02-utc).
A synthetic 128-voxel CT tile fit the blend and input batch budgets but
required one 75,497,472-byte decode from a 329,522-byte Zlib chunk.
The dry run reported `PLANNED` and inference constructed a model and
decoded the entire chunk.

Both modes now check a 64 MiB default against the opened CT array's
declared chunk shape and dtype. The fixture exits 2 with zero decodes
and zero model constructions. An explicit 75,497,472-byte limit
preserves all 64 output pixels and records the full chunk budget.
Tests also cover a level-0 OME group and account for the on-disk uint16
dtype and padded edges. Codec scratch space, total host memory and
representative GPU peaks remain open.

## Bound decoded CT storage chunks in regional inference (2026-12-03 UTC)

This pass starts from main `9fe79a34` and follows up on the
[production CT limit](#bound-decoded-production-ct-storage-chunks-2026-12-03-utc).
An 8-by-8 CPU prediction using a 329,981-byte Zlib chunk decoded 72 MiB
twice in each regional command, once for inference and once for the preview.
The region fit the blend-plane budget.

Both regional commands now reuse production's chunk planning and enforce
a 64 MiB default before voxel reads or blend allocation. The fixture
performs zero decodes and publishes no artifacts. An override at
75,497,472 bytes preserves 64 ink and 64 fiber probabilities in each command
and records the chunk budget. Tests cover explicit and automatic depth
selection, padded uint16 chunks and retention of prior output files.
The ensemble still loads members before opening CT. Representative GPU
peaks, whole-process memory and codec scratch requirements remain open.

## Check ensemble CT metadata before building members (2026-12-03 UTC)

This pass starts from main `46735a38` and follows up on the
[regional decoded chunk limit](#bound-decoded-ct-storage-chunks-in-regional-inference-2026-12-03-utc).
A two-member fixture constructed and transferred both models before
refusing an oversized CT chunk or a region beyond the source bounds.

The ensemble now opens the CT reader after planning with its first
checkpoint. An oversized chunk or first-member bounds error stops before
the CUDA probe or either model construction. If a later member needs more
slices than the source provides, the command refuses that member before
building it. In the two-member fixture, the first model could still load
before a second-member depth error. No rejected run read voxels or
replaced outputs. Tests exercise mixed-depth ridge preprocessing in either
member order and source-link changes before reads and publication.
All valid ensemble members still reside together during inference.
Representative GPU memory remains open.

## Update the dependency review after the Python 3.11 migration (2026-12-03 UTC)

This pass starts from main `ddfabf28`. The owner-review list still described
Python 3.10 constraints and Windows lock resolution as pending decisions.
The merged changes dropped six unused dependencies, excluded Windows from
the resolution, adopted Python `>=3.11.5,<3.12` and updated the blocked pins.
Both project metadata and the root lock confirm the new scope.
[PR #762](https://github.com/jonmarrs/vesuvius-autoresearch/pull/762) ·
[PR #771](https://github.com/jonmarrs/vesuvius-autoresearch/pull/771)

The locked versions of Filelock (4.3.2), Pillow (13.0.0), Soup Sieve (4.1.4),
Tornado (6.6.1) and Virtualenv (21.15.14) each returned zero active records
from their version-specific PyPI endpoints on December 3. Targeted checks
also found zero for WEBKNOSSOS 4.3.3 and the root lock's PyTorch Lightning
2.6.6. The dated CPU advisory snapshot still matches the hash of
`requirements/ci-cpu.txt`. [CPU advisory snapshot](../reports/ci_dependency_audit.json)

The same public lookups returned five active records for PyPI's Torch 2.9.1
and two records with no listed fix for Accelerate 1.13.0. These counts can
include aliases. The project resolves Torch 2.9.1+cu128 from the PyTorch
index, so the public release's results still need applicability review for
that build. PR #771 also identifies alerts tied to the preserved Villa
manifest, which pins Lightning 2.0.9 separately from the root lock.

The GitHub Dependabot endpoint returned HTTP 403 during this review. A fresh
whole-lock scan, live alert reconciliation and runtime reachability checks
remain open. Earlier records retain their original scope and results.
[November root-lock snapshot](../reports/dependency_audit.json) ·
[November 14 migration](../reports/dependency_migration_review_2026-11-14.json) ·
[November 15 migration](../reports/dependency_migration_review_2026-11-15.json)

## Bound regional checkpoint capture bytes (2026-12-03 UTC)

This pass starts from main `2c7d4201` and follows up on the
[disk-backed regional checkpoint snapshots](#bound-the-single-model-regional-checkpoint-snapshot-2026-11-29-utc).
Production limited serialized checkpoint captures to 4 GiB. Both regional
modes accepted a checkpoint with a declared size one byte above that limit
and reached temporary snapshot creation. A sentinel stopped the test before
copying the sparse file.

Both regional modes now apply a configurable 4 GiB limit to each opened
checkpoint, before copying or deserializing it. The sparse fixture stops
before snapshot creation with a diagnostic naming the checkpoint and limit.
Completed regional metadata records the cap and the captured archive sizes
in loading order. The exact-limit ensemble fixture retains the original
digests and weights, including the disk-backed member. Deserialized tensor
memory, resident ensemble models and representative GPU peaks remain open.

## Stream production tile starts (2026-12-03 UTC)

This pass starts from main `589dd71c` and follows up on the earlier
lazy regional tile planning. Production used a count-only dry run but
still built both axis lists when executing the plan.

In a synthetic 8-by-2,000,008 region with stride one and 8-pixel patches,
2,000,001 tile positions fit the blend budget. Tracing from model setup
to the first blend allocation showed 81,120,528 peak Python bytes on
the base revision and zero in that interval with the fix. The fixture
stopped at the blend allocation without reading voxels. Execution now
generates axis starts on demand, and a separate test checks that taking
the first three starts of the wide axis stays within 256 KiB of traced
Python allocations.

The end-to-end fixture preserves row-major origins, both partial edges,
batch sizes and output pixels. Representative process and GPU peaks
and throughput remain open.

## Bound normalized regional tile inputs (2026-12-03 UTC)

This pass starts from main `8141703d` and applies the earlier
[production input budget](#bound-production-input-batches-before-opening-ct-2026-12-03-utc)
to the regional loader's single-tile buffer. Two synthetic fixtures fit
the 12 MiB blend budget and used 128-byte storage chunks, yet reached
model construction with projected float32 tiles of 516 MiB and 576 MiB.
The ridge case would use 512 MiB for the cropped model input alone.

Both regional commands now enforce a configurable 512 MiB limit before
building a model for the proposed tile geometry. The check uses the
loader's clipped context depth and counts both ridge channels. The
ensemble rechecks when it reads each member, so a larger shared tile
can be refused before building the member that requests it. The exact-limit
fixture retains ridge preprocessing in either member order and records the
tile budget. Production's separate batch budget still covers the cropped
input buffer. Codec buffers, ridge scratch space, whole-process memory and
representative GPU peaks remain open.

## Bound normalized production tiles before batching (2026-12-03 UTC)

This pass starts from main `ecca3fc1` and follows up on the
[regional tile input limit](#bound-normalized-regional-tile-inputs-2026-12-03-utc).
A sparse 1024-by-1024 source with 72 slices fit the production blend and
storage chunk limits. The cropped 64-slice batch fit exactly at 512 MiB,
while the two-channel tile before cropping needed 576 MiB. A dry run
accepted the plan and execution reached model construction.

Both production modes now use the regional tile budget with an independent
512 MiB default. The fixture exits 2 before model work or voxel reads.
An exact override of 603,979,776 bytes preserves the one-tile dry run and
its 512 MiB batch. A separate small CPU run preserves ridge context and
records the tile and batch budgets in completion metadata. Ridge scratch
space, codec buffers and representative whole-process peaks remain open.

## Avoid full-tile masks during ridge validation (2026-12-03 UTC)

This pass starts from main `41f40459` and follows up on
[strict CT validation](#remove-full-chunk-temporaries-from-strict-ct-validation-2026-11-26-utc).
The shared ridge wrapper allocated a boolean array for the input and
again for the result. The checks now use the minimum and maximum of each
nonempty float32 array. NaN and either infinity still trigger the existing
strict error or counted permissive fallback.

On synthetic 16-by-1024-by-1024 float32 data, peak traced allocations fell
from 16,787,386 to 34,712 bytes for contiguous arrays and from 16,787,338
to 34,604 bytes for strided arrays. The output digest matched in both cases.
The trace used preallocated inputs and a stub detector that returned a
preallocated ridge result. It covers wrapper validation. Ridge solver and
GPU allocations and whole-process peaks remain open.

## Release ridge eigensolver scratch between stages (2026-12-03 UTC)

This pass starts from main `a9ef8d0e` and follows up on the
[ridge validation allocation review](#avoid-full-tile-masks-during-ridge-validation-2026-12-03-utc).
The shared 3-by-3 eigenvalue solver held per-voxel arrays from scaling,
centering and solving the characteristic cubic until it returned. It now
releases those arrays at their last use.

A synthetic 16-by-128-by-128 float32 volume yielded these CPU allocation
peaks with `tracemalloc` enabled around each call:

| Operation | Base peak bytes | Revised peak bytes |
| --- | ---: | ---: |
| Eigenvalues from a precomputed Hessian | 77,866,430 | 33,820,672 |
| Dense ridge detection | 97,001,345 | 53,024,097 |
| Dense vesselness detection | 97,001,145 | 52,956,473 |

Each output had the same SHA-256 digest before and after the change.
The regression test checks the shared solver's allocation peak and
compares its eigenvalues with NumPy's symmetric eigensolver. Hessian
construction, GPU allocator peaks and whole-process memory remain open.

## Scale the Hessian in its existing buffer (2026-12-03 UTC)

This pass starts from main `5d6aac31` and follows up on the
[eigensolver allocation review](#release-ridge-eigensolver-scratch-between-stages-2026-12-03-utc).
Hessian construction held two full matrix arrays during multiplication by
the squared scale. When the multiplication result has the existing dtype,
it now writes into the original buffer. Scales that promote the dtype
still allocate a promoted result. The zero-trace mask uses the scaled
matrix, including when the squared scale underflows to zero.

On a synthetic 16-by-128-by-128 float32 volume, the peak traced during
Hessian construction fell from 38,800,383 to 24,088,187 bytes. The matrix,
zero-trace mask, ridge and vesselness outputs each retained their SHA-256
digest. Dense ridge detection still peaked at 53,026,127 traced bytes
because its eigensolver was the larger allocation phase. GPU allocator
peaks and representative whole-process memory remain open.

The full curated run also exposed three stale ensemble submission tests.
They intercepted reader construction, so they stopped before exercising
checkpoint validation after the
[early CT metadata change](#check-ensemble-ct-metadata-before-building-members-2026-12-03-utc).
The tests now open valid Zarr metadata and fail on any voxel chunk read.
They verify that empty weights, mismatched weights and a model without
task heads raise their expected errors before any voxel reads.

## Reuse ridge eigensolver coefficient buffers (2026-12-03 UTC)

This pass starts from main `9e95b733` and follows up on the
[dense ridge allocation measurement](#scale-the-hessian-in-its-existing-buffer-2026-12-03-utc).
Centering and normalizing scaled Hessian entries allocated separate
coefficient arrays. The solver now performs those operations in its
existing coefficient buffers. Dense ridge and vesselness filters release
the Hessian after solving for its eigenvalues, before scoring the volume.

On a synthetic 16-by-128-by-128 float32 volume, the traced eigensolver
peak with a precomputed Hessian fell from 33,820,672 to 25,434,318 bytes.
Dense ridge detection fell from 53,024,039 to 44,569,233 bytes and dense
vesselness from 52,956,473 to 44,569,033 bytes. The three output hashes
matched. The regression tests bound traced allocations in the solver and
both dense filters. The solver test uses a read-only input and checks the
result against NumPy's symmetric eigensolver. GPU allocator peaks and
representative whole-process memory remain open.

## Release completed blocks before allocating the next tile (2026-12-03 UTC)

This pass starts from main `68d8a255` and follows up on the
[filter allocation review](#reuse-ridge-eigensolver-coefficient-buffers-2026-12-03-utc).
The tiled Gaussian range pass kept the previous smoothed array through its
interior view. Tiled CPU ridge and vesselness filtering kept the previous
response until the next filter call returned. Both passes now release
their completed arrays before the next tile starts. The CuPy range pass
also drops the interior view before freeing unused pool blocks.

On a synthetic 32-by-160-by-160 float32 volume with 64-voxel blocks and a
16-voxel halo, the Gaussian range pass fell from 2,165,914 to 1,247,352 peak
traced bytes. Tiled ridge detection fell from 58,667,463 to 56,701,007 bytes
and tiled vesselness from 58,662,771 to 56,696,673 bytes. The range and both
filter outputs had matching SHA-256 hashes. Three regressions check that
each preceding output is released before a real smoothing or filter
call. GPU allocator peaks and representative whole-process memory remain
open.

## Validate fiber volumes without a full voxel mask (2026-12-04 UTC)

This pass starts from main `0e992dcd` and follows up on the
[ridge wrapper's allocation review](#avoid-full-tile-masks-during-ridge-validation-2026-12-03-utc).
The shared detector still allocated one boolean per input voxel during
validation, including for tiled runs before the first block. It now checks
floating-point extrema for NaN or infinity. Integer inputs skip the
finiteness scan and still convert to float32 before filtering.

With preallocated 16-by-1024-by-1024 float32 inputs, traced allocations
through tiled admission fell from 16,786,655 to 33,928 peak bytes for the
contiguous input and from 16,810,904 to 66,460 for a negative-stride view.
The trace stops before smoothing. Regression tests accept the finite
float32 endpoints with no input copy and still reject NaN, either
infinity, Boolean arrays and complex arrays. A separate synthetic
32-by-160-by-160 volume produced matching tiled ridge and vesselness
output hashes. GPU allocator peaks and representative whole-process
memory remain open.

## Promote CT inputs one halo block at a time (2026-12-04 UTC)

This pass starts from main `44d60194` and follows up on
[tiled input validation](#validate-fiber-volumes-without-a-full-voxel-mask-2026-12-04-utc).
The in-memory tiled filters validated and converted the whole CT volume
to float32 before reading its first block. They now validate the source
and promote each halo block when computing the Gaussian range and
Hessian. The original source and final output still span the volume.
Overlapping halo voxels can be converted more than once.

On a synthetic 64-by-256-by-256 uint16 volume, peak traced allocations
through the first Gaussian call fell from 16,780,048 to 1,257,256 bytes.
The full tiled ridge and vesselness calls each saved about 16 MiB, with
matching output SHA-256 hashes. Tests cover both uint16 and float16 at
the first smoothing call and compare ridge, vesselness and direction
outputs with a prepromoted source, including signed integers and strided
input. GPU allocator peaks, conversion throughput on representative
volumes and whole-process memory remain open.

## Reuse the symmetric Hessian copy for eigenvectors (2026-12-04 UTC)

This pass starts from main `84c2a1d8` and follows up on the
[eigensolver allocation review](#reuse-ridge-eigensolver-coefficient-buffers-2026-12-03-utc).
The direction solver copied its symmetric Hessian workspace again before
subtracting the selected eigenvalue. It now applies the shift in the
first copy and releases that matrix and its row views after computing
the cross products.

For a synthetic 24-by-96-by-96 volume, one eigenvector solve with the
Hessian and eigenvalues already resident fell from 95,786,656 to
63,935,328 peak traced bytes. Dense direction with those same inputs
fell from 108,616,216 to 76,764,584 bytes. Tiled direction with 32-voxel
blocks and halo 6 fell from 32,872,719 to 26,180,885 bytes. Vector and
validity-mask hashes matched in each case. The regression uses a strided
read-only Hessian. GPU allocator peaks and representative whole-process
memory remain open.

## Solve only the selected direction at each voxel (2026-12-04 UTC)

This pass starts from main `2f4ffdd2` and follows up on the
[eigenvector workspace review](#reuse-the-symmetric-hessian-copy-for-eigenvectors-2026-12-04-utc).
Direction extraction previously computed three eigenvector fields and
gathered one vector per voxel. It now gathers the smallest-magnitude
eigenvalue at each voxel first and runs the same cross-product solver once.
The indexed eigenvector API also uses that solver.

On the same synthetic 24-by-96-by-96 volume, a dense direction call with
the Hessian and eigenvalues already resident fell from 76,764,584 to
65,704,400 peak traced bytes. Tiled direction at block size 32 with halo 6
fell from 26,180,943 to 22,739,053 bytes. Vector and validity-mask hashes
matched. The regression confirms one workspace construction on a batch
with all three selected indices, a magnitude tie and a degenerate matrix.
Representative GPU memory and throughput remain open.

## Release eigenvector candidates after selection (2026-12-04 UTC)

This pass starts from main `2963df86` and follows up on the
[selected-direction allocation review](#solve-only-the-selected-direction-at-each-voxel-2026-12-04-utc).
The shared solver held individual cross products and their squared norms
while selecting from stacked copies. It now releases those arrays after
stacking and drops each stack after its last reduction or gather.

| Operation on a synthetic 24-by-96-by-96 CT volume | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| Indexed eigenvector with a resident Hessian and spectrum | 63,935,208 | 46,009,184 |
| Dense direction with a resident Hessian and spectrum | 65,704,344 | 47,779,056 |
| Tiled direction with block size 32 and halo 6 | 22,738,765 | 18,965,471 |

Vector and validity-mask hashes matched for each call. The allocation
regression uses a strided, read-only Hessian. GPU allocator peaks,
representative whole-process memory and throughput remain open.

## Solve fiber directions only inside each tile (2026-12-04 UTC)

This pass starts from main `64a0e2f4` and follows up on the
[eigenvector allocation review](#release-eigenvector-candidates-after-selection-2026-12-04-utc).
Tiled direction used to solve the eigenproblem for every halo voxel before
discarding those outputs. It now passes an interior Hessian view to the
solver. Smoothing and Hessian construction still use the complete halo to
cover Gaussian support and the derivative stencils at physical faces.

| Synthetic float32 CT shape | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| 24 by 96 by 96 | 18,969,870 | 14,195,488 |
| 49 by 80 by 67 | 26,385,479 | 18,587,717 |

Both CPU calls used block size 32 and halo 6. Direction and validity-mask
hashes matched on each volume. The regression checks the actual shapes
passed to the solver, including clipped tiles and a singleton face.
GPU allocator peaks, representative whole-process memory and throughput
remain open.

## Store Hessians only for tiled direction outputs (2026-12-04 UTC)

This pass starts from main `d0e93503` and follows up on the
[interior eigensolve](#solve-fiber-directions-only-inside-each-tile-2026-12-04-utc).
The direction path still allocated a 3-by-3 Hessian for every halo voxel.
It now computes each derivative over the full source block and copies
only its interior into the matrix. The public dense Hessian call returns
the full matrix and its zero-trace mask.

| Synthetic float32 CT shape | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| 24 by 96 by 96 | 14,195,722 | 12,621,987 |
| 49 by 80 by 67 | 18,587,427 | 16,010,542 |

Both CPU calls used block size 32 and halo 6. Direction and validity-mask
hashes matched on both volumes, and the dense Hessian and zero-trace mask
hash matched on the larger volume. The regression checks both the matrix
allocation and solver input at each tile, including a singleton face.
Derivative scratch still spans the halo block. GPU allocator peaks,
representative whole-process memory and throughput remain open.

## Score ridge and vesselness only inside each tile (2026-12-04 UTC)

This pass starts from main `136cad89` and applies the
[interior Hessian change](#store-hessians-only-for-tiled-direction-outputs-2026-12-04-utc)
to the in-memory tiled ridge and vesselness filters. Both previously built
Hessians and scored every halo voxel before cropping the response. They now
use the halo for smoothing and derivatives, and compute Hessians,
eigenvalues and scores only for output voxels.

On a synthetic 49-by-80-by-67 float32 CT volume with block size 32 and halo
6, traced peak allocations for ridge detection fell from 13,764,275 to
7,680,615 bytes. Vesselness fell from 13,762,135 to 7,678,623 bytes.
Dense and tiled score hashes matched before and after the change. Tiled
calls with an explicit normalization range and a negative-stride input
also retained their hashes. The regression checks Hessian and eigensolver
shapes at clipped tiles and singleton faces. GPU allocator peaks,
representative whole-process memory and throughput remain open.

## Score only output voxels in streaming fiber filters (2026-12-04 UTC)

This pass starts from main `567fc914` and extends the
[interior scoring change](#score-ridge-and-vesselness-only-inside-each-tile-2026-12-04-utc)
to the streamed NPY path. The second pass shares the in-memory tiled
scorer. It uses the halo for derivatives and computes the Hessian and
response only for the output block.

On a synthetic 49-by-80-by-67 float32 NPY with block size 32 and halo 10,
peak traced allocations fell from 16,726,711 to 5,587,880 bytes for ridges
and from 16,721,511 to 5,584,137 bytes for vesselness. Both output NPY
hashes matched before and after the change. The regression checks matrix
allocation and host transfer shapes at uneven tile boundaries. Existing
tests verify dense score parity and preservation of the previous CLI output
on a late nonfinite tile. GPU allocator peaks, OS page-cache behavior and
real-volume throughput remain open.

## Trim tiled Hessian derivative scratch along unused axes (2026-12-04 UTC)

This pass starts from main `269cff53` and follows up on the
[interior Hessian change](#store-hessians-only-for-tiled-direction-outputs-2026-12-04-utc).
Each derivative keeps its active axis and any axis needed by a later
derivative at full extent. Slicing the other axes to the output region
reduces the intermediate arrays while keeping the physical-face stencil.

| Synthetic CPU call | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| 32-cubed Hessian interior of a 64-cubed source block | 7,540,592 | 6,492,079 |
| Streamed ridges on 31 by 35 by 39 | 487,776 | 403,871 |
| Streamed vesselness on 31 by 35 by 39 | 469,313 | 386,969 |

Both streaming calls used block size 8 and halo 10. Each output hash
matched, and the dense Hessian hash also matched. The regression checks
the gradient input shapes and dense-slice parity at the lower Z and upper X
faces, including a singleton output axis. Gaussian smoothing and the
shared first X derivative still span the source block. GPU allocator
peaks, representative process memory and throughput remain open.

## Bound X derivative scratch to its Hessian stencil (2026-12-04 UTC)

This pass starts from main `5d6d5b8b` and follows up on the
[derivative allocation review](#trim-tiled-hessian-derivative-scratch-along-unused-axes-2026-12-04-utc).
The shared first X derivative now reads only the smoothed X interval
needed by its consumers. The existing physical-face bound preserves
the two-gradient stencil, including singleton output tiles.

| Synthetic CPU call | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| 32-cubed Hessian interior of a 64-cubed source block | 6,492,026 | 5,115,867 |
| Streamed ridges on 31 by 35 by 39 | 404,719 | 295,480 |
| Streamed vesselness on 31 by 35 by 39 | 389,869 | 281,332 |

The dense Hessian and all three measured output hashes matched. A CPU
cross-check compared every contiguous X interval across source widths
3 through 13, with 902 byte-identical Hessian crops. The regression
checks both physical faces and an interior singleton. Gaussian
smoothing still spans the source block. GPU allocator peaks,
representative process memory and throughput remain open.

## Bound all Hessian derivatives to the smoothed stencil (2026-12-04 UTC)

This pass starts from main `55377440` and extends the
[X stencil bound](#bound-x-derivative-scratch-to-its-hessian-stencil-2026-12-04-utc)
to Y and Z. The builder takes a view of the smoothed and normalized
block covering the two-gradient stencil and remaps the output slices
into that view. All axes reuse the same physical-face bounds.

| Synthetic CPU call | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| 32-cubed Hessian interior of a 64-cubed source block | 5,115,975 | 4,025,343 |
| Streamed ridges on 31 by 35 by 39 | 295,157 | 201,256 |
| Streamed vesselness on 31 by 35 by 39 | 276,283 | 183,305 |

Both streaming calls used block size 8 and halo 10. The three measured
output hashes and the dense Hessian hash matched. A direct CPU comparison
of 11,460 contiguous 3D crops, including physical faces and short axes,
matched the corresponding dense Hessian bytes. Gaussian smoothing and
normalization still use the source block. GPU allocator peaks,
representative process memory and throughput remain open.

## Bound Hessian smoothing when the normalization range is known (2026-12-04 UTC)

This pass starts from main `12678afa` and follows up on the
[smoothed stencil review](#bound-all-hessian-derivatives-to-the-smoothed-stencil-2026-12-04-utc).
When normalization extrema are supplied, the Hessian builder smooths
only the source interval covering the Gaussian support of the derivative
stencil. Implicit normalization still smooths the full source to measure
its extrema. The tiled range pass still uses the caller's tile geometry.

| Synthetic CPU call | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| 32-cubed Hessian interior of an 80-cubed source block | 5,025,023 | 3,539,775 |
| Streamed ridges on 49 by 57 by 65 | 1,080,146 | 783,309 |
| Streamed vesselness on 49 by 57 by 65 | 1,066,681 | 769,587 |

The streaming calls used block size 16 and halo 24. All four output
hashes, including the dense Hessian, matched before and after. A direct
CPU comparison matched 576 Hessian crops spanning multiple smoothing
scales, source dtypes, physical faces and both normalization modes.
GPU allocator peaks, representative process memory and throughput remain open.

## Bound the tiled range pass to Gaussian support (2026-12-04 UTC)

This pass starts from main `a79183c7` and follows up on the
[Hessian smoothing review](#bound-hessian-smoothing-when-the-normalization-range-is-known-2026-12-04-utc).
The first pass in both tiled paths now smooths each output block with
its Gaussian radius. The scoring pass still reads the requested halo
and the extra stencil support at physical faces.

On a synthetic 49-by-57-by-65 uint16 volume with block size 16 and halo
24, the in-memory range pass fell from 1,254,887 to 266,516 peak traced
bytes, with identical extrema. The streaming range pass transferred
1,152,900 voxel positions, down from 6,042,210. The score pass transferred
6,042,210 in each run, and the output SHA-256 matched. The end-to-end
streaming peak with a CPU copy standing in for transfer fell from
1,406,044 to 1,384,396 traced bytes. GPU allocator peaks and
representative real-volume throughput remain open.

## Bound streamed score transfers to Hessian support (2026-12-04 UTC)

This pass starts from main `e98e5978` and follows up on the
[range pass review](#bound-the-tiled-range-pass-to-gaussian-support-2026-12-04-utc).
The streaming score pass now selects the required Gaussian and derivative
support before transferring the block. It uses the existing physical-face
extension for singleton output tiles. The requested halo is still validated
against the same minimum.

On a synthetic 49-by-57-by-65 uint16 volume with block size 16 and halo 24,
score-pass transfers fell from 6,042,210 to 1,605,092 voxel positions.
The range pass transferred 1,152,900 in each run. With a CPU copy at the
device callback, peak traced allocations fell from 1,387,409 to 946,548
bytes for ridges and from 1,372,607 to 934,350 for vesselness. Both score
hashes matched. GPU allocator peaks and real-volume throughput remain open.

## Normalize only the Hessian stencil when the range is known (2026-12-04 UTC)

This pass starts from main `b633b6ce` and follows up on the
[smoothed stencil review](#bound-all-hessian-derivatives-to-the-smoothed-stencil-2026-12-04-utc).
[PR #822](https://github.com/jonmarrs/vesuvius-autoresearch/pull/822)
already bounded the source views passed to the in-memory Hessian builder.
The builder still normalized the entire smoothed block before slicing it.
With a supplied range, it now normalizes the derivative stencil in place.
Implicit normalization still derives its extrema from the whole smoothed
source.

On a synthetic 49-by-57-by-65 float32 volume with block size 16 and halo 24,
each of the three in-memory paths and streamed ridge detection normalized
340,929 voxel positions across 80 tiles, down from 1,605,092. All four output
hashes matched. The regression checks the normalization and smoothing
shapes at singleton physical faces, with both supplied and derived ranges.
These counts describe normalization work. GPU allocator peaks and
representative real-volume throughput remain open.

## Bound streamed fiber output validation allocations (2026-12-04 UTC)

This pass starts from main `26ce8709` and follows up on
[fiber input validation](#validate-fiber-volumes-without-a-full-voxel-mask-2026-12-04-utc).
The streamed scorer allocated a Boolean mask for every returned output
tile. It now checks scalar extrema after converting the host response to
float32 and before writing the tile.

With a preallocated 128-cubed float32 score tile, peak traced allocations
from the host callback through the output write fell from 2,106,375 to
33,652 bytes. Both runs wrote the same SHA-256. The fixture stubs scoring
to isolate output validation and copying. CLI regressions place a NaN,
positive infinity or negative infinity in a late score tile and check
that the previous response survives the failed run. Representative
throughput, whole-process memory and GPU allocator peaks remain open.

## Bound dense fiber output validation allocations (2026-12-04 UTC)

This pass starts from main `8e97ee7d` and applies the
[streamed output check](#bound-streamed-fiber-output-validation-allocations-2026-12-04-utc)
to the dense CLI. Its finiteness check allocated a Boolean array the size
of the response volume. The dense CLI now checks scalar extrema after the
response is converted to float32 and before saving the staged NPY.

With a preallocated 128-cubed float32 response, traced peak allocations
from filter return to serialization fell from 2,106,423 to 33,652 bytes.
The two runs wrote identical NPY bytes. Regressions preserve the previous
response and preview when scores contain NaN, either infinity, or a finite
float64 value that overflows during conversion. The measurement isolates
output validation. Whole-process memory, GPU allocator peaks and
representative throughput remain open.

## Release dense fiber input and response after their last use (2026-12-04 UTC)

This pass starts from main `b211ee90` and follows up on
[fiber buffer lifetimes](#release-completed-blocks-before-allocating-the-next-tile-2026-12-03-utc)
and the [dense output check](#bound-dense-fiber-output-validation-allocations-2026-12-04-utc).
The dense CLI kept its backend input through response serialization and
its host response through preview rendering. It now releases the input
after filtering and the response after saving and computing any projection.

On a synthetic 128-cubed uint16 source with a stub float32 detector,
weak references showed 8 MiB of promoted input at serialization and
16 MiB of input and response at preview entry on main. Both dropped
to zero in those stages. The saved NPY and rendered PNG matched byte
for byte. The observation tracks the two arrays. GPU allocator peaks,
whole-process memory, and representative throughput remain open.

## Release streamed CT tiles before returning scores to host (2026-12-04 UTC)

This pass starts from main `ff59b5ee` and applies the
[dense CLI lifetime fix](#release-dense-fiber-input-and-response-after-their-last-use-2026-12-04-utc)
to the streamed score pass. The transferred CT tile is released after
scoring, before the host receives the score tile.

On a synthetic 76-by-81-by-83 uint16 input with block size 32 and halo 16,
CPU copies stood in for input and output transfers. For both filters,
the largest live transferred CT tile at the host callback fell from
562,432 bytes to zero across 27 tiles. Both output hashes matched main
and both responses matched their dense float32 references exactly.
GPU allocator peaks, whole-process memory, and representative throughput
remain open.

## Release streamed backend scores before host conversion (2026-12-04 UTC)

This pass starts from main `63e7fea4` and follows up on the
[streamed input lifetime fix](#release-streamed-ct-tiles-before-returning-scores-to-host-2026-12-04-utc).
The scorer now releases its backend response reference after the host
callback and before converting the returned array to float32. A callback
that returns the response itself keeps it alive through conversion.

On a synthetic 76-by-81-by-83 uint16 input with block size 64 and halo 16,
the transfer callbacks copied arrays on CPU. For both filters, the
largest live original score tile at host conversion fell from 2 MiB to
zero across eight tiles. The resulting arrays matched main and their
dense float32 references byte for byte. The observation tracks the
original score allocation. GPU allocator peaks, whole-process memory,
and representative throughput remain open.

## Release streamed CT input before Gaussian range reduction (2026-12-04 UTC)

This pass starts from main `c48d7faf` and applies the
[streamed input lifetime fix](#release-streamed-ct-tiles-before-returning-scores-to-host-2026-12-04-utc)
to the Gaussian range pass. Once smoothing returns, the pass drops the
transferred CT tile before selecting the smoothed core and reducing it.

On a synthetic 76-by-81-by-83 uint16 input with block size 64 and halo 16,
CPU copies modeled input transfers. For both filters, the largest live
transferred tile at smoothed core selection fell from 1,492,992 bytes to
zero across eight tiles. The extrema matched dense Gaussian smoothing
exactly, and both outputs retained their hashes and matched the dense
float32 references. This measures the transferred input's lifetime.
GPU allocator peaks, whole-process memory, and representative throughput
remain open.

## Release fiber response scratch after each term (2026-12-04 UTC)

This pass starts from main `448af2a1` and follows up on the
[eigensolver allocation review](#release-ridge-eigensolver-scratch-between-stages-2026-12-03-utc).
Ridge and vesselness scoring held norms, ratios, and absolute eigenvalue
arrays through later response terms. Both responses now calculate each
term and release its scratch before moving to the next.

| Response stage for 16 by 128 by 128 voxels | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| Ridges | 21,302,885 | 12,584,680 |
| Vesselness | 15,010,192 | 12,583,928 |

The response test starts with read-only float64 eigenvalues already
allocated. Both response hashes and both streamed filter hashes matched.
The streamed calls peaked at about 7.8 MiB in both revisions. A separate
CPU sweep matched 36 response arrays byte for byte, including reversed
strides, signed zeros, and multiple scales and filter settings. GPU
allocator peaks, whole-process memory, and representative throughput
remain open.

## Avoid subprocesses in the seed-heading GPU job scan (2026-12-04 UTC)

This pass starts from main `e8f0e691`. The worker-lease regression stopped
before its worker wrote a PID file in the
[PR #830 curated run](https://github.com/jonmarrs/vesuvius-autoresearch/pull/830).
On this checkout, `/proc` held more than 6,000 zombie process entries and
the isolated test took 9.71 seconds against a ten-second readiness deadline.
The launcher's guard started `tr` and `grep` for every process. It now reads
NUL-delimited arguments with Bash built-ins and checks the same job pattern.

For 2,000 synthetic process entries, the empty scan fell from 2.993 to
0.064 seconds. With a matching job in the last entry, both scans exited
3 and the scan fell from 3.334 to 0.069 seconds. The isolated worker-lease
test then passed in 0.51 seconds. Fixtures cover empty and vanished
process entries, every guarded command form, and an unrelated command.
The scientific rerun and live GPU coexistence remain outside this check.

## Reuse eigensolver storage for the determinant and spectrum (2026-12-05 UTC)

This pass starts from main `208dd10f` and follows up on the
[ridge coefficient allocation review](#reuse-ridge-eigensolver-coefficient-buffers-2026-12-03-utc).
The closed-form solver now accumulates the determinant in the first
diagonal coefficient's buffer and restores exact diagonal values in the
calculated spectrum before sorting. The source Hessian remains read-only
in the regression.

| Operation for 16 by 128 by 128 voxels | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| Eigenvalues from a resident Hessian | 25,434,974 | 23,596,656 |
| Dense ridge detection | 44,572,324 | 42,733,673 |
| Dense vesselness detection | 44,569,129 | 42,733,625 |

The measured spectra and both dense and tiled responses matched byte for
byte. The mixed spectrum fixture includes diagonal and nondiagonal
matrices. A separate CPU sweep covered 24 combinations of dtype and
layout, including signed zeros and empty batches. These measurements
cover traced CPU allocations on synthetic inputs. GPU allocator peaks,
whole-process memory, and representative throughput remain open.

## Use scalar fallbacks for the fiber eigensolver divisors (2026-12-05 UTC)

This pass starts from main `6e36c72c` and follows up on the
[eigensolver scratch review](#reuse-eigensolver-storage-for-the-determinant-and-spectrum-2026-12-05-utc).
Both safe divisors now select a scalar one with the matching dtype
instead of allocating an array of ones with the shape of the batch.

For a 16-by-128-by-128 float64 Hessian batch, each fallback previously
allocated 2,097,152 bytes. Both fallbacks are now 8-byte scalars. The
solver's overall traced peak fell from 23,597,824 to 23,333,072 bytes,
with the highest allocation now during determinant calculation. The
spectrum and dense and tiled ridge and vesselness scores matched byte
for byte. A 24-case CPU sweep also preserved shape, dtype, values, and
signed zeros. GPU allocator peaks, whole-process memory, and
representative throughput remain open.

## Avoid copying Hessian rows for fiber cross products (2026-12-05 UTC)

This pass starts from main `094e3770` and follows up on the
[eigenvector allocation review](#release-eigenvector-candidates-after-selection-2026-12-04-utc).
NumPy's general cross product copied both input rows even though each
pair came from the same shifted Hessian with the same dtype. The
eigenvector solver now writes each three-component cross product from
the existing row views, reusing one component's scratch.

| Operation on a synthetic 24-by-96-by-96 CT volume | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| Indexed eigenvector with resident inputs | 46,009,248 | 35,391,112 |
| Dense direction with resident inputs | 47,778,952 | 37,160,912 |
| Tiled direction with block size 32 and halo 6 | 12,615,330 | 11,434,392 |

Vectors and validity masks matched byte for byte, including 48 indexed
comparisons across scalar, strided, empty, and Fortran-order inputs.
GPU allocator peaks, whole-process memory, and representative throughput
remain open.

## Write fiber direction candidates into one buffer (2026-12-05 UTC)

This pass starts from main `f228316c` and follows up on the
[cross-product allocation review](#avoid-copying-hessian-rows-for-fiber-cross-products-2026-12-05-utc).
The solver copies only the diagonal for the eigenvalue shift and reads
the other Hessian entries through their upper-triangle views. It writes
the three cross products into their final candidate buffer with a single
reusable product array.

| Operation on a synthetic 24-by-96-by-96 CT volume | Base peak traced bytes | Revised peak traced bytes |
| --- | ---: | ---: |
| Indexed eigenvector with resident inputs | 35,391,760 | 26,609,616 |
| Dense direction with resident inputs | 37,161,368 | 28,379,304 |
| Tiled direction with block size 32 and halo 6 | 11,436,956 | 10,588,458 |

Vectors and validity masks matched byte for byte. A separate 48-case
comparison covered scalar, strided, empty, and Fortran-order inputs with
NaNs below the diagonal. The regression also checks that mixed per-voxel
eigenvalue indices are passed to one solve. GPU allocator peaks,
whole-process memory, and representative throughput remain open.

## Bound scratch when normalizing fiber eigenvectors (2026-12-05 UTC)

This pass starts from main `f97e87d5` and follows up on the
[direction candidate allocation review](#write-fiber-direction-candidates-into-one-buffer-2026-12-05-utc).
After gathering the best candidate, the solver allocated arrays of ones
and zeros for invalid directions, then built a second vector array.
Normalization now uses a dtype-matched scalar fallback and writes zeros
directly into the invalid rows of the normalized result.

On a synthetic 16-by-128-by-128 Hessian batch with valid and degenerate
directions, traced allocations after candidate gathering peaked at
21,243,824 bytes on main and 8,913,556 bytes after the change. The vectors
and validity masks matched byte for byte. The earlier candidate work
still determines the complete solver's peak. Indexed, dense, and tiled
output hashes also matched in a separate synthetic CT comparison. GPU
allocator peaks, whole-process memory, and representative throughput
remain open.

## Share relative names in proofreader fingerprint inventories (2026-12-05 UTC)

This pass starts from main `450d16d1` and follows up on the
[relative-path inventory review](#retain-relative-paths-for-proofreader-source-fingerprints-2026-12-02-utc).
The saved inventory and the ordered hashing list now share relative
filename strings. On POSIX, the sort key compares path components in
the same order as the prior Path sort. Other platforms use native Path
ordering. The hashing list is released before the source recheck.

For a synthetic tree containing 20,004 files, including nested chunk
keys, prefix collisions, an empty file, and a non-ASCII filename,
fingerprinting peaked at 9,803,305 traced Python bytes on main and
7,926,436 bytes after the change. Both receipts recorded 640,024 encoded
bytes and tree SHA-256
`913ed26df0dea0734101d10a497986a55b0e208da63e8fa112914634d2d0b8d4`.
Representative source throughput, process RSS, and native Windows
execution remain open.

## Reuse one read buffer across proofreader source files (2026-12-05 UTC)

This pass starts from main `af55b5d3` and follows up on the
[file-capture buffer review](#reuse-the-bounded-file-capture-buffer-2026-12-02-utc).
The fingerprint now allocates one read buffer for the tree. It sizes the
buffer from the largest inventoried file plus one byte, capped at 1 MiB.
Each read still honors the opened file's size plus one byte. The
fingerprint releases the buffer before its source inventory recheck.

On a synthetic 35-file tree with 32 multi-block files, an empty file,
and short tails, requested read-buffer payload storage fell from
33,554,579 cumulative bytes across 35 buffers to 1,048,576 bytes in
one buffer. A 50-file tree with 64-byte files went from 50 requests
totaling 3,250 bytes to one 65-byte request. Both receipt records and
tree digests matched in each comparison. These counts track buffer
requests. Representative throughput and process RSS remain open.

## Build small file snapshots from one bounded read (2026-12-05 UTC)

This pass starts from main `cc27a9b4` and follows up on the
[TIFF snapshot memory review](#bound-proofreader-tiff-snapshot-memory-2026-11-30-utc).
In-memory snapshots previously copied each block from a read buffer
into a growing BytesIO. They now initialize BytesIO from one bounded
read and hash the same bytes. Captures above 8 MiB still write blocks
to a temporary file. Both paths check the opened source before
yielding a seekable snapshot.

At the 8 MiB cutoff, capture peaked at 9,446,211 traced Python bytes
on main and 8,397,121 bytes after the change. One byte over the cutoff
still used temporary-file backing and peaked at about 1.06 MB in both
runs. The empty, near-cutoff, and 64 MiB-plus-tail fixtures matched
the original byte counts and SHA-256 digests. Representative source
throughput, process RSS, and GUI behavior remain open.

## Reuse proofreader crop comparison masks (2026-12-05 UTC)

This pass starts from main `3492469c` and follows up on the
[bounded crop comparison review](#bound-proofreader-crop-comparison-allocations-2026-11-30-utc).
The comparison now reuses a Boolean mask across blocks and storage
chunk intersections within one crop. It grows only when a later
intersection needs more space and stays within the existing voxel cap.

On a synthetic 256³ crop with 64³ storage chunks, the comparison went
from 64 mask allocations totaling 16,777,216 bytes to one 262,144-byte
mask. A mismatch in the last voxel still failed after the same 64
reads. The unaligned 128³ fixture made the same 125 reads and reduced
cumulative mask allocations from 2,097,152 to 107,095 bytes. These
counts cover the comparison masks. The test checks reuse on both TIFF
verification paths, with mixed dtypes and a late label mismatch.
Representative runtime, process RSS, and GUI behavior remain open.

## Store relative names in proofreader export inventories (2026-12-05 UTC)

This pass starts from main `c03909c9` and follows up on the
[TIFF export inventory review](#stream-proofreader-tiff-export-inventory-rechecks-2026-11-30-utc).
The initial inventory retained a full Path object for each export.
The initial scan and recheck now use session-relative filename strings
and the same recorded file states. Filesystem validation still reports
the full path on failure.

With 2,000 synthetic export pairs, all 4,002 file and directory states
matched. Peak traced Python allocations while building the inventory
fell from 2,201,115 to 1,485,674 bytes. Retained traced bytes fell from
2,067,500 to 1,352,260. The fixture measured directory scans with small
file payloads. The inventory and filename sets still scale with approval
count. Representative runtime, process RSS, and GUI behavior remain open.

## Compare proofreader approval records one at a time (2026-12-05 UTC)

This pass starts from main `a7975587` and follows up on the
[approval log consistency check](#approved-proofreader-export-verification-2026-11-17-utc)
and [export inventory allocations](#store-relative-names-in-proofreader-export-inventories-2026-12-05-utc).
The verifier encoded both complete approval lists to compare them. It now
checks the count and compares one record at a time in log order. Sorted
JSON keys preserve the existing distinctions between Booleans, integer
values, and floating-point values.

On a synthetic progress document with 3,500 approvals and 1,766,822
encoded bytes, traced allocations for reconstruction and validation
peaked at 6,568,860 bytes on main and 1,810,868 bytes after the change.
The derived records matched, and both revisions rejected a changed
percentage type in the final record. This measurement starts with parsed
progress data. That data and the derived records still scale with approval
count. Representative runtime, process RSS, and GUI behavior remain open.

## Reuse validated proofreader approval records (2026-12-05 UTC)

This pass starts from main `fa69c3ff` and follows up on the
[per-record approval check](#compare-proofreader-approval-records-one-at-a-time-2026-12-05-utc).
Verification releases its duplicate-coordinate set after checking the
count. It derives one expected record at a time and uses the original
parsed records for the export checks once they all match.

For the same 3,500-approval fixture, peak traced allocations after parsing
fell from 1,811,114 to 355,336 bytes. The validated records matched in
both versions, and both rejected a mismatch in the final record. A
regression checks reuse of the parsed list and the priority of duplicate
approval errors. The parsed data and duplicate-coordinate set still
scale with approval count. Representative runtime, process RSS, and
interactive GUI behavior remain open.

## Yield relative names directly from proofreader source walks (2026-12-05 UTC)

This pass starts from main `45eb5bea` and follows up on the
[relative-path fingerprint inventory](#retain-relative-paths-for-proofreader-source-fingerprints-2026-12-02-utc).
The inventory walks constructed a Path for every file, then converted it
to a relative inventory key. The shared walk now builds the directory
prefix once and yields names from directory entries. File validation
still uses the original entry path and stat result.

In a synthetic tree with 20,004 files and 101 directories, a recheck
constructed 101 Path objects, down from 20,105. Incremental traced
allocations peaked at 12,600 bytes, down from 835,193. Median recheck
time across nine alternating warm runs was 53.1 ms, down from 153.7 ms.
The inventory states and receipt hash matched, and both revisions
detected a changed nested file. The saved inventory and pending directory
paths still scale with tree size. Representative source throughput,
process RSS, and native Windows behavior remain open.

## Queue relative directories in proofreader source walks (2026-12-05 UTC)

This pass starts from main `1873bbb6` and follows up on the
[queued-directory allocation review](#defer-path-construction-for-queued-proofreader-directories-2026-12-02-utc).
The walk kept the full source root in every queued directory string.
It now queues source-relative directory names and joins each name to the
root when visiting it. The visit still checks the directory before
scanning it and yields the same inventory key.

On a synthetic tree with 12,000 sibling directories and one four-byte
file in each, the incremental traced peak during recheck fell from
1,276,538 to 747,984 bytes. Median warm recheck time across nine
alternating runs fell from 182.4 ms to 132.8 ms. All 24,001 inventory
states and the receipt digest matched, and both revisions detected a
changed nested file. The queue still scales with the number of pending
directories. Representative source throughput, process RSS, and native
Windows behavior remain open.

## Normalize gathered fiber directions in place (2026-12-05 UTC)

This pass starts from main `2f01f4dc` and follows up on the
[fiber normalization allocation review](#bound-scratch-when-normalizing-fiber-eigenvectors-2026-12-05-utc).
The eigenvector gather owns its result, so normalization now writes into
that buffer when the divisor has the same dtype. Integer inputs that
need a floating result keep the promoted division.

On a synthetic 16-by-128-by-128 float64 Hessian batch, the traced peak
after gathering directions fell from 8,913,812 to 4,456,832 bytes. The
complete solve still peaked at 31,525,584 bytes during candidate work.
The indexed, dense, and tiled directions and validity masks matched
byte for byte. The CPU replay included scalar, empty, strided,
Fortran-order, and integer inputs. GPU allocator peaks, whole-process
memory, and representative throughput remain open.

## Reuse the fiber eigensolver spectrum buffer during scaling (2026-12-05 UTC)

This pass starts from main `1e20c5c8` and follows up on the
[eigensolver spectrum allocation review](#reuse-eigensolver-storage-for-the-determinant-and-spectrum-2026-12-05-utc).
The solver stacked its three eigenvalues and allocated another spectrum
to restore the input scale. It now releases the three components after
stacking and rescales the stack in place when the result has the same
dtype.

For a synthetic 16-by-128-by-128 Hessian batch, incremental traced
allocations after stacking peaked at 6,294,240 bytes, down from
12,585,792. The earlier stages still determine the complete solve peak
of 23,333,376 bytes. The spectrum and both dense and tiled ridge and
vesselness results matched byte for byte. A 28-case CPU sweep checked
dtype, shape, signed zeros, and values across scalar, empty, strided,
and Fortran-order inputs. Native GPU execution and representative
throughput and process memory remain open.

## Sort contiguous fiber spectra in place (2026-12-05 UTC)

This pass starts from main `c4c15852` and follows up on the
[spectrum scaling allocation review](#reuse-the-fiber-eigensolver-spectrum-buffer-during-scaling-2026-12-05-utc).
The eigensolver sorted the scaled spectrum into a new array. It now
sorts its C-contiguous spectrum in place after restoring the exact
diagonal values. Other layouts still use the backend's sorted copy.

On the synthetic 16-by-128-by-128 Hessian batch, incremental traced
allocations after stacking fell from 6,294,240 to 66,752 bytes. The
complete solve still peaked at 23,333,376 bytes. The spectra and four
dense and tiled filter outputs matched byte for byte, and the 28-case
CPU replay preserved dtype, shape, signed zeros, and values. The tests
check the allocation bounds for both C-order and Fortran-order inputs.
Native GPU execution, GPU allocator peaks, representative throughput,
and process RSS remain open.

## Select fiber directions without stacking candidate norms (2026-12-05 UTC)

This pass starts from main `ec1c1237` and follows up on the
[candidate workspace review](#normalize-gathered-fiber-directions-in-place-2026-12-05-utc).
The solver stacked three norm arrays and used an integer index array
to gather the winning vectors. It now compares the same norms in
pairs and copies the winning vectors with Boolean masks. Ties keep the
earliest candidate, and a NaN norm still invalidates the direction.

For a synthetic 16-by-128-by-128 float64 Hessian batch, the complete
indexed solve peaked at 29,690,576 traced bytes, down from 31,525,608.
Median warm CPU time over eleven alternating runs fell from 73.77 ms
to 59.35 ms. All 78 indexed comparisons and the dense and tiled
direction results matched byte for byte, including their validity
masks. The candidate vectors still occupy a full buffer. Native GPU
execution, GPU allocator peaks, representative throughput, and whole-
process memory remain open.

## Reuse one scratch vector for fiber direction candidates (2026-12-05 UTC)

This pass starts from main `bb1f6c90` and follows up on the
[candidate norm selection review](#select-fiber-directions-without-stacking-candidate-norms-2026-12-05-utc).
The solver kept all three cross products until selection. It now
keeps the best vector and computes each remaining cross product into
one scratch vector. Separate shifted diagonal components let it release
the first row's shifted value before comparing the last two candidates.

On the synthetic 16-by-128-by-128 float64 Hessian batch, the complete
indexed solve peaked at 27,331,608 traced bytes, down from 29,690,856.
Median warm CPU time across eleven alternating runs fell from 61.38 ms
to 40.73 ms. All 78 indexed comparisons and the dense and tiled
direction results matched byte for byte, including validity masks.
Native GPU execution, GPU allocator peaks, representative throughput,
and process RSS remain open.

## Reuse the selected norm during fiber normalization (2026-12-05 UTC)

This pass starts from main `c986f9e5` and follows up on the
[normalization workspace review](#bound-scratch-when-normalizing-fiber-eigenvectors-2026-12-05-utc).
The solver allocated a replacement for invalid squared norms and then
a square-root result. It now fills invalid entries in the owned norm
buffer and takes the square root in place for floating and complex
norms. Integral norms still produce a floating result.

On a synthetic 16-by-128-by-128 float64 Hessian batch, incremental
allocations after candidate selection peaked at 591,304 traced bytes,
down from 4,456,760. The complete solve peaked at 27,331,608 bytes on
both revisions. All 78 indexed comparisons and the dense and tiled
direction results matched byte for byte, including validity masks.
Native GPU execution, GPU allocator peaks, representative throughput,
and process RSS remain open.

## Reuse owned fiber response denominators (2026-12-05 UTC)

This pass starts from main `ae8a0bf0` and follows up on the
[fiber response scratch review](#release-fiber-response-scratch-after-each-term-2026-12-04-utc).
Both vesselness ratios and the ridge blobness ratio passed disposable
denominators to a helper that copied them before replacing zero entries.
Those three calls now reuse their denominator arrays. Ridge planarity
still copies the magnitude array needed by the next term.

For read-only float64 eigenvalues at 16 by 128 by 128 voxels, the
vesselness response peaked at 10,486,832 traced bytes, down from
12,584,128. The ridge response stayed near 12.58 MB. All 36 response
comparisons and the dense, tiled, and streamed outputs for both
filters matched byte for byte. The standalone division helper also
preserved its read-only input and matched the previous output.
Native GPU execution, GPU allocator peaks, representative throughput,
and process RSS remain open.

## Release ridge ratio scratch between response terms (2026-12-05 UTC)

This pass starts from main `8b48b2ed` and follows up on the
[denominator workspace review](#reuse-owned-fiber-response-denominators-2026-12-05-utc).
Ridge planarity now consumes a temporary magnitude array and releases
it before computing the response term. Blobness reads the magnitudes
again from the signed spectrum so exact zeros are available for its
denominator.

For a read-only float64 spectrum at 16 by 128 by 128 voxels, the
ridge response peaked at 10,486,640 traced bytes, down from 12,585,101.
All 36 direct response comparisons and both filters' dense, tiled, and
streamed outputs matched byte for byte. The existing allocation test
now applies the same bound to both response functions. Native GPU
execution, GPU allocator peaks, representative throughput, and
process RSS remain open.

## Accumulate vesselness terms before computing blobness (2026-12-05 UTC)

This pass starts from main `cb47d5b4` and follows up on the
[response scratch review](#release-fiber-response-scratch-after-each-term-2026-12-04-utc).
Vesselness now combines the background and planarity terms before
allocating blobness scratch. The final multiplication keeps the same
order and dtype promotion.

On a read-only float64 spectrum at 16 by 128 by 128 voxels, the
vesselness response peaked at 8,455,712 traced bytes, down from
10,486,832. All 36 direct response comparisons and the dense, tiled,
and streamed outputs of both filters matched byte for byte.
Native GPU execution, GPU allocator peaks, representative throughput,
and process RSS remain open.

## Accumulate ridge terms before computing blobness (2026-12-05 UTC)

This pass starts from main `c474a453` and applies the
[vesselness buffer lifetime change](#accumulate-vesselness-terms-before-computing-blobness-2026-12-05-utc)
to ridge scoring. The response now combines the background and
planarity terms before computing blobness. Each ratio computes its own
magnitudes from the signed spectrum, which releases the planarity
magnitudes before the next term.

On a read-only float64 spectrum at 16 by 128 by 128 voxels, the ridge
response peaked at 8,455,296 traced bytes, down from 10,487,805. All 36
direct response comparisons and the dense, tiled, and streamed outputs
of both filters matched byte for byte. Both responses now pass the
same tighter allocation bound. Native GPU execution, GPU allocator
peaks, representative throughput, and process RSS remain open.

## Report process peak RSS for fiber filtering (2026-12-05 UTC)

This pass starts from main `734ccd19` and follows up on the
[response allocation review](#accumulate-ridge-terms-before-computing-blobness-2026-12-05-utc).
The fiber CLI now accepts `--profile-resources` and records the elapsed
filtering and publication time and process lifetime peak RSS as JSON on
stderr. Both CPU tests reproduced the missing flag before the change.

Fresh Linux CPU processes filtered the same synthetic 128-cubed uint16
volume with vesselness. Dense mode reported 423,137,280 bytes of
lifetime peak RSS and 0.957 seconds. Tiled mode with block size 32 and
halo 16 reported 87,547,904 bytes and 0.889 seconds. Both modes produced
the same NPY bytes with and without profiling. The RSS values include
startup and mapped pages resident during each run. Representative CT
throughput, native GPU execution, and device allocator peaks remain
open.

## Apply the fiber spectrum mask without coordinate arrays (2026-12-06 UTC)

This pass starts from main `8511677c` and follows up on the
[spectrum allocation review](#sort-contiguous-fiber-spectra-in-place-2026-12-05-utc).
The filter now releases the magnitude sort indices after gathering the
spectrum and writes zeros through the existing Boolean mask.

On a synthetic 16-by-128-by-128 Hessian batch with 15 masked planes,
traced allocations after the magnitude gather fell from 6,160,768 to
372 bytes. All 32 spectrum comparisons and the dense, tiled, and streamed
outputs of both filters matched byte for byte. The complete filter
peaks on the synthetic CT replay stayed within 661 traced bytes of the
baseline. Native GPU execution, device allocator peaks, and
representative CT throughput remain open.

## Reuse the fiber eigensolver scale buffer (2026-12-06 UTC)

This pass starts from main `7ce609ce` and follows up on the
[safe divisor allocation review](#use-scalar-fallbacks-for-the-fiber-eigensolver-divisors-2026-12-05-utc).
The solver accumulates the maximum magnitude across the six independent
Hessian components in one buffer. It fills the safe fallback in the
same buffer, using one when the maximum fails the positive-scale test.

On a synthetic 16-by-128-by-128 float64 Hessian batch with diagonal and
nondiagonal matrices, peak traced allocations during scale selection
fell from 8,389,248 to 4,261,048 bytes. The complete solve peaked at
approximately 23.33 MB on both versions. The spectra and both dense and
tiled filter outputs matched byte for byte. A 31-case CPU replay also
covered empty and scalar inputs, strided and Fortran layouts, integer
and floating dtypes, signed zeros, and nonfinite values. Native GPU
execution, device allocator peaks, and representative CT throughput
remain open.

## Bound scratch for fiber candidate norms (2026-12-06 UTC)

This pass starts from main `4646a9d8` and follows up on the
[candidate buffer review](#reuse-one-scratch-vector-for-fiber-direction-candidates-2026-12-05-utc).
The solver squared all components of each cross-product candidate
before summing them. It now reduces at most 65,536 vectors at a time
and retains one scalar norm per voxel. Each row still uses the
backend's same three-component sum and dtype promotion.

For the synthetic 16-by-128-by-128 float64 Hessian batch, the full
indexed solve peaked at 23,137,704 traced bytes, down from 27,331,632.
Median warm CPU time over eleven alternating trials was 43.86 ms on
main and 43.99 ms after the change. All 93 indexed comparisons and
the dense and tiled direction outputs matched byte for byte, including
validity masks. The regression checks the block boundaries and
one-vector tail. Native GPU execution, GPU allocator peaks, and
representative CT throughput remain open.

## Select fiber direction candidates in norm blocks (2026-12-06 UTC)

This pass starts from main `36cebd81` and follows up on the
[candidate norm allocation review](#bound-scratch-for-fiber-candidate-norms-2026-12-06-utc).
Candidate selection now compares each block of squared norms and copies
its winners before reducing the next block. The accumulated best norm
still retains one value per voxel. Strict comparison preserves the first
candidate on a tie, and maximum still propagates NaN to the validity mask.

On the synthetic 16-by-128-by-128 float64 Hessian batch, the first
selection peaked at 2,164,272 incremental traced bytes, down from
4,261,232. The complete solve stayed near 23.1 MB on that batch.
On 131,073 strided Hessians the full peak fell from 12,651,848 to
11,603,520 bytes. All 93 indexed replay cases and both dense and tiled
direction outputs matched byte for byte. Native GPU execution, GPU
allocator peaks, and representative CT throughput remain open.

## Bound scratch for fiber cross-product candidates (2026-12-06 UTC)

This pass starts from main `013576a7` and follows up on the
[candidate selection block review](#select-fiber-direction-candidates-in-norm-blocks-2026-12-06-utc).
The later two cross products now share scratch for at most 65,536
vectors. Each block reads the Hessian component views directly and
compares both candidates in their original order. The first candidate
still writes directly into the full selected vector array.

On a synthetic 16-by-128-by-128 float64 Hessian batch, the complete
indexed solve peaked at 18,948,760 traced bytes, down from 23,072,280.
Median warm CPU time over eleven alternating trials fell from 42.78 ms
to 38.73 ms. The 131,073-matrix regression fixture stayed near 11.6 MB.
All 105 indexed comparisons and both dense and tiled outputs matched
byte for byte. Native GPU execution, GPU allocator peaks, and
representative CT throughput remain open.

## Bound the first fiber cross product and shifted diagonals (2026-12-06 UTC)

This pass starts from main `04714cc3` and follows up on the
[cross-product workspace review](#bound-scratch-for-fiber-cross-product-candidates-2026-12-06-utc).
The first cross product now uses the same 65,536-vector blocks as the
later two. Diagonal copies and shifts are also limited to the current
block. The solver retains the full selected vectors and their best
squared norms for normalization.

The updated regression reproduced a 131,073-vector first cross product
on main and passed with all three products bounded after the fix.
On a synthetic 16-by-128-by-128 float64 Hessian batch, the complete
indexed solve peaked at 14,752,808 traced bytes, down from 18,949,024.
Median warm CPU time over eleven alternating trials fell from 39.76 ms
to 34.16 ms. The 131,073-matrix strided fixture fell from 11,607,160 to
10,557,584 traced bytes. All 112 indexed replay cases and both dense and
tiled direction outputs matched byte for byte. Native GPU execution,
GPU allocator peaks, and representative CT throughput remain open.

## Normalize fiber directions in blocks (2026-12-06 UTC)

The previous pass bounded candidate selection and retained a full
batch of squared norms for normalization. The updated regression
reproduced a single normalization call over all 131,073 test vectors
on main `49794935`. Each block now normalizes its winners and writes their
validity mask before the next block is selected.
[Cross-product workspace review](#bound-the-first-fiber-cross-product-and-shifted-diagonals-2026-12-06-utc)

On a synthetic 16-by-128-by-128 float64 Hessian batch, peak traced
workspace fell from 14,753,088 to 12,917,832 bytes. Median warm CPU time
over eleven alternating trials was 35.54 ms before and 35.83 ms after.
The 131,073-matrix strided fixture fell from 10,557,552 to 9,640,169
traced bytes. All 121 indexed replay cases and both dense and tiled
direction outputs matched byte for byte. Native GPU execution, GPU
allocator peaks, and representative CT throughput remain open.

## Bound fiber direction eigenvalue selection (2026-12-06 UTC)

On main `3cbedff9`, the smallest-magnitude direction gather still formed
magnitudes and indices across the entire eigenvalue batch. The fixture
reproduced one five-row selection with a two-row block limit. Selection
now gathers signed eigenvalues in blocks and passes one complete scalar
field to the solver. [Selected-direction review](#solve-only-the-selected-direction-at-each-voxel-2026-12-04-utc)

For a synthetic 16-by-128-by-128 float64 batch with the Hessians and
eigenvalues already resident, the selection peak fell from 8,389,872 to
4,199,624 traced bytes. The complete direction call stayed near 15.02 MB.
Median warm CPU time across eleven alternating trials was 37.21 ms
before and 38.69 ms after. All 35 spectrum cases and both dense and tiled
direction outputs matched byte for byte. Native GPU execution, GPU
allocator peaks, and representative CT throughput remain open.

## Bound fiber filter spectrum ordering (2026-12-06 UTC)

On main `0683a476`, the filter still built magnitudes and sort indices
for the full spectrum. The regression reproduced a 32,768-row sort
with a 12,288-row test limit. Each block now gathers the signed values
in magnitude order and writes them back into the eigensolver's output.
[Spectrum mask review](#apply-the-fiber-spectrum-mask-without-coordinate-arrays-2026-12-06-utc)

On a synthetic 16-by-128-by-128 float64 Hessian batch, peak incremental
traced allocation after the eigenvalue solve fell from 12,786,776 to
3,352,704 bytes. Median warm Hessian-to-spectrum time over eleven
alternating trials was 60.27 ms before and 58.97 ms after. All 55
additional spectrum comparisons and the dense, tiled, and streamed
outputs of both filters matched byte for byte. Peak traced allocations
for the complete synthetic CT filters stayed within 2,821 bytes of
the baseline. Native GPU execution, GPU allocator peaks, and
representative CT throughput remain open.

## Bound fiber spectrum norm scratch (2026-12-06 UTC)

On main `70b6edf3`, both responses squared all 262,144 spectrum rows
at once in the allocation fixture. The shared Frobenius norm now
squares and reduces up to 65,536 rows at a time. Each row keeps the
same backend sum and square root. [Response workspace review](#release-fiber-response-scratch-after-each-term-2026-12-04-utc)

For the read-only synthetic 16-by-128-by-128 float64 spectrum, peak
traced allocation for the norm fell from 8,455,304 to 4,263,552 bytes.
The complete responses stayed near 8.4 MB. Median warm CPU time over
eleven alternating trials changed from 9.70 to 10.09 ms for ridges
and from 11.18 to 11.29 ms for vesselness. All 100 additional response
comparisons and the dense, tiled, and streamed outputs of both filters
matched byte for byte. Native GPU execution, GPU allocator peaks, and
representative CT throughput remain open.

## Bound fiber response scratch in blocks (2026-12-06 UTC)

On main `51017e79`, the spectrum norm was bounded and the remaining
response terms still used full-volume temporary arrays. The allocation
fixture reproduced that peak for both filters. The filters now
compute the complete response in blocks of at most 65,536 rows and
retain one scalar result per voxel.
[Spectrum norm review](#bound-fiber-spectrum-norm-scratch-2026-12-06-utc)

For a read-only synthetic 16-by-128-by-128 float64 spectrum, peak
traced allocation fell from 8,391,269 to 4,264,224 bytes for ridges
and from 8,390,400 to 4,264,056 bytes for vesselness. Median warm CPU
times over eleven alternating trials were 9.94 and 9.77 ms for
ridges and 10.94 and 11.12 ms for vesselness. All 100 additional
response comparisons and the dense, tiled, and streamed outputs of
both filters matched byte for byte. Native GPU execution, GPU
allocator peaks, and representative CT throughput remain open.

## Bound fiber eigenvalue solver scratch (2026-12-06 UTC)

On main `8d35709d`, the shared characteristic cubic still kept its
coefficient arrays for the full Hessian batch. The strided regression
reproduced an 11.71 MB traced peak across 131,584 matrices. The solver
now processes up to 65,536 matrices at a time and gathers their ascending
eigenvalues into one spectrum. [Eigensolver workspace review](#reuse-the-fiber-eigensolver-scale-buffer-2026-12-06-utc)

On a read-only synthetic 16-by-128-by-128 float64 batch, peak traced
allocation fell from 23,334,584 to 12,131,664 bytes. Median warm CPU
time over eleven alternating trials fell from 35.63 to 28.99 ms.
The separate reversed-stride batch peaked at 8,997,528 bytes, down
from 11,713,640. Peak traced allocations for dense ridge and vesselness
filtering on a synthetic CT volume fell from about 42.55 to 31.21 MB.
All 36 additional spectra, dense and tiled directions, and dense,
tiled, and streamed filter outputs matched byte for byte. Native GPU
execution, GPU allocator peaks, and representative CT throughput
remain open.

## Bound Hessian trace-mask workspace (2026-12-06 UTC)

On main `4fb0136e`, the zero-trace mask built a floating-point trace
array for the entire scaled Hessian. The test reproduced one trace
call covering 120 matrices with a 13-matrix block limit. The mask now
compares traces directly into its Boolean output in blocks of up to
65,536 matrices. [Hessian scaling review](#scale-the-hessian-in-its-existing-buffer-2026-12-03-utc)

With a read-only synthetic 16-by-128-by-128 float64 Hessian already
resident, traced mask construction peaked at 922,492 bytes, down
from 2,360,311. Median warm CPU time across eleven alternating trials
was 5.01 ms before and 5.04 ms after. Complete synthetic CT filter peaks
varied by at most 2,210 traced bytes. All 25 additional mask cases,
three full Hessian and mask cases, and the dense, tiled, and streamed
outputs of both filters matched. Native GPU execution, GPU allocator
peaks, and representative CT throughput remain open.

## Normalize only the Hessian stencil after deriving its range (2026-12-06 UTC)

On main `1e572b60`, a Hessian interior call with a derived range still
normalized every smoothed voxel before cropping the derivative stencil.
The singleton-face fixture reproduced 35,805 normalized voxels for a
112-voxel stencil. The builder now derives extrema over the full
smoothed source and uses them to normalize only the stencil.
[Supplied-range review](#normalize-only-the-hessian-stencil-when-the-range-is-known-2026-12-04-utc)

For a 32-cubed interior of a synthetic 80-cubed float32 source, the
number of normalized voxels fell from 512,000 to 46,656. In eleven
alternating warm CPU trials, median Hessian time was 8.41 ms before
and 8.13 ms after. Traced peaks were about 5.02 MB on both revisions
because the full smoothed source stays resident. All 241 additional
Hessian cases, both filters' dense, tiled, and streamed outputs, and
tiled directions and validity masks matched byte for byte. Native
GPU execution and representative CT throughput remain open.

## Bound Hessian gradient workspace (2026-12-06 UTC)

On main `8ad7bc30`, a large Hessian still evaluated each gradient over
the full smoothed stencil. The Hessian builder now writes derivative
blocks of up to 65,536 output voxels, using adjacent voxels and the
existing one-sided support at physical faces. Each block reads the
same smoothed and normalized source.
[Smoothed-stencil review](#bound-all-hessian-derivatives-to-the-smoothed-stencil-2026-12-04-utc)

On a synthetic 17-by-128-by-128 float32 volume, the largest gradient
input fell from 278,528 to 131,072 voxels. Peak traced allocation
for the dense Hessian and mask fell from 25,595,791 to 23,011,206
bytes. Gradient calls increased from 9 to 45, and warm median CPU
time across eleven alternating trials rose from 19.62 to 20.29 ms.
All 648 additional Hessian comparisons and the tested masks,
directions, and dense, tiled, and streamed filter outputs matched
byte for byte. Native GPU execution, GPU allocator peaks, and
representative CT throughput remain open.

## Bound promoted Hessian scaling workspace (2026-12-06 UTC)

On main `c0dbf309`, a scale that promoted the Hessian dtype retained
the full float64 matrix while allocating the promoted result. Large
promoted results now receive scaled blocks from at most 65,536
unscaled matrices at a time. Derivatives still round to float64 before
scaling, including with an extended-precision source.
[Hessian scaling review](#scale-the-hessian-in-its-existing-buffer-2026-12-03-utc)

On a synthetic 17-by-128-by-128 float32 volume with a NumPy long double
scale, the full Hessian and mask peaked at 47,784,198 traced bytes,
down from 61,545,827. Warm median CPU times over eleven alternating
trials were 48.77 ms before and 46.42 ms after. All 150 additional
Hessian and mask comparisons matched exactly. Promoted dense and tiled
filter outputs and default-scale streamed outputs matched too.
Native GPU execution and representative CT throughput remain open.

## Reuse promoted CT buffers during fiber smoothing (2026-12-06 UTC)

On main `6fb37c54`, the first tiled Gaussian call received a float32
copy of the input tile and allocated a second array for the output.
The integer and float16 fixtures reproduced the default output call. The
Hessian and tiled range paths now give SciPy the owned promotion
buffer as its output. [Tiled promotion review](#promote-ct-inputs-one-halo-block-at-a-time-2026-12-04-utc)

On a reversed 80-cubed uint16 volume, peak traced allocation for
promotion and smoothing fell from 4,099,343 to 2,050,872 bytes.
The tiled range pass with block size 64 fell from 2,989,906 to
1,561,780 bytes. Median warm promotion and smoothing time across
eleven alternating trials was 11.37 ms before and 11.14 ms after.
All 45 smoothing and range cases, 180 Hessian cases, and the
tested filter and direction outputs matched. Complete synthetic
filter peaks stayed within 2,256 bytes of baseline. Native GPU
execution and representative CT throughput remain open.

## Reuse promoted buffers in the streamed CPU fiber range (2026-12-06 UTC)

On main `17880fd5`, the streamed CPU range pass still promoted a CT
tile before requesting a separate Gaussian output. The new read-only
uint16 and float16 fixtures reproduced the default output call. The
built-in CPU transfer now leaves promotion to the shared smoother,
which can reuse its float32 copy. Custom transfers still receive
promoted CT. [In-memory smoothing review](#reuse-promoted-ct-buffers-during-fiber-smoothing-2026-12-06-utc)

For the first range tile of a reversed 80-cubed synthetic uint16 input
with block size 64, peak traced allocation fell from 2,990,602 to
1,497,512 bytes. Median warm time over eleven alternating CPU trials
was 8.11 ms before and 7.36 ms after. All 20 CPU output comparisons
and both custom-transfer comparisons matched byte for byte. Complete
streamed filter peaks stayed within 502 traced bytes of baseline.
Representative CT throughput, process RSS, and native GPU validation
remain open.

## Defer dense CPU fiber volume promotion to smoothing (2026-12-06 UTC)

On main `3619e398`, the dense CPU CLI passed a promoted volume into
the detector and retained that float32 array throughout filtering.
The updated lifetime regression reproduced early promotion with both
uint16 and float16 NPY inputs. The dense CPU path now passes the
validated mapping in its original dtype so the shared smoother can
own and reuse the promotion buffer. Dense GPU transfers still promote
on the host. [Dense input lifetime review](#release-dense-fiber-input-and-response-after-their-last-use-2026-12-04-utc)

For a synthetic 80-cubed uint16 NPY input, complete dense CLI peak
traced allocation fell from 57,438,549 to 55,390,033 bytes for ridges
and from 57,437,169 to 55,388,791 bytes for vesselness. All 40 CPU
and automatic CPU fallback NPY comparisons and both preview PNGs
matched byte for byte. Warm ridge CLI median time varied between runs
and was 157.92 ms before and 155.17 ms after in the isolated replay.
Representative throughput, process RSS, and native GPU validation
remain open.

## Defer streamed CPU score tile promotion to smoothing (2026-12-06 UTC)

On main `e15109bf`, the streamed CPU scorer still held a float32
copy of the CT tile throughout scoring. The new regression reproduced
the early copy for read-only uint16 and float16 inputs. The built-in
CPU path now passes the source tile in its original dtype so the shared
smoother owns its promotion buffer. Custom transfers still receive
promoted CT. [Streamed score tile review](#release-streamed-ct-tiles-before-returning-scores-to-host-2026-12-04-utc)

On a reversed synthetic 80-cubed uint16 input with block size 64,
complete streamed peak traced allocations fell from 32,892,678 to
31,271,628 bytes for ridges and from 32,892,414 to 31,271,405 bytes for
vesselness. Across eleven alternating warm CPU runs, median ridge
filter time was 174.36 ms before and 172.81 ms after. Both measured
outputs, 20 additional CPU cases, and both custom-transfer cases
matched byte for byte. Representative CT throughput, process RSS,
and native GPU validation remain open.

## Normalize wide finite fiber ranges without overflow (2026-12-06 UTC)

On main `6bfc0810`, finite CT extrema admitted by validation could
span more than the working dtype could represent. With zero Gaussian
scale, the float32 and float64 fixtures produced NaN Hessians from
finite values. Normalization now halves the values and extrema before
subtracting when the span exceeds the dtype limit, using the existing
in-place buffer. [Finite CT validation](#validate-fiber-volumes-without-a-full-voxel-mask-2026-12-04-utc)

The wide-range fixtures matched their rescaled references for Hessians,
masks and dense and tiled ridge scores. Wide float32 plateaus also
produced finite, matching dense, tiled and streamed scores at the
default Gaussian scale. In 60 ordinary-input comparisons, Hessians,
masks and both filter scores matched main byte for byte. Positive-scale
SciPy smoothing can overflow before normalization on float64 plateaus
near the dtype limit. That smoothing case and native GPU validation
remain open.

## Avoid SciPy Gaussian overflow on extreme float64 CT (2026-12-06 UTC)

On main `ad91aef0`, dense ridge filtering produced NaNs from finite
float64 plateaus at the default Gaussian scale. SciPy can add symmetric
samples before applying their weights, so these additions can overflow.
The CPU smoother now scales extreme float64 input by a quarter in a
private workspace, smooths it in place, and restores the original units
within the finite dtype bounds. The streamed range pass uses that same
smoother with either the built-in transfer or a custom CPU copy.
[Normalization overflow review](#normalize-wide-finite-fiber-ranges-without-overflow-2026-12-06-utc)

All 48 extreme dense, tiled and streamed comparisons matched their
rescaled references, including reversed inputs, both byte orders, and
constant plateaus at either dtype endpoint. The 60 ordinary-input
comparisons matched baseline bytes for Hessians, masks and scores.
Median warm smoothing time for an ordinary 80-cubed float64 input was
11.63 ms before and 11.72 ms after across eleven alternating trials.
Native GPU validation and representative CT throughput remain open.

## Bound local artifact staging prefixes in filesystem bytes (2026-12-06 UTC)

On main `49767977`, staging a 255-byte directory name or a 254-byte
multibyte JSON name failed with `ENAMETOOLONG` while creating the temporary
path. The default directory prefix used the full name. The file prefix
limited the number of characters. Both now keep up to 64 filesystem
bytes of the recognizable name, cutting at a character boundary.
[Proofreader mask staging review](#prepare-the-regional-proofreader-mask-before-publication-2026-11-25-utc)

The regression fixtures publish at the exact requested paths and check
staging cleanup. The existing short-name, file-mode, and replacement
rollback checks also pass. The candidate crop command produced matching
voxel digests at short, long ASCII, and long multibyte directory names.
Explicit caller prefixes take precedence. Native Windows and network
filesystem coverage remain open.

## Bound fiber CLI staging prefixes for long artifact names (2026-12-06 UTC)

On main `7837c505`, the fiber CLI used the full destination basename
when staging a response or preview. A 255-byte ASCII NPY name and a
253-byte multibyte PNG name each failed with `ENAMETOOLONG` in dense
and tiled modes. The CLI now uses the shared filesystem-byte limit for
its temporary prefixes while preparing both artifacts before publication.
[Shared staging prefix review](#bound-local-artifact-staging-prefixes-in-filesystem-bytes-2026-12-06-utc)

The four CLI cases publish at the requested paths and leave no staging
entries. A separate replay compared short and long destinations for both
filters in dense and tiled modes. All four NPY and PNG pairs matched byte
for byte. Native Windows and network filesystem coverage remain open.

## Bound patch dataset staging directory names (2026-12-06 UTC)

On main `69a149c9`, the filtered and STRIPMATCH builders failed at
temporary directory creation for valid 255-byte ASCII and multibyte
destination names. Their shared publisher now uses a short fixed prefix
for the sibling workspace. [Patch dataset publication review](DESIGN_ARCHITECTURE_REVIEW_2026-10-28_PATCH_DATASETS.md)

Both commands now publish the selection manifest at the requested path.
The Linux regressions exercise both commands from a separate working
directory and check workspace cleanup after success and rejected input
drift. Real corpus rebuilds and network filesystem behavior remain open.
The worklist publisher and tracing-context builders still derive their
temporary names from the full destination basename.

## Bound legacy worklist staging prefixes (2026-12-07 UTC)

On main `c4d9fd27`, the worklist command failed at temporary directory
creation for a 255-byte ASCII JSON name or a 255-byte multibyte TSV name.
The pair publisher now uses the shared filesystem-byte limit for its
recognizable staging prefixes. [Worklist publication review](DESIGN_ARCHITECTURE_REVIEW_2026-10-28_WORKLISTS.md)

Both long-name cases replace the pair at the requested paths, preserve
its file modes, and clean up the staging workspaces. The existing rollback
tests cover restoring both prior files and retaining backups when rollback
fails. The tracing-context builders remain open for the same filename
review. Network filesystem coverage remains open.

## Bound tracing-context staging prefixes (2026-12-07 UTC)

On main `023f1793`, the tracing-context TIFF and both CT-context Zarr
writers failed while creating a staging path for a 255-byte destination
basename. They now use the shared bounded prefix for sibling staging.
[Worklist staging review](#bound-legacy-worklist-staging-prefixes-2026-12-07-utc)

The three synthetic fixtures read back the expected voxels and check for
leftover staging entries. The existing preparation and resume tests
exercise ordinary names and output modes. Registered GPU runs and network
filesystems remain outside this validation. The cube-pitch resampler
still derives temporary names from the full destination basename.

## Bound cube-pitch resampler staging prefixes (2026-12-07 UTC)

On main `8ba53b15`, the resampler failed at staging for a 255-byte
multibyte CT directory name or a 255-byte ASCII probability filename.
Both writers now use fixed prefixes for temporary paths beside their
destinations. The copied script continues to run with its existing
dependencies. [Tracing-context staging review](#bound-tracing-context-staging-prefixes-2026-12-07-utc)

The synthetic cases check decoded values, staging cleanup, and resume at
the exact requested paths. Work directories with frozen script copies
still require their matching checkout. Registered GPU runs and network
filesystem coverage remain open. The tracer presence builder also
derives its temporary name from the full destination basename.

## Bound the tracer presence staging prefix (2026-12-07 UTC)

On main `7ad8903b`, the presence writer failed while creating a
temporary directory for either a 255-byte ASCII or multibyte destination
name. It now uses a fixed prefix for its private sibling workspace.
[Cube-pitch staging review](#bound-cube-pitch-resampler-staging-prefixes-2026-12-07-utc)

The synthetic cases read the complete level at the requested path and
verify existing-destination refusal and staging cleanup. The copied
script keeps its existing dependencies. Frozen work directories require
their corresponding checkout. Registered GPU runs and network filesystem
behavior remain open. The fiber provenance writer still derives its
temporary prefix from the full destination basename.

## Bound fiber provenance staging prefixes (2026-12-07 UTC)

On main `f967f45d`, `bench_cli score` failed at temporary file creation
for a valid 255-byte multibyte JSON basename. A 255-byte ASCII name also
failed before the writer could reject an unencodable value. The shared
JSON and binary writer now uses the bounded staging prefix.
[Tracer presence staging review](#bound-the-tracer-presence-staging-prefix-2026-12-07-utc)

The fixtures check the expected score report, the prior report after an
encoding failure, and staging cleanup. The Villa seed-heading rerun
report still uses its full destination basename as the staging prefix.
Network filesystem coverage remains open.

## Bound Villa seed-heading report staging prefixes (2026-12-07 UTC)

On main `3fa8c2ae`, the comparison failed at temporary file creation
for a valid 255-byte multibyte `--out` name. A 255-byte ASCII name also
failed before the concurrent-destination check. The publisher now uses
the shared byte limit for sibling staging.
[Fiber provenance staging review](#bound-fiber-provenance-staging-prefixes-2026-12-07-utc)

Synthetic comparison fixtures verify the report and temporary-file
cleanup. The existing no-overwrite check retains a record published by
another writer, including at the long ASCII path. Real comparison inputs
and network filesystem behavior remain outside this validation. Fragment
conversion still derives its staging and backup names from the full ID.

## Bound fragment conversion staging and backup names (2026-12-07 UTC)

On main `60935002`, 241-byte ASCII and multibyte fragment IDs fit their
final directory and label paths. Conversion made a 251-byte workspace
but then failed checking its 260-byte backup path with `ENAMETOOLONG`,
leaving the workspace behind. The shared byte-limited prefix now leaves
room for the recovery suffix. [Seed-heading staging review](#bound-villa-seed-heading-report-staging-prefixes-2026-12-07-utc)

The long-ID fixtures check initial publication, replacement, rollback,
and recovery retention if rollback itself fails. The original payload
names and the two sibling renames are retained. Network filesystem
coverage remains open. The new-file publisher still appends the full
destination suffix to its temporary filename.

## Preserve long suffixes during new-file staging (2026-12-07 UTC)

On main `1ec9e53a`, the scan-quality CLI could not publish a report at a
valid 255-byte name with a long multibyte suffix. Adding the temporary
prefix and random token produced a basename the filesystem refused. If
the direct staging name is too long, the publisher keeps the destination
basename inside a short private workspace in the same parent directory.
[Fragment staging review](#bound-fragment-conversion-staging-and-backup-names-2026-12-07-utc)

The fixtures exercise the CLI report, exact suffix preservation, cleanup
after an interrupted write, and refusal when a destination appears.
Ordinary suffixes still use sibling staging files. Native Windows and
network filesystem behavior remain open.

## Validate proofreader receipt inputs before hashing (2026-12-07 UTC)

On main `2bd71509`, each of three recorded launch fixtures hashed five
source files before rejecting an out-of-range label value or fill.
Receipt preparation now inventories both stores, validates the arrays,
then hashes the inventoried files and rechecks both sources before
serializing the receipt. [Recorded label fill review](#reject-known-out-of-range-proofreader-fill-before-voxel-reads-2026-12-01-utc)

The rejected fixtures now make zero encoded-source hash reads. The valid
fixtures still hash every inventoried file, including noncanonical chunk
names, and source-change checks retain their rejection behavior.
Representative real-scroll timing, process RSS, and GUI behavior remain open.

## Defer proofreader file ordering until hashing (2026-12-07 UTC)

On main `6bccb584`, receipt preparation sorted both inventories before
validating the arrays. The bounded inventory now collects filenames in
walk order. The hash step sorts each list in the existing path component
order after validation passes.
[Receipt preflight review](#validate-proofreader-receipt-inputs-before-hashing-2026-12-07-utc)

On a slash-key fixture with 2,051 encoded source files, a rejected label
fill went from 2,051 sort keys to zero. The valid case prepared the same
number of keys after validation and produced identical receipt bytes.
The inventory and pending directory queue still scale with source size.
Representative real-scroll timing, process RSS, and GUI behavior remain open.

## Build proofreader filename lists only when hashing (2026-12-07 UTC)

On main `94c8a4e5`, receipt validation retained both the captured path
states and separate filename lists for CT and labels. Validation now
uses the states and size totals only. After validation, the hash step
builds and sorts a filename list for one source at a time.
[Receipt ordering review](#defer-proofreader-file-ordering-until-hashing-2026-12-07-utc)

A sparse synthetic pair with 40,004 files held 346,032 bytes of filename
list storage at validation on main and zero after this change. Both
versions captured 40,006 path states. The rejected case hashed no
files, and the valid receipt matched byte for byte. These counts cover
the lists only. Representative real-scroll timing, process RSS, and GUI
behavior remain open.

## Bound the Tifxyz mesh staging prefix (2026-12-07 UTC)

On main `917a177d`, the standalone sampler used the full destination
basename in its temporary-directory prefix. A valid 255-byte ASCII or
multibyte destination failed with `ENAMETOOLONG` before publication.
The sampler now uses a short fixed prefix beside the destination.
[Staging-name review](#bound-local-artifact-staging-prefixes-in-filesystem-bytes-2026-12-06-utc)
and [mesh preparation review](DESIGN_ARCHITECTURE_REVIEW_2026-10-11_MESH_PREPARATION.md).

The copied-script fixtures publish at the requested paths and check
staging cleanup. A synthetic replay matched all four TIFF digests,
metadata other than derivative UUIDs, and output modes across short
and long names. Workspace directories containing frozen copies still
use their pinned sampler. Network filesystems and native Windows remain
unverified.

## Bound training checkpoint staging prefixes (2026-12-07 UTC)

On main `ad687257`, the training checkpoint writer used the full
destination basename in a temporary file. Experiment outputs with
255-byte ASCII or multibyte basenames failed with `ENAMETOOLONG`
before saving. The writer now uses the shared filesystem-byte limit
for the temporary prefix.
[Staging-name review](#bound-local-artifact-staging-prefixes-in-filesystem-bytes-2026-12-06-utc)
and [cycle checkpoint review](DESIGN_ARCHITECTURE_REVIEW_2026-10-14_CYCLE_CHECKPOINTS.md).

The experiment fixtures create and replace readable checkpoints at the
requested paths and check for leftover files and untouched loop state.
The existing tests cover interrupted saves and new and replacement file
modes. Native Windows, network filesystems, and real training runs
remain outside this validation.

## Bound ranked-inference manifest staging prefixes (2026-12-07 UTC)

On main `ade1e662`, the ranked-inference planner added a temporary
prefix and random token to the full manifest basename. A dry run with a
valid 255-byte ASCII or multibyte `--manifest` basename failed with
`ENAMETOOLONG`. The manifest writer now uses the shared filesystem-byte
limit for its temporary prefix.
[Staging-name review](#bound-local-artifact-staging-prefixes-in-filesystem-bytes-2026-12-06-utc)

The CLI fixtures check that the dry run publishes the planned command
at the requested path and leaves no other artifacts in the working
directory. Existing regressions cover shell quoting, prior manifest
permissions, failed replacement, and input or output collisions.
Network filesystems, native Windows, and live inference remain
outside this validation.

## Bound SOTA fragment staging prefixes (2026-12-07 UTC)

On main `fc913b52`, label-free SOTA fragments with a 246-byte ID had
a valid 255-byte mask filename. The temporary directory used the full
ID plus ten bytes and failed with `ENAMETOOLONG` before writing. The
shared SOTA fragment writer now uses a short fixed staging prefix.
[Staging-name review](#bound-local-artifact-staging-prefixes-in-filesystem-bytes-2026-12-06-utc)
and [fragment publication review](DESIGN_ARCHITECTURE_REVIEW_2026-10-05_SURFACE_RENDERER.md).

The ASCII and multibyte fixtures publish at the requested paths, retain
the layer and mask names, and leave no staging entries. All 27 payload
digests matched the short-ID artifact in the synthetic replay.
Existing regressions cover interrupted writes and staged-output changes.
The names of final fragment files still determine the usable ID length
when a label or provenance is supplied. Network filesystems and native
Windows remain unverified.

## Share parent prefixes in proofreader directory walks (2026-12-07 UTC)

On main `2a37c44d`, the source walk queued a full relative name for each
pending subdirectory. It now stores sibling basenames beside a shared
parent prefix and joins each name when visiting the directory.
[Relative directory queue review](#queue-relative-directories-in-proofreader-source-walks-2026-12-05-utc)

With 12,000 directories under a shared 146-byte prefix and the original
inventory resident, peak incremental traced allocations during recheck
fell from 2,511,560 to 1,012,457 bytes. The flat fixture stayed near
759,000 bytes. Median warm recheck time over nine alternating runs went
from 142.07 to 136.20 ms on the nested fixture and from 121.76 to
124.11 ms on the flat fixture. Inventories, tree digests, and detection
of changed files matched on both fixtures. The queue still retains one
basename per pending directory. Real-scroll throughput, process RSS,
and native Windows remain unverified.

## Retain only selected ranked candidates during planning (2026-12-07 UTC)

On main `06526327`, the ranked planner built a dictionary for every
parsed candidate before filtering local sources or applying `--limit`.
The shared parser now builds dictionaries only for the selected rows.
Every record still counts toward the full-table limit and undergoes
the same TSV syntax and column-width checks.
[Worklist table review](DESIGN_ARCHITECTURE_REVIEW_2026-10-28_WORKLISTS.md)

A synthetic 100,000-record, 7,788,955-byte TSV produced eight identical
commands on both revisions. Peak traced Python allocations during
planning fell from 113,291,201 to 46,758,077 bytes. The bounded source
capture and decoded text remain resident during parsing. Tests cover
the local-source filter, blank records, and malformed rows beyond the
selected prefix. Process RSS and live inference remain unverified.

## Parse ranked TSVs from captured bytes (2026-12-07 UTC)

On main `50230387`, the ranked planner decoded the entire captured
table again before passing it to the CSV reader. The planner now reads
TSV records through a text stream over the captured bytes, preserving
UTF-8 BOM handling and line endings in quoted fields.
[Ranked row selection review](#retain-only-selected-ranked-candidates-during-planning-2026-12-07-utc)

The same synthetic 100,000-record, 7,788,955-byte TSV produced eight
identical commands. Peak traced Python allocations during planning
fell from 46,758,085 to 15,578,601 bytes. The raw bytes stay resident,
and capture still validates the full UTF-8 input before parsing.
Process RSS and live inference remain unverified.

## Validate UTF-8 snapshots in chunks (2026-12-07 UTC)

On main `22274276`, snapshot capture allocated a decoded copy of the
whole file to validate its encoding. Validation now feeds the decoder
64 KiB blocks and discards each block's decoded text. The decoder checks
sequences that cross block boundaries
and rejects incomplete sequences at EOF. Invalid input still takes the
full decode path to preserve its error and byte position.
[Ranked table streaming review](#parse-ranked-tsvs-from-captured-bytes-2026-12-07-utc)

On a 2,097,155-byte fixture with a four-byte character across a block
boundary, peak traced Python allocations fell from 12,583,790 to
2,360,005 bytes. A 16 MiB ASCII fixture went from 33,555,103 to
16,908,816 bytes, and a 16 MiB fixture with a BOM and a final four-byte
character went from 100,664,154 to 17,171,010 bytes. Source digests
matched in all three cases. The captured bytes stay resident, and
callers that request the full text still allocate it. Process RSS and
real-source throughput remain unverified.

## Parse experiment results from captured TSV bytes (2026-12-07 UTC)

On main `c363f1a3`, the experiment report reader decoded the whole
captured results TSV before parsing it. It now reads TSV records from
a UTF-8 text stream over the captured bytes. BOM handling, LF-based
source line numbers, and strict validation across the full table are
preserved. [Snapshot validation review](#validate-utf-8-snapshots-in-chunks-2026-12-07-utc)

A synthetic 10,000-record, 10,570,066-byte fixture produced identical
source bytes and report manifests. Peak traced allocations for the
last 50 rows fell from 95,131,319 to 14,130,562 bytes. Reading all rows
went from 95,131,375 to 14,277,777 bytes. The report still retains the
raw capture and builds a record for every row before applying
`--last-rows`. Process RSS and throughput on real journals remain
unverified.

## Retain only the requested experiment report rows (2026-12-07 UTC)

On main `f10268b1`, the experiment report reader kept every parsed row
until it applied `--last-rows`. It now retains the most recent rows in
source order as it parses, then sorts that window by timestamp. A
separate source-row count enforces the full-table limit. Every row
still undergoes the same validation, and the manifest retains the
requested window size even when it exceeds the table.
[Results TSV streaming review](#parse-experiment-results-from-captured-tsv-bytes-2026-12-07-utc)

For the last 50 rows of two synthetic 10,000-record tables, peak live
`Record` objects fell from 10,000 to 51, including the incoming record.
Peak traced Python allocations fell from 3,920,232 to 612,900 bytes
on the compact table and from 14,130,332 to 10,832,833 bytes on the
table with long configuration fields. The selected and full-table
manifests matched on both revisions. Raw source capture remains part
of report provenance. Process RSS and real-journal throughput remain
unverified.

## Parse fiber candidates from captured TSV bytes (2026-12-07 UTC)

On main `cc495cc4`, the fiber-label candidate reader decoded the full
captured TSV before selecting its leading rows. It now reads through
a UTF-8 text stream over the captured bytes. The dry-run fixture
checks BOM handling, quoted carriage returns and newlines, the
selected geometry, and the digest of the original bytes.
[Snapshot validation review](#validate-utf-8-snapshots-in-chunks-2026-12-07-utc)

Both synthetic 100,000-row tables produced eight identical candidates
and matching source digests. Peak traced Python allocations fell from
64,134,419 to 10,820,541 bytes on the ASCII table and from 96,201,338 to
11,148,285 bytes on the multibyte table. The full capture still supplies
the digest and goes through UTF-8 validation. Process RSS and
real-table throughput remain unverified.

## Select daily report notebook excerpts while streaming (2026-12-07 UTC)

On main `846986ba`, daily-report notebook selection decoded the entire
capture and kept every line and dated heading before choosing one
section. The reader now scans a UTF-8 stream over the captured bytes
and keeps only the latest dated section found so far. A later heading
wins a date tie, every dated heading is checked, and the excerpt ends
at the next level-two heading.
[Snapshot validation review](#validate-utf-8-snapshots-in-chunks-2026-12-07-utc)

A synthetic 1,852,262-byte notebook with many older sections reduced
peak traced Python allocations from 13,340,587 to 2,114,945 bytes.
A 50,064-byte checked-in notebook went from 244,914 to 200,806 bytes.
The excerpts, source bytes, and digests matched on both fixtures,
on a long winning section, and on 100 mixed-line-ending cases.
The winning section is still retained until its excerpt is cut.
Process RSS and end-to-end report timing remain unmeasured.

## Bound retained text for daily report notebook excerpts (2026-12-07 UTC)

On main `c92637c2`, the notebook reader retained the entire winning
section and joined it before enforcing the excerpt limit. It now
keeps the excerpt prefix and checks for non-whitespace beyond it.
The full heading remains in the manifest, and the scan still checks
later dates and replaces the selection on a tie.
[Notebook streaming review](#select-daily-report-notebook-excerpts-while-streaming-2026-12-07-utc)

On the synthetic 1,896,055-byte notebook with a long winning section,
peak traced Python allocations fell from 7,038,986 to 2,158,762 bytes.
The excerpt and exact source bytes matched on both synthetic notebooks,
the checked-in notebook, and 300 line-ending and cutoff cases. The
source capture, full heading, and current decoded line still occupy
memory. Process RSS and end-to-end report timing remain unmeasured.

## Bound memory during text snapshot copy verification (2026-12-07 UTC)

On main `38162960`, report and worklist bundles read the entire staged
source copy into memory while keeping the original capture. Copy
verification now compares 1 MiB blocks and checks for a trailing byte.
It still refuses a short, changed, or extended copy before returning
the source artifact record.
[Bounded file capture review](#reuse-the-bounded-file-capture-buffer-2026-12-02-utc)

On a synthetic 16 MiB source, peak traced Python allocations after
capture fell from 16,782,004 to 2,102,348 bytes. The 8 MiB plus 17-byte,
4 KiB, and empty inputs also produced identical staged bytes and
SHA-256 records. Original-source rechecks still make a fresh capture.
Whole-process RSS and end-to-end bundle timing remain unmeasured.

## Bound memory during text snapshot source rechecks (2026-12-07 UTC)

On main `530f876b`, a successful original-source recheck allocated
another full capture before comparing its bytes. Rechecks now compare
1 MiB blocks inside the existing bounded descriptor checks. A mismatch
captures the current bytes on the same descriptor so malformed UTF-8
still reports its original diagnostic and byte positions.
[Staged snapshot verification review](#bound-memory-during-text-snapshot-copy-verification-2026-12-07-utc)

On a synthetic 16 MiB source, peak traced allocations after capture
fell from 16,908,823 to 2,103,418 bytes. Empty, 4 KiB, and partial-block
fixtures retained matching provenance and rejected changes. The tests
also cover descriptor changes while the bytes still match. The failure
path can allocate a complete bounded capture for the diagnostic.
Whole-process RSS and bundle timing remain unmeasured.

## Bound memory when rechecking changed UTF-8 snapshots (2026-12-07 UTC)

On main `05a16113`, a changed source was read into a second complete
capture before the recheck could reject it. The recheck now validates
changed bytes in 64 KiB blocks from the same bounded descriptor.
Malformed UTF-8 still uses a full capture to reproduce the original
error and byte offsets after the descriptor checks.
[Source recheck review](#bound-memory-during-text-snapshot-source-rechecks-2026-12-07-utc)

For a synthetic 16 MiB source, peak traced allocations fell from
16,908,603 to 2,103,924 bytes with a same-size change late in the file,
and from 16,908,604 to 138,032 bytes with an appended byte. Both
revisions rejected the same changes and returned matching Unicode
diagnostics for a malformed replacement. The tests also cover a
character across a block boundary and a descriptor change on a
malformed source. Whole-process RSS and real bundle timing remain
unmeasured.

## Reuse one buffer for text snapshot comparisons (2026-12-07 UTC)

On main `37ed54a7`, comparing a multiblock snapshot held a new read and
a slice of the expected bytes. Staged-copy verification and source
rechecks now use the shared read buffer and compare each block directly
against the captured bytes. They still check through the expected size
plus one byte to detect a short or extended source.
[Capture buffer review](#reuse-the-bounded-file-capture-buffer-2026-12-02-utc)

On a synthetic 16 MiB source, peak traced allocations after capture
fell from 2,103,922 to 1,056,285 bytes during source recheck and from
2,102,471 to 1,054,833 bytes during copy and readback. Empty, 4 KiB,
exact-block, and partial-block fixtures matched their captured bytes,
staged artifacts, and digests. A 1 MiB input still uses about one block
of scratch. Whole-process RSS and real bundle timing remain unmeasured.

## Bound decoding of long daily report notebook lines (2026-12-08 UTC)

On main `45dc7f11`, a single long notebook body line was decoded in
full before the 2,000-character excerpt limit was applied. The reader
now finds line boundaries in the validated UTF-8 capture. It decodes
body lines in blocks of up to 64 KiB and keeps scanning whitespace
after the excerpt cutoff. Heading text, line separators, and captured
provenance retain their existing behavior.
[Notebook excerpt review](#bound-retained-text-for-daily-report-notebook-excerpts-2026-12-07-utc)

For a 1,843,232-byte notebook with a single content line, peak traced
allocations fell from 16,607,411 to 2,302,976 bytes. A long Unicode
whitespace fixture fell from 4,321,571 to 2,221,788 bytes. The excerpts
and captures matched on both fixtures, the checked-in notebook, and
500 mixed-separator and cutoff cases. Median warm reader time was
0.53 to 0.68 ms on the checked-in notebook and 9.05 to 29.40 ms on the
long whitespace fixture. Full headings and source bytes remain
resident. Whole-process RSS and end-to-end bundle timing remain open.

## Defer decoding full daily report notebook headings (2026-12-08 UTC)

On main `78092f89`, the notebook reader decoded every level-two
heading before deciding whether it could appear in the report. It
now checks the date in a bounded prefix and retains byte offsets for
the latest heading. The reader decodes the full selected heading for
the manifest and the full invalid heading for the existing error.
[Notebook line decoding review](#bound-decoding-of-long-daily-report-notebook-lines-2026-12-08-utc)

For a 1,536,069-byte notebook containing a long heading superseded
by a later date tie, peak traced allocations fell from 10,754,681 to
1,995,813 bytes. Long undated and older headings showed similar
reductions. The captures, headings, excerpts, and diagnostic errors
matched on the synthetic fixtures, checked-in notebook, and 500
mixed-separator and cutoff cases. A long selected heading and the
complete source capture still occupy memory. Whole-process RSS and
end-to-end bundle timing remain unmeasured.

## Limit mixed notebook separator searches to local blocks (2026-12-08 UTC)

On main `fe4fb39d`, a single uncommon separator sent the full notebook
capture through the mixed-separator regex. The reader now selects a
separator pattern per 64 KiB block. Two bytes of lookahead preserve
CRLF pairs and UTF-8 separators across block edges.
[Notebook line decoding review](#bound-decoding-of-long-daily-report-notebook-lines-2026-12-08-utc)

Median warm reader time on the 1,843,253-byte Unicode whitespace
fixture fell from 29.08 to 15.62 ms. The many-line fixture with one
CRLF fell from 15.15 to 11.58 ms. The dense mixed, all-CRLF, and
checked-in fixtures were close to baseline. Peak traced allocations
on the whitespace fixture stayed near 2.22 MB. Excerpts and captures
matched on all six fixtures and 500 mixed-separator and excerpt-cutoff
cases with varied scan boundaries. Whole-process RSS and end-to-end
bundle timing remain unmeasured.

## Decode full notebook headings from the source capture (2026-12-08 UTC)

On main `ff63c7cd`, decoding a complete heading copied its encoded
bytes before producing text. The reader now decodes the selected
heading and invalid-date diagnostic from views into the capture.
[Heading selection review](#defer-decoding-full-daily-report-notebook-headings-2026-12-08-utc)

On a 1,536,043-byte notebook with a long ASCII heading, peak traced
allocations fell from 4,610,964 to 3,075,274 bytes. The long BMP and
astral fixtures each saved about 1.54 MB. The invalid-date fixture had
a matching diagnostic and peak because the error message also needs
the full heading text. The captured bytes, selected headings, and
excerpts matched on all fixtures and 500 mixed-separator and cutoff
cases. A full selected heading and source capture still occupy memory.
Whole-process RSS and end-to-end bundle timing remain unmeasured.

## Measure daily report bundle time and process memory (2026-12-08 UTC)

The earlier report reviews measured Python allocations around source
handling. This replay runs the complete daily report command at
`222742765465441debe6b416db5d5c554905acc4` before the snapshot changes
and at `797b57791a58c19adcb612a8290a249cd716837f` after them. Both use
`--last-rows 50`, the same sources and fresh output directories.
[Notebook heading review](#decode-full-notebook-headings-from-the-source-capture-2026-12-08-utc)

| Inputs | Wall time before | Wall time after | Peak RSS before | Peak RSS after |
| --- | ---: | ---: | ---: | ---: |
| Checked-in 19-row synthetic journal and 50,064-byte lab notebook | 1.407 s | 1.445 s | 135,956 KiB | 135,836 KiB |
| Generated 10,000-row, 16,400,061-byte journal and 1,843,259-byte notebook | 1.909 s | 1.675 s | 248,368 KiB | 153,936 KiB |

Each median uses seven alternating runs per revision after one warm-up
per revision and fixture. Each run starts a fresh Linux Python 3.11.16
process and includes import, capture, chart and PDF generation, and
publication. Peak RSS comes from `getrusage(RUSAGE_SELF)`. Both
revisions used Matplotlib 3.10.9, fpdf2 2.8.8, and NumPy 2.2.6.
The near-limit synthetic journal used a 1,600-character config field
per row and an astral character in its final row. The synthetic
notebook put a long Unicode whitespace line before the next heading.
[Checked-in journal](../reports/results_synthetic_backup.tsv) and [lab notebook](LAB_NOTEBOOK.md)

Every output matched its recorded size and SHA-256. Both revisions
produced exact source copies, identical PNG hashes, and matching
manifest and extracted PDF text after removing generated timestamps
and omitting SVG and PDF artifact records from cross-run comparison.
The near-limit fixture measured about 92 MiB less process peak RSS.
Timings varied across trials. Representative live journals, other
hosts, and network storage remain unmeasured.

## Recheck volume benchmark source metadata after reads (2026-12-08 UTC)

On main `c6370c91`, the local benchmark published after a stored
region's fill value or memory order changed during timing. Both open
readers still returned the same payload using their cached metadata.
Retargeting a group's level-zero link during timing also left a report
naming the old array. The benchmark now resolves the input and reopens
the selected metadata outside the measured reads. It refuses a report
if either resolved path or the compared settings differ.
[Initial metadata comparison](#validate-both-volume-benchmark-opens-before-timing-reads-2026-12-02-utc)

Three synthetic cases reproduced publication on main and now fail
without stdout or an output file. Stable 64³ regions from dot-key
C-order and slash-key Fortran-order arrays retain the same payload
digest, report fields, and sample counts. Changes restored before
the recheck, whole-source integrity, and representative storage
throughput remain outside this validation.

## Recheck the measured volume benchmark region before reporting (2026-12-12 UTC)

On main `a43c7ef0`, changing the selected Zarr voxels immediately after
the final timed read returned its array still produced a successful report.
All eight timed reads agreed, and the paths and decoding settings still
matched at the [metadata recheck](#recheck-volume-benchmark-source-metadata-after-reads-2026-12-08-utc).
The benchmark now checks the selected region once more using the reopened
array. It applies the same shape, dtype and SHA-256 checks outside the
timing samples and refuses to publish on a mismatch.

The regression changes one measured chunk without changing its metadata.
The balanced timing fixture includes the additional untimed read and keeps
both readers' timing and initialization samples unchanged. Changes between
reads, whole-source integrity and representative storage throughput remain
open. [Volume benchmark scope](LOCAL_VOLUME_READS.md#comparable-repeated-read-timings)

## Keep Make cleanup inside the project (2026-12-12 UTC)

On main `58e52840`, `make -n clean-cache` still targeted the two shared
logs identified in the [cleanup review](DESIGN_ARCHITECTURE_REVIEW_2026-10-21_MAKE_CLEAN.md).
Both targets now leave those logs alone. The cache searches skip the
top-level `.git`, `.venv` and `villa` trees and propagate errors.
A temporary fixture checks both cache types in project and excluded
directories. Custom environment locations remain outside the exclusion
list. Archiving the tracked `run.log.old` remains a separate decision.

## Integrated project review (2026-12-12 UTC)

Base `6428d3f0` includes the earlier Make cleanup. This pass integrated
the four outstanding local fixes from the earlier review and checked
the additional cases below. No research results were regenerated.

### Reproduced failures and fixes

| Area | Evidence and change |
| --- | --- |
| Ink ablation | With `--batch -1` the loop skipped inference and saved uninitialized predictions. A side of 257 silently dropped the last pixel. [The runner](../scripts/run_ink_ablation.py) now checks the requested region before loading models, checks each read, and rejects broadcastable, nonfinite or incorrectly shaped logits. [Tests](../tests/test_ink_ablation.py) use synthetic volumes and lightweight models. |
| Labels and checkpoints | A fragment or root containing `[1]` returned the all-zero label from the sibling ending in `1` despite a valid all-white local label. The [detector](../src/vesuvius_autoresearch/detector/data.py), tracing launcher and arm and report audits treat directory components literally. Snapshot discovery also handles watcher paths containing spaces and continues to exclude unlogged later snapshots. |
| Training controls | An ablation with zero seeds wrote an empty CSV over an existing result. Invalid counts now stop before output creation. Dry runs leave output directories alone. The two [feasibility probes](../tests/test_overfit_probe.py) now resolve their module imports, reject invalid counts and accept a filename such as `curve.csv` without trying to create an empty directory name. |
| Probe step counts | During PR review, both probes ran three Adam updates for `--steps 2` and reported only step zero. They now log the baseline before updates, run the requested number of updates and include the endpoint even between logging intervals. Zero steps produces a baseline without a verdict. In older full-data control CSVs, step zero followed one update. Account for that offset before comparing curves. |
| Calibration | Three follow-up scripts imported Transformers and started CUDA work at module scope. Explicit commands now accept `--models` and share [sampling code](../scripts/measure_calibration_transfer.py). Only the fourth reconstruction pads shallow depth. All three printed the same output as before in a synthetic comparison. See the [isolated environment and input recipe](../repro/ink_ablation/README.md). |
| Storage | Zarr 3 lacks the v2 chunk store and benchmark metadata APIs. An earlier strict read of an absent v2 chunk with undefined fill returned zero with Zarr 3.1.6. The package now declares Zarr 2 and keeps locked 2.18.3. A strict local v2 read fails explicitly without chunk store support. |
| Packaging | A build using the old Docker COPY inputs could not find the source package. The revised build context includes both package trees and built a wheel in the earlier isolated context check. The CPU self-check fails on invalid shapes or nonfinite outputs. Random-weight ratios are diagnostics. |

### Allocation checks

- For a 768×768 region, two tiles per batch and six stand-in models, the ink
  runner's peak traced allocations fell from 147.2 to 33.4 MB. All six
  probability arrays matched exactly. Normalization now operates on one
  batch shared across members.
- Detector inference stacks source views directly into float32, skips
  padded windows and reuses its accumulator. Probability, coverage and
  fragment masks matched the baseline at 64×96, 128×256 and 320×320 with
  mirroring on and off. The largest case went from 56.7 to 28.1 MB with
  a two-channel difference model, 26 input channels and batch limit 64.
- Both comparisons used CPU fixtures, preallocated inputs and Python
  `tracemalloc`. These numbers exclude GPU memory and do not measure RSS.
  The active-learning sampler also releases old logits before the next
  forward pass and slices the stable ranking when spacing is disabled.

### Decisions for review

1. **Scientific reruns.** Check whether any archived ablation calls used
   incomplete regions, nonpositive batches or ambiguous directory names.
   Recheck those runs against their original inputs before reusing them.
   Confirm alignment and precision decisions in the [owner review list](#items-for-owner-review).
2. **Data policy.** The configured trainer still allows permissive reads.
   Decide whether to adopt strict reads after testing the original Fr47
   and Fr143 volumes and labels. Keep Zarr 2 until alternate readers agree
   on missing chunks, codecs, separators and benchmark metadata.
3. **Deployment.** Decide whether the root NVIDIA image should remain a
   CPU diagnostic or support research jobs. The earlier incomplete build
   used about 60 GB. Validate the full image, actual checkpoint outputs,
   GPU residency and throughput on a suitable host.
4. **Portability.** 94 of 395 non-archive Python files under `scripts/`
   mention the original home or workstation path, including comments and
   defaults. Prioritize the studies to support on other machines. The
   [label cube follow-up](#run-label-cube-statistics-explicitly) covers
   mask statistics. The [ink comparison follow-up](#read-ink-comparison-inputs-from-the-requested-arm)
   covers the two placement readers. The [strip tile follow-up](#use-the-requested-render-for-strip-checks)
   covers the non-blank control and periodicity. The
   [spiral fit follow-up](#keep-spiral-fit-metrics-within-the-selected-study)
   covers three JSON readers. The [soft-count follow-up](#read-probability-maps-from-the-requested-strip)
   covers the probability sums and threshold counts. The
   [radial mesh follow-up](#derive-radial-axes-from-the-requested-meshes)
   covers displacement and flatten transmission. The
   [placement follow-up](#keep-placement-depth-layers-with-their-arm)
   covers the five mechanism analyses. The
   [spiral ROI follow-up](#match-spiral-patches-to-the-current-metadata-sweep)
   covers patch selection and sizing. The
   [scatter follow-up](#measure-patch-scatter-with-the-selected-scroll-axis)
   covers real patch grids and their scroll axis. The
   [anchor gate follow-up](#require-every-reference-winding-at-the-anchor-gate)
   covers fitted winding meshes. The [analysis command follow-up](#pair-anchor-scores-before-printing-the-analysis-command)
   covers the six input pairs. The [surface layer follow-up](#read-the-surface-layer-from-the-requested-render)
   covers automatic scale selection and the Scroll 3 preview. The
   [checkpoint follow-up](#score-checkpoints-from-the-requested-model-directory)
   covers distillation and cross-scroll scoring. The
   [PHerc1667 follow-up](#check-the-requested-pherc1667-render-before-resuming-or-scoring)
   covers the column baselines. Check other historical readers before
   using paths with wildcard characters.
5. **Retention.** Decide how to archive the tracked 11 MiB `run.log.old`
   before rotation. Confirm the provenance of byte-identical
   `reports/scroll23_evidence/candidate_009/fiber_label.tif` and its
   candidate 010 counterpart. Submission image copies, two retired
   entry points and two identical spiral smoke scripts have distinct
   callers or packaging contexts. No files were deleted on hash alone.
6. **Dependencies and historical records.** Pillow, scikit-learn and
   tifffile are transitive dependencies used directly. Decide which belong
   in supported installation profiles. Preserve the four [historical
   nonfinite JSON files](../reports/HISTORICAL_ARTIFACTS.md) as evidence.
   The simple relative-link scan flagged 20 examples in historical plans
   and one placeholder in a Villa draft. Review these if republishing.

### Scope and verification

Read and hashed 3,665 tracked regular files including the new regression
module. Villa was checked separately at the pinned `ccb43181`. All 1,231
Python files compiled, 241 shell scripts passed `bash -n`, and the ten
YAML files, three TOML files and lockfile parsed. Of 498 JSON files, only
the four catalogued reports above failed strict numeric parsing. These
checks do not verify the scientific contents of every file.

A first run overlapped a validation registry edit. It also exposed
filesystem mocks that intercepted pytest cleanup and a cached Villa
module shared between parameter cases when pytest reused the same
temporary path. The mocks now end before teardown and the cases have
distinct leaf paths. Both new probe selections are in the curated suite.

A fresh CPU run at `f48598ff` with Python 3.11.16, the pinned Villa
checkout and `python -m pytest tests -q -v --tb=short -o faulthandler_timeout=120 -o tmp_path_retention_policy=failed --basetemp=/tmp/va-integrated-health-12-final`
finished with **11,939 passed, 214 skipped, 3 expected failures and
58 warnings**. The warnings include SciPy precision loss and pending
TIFF layout changes. Check those assumptions before dependency upgrades.
Separate overlapping checks passed 670 portable tests and nine smoke
checks. Two smoke loaders lacked training data and labels. Ruff, formatting
of changed Python, Mypy (1,174 files), offline lock and whitespace checks
passed. No full NVIDIA image, live GPU run or original training corpus
was available for this review.

## Read ink comparison inputs from the requested arm

On `6b816b20`, [volume comparison](../scripts/compare_ink_in_volume.py)
read a black mask under `run1` instead of the white mask under `run[1]`,
counting zero of 100 ink pixels. [Strip comparison](../scripts/compare_ink_placement.py)
returned a sibling's profile for a missing arm. The TIFF reader also
accepted `outer_a1` coordinates for a missing `outer_a?` arm.

Both commands now search for mask filenames inside the literal predictions
directory. The volume reader passes individual paths to tifffile so it
cannot expand arm names into a file sequence. Synthetic PNG and TIFF tests
cover all three cases. Historical studies were not rerun. Check their
original directory names before deciding whether to repeat any comparisons.

## Run label cube statistics explicitly

On `c9064cb0`, importing [the mask analysis](../scripts/characterise_label_cubes.py)
tried to list a fixed workstation directory and failed with `FileNotFoundError`
on a clean checkout. With that directory present, import could overwrite
`mask_stats.json`. Import now leaves the dataset and report alone.

Run `python scripts/characterise_label_cubes.py --data /path/to/scroll1_cubes`
to read `masks/*_mask.nrrd` and replace `mask_stats.json` under that root.
Omitting `--data` keeps the original workstation default. The command skips
partial downloads and refuses an empty selection. A malformed input or
linked report leaves the previous result intact. Verify that all intended
masks are present before treating the rows as a population summary.
This change does not rerun the historical study or measure CT quality.

## Use the requested render for strip checks

On `b962c4cf`, a black full tile in `outer_[1]` passed the
[non-blank control](../scripts/check_strip_nonblank.py) with a p95 of
255 from `outer_1`. A missing tile directory could also pass. The
[periodicity reader](../scripts/measure_strip_periodicity.py) returned
three columns of 128 from a sibling instead of the requested 0, 255, 255.

Both readers now match only JPEG filenames within the selected directory.
Synthetic tests in the curated suite distinguish blank and missing strips
and check the concatenation order. The p95 rule, sliver exemption and
period estimator are unchanged. Check the original paths before deciding
whether any historical render checks need repeating.

## Keep spiral fit metrics within the selected study

On `ff8565ae`, asking for `run[1]` returned 999 ink pixels from `run1`
instead of 100 in the requested synthetic study. A parent named
`outer_archive` could also collapse several arms into one tag, `archive`.
The [noise floor](../scripts/measure_noise_floor.py) and
[geometry correlation](../scripts/correlate_geometry_ink.py) readers now
derive tags from each arm directory within the selected study.

The [bootstrap resolver](../scripts/run_patch_bootstrap_verdict.py) and
geometry correlation now match literal tags in fit directory names under
that root. Both reject multiple matching directories, even if one rerun is
incomplete. Correlation still skips arms with no satisfaction file when
the directory choice is unambiguous. Bootstrap requires every arm.
Check the original study paths and reruns before deciding whether to
repeat historical analyses. No published measurements changed here.

## Read probability maps from the requested strip

On `9d437baa`, [soft-count sums](../scripts/soft_count_sums.py) combined
the hard count of 2 from a synthetic `run[1]` strip with a probability sum
of 0 from `run1`. The requested sum was 1.5. A single sibling map could
also hide missing or duplicate local maps. The script now matches filenames
only within the requested predictions directory and requires one match.

On a cache miss, [threshold counts](../scripts/soft_count_thresholds.py)
now load the exact path in `sums.json`. Previously the script rejected a
valid `tile[1]_flat_prob.npy` by treating its name as a pattern. The curated
tests cover both readers. Check the original paths before reusing saved
sums and threshold caches. No historical outputs were regenerated.

## Avoid a subprocess per PID in the interpolation launcher

The [PR #959 validation run](https://github.com/jonmarrs/vesuvius-autoresearch/pull/959)
hit the 20-second timeout in `test_direct_launch_freezes_all_helpers`.
On `38728480` with over 13,000 process entries, the isolated test took
19.24 seconds. The [window launcher](../repro/spiral_render/run_interp_windows.sh)
started `cat` once per PID to check for an active renderer.

A Bash read now skips vanished entries and checks the same kernel process
name. The isolated test took 0.72 seconds with the same timeout. With four
synthetic process entries, the launcher went from four `cat` calls to zero
and still exited 3 for an active renderer before checking the output
directory. These tests use stand-ins for Docker and rendering.

### Remaining spiral render launchers

On `228b3f37`, the other eight launchers started four `cat` processes for
four synthetic PID entries. The [soft-count chain](../repro/spiral_render/run_soft_count_chain.sh)
also started `tr` and `grep` to check for an ink scorer. All eight now read
process names directly. The soft-count chain reads NUL-delimited arguments
in Bash, excludes its own command line and checks for the scorer even when
the process name is unavailable.

The [driver tests](../tests/test_spiral_driver_failures.py) cover busy and
idle scans, including empty and vanished entries. The launchers still abort
on an active renderer and reach their existing output or prerequisite
checks when idle. They no longer start external commands per PID. The
tests stop before rendering or scoring. Live GPU coexistence and scientific
reruns remain open. The [fiber launchers](#read-fiber-job-arguments-without-per-process-pipelines)
had related scans with different job patterns.

## Read fiber job arguments without per-process pipelines

On `0ffb7e61`, twelve fiber launchers ran `tr` and `grep` for each other
process. They now use the same Bash argument reader as the
[Villa seed-heading rerun](../repro/fibers/run_villa_seed_heading_rerun.sh).
Each launcher keeps its own job pattern. The [curated tests](../tests/test_fiber_chain_loop_guard.py)
exercise twelve commands across all twelve launchers, including commands
that block only some studies, empty and vanished process entries, and
the launcher's own PID.

With 500 synthetic processes, the [confirmation launcher](../repro/fibers/run_seed_heading_confirmation_chain.sh)
reached the missing-script check in 0.030 seconds, down from 0.845.
With a matching job last, it aborted in 0.041 seconds, down from 0.826.
These single runs include startup and use a stub checkout. They do not
measure GPU throughput. Live coexistence, the choice of which jobs should
block each study, and historical reruns remain open for owner review.

## Derive radial axes from the requested meshes

On `79b446dd`, [radial displacement](../scripts/measure_radial_displacement.py)
and [flatten transmission](../scripts/analyse_flatten_transmission.py)
returned the axis (97, 7) from `run1` when the requested synthetic study
`run[1]` had axis (12, 7). Both now search within the literal study path,
pass single-file paths to the TIFF reader and refuse an axis with no valid
points.

Displacement now requires a unique fit directory for each available tag
before looking up windings. Two partial reruns could previously supply
different windings for one arm. Multiple meshes for a single winding in
one fit are also ambiguous. Missing windings still contribute no samples.
The [curated fixtures](../tests/test_radial_mesh_inputs.py) exercise these
cases with synthetic coordinates. Check original study paths and reruns
before reusing historical results. No published measurements were changed.

## Keep placement depth layers with their arm

On `78db5e18`, the [placement script](../scripts/analyse_placement_mechanism.py)
returned layer centroid 1 for a synthetic `run[1]` whose only signal was
in layer 3. The mask came from the requested arm but the layer glob
matched its neighbor `run1`. A missing interior slice could also change
the indices of later slices.

Coordinates and layers now use literal file paths. The layer test and
`--all` require the [registered five slices](preregistration/2026-09-16_does_normal_shift_move_the_sampled_layer.md)
from `00.tif` through `04.tif` before writing reports. The four other
tests skip depth reads when run individually. The [curated regression
tests](../tests/test_placement_mechanism_inputs.py) use synthetic arms.
Confirm the original six arms and layer inventories before reusing
historical results. No research reports were regenerated.

## Match spiral patches to the current metadata sweep

On `0b957bd9`, [patch selection](../scripts/select_spiral_patches.py)
and [ROI sizing](../scripts/size_spiral_roi.py) read `run1/metas` for a
synthetic `SPIRAL_DATA=run[1]`. Even under a plain path, the selector
could report a complete sweep and write an unrelated patch name when
one extra JSON file balanced one missing patch.

Both readers now search inside the literal metadata directory. Sizing
still supports partial samples. Selection counts usable records for
unique names in `patch_dirs.txt`, allowing trailing slashes as in the
[fetcher](../repro/spiral_s1/fetch_metas.sh). An incomplete sweep leaves
the output untouched. The [launcher](../repro/spiral_s1/run_after_sweep.sh)
removes any old list before selection. The [synthetic tests](../tests/test_spiral_roi_metadata.py)
also cover invalid bounds and inclusive ROI edges.

Compare historical fetch lists with their original server listings before
reuse. Matching names alone cannot establish the freshness of a cached
file. No datasets were downloaded or historical lists regenerated.

## Measure patch scatter with the selected scroll axis

On `a7ebaa11`, the [scatter probe](../scripts/probe_real_patch_scatter.py)
found `run1/neighbor` when asked for `run[1]`. Even for an ordinary
directory, `collect(root)` loaded the default checkout's umbilicus.
The report claimed scatter was below onset even when both synthetic
residuals (5 and 6 voxels) exceeded all three thresholds.

Use `--root` to select a directory containing `umbilicus.json` and the
patch directories. The reader uses literal paths, requires matching
2D coordinate grids and excludes nonfinite cells. Reports give the
matched window's measured extent and observed exceedance percentages.
They flag an empty sample at that extent.

The [regression tests](../tests/test_patch_scatter_inputs.py) use
synthetic data. Confirm the source axis and grids before reusing a
historical scatter estimate. Archived reports remain unchanged.

## Require every reference winding at the anchor gate

On `36cfeb51`, nine synthetic matches with positive margins and no
reference w129 produced `PASS`. The [registered gate](preregistration/2026-09-12_anchor_ablation_gate.md)
requires ten zero offsets and at least nine positive margins.

The [runner](../scripts/run_anchor_gate.py) now checks the exact references
w120 through w129 before applying the margin threshold. Missing comparisons
are incomplete and block analysis. They do not establish renumbering.
The runner also refuses multiple fitted mesh roots for one arm. The
[identity measurement](../scripts/measure_winding_identity.py) reads
literal coordinate paths, reports partial coverage and writes JSON
`null` for an absent runner-up distance. That row contributes no positive
margin.

[Regression tests](../tests/test_anchor_gate_coverage.py) exercise both
sides of the nine-margin boundary with synthetic meshes. Confirm the
original fit directories and winding coverage before reusing historical
gate results. No historical verdicts were regenerated.

## Pair anchor scores before printing the analysis command

On `25d26d4e`, the [anchor gate](../scripts/run_anchor_gate.py) emitted
`<satisfaction MISSING>` when only ink scores were present. A partial
rerun could supply the satisfaction score for a different fit. Paths
containing spaces or apostrophes could change the argument list.

The gate now records fit decisions in the requested JSON even when an
arm is pending. It prints the command only after all six arms have both
score files. The scored arm's own satisfaction file takes precedence.
A fallback requires one matching fit directory. The runner quotes each
argument and rejects ink paths containing the comma that separates the
[analysis inputs](../scripts/analyse_anchor_ablation.py).

The [synthetic cases](../tests/test_anchor_gate_coverage.py) cover missing
scores, partial reruns and paths that need quoting. This checks file
selection, not the provenance of copied scores. Verify original pairings
before reusing historical results.

## Separate patch satisfaction from geometry in the anchor analysis

On `ff96a590`, the [analysis](../scripts/analyse_anchor_ablation.py) called
patch satisfaction evidence about geometry. Even with no satisfaction
scores, a null ink result suggested that anchors improved geometry.

The [endpoint correction](preregistration/2026-09-12_anchor_ablation.md#endpoints)
explains why removing a competing winding constraint can raise patch
satisfaction. The CLI now explains this whenever it displays scores.
The null verdict describes uncertainty in recovered ink. The registered
power estimate is labelled as a design estimate. The JSON retains the
historical `geometry` key for the patch statistic.

[Regression tests](../tests/test_analyse_anchor_ablation.py) cover complete,
partial and absent satisfaction scores. The historical reports are unchanged.
Any claim of improved geometry still needs an independent measurement.

## Refuse an undefined anchor ink test

On `28f3c090`, constant ink counts in both groups produced a `NULL`
verdict and wrote `NaN` into the report. Constant patch satisfaction
could also invalidate the JSON for a valid ink comparison.

The [anchor analysis](../scripts/analyse_anchor_ablation.py) now stops
before issuing a verdict or replacing a report when both ink groups have
zero variance or the baseline mean is zero. One group with variation is
sufficient for Welch's test when the baseline is positive.

For constant patch scores with a positive baseline, the report keeps
the means, relative change and `degenerate` flag. Unavailable statistics
and interval endpoints are JSON `null`. A zero patch baseline leaves the
relative comparison unavailable and the CLI explains why. Neither case
changes the ink verdict. [Tests](../tests/test_analyse_anchor_ablation.py)
cover both endpoints and preservation of an existing report.

The shared Welch helper still uses nonfinite placeholders internally.
Review other consumers, including [the same-winding analysis](../scripts/analyse_same_winding_current.py),
before reusing results with constant scores. Historical reports are unchanged.

## Require a valid ink test for the current same-winding prediction

On `7c337b02`, constant ink counts in both groups produced `NULL`,
`prediction_met: true` and nonstandard `NaN` statistics. The
[current same-winding analysis](../scripts/analyse_same_winding_current.py)
now refuses an undefined primary test before printing a verdict or
replacing a report. A zero patch baseline or constant patch groups leave
the ink decision intact. The existing prediction flag scores the ink
half only.

For a valid null result, the CLI prints the observed Welch interval for
the six supplied fits. The 9.6% estimate describes the registered design.
The [study correction](../reports/decoupling_does_not_cleanly_reproduce.md)
and [control sensitivity analysis](../reports/control_sensitivity.md)
explain why the six-fit interval cannot establish a general bound.

[Regression tests](../tests/test_analyse_same_winding_current.py) include
the six published counts. Historical reports are unchanged. Check the
separate [pinned study](../scripts/analyse_same_winding.py) for the same
undefined-test behavior before reusing its outputs.

## Require a valid ink test for the pinned same-winding prediction

On `59f870f2`, nine identical ink counts yielded a successful prediction,
a `NULL` verdict and nonstandard `NaN` values. The
[pinned analysis](../scripts/analyse_same_winding.py) now refuses to score
a prediction or replace a report when both groups are constant or the ink
baseline is zero. A missing patch comparison leaves the ink decision
intact. The historical prediction flag scores only the ink half.

The [nine archived counts](../reports/spiralcheck_pinned/collected.json)
reproduced the [original JSON](../reports/samewinding_verdict.json).
For these fits the CLI reports the observed Welch 95% interval of
−10.27% to +6.79% and labels 8.3% as the registered design estimate.
[Tests](../tests/test_analyse_same_winding.py) cover both cases.
Historical reports are unchanged.

The separate [stripmatch analysis](../scripts/analyse_stripmatch.py)
still wrote `NaN` and marked its prediction as met with six constant ink
counts. Review its decision rule separately because patch satisfaction
can affect that study's verdict.

## Require the comparisons that decide Stripmatch

On `c9c15f84`, six identical ink counts produced a successful prediction
and nonstandard JSON. With nonsignificant ink, the absence of a patch
comparison also defaulted to `NULL` even though a significant patch gain
would change that verdict to `FAILURE`.

The [Stripmatch analysis](../scripts/analyse_stripmatch.py) now requires
a valid ink test and, for nonsignificant ink, a valid satisfaction test
across all six fits. Otherwise it stops before scoring the prediction or
replacing a report. Significant ink still decides `WORKS` or `HARMS`
independently. An unavailable patch comparison then appears as JSON
`null`. The CLI labels the registered design estimate separately from
the observed ink interval.

[Regression cases](../tests/test_analyse_stripmatch.py) cover both
branches. The six published counts reproduced the [archived ink
statistics](../reports/stripmatch_verdict.json) and the rounded patch
scores preserved the original verdict. Historical reports are unchanged.

The [parent patch-bootstrap analysis](../scripts/analyse_patch_bootstrap.py)
still wrote `NaN` for six identical ink counts. Review its prediction
rule and optional baseline comparisons separately.

## Require testable comparisons for the patch-bootstrap prediction

On `5d92d6cf`, six identical ink counts and a significant satisfaction
gain yielded `FAILURE`, a successful prediction and `NaN` statistics.
One optional baseline fit also crashed a valid analysis after it printed
the verdict.

The [patch-bootstrap analysis](../scripts/analyse_patch_bootstrap.py)
now requires a valid ink test. If ink is nonsignificant, all six fits
must also support a satisfaction test. Only a significant satisfaction
gain in that branch meets the [registered prediction](preregistration/2026-09-03_patch_bootstrap.md).
Missing evidence for a required comparison stops scoring and preserves
the previous report. The CLI marks untestable baseline comparisons
unavailable individually. [Regression tests](../tests/test_analyse_patch_bootstrap.py)
cover these cases.

The [published counts and rounded satisfaction scores](../reports/patch_bootstrap_verdict.md)
reproduced the [archived ink statistics](../reports/patch_bootstrap_verdict.json)
and the original verdict. The CLI distinguishes the registered 9.6%
design estimate from the observed Welch interval of −18.35% to +16.69%.
Historical reports are unchanged.

The [second gap-ink analysis](../scripts/analyse_gap_ink_second_look.py)
still wrote `NaN` and scored a prediction miss with twelve identical ink
counts. Review its separate two-look rule and secondary metrics next.

## Require a valid six-per-arm comparison for the second gap-ink analysis

On `1b463df7`, twelve identical ink counts produced a prediction miss and
`NaN` statistics. The CLI also scored a five-against-six comparison when
the satisfaction check excluded one fit. The [registered second look](preregistration/2026-09-02_gap_ink_second_look.md)
requires six eligible fits per arm and a two-sided Welch test at 0.0294.

The [analysis](../scripts/analyse_gap_ink_second_look.py) now stops before
scoring or replacing a report if a fit is excluded or the primary test
is undefined. For untestable secondary comparisons it keeps the means,
labels the reason and writes JSON `null` for unavailable statistics.
[Tests](../tests/test_analyse_gap_ink_second_look.py) cover both paths.

The twelve [archived counts](../reports/spiralcheck_pinned/collected.json)
reproduced the [published result](../reports/gap_fix_costs_ink_established.md)
of −10.35% with p = 0.0018. The comparison used synthetic secondary
scores. Historical reports and the shared Welch calculation are unchanged.

The [first look](../scripts/analyse_gap_ink_arm.py) still wrote `NaN`
for a constant secondary line score. Review its separate sample rules
and prediction based on direction before changing that CLI.

## Keep the first gap-ink report usable with constant secondary scores

On `c7715804`, a constant line score wrote `NaN` statistics. A zero
baseline for that score crashed the analysis even with valid ink counts.
The [first look](../scripts/analyse_gap_ink_arm.py) now shares input
validation and metric reporting with the [second look](../scripts/analyse_gap_ink_second_look.py).
Undefined secondary tests retain descriptive values and write JSON
`null` for unavailable statistics. The first look checks that at least
two fits remain per arm after exclusions and stops before replacing a
report when the primary comparison is undefined.

The seven [published fits](../reports/gap_fix_ink_six_fits.md) reproduced
−9.25% with p = 0.0637. The negative direction met the [first prediction](preregistration/2026-09-02_gap_fix_ink_six_fits.md)
even though the change did not reach significance. The CLI distinguishes
the 9.0% design estimate from the observed interval of −19.35% to +0.85%.
[Tests](../tests/test_analyse_gap_ink_arm.py) cover the separate 0.05
threshold. The Welch calculation and historical reports are unchanged.

The [exploratory contrast analysis](../scripts/analyse_gap_contrast_exploratory.py)
still wrote `NaN` and recorded a miss for seven constant contrast scores.
Review whether to guard this historical command or retire it along with
the exploratory metric.

## Guard the historical gap-contrast prediction

On `439ba99f`, seven identical contrast scores produced a miss and
`NaN` statistics. A partial sample could earn a hit. A significant
increase printed the interpretation intended for a reduction.

The [exploratory command](../scripts/analyse_gap_contrast_exploratory.py)
remains available to reproduce [Addendum A](preregistration/2026-09-02_gap_fix_ink_six_fits.md).
It requires four BASE and three GAP scores in the scorer's range
from zero to one. An undefined comparison stops before scoring or
replacing a report. Only a significant reduction meets the prediction.
[Regression tests](../tests/test_analyse_gap_contrast_exploratory.py)
cover both directions and invalid inputs. The [published miss](../reports/gap_fix_ink_six_fits.md)
stands and the hypothesis remains retired.

With synthetic inputs and temporary paths, the [archived launcher](../repro/spiral_fits/run_gap_analysis.sh)
printed `primary rc=0 secondary rc=1` but exited zero. Check failure
propagation in the live launcher before relying on its exit status.
The [driver archive](../repro/spiral_fits/README.md) records copies
from another workspace and is unchanged.

## Keep spiralcheck inputs with the selected fit

On `afffc3f3`, switching between two synthetic fits with the same tag
and reusing the work directory left all ten scored links pointing at
the first fit. Both collectors also took the first matching directory
when a rerun shared a tag.

The [validation](../scripts/analyse_spiralcheck_validation.py) and
[pinned replication](../scripts/analyse_spiralcheck_pinned_replication.py)
collectors now require one fit directory per tag before scoring. They
check the ten sources for w120–w129 and every existing scored link before
adding missing links. A stale or unexpected entry stops collection and
leaves the directory intact. Use a fresh `--work` for a different fit.
[Regression tests](../tests/test_spiralcheck_collection.py) cover both
collectors and reuse of complete and partial link sets.

Replaying the archived JSON reproduced both verdicts. Check the original
mesh inputs before reusing historical scores. The
[upstream fitter analysis](../scripts/analyse_upstream_fitter.py) still
takes the last matching satisfaction file for its descriptive summary.
Review how to handle multiple runs there.

## Check upstream fit and render provenance

On `5b3c3d1b`, the [upstream fitter analysis](../scripts/analyse_upstream_fitter.py)
took the last geometry score by directory name and ignored an incomplete
rerun of the same tag. Nine missing or empty render image IDs also passed
the shared-image gate.

The [fit selector](../scripts/spiral_fit_inputs.py) now checks directories
before reading scores. Multiple runs for one upstream tag stop the command
before it replaces a report. A missing geometry score remains optional
under the [registered rule](preregistration/2026-09-24_upstream_fitter.md).
Both spiralcheck studies still require every fit. Missing or empty image
IDs and the [setup script](../repro/spiral_render/setup_workdir.sh)'s
`unknown` fallback now yield `INVALID` without an ink comparison.

[Regression tests](../tests/test_analyse_upstream_fitter.py) cover these
cases. Replaying the [published values](../reports/upstream_fitter_verdict.json)
with synthetic provenance reproduced +4.82% and the 95% interval from
−7.51% to +17.15%. This replay cannot verify the original meshes.

The [render chain](../repro/spiral_render/run_upstream_fitter_chain.sh)
still selects a mesh directory with `tail -1`. Check the installed launcher
and verify the source meshes before repeating that study.

## Select one upstream fit before render setup

On `4e711727`, the [fitter chain](../repro/spiral_render/run_upstream_fitter_chain.sh)
and [render comparison](../repro/spiral_render/run_upstream_render_path_chain.sh)
both reached setup with two synthetic runs for the same tag. A second
run with no meshes went unnoticed. The setup wildcard also accepted
another tag's w129 alongside or in place of the requested winding.

Both launchers now use [artifacts.py](../repro/spiral_render/artifacts.py)
to require one run directory and exactly the requested mesh directory
for each of w120–w129. The fitter refuses a pre-existing run before
launch and counts directories for its 120-winding check.
[Driver tests](../tests/test_spiral_driver_failures.py) stop at setup
and exercise both installed layouts with temporary inputs.

Install the updated helper with the launchers before a live rerun.
The research host and original meshes were unavailable. Verify that
the ten input meshes match the original render. Also review the fitter
chain's determinism check, which searches the shared log tail and could
accept a previous arm's message. The render comparison already requires
a new message for each arm.

## Check determinism activation for each upstream render

On `7f213e5a`, the [fitter chain](../repro/spiral_render/run_upstream_fitter_chain.sh)
scored the second synthetic arm after its shim reported failure because
the first arm's success was still in the log tail. A valid activation
followed by 210,000 bytes of output failed the same check.

The launcher records the byte offset before each render and searches
only the new output for the [shim](../repro/spiral_render/determinism_shim/sitecustomize.py)
activation message. It refuses an unreadable log and still requires a
successful render before scoring. [Driver tests](../tests/test_spiral_driver_failures.py)
cover stale and noisy logs, a missing log, timeout and renderer failure.

Use a dedicated append-only chain log, with stdout and stderr redirected
to the file named by `CHAIN_LOG` or the default path. Keep that file in
place during the run. The installed launcher and GPU jobs still need
verification on the research host. The chain also copies `VILLA_SHA`
into `FIT_TREE` without checking the copy's exit status. Review that
failure path before relying on the recorded provenance.

## Require a recorded fitter revision before rendering

On `3ea471c3`, removing the upstream `VILLA_SHA` in a temporary study
made the copy fail, but the [launcher](../repro/spiral_render/run_upstream_fitter_chain.sh)
still started the renderer. The [analysis](../scripts/analyse_upstream_fitter.py)
also accepted a different final digit after the registered prefix.

The [artifact helper](../repro/spiral_render/artifacts.py) now checks the
supplied revision against [Villa 75c79ac5f](https://github.com/ScrollPrize/villa/commit/75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb3)
and publishes the complete `FIT_TREE` with a same-filesystem hard link.
A nine-byte write limit had left a valid-looking abbreviation during
review. The [regression test](../tests/test_spiral_driver_failures.py)
now verifies that no record appears. Read, validation and write failures
stop the chain before rendering. The analysis applies the same check to
existing records. Abbreviations must match at least the nine registered
digits. Replaying the [published scores](../reports/upstream_fitter_verdict.json)
with synthetic provenance reproduced +4.82% and the original verdict.
Update the installed helper and launcher together. The original study
inputs and GPU jobs remain unverified.

A separate probe with nine identical positive ink counts wrote an
`INVALID` report and then raised `KeyError: 'rel'` while printing the
unavailable interval. Review the analysis command's handling of
undefined intervals before using it on constant scores.

## Explain unavailable upstream fitter intervals

On `bc8a985b`, the [analysis](../scripts/analyse_upstream_fitter.py)
treated a reason as a Welch interval. With all nine ink counts set to
100, the command wrote the report and then failed with `KeyError: 'rel'`.
An all-zero group also caused division by zero when computing its CV.

The [regression tests](../tests/test_analyse_upstream_fitter.py) now
cover both failures and missing SciPy. An unavailable interval yields
`INVALID` with a top-level `reason` and no `relative_ci`. The command
prints that reason and exits successfully. A zero mean gives a null CV.
A varying baseline still supports a comparison against zero upstream
ink. Replaying the [published scores](../reports/upstream_fitter_verdict.json)
with synthetic provenance reproduced +4.82% and the original verdict.

One separate probe supplied 1.5 for `satisfied_area_fraction` and the
report repeated it for all three fits. Review how the analysis should
handle out-of-range optional geometry without changing the ink verdict.

## Keep invalid geometry out of the upstream fitter report

On `e96ba0f6`, the [upstream fitter analysis](../scripts/analyse_upstream_fitter.py)
copied a satisfied area fraction of 1.5 into the report. The
[registered comparison](preregistration/2026-09-24_upstream_fitter.md)
uses ink alone. The command now omits any supplied fraction that is
not a number in [0, 1] and identifies the affected arm and fit in
`geometry_warnings` and on stderr. Missing files remain optional.
[Regression tests](../tests/test_analyse_upstream_fitter.py) preserve
both endpoints, the other fits and the complete ink comparison.

A separate probe found that the [geometry and ink correlation](../scripts/correlate_geometry_ink.py)
collector accepted 1.5 for a synthetic `baseline01` fit. Review validation
there before recomputing the correlation. Omitting a fit would change
the sample used in that analysis.

## Reject invalid geometry before computing correlations

On `ee328137`, changing the first satisfied area fraction from 0 to 1.5
in a synthetic four-fit study changed the reported correlation from
+0.720 to −0.355. The [collector](../scripts/correlate_geometry_ink.py)
now identifies the affected fit and stops before printing any table.
Dropping a corrupt score would change the sample. Fits with no
satisfaction file still follow the existing exclusion rule.

Both analyses use the [same check](../scripts/spiral_fit_inputs.py)
for a number in [0, 1]. The [upstream fitter](../scripts/analyse_upstream_fitter.py)
still warns and omits invalid geometry because it only uses ink for its
verdict. The [correlation tests](../tests/test_correlate_geometry_ink.py)
now run in the curated suite. The original corpus was unavailable.

A separate four-fit probe with every fraction set to 0.5 printed
`nan` and then raised `TypeError` while indexing an unavailable Fisher
interval. Review the table and tier summary for constant inputs and
perfect correlations before quoting a bound.

## Withhold unavailable correlation bounds

On `51145d83`, four fits with constant geometry, constant ink or an
exact Pearson correlation of +1 or −1 all triggered a sample-size
warning and a crash. The [correlation report](../scripts/correlate_geometry_ink.py)
now distinguishes an undefined correlation from an unavailable Fisher
interval and a small sample. The tier summary reuses the interval
from the full tier row and quotes an upper bound only when one exists.
[Regression tests](../tests/test_correlate_geometry_ink.py) check that
later tiers still print and a subgroup cannot replace the tier bound.
The original scored corpus was unavailable.

A separate synthetic probe supplied −1 for `total_fg_pixels` and the
collector still reported a correlation of +0.762. Review ink counts
against the [scorer checks](../repro/spiral_render/artifacts.py) before
using the collector on unverified files.

## Validate ink counts before reporting correlations

On `9956d5a2`, the [correlation report](../scripts/correlate_geometry_ink.py)
accepted −1 and JSON true as foreground pixel counts in a synthetic
four-fit study. Both produced a correlation of +0.762. Invalid counts
now identify the affected fit and stop the command before any table
is printed. A genuine zero remains valid.

The [shared reader](../repro/spiral_render/artifacts.py) checks non-negative
integer counts, any supplied pixel total and the sums of scored strips.
The [correlation tests](../tests/test_correlate_geometry_ink.py) retain
support for summary-only inputs. The [render completion checks](../tests/test_spiral_artifacts.py)
still require strips. The original scored corpus was unavailable.

A separate probe found that the [noise floor loader](../scripts/measure_noise_floor.py)
accepted −1 for `baseline01`. Review its count handling before using
unverified inputs to estimate seed noise.

## Validate counts before estimating seed noise

On `35c9499e`, replacing the [published](../reports/outer_winding_noise_floor.md)
baseline count with −1 or JSON true changed the four-fit CV from 0.0421
to 0.6677 and replaced the report. The [noise-floor loader](../scripts/measure_noise_floor.py)
now uses the [shared reader](../repro/spiral_render/artifacts.py) to check
integer counts, pixel totals and strip sums when supplied. Summary-only
inputs remain supported. A genuine zero is valid, but a replicated
group with zero mean has no relative spread estimate. Both invalid
inputs and zero means stop the command before it prints estimates or
replaces a report. The [tests](../tests/test_measure_noise_floor.py)
now run in the curated suite. The original fit corpus was unavailable.

A separate comparison with pinned counts of 10 and 12 and current counts
of 20 and 20 still divided by zero. Review how to report the tier ratio
and F test when a tier has zero variance but a positive mean.

## Report zero variance in seed noise

On `10e850ea`, a constant current tier caused a division by zero. A
constant pinned tier paired with a varying current tier gave a p-value
of zero. The [noise-floor report](../scripts/measure_noise_floor.py)
now keeps both observed CVs, counts and degrees of freedom. For a tier
with zero within-arm variance, it returns null for the confidence interval
and minimum detectable effect. It explains why it omits the comparison
when either tier has zero variance or SciPy is unavailable.

The [regressions](../tests/test_measure_noise_floor.py) cover both directions,
two constant tiers, equal and unequal positive CVs, and strict JSON without
SciPy. The original fit corpus was unavailable.

A separate run with only `baseline01` reported no fits, exited successfully
and wrote an empty object. Review whether to preserve the previous report
and signal insufficient replication when no group has two fits.

## Require replication before writing a noise-floor report

On `5e7867f8`, a single `baseline01` fit replaced a previous report with
`{}` and returned success. Adding one fit each from `gap133` and
`curbase_s1` gave the same result. The [noise-floor command](../scripts/measure_noise_floor.py)
now exits with status 2 before printing estimates or writing a report
if metrics exist but no known group has two fits. One replicated group
still suffices for its own tier. The [tests](../tests/test_measure_noise_floor.py)
cover both outcomes with synthetic counts. The original corpus was unavailable.

A separate [arm coverage audit](../scripts/audit_arm_coverage.py) counted
two scored directories for `seed02` and `outer_seed02` but listed only
`seed02`. Review how to account for directories that share a tag.

## Keep every scored directory in the arm coverage audit

On `564e61a8`, the [coverage audit](../scripts/audit_arm_coverage.py)
counted six scored directories but listed three when each tag appeared
with and without the `outer_` prefix. It now lists each directory once,
flags shared tags in the CLI and includes `shared_tags` in JSON when
needed. References apply to the tag. Check the original study paths
to establish which directory an analysis read.

The audit now requires a file at `ink_metric/metrics.json`. A docstring
equal to an arm tag no longer hides an assignment of the same string
from the missing-arm check. The [regressions](../tests/test_audit_arm_coverage.py)
run in the curated suite. The original fit corpus was unavailable.

Review also found that the scanner treated the fixed part of
`f"seed02{suffix}"` as a complete `seed02` reference. It now skips those
fragments and requires a whole-string match. Check names constructed
at runtime against the original study inputs before drawing conclusions
about missing arms.

## Reconstruct render history from the selected Villa checkout

On `5ce51137`, the [reconstructor](../scripts/reconstruct_render_provenance.py)
validated a synthetic render against the parent repository when `villa/`
was empty, confirming the [render-equivalence review](DESIGN_ARCHITECTURE_REVIEW_2026-10-18_RENDER_EQUIVALENCE.md).
The command now checks the repository root, ignores inherited Git directory
overrides and reads the remote-tracking ref explicitly. Missing or empty
history stops the command before the provenance table.

The [regressions](../tests/test_render_provenance_reconstruction.py) also
cover short Git abbreviations and multiple updates in a single second.
The nine-character comparison now uses full Git IDs as input, and tied
timestamps retain reflog order. The original render logs and historical
Villa reflog were unavailable.

A separate probe with only `outer_seed020_render.log` returned that log's
SHA for `seed02`. Review log selection before using overlapping arm names.

## Match render provenance logs to the complete arm name

On `25f7e2a9`, a setup line from `outer_seed020_render.log` could validate
a render of `seed02`. A one-character SHA could also pass the comparison.
The [reconstructor](../scripts/reconstruct_render_provenance.py) now matches
literal arm names in `sequence_<arm>.log`, `<prefix>_<arm>_render.log`
and `<arm>.render.log`. Repeated identical records are allowed. Conflicting
setup records or invalid SHAs stop the command before the table. Logged
IDs and the existing `work_<arm>/VILLA_SHA` fallback must provide at least
nine hexadecimal digits for the nine-character comparison.

The [tests](../tests/test_render_provenance_reconstruction.py) cover
overlapping tags, literal brackets, repeated records and malformed IDs.
The original render logs were unavailable.

The [outer-arm driver](../repro/spiral_render/run_outer_arms.sh) also
uses `outer_<arm>/VILLA_SHA`. A probe with only this file found no logged
revision. Review how to report that evidence when the setup log is missing
and the file alone cannot distinguish an explicit pin from a floating ref.

## Report Villa revision files without assuming the ref

On `2b907b32`, the [reconstructor](../scripts/reconstruct_render_provenance.py)
ignored `outer_seed02/VILLA_SHA` and printed a different SHA from the
reflog. With only `work_seed02/VILLA_SHA`, it reported success or failure
based on whether that file matched the reflog. Neither file records the ref.

Both directories now supply the recorded SHA. Without a setup log the
table marks the ref unknown. Only a timed render with a setup record for
`origin/main` counts toward validation. Conflicting recorded IDs stop the
command before output. The [regressions](../tests/test_render_provenance_reconstruction.py)
cover both layouts and mixed reports. Original render inputs were unavailable.

A synthetic sequence with a failed render followed by a successful retry
returned the first start time. Review which timestamp can establish the
setup revision when [retries](../repro/spiral_render/run_with_retry.sh)
reuse an existing work directory.

## Match render starts to the latest recorded setup

On `d6c9d104`, a failed attempt followed by a new setup and a retry
across a reflog move produced a false mismatch. A setup without a later
render could even validate against an earlier attempt.

The [outer-arm driver](../repro/spiral_render/run_outer_arms.sh) reuses
the extracted Villa tree while its meshes directory exists. The
[reconstructor](../scripts/reconstruct_render_provenance.py) now uses
the first matching start after the last Villa setup in the sequence.
Without a setup marker it keeps the first start. A new setup without
a subsequent start contributes no validation. The command reads the
sequence once per arm and checks the entire log for conflicting records.

The [regressions](../tests/test_render_provenance_reconstruction.py)
cover reuse, fresh and unfinished setups, conflicting records and an
append during analysis. Historical sequence logs were unavailable.
Render time remains an approximation. Check the setup logs when a fetch
may have moved the ref between extraction and rendering.

## Keep confirmation sprint logs under the requested directory

The [portability review](#integrated-project-review-2026-12-12-utc)
identified historical readers that interpret directory names as patterns.
On `d9147c65`, the [confirmation audit](../scripts/loop_confirmation_audit.py)
read the tweak from `logs1` when given `--logs 'logs[1]'`. Without that
sibling directory the same command raised a `KeyError` for the first cycle.

The audit now expands the registered patterns relative to the literal
log directory and uses the same list of files for cycle matching and
source hashes. Missing sprint cycles are reported by timestamp. The
[regression tests](../tests/test_loop_confirmation_audit.py) check the
corrected rows and the relative path and SHA-256 of the selected log.
The original readout snapshot was unavailable. Use a stable copy when
replaying a study, since the contents of a selected file can still change
between parsing and hashing.

## Hash the log bytes used by the confirmation audit

On `4cf8c4f7`, rotating the run logs and appending to a sprint log after
parsing left all three synthetic cycle matches intact, but the audit
published hashes for three different file contents. The registered
readers also make multiple passes over their inputs.

The [confirmation audit](../scripts/loop_confirmation_audit.py) now
copies each selected log to a private temporary directory, computing
SHA-256 as it copies. The readers use those copies and the report keeps
the original source paths. The [tests](../tests/test_loop_confirmation_audit.py)
cover rotation between passes and after parsing, raw bytes, empty logs
and repeated filenames in different directories.

Temporary space must accommodate the selected logs. The captures happen
one file at a time. Use a stable readout to establish that all the logs
belong to the same instant. The original readout was unavailable.

## Resolve LeJEPA pretraining inputs from the launcher checkout

The [portability review](#integrated-project-review-2026-12-12-utc)
also applies to [LeJEPA pretraining](../scripts/training/launch_lejepa.py).
On `27a7aa59`, the launcher looked for `local_data` inside `scripts` and
interpreted the checkout name as a glob. A dry run from `my run[1]`
selected a volume from the sibling `my run1` even when the
requested checkout had no volumes. Execution looked for Villa under
the caller's working directory.

Discovery now uses the four existing patterns relative to the checkout's
literal `local_data` directory. Both the printed command and `--execute`
use the same checkout's Villa CLI and put its Python sources first on
`PYTHONPATH`. Config and checkpoint paths remain relative to the caller.
The [launcher tests](../tests/test_villa_baselines_launchers.py) use
temporary volumes and a stub trainer. Verify the real Zarr inputs and
GPU training separately before relying on a pretraining run.

## Require a known image for the upstream render comparison

The [shared-image issue in the fitter study](#check-upstream-fit-and-render-provenance)
also affected the [render comparison](../scripts/analyse_upstream_render_path.py).
On `a2457d15`, four missing, empty or `unknown` image IDs passed the
[one-image rule](preregistration/2026-09-25_upstream_render_path.md).
Conflicting image IDs or flatten settings passed when the last value
matched the other arms.

The comparison now returns `INVALID` before calculating an effect if any
arm lacks a known image ID or has conflicting records. Identical repeats
are accepted. The [CLI tests](../tests/test_analyse_upstream_render_path.py)
reproduce the entire [published verdict](../reports/upstream_render_path_verdict.json)
using the archived counts and synthetic provenance. The original render
directories were unavailable, so this does not verify their image IDs.

Check the shared-image rule in the [pooled floor](../scripts/analyse_pooled_fit_only_floor.py)
and [offset sweep](../scripts/analyse_ink_maximum_offset.py) before reusing
those commands. Both count distinct IDs and take the first matching entry.

## Require one recorded tree and image for pooling and offset comparisons

On `597279fc`, the [pooled floor](../scripts/analyse_pooled_fit_only_floor.py)
and [offset sweep](../scripts/analyse_ink_maximum_offset.py) both issued
conclusions with `image_id=unknown` in every arm. A second conflicting
ID was ignored. A missing field raised `StopIteration`.

The [shared reader](../scripts/spiral_fit_inputs.py) now requires one
nonempty, unambiguous Villa revision and image ID per arm before either
study checks agreement across arms. The setup script's `unknown` fallback
cannot establish identity. Identical repeats are allowed. Missing or
unreadable records, empty values and conflicts trigger `NOT POOLED` or
`VOID` without replacing the JSON report. Both [pooling tests](../tests/test_analyse_pooled_fit_only_floor.py)
and [sweep tests](../tests/test_analyse_ink_maximum_offset.py) run in
the curated suite.

With synthetic provenance and the archived [pooling](../reports/pooled_fit_only_floor.json)
and [offset](../reports/ink_maximum_offset.json) counts, both commands
produced byte-identical JSON to the base revision. Original render
directories were unavailable. The checks compare recorded identifiers
and cannot establish which binaries ran.

A separate sweep with seven identical positive scores raised
`ZeroDivisionError` when computing the quadratic fit's R². Review how
to report an undefined fit alongside the observed gain.

## Keep the observed result when every ink offset ties

On `ecf3cd95`, seven scores of 1,000,000 crashed the [offset analysis](../scripts/analyse_ink_maximum_offset.py).
Seven copies of 0.1 could instead produce a spurious R² through rounding
in the mean. Under the [amended study rule](preregistration/2026-09-22_ink_maximum_offset.md),
equal positive scores give zero observed gain and `NO FREE LEVER`.
The analysis now checks equality directly, writes `null` for R² and the
best displaced offset, and omits the vertex and model gain. The
[CLI tests](../tests/test_analyse_ink_maximum_offset.py) distinguish a
one-pixel change and verify that invalid scores or a zero baseline
leave an existing report intact. The CLI also follows the
[study correction](../reports/no_free_offset_lever.md) by warning that
rescoring noise can hide small gains on displaced content.

A separate [pooled floor](../scripts/analyse_pooled_fit_only_floor.py)
run with every fit-only score in the `curbase` group set to zero raised
`ZeroDivisionError` while printing its coefficient of variation.
Review how to refuse groups with an undefined relative spread before
reporting pooled results.

## Reject undefined group spreads before reporting pooled results

On `b6d55d8c`, an all-zero fit-only or stock group crashed the
[pooled-floor analysis](../scripts/analyse_pooled_fit_only_floor.py).
Negative and boolean counts could instead produce an estimate.
The analysis now uses the [shared count reader](../repro/spiral_render/artifacts.py)
and checks both series before printing the comparison. An invalid
arm or zero-mean group produces `NOT POOLED` and leaves an existing
report intact. The [tests](../tests/test_analyse_pooled_fit_only_floor.py)
also verify that an individual zero contributes to a positive-mean
group. Replaying the archived counts with synthetic provenance reproduced
the [published JSON](../reports/pooled_fit_only_floor.json) byte for byte.
The original render directories were unavailable.

A separate run with identical positive counts within each fit-only
group gave all three groups zero spread. The analysis selected the
first group, `curbase`, and marked prediction 2 as met. Review how to
report ties under the [registered prediction](preregistration/2026-09-22_pooled_fit_only_floor.md).

## Report tied noise rankings explicitly

On `1f5b91f0`, the [pooled-floor analysis](../scripts/analyse_pooled_fit_only_floor.py)
credited `curbase` with prediction 2 when all three groups had zero
spread. Proportional counts such as [1, 1, 3] and [3, 3, 9] could
also appear to differ through floating-point rounding.

The [registration](preregistration/2026-09-22_pooled_fit_only_floor.md)
does not specify a tie breaker. The analysis compares squared sample
coefficients of variation exactly. It reports `TIE` when `curbase`
shares the highest value and `MISS` when it trails the tied groups.
For a shared maximum, JSON uses `null` for `noisiest` and lists the
leaders alphabetically in `tied_noisiest`. The [tests](../tests/test_analyse_pooled_fit_only_floor.py)
also cover a one-pixel difference hidden by display rounding. Replaying
the archived counts with synthetic provenance reproduced the
[published JSON](../reports/pooled_fit_only_floor.json) byte for byte.

The zero-spread run also printed a 95% interval of [0, 0]. The
[tier analysis](../scripts/measure_noise_floor.py) withholds its interval
at zero. Review that reporting difference separately from the ranking.

## Withhold uncertainty estimates for zero observed spread

On `be7201ea`, constant positive counts within each group gave the
[pooled analysis](../scripts/analyse_pooled_fit_only_floor.py) a 95%
interval of [0, 0] and a minimum detectable effect of 0.0%. Following
the [tier analysis](../scripts/measure_noise_floor.py), zero fit-only
spread now gives `null` for `ci` and `mde_3v3`. The observed spread,
degrees of freedom, [registered band](preregistration/2026-09-22_pooled_fit_only_floor.md)
and predictions remain available. The CLI warns against using zero
observed spread to plan future studies.

The [tests](../tests/test_analyse_pooled_fit_only_floor.py) check the
stock and fit-only intervals independently and distinguish a one-pixel
change from zero. The standalone curbase comparison now uses the supplied
counts. With synthetic provenance the archived counts reproduced the
[published JSON](../reports/pooled_fit_only_floor.json) byte for byte.

The separate [six-fit analysis](../scripts/analyse_fit_only_floor.py)
still raised `ZeroDivisionError` when dividing the interval endpoints
for six identical positive counts. Review that case before using it on
constant samples.

## Report constant six-fit samples without dividing interval endpoints

On `81e9fed7`, the [six-fit study](../scripts/analyse_fit_only_floor.py)
divided zero by zero for six identical positive counts. The six-fit
and pooled studies now [share count and interval handling](../scripts/fit_floor_stats.py).
The six-fit report keeps the observed CV, five degrees of freedom and
[registered band](preregistration/2026-09-21_fit_only_noise_floor.md).
Zero spread gives `null` for `ci` and `mde_3v3` and no design advice.
A shared maximum gives `null` for `top` and lists `tied_top`. Prediction 2
is a tie when the predicted seed shares the lead and a miss if it trails.

A zero deterministic mean or zero stock denominator prevents a complete
comparison. Both stop the command before it replaces a report. The
[regressions](../tests/test_analyse_fit_only_floor.py) now run in the
curated suite. Replaying archived counts reproduced both the
[six-fit](../reports/fit_only_floor.json) and [pooled](../reports/pooled_fit_only_floor.json)
JSON byte for byte. The original render directories were unavailable.

The six-fit replay accepted metrics alone. Unlike the pooled analysis,
it does not verify that the deterministic fits share a recorded Villa
revision and render image. Review that assumption before using new runs.

## Check render records before reporting the six-fit floor

On `77f81811`, changing only the render image ID for `detfit_s9`
still gave `FIT RNG DOMINATES` and replaced the prior report. The
[six-fit analysis](../scripts/analyse_fit_only_floor.py) now checks
the six deterministic arms against the [registered Villa revision and mode](preregistration/2026-09-21_fit_only_noise_floor.md).
The [shared reader](../scripts/spiral_fit_inputs.py) requires one
unambiguous image ID per arm, and all six IDs must agree. Missing,
unknown or conflicting records stop the analysis before any scores
are printed or a report is written. Identical repeats are accepted.

The [CLI tests](../tests/test_analyse_fit_only_floor.py) cover these
refusals and preservation of a prior report. Replaying archived counts
with synthetic setup records reproduced both the [six-fit](../reports/fit_only_floor.json)
and [pooled](../reports/pooled_fit_only_floor.json) JSON byte for byte.
The original render directories were unavailable. Checking the recorded
IDs does not establish which binary ran or verify the historical stock runs.

The [pooled study](../scripts/analyse_pooled_fit_only_floor.py) still
printed a pooled estimate with `flatten_deterministic=0` on `detfit_s9`
and `1` on every other fit-only arm. Review its mode checks separately.

## Check deterministic flattening before pooling twelve fits

On `1c077283`, the [pooled analysis](../scripts/analyse_pooled_fit_only_floor.py)
printed a fit-only estimate and overwrote the previous report when
`detfit_s9` alone recorded `flatten_deterministic=0`. It also accepted
twelve matching Villa revisions that differed from the
[registered revision](preregistration/2026-09-22_pooled_fit_only_floor.md).

The [six-fit and pooled analyses now share a check](../scripts/fit_floor_stats.py)
for deterministic flattening, the registered Villa revision and one
common image ID across the fit-only arms. The [pooled CLI tests](../tests/test_analyse_pooled_fit_only_floor.py)
cover all three groups, including missing, unknown and conflicting modes.
Invalid records stop the comparison and leave the prior JSON intact.
Archived counts with synthetic setup records reproduced both published
reports byte for byte. The original render directories were unavailable.
This checks recorded settings only and leaves historical stock counts alone.

The [upstream-fitter analysis](../scripts/analyse_upstream_fitter.py)
has a separate reader. With conflicting `flatten_deterministic=0` and
`flatten_deterministic=1` lines in that order on `detfit_up1`, it kept
the last value and issued a verdict on synthetic counts. Review its
handling of conflicting records before reusing that comparison.

## Refuse conflicting render settings in the upstream fitter study

On `aac73725`, prepending `flatten_deterministic=0` or a different
`image_id` to the valid setup record for `detfit_up1` still produced
`NO DETECTED CHANGE` and a confidence interval. The
[fitter](../scripts/analyse_upstream_fitter.py) and
[render-path comparison](../scripts/analyse_upstream_render_path.py)
now [read the settings together](../scripts/spiral_fit_inputs.py)
and require one distinct value per field. A conflict in either order
makes the fitter report `INVALID` with the affected arm and field and
withhold ink statistics, as [registered](preregistration/2026-09-24_upstream_fitter.md).

The [tests](../tests/test_analyse_upstream_fitter.py) cover both fields
on baseline and upstream arms. Valid records and identical repeats
reproduced the [published verdict](../reports/upstream_fitter_verdict.json)
byte for byte using archived scores and synthetic setup records.
The original render directories were unavailable.

Separately, the fitter still converted JSON `true` in `total_fg_pixels`
to `1.0` and issued a comparison on synthetic counts. Review count
validation against the [ink reader](../repro/spiral_render/artifacts.py)
before using new scores.

## Validate ink counts in both upstream comparisons

On `f264b0dd`, a JSON `true` in `total_fg_pixels` became one pixel in
both the [fitter](../scripts/analyse_upstream_fitter.py) and the
[render-path comparison](../scripts/analyse_upstream_render_path.py).
The fitter issued a change verdict. The render-path comparison replaced
the previous report and printed a repeat difference of +327954400.0000%.

The [shared input reader](../scripts/spiral_fit_inputs.py) now uses the
[scorer validator](../repro/spiral_render/artifacts.py) before converting
counts to the reports' floating-point format. Summary-only integer counts
remain supported. Invalid counts, inconsistent totals and mismatched strip
sums stop the commands before publication. A measured zero is valid.
When a repeat comparison would divide by zero, the render-path report
keeps the measured counts and records `INVALID` with the affected arm.

The [fitter tests](../tests/test_analyse_upstream_fitter.py) and
[render-path tests](../tests/test_analyse_upstream_render_path.py) cover
these cases. Both published reports matched byte for byte with archived
scores and synthetic setup records. Original render directories were unavailable.

The [spiralcheck validation](../scripts/analyse_spiralcheck_validation.py)
still issued `GEOMETRY-ONLY` with a boolean foreground count for
`anchor10cov_pilot` in a synthetic study. Review count validation during
collection and when reading a saved study.

## Validate spiralcheck ink counts before scoring and replay

On `7cbd2a3e`, changing one archived foreground count to JSON `true`
still produced a verdict and replaced the previous report in both the
[12-fit validation](../scripts/analyse_spiralcheck_validation.py) and
the [24-fit pinned replication](../scripts/analyse_spiralcheck_pinned_replication.py).

Both collectors now check every arm with the [scorer reader](../repro/spiral_render/artifacts.py)
before preparing mesh links or running intrinsic measurements. Invalid
counts, inconsistent totals and mismatched strip sums stop collection.
The analysis commands also require nonnegative integer foreground counts
in saved studies. A measured zero remains valid.

The [regression tests](../tests/test_spiralcheck_collection.py) cover
invalid last-arm inputs and preservation of a prior verdict during replay.
Both archived collections produced byte-identical output to the base
revision in the same environment. The base replay already differed from
the historical verdict files in the last digits of some statistics.
The original meshes and external spiralcheck runs were unavailable.

## Validate spiralcheck satisfaction fractions

On `f8922123`, replacing `satisfied_area_fraction` with JSON `true` for
`anchor10cov_pilot` in a copy of the archived 12-fit study changed the
descriptive median-pitch correlation from −0.388 to +0.216.

The [validation script](../scripts/analyse_spiralcheck_validation.py)
now checks all twelve satisfaction files before preparing mesh links or
running spiralcheck. Replay checks the same numeric range of 0 through 1
after the completeness and determinism checks. The [regression tests](../tests/test_spiralcheck_collection.py)
cover malformed inputs and preservation of the prior verdict. Valid
archived data produced byte-identical output to the base revision here.
The original meshes and external spiralcheck runs were unavailable.

## Require complete boolean checks in saved spiralcheck studies

On `f6132eac`, deleting `deterministic.scored` from `anchor10cov_pilot`
in a copy of the 12-fit archive still produced a verdict. In the 24-fit
archive, setting either `deterministic` or `meshes_match` on `baseline01`
to the string `"false"` also allowed a verdict. All three replays
overwrote the previous report.

The [validation replay](../scripts/analyse_spiralcheck_validation.py)
requires boolean repeatability flags for exactly the `all` and `scored`
scopes. The [pinned replay](../scripts/analyse_spiralcheck_pinned_replication.py)
requires booleans for both the repeat run and the mesh comparison.
A genuine failed check still withholds the scientific verdict. Malformed
records now stop before writing, as covered by the
[CLI tests](../tests/test_spiralcheck_collection.py). Both unmodified
archives produced byte-identical reports to the base revision here.

## Check the saved spiralcheck revision before replay

On `d6d4247b`, deleting `spiralcheck_commit` or replacing it with forty
zeros still produced a verdict and overwrote the prior report in both
studies. The [12-fit validation](../scripts/analyse_spiralcheck_validation.py)
and [24-fit replication](../scripts/analyse_spiralcheck_pinned_replication.py)
now require the full registered revision already checked by both collectors.
This checks the saved declaration without requiring a local spiralcheck
installation. It cannot establish how the measurements were generated.

The [CLI regression tests](../tests/test_spiralcheck_collection.py)
cover missing, null, boolean, abbreviated and mismatched revisions.
Both intact archives produced byte-identical output to the base revision
in the same environment.

## Validate saved spiralcheck geometry before computing statistics

On `6722c2c4`, setting the scored
`violated_bin_fraction` to JSON `true` in copies of the archives changed
its within-config ink correlation from −0.170 to +0.093 for the 12-fit
study (edit to `anchor10cov_pilot`) and from +0.344 to +0.213 for the
24-fit study (edit to `baseline01`).

The [validation replay](../scripts/analyse_spiralcheck_validation.py)
checks both the full and scored windings. The [pinned replay](../scripts/analyse_spiralcheck_pinned_replication.py)
checks the scored windings. Both require finite numbers for all four
metrics and restrict the three fractions to the inclusive range 0 to 1.
The [CLI tests](../tests/test_spiralcheck_collection.py) cover invalid
values and preservation of a prior report. Both intact archives produced
byte-identical reports to the base revision in the same environment.

## Check both raw spiralcheck reports before converting measurements

On `dd465c28`, `metric_row` converted JSON `true` to a violated fraction of
1.0 and to one inflated bin. A repeat with `true` in place of a count of
one could also pass the comparison because Python treats those values as
equal.

The [validation](../scripts/analyse_spiralcheck_validation.py) and
[pinned](../scripts/analyse_spiralcheck_pinned_replication.py) collectors
now validate both reports before comparing the original intrinsic data.
They share the replay checks for fractions and pitch. Checked bins must
be a positive integer and inflated bins an integer from zero through the
number checked. The [collection tests](../tests/test_spiralcheck_collection.py)
cover malformed first and second runs, preservation of prior output and
different raw counts that give the same fraction.

## Enforce registered spiralcheck winding counts

On `ce0309ff`, changing `anchor10cov_pilot` to report nine scored windings
or 119 full-family windings in a copy of the 12-fit archive still produced
a verdict and replaced the prior report.

The [validation study](../scripts/analyse_spiralcheck_validation.py)
requires the [registered counts](preregistration/2026-09-24_spiralcheck_validation.md)
of 120 full-family and ten scored windings. Both collectors check the
reported count in each repeat before saving. New [pinned collections](../scripts/analyse_spiralcheck_pinned_replication.py)
record the scored count on every fit. The original pinned archive has no
counts, so replay accepts that format but rejects partial count coverage.
The [regression tests](../tests/test_spiralcheck_collection.py) cover both
formats and preservation of existing output. Both archived studies
replayed byte for byte against the base revision in the same environment.

## Verify spiralcheck winding IDs during collection

On `50b84ab7`, a synthetic scored report listing w119 through w128 in
`intrinsic.winding_ids` passed the count check because it still declared
ten windings. This omitted w129 from the [registered subset](preregistration/2026-09-24_spiralcheck_validation.md).

The [shared collector](../scripts/analyse_spiralcheck_validation.py)
now checks the sorted, distinct integer IDs in both runs. The scored
report must list exactly w120 through w129. The full family must include
those ten among its 120 IDs. The [collection tests](../tests/test_spiralcheck_collection.py)
cover malformed IDs and verify that either study preserves prior output
when a repeat reports the wrong subset.

## Retain winding IDs for spiralcheck replay

On `f90ddbab` a synthetic pinned collection received w120 through w129
but saved only the count. A replay could not check the scored subset.

New [validation](../scripts/analyse_spiralcheck_validation.py) and
[pinned](../scripts/analyse_spiralcheck_pinned_replication.py) collections
set `collection_version` to 2 and retain each fit's winding IDs alongside
the counts and metrics from the first run. The repeatability check still
compares both raw runs. Before computing study statistics, replay checks
every saved list against the same rules as collection. The [regression
tests](../tests/test_spiralcheck_collection.py) cover shifted lists,
partial records and loss of every list from a versioned collection.

Both original unversioned archives replayed byte for byte against the
base revision. They omit IDs, so verifying their historical subsets still
requires raw reports. Removing both the version and all lists makes a new
record indistinguishable from the older format.

## Read the surface layer from the requested render

On `ad19595f`, [automatic scale selection](../repro/sota_data/render_cli.py)
raised `IndexError` under `run[1]`. The [Scroll 3 reader](../repro/sota_data/scroll3_render.py)
could silently score a sibling instead. With synthetic renders under
`run[1]` and `run1`, it selected divisor 4 from the sibling instead of
divisor 2 from the requested directory.

Both readers now use the [rendered surface](../repro/sota_data/render_surface.py)
at `layers/30.tif` directly. This is the zero-offset plane in the 26-layer
detector render starting at 17. The [tests](../tests/test_surface_render_contracts.py)
check probe cleanup, scale choice, preview pixels and missing inputs.
Historical previews from paths containing glob characters need review
against the original renders before reuse.

## Score checkpoints from the requested model directory

On `c3587410`, requesting `run[1]` returned epoch 99 from `run1` and
missed the requested epoch 2. With `run?` or `run*`, the scorer pooled
epochs from both directories. This could change both the best and last
checkpoints reported for a run.

The [distillation reader](../repro/sota_data/distill_run.py) shared by
[cross-scroll scoring](../repro/sota_data/xscroll_run.py) now applies
the filename pattern inside the literal model directory. The
[regression tests](../tests/test_sota_distill_prep.py) give the sibling
a higher score and check that an empty requested directory still fails.
Before reusing historical scores from paths with glob characters, compare
the recorded epochs with the original checkpoint directory.

## Check the requested PHerc1667 render before resuming or scoring

On `6a65a9d2`, the [full-band scorer](../repro/sota_data/merged_fullband_score.py)
reported a chunk in `run[1]` as complete when only `run1` contained it.
Moving the same chunk into `run[1]` then made it invisible. Counting TIFFs
also allowed layer 43 to stand in for a missing layer 30.

The [renderer](../repro/sota_data/merged_fullband_render.py), incremental
scorer and [partial baseline](../repro/sota_data/columns_baseline.py) now
check the literal fragment path for the mask and each layer from 17 to
42. An incomplete existing chunk stops the renderer before it attempts
to republish that chunk. The [full-band tests](../tests/test_fullband_stitch.py)
now run in the curated suite.

This check verifies nonempty files. Decoding still checks image content
and shapes.

### Full-band prediction reuse

On `e77ac776`, replacing a checkpoint at the same path skipped inference,
and removing a render still left its cached chunk marked complete. The
[scorer](../repro/sota_data/merged_fullband_score.py) now checks the
checkpoint, mask and 26 layer hashes before reuse and again at stitching.
It publishes a versioned record with the prediction in one atomic rename.
Legacy per-chunk `.npy` files remain untouched and require fresh inference.

The checks read the inputs on every poll. Bump the cache version when the
inference recipe changes. Historical stitched maps and scorecards still
need independent provenance checks before reuse.

### Publish the full-band scorecard with its prediction

On `450337ce`, a successful scorer process that wrote no JSON returned
the previous run's metrics for a new map. A failed process could also
leave the old scorecard beside a replaced prediction.

The [full-band scorer](../repro/sota_data/merged_fullband_score.py) now
stages each model's map, preview and scorecard at fresh paths. A scoring
or preview failure leaves the previous outputs intact. Once publication
starts, the old card is removed before either file changes. An interrupted
replacement can leave files without a card, so rerun scoring in that case.

New cards record SHA-256 hashes for the map, preview, checkpoint and
render inputs in `fullband_provenance`. Compare those hashes before reuse.
The [regression tests](../tests/test_fullband_stitch.py) use synthetic
renders and a substitute scorer. Historical cards still need independent
verification. The hashes do not identify the external ScrollGT revision
or target data.

### Protect partial column predictions and scorecards

The [columns 17–19 baseline](../repro/sota_data/columns_baseline.py) still
returned old metrics on `81f46b5b` if ScrollGT exited successfully without
writing a card. A failed process replaced the preview. A successful run
overwrote and deleted any existing NPY at the temporary prediction name.

Both column baselines now [validate fresh scorecards and publish them
last](../repro/sota_data/column_scoring.py). The partial run stages its
NPY privately, retains just the PNG and JSON as before, and passes each
checkpoint explicitly. The [tests](../tests/test_fullband_stitch.py)
check both models, the partial grid origin and failure cleanup.

### Identify the inputs to partial column scores

On `0377c3d3`, the partial scorecard could not distinguish two checkpoint
versions at the same path. Changing a checkpoint, mask or layer during
inference still sent the prediction to ScrollGT.

New cards include `partial_provenance` with the fragment ID, grid origin
and SHA-256 hashes of the checkpoint, mask, ordered layers 17–42, temporary
NPY and published PNG. The baseline checks the checkpoint and render
before and after inference. A mismatch stops scoring for that model
and preserves its prior outputs. Both baselines use the same hashing
code. The full-band cache format is unchanged.

The partial run still deletes the temporary NPY. Its hash can verify a
separately saved copy. Recheck historical cards against original inputs
before reuse. These hashes do not identify the external ScrollGT revision
or target data.

### Identify the ScrollGT target used for column scores

On `99a77166`, changing one validity-mask pixel outside the scored
columns of a synthetic target left both the metrics and scorecard
identical. The [shared scorer](../repro/sota_data/column_scoring.py)
also accepted a report naming a different target.

Both baselines now record `target_sha256` for the files read by
[ScrollGT's column loader](https://github.com/jonmarrs/scrollgt/blob/c7b2f6f22566c33c6adaa39a03fa46f826f5318a/src/scrollgt/columns.py#L37-L47).
Each entry hashes the file bytes of `meta.json`, `columns.json` or
`valid_mask.png`. A null mask entry means the optional mask was absent.
A changed target snapshot or conflicting target ID stops publication.
The [tests](../tests/test_fullband_stitch.py) cover both scoring paths.

A synthetic prediction scored against the real PHerc1667 columns 17–19
verified all three hashes and preserved the original ScrollGT fields.
Historical scorecards still need independent verification. Record the
scorer revision separately because the hashes identify only target data.

### Identify the ScrollGT scorer used for column scores

On `e85661db`, column scorecards omitted the scorer revision. A
`scrollgt` package in the working directory also took precedence over
the configured checkout when Python launched the CLI.

The [shared scorer](../repro/sota_data/column_scoring.py) now runs a
private copy of the [ScrollGT Python sources](https://github.com/jonmarrs/scrollgt/tree/c7b2f6f22566c33c6adaa39a03fa46f826f5318a/src/scrollgt).
It excludes
cached bytecode and prevents the working directory from shadowing the
copy. Both baselines record `scrollgt_scorer.git_head` when available
and `scrollgt_scorer.source_sha256` keyed by package-relative path.
Compare the hashes even when the commits agree. Local edits can change
the scorer without changing HEAD.

The [column tests](../tests/test_fullband_stitch.py) cover local edits,
shadowing, missing source and non-Git copies. A synthetic prediction for
columns 17–19 verified all 11 Python source hashes against ScrollGT
`c7b2f6f2`. The snapshot assumes a pure Python scorer. It does not track
third-party dependencies. Historical cards still need separate evidence
of the scorer used.

### Identify the runtime used for column scores

On `c09251c7`, changing the NumPy version reported by a substitute
scorer left no trace in its scorecard. The [column tests](../tests/test_fullband_stitch.py)
reproduce this with identical source hashes and metrics.

The [runner](../repro/sota_data/_column_runner.py) now records Python
and the versions of NumPy, SciPy, scikit-learn and Pillow loaded in the
scoring process. Both baselines include these in `scrollgt_scorer.runtime`.
A null entry means the module was absent at completion or exposed no
version. A synthetic prediction scored against PHerc1667 columns 17–19
with ScrollGT `c7b2f6f2` verified all five versions and retained the
original score fields.

The list covers the [direct dependencies of that revision](https://github.com/jonmarrs/scrollgt/blob/c7b2f6f22566c33c6adaa39a03fa46f826f5318a/pyproject.toml).
Recheck it when ScrollGT changes. Transitive dependencies and native
builds remain untracked. Historical cards still need independent evidence
of the runtime used.

## Isolate augmentation ablation configs and checkpoints

On `529f1c45`, a failed trainer launch deleted an existing config,
checkpoint, step snapshot and backup matching the cleanup pattern.
A symlink at the temporary config path also let the harness overwrite
the incumbent before the trainer could check its output paths.

The [augmentation harness](../scripts/ablate_scroll_augmentations.py)
now creates a private directory for each cell inside the ablation log directory.
Cleanup stays inside that directory. Periodic learning curves remain
in separate cell directories even for repeated conditions and seeds.
The [isolation tests](../tests/test_ablation_harness_isolation.py) cover
prior files, linked configs, failed launches, stops and repeated runs.

The fixed per-cell log and summary CSV destinations are unchanged.
Check those paths for collisions before reusing them. A hard kill can
leave an unfinished cell directory. Verify no trainer is using it before
deciding whether to retain its contents.

### Check augmentation ablation logs and summary paths

On `235a9799`, a summary CSV could replace the incumbent, the selected
config, foundation weights or a cell log. Opening a linked log also
truncated the incumbent. Repeating a condition reused the first log.

The [harness](../scripts/ablate_scroll_augmentations.py) now checks
the CSV and all planned logs together before starting the first cell.
It uses the [trainer's path checks](../scripts/training/checkpoint_paths.py)
for loop state, the selected config and named local training inputs.
Each cell copies the same validated config. Repeated conditions use
distinct log names and matching CSV run IDs.

The [tests](../tests/test_ablation_harness_isolation.py) also cover links
introduced during training. The harness rechecks each log before its
cell and the output plan before writing the CSV under the checkout lock.
These checks assume serialized writers. They cannot prevent a path swap
between validation and opening a file. Separate invocations can still
replace ordinary reports at the same paths. Archive those reports before
rerunning if the earlier logs or CSV are needed.

### Check the opened ablation report before truncation

On `535f147b`, substituting a symlink or hard link to the incumbent
after the final path check let a cell log empty the checkpoint or the
summary CSV replace it with report data. The [regressions](../tests/test_ablation_harness_isolation.py)
use a temporary checkpoint and a stub trainer.

The [harness](../scripts/ablate_scroll_augmentations.py) now opens logs
and summaries without truncating or following a final symlink. It checks
the opened file descriptor for a regular file with one link, then truncates
and writes through that same descriptor. A rejected log stops the cell
before training. Replacing a regular report preserves its permissions.

Continue to serialize writers. Parent directory changes, substitution of
another ordinary file and new links after the descriptor check remain
outside this protection. A write failure can still leave a partial report.

### Publish complete ablation summaries

On `b231f449`, interrupting CSV generation after one row left a partial
summary and lost any previous results at that path. The
[harness](../scripts/ablate_scroll_augmentations.py) now writes and closes
a temporary file beside the summary, checks the destination again and
replaces it in one rename. The [regressions](../tests/test_ablation_harness_isolation.py)
cover interrupted writes, permissions, late links and rename failures.

The parent directory must be writable. Keep writers serialized and the
directory stable. A hard kill can leave a temporary file behind. Cell logs
still stream during training and may be incomplete after an interruption.

### Preserve the ablation summary on a stop before the first result

On `a3435e7c`, stopping the first cell replaced the previous experiment
with a header-only CSV. Atomic replacement protected against a failed
write, but the harness treated zero recorded rows as a complete summary.

The [harness](../scripts/ablate_scroll_augmentations.py) now leaves the CSV
path untouched in this case. A graceful stop still exits successfully and
publishes any rows already recorded, including failed or timed-out cells.
The [stop tests](../tests/test_ablation_harness_isolation.py) cover new and
existing destinations, a later stop and lock release. Live logs can still
be incomplete after a stop.

### Protect ablation inputs when clearing the shared result

On `2977a870`, selecting `run_result.json` as the base config let the
[harness](../scripts/ablate_scroll_augmentations.py) delete that config
before launching the first cell. The same happened to a foundation file
at that path. The output plan treated the result as a protected input
even though each cell clears it and the trainer writes it again.

The [path checks](../scripts/training/checkpoint_paths.py) now include
the shared result as a write for ablations. The harness rechecks it
before each cell and rejects linked or special files before reading
metrics. The [tests](../tests/test_ablation_harness_isolation.py) cover
config aliases, foundation weights, report collisions and links left by
successful and failed trainers.

Keep writers serialized. These checks cannot prevent a path change
between inspection and use. The main loop and standalone trainer retain
their existing result handling.

### Protect inputs when the trainer publishes metrics

On `16868a50`, the [trainer](../scripts/training/train.py) reached GPU
setup with its config or foundation weights at `run_result.json`. In a
synthetic CPU run, a link added after checkpoint saving redirected the
final JSON write into a weights file.

The [shared checks](../scripts/training/checkpoint_paths.py) now include
the result even for runs without a separate checkpoint or learning curve.
[Workspace inspection](WORKSPACE_STATUS.md) uses the same checks. The
trainer writes and syncs a temporary file, closes it, rechecks the output
plan and renames the file into place. The [training tests](../tests/test_training_data_sources.py)
cover early rejection, a late link and serialization failure.

Keep writers serialized and the directory writable. This protects result
publication only. It does not roll back checkpoints already saved or
change how the main loop clears stale results before starting a trainer.

### Check the shared result before loop cleanup and promotion

On `f9029b0d`, the [loop](../run_autoresearch_loop.py) deleted foundation
weights named by the sampled configuration when they occupied
`run_result.json`. A simulated trainer could also trigger promotion by
linking that path to an earlier success record.

The loop now runs the [training path checks](../scripts/training/checkpoint_paths.py)
before clearing the previous result or recording the trial. It stops the
shift on a conflict. After training it opens the result without following
a final symlink and checks the descriptor for a regular file with one
link. An unsafe result takes the existing crash recovery path. The
[cycle tests](../tests/test_autoresearch_measurement.py) cover input aliases,
stale results, linked decisions and restoration of the incumbent.

Keep writers serialized. A separate writer can still substitute a
different ordinary file. These checks do not authenticate the metrics
or bind a result to a specific cycle.

### Check the opened ablation result before reporting metrics

On `da083baa`, replacing `run_result.json` with a symlink or hard link
after the ablation path check let a simulated cell print an earlier
run's F1 of 0.98 as its own. The next path check stopped the sweep,
but the harness had already reported the cell as successful.

The [ablation harness](../scripts/ablate_scroll_augmentations.py) and
the main loop now share a [result reader](../scripts/training/checkpoint_paths.py)
that refuses final symlinks and checks the opened file before parsing it.
The [regressions](../tests/test_ablation_harness_isolation.py) check that
the harness rejects both substitutions before reporting the score, keeps
the previous CSV and releases the lock.

Keep writers serialized. Another ordinary file with one link can still
supply unrelated metrics. The result format has no per-cell identifier.

### Match ablation metrics to the launch that produced them

On `fae6fe3a`, a simulated second run of the same condition and seed
could replay the first run's ordinary JSON file. The harness reported
both cells as successful and replaced the summary. An untagged result
also counted, and a JSON list caused an uncaught exception.

The [harness](../scripts/ablate_scroll_augmentations.py) now generates a
fresh ID for each launch. The [wrapper](../scripts/train_with_new_augs.py)
passes it to the [trainer](../scripts/training/train.py), which includes
`ablation_cell_id` in the result only when supplied. A present result must
be an object with the expected ID. A mismatch stops the sweep before the
score is printed and preserves the previous CSV. A missing file still
produces `NO_RESULT`. See the [replay tests](../tests/test_ablation_harness_isolation.py)
and [CPU training tests](../tests/test_training_data_sources.py).

Keep writers serialized. The ID detects accidental substitutions and
does not authenticate a writer. The main loop still lacks a per-cycle
identifier. Existing CSV files and standalone training need no migration.

### Match promotion decisions to the current training cycle

On `76e41f57`, replaying an ordinary result from a failed launch after
cleanup let the next cycle promote. An untagged result and an ablation
result also triggered a simulated commit. A replayed non-improvement
reached the replicate rule.

The [loop](../run_autoresearch_loop.py) now records a fresh `cycle_id`
in each cycle's provenance and passes it to the training command.
The [trainer](../scripts/training/train.py) echoes the ID in
`run_result.json` only when supplied. The loop checks it before using
metrics or settling the incumbent. A mismatch follows crash recovery,
including restoration of the held model and removal of the failed
promotion's rows. The [cycle tests](../tests/test_autoresearch_measurement.py)
exercise both promotion paths. The [CPU tests](../tests/test_training_data_sources.py)
exercise the trainer CLI with and without an ID.

Restart the loop and trainer together when updating a research checkout.
Older history needs no migration. Keep writers serialized. The ID detects
accidental result substitution but does not authenticate a writer or
verify the contents of the checkpoint.

### Verify the promoted checkpoint before accepting the cycle

On `f7627f99`, a valid cycle ID and a success result let the loop
commit a configuration even after `best_model.pt` disappeared, changed
or became a symlink. The string `"false"` also counted as success.

For a direct loop promotion, the [trainer](../scripts/training/train.py)
now hashes the [staged file](../scripts/training/promotion.py) before
renaming it and includes `promoted_sha256` in the result. The
[loop](../run_autoresearch_loop.py) requires a boolean decision and
[checks the installed file](../scripts/training/checkpoint_paths.py)
before accepting a promotion. It also checks file identity, size and
change timestamps across the read. A mismatch triggers crash recovery. The
[cycle tests](../tests/test_autoresearch_measurement.py) cover restoration
of the held model and removal of failed promotion rows even if a first
checkpoint disappeared. A [CPU training test](../tests/test_training_data_sources.py)
replaces the file immediately after publication to check which bytes
the trainer hashed.

Deploy the loop and trainer together. Direct promotions add two streaming
reads of the promoted model. The replicate rule retains its separate
candidate checks. Keep writers serialized through commit. A digest does
not authenticate the writer or protect against changes after verification.
If the filesystem refused the initial hard link, the loop still cannot
restore the previous model.

### Preserve the held checkpoint on restart

On `aeff5113`, after an interrupted cycle, startup followed a symlink
from `best_model.pt` to `.best_model.pt.held` and deleted the only
checkpoint. A dangling hold could also raise `FileNotFoundError`, and
a missing incumbent prompted instructions to delete the hold.

The [loop](../run_autoresearch_loop.py) now checks both directory
entries without following symlinks. It releases the hold automatically
only when both names are regular files with the same device and inode.
If either entry is a symlink or a special file, or the
incumbent is missing, startup stops for inspection without suggesting
a deletion. The [restart tests](../tests/test_autoresearch_measurement.py)
also cover unchanged hard links and distinct regular checkpoints.

Keep writers serialized during recovery. Inspect both paths and the
promotion logs before restoring a checkpoint. Recovery still depends
on the initial hard link succeeding and cannot detect in-place changes
to the shared inode.

### Honor unresolved checkpoint holds during manual promotion

On `dd55b1bd`, the loop refused to restart with a dangling
`.best_model.pt.held` symlink, but manual promotion treated the hold as
absent. In two synthetic checkouts, `--apply` replaced the checkpoint,
updated the logs and committed the candidate despite the unresolved hold.

[Manual promotion](../scripts/promote_loop_candidate.py) now checks the
directory entry without following symlinks before acquiring the checkout
lock and again under the lock. Only a missing entry clears this check.
The [regressions](../tests/test_promote_loop_candidate.py) cover a hold
present at launch and one created between checks. Both leave the hold,
the five promotion files and Git HEAD unchanged.

Dry runs still check candidate eligibility only. Resolve any leftover
hold before applying a candidate and keep writers serialized. The lock
cannot prevent another process that ignores it from creating a hold
after the second check.

### Isolate checkpoint promotion and rollback writes

The [temporary path collision](#isolate-augmentation-ablation-configs-and-checkpoints)
also affected the [promotion helper](../scripts/promote_loop_candidate.py).
On `4d5ebb52`, manual promotion replaced an existing file at
`.best_model.pt.promote.tmp`. A symlink or hard link there redirected
checkpoint bytes into an unrelated file. After an append failed, rollback
also wrote through a symlink at `.results.tsv.promote.tmp`.

Manual and replicate-rule promotions now stage each replacement in a
private directory beside its destination. The helper preserves permissions,
syncs the file and renames it into place. The [tests](../tests/test_promote_loop_candidate.py)
cover existing entries, cleanup after a partial write and log restoration.

Each rename covers one file. Keep writers serialized and inspect the final
log paths before promotion because the append operations still follow links.
A hard kill can leave a staging directory behind.

### Check the opened log before appending promotion rows

On `24bca860`, manual promotion followed symlinks and hard links at
`results.tsv` and `prize_readiness.tsv` and appended to unrelated files.
Replacing the second log after preflight also redirected a write or let
the row go under the wrong header. With missing logs allowed, the
replicate rule created a file through a dangling symlink. Review also
found that a missing final line break joined a new row to the header
or the preceding row.

The [shared helper](../scripts/promote_loop_candidate.py) checks the
opened file before reading its header. It refuses final symlinks,
multiple links and special files. At append time it checks the header
and final line break on the same descriptor used to write the row.
Inspect and repair an unterminated log before retrying. Only the replicate rule
can create missing logs, using exclusive creation. The
[tests](../tests/test_promote_loop_candidate.py) cover early refusal
and rollback of the model and first log after a late refusal.

Keep writers serialized. Another ordinary file with the expected header
can still pass. Backup and restore assume stable paths. The trainer's
separate [TSV writer](../scripts/training/train.py) still follows links
and rotates logs with older headers. Review that path separately.

### Protect trainer logs during append and rotation

On `f998ff7c`, the [trainer](../scripts/training/train.py) followed
linked TSV paths and joined new rows to incomplete lines. Two header
changes within a second also overwrote the first archive. Synthetic
promotions published checkpoints even with a dangling promotion log.

The trainer and manual promotion now share [TSV file checks](../scripts/training/tsv_logs.py).
The trainer checks both promotion logs before saving checkpoints. For
history and promotion rows it checks and appends through one descriptor,
rejects links and partial lines, and creates new logs exclusively. A
different header still triggers rotation. If an archive name is taken,
the trainer adds a numeric suffix.

The [writer tests](../tests/test_training_step_contracts.py) cover links,
partial lines, repeated rotation and a substitution after rotation.
[CPU training tests](../tests/test_training_data_sources.py) check that
unsafe promotion logs stop publication. Keep writers serialized. A
failure after preflight can still leave a saved checkpoint or a partial
set of rows. The loop's separate log snapshots and crash recovery still
assume stable paths.

### Check promotion logs during loop recovery

On `f1b79b33`, replacing a promotion log with a symlink or hard link
after the snapshot let rollback truncate an unrelated file sharing
the old prefix. The loop also removed linked entries at previously
absent paths and restored linked archives with matching bytes.

The [loop](../run_autoresearch_loop.py) skips unsafe snapshots with a
warning. It checks each opened log or archive before reading it and
rechecks the directory entry before making changes. It trims a partial
append through the same descriptor it read. An unsafe log stays in
place for inspection while recovery continues on the other log.
The [regressions](../tests/test_autoresearch_measurement.py) cover
linked paths, a substitution after reading and interrupted writes.

Keep writers serialized. The last path check and a rename or removal
are separate operations. A regular replacement with the same prefix
can still look like an append, and a new regular file where no log
existed can still look like the trainer's output.

### Identify the original promotion log during rollback

On `0ac5485c`, the [loop](../run_autoresearch_loop.py) truncated a
replacement file that began with the old log's bytes. An empty original
let rollback erase the entire replacement. If an unrelated archive had
identical bytes, rollback could move that archive over the current log.

The loop keeps a read descriptor for each existing log until settlement
so the filesystem cannot reuse its inode during the cycle. Rollback
trims only the original file with its prefix intact. To undo a rotation
it requires the original file and an exact match to the saved bytes.
The [tests](../tests/test_autoresearch_measurement.py) cover replacement,
duplicate archives and rewrites in place.

The [new log checks](#preserve-unrelated-files-during-log-recovery)
below also apply after rotation. [Existing log checks](#preserve-unrelated-appends-to-existing-promotion-logs)
cover appends to the original file.

### Keep promotion backups open through rollback

On `c5795be5`, removing the backup of `best_model.pt` before a failed
log append or history write made rollback delete the live checkpoint.
Replacing that backup with a symlink or a different file installed
unrelated bytes. Rollback inferred which originals existed by inspecting
the backup directory after the failure.

[Manual and replicate promotion](../scripts/promote_loop_candidate.py)
now record which logs were absent, check for single-link regular files
when copying originals and create backups exclusively. They keep the
backup files open until the writes finish. Rollback reads from those
handles even when the directory entries change. The
[tests](../tests/test_promote_loop_candidate.py) cover both failure
stages, linked originals and a late backup for a previously absent log.

Keep writers serialized. Open handles cannot prevent in-place edits,
identify another writer's changes at the live paths or repair a deleted
backup after the process exits. A Git failure still leaves the promotion
on disk for the operator to inspect.

### Isolate promotion rollback from in-place backup edits

On `77e23a5e`, overwriting files in the promotion backup directory
without replacing their directory entries corrupted all five live files
when the second log append failed. Both truncation and same-length edits
affected manual and replicate-rule rollback.

[Promotion](../scripts/promote_loop_candidate.py) now keeps private
rollback snapshots separate from the operator's backup directory entries.
Manual and [replicate](../scripts/training/replicate_rule.py) promotion
reuse the validated checkpoint bytes after comparing the current file
in chunks. Other snapshots spill to a temporary file above 1 MiB. This
also covers callers that do not supply the original checkpoint bytes.
The [tests](../tests/test_promote_loop_candidate.py) exercise both forms
of corruption, a large log and changes beyond the first checkpoint chunk.

Keep writers serialized. These snapshots last only through the promotion
writes. They cannot repair damaged operator backups after exit or protect
another writer's changes at the live destinations.

### Preserve late and replaced logs during replicate promotion

On `e5110c58`, [replicate promotion](../scripts/promote_loop_candidate.py)
appended to a log that appeared after backup if its header matched.
An earlier failure could instead delete that log without ever opening it.
Rollback also deleted a replacement at the path of a newly created log.

For logs missing at backup, promotion now requires exclusive creation.
It holds the file open and checks that the directory entry still names
that file with a single link before reporting success or removing it
during rollback. The [tests](../tests/test_promote_loop_candidate.py)
cover late creation, replacement with a regular file or link, and
removal during the second append. The [live replicate tests](../tests/test_replicate_rule_live.py)
also check cleanup of the promotion's own logs after failure.

Keep writers serialized. A path can still change between the last
check and removal. File identity cannot distinguish edits in place.
Rollback of files present at backup still assumes stable destinations.

### Check the contents of newly created replicate logs

On `ff6cb259`, an append, same-length edit or truncation of a new
`results.tsv` during the second append went undetected. Promotion either
reported success or deleted the edited log when the second append failed.

[Promotion](../scripts/promote_loop_candidate.py) now checks the open
file and its expected bytes before writing, before reporting success
and before removing a new log on rollback. New logs use append mode
with exclusive creation so the first write preserves intervening data.
The [tests](../tests/test_promote_loop_candidate.py) also cover an edit
before the first write and cleanup after a short write.

Keep writers serialized. If another writer intervenes, the preserved log
may contain output from both writers and needs inspection. The check and
removal are separate operations. Rollback of files already present at
backup still assumes stable destinations.

### Leave untouched files alone during promotion rollback

On `299ac630`, a failure during the first log append overwrote edits to
the configuration and second log and recreated a deleted history file.
This also happened in replicate promotion, which never writes the
configuration or history. A failure during manual configuration
replacement likewise restored history before promotion had reached it.

[Promotion](../scripts/promote_loop_candidate.py) still saves all operator
backups. It now registers each existing destination for rollback just
before attempting its write, so even a write that fails after publishing
its changes can be undone. The [tests](../tests/test_promote_loop_candidate.py)
cover both promotion paths and interruptions after configuration and
history replacement. Rollback still restores the model, configuration
and history before logs so an error restoring a log cannot split the
model from its configuration.

Keep writers serialized. Another writer's changes to an existing
destination can still be lost once promotion attempts to write it.

### Identify existing promotion logs through rollback

On `6860f93d`, replacing an existing `results.tsv` after backup with
another file bearing the expected header let both manual and replicate
promotion append to the replacement. Swapping the file after the append
also went undetected. A failed second append caused rollback to overwrite
the replacement with the original log.

[Promotion](../scripts/promote_loop_candidate.py) now holds the original
log open from backup through rollback. It checks the append descriptor
against that file and verifies the live path before accepting promotion
or restoring the log. Review caught an overwrite during the rollback
copy, so promotion checks again just before renaming the staged file.
The [tests](../tests/test_promote_loop_candidate.py)
cover both promotion paths and preserve replacements even when a link
or invalid header triggers refusal. Inspect any changed log before retrying.

Keep writers serialized. This does not detect edits in place to an existing
log or changes before backup. A path can still change between inspection
and replacement. A moved original may retain the promotion row.

### Check existing promotion logs for edits in place

On `a3caa98d`, an edit to an existing log could pass the identity check
without replacing the file. Manual and replicate promotion accepted a
same-length edit beyond the first MiB. Rollback could erase another
writer's changes, including edits made while staging a restore.

[Promotion](../scripts/promote_loop_candidate.py) now compares the log
with the private rollback snapshot in 1 MiB chunks and checks the exact
bytes it appended. It checks before writing, before accepting the
promotion and before restoring the log. The [tests](../tests/test_promote_loop_candidate.py)
cover changes to earlier rows, edits to the appended row, short writes
and changes during comparison and rollback.

Keep writers serialized. Each comparison reads the log again. Timestamp
checks can miss changes during a scan on coarse filesystems, and a write
can still race the final check. Inspect a preserved log before retrying
because it may include both writers' data. Edits before backup and changes
to other promotion destinations remain separate concerns.

### Preserve configuration and history edits during manual promotion

On `9d8fcc75`, manual promotion could overwrite changes to `config.json`
and `autoresearch_history.json` after reading them. Edits after replacement
could enter the promotion commit or disappear on rollback.

[Manual promotion](../scripts/promote_loop_candidate.py) now compares the
backups with the bytes used for validation and history updates. It checks
the original file and contents before each rename, then tracks the staged
file and bytes for rollback and the final check after scanning both logs.
The [tests](../tests/test_promote_loop_candidate.py) cover edits before
backup, during staging, after replacement and during rollback. They also
cover removal and replacement during the final log scan.

Keep writers serialized through the Git commit. Checks and renames are
separate operations, and Git can still see changes after the final check.
Inspect any preserved edits before retrying. This change leaves checkpoint
replacement and the replicate rule's write set unchanged.

### Preserve checkpoint edits during manual and replicate promotion

On `1c0787f8`, both promotion paths could overwrite changes to
`best_model.pt` after backup. A later edit could enter the manual commit
or disappear on rollback.

The [promotion helper](../scripts/promote_loop_candidate.py) now checks
the staged checkpoint against the validated candidate bytes and rechecks
the incumbent before replacement. It tracks the published file and bytes
through the final log scans and rollback. The [tests](../tests/test_promote_loop_candidate.py)
cover edits during staging and after publication, removal, replacement
with identical bytes, and damaged output beyond the first MiB.

These checks add full checkpoint reads in bounded chunks. Keep writers
serialized through commit because checks, renames and Git operations
remain separate. Inspect preserved edits and the operator backups before
retrying a failed promotion.

### Keep promotion logs open from header validation through backup

On `b24fe3e4`, manual and replicate promotion reopened the log paths
after checking their headers. Both accepted replacements and edits
before backup. Replicate promotion also recreated a removed log or
appended to a log that appeared after the check.

[Promotion](../scripts/promote_loop_candidate.py) now takes each backup
from the descriptor used for header validation. It checks the file's
identity, link count, size and timestamps before copying and rechecks
both paths after backup, before publishing the checkpoint. It also
remembers which logs were absent. The [tests](../tests/test_promote_loop_candidate.py)
cover identical replacements, same-length edits, changes during copying,
removal and creation. They verify that refusal leaves the original
checkpoint in place.

The [backup content check](#compare-promotion-log-bytes-after-backup)
below covers same-size edits on filesystems with coarse timestamps.

### Preserve staged edits on manual promotion paths

On `b657bb5e`, manual promotion replaced Git index entries for
`config.json`, `best_model.pt` and `autoresearch_history.json` even when
the operator had staged different content. A failed `git add` also
triggered a reset that could erase another process's staged deletion.

[Manual promotion](../scripts/promote_loop_candidate.py) now checks those
three paths before creating backups and again while it can still roll
back its writes. It refuses staged changes and stops if it cannot check
the index. It only unstages the promotion after a successful add followed
by a failed commit. The [tests](../tests/test_promote_loop_candidate.py)
cover early and late edits, failed index checks, failed adds and failed
commits with unrelated staged work.

Keep Git writers serialized through commit. The checks do not lock the
index across Git commands. A failed add or commit still leaves the
promotion on disk for inspection. The automated loop has a separate
commit path and is unchanged.

### Preserve staged edits during automated promotion commits

On `081cc3af`, the automated loop's `git add` overwrote staged edits
and deletions on each of the three promotion paths. A rejecting commit
hook also left the operator's version missing from the index.

The [loop](../run_autoresearch_loop.py) now checks for staged changes to
`config.json`, `best_model.pt` and `autoresearch_history.json` before
staging a promotion. It skips the commit on a conflict or failed index
check. The [tests](../tests/test_autoresearch_measurement.py) compare the
complete staged tree and HEAD in temporary repositories and verify the
sprint log after an improvement. Unrelated staged changes remain allowed.

This check happens after the loop updates the working files. If the log
reports a conflict, inspect the staged version and the promoted files on
disk before committing. Keep Git writers serialized through commit
because the index check and subsequent commands are separate operations.

### Preserve checkpoint holds that appear after startup

On `962dce65`, a cycle could delete a hold created after the startup
check. If another writer created the hold during the hard link call,
the loop ran without a hold and later deleted the other writer's file.
A failed cycle could also restore a replacement hold as `best_model.pt`.

The [loop](../run_autoresearch_loop.py) checks for a hold before clearing
the previous result and refuses collisions before training. It keeps
the original checkpoint open through settlement and checks the hold's
identity before restoration or removal. The [tests](../tests/test_autoresearch_measurement.py)
cover regular files, dangling links, first cycles, unsupported hard links
and substitution while moving a failed checkpoint aside.

### Verify held checkpoint contents before recovery

On `30b7a5a9`, editing the hold in place preserved its inode. A failed
cycle restored the edited bytes over the candidate, and a successful
cycle deleted the edited hold. The loop now hashes the open incumbent
for cycle provenance and checks it again before settlement. An unstable
or unreadable initial digest stops launch. If verification fails after
training, the loop leaves the checkpoints and promotion logs for inspection.
It rechecks identity, size and timestamps after moving a failed candidate
aside so a late edit can still stop restoration.

Keep writers serialized. Checks and renames remain separate. A hard link
cannot recover overwritten bytes, and a restart loses the in-memory digest.
Inspect both checkpoint paths, any failed-run file and the promotion logs
if recovery reports a changed hold. A filesystem without hard links still
cannot restore the incumbent.

### Compare promotion log bytes after backup

On `9e42d326`, a same-size edit within one timestamp tick could become
the backup that manual and replicate promotion trusted. An edit just
after copying could trigger rollback only after checkpoint replacement.

[Promotion](../scripts/promote_loop_candidate.py) now takes its private
rollback snapshot when it checks each log, uses those bytes for the
operator backup and compares the live log with that snapshot before
publishing the checkpoint. The [regression tests](../tests/test_promote_loop_candidate.py)
simulate unchanged timestamps and edit a row beyond the first MiB.
They check that the original checkpoint stays in place, the live edit
survives and the backup contains the preflight bytes.

Keep writers serialized through commit. Changes during initial capture
or after the last comparison can still escape detection. Inspect any
partial operator backups before retrying.

### Preserve unrelated files during log recovery

On `31b706bb`, a failed cycle could delete operator notes at a previously
absent log path or overwrite them when restoring a rotated log. The
[loop](../run_autoresearch_loop.py) now checks the expected TSV header,
timestamp format and field count before discarding a newly created log.
It accepts interrupted writes and rejects extra rows. It checks the
file identity, size and timestamps again before removal or replacement.
The [tests](../tests/test_autoresearch_measurement.py) use the trainer's
writer and verify that unrelated files and original archives survive.

A matching row or partial write cannot prove who wrote it. Keep writers
serialized through recovery and inspect logs flagged as changed.

### Preserve unrelated appends to existing promotion logs

On `f8dc9f3c`, rollback truncated any append to an original log with an
intact prefix. This erased operator notes and multiple rows even though
the trainer appends at most one row per promotion.

The [loop](../run_autoresearch_loop.py) compares the saved prefix in
chunks, checks that the trainer could append to the original header and
line ending, then checks the added bytes as one complete or interrupted
row. It rechecks the file identity, size and timestamps before trimming.
The [tests](../tests/test_autoresearch_measurement.py) cover late changes,
large rows and the trainer's three accepted line endings.

### Check the trial configuration before undoing a promotion row

On `7d4a19c4`, rollback could discard a row from a different trial
because its timestamp and column count matched the trainer's format.
This affected new, existing and rotated logs.

The [loop](../run_autoresearch_loop.py) now captures the expected JSON
configuration before launch. Recovery checks the row's final field in
chunks. A complete row must match through the newline. An interrupted
write must match every configuration byte present. The
[tests](../tests/test_autoresearch_measurement.py) cover different
learning rates, changes beyond 64 KiB, partial writes and continued
recovery of the other log.

Keep writers serialized. A writer using the same configuration or an
identical prefix can still be mistaken for the trainer. Changes after the
last check can still race recovery. Inspect preserved logs before retrying.

## Keep cycle-length comparisons when an interval is unavailable

The constant-score issue from the anchor analysis also affected the
[cycle-length report](../scripts/cycle_length_gain.py), which computes
its own Welch intervals. On `788e10ab`, two constant arms caused division
by zero. Removing all scored cycles from one arm in the steps-held
comparison raised `StatisticsError` and lost the full comparison too.

The report now keeps the counts and gives the mean difference whenever
both arms have scores. Missing statistics and readings are JSON `null`.
The [tests](../tests/test_cycle_length_gain.py) cover empty and constant
arms, a valid interval with variation in just one arm, and preservation
of adjacent comparisons. Historical reports are unchanged. Check other
Welch implementations separately before using them on constant scores.

## Keep undefined tests out of the unchanged-control audit

On `c0cee172`, the [control audit](../scripts/loop_unchanged_control_audit.py)
wrote `NaN` for equal constant time-matched scores. With a fixed gap of
−0.004 it reported an infinite t statistic and a p-value of zero.

The audit now uses the registered analysis's Welch helper. It retains the
matched difference and writes JSON `null` for undefined t statistics and
p-values. A flat series of other tweaks has zero drift and no drift
p-value. Drift still requires distinct times. The [tests](../tests/test_loop_unchanged_control_audit.py)
also cover variation in one arm. The registered reading and historical
reports are unchanged.

Review [the gap mechanism comparison](../scripts/analyse_gap_fix_mechanism.py)
separately. It calls Welch's test directly and prints the historical
interpretation regardless of the measurements supplied.

## Report the measured gap-expander comparison

On `7f47e12d`, twelve synthetic fits showed 80% more ink and 50% fewer
duplicated cells. The [comparison](../scripts/analyse_gap_fix_mechanism.py)
still printed a 10% ink loss and claimed duplication had not fallen.
Constant groups produced `NaN` or a misleading zero p-value. A baseline
without duplicated cells caused division by zero.

The command now reports the measured table and leaves the interpretation
in the [original study](../reports/the_gap_fix_does_not_remove_duplicated_coverage.md).
A zero baseline leaves relative change unavailable. Two constant groups
leave the Welch p-value unavailable. The table uses `N/A` and JSON uses
`null`. The [tests](../tests/test_analyse_gap_fix_mechanism.py) cover
these cases, empty winding dumps and preservation of an existing report
on invalid input.

Use quantization 4 first when dumping windings. The row count is checked
against the overlap summary, but a dump from another fit or resolution
with the same count still needs source verification.

## Verify winding dumps against their overlap summaries

On `1f283357`, substituting four different winding triples for the four
baseline rows changed the reported outer-duplication decrease from 50%
to 40%. Quantizations 8 and 4 could also have identical row counts.

Run the [overlap tool](../scripts/measure_winding_overlap.py) with
`--quant 4 --dump-windings w_<tag>.npy --out ovw_<tag>.json` for each
fit. The summary records the first quantization and the SHA-256 digest
of the saved file. The [comparison](../scripts/analyse_gap_fix_mechanism.py)
checks both before using the same bytes. It preserves existing reports
on a mismatch. The [producer tests](../tests/test_measure_winding_overlap.py)
and [reader tests](../tests/test_analyse_gap_fix_mechanism.py) run in the
curated suite.

For historical summaries missing the entire dump record, the explicit
`--allow-legacy-windings` option warns for each unverified fit. It cannot
override a failed check. Verify the source meshes and ink metrics
separately. A summary and dump moved together under a different fit name
can still agree with each other.

## Check the fit identity of each winding summary

On `bdd35c35`, copying both `gap133` files over the `baseline01` summary
and dump changed the synthetic outer-duplication decrease from 50% to
45.45%. The digest still matched.

The [overlap tool](../scripts/measure_winding_overlap.py) records the
distinct tags in the `wNNN_spliced_<tag>` mesh names. The
[comparison](../scripts/analyse_gap_fix_mechanism.py) checks for exactly
the requested tag and rejects conflicting fitted-directory and run names.
For older summaries without mesh tags, the recorded directory must be
`fitted_<tag>`, as in the [twelve archived fit paths](../reports/spiralcheck_pinned/collected.json).
Regenerate ambiguous summaries from tagged meshes. The legacy winding
option only permits missing dump metadata.

The [reader tests](../tests/test_analyse_gap_fix_mechanism.py) cover
renamed pairs, mixed tags and relocated sources. Names cannot distinguish
reruns under the same tag. Matching the mesh contents to the exact ink
render still needs separate verification.

## Check scored mesh coordinates across reruns of the same fit

On `7a2dbdfd`, a different x plane at w120 or z plane at w129 in the
render work directory passed the comparison under the original fit tag.
An extra winding passed too.

The [overlap tool](../scripts/measure_winding_overlap.py) now records
SHA-256 hashes of the same TIFF bytes it decodes. The
[comparison](../scripts/analyse_gap_fix_mechanism.py) checks the ten
spliced windings in `outer_<tag>/meshes` and all 30 coordinate files
against the full fit. Other fit windings need no render copies. The
[tests](../tests/test_analyse_gap_fix_mechanism.py) cover changed planes,
extra windings, incomplete metadata and preservation of existing output.

Regenerate older summaries with their winding dumps. For historical
inputs, `--allow-legacy-windings` now also permits an absent mesh hash
record with a warning. It cannot override incomplete or conflicting
hashes. Keep the copied meshes unchanged. Their current contents do not
establish which files produced historical ink slices. Recording that link
at render and scoring time remains open.

## Check copied outer meshes against the requested fit before reuse

On `2ab4dc5a`, changing one byte of the fitted w120 z plane under the same
tag left the old copy eligible for rendering. With valid metrics the
direct, retry and sequence drivers all accepted the old score.

The [outer driver](../repro/spiral_render/run_outer_arms.sh) now checks
the requested mesh names and all three coordinate files against the
source fit before rendering and again before scoring. All three drivers
require this comparison to resume a completed arm. The
[regressions](../tests/test_spiral_driver_failures.py) cover stale copies,
unverifiable inputs, changes during rendering and a matching subset of
a larger fit.

These checks compare files at the time of each check. They cannot detect
replacement of both copies together or establish the origin of historical
slices. Recording the mesh, slice and metrics hashes together remains open.

## Link outer scores to the files observed during rendering and scoring

On `38c0d62b`, replacing both copies of a mesh, changing a TIFF slice,
removing a JPEG or rewriting valid metrics still allowed the driver to
resume the old score. A strip change during scoring also went unnoticed.

The [outer driver](../repro/spiral_render/run_outer_arms.sh) now records
SHA-256 hashes in `outer_score.json` before rendering, before scoring and
after successful scoring. The [driver tests](../tests/test_spiral_driver_failures.py)
cover changes between stages and all three resume paths. The
[gap analysis](../scripts/analyse_gap_fix_mechanism.py) checks the same
record against the measured mesh subset, rendered files and metrics
before writing a report, including in legacy winding mode.

Keep the record and all files together. Historical arms without a record
still lack this evidence. Check preexisting slices and strips separately
before attributing them to a new render. Extending verification to other
score readers and standalone scoring remains open.

## Verify recorded scores before using shared ink counts

On `6581f928`, replacing a recorded foreground count of 120 with 190
and updating the strip total to agree changed the synthetic two-fit
[noise floor](../scripts/measure_noise_floor.py) from 0.1286 to 0.4389.
The command also rewrote the report with a missing strip or a pending
score record.

The [shared reader](../repro/spiral_render/artifacts.py) now checks
`outer_score.json` when reading an arm's `ink_metric/metrics.json`.
It verifies the copied winding meshes, TIFF slices, JPEG strips and
the same metrics bytes it counts. Historical summaries without a
record retain their previous checks. The scorer can still validate
new metrics before the driver completes the record.

The [regressions](../tests/test_measure_noise_floor.py) check that bad
inputs stop the command before it prints estimates or replaces a report.
Standalone scoring and readers that parse metrics directly still need
separate review. Original fit data was unavailable.

## Protect recorded outer scores from standalone cleanup

On `0d523682`, running the [standalone scorer](../repro/spiral_render/score_arms.sh)
with a failing interpreter deleted a completed arm's metrics and left
`outer_score.json` pointing to a missing file. Pending, malformed and
dangling records also allowed cleanup.

The scorer now checks each arm before clearing either metrics directory.
Standalone calls refuse recorded arms. The [outer driver](../repro/spiral_render/run_outer_arms.sh)
passes the digest of the pending scoring record it wrote. A missing,
changed or completed record stops that handoff. The
[tests](../tests/test_spiral_driver_failures.py) use temporary directories
and a local scorer substitute.

Keep one writer per arm. Standalone scores without a record still lack
render provenance. Review launchers that copy whole work directories
before using recorded arms as templates, and check remaining readers
that parse metrics directly.

## Verify the consensus re-test before reporting a verdict

On `e0c479d4`, changing a recorded foreground count from 3,000,000 to
4,000,000 along with its strip total changed a synthetic verdict from
`CONFIRMED` to `VOID`. A pending record and a missing strip still allowed
confirmation. Sparse maps produced two undefined correlations and a
`REFUTED` verdict.

The [analysis](../scripts/analyse_consensus_retest.py) now checks each
ink count and any score record through the shared reader. It requires
both forward correlations to be finite before reporting either comparison.
The [launcher](../repro/spiral_render/run_consensus_analysis_when_ready.sh)
now passes the same root it polled, requires clearance before the deadline
and propagates control and analysis failures. Previously it could exit
successfully and announce a report even when analysis exited 2.

The [analysis tests](../tests/test_analyse_consensus_retest.py) use synthetic
maps and the [launcher tests](../tests/test_consensus_analysis_waiter.py)
substitute local commands. Existing records do not cover prediction masks
or flattened coordinate maps. Review those inputs, the study-specific
40–55% nonzero range (the shared strip check treats coverage as advisory)
and remaining direct metrics readers separately. No historical verdict
was recomputed.

## Enforce the registered strip coverage in the consensus re-test

On `b004dd83`, the [consensus analysis](../scripts/analyse_consensus_retest.py)
reported `CONFIRMED` on synthetic data with 39.975%, 55.025% or 75% nonzero
pixels in one new arm. The first two values round to the limits in the
strip log. The [registration](preregistration/2026-09-14_consensus_retest_calibrated.md)
requires 40–55% in each of s7, s8 and s9.

The analysis now checks the unrounded fraction across all tiles of each
new arm before loading volume maps. It records the limits and fractions
in the verdict JSON. The [launcher](../repro/spiral_render/run_consensus_analysis_when_ready.sh)
uses that same check. The [general strip check](../scripts/check_strip_nonblank.py)
keeps its advisory coverage range and its full-tile p95 rule.

The [regressions](../tests/test_analyse_consensus_retest.py) use generated
JPEGs and synthetic maps. No historical verdict was recomputed. The score
record still does not bind the prediction overlays, masks or flattened
coordinates. Those inputs and other direct metrics readers need review.

## Verify placement inputs alongside recorded outer scores

On `b768d1f1`, reversing the three new prediction masks left their
foreground counts unchanged but changed a synthetic consensus verdict
from `CONFIRMED` to `REFUTED`. The old score records still passed.

The [outer driver records](../repro/spiral_render/README.md) now cover
flattened coordinate TIFFs before scoring and prediction masks and
overlays after scoring. The [shared verifier](../repro/spiral_render/artifacts.py)
checks these file sets on reuse. [Driver tests](../tests/test_spiral_driver_failures.py)
cover changes during scoring and on resume. [Consensus tests](../tests/test_analyse_consensus_retest.py)
check that changed inputs cannot replace an existing verdict.

Historical records lack this evidence. No original study data was
recomputed. Keep one writer per arm. The record checks file contents at
stage boundaries and cannot establish which process produced them.
Standalone runs and readers that bypass the shared verifier still need
review.

## Recheck the saved fiber comparisons behind Villa #2711

On `19c152c1`, the [finding 140 recorder](../scripts/afv_generator_join_line.py)
accepted a saved zone runtime of 1 second while the stitch check still
reported 1,087.6 seconds. It also returned `LINE_KEEPS_THE_GAIN` after
a confirmation cube's own baseline match was changed to false. The
resume script skips existing rows, so the final recorder must check them.

For [addendum 10](preregistration/2026-11-27_afv_generator_seam_repair.md),
the recorder rechecks the main row against addendum 9, the stitcher's
baseline match, saved reproduction status, input identifiers and hashes,
runtime consistency and fiber loss counts. It withholds summaries and
returns `DOES_NOT_RUN` for failed controls or an incomplete comparison.
The [regressions](../tests/test_afv_generator_join_line.py) reconstruct
the original report from its published rows and change scratch copies only.

These checks compare recorded evidence. They cannot detect coordinated
changes to both timing fields or verify which predictions generated a row.
The original reports, stitching algorithm and measured costs are unchanged.

## Preserve fiber geometry when reading generator output

The [AFV reader](../scripts/afv_to_labels.py) feeds ScrollGT scoring and
the December #2711 comparison between generated paths and fitter inputs.
On `4e72a0d5`, deleting the middle block of a three-block test fiber left a
file marked complete. The reader silently connected the remaining pieces.
A changed shared endpoint also went undetected because the reader always
dropped the next block's first vertex.

For each selected fiber, check the [AFV block contract](https://github.com/ScrollPrize/villa/blob/ccb431818fa68059138f2c964ae299fc474ff116/volume-cartographer/docs/fiber-collections.md#L118-L121)
and catalog point count before scoring. The [regressions](../tests/test_afv_to_labels.py)
exercise whole-file and spatially selected reads. This establishes structural
consistency of returned paths only. It cannot detect a missing spatial index
entry or establish whether a path improves a fitted surface. No previous
measurement has been identified as corrupt.

## Check AFV coordinates before a native import comparison

In the December #2711 downstream check, an AFV written with an empty
`root` passed the local block checks on `d412cc80`. The
[native importer](https://github.com/ScrollPrize/villa/blob/728f25be9a086c530cfaed82836b3da0036dc1db/vc_object_store/src/imports/AfvSource.cpp#L57-L66)
rejected the same file because it lacked the XYZ voxel declaration.
Use the generator's full frame and root when writing comparison files.
Do not infer the units from a successful rasterization.

For these comparisons, pass `--require-native-frame` to
[afv_to_labels.py](../scripts/afv_to_labels.py) or use
`read_afv(path, require_native_frame=True)`. This checks level zero,
unit scale and explicit XYZ voxel order and units before selecting
fibers. Existing scoring calls retain their original behavior.
The [tests](../tests/test_afv_to_labels.py) include an empty spatial
selection and a refusal before label output. A coordinate check cannot
establish volume identity, validate the rest of the native schema or
replace native readback. Link refresh and matched surface fits remain open.

## Keep raw CT windows separate by scan

The December #2711 placement check compares the pilot cube against
[raw Scroll 3 slices](../scripts/raw_tiff_region.py). On `104f2e85`,
a shared cache returned Scroll 1 pixels for Scroll 3 at the same Z,
Y and X window. The reader used only the window coordinates as a key.
A cache hit could therefore invalidate a volume check without fetching
the requested scan.

Group cached windows by the scan URL and slice filename width. Old flat
entries have no source record, so the first read fetches a new window
and leaves the old files alone. [Offline tests](../tests/test_raw_tiff_region.py)
cover both scans, repeat reads and a changed source. This does not detect
changed content behind an unchanged URL. No previous measurement is
known to have used the wrong pixels. Matched surface coverage and
refreshed links remain separate questions.

## Verify spatial coverage before selecting AFV blocks

The December #2711 mesh comparison needs to distinguish a path outside
the slab from a missing spatial entry. On `05f78ef7`, deleting one
`block_bounds` row in a scratch copy left the full read unchanged and
silently excluded a path from the regional read. The file still declared
itself complete and passed the native frame check.

For regional comparisons use `--verify-block-index` on
[afv_to_labels.py](../scripts/afv_to_labels.py) or pass
`verify_block_index=True` to `read_afv`. This reads every stored block
before selection, one at a time, so it is opt-in. Each indexed box must
contain the vertices, allowing SQLite's outward rounding.
[Tests](../tests/test_afv_to_labels.py) cover missing and displaced entries
and refusal before label output. The check cannot detect an entirely
absent block and its index entry, or prove that a fiber belongs to a sheet.
Keep the full native readback as the comparison control. No original file
has been shown to have this defect.

## Separate #2711 stitching cost from inference

The [December draft](PRIZE_FILING_2026-12_DRAFT.md) described the 1.61×
ratio as zone runtime. The [comparison](../scripts/afv_generator_join_line.py)
loads saved probability blocks. The [trim timer](../scripts/afv_generator_seam_repair.py)
includes repeated stitching and cleanup. Neither arm times inference or
final AFV export. The recorded 468.7 seconds for trimming are already
included in the 1,087.6 seconds for the candidate.

On `d8371fbc`, a scratch copy with a negative fitting time still produced
`LINE_KEEPS_THE_GAIN`. A missing timing breakdown raised a key error.
The recorder now checks finite, nonnegative stage times and agreement with
the total to within one tenth of a second for independent rounding.
[Tests](../tests/test_afv_generator_join_line.py) preserve the original
record and withhold summaries when the timing evidence is inconsistent.
This cannot detect coordinated edits to all timers. A matched full-workflow
timing on the default zone remains open.

## Check #2711 retries before reporting a gain

On `0b7ba55a`, changing the final zone coverage count from zero to three
failures still produced `LINE_KEEPS_THE_GAIN`. The [recorder](../scripts/afv_generator_join_line.py)
now checks saved builds against the stopping rules at `a3ada154c`.
Only builds with zero restorations reach coverage. A successful check
ends the run, and a discarded trim must return the main row.
[Regression tests](../tests/test_afv_generator_join_line.py) preserve the
original verdict and cover fallback before and after the four-round limit.

These checks can detect an inconsistent history. Verifying the actual
paths and measuring the cost of retries on a full zone still require a
matched replay with the original inputs.

## Check the origin before comparing ink pyramid pixels

The level-0 fallback for Villa #2933 needs matched physical windows. On
`a9d42a18` the [pixel check](../repro/sota_data/pyramid_depth.py) accepted
an XY pool even after shifting only the coarse level's declared origin.
The index-based windows and their correlation stayed identical.

`--compare` now requires matching Z, Y and X translations for the two
levels before reading pixels. Missing translations mean zero. The
[tests](../tests/test_ink_pyramid_depth.py) cover shifts, malformed
transforms and a shared nonzero origin. Header-only checks still assess
shape and scale. For shifted grids, establish registration separately.
Matching metadata cannot prove the actual alignment of pixels or the
accuracy of an ink map. Independent labeled validation remains open.

## Detect missing AFV geometry before testing surface contact

The [earlier spatial check](#verify-spatial-coverage-before-selecting-afv-blocks)
started at the block table. On `4f4b97c6`, deleting a path's blocks and
their spatial entries from a scratch copy left a declared fiber with
no geometry. The full read refused it. A verified regional read silently
returned one fewer fiber, which could look like a loss of surface contact.

[AFV verification](../scripts/afv_to_labels.py) now checks the declared
paths, including those outside the requested window, before spatial
selection. [Tests](../tests/test_afv_to_labels.py) cover missing geometry,
gaps, shared endpoints and orphan blocks. The scan remains opt-in.
If a fiber and all its records are deleted together, detection still
requires an independent inventory or a check against the original store.
No original study input is known to have been damaged.

## Check flat slices when validating a full-depth ink rebuild

At `b90e371d`, a coarse stack with 17 matching slices and 48 zero
slices passed the [pixel comparison](../repro/sota_data/pyramid_depth.py).
The median ignored constant slices because they have no correlation.
A 17-plane model centered on that 65-plane stack would receive only
zeros. This is a constructed failure case for the December #2933
fallback. It does not show that a published pyramid was padded.

At equal depth, `--compare` now checks each flat coarse slice against
the corresponding level-0 XY means. A mismatch prevents a slice-indexed
verdict even with high correlation on the other slices. The
[tests](../tests/test_ink_pyramid_depth.py) cover a padded tail, a
constant center and a correctly rounded background. Header checks
alone cannot see the difference. Rebuild from all source slices and
check the model window. This comparison cannot certify other windows,
detect every nonconstant replacement or establish ink accuracy.

## Match annotated targets before reporting the #2711 gain

Addendum 10 compares merge-penalized expected run length at two and
four voxels. On `e9e2d203`, changing a candidate's four-voxel tolerance
to two in a scratch record still produced `LINE_KEEPS_THE_GAIN`. Changing
the annotated fiber count in a confirmation cube also passed. Reproducing
the baseline alone did not establish that the other scores were comparable.

The [recorder](../scripts/afv_generator_join_line.py) now checks the
main, line and previous gate scores at both tolerances, including the
scored cube inside the default zone. Require scoring version 3, matching
annotated counts and lengths, and usable penalized scores before
summarizing. [Regression tests](../tests/test_afv_generator_join_line.py)
reproduce the published record unchanged and withhold summaries on a
mismatch. Equal counts and lengths cannot establish identical annotations.
The prior controls, path-switch counts and cached timing limits still apply.

## Identify the hand traces behind a #2711 overlap

Following up the [extra switching paths](../reports/afv_generator_seam_repair.md)
requires mapping each reported pair back to its hand traces. On `becedeb4`
the overlap recorder wrote only positions in the filtered annotation list.
The [pair sweep](../scripts/afv_generator_join_line_pairs.py) uses original
fiber IDs. Looking up a list position as an ID can select another trace.

New [overlap records](../scripts/afv_generator_join_identity.py) include
`source_fiber_ids` in the same side order as the original `fibers` indices.
An unassigned side has a null ID. Classification and historical records
are unchanged. [Tests](../tests/test_afv_generator_join_identity.py) cover
nonconsecutive IDs, zero, empty edges and an unassigned side. For old
records, reconstruct the exact filtered order from the original input.
Matching switch counts alone cannot identify a path across revisions.

## Verify tile scheduling when falling back to level 0

The December #2933 draft at `3c49024a` recommended selecting level 0
after a depth refusal. Villa's flat reader can still use a separate
coarse array to schedule native patches. A local group with intact
native input and a missing zero-fill occupancy chunk produced a blank
TIFF without a model call. Restoring the scan chunk restored the
scheduled patches. The missing chunk was introduced locally.

The [draft](PRIZE_FILING_2026-12_DRAFT.md) now distinguishes checking
the requested depth from scheduling work. Check the logged scan level
and selected patch count on a known nonempty region. A standalone read
of the verified native array can isolate scheduling. Opening a standalone
coarse array still bypasses depth validation. Coverage on sparse regions
and other volumes remains unmeasured.

## Compare both ink depth layouts on the same sparse pixels

While checking the #2933 native fallback at sheet edges, the local
[depth check](../repro/sota_data/pyramid_depth.py) at `957b375b`
reported high correlations for both layouts. A single bright spot
against a dark background reproduces this even when the two layouts
predict different intensities. Correlation alone cannot distinguish
them reliably.

The pixel report now gives mean absolute errors for both predictions
on the same coarse voxels. Use complete depth bins, excluding only
positions where the observation and both predictions are zero.
No supported voxels or nonfinite error sums leave both errors undefined.
[Tests](../tests/test_ink_pyramid_depth.py) cover both layouts, a
partial bin, empty windows and one-sided signal. These numbers require
matched intensity scales. They do not change the correlation verdict,
make a truncated level safe or measure ink accuracy. Other volumes and
the effect on labeled ink at sparse boundaries remain open.

## Bind #2711 fiber comparisons to the surface coordinate space

On `81436472`, changing both coordinate-space IDs on a copy of a
collection left all paths selectable even with native frame and
block index checks. The same voxel coordinates can belong to another
scan. An empty selection can also conceal a mismatch.

For a scan-bound surface comparison, pass the independently verified
target ID to [the reader](../scripts/afv_to_labels.py) via
`read_afv(path, bbox, expected_coordinate_space=target, verify_block_index=True)`
or `--expected-coordinate-space ID --verify-block-index`. This requires
native coordinates, an exact frame ID and agreement from root when
present. The [tests](../tests/test_afv_to_labels.py) cover full reads,
empty windows and rejection before label output. Existing unbound
scoring remains available. Matching declarations alone cannot verify a
translation, establish sheet membership or demonstrate a better fit.

## Check crop-local coordinates before reducing #2711 fitter strips

On `62b6d376` a scan-bound fiber passed the coordinate-space and block
checks. Passing the scan coordinates through a zero origin left no strip
inside the local fitter's Z window. Subtracting the crop origin restored
one strip. The earlier comparison stopped on the dropped strip and used
the corrected translation for its results.

For a fiber generated entirely within a known crop, use
[`to_cube_zyx(xyz, origin_zyx, require_inside_zyx=shape)`](../scripts/afv_to_labels.py)
before thinning. The [tests](../tests/test_afv_to_labels.py) check the
half-open window on all axes after the affine and translations. Ordinary
regional queries still allow crossing fibers. An incorrect translation
that keeps every point inside can pass this check. Verify the source
origin independently and retain the unchanged controls for matched fits.

## Verify each ordered surface before #2711 contact discovery

The earlier single-surface replay pinned one grid size and digest.
It rejected all three additional ordered grids. Relaxing those checks
would allow two same-scan surfaces to be interchanged, even with the
AFV volume check. Repeated or mislabeled inputs would undermine a
count of distinct surface contacts.

Use [read_surface_grid](../scripts/fiber_surface_grid.py) with an
independently pinned pointset digest, expected surface UUID and volume
ID for each input. Verify metadata against the source manifest and
exclude duplicate IDs and digests across the set. The reader accepts
the specific ordered double VCPS v1 format used in the study, preserving
row and column positions through missing vertices. [Tests](../tests/test_fiber_surface_grid.py)
cover rectangular grids, wrong identities, payload length and overflow
at native index precision. Distinct IDs alone cannot establish separate
physical sheets or provide independent validation of a fit.

## Match cached prediction dimensions to the #2711 read box

When extending a two-block fiber comparison, an old outer block can
become an interior block with a second margin. On `14c6f9e8` the paired
stitcher accepted a synthetic 160-wide prediction for a 192-wide CT
read and returned two empty path lists. An independent stitch using
that same cache could agree despite the missing context.

[The paired runner](../scripts/afv_generator_seam_repair.py) and its
[standalone comparison](../scripts/afv_generator_cross_block_duplicates.py)
now check the CT and three-channel prediction against the XYZ read
bounds before extracting splines. [Regression cases](../tests/test_afv_generator_cross_block_duplicates.py)
cover clipped margins, axis order and stale fields. This cannot detect
a same-shaped field from another location or model. Retain input
digests and verify scan coordinates independently for downstream work.

## Distinguish sustained pair overlap from aggregate fiber coverage

The downstream Villa #2711 screen needs to tell whether the same
two paths stay close over a long span. The existing duplicated share
allows a different neighbor at every sample. A synthetic 200-voxel
line and two copies of its separate halves scored 100% together on
`65730c11`, even though neither half follows the full line.

Use [pair_overlap](../scripts/afv_generator_block_seams.py) on two
ordered paths in the same voxel frame. It reports hits and the longest
uninterrupted sampled span in each direction. The half-voxel sampling
and default 1.5-voxel radius match the historical aggregate, which
remains unchanged. [Tests](../tests/test_afv_generator_block_seams.py)
include changing neighbors, interruptions and isolated hits.
The runs can occur at different positions. Neither high overlap nor
two source IDs settle physical identity. A local identity reference
and independent sheet labels are still needed before attributing
a surface gain to the trim.

## Weight #2711 plane agreement by the area of each face

A count of nearby grid vertices cannot measure mesh area near a fitted
plane. On `2cc8d9ac`, a synthetic triangle with signed distances −2, 2
and 2 had zero vertices within one voxel. The cuts at −1 and 1 enclose
half of the triangle by similar triangles. Unequal sampling density can
also change a count without changing the underlying surface.

Use [plane_band_area](../scripts/fiber_surface_grid.py) on triangles
already clipped to the same evaluation region in both arms. It sums
the 3D area inside the band, including partial faces. [Tests](../tests/test_fiber_surface_grid.py)
cover unequal faces, coplanar boundaries and degenerate triangles.
Agreement with an existing grid used for contact selection cannot
establish newly fitted area, independent sheet accuracy or labor saved.

## Check the actual grid vertices used in a cross-patch fit

The downstream #2711 check needs to exclude reference vertices from
both training patches. Comparing only the upper-left corner of each
sampled quad with the reference mask missed two shared vertices in a
one-by-two grid of quads on `e7b22614`. Bilinear sampling of the first
quad can use both vertices on the boundary with the second.

Run [check_quad_support](../scripts/fiber_surface_grid.py) on each final
quad mask and the allowed vertices in that same ordered grid. [Tests](../tests/test_fiber_surface_grid.py)
cover all four corners and shared edges. Zero support means no usable
samples. Apply masks before contact discovery as well. Withholding a
strip from one grid provides a continuity control only. Independent
sheet validation still needs separately sourced labels.

## Check cached fiber probability units before diagnosing a miss

On `0eb4b8da`, a synthetic 10³ horizontal field at full confidence
passed the shape check as either normalized float32 or uint8. Villa's
family score conversion at the 60% threshold retained zero voxels for
float ones and all 1,000 for byte values of 255. This can make a miss
look like a property of the generator before the seam trim even runs.

[Block validation](../scripts/afv_generator_cross_block_duplicates.py)
now requires the predictor's uint8 output. The repaired, checked and
joins-only [replays](../scripts/afv_generator_seam_repair.py) use the
same check before recording black voxels or fitting splines. Keep
prediction source and channel order checks separate. The synthetic
case gives no evidence of a misencoded historical cache.

## Detect blank regions inside populated ink slices

On `b6250c50`, the [pixel check](../repro/sota_data/pyramid_depth.py)
accepted a synthetic full-depth XY rebuild with four all-zero columns
that should have contained signal. No slice was flat. Median correlation
with the native XY means remained 0.744. This matters when checking a
local rebuild after Villa #2933 refuses a truncated input.

At equal depth, `--compare` now counts empty coarse columns that disagree
with the native XY means on any slice. A mismatch prevents a slice-indexed
verdict. Integer averages below one in magnitude may round to zero.
[Tests](../tests/test_ink_pyramid_depth.py) cover partial loss, true
background, rounding and unequal depths. Use a complete reference on
the same intensity scale. A hole present in both arrays can still pass.
This check does not establish a fault in any published volume.

## Compare the depth actually selected by flat ink inference

For #2933, the [local ink check](../repro/sota_data/pyramid_depth.py)
on `812655c6` can diagnose a truncated stack. Its whole-stack scores
do not identify which depths a particular model would read. With
65 synthetic planes filled with their zero-based indices, the first
33 match their source exactly. A 17-plane center crop of that prefix
reads indices 8 through 24. The native crop reads 24 through 40.

Add `--model-depth 17` to a pixel comparison to report both ranges
and compare the observed crop with the two native XY averages.
The [synthetic case](../tests/test_ink_pyramid_depth.py) gives zero
mean absolute error at matching indices and 16 at the native center.
Check the saved layer indices against these ranges. This assumes the
default forward center crop without padding or layer overrides,
unchanged Z scale and comparable intensities. The diagnostic leaves
the rejection in place. It cannot establish an effect on ink accuracy.

## Check short ink stacks and the flat reader's axis choice

On `8ca46a0d`, the model comparison refused a nine-plane input to a
17-plane model. It also assumed depth first for a synthetic 65 × 64 × 64
ZYX rebuild even though Villa's flat reader treats the last axis as
depth when either spatial dimension is smaller than Z. The model check
now refuses that layout. Check the stored shape before cropping. A
small ROI within a larger array is fine.

Use `--allow-depth-padding` with `--model-depth 17` for short coarse
inputs. For the first nine of 65 index-valued planes, four zeros on
each side put those observations opposite native planes 28 through 36.
The [regression](../tests/test_ink_pyramid_depth.py) gives zero error
at matching indices and 28 at those native slots. Both scores exclude
the added planes. The pyramid still fails validation. Confirm actual
reader inputs and measure downstream maps separately. Neither score
establishes which map is more accurate.

## Check full CT coverage for paired ink labels

On `3447104c` the flat model comparison could show zero error on
both center crops without indicating which XY cells had complete CT
for label scoring. In a [synthetic window](../tests/test_ink_pyramid_depth.py)
three zeros outside the selected planes leave only 10 of 12 cells
with nonzero CT throughout both stacks. Two zeros share a footprint.

When zero denotes missing CT, intersect the label mask with
[nonzero_ct_mask](../repro/sota_data/pyramid_depth.py) once for all
paired maps. Supply aligned windows and the integer XY factor. Each
cell requires finite nonzero values at every native pixel and every
coarse slice. The `--model-depth` report shows the count before label
filtering. It leaves all pixels in the error calculation. A truncated
stack can still have nonzero values everywhere it was stored, so
continue to check depth, alignment and actual reader inputs separately.

## Verify the native reference axis before comparing flat ink crops

For the #2933 fallback, both arrays have to use the reader's expected
depth axis. On `17f6ba6a`, a local ZYX 65 × 64 × 64 reference and a
17 × 32 × 32 coarse level passed the model window shape check. Villa
interprets the first as 64 layers along X and the second as 17 along Z.
The checker reported native Z indices 24 through 40, which cannot
describe that native read.

The [model comparison](../repro/sota_data/pyramid_depth.py) now checks
both stored shapes before reading chunks. [Tests](../tests/test_ink_pyramid_depth.py)
cover each spatial axis and an 8 × 8 ROI inside a 65 × 68 × 68 array.
Ordinary pixel comparisons still use the declared axes. This staging
check cannot establish that a native fallback improves label agreement.

## Reconcile AFV export totals before scoring fiber changes

On `e20c687e`, deleting a fiber, all its blocks and their spatial
entries from a scratch file passed the [index check](../scripts/afv_to_labels.py).
The writer still declared two fibers and 14 points. Only one seven-point
path remained. Losing an entire path this way could distort the #2711
comparison even when all remaining geometry is intact.

Use `--verify-block-index` to check any exported fiber and point totals
before regional selection. The reader counts a shared block endpoint
once per path. [Tests](../tests/test_afv_to_labels.py) cover an omitted
path outside the requested region, malformed totals and an empty export.
Files without totals retain the previous geometry checks. Keep the
original ordered paths for comparison since matching totals cannot
detect substitutions or coordinated changes to the metadata.

## Compare both endpoint assignments in the #2711 pair sweep

Finding 140, Addendum 10 describes a splice only when trimming writes
fewer paths and a path follows different hand traces at its two ends.
On `d88802bf`, a synthetic case with one path per arm and a changed
endpoint assignment returned zero splices. The record could show
whether the baseline joined the traces but had no equivalent flag
for the trim. Equal path counts alone leave that question open.

The [pair sweep](../scripts/afv_generator_join_line_pairs.py) now
reports `trim_joins` by placement and by cutoff alongside `main_joins`.
Compare those flags on the same placement. Preserve the narrower
`spliced` count and the saved historical record. The [tests](../tests/test_afv_generator_join_line.py)
exercise all four outcomes at equal counts. A flag describes the
nearest traces at the ends of at least one written path. It cannot
establish physical fiber identity or the frequency of real switches.

## Check whether neighboring reference fibers have distinct outputs

In the #2711 seam study, a whole crossing measures coverage of a
window. On `2996888d`, a single path halfway between two parallel
references three voxels apart scored two whole crossings. That is
correct for coverage but cannot demonstrate two separate recoveries.

Use [crossing_matches](../scripts/afv_generator_block_seams.py) when
testing one window per distinct reference in the same frame. It
lists paths of the same family within two voxels of at least 95%
of each window's samples, then finds the maximum number of matches
without reusing a path. The [tests](../tests/test_afv_generator_block_seams.py)
cover a shared path, reassignment and fragmented output. Retain the
original crossing counts for historical comparisons. Check endpoint
identity separately. Even a complete matching cannot exclude a switch
between nearby traces or establish a physical sheet assignment.

## Check whether an ink map redirects a fixed inspection area

For Villa #2933, a pixel difference alone cannot tell whether the same
locations would be inspected. On a synthetic 128 × 128 map, brightening
every pixel by five and moving a bright stripe down 32 rows both give
a mean absolute change of five. The first keeps all four highest scoring
tiles in a four by four grid. The second replaces all four.

Use [review_tiles](../repro/sota_data/ink_review_tiles.py) on complete
byte predictions with the same orientation, origin and physical extent.
Set the grid and budget before scoring, then count replacements with
`np.count_nonzero(after & ~before)` on the returned selection masks.
Compare the full-depth rebuild with both the published map and a rebuild
of the same truncated planes. Keep checkpoint changes separate. If ties
cross the cutoff, the row-major choice can affect the result. The
[tests](../tests/test_ink_review_tiles.py) cover ties and exact ranking
at different resolutions.

This measures a proposed inspection strategy. It cannot establish which
areas people inspect or whether they find more ink. Measure label coverage
and yield separately. A refused group has no prediction to rank.

## Bound the effect of missing ink labels on inspection yield

In the Villa #2933 inspection study, two equal-area selections can
have different label coverage. In a [four-pixel example](../tests/test_ink_review_tiles.py)
the new area has one known ink pixel and three known bare pixels.
The previous area has two known bare pixels and two unknowns. Counting
only documented ink gives a gain of 25 percentage points. If both
unknowns contain ink, the true change is a loss of 25 points.

Use [paired_ink_bounds](../repro/sota_data/ink_review_tiles.py) with
the original fixed area and an explicit coverage mask. Stack checkpoint
selections from the same region before bounding the difference. A pixel
visited equally often on both sides cancels even if different checkpoints
select it. Bound different regions separately. Retain the observed yield,
coverage, matched reconstruction and spatial controls. These limits
address missing binary labels only. They leave annotation errors,
generalization and actual reader behavior unresolved.

## Verify that a folder retry actually runs ink inference

The [December draft](PRIZE_FILING_2026-12_DRAFT.md) at `360c4025`
recommended selecting level 0 or rebuilding the group after a depth
refusal. A previous result can prevent either retry. Villa's
[folder loop](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1556-L1587)
matches the output prefix, segment name, checkpoint stem and direction
before opening the requested level. Resolution and input contents do
not enter that match. This skip predates the proposed guard.

To reproduce in a disposable single-segment folder, keep an earlier
forward prediction in `preds/` and the same checkpoint. Change only
the requested level from 2 to 0. With a matching name, the log shows
`segments_ran=0 segments_skipped=1` and the TIFF remains unchanged.
Repeat with a new literal output prefix. On valid native input, verify
the new file and the requested level in its ROI metadata if present.
With a fresh prefix on a damaged group, a depth refusal counts separately
from a skip. Preserve existing predictions. The frequency of these
reruns in production remains unknown.

## Budget the level-0 ink retry on its actual patch grid

The [December draft](PRIZE_FILING_2026-12_DRAFT.md) at `dbd2600f`
recommended matching the ROI footprint when falling back to level 0.
Dividing area by patch area misses both overlap and input context.
With 128-pixel square patches and the default 64-pixel stride, a dense
512-pixel square crop has seven starts per axis. The same footprint
centered in a 1024-pixel square parent has nine. The patches starting
at 192 and 704 also contribute to the interval [256, 768).

Reproduce with the [flat scheduler](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L303-L335)
at the reviewed Villa revision. This uses synthetic geometry only.

```python
from vesuvius.ink_detection.inference import infer

for side, start, stop in [(128, 0, 128), (512, 0, 512), (256, 64, 192), (1024, 256, 768)]:
    roi = (start, stop, start, stop)
    counts = []
    for overlap in (0.0, infer.DEFAULT_OVERLAP):
        stride = infer.resolve_patch_stride(patch_size=128, overlap=overlap, explicit_stride=None)
        counts.append(len(infer.iter_blocks((side, side), 128, stride, roi_bounds=roi)))
    print(side, start, stop, *counts)
```

| Input side | ROI on each axis | Zero overlap | Default overlap |
|---:|:---|---:|---:|
| 128 | [0, 128) | 1 | 1 |
| 512 | [0, 512) | 16 | 49 |
| 256 | [64, 192) | 4 | 9 |
| 1024 | [256, 768) | 16 | 81 |

Each pair of rows models a fourfold increase in XY sampling per axis.
A fully occupied mask gives the same counts and an empty mask gives
zero throughout. These are patch counts before batching. Record the
parent shape, ROI, patch size, stride, blend mode and actual scheduled
count when comparing cost. Measure time separately. The depth check
itself does not introduce this extra work.

## Check the interior of a matched fiber after seam trimming

The distinct-output check at `f3c11fba` leaves a gap in the Villa
#2711 comparison. Take two parallel references two voxels apart.
One output follows the first reference except for a 20-voxel stretch
where it runs 1.5 voxels toward the second. The other follows the
second throughout. Both outputs cover their assigned references and
have the expected endpoints. The first path still spends 20 voxels
closer to its neighbor.

After matching distinct paths and checking their ends, use
[interior_neighbor_span](../scripts/afv_generator_block_seams.py) on
each path with its assigned reference and the other trace in the same
XYZ voxel frame. Reserve ten voxels at each end. Sample the interior
every half voxel. Count a run only while the neighbor is within two
voxels and at least half a voxel closer than the assigned trace.
Reference samples are at most half a voxel apart, so even a point
halfway between samples is at most a quarter voxel along the curve
from a sample. Ties interrupt the run.

Report the longest span from first to last qualifying sample.
A path shorter than 30 voxels returns `None` because it cannot support
a ten-voxel interior run. Keep such cases separate from measured zeroes.
The [synthetic controls](../tests/test_afv_generator_block_seams.py)
cover the excursion, a tie, interrupted runs and threshold equality.
A long span warrants inspection. Proximity alone cannot establish
fiber identity or sheet membership. Retain the original coverage,
endpoint and timing comparisons alongside this check.

## Check the coverage behind the #2711 run lengths

On `2baa852d`, setting a confirmation cube's two-voxel coverage to
zero while retaining its positive run lengths still produced
`LINE_KEEPS_THE_GAIN`. A four-voxel penalized score of 999 in a Scroll 3
candidate also passed. Matching the annotated targets left these
contradictions undetected.

In ScrollGT v3, dividing the same sum of squared runs by annotated
length or by covered length gives two views of expected run length.
Their ratio must agree with coverage whenever the denominator is
positive. The [recorder](../scripts/afv_generator_join_line.py) now
requires a single possible coverage for both raw and merge-penalized
scores, allowing half a unit of rounding in each displayed value.
The penalty cannot increase either score. The [tests](../tests/test_afv_generator_join_line.py)
exercise both tolerances, the prior gate and the default zone's inner
cube, and reproduce the published record unchanged.

This check establishes arithmetic consistency only. The covered subset
can change between arms. Retain the annotated-length comparison, switch
counts and cached cost. Independent sheet validation remains open.

## Preserve the patch grid when retrying ink inference

At `adfc6fed` the [December draft](PRIZE_FILING_2026-12_DRAFT.md)
explained the extra cost of boundary patches. Matching area and patch
count still permits a different set of model inputs. For example, use
the [reviewed flat scheduler](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L267-L335)
on synthetic dense inputs. Request [128, 384) along both axes of the
original 512-square input. Report starts in that original frame.

```python
from vesuvius.ink_detection.inference import infer

def origins(start, stop):
    shape = (stop - start,) * 2
    roi = (128 - start, 384 - start) * 2
    blocks = infer.iter_blocks(shape, 128, 64, roi_bounds=roi)
    return {(b.y0 + start, b.x0 + start) for b in blocks}

reference = origins(0, 512)
for start, stop in [(0, 512), (128, 384), (64, 448), (96, 480)]:
    actual = origins(start, stop)
    print(start, stop, len(actual), len(actual & reference))
```

| Extract on both axes | Scheduled | Shared with parent |
|---|---:|---:|
| [0, 512) | 25 | 25 |
| [128, 384) | 9 | 9 |
| [64, 448) | 25 | 25 |
| [96, 480) | 25 | 0 |

The parent starts at 64, 128, 192, 256 and 320 on each axis.
Clipping to the ROI drops the outer two starts. Moving the aligned
extract by 32 pixels shifts every start by half a stride. Both changes
can affect which predictions enter the blend.

Prefer the original parent. For an extract, save its offset alongside
the ROI sidecar. Translate the scheduled starts back and check the
actual input patches and layer indices. The 64-pixel border works for
this aligned example. Other strides, end-aligned final patches or
occupancy filtering can change the required context. The depth check
does not verify this spatial alignment.

## Recover overlap counts before interpreting the #2711 share

At `2c32515b`, changing the default-zone candidate's duplicated share
to 1.01 in a scratch record still produced `LINE_KEEPS_THE_GAIN`.
A quarter-voxel length in a Scroll 3 row and zero paths with positive
length in a confirmation row also passed. A smaller share alone can
reflect a larger denominator.

The [sampler](../scripts/afv_generator_block_seams.py) includes position
zero on each path and steps by half a voxel. The [full-path rows](../scripts/afv_generator_seam_repair.py)
sum the last sampled positions, so the exact sample count is
`2 * length + written`. A hit is a sample within 1.5 voxels of any
sample from another path in the same family. A single close pair
contributes in both directions.

Use [duplicate_sample_bounds](../scripts/afv_generator_join_line.py)
on each complete cube row or the whole zone. It returns the total and
integer bounds on hits consistent with a four-place share, allowing
both rounding ties. The clipped inner cube lacks the required length.
To establish fewer hits, require the candidate upper bound to fall
below the baseline lower bound. Overlapping intervals alone cannot
establish a change. The [replay tests](../tests/test_afv_generator_join_line.py)
retain the published record and reject inconsistent comparison rows.
These counts cannot identify distinct physical fibers or establish
an improvement in surface fitting.

## Check both directions when comparing full seam paths

A stitched path can cover its entire hand trace and still spend much
of its length elsewhere. On `a2abda1d`, a synthetic 100-voxel trace
with a ten-voxel detour out and back at its midpoint still earned a
distinct match. Both ends were correct. The interior neighbor check
also passed because the detour went away from both traces. Only 210
of the path's 241 half-voxel samples were within two voxels of its
assigned reference.

For comparisons of complete paths covering the same extent, pass
`reciprocal=True` to [crossing_matches](../scripts/afv_generator_block_seams.py).
Supply half-voxel reference samples in the same coordinate frame.
Each direction must reach 95% coverage within two voxels before
matching distinct paths. Keep the default one-way rule for historical
crossing counts and for short windows inside longer paths. A valid
continuation outside a window would otherwise count against the path.

The [controls](../tests/test_afv_generator_block_seams.py) check the
detour, clean paths and equality at both thresholds. Retain endpoint
and interior checks. Even reciprocal coverage can miss backtracking
along the same trace. Independent sheet labels and a changed accepted
link are still needed to establish a surface benefit.

## Keep the final patch in a dense ink retry

The aligned example above fits a whole number of strides. The
[flat scheduler](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L267-L335)
also places a patch flush with the end of each axis when a partial
stride remains. At `e0096517` the retry instructions lacked a way to
size a crop for this case.

For a 500-square input and ROI [310, 410) on both axes, the pinned
scheduler gives these starts in original pixels before occupancy filtering.

| Extract on each axis | Starts per axis | Patches | Shared with parent |
| --- | --- | ---: | ---: |
| [0, 500) | 192, 256, 320, 372 | 16 | 16 |
| [192, 480) | 192, 256, 320, 352 | 16 | 9 |
| [192, 500) | 192, 256, 320, 372 | 16 | 16 |

Use [dense_roi_crop](../repro/sota_data/ink_roi.py) with the parent
height and width, ROI and resolved model grid at the retry resolution.

```python
from repro.sota_data.ink_roi import dense_roi_crop

crop, local = dense_roi_crop((500, 500), (310, 410, 310, 410), patch_size=128, stride=64)
assert crop == (192, 500, 192, 500)
assert local == (118, 218, 118, 218)
```

Stage all depth planes over the half-open crop and pass the local
bounds to `--roi`. The crop begins at the first overlapping patch and
ends where the last one ends. The [tests](../tests/test_ink_roi.py)
check both positions and valid extents, including inputs smaller than
a patch. Keep the original group when possible. A standalone extract
bypasses the group depth check and may schedule patches the parent
occupancy mask skipped. Verify those inputs separately.

## Check traversal order on full fiber paths

At `a0fe0a95`, a path following a straight reference from 0 to 50,
returning to 40 and continuing to 100 passed reciprocal coverage. Every
point lay on the trace. It also passed the interior neighbor check with
a parallel trace ten voxels away. The extra traversal therefore earned
the same recovery credit as a single pass.

For a stricter comparison of complete paths, apply
[ordered_trace_match](../scripts/afv_generator_block_seams.py) to each
assigned pair. Supply ordered XYZ samples in a common voxel frame,
including both endpoints. Sample both polylines at intervals of at
most half a voxel for the paired seam replay. The function tests the
supplied points directly. It accepts either orientation if a traversal
can start at the first pair and finish at the last pair while staying
within two voxels. Each step advances one sequence or both by one
sample. This is a discrete Fréchet distance threshold.

Keep the earlier reciprocal counts alongside this result. Requiring
every sample and both ends can reject incomplete paths even when
order is correct. To isolate order, separately check whether every
sample has a counterpart within two voxels in both directions.
The [controls](../tests/test_afv_generator_block_seams.py) include
a four-voxel reversal that still passes because the reference can wait
at its midpoint. This check cannot establish physical sheet identity
or show that an automatic surface link improved.

## Check reverse ink runs against the correct native planes

The [model window diagnostic](../repro/sota_data/pyramid_depth.py) at
`57919f15` assumes forward order. Villa [selects the center crop before
reversing](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L205-L264)
and [pads the selected planes](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L465-L488)
in the same output slots in both directions. An odd shortfall puts
one more zero at the end than at the beginning.

For example, use a native stack of 18 planes, a coarse prefix of eight
and a model depth of 17. Four leading and five trailing zeros leave
eight observed slots. Fill each plane with its zero-based index.

| Direction | Coarse indices | Native indices at those slots | Mean absolute error |
| --- | --- | --- | ---: |
| Forward | 0 through 7 | 5 through 12 | 5 |
| Reverse | 7 through 0 | 13 through 6 | 6 |

For reverse output add `--direction reverse` to a pixel comparison
with `--model-depth`. Short coarse stacks also require
`--allow-depth-padding`. The reported half-open ranges stay ascending.
Read each from its upper bound minus one down to its lower bound when
checking a reverse sidecar. For a two-direction run check each output
separately. When padding is symmetric or absent, reversing both stacks
leaves the error unchanged, though the model can respond differently
to the order. The [tests](../tests/test_ink_pyramid_depth.py) preserve
the default forward report and the rejection of truncated groups.

## Check both ink directions after a folder retry

The [retry instructions](PRIZE_FILING_2026-12_DRAFT.md) at `3c284cb5`
say to check for a new TIFF. Villa's [folder loop](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1556-L1587)
checks for an existing TIFF separately for each direction. One successful
call with `--direction both` can leave predictions from different volumes
under the same segment, checkpoint stem, prefix, date and resolution.

To reproduce in a disposable single-segment folder, use a 17-plane
checkpoint and a forward ROI prediction on a 17-plane prefix. Rebuild
the input at the same path and resolution with all 65 planes. Keep the
checkpoint and output prefix and retry both directions without layer
overrides. Expect one skip and one run. The old forward map used planes
0 through 16. The new reverse map used 40 down to 24. Both TIFFs can
have the same shape. This skip happens before the proposed #2933 check.

Keep the previous outputs and repeat with a fresh literal prefix.
Verify both TIFFs were written. For an ROI run, compare the two
[sidecars](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1451-L1470)
with the [pair check](../repro/sota_data/ink_roi.py). For this example
the expected center window is `range(24, 41)`. Supply the two new paths
in forward, reverse order.

```python
import json
from pathlib import Path
from repro.sota_data.ink_roi import check_roi_pair

def check_retry(forward_tiff, reverse_tiff):
    forward = json.loads(Path(str(forward_tiff) + ".roi.json").read_text())
    reverse = json.loads(Path(str(reverse_tiff) + ".roi.json").read_text())
    check_roi_pair(forward, reverse, expected_layers=range(24, 41))
```

Derive the window from the intended source and model. Two stale maps
can agree with each other. The check compares recorded fields and raises
`ValueError` on disagreement. It cannot verify file freshness, weights,
input contents or the frequency of mixed pairs in production.

## Keep short turns when checking #2711 seam paths

The [ordered comparison](#check-traversal-order-on-full-fiber-paths)
at `f1fe76d3` tests the supplied samples. Even a uniform grid with
both endpoints and spacing below half a voxel can miss a turn between
samples. On the [synthetic regression](../tests/test_afv_generator_block_seams.py),
a path runs 1.95 voxels from a straight reference from x = 0 to 10.
Between x = 4.9 and 5.1 it reaches 2.05 at x = 5. A uniform grid
of 21 equal intervals misses the peak and passes the two-voxel test.

For ordered recovery, start with both original polylines in the same
XYZ voxel frame. [Subdivide each edge](../scripts/afv_generator_block_seams.py)
before checking the discrete traversal.

```python
ref = bs.sample_trace_vertices(reference_xyz)
path = bs.sample_trace_vertices(output_xyz)
matched = bs.ordered_trace_match(ref, path)
```

This retains the peak, so the example fails in either orientation.
Subdividing cannot recover corners already discarded by an earlier
resampling step. Keep the uniform result for comparison. The new
samples have unequal spacing, so counting them as equal lengths
would bias coverage toward short edges. Existing coverage and ERL
calculations are unchanged.

If one block misses one of two neighboring fibers, score the fiber
present in both blocks separately. Require both ends to agree with
its reference and check the full path. Count opposite-end assignments
on all outputs, including failures. Recovery of the intact trace does
not establish recovery of its neighbor or a correct sheet assignment.

## Check an ink extract against the original scan

The [flat inference sidecar](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L1451-L1470)
can say `parent_grid_retained: true` for both the original scan and
an extract that shares **zero** patch origins with it. Each run keeps
the grid of the input it opened. In the [512-square example](#preserve-the-patch-grid-when-retrying-ink-inference)
at `714e10d5`, both extracts below schedule 25 patches and cover the
same physical ROI. Only the first reproduces the original grid.

```python
from repro.sota_data.ink_roi import same_dense_roi_grid

for start in (64, 96):
    print(same_dense_roi_grid(
        (512, 512), (128, 384) * 2,
        extract=(start, start + 384) * 2,
        local_roi=(128 - start, 384 - start) * 2,
        patch_size=128, stride=64,
    ))  # True, then False
```

Save the extract bounds in the original frame. Verify its height
and width against `parent_shape_yx` and pass the sidecar's
`roi_row_start_stop_col_start_stop` as `local_roi`. Use the same
resolution, patch size, stride and blend mode. The [comparison](../repro/sota_data/ink_roi.py)
checks both the requested pixels and the dense patch grid, including
the final patch against the boundary. It assumes an unscaled crop.
Check occupancy, source planes and checkpoint separately. To test
whether a change redirects a fixed inspection area, [rank tiles](#check-whether-an-ink-map-redirects-a-fixed-inspection-area)
on the same physical ROI and keep unchanged selections in the count.

## Count switching fibers against the paths written

At `44628b64`, [addendum 10](preregistration/2026-11-27_afv_generator_seam_repair.md)
prediction 4 asked which rows matched the earlier gate exactly. The
summary and the report tests ignored switches. In the two-cube test,
a row with zero switching paths matched one with five. The recorder
also accepted a negative switch count in a saved line result.

[The recorder](../scripts/afv_generator_join_line.py) now compares
complete rows and requires integer switch counts between zero and the
number of written paths. The registered verdict criteria are unchanged.
Replaying the saved inputs reproduced the published record, including
all four exact matches on Scroll 3 and six on Scrolls 1 and 5.

The [switch shares](../reports/afv_generator_seam_cost.md#how-often-did-written-paths-switch)
use each arm's own output count. On six Scroll 3 cubes the same
number of flagged paths formed a larger fraction of a smaller output.
Compare each input before rounding, and pool counts for the group.
All recorded denominators are positive. An empty output has no defined
share. A path can follow two annotations without switching physical sheets.

Recheck the table and the original verdict from the repository root.

```sh
python -m pytest -q tests/test_afv_generator_seam_repair_report.py tests/test_afv_generator_join_line.py -k 'switch_shares or preserves_published_join_line_results'
```

### Check switching share when only some cubes are trimmed

The [trim budget](../reports/afv_generator_seam_cost.md#can-we-avoid-adding-merges-on-each-job)
limits the number of switching paths. Even a schedule that keeps
that count flat can raise the share of written paths flagged.
Here trimming just the first cube leaves two flagged paths among
150 outputs, up from two among 200.

```python
from fractions import Fraction
from repro.fibers.seam_switch_budget import switch_share_change

rows = {"main": {"switches": 1, "written": 100},
        "line": {"switches": 1, "written": 50}}
jobs = [{"rows": rows}, {"rows": rows}]
assert switch_share_change(jobs, (0,)) == Fraction(1, 300)
```

Use the untrimmed output on every skipped cube in both totals.
Pool counts before dividing and compare exact shares. An empty
pooled output leaves the comparison undefined. Keep the original
switch count and merge limits when adding this check. The
[comparison](preregistration/2026-12-31_switch_share_budget.md)
uses hindsight and leaves surface quality open. Keep the schedule
results private for owner review.

### Check what happens if a selected trim is rejected

The [pooled screen](../reports/afv_generator_seam_cost.md#can-we-avoid-adding-merges-on-each-job)
can accept two jobs together when one cancels merges added by
the other. Check each proposed selection with one result at a time
restored to main. Retain every cube and charge all planned trim
seconds. Recomputing the budget on the remaining trims would give
credit for time already spent.

`trim_omissions(cubes, indices, 4, "line")` in the
[replay](../repro/fibers/seam_trim_omission.py) takes zero-based
indices. The key `None` gives the planned result. Each other key
identifies the job restored to main. Require every result, including
the plan, to pass `verdict(half_time=True, limit_share=False)` for
protection under the original half-time and pooled count limits.
A question mark means display rounding leaves a decision open.
The [comparison](preregistration/2026-12-31_trim_omission.md)
assumes main is available. Keep results private for owner review.
The cost of retaining that output and independent surface validation
remain open.

## Require matching reference windows for Villa #2711

At `2129a88b`, a saved Scroll 3 row with −1 lost crossings still
received `LINE_KEEPS_THE_GAIN`. Missing counts could crash the summary.
The registered verdict compares lost crossings against main plus 18.
It needs the same reference windows in both arms.

The [recorder](../scripts/afv_generator_join_line.py) now requires
nonnegative integers for exactly whole, broken and lost on each cube.
Their sum must agree between main, its earlier copy, the gate and the
line. The default zone has no single-block reference. Replaying the
published records preserves the verdict. Matching totals cannot detect
exchanged windows or prove a better surface fit.

The [cost comparison](../reports/afv_generator_seam_cost.md#how-much-did-lost-crossings-fall)
keeps the five smaller cubes with unchanged losses. Recovering individual
transitions still needs paired window identities. Reproduce both tables
and the saved-input checks from the repository root.

```sh
python repro/fibers/seam_cost.py
python -m pytest -q tests/test_seam_cost.py tests/test_afv_generator_join_line.py
```

## Pair crossings on the same reference windows

At `c0aee1b1`, two synthetic references with just one family label
silently produced one window. With both labels, moving the only
output from the first reference to the second left both summaries
at one whole and one lost. The second run lost a window that the
first covered. The [retained counts](../reports/afv_generator_seam_cost.md#which-windows-became-whole)
can bound this effect on the Villa #2711 cubes.

The [scorer](../scripts/afv_generator_block_seams.py) now rejects
unequal reference and family lengths. With both sets of written paths
available locally, build the windows once from the single-block
reference. Use the same cube, coordinate frame and family convention
for both arms. With the scripts directory on the Python path, use

```python
import afv_generator_block_seams as seams

windows = seams.crossings(reference_paths, reference_families, cube_size)
matrix = seams.crossing_transitions(
    windows, main_paths, main_families, line_paths, line_families
)
new_losses = matrix["whole"]["lost"] + matrix["broken"]["lost"]
```

Compare row sums with main and column sums with line before interpreting
the matrix. The [swap and unchanged controls](../tests/test_afv_generator_block_seams.py)
use synthetic paths. No original cube has been shown to have a missing
label. Actual transitions still require the original paths. A change in
coverage cannot establish a correct fiber identity or a better sheet fit.

## Check near ties in ink inspection choices

At `a830c868`, the [fixed inspection check](#check-whether-an-ink-map-redirects-a-fixed-inspection-area)
reported no cutoff tie for either of two synthetic maps. With one tile
to inspect, a top pair of 101 and 100 can reverse if each byte changes
by one level. A pair of 103 and 100 keeps its order. A matrix view of
the same valid byte map also raised an axis error during ranking.
The scorer now uses array semantics after rejecting masked inputs.

For Villa #2933 comparisons, set the grid, budget and allowed change
before scoring. Use complete byte maps aligned to the same physical
area. The [sensitivity check](preregistration/2026-12-25_ink_tile_stability.md)
allows each pixel to change independently within the chosen radius,
clipped to the byte range. Because tiles do not overlap, lowering every
selected tile and raising every other tile attains the maximum possible
number of replacements. Keep row-major tie breaking.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import review_tiles, tile_displacement

def replacement_range(before, after, divisions, budget):
    grid = dict(divisions=divisions, budget=budget)
    left, _ = review_tiles(before, **grid)
    right, _ = review_tiles(after, **grid)
    moved = int(np.count_nonzero(right & ~left))
    slack = sum(tile_displacement(image, **grid, radius=1) for image in (before, after))
    return max(0, moved - slack), moved, min(int(budget), moved + slack)
```

Each displaced tile in either map can change the paired count by at
most one. The paired limits can be conservative. Compare the full
rebuild with both the original and a matched prefix rebuild. Retain
checkpoint controls. A refused group has no map to score. The
[tests](../tests/test_ink_review_tiles.py) enumerate all 6,561 signed
one-level adjustments on an eight-pixel fixture. This measures ranking
stability only. It does not estimate model error or ink accuracy.

## Check which ink tiles can actually enter the budget

At `30d41498`, the [near-tie bounds](#check-near-ties-in-ink-inspection-choices)
allow zero or one replacement on the following Villa #2933 inspection
control. Each map has two tiles competing for one place. One map can
only select a tile in the top row and the other only in the bottom row.
Exactly one replacement is unavoidable.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import review_tile_options

top = np.array([[101, 100], [0, 0]], dtype=np.uint8)
bottom = top[::-1]
a = review_tile_options(top, divisions=2, budget=1)
b = review_tile_options(bottom, divisions=2, budget=1)
assert {len(x - y) for x in a for y in b} == {1}
```

The [registered check](preregistration/2026-12-25_ink_tile_choices.md)
keeps the same clipping, one-level limit and row-major ties. It tries
each candidate set on grids up to four by four. If the weakest selected
tile at its highest score beats every outsider at its lowest, those
choices are possible together. Disjoint tiles allow every pixel to
reach its chosen extreme. The [tests](../tests/test_ink_review_tiles.py)
compare all possible choices with exhaustive pixel changes.

Use aligned physical regions and the same grid and budget for the
original, prefix rebuild and full rebuild. When comparing two distances
from the original map, use the same original selection for both
distances in each trial. If a map is reused unchanged, its selection
must also be reused. Independent perturbations apply to distinct maps.
Retain checkpoint comparisons and guard refusals separately. The
calculation measures inspection location under the specified pixel
changes. It cannot establish a reading benefit or a real noise rate.

## Spend one ink inspection budget across checkpoints

At `2d1248ca`, selecting tiles separately for two checkpoints can
count the same location twice. For the Villa #2933 comparison, a
reader inspecting a single region may instead want one list of tiles.
The byte scorer rejects a floating-point mean. Converting that mean
back to bytes can introduce a cutoff tie and change the selected area.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import review_mean_tiles, review_tiles

maps = np.array([[[100, 100], [0, 0]], [[100, 101], [0, 0]]], np.uint8)
rounded = np.rint(maps.mean(0)).astype(np.uint8)
left, tied = review_tiles(rounded, divisions=2, budget=1)
assert tied and left[0, 0]
right, tied = review_mean_tiles(maps, divisions=2, budget=1)
assert not tied and right[0, 1]
```

The [registered comparison](preregistration/2026-12-25_ink_pooled_review.md)
sums bytes over both tile area and checkpoints. Equal denominators
make 201 beat 200 before any rounding. The [tests](../tests/test_ink_review_tiles.py)
check every budget against direct sums on a rectangular image.

Stack only predictions aligned to the same region and pixel grid.
Rank each resolution separately on matching physical tiles. Compare
the full rebuild with both the original and the matched prefix, and
keep native fallback, checkpoint differences and guard refusals separate.
This measures where inspection goes. Whether it improves ink yield
requires separate evidence from aligned labels.

## Score the pooled ink choices against aligned labels

At `a1db15f2`, the [pooled inspection rule](#spend-one-ink-inspection-budget-across-checkpoints)
measures which locations change. The remaining Villa #2933 question
is how much labeled ink those locations contain. Thresholding a block
of 16 pixels at eight and treating every smaller count as bare can
make a one-pixel change look like a fully observed loss of an entire
cell. The [registered comparison](preregistration/2026-12-25_ink_pooled_yield.md)
keeps blocks with one through seven marked pixels unknown on the
coarse grid and scores their valid pixels on the native grid.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import paired_ink_bounds, review_labels

ink = np.zeros((4, 8), bool)
ink[:2] = True
ink[0, 7] = False
full = np.ones_like(ink)
cells, native = review_labels(
    ink, supervised=full, validation=full, ct_support=np.ones((1, 2), bool)
)
before = np.array([[[True, False]]])
assert paired_ink_bounds(before, ~before, ink=cells.ink, known=cells.known) == (-1, -1, 0)
assert paired_ink_bounds(before, ~before, ink=native.ink, known=native.known) == (-1/16,) * 3
```

Freeze the selections before scoring. Verify physical origins and
derive common scan support with `nonzero_ct_mask` at factor four.
Use the same selections and support on both grids, including the
native fallback. Retain the full area in the denominator, record
coverage and bound missing labels separately on each grid. Keep
the original, matched prefix, spatial shifts and single checkpoints
as controls. Report guard refusals separately. These comparisons
cannot establish a reading benefit or generalize across volumes.

## Measure extra inspection area at matched ink counts

The [December 25 plan](preregistration/2026-12-25_ink_extra_area.md)
asks how far a reviewer would need to continue down a frozen ranking
to match a baseline count. The fixed-area score loses that information.
Here both first choices lose the only ink pixel, but the rankings reach
it at different depths.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import extra_review_tiles

base = np.array([[True, False, False, False]])
known = np.ones_like(base)
for ids, extra in [([1, 0, 2, 3], 1), ([1, 2, 3, 0], 3)]:
    result = extra_review_tiles(base, np.array(ids), ink=base, known=known)
    assert result == (extra,) * 3
```

Sum extra tiles across disjoint regions of equal tile area. Each
region keeps its starting budget even if it reaches the target early.
A shared pixel cancels at every cutoff, so assigning missing ink only
outside the baseline gives the earliest possible match. Assigning it
only inside gives the latest. Each comparison has its own bounds.

Keep source measurements and the filing note private for owner review.
This measures area given the labels and ranking. A prospective study
would need an independent stopping rule, another volume and a timed
reading task. The proposed Villa #2933 guard itself only rejects
inconsistent groups and does not choose a replacement input.

## Check whether two local surface fits can choose the same tilt

For the [cross-patch check](#check-the-actual-grid-vertices-used-in-a-cross-patch-fit)
of Villa #2711, different winners on a sampled grid leave a question
open. Could both fits choose the same tilt within the tolerance used
to verify the loss calculations?

Here the original fit prefers −1 and the edited fit prefers +1. Both
have relative winding loss 10 at each slope. The strip losses differ
by one, so the weighted loss gap is two. A winding change strictly
below 1/5 cannot close that gap, whereas a limit of 1/4 permits either
slope to win in both fits. The observed grid step is the same.

```python
from fractions import Fraction
from scripts.fiber_fit_margin import common_tilt_margin

before = {-1: (10, 1), 1: (10, 2)}
after = {-1: (10, 2), 1: (10, 1)}
for limit, expected in [(Fraction(1, 5), ()), (Fraction(1, 4), (-1, 1))]:
    result = common_tilt_margin(
        before, after, winding_limit=limit, strip_limit=Fraction(0)
    )
    assert result.excess == 2 and result.slopes == expected
```

Follow the [registered comparison](preregistration/2026-12-25_cross_patch_margin.md)
on matched samples. For each slope take its excess above each arm's
minimum, then the larger of the two. Lowering that slope and raising
every other one helps both arms simultaneously. The largest possible
improvement in either gap approaches twice the weighted limit (five
times winding plus twice strip). Strict limits exclude the endpoint.
A third slope can qualify even if neither original winner does.

Keep the source curves and results private for owner review. A check
tolerance describes what the check can distinguish. Actual errors
require independent loss values, and surface validation still requires
an accepted link and separately traced reference geometry.

## Check which original ink locations a retry recovers

The [matched count](#measure-extra-inspection-area-at-matched-ink-counts)
can hide complete displacement. With two equally marked tiles, the
replacement ranking can match the original count in its first tile and
still miss every original location.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import extra_review_tiles, extra_tiles_for_recovery

base = np.array([[True, False]])
order = np.array([1, 0])
ink = np.ones_like(base)
assert extra_review_tiles(base, order, ink=ink, known=ink) == (0, 0, 0)
assert extra_tiles_for_recovery(base, order, ink=ink, known=ink, percent=90) == (1, 1, 1)
```

For the [registered replay](preregistration/2026-12-25_ink_retained_locations.md),
compare the candidate's prefix with the same physical locations on
the baseline grid. At 90% recovery the number of visited baseline ink
pixels must be at least nine times the number still unvisited. The
earliest possible success at a cutoff assigns missing baseline ink
only to visited pixels. The latest assigns it only to unvisited pixels.
These fills can change between cutoffs. For any fixed fill, success
persists as the prefix grows, so the first possible success and last
possible failure give attainable limits on the area needed.

Keep measurements and filing language private for owner review.
The proposed Villa #2933 check refuses inconsistent inputs. It cannot
choose a replacement map. Revisiting the same pixels is a measure of
spatial continuity between inspections and says nothing about whether
the original selection was the best one to read.

## Score a fiber fit's chosen tilts on another draw

The [tolerance check](#check-whether-two-local-surface-fits-can-choose-the-same-tilt)
keeps one draw of patch points fixed. Repeating the same change in
tilt on another draw still leaves a question open. Would both fits
prefer their own tilt if we scored the first pair on the second draw?

Here both edits move one step. On the other draw both fits prefer
the middle tilt. Each pair of numbers at a slope gives winding and
strip loss.

```python
from scripts.fiber_fit_margin import tilt_transfer

draws = {
    "a": ({0: (0, 0), 1: (0, 1), 2: (1, 2)}, {0: (0, 2), 1: (0, 1), 2: (1, 0)}),
    "b": ({0: (1, 0), 1: (0, 1), 2: (0, 2)}, {0: (1, 2), 1: (0, 1), 2: (0, 0)}),
}
scores = tilt_transfer(draws)
assert scores["a", "b"] == (0, 1, -3, 7)
assert scores["b", "a"] == (1, 2, 7, -3)
```

Read each row as the two tilts chosen on the first draw, then the
loss each fit saves by choosing its own tilt over the other on the
second draw. Keep negative values and ties. Follow the
[registered comparison](preregistration/2026-12-25_tilt_transfer.md)
and check the saved sample identities before scoring. Equal winding
losses alone cannot establish identical samples.

Keep measurements and filing notes private. These comparisons reuse
the same route. The practical test still needs an automatically
accepted link that changed and independent sheet labels.

## Budget the next inspection after an ink map retry

[Location recovery](#check-which-original-ink-locations-a-retry-recovers)
uses labels to find a stopping point. A reviewer who already inspected
some tiles can choose a fixed number of new ones without labels. Simply
restarting at the top of the new ranking can spend that budget on
tiles the reviewer already saw.

Here the first retry tile repeats work. Continuing selects tile 2 and
switching selects tile 3. Both selections add one tile.

```python
import numpy as np
from repro.sota_data.ink_review_tiles import next_review_tiles

seen = np.array([[True, True], [False, False]])
original = np.arange(4)
retry = np.array([0, 3, 1, 2])
before = next_review_tiles(seen, original, budget=1)
after = next_review_tiles(seen, retry, budget=1)
assert np.flatnonzero(before).tolist() == [2]
assert np.flatnonzero(after).tolist() == [3]
```

Use aligned grids and freeze both selections. Pass only the added tiles
to `paired_ink_bounds` as `before[None]` and `after[None]`. Follow the
[registered comparison](preregistration/2026-12-26_ink_unseen.md)
for controls and missing labels. Keep the results and proposed filing
language private. A refused group produces no ranking. A replacement
input is a separate choice. Actual reading time remains unmeasured.

## Compare separate fiber tilts with one shared tilt

[Scoring one pair of tilts on another draw](#score-a-fiber-fits-chosen-tilts-on-another-draw)
asks whether each fit prefers its own choice to the other's. A single
tilt chosen jointly could beat both choices on the excluded draw.
Here both training draws prefer separate tilts. The test draw favors
the compromise.

```python
from scripts.fiber_fit_margin import shared_tilt_check

left = {-1: (1, 0), 0: (1, 1), 1: (1, 4)}
right = {-1: (1, 4), 0: (1, 1), 1: (1, 0)}
middle = {-1: (1, 9), 0: (1, 0), 1: (1, 8)}
draws = {"a": (left, right), "b": (left, right), "test": (middle, middle)}
assert shared_tilt_check(draws)["test"] == (-1, 1, 0, 4, -18, -16)
```

The original, edited and shared choices are −1, 1 and 0. Separate
choices save four loss units per training draw across the two fits.
On the excluded draw they cost 18 and 16 more units respectively.
Check distinct draw identities and matched samples before applying
the [registered comparison](preregistration/2026-12-26_shared_tilt.md).
Keep omitted vertices out of slope selection. Retain winding-only and copied
inputs as controls.

Keep results and filing suggestions private. A lower loss on resampled
points cannot establish a better surface. The remaining validation
needs a changed link that passes automatic acceptance and an independent
reference for the sheet.

## Check for jumps at native ink patch boundaries

The [patch budget](PRIZE_FILING_2026-12_DRAFT.md) counts work before
occupancy filtering. It cannot tell whether the cheaper prediction
introduces abrupt changes where adjacent patches meet. Compare two
native maps on the same disjoint reference grid, even when one run
uses overlapping patches. Keep the same input, layer window, direction
and checkpoint. Verify the actual calls, ROI and patch origins first.

For a boundary at row 128, compare rows 127 and 128. Subtract the
average absolute jumps across rows 95–96 and 159–160. This synthetic
example has a falling step of 40 byte levels exactly at the boundary.

```python
import numpy as np
from repro.sota_data.ink_seams import line_jumps

image = np.full((256, 256), 100, dtype=np.uint8)
image[128:] = 60
assert line_jumps(image, patch_size=128, offset=32).excess == 40
assert line_jumps(image, patch_size=128, offset=32, centers=True).excess == 0
```

Use complete patches starting at the image origin. For columns transpose
the map and both label masks. To pool axes, add the counts and jump sums
before dividing. With labels, omit the position if any of the three
pairs includes an unknown pixel or crosses a label change. An empty
comparison has no score. A real ink edge can coincide with a grid line.

Keep the [registered controls](preregistration/2026-12-26_ink_seams.md)
and record nulls. Keep measurements private for owner review. A change
in both stride and blending cannot isolate either effect. Reading
accuracy and time saved remain unmeasured.

## Check ink ranking across patch boundaries

The same-label jump check above excludes transitions. To test whether
a smoother map ranks ink above bare papyrus, compare opposite labels
at fixed distances across the same grid. Keep identical known pairs
for both predictions. This synthetic map is perfectly smooth but ties
on the only eligible pair.

```python
import numpy as np
from repro.sota_data.ink_seams import transition_ranks

image = np.full((256, 256), 100, dtype=np.uint8)
ink = np.zeros((64, 64), dtype=bool)
ink[30, 0] = True
known = np.ones_like(ink)
ranks = transition_ranks(image, ink=ink, known=known, patch_cells=32, depth=2)
assert ranks == (0, 1, 0)
assert ranks.score == 0.5
```

Each label covers 4×4 pixels. At pixel row 128 the boundary is cell
line 32. Depth 2 compares cells in rows 30 and 33 by their exact byte
sums. Transpose all three arrays for columns. Pool wins, ties and
losses before scoring. A tie earns half credit. With no eligible pairs
the score is undefined.

Report pair counts by region and retain the [registered distances,
patch centers and shifted controls](preregistration/2026-12-26_ink_transitions.md).
Opposite endpoints can span multiple changes in label. Local ranking
does not measure edge location or legibility. Keep the results and
nulls private for owner review. Independent reading validation remains open.

## Compare ink prediction changes across checkpoints

A mean absolute difference can hide opposite changes at the same
locations. In this synthetic example both checkpoints move by ten
grayscale levels per pixel. Only one of the two pixels moves the
same way.

```python
import numpy as np
from repro.sota_data.ink_agreement import change_agreement

before = np.full((2, 1, 2), 100, dtype=np.uint8)
after = np.array([[[110, 90]], [[110, 110]]], dtype=np.uint8)
score = change_agreement(before, after)
assert score.shared_mean == 5
assert score.fraction == 0.5
```

Match geometry and input hashes across checkpoints within each
condition. Use parent outputs for truncated inputs. A loader refusal
has no score. Count the smaller absolute change at pixels that move
together and divide the sum by the mean absolute-change sum across
checkpoints. If both maps stay fixed or the mask is empty, the
fraction is undefined.

Keep the [registered prefix and shift controls](preregistration/2026-12-26_ink_agreement.md).
Shift both images from the second checkpoint together, leaving the
mask fixed. Use `center=True` separately to remove each map's mean
change before scoring. Keep results private for owner review.
Agreement cannot establish better ink ranking or how often a
truncated stack reaches inference.

## Check shared changes against ink labels

Two checkpoints can agree perfectly while reducing the contrast
between ink and bare papyrus. Here both darken the ink pixel by ten
levels and brighten the bare pixel by ten. Higher scores predict ink.

```python
import numpy as np
from repro.sota_data.ink_agreement import change_agreement, shared_ink_contrast

before = np.full((2, 1, 2), 100, dtype=np.uint8)
after = np.array([[[90, 110]], [[90, 110]]], dtype=np.uint8)
ink = np.array([[True, False]])
known = np.ones_like(ink)
assert change_agreement(before, after).fraction == 1
assert shared_ink_contrast(before, after, ink=ink, known=known).difference == -20
```

Keep the sign of the smaller common change. Average over all known
ink cells and subtract the corresponding mean on known bare cells.
Include disagreements as zeros. A missing class leaves the contrast
undefined. Compare with each checkpoint separately because this
measures only the shared contribution to contrast.

For the [registered label check](preregistration/2026-12-26_ink_contrast.md),
shift **both** checkpoints together against fixed labels. Shifting
only one tests agreement between checkpoints instead. Keep the earlier
ranking results and the new comparison private for owner review.
Independent reading validation remains open.

## Separate patch and fiber losses on an excluded draw

A resampled pair of surface patches can reuse the same fiber strip.
A lower combined loss on the excluded draw can therefore hide a
worse fit to its sampled patches. Keep the slopes chosen by the
[combined fit](#compare-separate-fiber-tilts-with-one-shared-tilt)
and check both contributions at those slopes.

```python
from scripts.fiber_fit_margin import shared_tilt_check, tilt_components

original = {0: (1, 1), 1: (1, 6)}
edited = {0: (1, 5), 1: (1, 1)}
test = ({0: (1, 1), 1: (2, 6)}, {0: (1, 5), 1: (2, 1)})
choice = shared_tilt_check({"train": (original, edited), "test": test})["test"]
before, after = tilt_components(*test, choice)
assert before == (0, 0)
assert after.winding == -5 and after.strip == 8
assert choice.after_gain == 3
```

Here the edited arm saves eight weighted units on the strip but
loses five on winding. Fitting with winding alone would select slope
zero for both arms and miss that tradeoff. Positive savings favor
separate slopes over the common slope. Check the draw identities and
[compare the full strip curves](preregistration/2026-12-26_tilt_components.md)
before treating repeated values as new evidence. Keep the measurements
private. Automatic link acceptance and independent sheet validation
remain open.

## Count the dense patches affected by an ink depth refusal

The December draft at `dcb9a3b7` counts groups and gives aligned
examples. Group size matters when budgeting a fallback. Even at a
fixed overlap, multiplying by the nominal area ratio can miss the
last row and column of patches.

For example, take a synthetic native input of 2049 × 1025 and a
level-2 input of 513 × 257. With 128-pixel patches and stride 64,
the coarse grid needs eight by four starts. Its last two horizontal
starts are 128 and 129. The native grid needs 32 by 16 starts.
With stride 128 the ratio changes.

```python
from repro.sota_data.ink_roi import dense_patch_count

for stride, expected in [(64, (32, 512)), (128, (15, 153))]:
    counts = tuple(
        dense_patch_count(shape, patch_size=128, stride=stride)
        for shape in [(513, 257), (2049, 1025)]
    )
    assert counts == expected
```

For a region, supply the parent shape and half-open ROI in each
level's pixels. Count one pass per group. Divide the sum for refused
inputs by the sum for all inputs at the requested level. To budget
a retry, compare the native and requested sums on the refused subset
alone. Leave that ratio undefined when nothing is refused. Actual
work also depends on occupancy, directions and checkpoints.

**Check the reader before counting refusals.** The closed branch's
[metadata lookup](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/volume_io.py#L51-L58)
requires a Python dict. Passing a Zarr 2.18.3 group directly to
`select_volume_level` skips the guard because its `attrs` is an
Attributes object. Use [Villa's group reader](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vc_reader/src/vc_reader/reader/zarr_group.py#L29-L39)
and include a known depth mismatch as a positive control. Compare with
the guard disabled and with level 0. A skipped check can look like
a clean pyramid. Keep the results of the [paired comparison](preregistration/2026-12-26_ink_census.md)
private for owner review. Measured runtime on complete groups remains open.

## Count ink ranking gains and losses separately

The [December depth retry](PRIZE_FILING_2026-12_DRAFT.md) can change
which planes reach the model. Net ROC AUC alone cannot tell how many
ink–bare comparisons change on the resulting prediction. Here one
ink cell overtakes the bare cell and the other drops below it. AUC
stays at 0.5 even though both pairs reverse.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_rank_changes

before = np.array([[0, 255, 128]], dtype=np.uint8)
after = np.array([[255, 0, 128]], dtype=np.uint8)
ink = np.array([[True, True, False]])
r = ink_rank_changes(before, after, ink=ink, known=np.ones_like(ink))
assert r.pairs == 2 and r.gains == r.losses == 1
assert r.net == 0 and r.gross == 1
```

Use one aligned map per arm and a single known-label mask. Strict
reversals count one and moves into or out of ties count half. Net
change subtracts losses from gains. Gross change adds them. Both
divide by all known ink–bare pairs, including unchanged pairs, and
are undefined if either class is missing.

For the [registered comparison](preregistration/2026-12-26_ink_rank_pairs.md),
score each checkpoint within each region first. Keep the prefix
rebuild and spatial controls. A refusal produces no prediction to
score. Keep measurements private for owner review. Large changes
alone cannot establish an improvement in reading.

## Bound ink patch counts with missing scan chunks

The [level-0 retry](PRIZE_FILING_2026-12_DRAFT.md) can produce a
nonempty prediction despite gaps in its local occupancy scan. The
dense grid counts every origin. The [flat scheduler](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L303-L335)
selects a patch if any cell under its footprint is occupied.

In this synthetic example one of four patches has a known hit.
A second patch overlaps an unverified cell. Treating the cell as
empty gives one selection. Restoring it could double that count.

```python
import numpy as np
from repro.sota_data.ink_roi import occupancy_patch_bounds

scan = np.array([[True, False], [False, False]])
known = np.array([[True, True], [True, False]])
assert occupancy_patch_bounds(
    (8, 8), scan, known=known, patch_size=4, stride=4
) == (1, 2)
```

Use the complete scan grid shape, including missing chunks. Collapse
depth with any nonzero voxel as a hit. Mark a cell known only if its
occupancy is established independently of local fill values. Supply
the full input dimensions at the requested resolution even for an ROI.
This follows Villa's [rounded scale](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L411-L437)
without a user mask. A complete scan gives equal bounds. With partial
coverage, equal bounds also fix the selected origins. The model
can still skip raw empty inputs.

Keep the [paired scan results](preregistration/2026-12-26_ink_scan_budget.md)
private for owner review. Runtime, native signal on skipped patches
and ink quality on complete surfaces remain unmeasured here.

## Check native input under skipped ink patches

The [scan budget](#bound-ink-patch-counts-with-missing-scan-chunks)
can give an exact patch count even when the scan does not represent
all selected native planes. Villa [tests the raw patch before normalization](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L643-L655).
A patch omitted at scheduling never reaches that test.

Take three overlapping 2 × 2 patches across a synthetic input.
The scan selects only the last one. Both omitted patches contain
signal, with one shared position. The selected patch covers one
of the three distinct positions in the omitted pair.

```python
import numpy as np
from repro.sota_data.ink_roi import omitted_patch_signal

signal = np.array([[1, 1, 1, 0], [0, 0, 0, 0]], dtype=bool)
assert omitted_patch_signal(
    signal, omitted={(0, 0), (0, 1)}, scheduled={(0, 2)}, patch_size=2
) == (2, 3, 2)
```

Overlap can determine whether a hit remains covered. Suppose the
scan detects only column 2, counting from zero, and a native hit
lies in column 1. At stride 1 the middle patch reaches both columns.
At stride 2 the middle patch disappears.

```python
import numpy as np
from repro.sota_data.ink_roi import omitted_patch_signal

signal = np.array([[0, 1, 0, 0], [0, 0, 0, 0]], dtype=bool)
for scheduled, lost in [({(0, 1), (0, 2)}, 0), ({(0, 2)}, 1)]:
    assert omitted_patch_signal(
        signal, omitted={(0, 0)}, scheduled=scheduled, patch_size=2
    ) == (1, 1, lost)
```

Use dense and scheduled origins from the same parent grid. Take
their difference to find omissions. Verify all native chunks under
these patches and collapse only the intended planes with any nonzero
value as a hit. Include scheduled neighbors even when their origins
lie outside the area under review. The helper uses one extra boolean
grid the size of the input plane. Counts apply to the full patches.

Keep the [native comparison](preregistration/2026-12-26_ink_native_coverage.md)
private for owner review. An uncovered position with raw signal need
not contain ink. A covered position can still lose a contribution
to the blended prediction. The effect on reading remains open.

## Count changed ink predictions once per parent pixel

A [skipped patch with native signal](#check-native-input-under-skipped-ink-patches)
can lose a contribution to Hann blending even when another patch
covers every hit. Compare the level-0 group TIFF to a direct read
of its verified native array, keeping the same parent grid. The
[flat scheduler](https://github.com/ScrollPrize/villa/blob/56a19c62ec0f6cc0d24fd9a2874c9a55be110aae/vesuvius/src/vesuvius/ink_detection/inference/infer.py#L411-L437)
uses the scan only for the group when neither run has a user mask.

Pooling overlapping ROI TIFFs by concatenation can bias the result.
Here two synthetic regions share one column. The same pixel changes
in both files. Counting bytes gives two changes in six observations.
Counting parent positions gives one change in five pixels.

```python
import numpy as np
from repro.sota_data.ink_roi import unique_roi_pixels

group = np.zeros((2, 1, 3), dtype=np.uint8)
direct = np.array([[[0, 0, 1]], [[1, 0, 0]]], dtype=np.uint8)
keep = unique_roi_pixels([(0, 0), (0, 2)], group, direct)
changed = group != direct
assert (changed.sum(), changed.size) == (2, 6)
assert (changed[keep].sum(), keep.sum()) == (1, 5)
```

Use one small set of equal-sized regions per parent, checkpoint and
stride. Verify origins from the sidecars and match direction, layers
and blending across runs. Include the raw signal mask as another
stack, then intersect it with the returned mask to score only those
positions. If repeated values conflict within a stack, investigate
before pooling. The helper checks each pair of regions.

The [comparison plan](preregistration/2026-12-26_ink_omitted_predictions.md)
keeps the refusal separate from either retry. Preserve the measurements
for owner review. A change in output on selected inputs alone cannot
establish a reading gain.

## Bound ink error when validation labels are missing

When [native ink retries](#count-changed-ink-predictions-once-per-parent-pixel)
disagree, a validation mask can include positions without supervision.
Treating a blank ink label there as bare papyrus can make a prediction
of zero look correct by construction. Check supervision, validation
and CT support separately. Keep unknown positions in the comparison
and give each position one label shared by every prediction.

For example, both checkpoints correct a mistake on the first pixel.
On the second, unlabeled pixel the checkpoints swap decisions.
Whichever label is true, one checkpoint gains and the other loses
there. Averaging separate worst cases would allow zero improvement.
The actual mean error must fall by half a point on a zero-to-one scale.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_loss_bounds

before = np.array([[[0, 0]], [[0, 255]]], dtype=np.uint8)
after = np.array([[[255, 255]], [[255, 0]]], dtype=np.uint8)
known = np.array([[True, False]])
result = ink_loss_bounds(before, after, ink=known, known=known)
assert result.lower == result.upper == -0.5
assert result.known_change == -1
```

Use two aligned checkpoints and [count each position once](#count-changed-ink-predictions-once-per-parent-pixel).
The helper averages changes in squared probability error (Brier score)
across checkpoints. For classification error, encode decisions as
0 and 255 first. Negative changes favor the second run. At an unknown
position, compute the change for each possible label and take the
smaller and larger values after combining the checkpoints. Average
these endpoints with the fixed contributions from known positions.
If no positions have labels, only the bounds are available.

Keep the [paired results](preregistration/2026-12-26_ink_loss_bounds.md)
private for owner review. The bounds apply to the chosen pixels.
They leave whole-surface performance and reading quality open.

## Separate mean shifts from spatial ink error

When [ink rankings change](#count-ink-ranking-gains-and-losses-separately)
after a depth retry, check the size of the errors too. The Brier score
averages squared differences between predicted probabilities and labels.
It can improve even when the map separates ink from bare papyrus less
clearly. In this example the gap shrinks from 128 to 95 byte levels,
but the new mean matches the ink fraction exactly.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_loss_components

before = np.array([[0, 128]], dtype=np.uint8)
after = np.array([[80, 175]], dtype=np.uint8)
ink = np.array([[False, True]])
parts = ink_loss_components(before, after, ink=ink, known=np.ones_like(ink))
assert parts is not None
assert sum(parts) < 0
assert parts.mean_offset < 0 < parts.spread + parts.alignment
```

Pass the original uint8 maps for each checkpoint with the same known
cells in both maps. The helper scales the scores to the 0–1 range
internally and reports each change as the new value minus the old one.

- `mean_offset` tracks the squared difference between the mean
  prediction and the fraction of cells labeled ink.
- `spread` tracks prediction variance.
- `alignment` tracks minus twice the covariance of prediction and label.
  A more positive covariance lowers this term.

The last two terms sum to the change in residual variance because the
labels stay fixed. All three sum to the Brier change up to rounding.
Average checkpoint contributions within a region. If no labels are
known the helper returns `None`. For incomplete labels, also
[bound the change over all cells](#bound-ink-error-when-validation-labels-are-missing).

Keep the [paired measurements](preregistration/2026-12-26_ink_brier_components.md)
private for owner review. These diagnostics leave calibration on new
regions and reading quality open.

## Time the duplicate share used to rank fiber jobs

The [retained fit replay](../reports/afv_generator_seam_cost.md#how-many-fitted-cubes-need-to-stay-available)
leaves a time margin for computing the untrimmed duplicate shares,
retaining fits and cleaning up skipped work. Include resampling and
neighbor queries when timing the ranking. Sorting precomputed scores
alone omits the work of finding nearby paths.

At `9fc9dad2`, both the whole-zone and clipped calculations gathered
the owner of every neighbor into a new array for each sample. The
[shared scorer](../scripts/afv_generator_block_seams.py) now checks
two indices. Each fiber occupies a contiguous range in its family's
tree. A query finds at least itself, and a sorted list contains an
outside index exactly when its first or last index falls outside
that range. Keep the full tree and original index ranges even for
fibers with no queries in the clip.

For example, a fiber just outside the box contributes no queries,
but all samples on the inner fiber have a neighbor exactly at the
radius. The third fiber is isolated.

```python
import numpy as np
from scripts.afv_generator_block_seams import duplicated_share

paths = [np.array([[0, y, 0], [4, y, 0]]) for y in (-1.5, 0, 5)]
box = np.array([0, 0, -1]), np.array([5, 6, 1])
assert duplicated_share(paths, [0, 0, 0], bounds=box) == 0.5
```

Keep the [paired pilot timings](preregistration/2026-12-26_fiber_share_time.md)
private for owner review. The larger jobs still need direct measurements
of scoring time, storage and cleanup before claiming a runtime saving.

## Check ink detail within each coarse cell

A native retry can put ink in the wrong corner of a 4×4 cell without
changing its average score. To check whether the extra detail helps,
compare both maps against native labels on exactly the same pixels.
Include mixed cells even when only one pixel has ink.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_detail_loss

coarse = np.zeros((1, 1), dtype=np.uint8)
native = np.zeros((4, 4), dtype=np.uint8)
native[0, 0] = 255
ink = native > 0
known = np.ones_like(ink)
a = ink_detail_loss(coarse, native, ink=ink, known=known)
b = ink_detail_loss(coarse, native[::-1, ::-1], ink=ink, known=known)
assert a is not None and b is not None
assert a.mean_change == b.mean_change
assert a.detail_change < 0 < b.detail_change
```

Use aligned level 2 and level 0 byte maps for one checkpoint. Mark
a pixel known only with supervision, validation and CT support. A
missing pixel excludes its entire cell. The helper returns `None`
if no complete cells remain. Check alignment and depth separately.

Measure squared error at each native pixel. First replace each coarse
score with the unrounded mean of its 16 native predictions. Then restore
the individual predictions. The two changes, `mean_change` and
`detail_change`, sum to the change in pixel Brier score. Negative
values indicate lower error. The separate `vs_rotated` control subtracts
the error after turning predictions 180 degrees within each cell from
the native error. This preserves the distribution of scores in each cell.

On uniformly labeled cells the detail term is the within-cell prediction
variance. It cannot improve the score. Report mixed cells separately
and keep the [comparison](preregistration/2026-12-26_ink_detail.md)
private for owner review. Label agreement alone cannot establish better
reading quality.

## Check whether a strip weight change can reproduce a fitted tilt

An edited fiber can shift a local fit by one slope step. Could the
original fiber give the same tilt if the fit gave it more weight?
Use the same winding samples and slope grid on both routes. Each
slope maps to a pair of losses for winding and the fiber strip.

```python
from fractions import Fraction
from scripts.fiber_fit_margin import matching_strip_weights

original = {0.0: (0, 5), 1.0: (2, 1)}
edited = {0.0: (0, 7), 1.0: (2, 1)}
weights = matching_strip_weights({"draw": (original, edited)})
assert weights == (Fraction(5, 2), None, False, False)
```

Here the score is five times winding loss plus twice strip loss.
The edit moves the minimum from slope 0 to slope 1. The original
also picks 1 for any strip weight above 2.5. At exactly 2.5, both
scores are 12.5 and slope 0 wins. Ties favor the smaller absolute
slope, then the smaller signed slope.

The result gives lower and upper bounds followed by two flags
indicating which endpoints qualify. A missing upper bound means
the range extends indefinitely. A result of `None` means no single
nonnegative weight works for every pair. Include unchanged routes
to test whether the same weight preserves their choices. For the
[held-out check](preregistration/2026-12-26_tilt_weight.md), select
the weight on the remaining fine draws alone. Keep results private
for owner review. Matching tilts can hide different losses. Testing
surface quality still needs an accepted link affected by the edit
and independent sheet labels.

## Separate local ink ranking from comparisons across regions

A pooled ROC AUC can rise when ranking gets worse in every region.
In this synthetic example the first region has three ink cells and
one bare cell. The second has the reverse. Initially every ink score
beats every bare score in its own region. Replacing each region with
a constant destroys that local signal. The first region now has higher
scores than the second, so its three ink cells beat all three bare cells there.

```python
import numpy as np
from repro.sota_data.ink_agreement import regional_ink_auc

ink = np.array([[[1, 1, 1, 0]], [[1, 0, 0, 0]]], bool)
known = np.ones_like(ink)
before = np.array([[[20, 20, 20, 10]], [[120, 110, 110, 110]]], np.uint8)
after = np.array([[[200] * 4], [[100] * 4]], np.uint8)
old = regional_ink_auc(before, ink=ink, known=known)
new = regional_ink_auc(after, ink=ink, known=known)
assert (old.within.auc, new.within.auc) == (1, 0.5)
assert (old.pooled.auc, new.pooled.auc) == (7 / 16, 12 / 16)
```

Keep only known labels in disjoint regions. Each ink–bare pair has
equal weight and ties receive half credit. Weight the within and
between scores by their pair counts to recover the pooled score.
A region containing just one class contributes no local pairs but
can still affect the pooled score. A score with no pairs is undefined.
The within score gives more weight to regions with more local pairs
than an equal average of regional scores would.

Keep the [paired comparison](preregistration/2026-12-29_regional_ink_auc.md)
private for owner review. Check each checkpoint separately before
averaging changes. Production incidence remains unknown.

### Check ink ranking across adjacent labeled cells

Even inside a single region, a score can rank distant cells better
while reversing the order of ink and bare papyrus at their boundary.
For these four cells, the first two are ink. The number of correctly
ordered pairs rises from one of four to three of four, but the only
pair sharing an edge changes from a win to a loss.

```python
import numpy as np
from repro.sota_data.ink_agreement import nearby_ink_pairs

ink = np.array([[True, True, False, False]])
known = np.ones_like(ink)
for row, overall, adjacent in [([0, 2, 1, 3], 0.25, 1), ([3, 1, 2, 0], 0.75, 0)]:
    image = np.array([row], dtype=np.uint8)
    assert nearby_ink_pairs(image, ink=ink, known=known, radius=3).auc == overall
    assert nearby_ink_pairs(image, ink=ink, known=known, radius=1).auc == adjacent
```

Use one map per region. A radius of one compares edge neighbors in
either direction. Larger radii include pairs whose row and column
distances sum to at most the radius. Keep the same known endpoints
across inputs and checkpoints. Sum wins, ties and pair counts before
computing the fraction with half credit for ties. Report no score
when no pairs qualify. Pairs sharing a cell are dependent.

Keep the [depth comparison](preregistration/2026-12-29_neighbor_ink_ranking.md)
private for owner review. This test measures local score ordering.
It cannot establish label alignment or the readability of a passage.

## Check whether an ink cutoff transfers after a depth rebuild

A rebuild can preserve the ranking of ink above bare papyrus and
still change a binary mask. In this synthetic example both maps
rank the two ink cells first. Keeping the old cutoff misses one.

```python
import numpy as np
from repro.sota_data.ink_agreement import held_out_ink_thresholds

old = np.array([[[180, 160, 80]], [[190, 150, 90]]], dtype=np.uint8)
rebuilt = old - 30
ink = np.array([[[True, True, False]]] * 2)
known = np.ones_like(ink)
before = held_out_ink_thresholds(old, ink=ink, known=known)
after = held_out_ink_thresholds(rebuilt, ink=ink, known=known)
assert before == (150, 160) and after == (120, 130)
assert (rebuilt[0] >= before[0]).sum() == 1
assert (rebuilt[0] >= after[0]).sum() == 2
```

Stack disjoint regions from one checkpoint and input version.
For each excluded region, pool the other regions' known cells.
Use the highest byte cutoff that maximizes ink F1, including
scores equal to the cutoff. A missing training class gives `None`.
Hold supervision, validation and CT support fixed across versions.

First compare the two maps on the excluded region at the old cutoff.
Then change only the cutoff on the rebuilt map. Report the fraction
called ink and compare F1 with labeling every known cell ink. A large
positive fraction can yield high F1 even with little discrimination.
Keep refusals separate and retain the matched prefix and spatial
controls in the [private comparison](preregistration/2026-12-26_ink_threshold_transfer.md).

## Check both traces inside a seam path

The [pair sweep](../scripts/afv_generator_join_line_pairs.py) flags
a written path when opposite ends lie nearer different hand traces.
A brief turn near one end can trigger that warning. Conversely, a
path can follow the other trace and return before the last window.

```python
import numpy as np
from scripts.afv_generator_block_seams import interior_trace_order

a = np.array([[0, 0, 0], [100, 0, 0]])
b = a + [0, 4, 0]
path = np.array([[0, 0, 0], [30, 0, 0], [30, 4, 0],
                 [70, 4, 0], [70, 0, 0], [100, 0, 0]])
assert interior_trace_order(path, a, b) == (True, True)
assert interior_trace_order(path[:4], a, b) == (True, False)
```

The first flag means a sustained run near A followed by one near B.
The second means B followed by A. Compare the flag matching the
endpoint order on the **same path**. Keep the original endpoint
counts and report matching ends with interior changes separately.

Supply ordered XYZ polylines in one voxel frame. Exclude ten voxels
at each end. On the centered half-voxel grid, a run needs at least
21 consecutive samples within two voxels of one trace and at least
half a voxel closer to it than to the other. Gaps between runs are
allowed. Fewer than 42 interior samples gives `None`. A run measures
proximity on this grid and cannot establish fiber identity. Keep the
[paired results](preregistration/2026-12-26_seam_trace_order.md)
private for owner review.

## Check false positives on bare papyrus after an ink rebuild

A cutoff that limits false positives on one region can miss every
ink cell on another. In this example the last cell in each region
is ink. Each cutoff allows one false positive among the four bare
cells in the **other** region.

```python
import numpy as np
from repro.sota_data.ink_agreement import held_out_background_thresholds

scores = np.array([[[100, 90, 80, 70, 120]],
                   [[200, 190, 180, 170, 210]]], dtype=np.uint8)
bare = np.array([[[True, True, True, True, False]]] * 2)
cuts = held_out_background_thresholds(scores, bare=bare, max_fp_percent=25)
assert cuts == (191, 91)
assert not (scores[0] >= cuts[0]).any()
assert (scores[1] >= cuts[1]).all()
```

Stack disjoint regions from one input and checkpoint. Mark only
known bare cells with `known & ~ink`. Pool these cells outside each
test region. Take the lowest integer cutoff that meets the limit,
counting ties at the cutoff as ink. Keep 256 as an integer since
it rejects every byte. Skip a fold with no training negatives
(`None`).

On the excluded region report both the fraction of known bare cells
called ink and the fraction of known ink recovered. Subtract the
first from the second to get Youden's J. Both constant masks score
zero when both classes are present. Keep the
[comparison and controls](preregistration/2026-12-27_ink_false_positives.md)
private for owner review.

## Check whether one trace stays close to the whole path

The [ordered run check](#check-both-traces-inside-a-seam-path)
allows gaps between runs. To check a possible gap, ask two questions.
Does the path ever leave both traces at once? Can a single trace
stay close to the path throughout?

```python
import numpy as np
from scripts.afv_generator_block_seams import seam_distance_bounds

a = np.array([[0, 0, 0], [100, 0, 0]])
b = a + [0, 3, 0]
path = np.array([[0, 0, 0], [50, 0, 0], [50, 3, 0], [100, 3, 0]])
bounds = seam_distance_bounds(path, a, b)
assert bounds.union[1] <= 2
assert bounds.fixed[0] > 2
```

Here the path stays within two voxels of the pair. Neither trace
alone stays within two voxels of every point on the path. For
`union`, choose the nearer trace at each point before taking the
maximum distance. For `fixed`, take the maximum for each trace
first and keep the smaller maximum.

Both results give a lower and upper bound in voxels. Preserve
vertices and subdivide every segment into steps of at most half
a voxel. The nearest sample along a segment is at most a quarter
voxel away. Subtract that much for possible reference sampling
error and add it for possible peaks between path samples. If the
lower bound is at or below the tolerance and the upper bound
exceeds it, leave the decision unresolved.

Supply XYZ polylines in a common voxel frame. This measures distance
from the output to the traces. It cannot establish reference coverage,
traversal order or physical identity. Keep the
[paired comparison](preregistration/2026-12-27_seam_distance.md)
private for owner review.

## Check whether any ink cutoff can meet both targets

A [held-out cutoff](#check-false-positives-on-bare-papyrus-after-an-ink-rebuild)
can miss a recall target even when another cutoff would work.
Use the scored region's own labels only after recording the held-out
result. The following synthetic map has two ink and three bare cells.
Allowing 10% false positives permits zero mistakes on three bare cells.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_cutoff_limits

scores = np.array([[190, 180, 180, 180, 0]], dtype=np.uint8)
ink = np.array([[True, True, False, False, False]])
known = np.ones_like(ink)
limits = ink_cutoff_limits(scores, ink=ink, known=known,
                           max_fp_percent=10, min_recall_percent=50)
assert limits == (181, 190)
scores[0, 0] = 180
limits = ink_cutoff_limits(scores, ink=ink, known=known,
                           max_fp_percent=10, min_recall_percent=50)
assert limits == (181, 180)
```

Scores at the cutoff count as ink. In the first case every cutoff
from 181 through 190 works. In the second, recovering any ink
requires including both bare cells tied at 180. When `min_for_fp`
exceeds `max_for_recall`, changing the cutoff alone cannot meet
both targets. A missing class gives `None`. Keep 256 as an integer
for a cutoff that calls nothing ink.

For a shared cutoff, intersect the ranges from all required regions.
This is a retrospective upper bound on what threshold selection can
achieve. Keep the [paired study](preregistration/2026-12-27_ink_cutoff_limits.md)
private and report held-out performance separately.

## Check joint ink cutoffs on the same cells

[Separate cutoff ranges](#check-whether-any-ink-cutoff-can-meet-both-targets)
do not tell us whether two checkpoints can identify the same ink.
Consider two identical regions with ink in the first two cells and
bare papyrus in the last two. Each checkpoint ranks a different bare
cell first. At a 10% false positive limit, neither can afford a single
bare call. The separate cutoffs are both 241 and miss all the ink.
Requiring both scores to reach 120 finds both ink cells and no bare ones.

```python
import numpy as np
from repro.sota_data.ink_agreement import held_out_joint_thresholds

a = np.array([[[120, 130, 240, 10]]] * 2, np.uint8)
b = np.array([[[120, 130, 10, 240]]] * 2, np.uint8)
ink = np.array([[[True, True, False, False]]] * 2)
assert held_out_joint_thresholds(
    a, b, ink=ink, known=np.ones_like(ink), max_fp_percent=10
) == ((120, 120), (120, 120))
```

Fit each pair on the other regions only. The [paired check](preregistration/2026-12-29_joint_ink_cutoffs.md)
uses known ink and bare labels for joint selection. The separate
background rule uses bare labels alone. Their difference includes
the effect of using more label information. Count held-out regions
meeting both targets individually. Pooled rates can pass when each
region misses at least one target. Keep the measured results private
for owner review. Production incidence remains unknown.

### Match calibration labels when comparing one ink score with two

A rule using both ink and bare labels can choose a different cutoff
even when it uses just one map. With training ink scores 220 and 220
and a bare score of 100, the lowest zero-error cutoff on bare cells
is 101. Maximizing ink hits, then minimizing bare errors and breaking
ties toward higher cutoffs selects 220. Both fit the training labels
perfectly. Only the first marks a held-out score of 150 as ink.

Use the same two stacks, labels and budget as above. Fit the single
checkpoint on the other regions too. A cutoff of zero on either map
admits every score there, leaving the decision to the other map.

```python
single = held_out_joint_thresholds(
    a, b, ink=ink, known=np.ones_like(ink), max_fp_percent=10, single_only=True
)
assert single == ((256, 0), (256, 0))
```

In the disjoint-error example above, neither single checkpoint can
recover ink within budget. The joint search includes every single
choice, so it can never lose training hits. Count gains and losses
on the omitted regions before claiming an advantage. Keep the
[matched comparison](preregistration/2026-12-29_matched_ink_labels.md)
private for owner review.

### Check whether one pair of ink cutoffs can work across regions

When a held-out region fails, check whether any cutoff pair could
meet both targets there. Score both maps on the same cells. Then
count how many regions pass at each fixed pair. Maximizing that
count can give a smaller answer than tuning each region separately.

```python
import numpy as np
from repro.sota_data.ink_agreement import joint_cutoff_mask

ink = np.array([[True, False, False]])
grids = []
for low in (10, 120):
    a = np.array([[low + 50, low, 240]], np.uint8)
    b = a[:, [0, 2, 1]]
    grids.append(joint_cutoff_mask(a, b, ink=ink, known=np.ones_like(ink),
                                   max_fp_percent=10, min_recall_percent=20))
assert sum(grid.any() for grid in grids) == 2
assert np.sum(grids, axis=0).max() == 1
```

In the first region both cutoffs must be between 11 and 60 inclusive.
In the second both must be between 121 and 170. There is no overlap.
The grid's first row and column test either map alone. A missing
class returns `None` and leaves that region unscorable. These limits
use the scored labels. Keep them separate from held-out results and
keep the [paired study](preregistration/2026-12-29_joint_cutoff_limits.md)
private for owner review.

### Select ink cutoffs by the number of regions meeting both targets

The pooled rule maximizes ink hits across the training cells. A region
with many bare cells can dilute errors in a smaller one. To check that
effect, keep the pooled false positive cap and first maximize how many
training regions meet both the recall floor and the false positive cap.
Use the original pooled rule to break ties.

```python
import numpy as np
from repro.sota_data.ink_agreement import held_out_joint_thresholds

scores = np.zeros((3, 1, 10), np.uint8)
scores[:, 0, 0] = 210
scores[0, 0, 1:5] = [100, 100, 100, 120]
ink = np.zeros_like(scores, dtype=bool)
ink[:, 0, 0] = True
ink[0, 0, 1:4] = True
known = np.ones_like(ink)
pairs = held_out_joint_thresholds(
    scores, scores, ink=ink, known=known, max_fp_percent=10,
    min_regional_recall_percent=20,
)
assert pairs[2] == (210, 210)
strict = held_out_joint_thresholds(
    scores, scores, ink=ink, known=known, max_fp_percent=10,
    per_region_fp=True,
)
assert strict[2] == (210, 210)
```

With the third region omitted, the pooled cutoffs of 100 recover all
five ink cells at a cost of one bare error in fifteen. That error is
one in six in the first region, above the 10% cap. Cutoffs of 210
recover one ink cell in each region with no bare errors. Both regions
now meet the targets, at a cost of three missed ink cells.

Count these tradeoffs on the training regions and score the omitted
region separately. Better training coverage need not transfer. Keep
the [paired comparison](preregistration/2026-12-29_regional_ink_targets.md)
private for owner review.

The [separate cap comparison](preregistration/2026-12-30_ink_regional_cap.md)
uses `per_region_fp=True` to require the cap in **every** calibration
region before maximizing total ink hits. Here it also selects 210.
The rules can differ because maximizing the number meeting both targets
allows errors above the cap elsewhere. A calibration region with no
known bare cells makes the separate cap undefined. Report that fold as
missing, distinct from a valid cutoff that calls no ink.

### Count false positive cap violations at shared ink cutoffs

The shared ceiling counts regions meeting both targets. It does not
say how many other regions must exceed the false positive cap to reach
it. Consider two regions with one ink cell and one bare cell each.
Give both checkpoints the same scores.

```python
import numpy as np
from repro.sota_data.ink_agreement import joint_cutoff_tradeoff

ink = np.array([[[True, False]], [[True, False]]])
for bare, safe in [(220, 0), (20, 9760)]:
    scores = np.array([[[100, 0]], [[0, bare]]], np.uint8)
    counts = joint_cutoff_tradeoff(
        scores, scores, ink=ink, known=np.ones_like(ink),
        max_fp_percent=10, min_recall_percent=20,
    )
    assert counts[:, 1].sum() == 10200
    assert counts[0, 1] == safe
```

In both cases only the first region can pass. The larger cutoff must
be between 1 and 100. When the second region's bare score is 220,
every such pair calls that bare cell ink. At 20, cutoffs above 20 can
avoid that error. A region that misses the recall floor while staying
under the cap counts as neither a success nor a violation.

Row v counts pairs with exactly v violations. Sum rows zero through v
before finding the highest attainable success count for that budget.
Return `None` for a missing class. Keep this [retrospective comparison](preregistration/2026-12-30_ink_cap_violations.md)
private for owner review and separate from held-out estimates.

### Check the same ink cutoffs on the same regions after a rebuild

Separate histograms discard region identity. In this synthetic example,
each input has 10,200 cutoff pairs that meet both targets in one region.
The retry reverses the scores across regions while labels stay fixed.

```python
import numpy as np
from repro.sota_data.ink_agreement import joint_cutoff_tradeoff

scores = np.array([[[100, 0]], [[0, 100]]], np.uint8)
retry = scores[::-1]
ink = np.array([[[True, False]], [[True, False]]])
options = dict(ink=ink, known=np.ones_like(ink),
               max_fp_percent=10, min_recall_percent=20)
before = joint_cutoff_tradeoff(scores, scores, **options)
after = joint_cutoff_tradeoff(retry, retry, **options)
assert np.array_equal(before, after) and before[1, 1] == 10200
both = joint_cutoff_tradeoff(scores, scores, retry=(retry, retry), **options)
assert both[2, 0] == 10201 and not both[:, 1:].any()
```

For a larger cutoff between 1 and 100 inclusive, the first region
passes only on the original and the second only on the retry. Each
exceeds the false positive cap on the other input. At (0, 0) both
regions exceed the cap twice and each still counts once.

Use the same region order, checkpoint order and known cells. A shared
success can involve different ink hits within a region. Keep the
[retrospective comparison](preregistration/2026-12-30_ink_cutoff_transfer.md)
private for owner review and separate from held-out calibration.

### Check which ink hits survive on the same cells

In this synthetic example, both inputs call half of the ink and half
of the bare cells in each region when the larger cutoff is between
1 and 100 inclusive. The retry swaps every call. The two inputs share
no ink hits and together flag every bare cell.

```python
import numpy as np
from repro.sota_data.ink_agreement import joint_cutoff_tradeoff

a = np.array([[[100, 0, 100, 0]]] * 2, np.uint8)
b = a[..., ::-1]
ink = np.array([[[True, True, False, False]]] * 2)
options = dict(ink=ink, known=np.ones_like(ink), retry=(b, b),
               max_fp_percent=50, min_recall_percent=50)
regional = joint_cutoff_tradeoff(a, a, **options)
shared = joint_cutoff_tradeoff(a, a, same_cells=True, **options)
assert regional[0, 2] == 10200
assert not shared[:, 1:].any()
```

With fixed cutoffs, use the lower of the two input scores for each
checkpoint to find cells called on both inputs. Count the union of
bare calls by adding both counts and subtracting the overlap. Taking
the higher score for each checkpoint can mix scores from different
inputs and count a call that neither input made.

Keep the [paired comparison](preregistration/2026-12-31_ink_common_cells.md)
private for owner review. This retrospective test measures agreement
on labeled cells. Keep the held-out estimates separate.

### Check whether retuning can restore the same ink hits

A depth rebuild can change the score scale. Here both inputs rank
the ink cell first. The original requires a cutoff above 150 to
avoid the bare cell. The retry requires a cutoff at most 100 to
keep the ink. No common cutoff pair works.

```python
import numpy as np
from repro.sota_data.ink_agreement import retuned_ink_feasible

old = np.array([[200, 150]], np.uint8)
new = np.array([[100, 50]], np.uint8)
ink = np.array([[True, False]])
assert retuned_ink_feasible(
    old, old, retry=(new, new), ink=ink, known=np.ones_like(ink),
    max_fp_percent=0, min_recall_percent=100,
)
```

For each feasible pair on one input, credit the other input only
for ink the first already called. Charge additional bare calls
against the remaining budget. Each region may choose its own four
cutoffs. Failure rules out a fix by retuning these cutoffs alone.
Success leaves calibration on unseen regions open. Keep the
[comparison](preregistration/2026-12-31_ink_retuning.md) private
for owner review.

### Check ink decisions across circular shifts

Two half-map shifts sample just two displacements. In this example
neither improves on the aligned result, yet a diagonal shift recovers
the only ink cell.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_shift_counts

calls = np.zeros((4, 4), bool)
calls[0, 0] = True
ink = np.zeros_like(calls)
ink[1, 1] = True
hits, errors = ink_shift_counts(calls, ink=ink, known=np.ones_like(ink))
assert hits[0, 0] == hits[0, 2] == hits[2, 0] == 0
assert hits[1, 1] == 1 and errors[1, 1] == 0
```

Freeze the cutoffs fitted on the other regions. Shift the complete
decision map before applying the known-cell mask. Otherwise calls
on unlabeled cells disappear even when they move onto labeled cells.
Count passing regions at the same shift across maps. Keep alignment
as the reported placement. Wrapped shifts reuse cells and introduce
artificial boundaries, so their ranks are descriptive. Keep the
[comparison](preregistration/2026-12-30_ink_shift_controls.md)
private for owner review.

### Check ink decisions at small offsets without wrapping

A circular shift can bring calls across the far edge of a region.
For a local check, [use the same supported centers as the ranking test](#test-ink-ranking-at-small-offsets).
Compare calls on individual cells. In this example the hit count
stays at one when sampling one column to the right, but the detected
cell changes.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_call_offsets

calls = np.zeros((3, 4), bool)
calls[1, 1:4] = [True, False, True]
mask = np.ones_like(calls)
counts = ink_call_offsets(calls, ink=mask, known=mask, support=mask, radius=1)
assert counts[0, 0][1, 1, 1] == 1
assert counts[0, 1][1, 1, 0] == counts[0, 1][1, 0, 1] == 1
```

Index by class, original call and displaced call. Positive offsets
sample below or to the right, the opposite of rolling a map by the
same amount. Freeze each arm's held-out cutoffs. Report the effect
of restricting the labels at zero separately from the effect of
moving on that subset. Keep the [comparison](preregistration/2026-12-30_ink_call_offsets.md)
private for owner review.

### Remove a region from ink calibration and scoring

Each region helps set the cutoffs used to score other regions.
Subtracting one region's test counts leaves its calibration labels
in place. For example, each region below has one ink and one bare
cell. Both checkpoints give the same scores.

```python
import numpy as np
from repro.sota_data.ink_agreement import (
    held_out_joint_thresholds, leave_two_out_joint_thresholds,
)

scores = np.array([[[150, 90]], [[100, 40]], [[200, 50]]], np.uint8)
ink = np.array([[[True, False]]] * 3)
options = {"ink": ink, "known": np.ones_like(ink), "max_fp_percent": 0}
original = held_out_joint_thresholds(scores, scores, **options)
refit = leave_two_out_joint_thresholds(scores, scores, **options)
assert original[0] == (100, 100)
assert refit[0, 1] == (200, 200)
```

Region 0's ink score of 150 passes the original cutoffs. Removing
region 1 leaves only region 2 for calibration, so the same cell
now fails. For each deletion, score the remaining regions twice,
first with the original cutoffs and then with both the deleted and
test regions excluded from calibration. Look up each pair by ascending
index. Keep missing fits undefined. Compare the same known cells and
pool hits and errors with their respective denominators. The folds
overlap. Keep the [sensitivity analysis](preregistration/2026-12-30_ink_region_influence.md)
private for owner review.

### Separate changed ink maps from changed cutoffs

After rebuilding an input, changing the cutoffs too can undo a change
on the very same cell. Even identical totals before and after can hide
both gains and losses. Apply each held-out cutoff pair to both inputs.
Count the four decisions on the same cells, separately for known ink
and known bare papyrus.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_call_patterns

old = np.array([[[90, 90, 210]], [[150, 150, 150]]], np.uint8)
new = np.array([[[120, 210, 90]], [[150, 150, 150]]], np.uint8)
counts = ink_call_patterns(
    old, new, before_cutoffs=(100, 150), after_cutoffs=(200, 150),
    mask=np.ones((1, 3), bool),
)
assert counts[0, 1, 0, 0] == 1
assert counts[0, 1, 0, 1] == counts[1, 0, 1, 0] == 1
```

The axes give the original call, the call after changing just the maps,
the call after changing just the cutoffs, and the final call. On the
first cell the new maps add a call that raising the cutoff removes.
The second cell gains a call under either cutoff pair and the third
loses one under either pair. Each endpoint mask flags just one cell.

Keep the [paired replay](preregistration/2026-12-29_ink_cutoff_changes.md)
private for owner review. The results depend on the two calibration
choices. A refused input supplies no mask to compare.

## Defer a seam trim without fitting the blocks again

The [retained fit replay](../reports/afv_generator_seam_cost.md#how-many-fitted-cubes-need-to-stay-available)
assumes a job can be scored and trimmed later without repeating its
initial fit. The immediate runner used to return only after trimming.
For separate jobs, use [prepare_joins](../scripts/afv_generator_seam_repair.py)
to get the cleaned paths and a callable that holds their fitted blocks.

```python
main, trim = prepare_joins(blocks, joins, low, high, black)
score = duplicated_share([np.asarray(p["points"], float) for p in main],
                         [p["family"] for p in main])
pending[job] = (score, main, trim)
del trim
```

For a selected job call `pending.pop(job)[2]()` to get the final paths
and trim checks. For a skipped job keep `pending.pop(job)[1]`. A
rejected trim returns the original cleaned paths. Run trims serially.
Use a separate exterior mask per job and leave it and the cleaned
paths unchanged while the decision is pending. Each pending callable
keeps the fitted blocks in memory until its last reference is released.

The immediate runner still returns both outputs and its timing record.
Initial scratch cleanup now falls inside the first stage. The trim
stage uses a fresh temporary directory. Compare complete batch times
including scoring, cleanup and temporary storage. Keep the
[three-job pilot](preregistration/2026-12-27_deferred_trim.md)
private for owner review. The eight larger jobs still need measured
overhead and peak memory before claiming a saving.

### Release a fit when its rank is settled

Waiting for every score can retain all fitted blocks at once.
Use `ranked_joins(order, prepare, count=k)` for independent jobs
with distinct, sortable IDs. The callback `prepare(job)` should
return the pair from `prepare_joins` above without keeping another
reference to the trim callable. The runner scores each job once
and selects the highest duplicate shares, breaking ties by lower ID.
It returns two dictionaries keyed by job ID. The first contains
`(untrimmed, final, checks)` and the second contains the scores.
Skipped jobs have `checks is None`. A rejected trim has
`checks["kept"] == False` and still uses a selection slot.

For two trims out of three jobs, the better of the first two is
guaranteed a place even if the third ranks first. Trim that winner
immediately. Only one fit waits for the third job. More generally,
after seeing s of n jobs, at least s − k must be skipped and at least
s − (n − k) must be selected whenever those bounds are positive.
Deciding both as soon as possible leaves at most min(k, n − k)
pending fits between arrivals, plus the active job during preparation.

This still retains the cleaned outputs. For four trims out of eight,
allow four pending fits to avoid refits. A [lower limit](#limit-pending-fits-in-the-ranked-seam-runner)
allows the refits in the [two-slot model](../reports/afv_generator_seam_cost.md#how-many-fitted-cubes-need-to-stay-available). Check actual peak resident
memory separately. Keep the [three-job comparison](preregistration/2026-12-27_fit_release.md)
private for owner review.

### Check fitter response before skipping a trim

A schedule can keep the same number of paths and still change the
points the spiral fitter uses. For each independent job record one
scalar before and after trim at the same spacing and in the same
frame. Fix the selection from untrimmed scores before inspecting
either loss. For example, with synthetic radius losses, trimming
only jobs b and c reverses the sign of the mean change.

```python
from repro.fibers.seam_cost import trim_response

pairs = {"a": (4.0, 1.0), "b": (1.0, 2.0), "c": (7.0, 7.0)}
print(trim_response(pairs, {"b", "c"}))
```

Trimming all jobs changes the mean by −2/3. The selected schedule
changes it by +1/3 because job a keeps its original loss. The mean
absolute gap from trimming everything is (3 + 0 + 0) / 3 = 1.
Taking absolute differences per job also catches changes that cancel
in the mean. Keep the [three-job replay](preregistration/2026-12-27_trim_fit.md)
private for owner review. A surface comparison still needs a common
anatomical frame and independent reference geometry.

### Check which coverage gains survive a skipped trim

Even within one job, equal lengths can cover different parts of the
trace. In this synthetic example, trimming job a adds four units.
Trimming job b covers six new units and loses six elsewhere.

```python
from repro.fibers.seam_cost import trim_coverage, trim_response

selected = {"a"}
assert trim_response({"a": (10, 14), "b": (10, 10)}, selected) == (2, 2, 0)
result = trim_coverage({"a": (4, 0), "b": (6, 6)}, selected)
assert result.kept_gain == 4 and result.full_gain == 10
assert result.avoided_loss == 6 and result.disagreement == 12
```

The two schedules have the same net effect in each job. Skipping b
keeps 40% of the gains and avoids all the losses. The schedules disagree
on 12 of the 16 units that changed under full trimming.

For the [timed schedule comparison](preregistration/2026-12-30_trim_coverage_retention.md),
measure gains and losses against no trim at the same locations. Keep
jobs independent and the grid and reference edges fixed across arms.
Pool lengths before computing shares. Leave a share undefined when
its denominator is zero. Repeated placements reuse the same traces.
Keep the paired results private for owner review.

### Check retained fitter points against one hand trace

The fitter thins a fiber path before using it. Check the retained
points themselves against the annotated edges. Counting points near
any trace can hide a change in which trace provides the support.

```python
import numpy as np
from scripts.afv_generator_join_identity import strip_trace_support

points = np.array([[0, 0, 0], [10, 0, 0]])
edges = np.array([[[0, 0, 0], [1, 0, 0]],
                  [[9, 0, 0], [10, 0, 0]],
                  [[-1, 2, 0], [11, 2, 0]]])
ids = np.array([4, 5, 6])
assert strip_trace_support(points, edges, ids, radius=1) == (2, set())
assert strip_trace_support(points, edges, ids, radius=2) == (2, {6})
```

Supply one trace ID per edge and use the same voxel frame for both
arrays. At one voxel both points have a nearby edge, but no single
trace supports both. At two voxels trace 6 supports both even though
it is never nearest. The check includes ties and projects onto finite
edges. Several edges of the same trace can support different points.

Report strips with any missed point separately from those that need
multiple traces to cover all points. Keep the [three-box replay](preregistration/2026-12-27_strip_support.md)
private for owner review. Sparse samples cannot establish continuity
between points or which sheet a strip belongs to.

### Separate fitter losses by hand-trace support

Counting supported strips gives each one vote. The unattached radius
loss centers the radii within each strip and averages residuals across
all sampled points. To see which strips contribute to a change, keep
the original denominator when grouping them by support.

```python
import numpy as np
from repro.fibers.strip_loss import strip_loss_terms

short = (np.array([0, 4]), np.array([1, 3]))
flat = (np.full(6, 90), np.ones(6))
terms = strip_loss_terms([short, flat], margin=0.5)
assert sum(t.loss for t in terms) == 0.375
assert sum(t.derivative for t in terms) == 0.25
```

The two short-strip residuals are 1.5 each after the margin. The six
flat-strip points contribute zero but still count in the denominator.
Averaging the two strip means would give 0.75. Supply each strip's
normalized radii and their rates under the same perturbation.
Subtract the mean rate of all points on the strip, including points
inside the margin, before summing the active derivatives.

Score the entire draw for each job and arm separately. Sum terms for
each support class before comparing the schedules. A change can come
from class membership, point counts or residuals. Keep the
[paired comparison](preregistration/2026-12-29_strip_loss_support.md)
private for owner review. This diagnostic cannot establish fitted
surface accuracy.

### Compare a fitted plane orientation with hand-traced directions

Two sets of strips can match in count and length yet imply different
plane orientations. For example, suppose the hand traces follow the
first two coordinate axes. Rotate one of two unit strips onto the
third axis.

```python
import numpy as np
from repro.fibers.trace_plane import fit_plane, tangent_error

x, y, z = np.eye(3)
original, _ = fit_plane([x, y])
rotated, _ = fit_plane([x, z])
assert tangent_error(original, [x, y]) == 0
assert np.isclose(tangent_error(rotated, [x, y]), np.sqrt(0.5))
```

Use consecutive displacements within each retained strip. Concatenating
the points first would invent edges between strips. Estimate a common
normal from the predicted directions alone, weighting by length so
subdividing a straight chord leaves its influence unchanged. Parallel
directions alone cannot identify a plane. Withhold the score when the
normal is unresolved.

Hold the hand-traced edges fixed across arms. Score their unit directions
against each estimated normal using the length-weighted root mean square
of the dot products. Zero means every scored edge runs parallel to the
plane. A parallel plane on another sheet would score equally well.
Keep the [three-job comparison](preregistration/2026-12-29_trace_plane.md)
private for owner review. Curvature and multiple sheets can make a
single orientation misleading.

### Check local plane estimates near the seam

One plane can average over several bends in a box. To estimate an
orientation near a reference edge, center a ball at the edge midpoint
and use only the lengths of predicted chords inside it. Testing the
endpoints alone can discard the only second direction in the fit.

```python
from repro.fibers.trace_plane import clip_chords, fit_plane

segments = [[[-5, 0, 0], [5, 0, 0]], [[0, 0, 0], [0, 1, 0]]]
local = clip_chords(segments, [0, 0, 0], radius=2)
assert local.tolist() == [[4, 0, 0], [0, 1, 0]]
normal, gap = fit_plane(local)
assert abs(normal[2]) == 1
assert fit_plane(local[1:]) == (None, 0)
```

Both ends of the first chord lie outside the ball. Four units of it
run inside. Together with the short chord they determine a plane.
Treat each chord as straight between retained points. This assumption
can span a gap in the underlying fiber.

Report how much hand-traced length has a usable local estimate in
both arms. Where either estimate is missing, use each arm's own box
normal for that edge. Compare the local and box scores separately on
the common subset as well. Dropping unresolved edges independently
would let a change in coverage look like a change in accuracy.
Keep the [paired seam study](preregistration/2026-12-29_local_trace_planes.md)
private for owner review. Nearby chords can still belong to different sheets.

### Check plane position against the hand trace

A plane can be parallel to a hand trace and still miss it. Keep the
normal estimated from predicted directions. Pass the plane through
the centroid of the predicted chord pieces inside the ball, weighting
each midpoint by the length inside. Forcing the plane through the
query point would erase the offset we need to measure.

```python
from repro.fibers.trace_plane import trace_plane_distance

segments = [[[-1, 0, 3], [1, 0, 3]], [[0, -1, 3], [0, 1, 3]]]
edge = [[-1, 0, 0], [1, 0, 0]]
assert trace_plane_distance(segments, edge, radius=5) == 3
```

The direction error is zero here, but every point on the edge is
three voxels from the plane. For a tilted edge the mean squared
distance equals the squared midpoint offset plus one twelfth of
the squared change in signed distance between endpoints. Average
these squared distances by edge length before taking the square root.

Use the same fallback in both arms when either local fit is unresolved.
Keep the [paired distance comparison](preregistration/2026-12-29_trace_plane_position.md)
private for owner review. Even a close plane can mix several sheets.

### Fit planes before assigning hand traces

Centering the search on each hand edge uses its location to choose
which fibers supply the plane. A query can follow the reference to a
second layer and score both layers perfectly. To check what can be
predicted without those locations, fit once per fixed grid site.

```python
import numpy as np
from repro.fibers.trace_plane import local_plane, trace_plane_distance

lower = np.array([[[-1, 0, 0], [1, 0, 0]], [[0, -1, 0], [0, 1, 0]]])
upper = lower + [0, 0, 6]
segments = np.vstack((lower, upper))
plane = local_plane(segments, [0, 0, 1], radius=2)
assert plane.distance(lower[0]) == 0
assert plane.distance(upper[0]) == 6
assert trace_plane_distance(segments, upper[0], radius=2) == 0
```

Record unresolved sites even in cells without hand traces. Assign each
edge by its midpoint and score the entire edge against that cell's
plane. A score can change because a different set of sites requires
fallback. Compare the two methods on edges with all four local
estimates as well. Keep the [fixed grid comparison](preregistration/2026-12-29_fixed_plane_grid.md)
private for owner review.

### Split hand edges at plane grid boundaries

Assigning an entire reference edge by its midpoint makes the result
depend on where someone saved vertices. Consider two horizontal planes
at heights 0 and 2, one per cell. An edge runs from x = 0 to x = 3
at height 0. Its midpoint picks the first plane and gives zero error.
Bisecting the same straight edge assigns the last 1.5 units to the
second plane, giving an integrated squared error of 6.

```python
import numpy as np
from repro.fibers.trace_plane import grid_pieces

edge = [[0, 1, 0], [3, 1, 0]]
heights = [0, 2]
total = 0
for (x, y, z), (a, b) in grid_pieces(edge, side=2):
    total += np.linalg.norm(b - a) * heights[x] ** 2
assert total == 4
```

Only the last unit of length lies in the second cell. For a general
plane, multiply each piece's length by its squared `LocalPlane.distance`.
Sum across pieces, divide by total length and take the square root.
Keep the original edge selection fixed before splitting. Apply paired
fallback on each piece where either local plane is unresolved. Report
how much length changes fallback status and retain the midpoint score
as a control. Keep the [comparison](preregistration/2026-12-29_plane_crossings.md)
private for owner review.

### Move the plane grid without moving the trace

Changing grid spacing changes the number and location of plane fits.
To isolate sensitivity to placement at one spacing, move the grid
origin by half a cell along each combination of axes. Fit each new
site before assigning hand edges. Keep the same edges, search radius
and paired fallback rule.

```python
from repro.fibers.trace_plane import grid_pieces

edge = [[0, 1, 0], [3, 1, 0]]
base = list(grid_pieces(edge, side=2))
moved = list(grid_pieces(edge, side=2, origin=[1, 0, 0]))
assert base[0][1][1, 0] == 2
assert moved[0][1][1, 0] == 1
assert moved[0][0] == (-1, 0, 0)
```

Cell indices are relative to the new origin. Endpoints stay in the
original frame so they can be scored against planes in that frame.
Include partial cells using their full cell centers. Compare the same
subset of edges with local fits everywhere as well as the full set
with fallback. A change in sign would limit any conclusion about trim
benefit. Keep the [comparison](preregistration/2026-12-30_grid_origin.md)
private for owner review.

### Check projection jumps between fitted planes

A small change in perpendicular distance can hide a large change in
where a plane places the trace. At a grid crossing, project the same
point onto the planes used immediately before and after it. Two planes
three voxels from the trace can put those projections six voxels apart.

```python
import numpy as np
from repro.fibers.trace_plane import grid_pieces, local_plane, projection_gap

xy = np.array([[[-2, 0, 0], [2, 0, 0]], [[0, -2, 0], [0, 2, 0]]])
left = local_plane(xy - [0, 0, 3], [-1, 0, -1], radius=5)
right = local_plane(xy + [0, 0, 3], [1, 0, 1], radius=5)
(_, a), (_, b) = grid_pieces([[-1, 0, 0], [1, 0, 0]], side=2)
assert left.distance(a) == right.distance(b) == 3
assert projection_gap(left, right, a[1]) == 6
```

Compare consecutive pieces within each original edge. Count one
transition at a corner. Separate crossings between two local fits
from those that switch to or from a whole-box plane. Using the same
fallback plane on both sides gives zero by construction. Count those
zeros explicitly. A jump describes disagreement between local estimates
and cannot establish a break in the sheet. Keep the
[comparison](preregistration/2026-12-30_projection_gap.md) private
for owner review.

### Compare projected positions along the same edge

Two fits can have the same RMS distance to a hand edge and agree at
its midpoint while placing the rest of the edge in different places.
For example, the projections onto the planes x = 0 and y = 0 coincide
at the origin and separate toward both ends.

```python
import numpy as np
from repro.fibers.trace_plane import LocalPlane, projection_gap, projection_rms

x, y = [LocalPlane(np.zeros(3), n, 0.0) for n in np.eye(3)[:2]]
edge = np.array([[-3, -3, 0], [3, 3, 0]])
assert x.distance(edge) == y.distance(edge)
assert projection_gap(x, y, edge.mean(axis=0)) == 0
assert np.isclose(projection_rms(x, y, edge), np.sqrt(6))
```

Split wherever either grid changes cells. For two side-32 grids
offset by 16 voxels on any combination of axes, a side-16 grid
includes every cut. Keep both planes fixed within each piece.
Average squared separations by piece length before taking the square
root. Measure the effect of trimming at a fixed origin separately
from moving the grid with the trim held fixed. Displacement has no
direction of improvement. Keep the [paired comparison](preregistration/2026-12-30_plane_motion.md)
private for owner review.

### Measure hand-traced length near fitted planes

Two planes can have identical RMS distance and cover the same length
while exchanging every covered segment. At a four-voxel tolerance the
planes below cover opposite halves of the edge.

```python
import numpy as np
from repro.fibers.trace_plane import LocalPlane

edge = [[0, 0, 0], [16, 0, 0]]
a, b = [LocalPlane(np.zeros(3), np.array([1., 0, 0]), x) for x in (4, 12)]
assert a.distance(edge) == b.distance(edge)
assert a.near_interval(edge, tolerance=4) == (0, 0.5)
assert b.near_interval(edge, tolerance=4) == (0.5, 1)
```

Split at all grid boundaries first. On each piece the signed distance
varies linearly. Intersect the two parameter intervals, then multiply
their overlap by piece length to get the length covered in both arms.
Here the overlap has zero length, so eight voxels were gained and
eight lost. Compare the same locations across origins to check whether
gains persist. Keep the [paired results](preregistration/2026-12-30_plane_coverage.md)
private for owner review. An infinite plane can pass near unrelated fibers.

### Check direction on the same length near the plane

At four voxels, a perpendicular crossing eight voxels long can score
as much covered length as a trace running along the plane. The
distance-only interval includes both endpoints of either edge.

```python
import numpy as np
from repro.fibers.trace_plane import LocalPlane

plane = LocalPlane(np.zeros(3), np.array([0., 0., 1.]), 0.)
across = [[0, 0, -4], [0, 0, 4]]
along = [[-4, 0, 0], [4, 0, 0]]
for edge in (across, along):
    assert plane.near_interval(edge, tolerance=4) == (0, 1)
assert plane.near_interval(across, tolerance=4, max_sine=0.25) is None
assert plane.near_interval(along, tolerance=4, max_sine=0.25) == (0, 1)
```

Split at the same grid faces as before. On each straight piece,
`max_sine=0.25` permits up to one voxel of travel normal to the plane
per four voxels along the trace. The bound includes equality and
ignores direction sign. Omitting it preserves the distance control.
Count changes in direction where both fits are near separately from
gains and losses of proximity. Keep the [comparison](preregistration/2026-12-30_plane_angle_coverage.md)
private for owner review. A nearby parallel trace can still belong
to a different sheet.

### Check whether coverage gains recur at the same locations

Two grid placements can each gain half an edge. They may gain the
same half twice or different halves once each. Both cases give the
same total when summing gains over placements.

```python
from fractions import Fraction
from repro.fibers.trace_persistence import coverage_persistence

half = Fraction(1, 2)
left, right = (0, half), (half, 1)
same = [(None, left), (None, left)]
split = [(None, left), (None, right)]
assert coverage_persistence(same) == {(2, 0): half, (0, 0): half}
assert coverage_persistence(split) == {(1, 0): 1}
```

Split at every grid face from all placements. Pass the before and
after intervals for each placement on the same oriented piece. The
key counts placements gaining and losing coverage, in that order.
For example, (1, 1) marks a reversal even though the net count is
zero. Multiply each fraction by the piece length and sum across the
trace. This counts each location once, including unchanged length.

The [comparison](preregistration/2026-12-30_trace_coverage_persistence.md)
checks distance and direction together and retains the distance-only
control. Repeated placements share traces. Keep the measurements
private for owner review.

### Check when a trace reaches a coverage majority

A single gain can bring a location from four covered placements to
five, or from zero to one. The persistence table gives the same
result for both. Only the first crosses a majority of eight grids.

```python
from repro.fibers.trace_persistence import coverage_persistence, coverage_transitions

full = (0, 1)
gain = [(None, full)]
miss = (None, None)
tied = [(full, full)] * 4 + [miss] * 3 + gain
low = [miss] * 7 + gain
assert coverage_persistence(tied) == coverage_persistence(low)
assert coverage_transitions(tied) == {(4, 5): 1}
assert coverage_transitions(low) == {(0, 1): 1}
```

Use the same straight pieces as in the persistence check. Multiply
each fraction by piece length. For threshold k, count gains where
before < k ≤ after and losses where after < k ≤ before. Report both
before subtracting. A change from four to five counts once at k = 5.
Keep the [schedule comparison](preregistration/2026-12-31_trace_majority.md)
private for owner review. Agreement across shifted grids measures
local plane support on the same traces. Surface quality remains open.

### Bound the effect of missing local planes

When either local fit fails, the [majority comparison](preregistration/2026-12-31_trace_majority.md)
uses both whole-box planes at that placement. If two placements
lack fits, the same box plane can supply two of five required votes.
Here three resolved pairs cover both arms, three cover neither and
two are missing. The box plane covers only the trimmed arm.

```python
from repro.fibers.trace_support_bounds import support_scenarios

full = (0, 1)
pairs = [(full, full)] * 3 + [(None, None)] * 3 + [None] * 2
votes = support_scenarios(pairs, (None, full))
assert votes["repeated"] == {(3, 5): 1}
assert votes["single"] == {(3, 4): 1}
assert votes["local"] == {(3, 3): 1}
```

Keep the original threshold on each common piece. Use the lower
and upper tables to bound net change by giving all missing votes
to one arm at a time. Pass `unchanged=True` for identical inputs
so missing fits cannot create a difference. Keep the
[comparison](preregistration/2026-12-31_trace_support_bounds.md)
private for owner review. Independent surface validation remains open.

### Measure hand-traced length near retained points

A strip count asks whether one trace supports the sampled points.
For the converse question, measure which parts of each annotated edge
lie within the chosen radius of any retained point. Keep the same edges
and cube frame in both arms. Pool all boxes in an arm before measuring
so overlapping neighborhoods count only once per edge.

```python
import numpy as np
from repro.fibers.trace_coverage import trace_coverage

edges = np.array([[[0, 0, 0], [10, 0, 0]]])
before = np.array([[2, 0, 0]])
after = np.array([[5, 0, 0]])
print(trace_coverage(edges, before, after, radius=2))
```

Both samples lie on the trace. Each covers four voxels of length.
The intervals [0, 4] and [3, 7] share one voxel, with three lost and
three gained. The calculation clips each ball to the finite edge and
tracks overlaps in both arms. It leaves gaps between samples uncovered
and counts distinct annotated edges separately even where they coincide.

Keep the [paired measurements](preregistration/2026-12-29_retained_trace_length.md)
private for owner review. Nearby length alone cannot establish trace
identity, continuous support between points or fitted surface accuracy.

### Check the chords between retained fitter points

A hand trace can pass through both retained points while missing
the middle of the straight line between them. Here the trace turns
at a right angle. The chord midpoint lies four voxels from both edges.

```python
import numpy as np
from scripts.afv_generator_join_identity import strip_chord_support, strip_trace_support

points = np.array([[0, 0, 0], [8, 8, 0]])
edges = np.array([[[0, 0, 0], [8, 0, 0]], [[8, 0, 0], [8, 8, 0]]])
ids = np.array([7, 7])
assert strip_trace_support(points, edges, ids, radius=3) == (2, {7})
assert strip_chord_support(points, edges, ids, radius=3) == (set(), set())
assert strip_chord_support(points, edges, ids, radius=4) == ({7}, set())
```

The first set contains IDs supporting every chord. The second holds
undecided IDs. If both ends lie within the radius of the same finite
edge, convexity guarantees that the segment between them does too.
Otherwise bisect and repeat, up to 12 levels. A single miss rules
out that ID even if another interval remains undecided. Two edges
can meet between the tested locations, so reaching the limit alone
cannot establish a gap.

Keep the [three-box check](preregistration/2026-12-29_strip_chords.md)
private for owner review. The straight line is an interpolation chosen
for this diagnostic. The test cannot establish which sheet a strip
belongs to or whether a fitted surface improves.

### Hold strip endpoints and point count fixed

Turning off thinning can add points and restore a missing tail.
To isolate placement, use the same source interval and the same
number of retained points. On a synthetic L with vertices at
(0, 0), (1, 0), (8, 0) and (8, 8), retaining indices 0, 1 and 3
puts every point on the trace. The last chord's midpoint lies
3.5 voxels from the nearer leg, outside a two-voxel tolerance.
Keeping index 2 instead of 1 follows both legs exactly.

The [diagnostic](../scripts/afv_generator_join_identity.py) selects
the vertex farthest from its current chord at each step, using only
source geometry. Compare it with both original thinning and evenly
spaced source indices rounded down. The [regression tests](../tests/test_afv_generator_join_identity.py)
include a straight line where rounding the projection broke a tie.
Keep the [paired results](preregistration/2026-12-29_strip_bend_budget.md)
private for owner review. The alternatives can place points closer
than the fitter's spacing rule allows. Their effect on convergence,
cost and independently measured surface error remains open.

### Check which point placements meet the fitter spacing

A bend can restore continuous support and still violate the spacing
rule. Take the [synthetic strip](../tests/test_afv_generator_join_identity.py)
through (0, 0), (30, 0), (30, 30) and (30, 70). With spacing 40
then 16, the only three-point placement with the same ends goes
through (30, 30). The diagonal misses the L-shaped trace by 15 voxels
at its midpoint. The corner that fixes the gap is only 30 voxels
from the start.

For a small unlinked strip, [check each forward step](../scripts/afv_generator_join_identity.py)
in the original float32 coordinates. The first pass applies its
minimum even at the end. Only the second pass forces the last point.
Count paths from first to last with exactly the original number of
vertices. This allows skipping eligible points, so it bounds the
options available under the spacing rules without requiring greedy
selection. For a support ceiling, restrict steps to chords covered
by one hand trace at a time. Keep unresolved chords separate.

The [registered comparison](preregistration/2026-12-29_strip_spacing.md)
also checks what survives when invalid placements revert to the original.
Keep results private for owner review. An annotation-assisted ceiling
cannot predict how a sampler will perform on unseen fibers or how
closely a fitted surface will follow the sheet.

### Check which end starts fiber thinning

The first point survives greedy thinning. The second pass keeps
the last point it receives, which can differ from the source end.
Reversing a dense path can therefore change which points reach the
fitter even when the two directions describe the same geometry.

For a [synthetic L](../tests/test_afv_generator_join_identity.py)
through (0, 0), (40, 0) and (40, 30), spacing 40 then 16 keeps
the first two vertices when starting at (0, 0). Starting at (40, 30)
skips the corner and keeps the two ends. All selected points lie on
the L in both cases. The diagonal's midpoint is 15 voxels from the
nearer leg, outside a four-voxel tolerance.

Use [strip_traversal_indices](../scripts/afv_generator_join_identity.py)
on the entire unlinked line inside the window. Both results use
increasing source indices so the same vertex can be identified
even when coordinates repeat. An empty result marks a dropped strip.
Compare with reversing only the retained samples, which must leave
point and straight-segment support unchanged.

Keep the [paired comparison](preregistration/2026-12-29_strip_traversal.md)
private for owner review. Preserve the source order in the trim
comparison. Selecting an end using the annotations would bias the
result. The test cannot establish fitted surface quality.

### Bound the trim response across fiber directions

When the starting end can vary between jobs, reversing every path
at once can hide the largest effect. Keep each job's untrimmed and
trimmed observations together. Use the same selection in both
directions. In this synthetic example both uniform directions give
zero mean change when trimming all jobs.

```python
from repro.fibers.seam_cost import trim_response_bounds

forward = {"a": (1.0, 3.0), "b": (4.0, 2.0)}
reverse = {"a": (14.0, 11.0), "b": (10.0, 13.0)}
lo, hi = trim_response_bounds(forward, reverse, {"a"})
```

Starting a forward and b in reverse gives a mean change of +2.5.
Swapping both gives −2.5. Trimming only a leaves an absolute gap
from trimming both of either 1 or 1.5 averaged across the two jobs.
Each bound sums the relevant per-job extremes and divides by the
whole batch size. Different bounds can require different assignments.
To check whether two schedules give opposite signs together, evaluate
both on each assignment as in the
[private comparison](preregistration/2026-12-29_fit_direction.md).
Independent reference geometry is still needed to assess surface quality.

## Bound ink errors from one-cell moves

A false positive beside missed ink might reflect imprecise placement.
Counting every such call can give two calls credit for the same miss.
Keep exact hits fixed. Within one region, match each known false
positive to at most one missed known ink cell sharing an edge. Each
miss can receive only one call. Use the largest possible matching
because taking the first available neighbor can block another call.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_edge_matches

calls = np.array([[True, False, True]])
ink = np.array([[False, True, False]])
known = np.ones_like(ink)
result = ink_edge_matches(calls, ink=ink, known=known)
assert result.adjacent == 2
assert result.matched == 1
```

For each input, add the matched count to exact hits and subtract it
from both false positives and misses. Report exact counts alongside
these optimistic bounds. Keep each input's held-out cutoffs fixed.
Use the same known cells for all maps. The moves can point in different
directions, so they cannot identify a common offset. Keep the
[paired results](preregistration/2026-12-29_adjacent_ink_misses.md)
private for owner review.

## Check the size of connected ink detections

To check whether small detections explain excess false positives,
group calls sharing an edge within one region. Measure area before
applying the label mask. An unlabeled positive can connect two known
positives. Masking it first can turn one detection into two singletons.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_component_maps

calls = np.array([[True, True, True]])
known = np.array([[True, False, True]])
area, boundary = ink_component_maps(calls)
assert (known & (area >= 2)).sum() == 2
assert boundary.all()
masked_area, _ = ink_component_maps(calls & known)
assert (masked_area >= 2).sum() == 0
```

Keep the original cutoffs. For each minimum area, count known ink
hits lost alongside false positives removed. A component can contain
both. Repeat with boundary components retained because a region can
cut through a larger detection. A retrospective bound cannot choose
a filter for new data. Keep the
[comparison](preregistration/2026-12-30_ink_components.md)
private for owner review.

## Bound what rejecting whole ink detections can fix

A minimum area treats equally large detections alike. Even with the
same total counts at that size, a reviewer could face very different
choices. Suppose two detections each cover two known cells. In one
case all the false calls are together. In the other they are mixed
with ink hits.

```python
from repro.sota_data.ink_agreement import ink_removal_frontier

# One (known ink hits, known false positives) pair per detection.
assert ink_removal_frontier([(2, 0), (0, 2)]) == [(0, 2)]
assert ink_removal_frontier([(1, 1), (1, 1)]) == [(0, 0), (1, 1), (2, 2)]
```

Group calls within each region before masking unknown labels. Keep
one pair per component, including repeated pairs. Each output gives
hits lost and false positives removed. To keep at least 95% of the
original hits, take the last pair with `20 * lost <= original_hits`.
If even perfect label knowledge cannot meet the target, dropping
whole detections alone cannot suffice. Splitting at unlabeled cells
gives a more permissive bound. Neither calculation estimates reviewer
performance. Keep the [comparison](preregistration/2026-12-30_ink_pruning.md)
private for owner review.

## Test ink ranking at small offsets

After a depth rebuild, check whether the change in ROC AUC depends on
the alignment of labels and prediction maps. Moving the sampling window
can also change which labels fall inside the image. Use the same label
centers at every offset. Require valid input coverage throughout each
center's search window, even where a neighbor has no class label.

In this synthetic example, sampling both maps one column to the right
relative to the fixed label positions reverses the apparent gain.

```python
import numpy as np
from repro.sota_data.ink_agreement import ink_rank_offsets

before = np.array([[0, 0, 1, 0]] * 3, dtype=np.uint8)
after = 1 - before
ink = np.array([[False, True, False, False]] * 3)
known = np.ones_like(ink)
changes = ink_rank_offsets(before, after, ink=ink, known=known,
                           support=known, radius=1)
assert changes[0, 0].net == 1
assert changes[0, 1].net == -1
```

At offset (dy, dx), sample both maps at (row + dy, column + dx).
No points wrap around. A missing class gives a net change of
`None`. Report the original score and the restricted zero-offset
score separately. Use the same offset for both checkpoints and all
regions. Do not choose a correction by maximizing the score.

Keep the [paired offset results](preregistration/2026-12-27_ink_registration.md)
private for owner review. Determining a physical displacement requires
independent geometry.
