# CT-volume inference

The autoresearch loop's checkpoints consume CT volumes. Fragment-detector
Lightning checkpoints use the separate [detector workflow](DETECTOR_WORKFLOW.md).
This guide covers `scripts/inference/predict.py`,
`scripts/inference/ensemble_predict.py`, and `scripts/production_predict.py`.

## Choose an inference recipe

The batched production command exports ink probabilities using `sigmoid(ink)`.
It uses positive Hann blending, without test-time augmentation:

```bash
uv run python -m scripts.production_predict \
  --checkpoint best_model.pt --uri /path/to/ct.zarr \
  --x 0 --y 0 --z 0 --width 1024 --height 1024 \
  --batch-size 16 --out-dir predictions/production
```

The regional commands export ink, fiber context when the model has a fiber head (every
member, for an ensemble), and a three-panel CT overlay.
Their probability recipe is `sigmoid(ink)` for ink, as in production and in
training's validation, and `sigmoid(mean(fiber, z))` for fiber. They average probabilities across
four spatial views (unchanged, x mirror, y mirror, both), undoing each output
mirror first. Use `--disable_tta` for one forward per model and tile.
When `--z` is omitted, `predict.py` centres the checkpoint's window in the
`depth_band` it was trained on, if the volume is one of the checkpoint's own
labeled volumes (its recorded `uri`/`uris` or `val_uri`). A band is in those
volumes' slice numbers. Local identity follows the selected Zarr array,
including linked OME level-0 arrays. The training fragments' zarrs start at
surface-volume layer 16, so `[1, 27)` is layers 17–42 there and other layers anywhere else
(finding 87). On other volumes, and without a recorded band, it centres the
window in the volume's depth (surface volumes put the segment surface at their
middle layer). Pass `--z` to choose.
The single-model command checks the region against the selected CT dimensions
before constructing the model. Automatic depth selection and inference reuse
one CT reader. If a linked array changes during planning, the command stops
before constructing the model.

```bash
uv run python -m scripts.inference.predict \
  --checkpoint best_model.pt --uri /path/to/ct.zarr \
  --x 0 --y 0 --z 0 --width 1024 --height 1024 \
  --skip_active_learning --output_img predictions/region.png

uv run python -m scripts.inference.ensemble_predict \
  --uri /path/to/ct.zarr --x 0 --y 0 --z 0 \
  --width 1024 --height 1024 \
  --checkpoints best_model.pt /path/to/second_model.pt \
  --output_img predictions/ensemble.png
```

The ensemble averages each member's probabilities, after that member's optional
mirror averaging. Every requested checkpoint must exist and load
all its weights. An empty list, a missing member, incompatible weights, and an
unknown architecture fail explicitly.

Production and regional outputs share the ink formula; they differ in mirror
averaging and the blending window, so they need not agree exactly.

Until 2026-10-13 the regional and ensemble commands multiplied ink by
`sigmoid(qc / 0.1)`. The QC head is not a quality score: training fits it to the
patch's mean fiber target. On the production checkpoint its logit stays below
zero, so the gate scaled ink by at most 0.09 (median 1.6e-5 over plausible
inputs) and the exported uint8 maps were blank. Regional outputs from before that
date are not comparable with later ones.

A model without a fiber head returns its ink logits as fiber: `resenc_unet`
without `multi_task_heads`, `lejepa_unet` and `neural_tracing_vit`. The regional
commands therefore export fiber only when the model declares a fiber head
(`model_wrappers.task_heads`), and an ensemble only when every member does. The
metadata records the heads (`task_heads`; `ensemble_task_heads` per member).
Until 2026-10-16 a model without the head exported its ink map as fiber. A fiber
head is a trained output, not an independently validated fiber measurement.
Ensembling does not establish accuracy or hallucination absence.

## Regional output planning

Regional commands accept local Zarr paths and local `file://` URIs. They check
the complete artifact family, custom `--output_img` and `--metadata_out` paths
against each other, the CT group, its selected level-0 array and every checkpoint.
The check runs before CT inference and again before old metadata is invalidated.
An image cannot replace an ink preview, and metadata cannot replace an array or
checkpoint. Exact canonical image/metadata paths remain supported. Checkpoint
settings must serialize as finite JSON before inference begins.

An extensionless `--output_img` is resolved to Matplotlib's current default
format during planning (for example, `view` becomes `view.png`). Trailing dots
follow the same rule. That actual destination is checked against protected
inputs and sibling artifacts. Unsupported preview formats fail during planning
before model setup. The writer uses the planned format explicitly so a later
default change cannot redirect publication.

Existing artifact files must be regular files without symbolic or hard links.
Existing Zarr/uncertainty trees have the same requirements, with a 100,000-entry
inspection limit per tree. Use a fresh output directory or stem when a retained
artifact fails these checks. As with production planning, these checks are
snapshots, not filesystem locks or a transaction across outputs. Keep sources
stable and serialize writers. Regional tile coordinates use a sized lazy
sequence, including interleaved shards, without allocating the full tile grid.
Regional arrays still scale with the requested region. Both regional commands
separately enforce `--max_accumulator_bytes` (default 536870912, or 512 MiB)
before model construction or CT reads. Preflight budgets three persistent
float32 planes (ink, fiber and blend weight) at `width * height * 12` bytes.
Runs that export ink alone allocate two of those planes. This policy applies
when uncertainty export is skipped and to every shard. Each allocated plane
covers the full region. Checkpoints deserialize onto CPU before model
construction, avoiding an initial GPU copy of the saved state. Successful
metadata records the three-plane budget in `resource_plan`.

For example, a 4096-by-4096 region requires 201326592 bytes (192 MiB) for those
three planes. An 8192-by-8192 region requires 805306368 bytes (768 MiB), so the
default refuses it. Prefer a smaller region; an intentional override uses, for
example, `--max_accumulator_bytes 805306368` after checking available capacity.

Both regional commands also check `--max_decoded_chunk_bytes` (default 64 MiB)
against the full padded CT storage chunk before reading voxels or allocating
blend planes. A smaller prediction region can still require the full decode.
Use a source with smaller storage chunks or explicitly raise the limit after
checking capacity. Successful metadata records the ZYX chunk shape, on-disk
dtype, byte count and limit in `resource_plan.decoded_ct_chunk`.

Both regional commands also check `--max_tile_input_bytes` (default 512 MiB)
before model construction. This budgets a single normalized float32 tile.
For a ridge tile it counts both channels and the depth context retained by
the loader before cropping, clipped to the available source depth.
The ensemble checks the shared tile geometry as it reads each member's
configuration. Successful metadata includes the tile shape and byte limit
in `resource_plan.tile_input`. The budget covers this buffer. CT decoding,
ridge temporaries and device transfers can require additional memory.

The ensemble opens the selected CT metadata once, using the first
checkpoint's geometry to plan the outputs. It checks the decoded chunk
budget and first member's bounds before probing CUDA or constructing a
model. Each later member must fit the same source before construction.
The ensemble applies its agreed ridge settings to the opened reader
before the first voxel read.

Checkpoint capture and deserialization, resident ensemble models, activations,
normalization temporaries, tile inputs, host copies, exports and CT decoding
can add to the process peak. Ensemble members reside together during tiled
prediction. Both commands release their models before blend normalization and
the raw blend buffers before rendering the preview. Both clear the rendered
figure's image arrays before staging
numeric exports. Ensemble and default single-model prediction release the
original CT slice earlier, once both CT panels are drawn and before layout.
When requested, coherence scores that slice and releases it before updating
metadata. Shards keep the blend weights
as a host array for downstream weighted merging. Representative 4090
measurements and streaming accumulators remain open work. Production planning
has its own contract below. This option applies only to the two regional
commands.

After copying its normalized probabilities to the host, single-model
prediction holds the original ink tensor only for requested uncertainty
scoring. It releases that tensor as soon as scoring ends, then releases
the uncertainty mask tensor after copying it to the host and before staging
its Zarr store. With CPU inference, the NumPy arrays share the tensor storage.

## Regional memory observations

Add `--profile_memory` to either regional command to record observed memory in
its existing metadata sidecar:

```bash
uv run --no-sync python -m scripts.inference.predict \
  --checkpoint best_model.pt --uri /path/to/ct.zarr \
  --x 0 --y 0 --z 0 --width 1024 --height 1024 \
  --profile_memory --output_img predictions/profile_single.png

uv run --no-sync python -m scripts.inference.ensemble_predict \
  --uri /path/to/ct.zarr --x 0 --y 0 --z 0 --width 1024 --height 1024 \
  --checkpoints best_model.pt /path/to/second_model.pt \
  --profile_memory --output_img predictions/profile_ensemble.png
```

The flag defaults off. It does not alter probabilities, tile geometry, model
residency or the accumulator acceptance policy. Without it, no memory profiler
is initialized and no `memory_profile` field is added. Use the same input,
recipe, optional exports and model settings that you intend to measure, with
sources held stable and other GPU jobs stopped.

The `memory_profile` object records the selected logical device, Torch build,
GPU name/capacity when using CUDA, units and chronological observations:

| phase | observation point |
| --- | --- |
| `before_models` | After the first checkpoint/configuration preflight, before model construction. |
| `models_loaded` | The model is loaded; all members are resident for an ensemble. |
| `inference_complete` | Models have been released. Tiling, blend normalization and host copies of probabilities and any shard weights have completed. |
| `metadata_ready` | Exports are staged and scalar statistics are ready, before the initial JSON write and installation. Optional coherence records a later observation. |

Each observation contains current process RSS from psutil and the OS-reported
process-lifetime high-water RSS from `getrusage`. Linux KiB and macOS bytes are
converted to bytes explicitly; an unsupported platform records a null lifetime
peak. The lifetime peak includes imports and checkpoint reads before the
profiler started. The two APIs can differ in OS accounting; both raw values and
their sources are retained. These are cumulative process measurements, not
independent per-phase peaks, and they exclude child-process RSS.

On CUDA, the profiler synchronizes and resets the selected device's PyTorch
peak counters before model construction. It then synchronizes at observations
and records current/peak allocated and reserved bytes. Peaks include allocations
already live at reset. They cover that PyTorch allocator, excluding other
allocators, CUDA-context overhead and other processes. The recorded GPU capacity
is a device property, not measured free memory or a whole-device peak. On CPU,
the profiler records null CUDA observations and performs no CUDA calls.

Profiling adds synchronization and collection overhead, so it is unsuitable for
throughput comparisons with unprofiled runs. It resets this process's PyTorch
peak counters for the selected device; use a dedicated process/device session.
Successful optional coherence
evaluation rewrites metadata with a later `metadata_ready` observation. The
profile ends at the latest recorded observation, not at process exit. Failed or
interrupted runs may have no completed profile. If metadata collection fails
during preparation, the prior published artifacts and sidecar survive.

The CPU smoke checks validate the recording path and unchanged outputs, including
a two-model ensemble. No real 4090 capacity, full-scroll peak or throughput result
has been measured here. Collect representative profiles before deciding whether
to stream accumulators, load ensemble members sequentially or raise the memory
cap.

## Production planning

Inspect a production run before starting model work:

```bash
uv run python -m scripts.production_predict \
  --checkpoint best_model.pt --uri /path/to/ct.zarr \
  --x 0 --y 0 --z 0 --width 1024 --height 1024 \
  --artifact-stem scroll1_baseline --out-dir predictions/production --dry-run
```

The JSON document on stdout includes resolved source/checkpoint/output paths,
checkpoint SHA-256 and byte count, source shape, geometry, tile count,
resource budgets and the inference recipe.
Reader diagnostics go to stderr. `PLANNED` means the declared geometry and
artifact paths passed preflight. The command deserializes the **trusted project
checkpoint, including tensors, on CPU**, and opens source metadata. It does not
construct a model, check that weights match it, read CT voxels, probe CUDA, run
ridge preprocessing or write prediction artifacts. The corresponding verification
fields are explicitly false. A plan is not a GPU memory estimate or proof that
inference will succeed. Remove `--dry-run` to execute the command with the same
options; a later invocation reads and validates its inputs again.

The dry run counts tiles without enumerating them. Execution generates tile
starts in row-major order, adding the final edge on each axis exactly once.
The command retains only the current batch's coordinates.

Production plans and runs enforce `--max-accumulator-bytes` before opening
the CT reader or constructing a model. The default is 512 MiB. The budget
covers both full-region blend planes at the planned dtype, or
`width × height × 8` bytes for the default float32. An 8192-by-8192
float32 region fits exactly. Use a smaller region or explicitly raise
the limit after checking capacity. The plan and completion metadata record
the byte count and limit under `resource_plan`.

The separate `--max-batch-input-bytes` option defaults to 512 MiB per
input buffer. The effective capacity is the smaller of `--batch-size`
and the tile count. Each tile uses
`channels × num_layers × patch_size² × 4` bytes after normalization,
with two channels when the checkpoint requests ridges. An oversized
batch is refused before opening the CT reader. Its capacity, channels,
dtype, byte count and limit are recorded in `resource_plan.batch_input`.
On CUDA the host buffer and its device copy can coexist.

Production also enforces `--max-tile-input-bytes` (default 512 MiB) for
one normalized float32 tile before batching. The check uses the opened
source's depth to include the available ridge context and both channels.
Both modes check this budget before CUDA setup, model construction or
voxel reads and record it in `resource_plan.tile_input`. The tile budget
and the cropped batch budget cover separate buffers.

Both modes also check `--max-decoded-chunk-bytes` after reading the selected
CT array metadata and before CUDA setup, model construction or voxel reads.
The default is 64 MiB per decoded storage chunk. Even a small patch or partial
edge can require decoding an entire padded chunk. Plans and completion
metadata report the chunk's ZYX shape, on-disk dtype, byte count and limit in
`resource_plan.decoded_ct_chunk`. Use a source with smaller storage chunks
or explicitly raise the limit after checking capacity. Codec temporaries,
multiple chunk reads, models, temporary patches and export can use additional
memory.

For a production inference run, add `--profile-memory` to save the same
memory observation schema in the completion record. The observations span
model construction, inference and output preparation through the staged
Zarr store. Production discards unused checkpoint entries before opening
the CT and releases the saved weights after strict loading, before
moving the model to the inference device. After the last batch, production
releases the model before blend normalization and both blend accumulators
before sampling `inference_complete` and converting the result to uint8.
Production computes the probability statistics and releases the normalized
array before Zarr staging. It releases the uint8 image before
`metadata_ready`, once the store is staged.
A dry run with this flag still returns the metadata-only plan.
See [the memory observation fields](#regional-memory-observations) for the
measurement scope and CUDA synchronization overhead.

Production accepts local paths and local `file://` volume URIs. Before model
work and again before replacing outputs, it checks the Zarr group and metadata
paths against the source volume, selected array and checkpoint, including
resolved aliases, ancestor overlaps and existing inode identities. Existing output trees must have
real directories and regular files without symbolic or hard links; metadata
must also be a regular file without hard links. Inspection stops after 100,000
entries in the existing group. An unsafe or oversized existing output is refused;
choose a fresh output directory or stem. The source volume is not recursively
scanned. The opened CT array and captured checkpoint path must match the plan. Before
replacement, the command checks that the requested CT still selects
the planned group and array. It also checks the current checkpoint alias
against both outputs. These checks run before and after staging. Keep source
paths stable and serialize writers targeting the same artifacts.

Without `--artifact-stem`, names remain
`prod_pred_<z>_<y>_<x>_<width>x<height>.zarr` and the matching `_meta.json`.
The override is a single filename stem, without directory components or control
characters. Use distinct stems or directories for scrolls and model comparisons.
Coordinates alone can refer to multiple sources. A rerun stages the Zarr
and new metadata on the destination filesystem while the previous artifacts
remain available. It then invalidates the previous metadata, installs the
store, and publishes metadata last. A preparation failure preserves the
previous outputs. If installation fails after invalidation, the completion
record stays absent.

Production and regional checkpoint loading and hashing use the same captured
bytes. The default capture limit is 4 GiB per checkpoint, including each
ensemble member. Use `--max-checkpoint-bytes N` in production or
`--max_checkpoint_bytes N` in regional inference to set a positive byte limit
below the system read limit. Nonregular files, oversized captures and changes
observed during capture fail before deserialization. Captures up to 8 MiB stay in
memory. Larger checkpoints are copied in 1 MiB blocks to a temporary file and
closed after decoding. Allow temporary space for one copy of a large checkpoint,
including during dry runs. Deserialized tensors still use host memory.
The recorded digest identifies those loaded bytes, even if the path is replaced
later; it does not verify the CT data, training history or scientific validity.
See the [production architecture review](DESIGN_ARCHITECTURE_REVIEW_PRODUCTION_PLANNING.md)
for the reproduced defects and validation scope.

## Geometry and input compatibility

Positions are source voxel indices in x/y/z order. The loader reads z/y/x and
supplies normalized CT, plus a ridge channel when configured.
For ridge-enabled checkpoints each tile reads `num_layers + 8` slices around the
window (shifted inside the volume at its ends) and computes the ridge channel
over all of them before cropping the window, as training's validation does: the
ridge filter normalizes the block it is given. Model inputs have
shape `(batch, channels, depth, height, width)` even for CT-only ensembles.

Checkpoint patch size, depth, channels, and `ridge_sigma` determine the input.
Voxel size comes from `voxel_size_um`, then legacy `voxelsize`, with the CLI
providing a fallback (7.91 µm by default). The regional option is
`--voxel_size_um`; production uses `--voxel-size-um`.

Regional width and height default to one checkpoint patch. Explicit dimensions
must be positive and at least that patch size. Stride defaults to half the patch
when width or height is supplied, otherwise one patch; a supplied stride must be
positive and no larger than the patch. Production defaults to a 1024×1024 region
and half-patch stride. Every command rejects negative coordinates and regions
extending past the volume, including the full depth interval.

The tile grid includes the final legal tile at each boundary, even when the
region size is not a multiple of stride. Blending divides by actual positive
weights; complete predictions require every pixel to receive a contribution.
Regional blending defaults to Gaussian. `--gaussian_blend` explicitly enables
it; `--no-gaussian_blend` selects positive Hann weights. Before the October 4
review, the positive flag accidentally disabled Gaussian blending. Update
commands that depended on that inversion.

Ensemble members must share patch size and voxel size. Ridge-enabled members
must share `ridge_sigma` and use the maximum ensemble depth: ridge filtering on
a longer patch can change a shorter patch's features. CT-only members may use
different depths, taking a prefix starting at the same source z. Incompatible
members fail before opening the source volume, without spatial resizing or
cropping to reinterpret their context.

## Read failures and preprocessing

Single-model regional inference, regional ensembles and `production_predict`
use `FastVesuviusVolume(..., strict_reads=True)`. A requested ridge channel must
be computed successfully. A failed GPU ridge backend may use a working CPU
implementation; if both fail, or the patch is too thin for the filter, inference
raises instead of feeding zero ridge features to the model. This can refuse
commands that previously finished with degraded-input warnings.

Strict reads require a nonempty Z/Y/X volume and positive, in-bounds read sizes
at nonnegative integer coordinates. The returned array must have the exact
requested shape. Supported stored CT is uint8, uint16 or floating point;
booleans and other integer/complex encodings are rejected rather than guessed
with a `/255` fallback. uint8 and uint16 retain their `/255` and `/65535` scales,
including nonnative byte order. The reader scales the native float32 cast in
place. Strict reads use the extrema of floating CT to enforce finite float32
limits before casting. Intensity calibration depends on the floating source
and the checkpoint.

Python callers can opt into the same boundary:

```python
from vesuvius_autoresearch.core.inference import read_model_block
from vesuvius_autoresearch.core.vesuvius_loader import FastVesuviusVolume

volume = FastVesuviusVolume(
    "/path/to/ct.zarr", use_ridges=True, ridge_sigma=2.0, strict_reads=True
)
# Retains the training-compatible ridge depth context before cropping.
block = read_model_block(volume, z=8, y=100, x=100, num_layers=16, size=64)
```

Strict direct slicing requires three slices with explicit start/stop bounds
and unit steps. `read_ct` returns normalized CT alone; `get_raw_patch` retains
the existing raw-value convention, with uint16 converted to int32 for Torch.
Both check the source read. `normalize` also refuses nonfinite converted input.
The strict flag survives pickling; old volume states remain permissive.

`VesuviusS3Dataset(..., strict_reads=True)` exposes strict reads for unlabeled
patch consumers too. Failed reads/preprocessing raise with sample and source
context instead of yielding zero patches. Samples must have the complete
effective channel/depth/patch shape and finite floating values. Lasagna is not
implemented in this dataset, so a strict request for it fails before opening
the volume. Its depth/context and patch-catalogue rules are otherwise unchanged.

The Python reader/dataset defaults remain permissive for compatibility, including
their counted fallbacks. Existing training callers retain those defaults; this
change does not switch a training recipe or rewrite historical predictions.

Preprocessing errors in these inference commands occur before output replacement,
so an existing prediction can remain as the previous result. A failed attempt
does not make that old result current. These are per-read checks, not dataset
checksums, a lock/snapshot or proof of calibration, coverage quality or independent
evidence. A backend that returns plausible zeros without reporting a failure
cannot be distinguished from real zero-valued CT by these checks. Keep paths
stable and resolve the reported source/backend problem before rerunning.
Existing tile/shard completeness rules still apply independently of strict reads.

## Outputs and provenance

Regional commands save float32 NPY maps, grayscale PNG maps and uint8 OME-Zarr
groups for ink (and for fiber, with a fiber head), a CT overlay, and JSON
metadata. Artifacts and default metadata are placed beside `--output_img`, or
under `predictions` when it is omitted. A bare image filename uses the current
directory. `--metadata_out` selects an explicit metadata path and creates its
parent directories.

Each run for a region reuses that region's names. Before writing any output, a
run removes the region's default metadata (`<base>_meta.json`) and the selected
one, and it writes the selected one last, once the outputs are complete. A run
cut short therefore leaves no metadata describing arrays it did not write. With
`--metadata_out` elsewhere, the default file is not rewritten, so readers that
look for it by name (the candidate ranker, `build_villa_review_manifest.py`, the
evidence chain) treat the new arrays as having none. Files a run does not
rewrite, such as an earlier model's fiber maps of the same region, are left in
place; the metadata says which outputs this run wrote.

The candidate ranker checks that the sidecar's source, geometry, calibration and
completion facts match the queue row before using either map. Coordinate-based
filenames alone do not identify a scroll. It recomputes statistics from validated
probability arrays; old or incomplete sidecars receive no prediction bonus. See
[ranking contracts and diagnostics](VILLA_PRIZE_READINESS.md) for details.

OME axes are z/y/x in micrometers. Scale and translation use the same calibrated
voxel size as the fitted overlay scale bar. The ink and fiber exports record
the source URI and region origin. Metadata records dimensions, calibration,
output paths, configuration, inference recipe, and completeness. Single-model
and production records include the checkpoint path and SHA-256. Ensembles
record `ensemble_checkpoints`, `ensemble_checkpoint_sha256s`, and
`ensemble_model_configs` in member order, as well as maximum loaded depth.
The `model_config` field identifies the first member. Each ensemble digest is
computed from the same snapshot used to load that member's weights.
Regional metadata records the capture limit and actual archive sizes in
`resource_plan.checkpoint_capture`. Ensemble sizes follow member order.
Archives larger than 8 MiB use temporary file space for one member at a time.

Input tensors and output logits must be finite floating-point arrays of the
expected dimensions. Invalid data or heads fail before output export. JSON
serialization rejects NaN and infinity. Checkpoint paths and recorded
configuration provide traceability; they do not attest to training history or
independent scientific validity.

## Partial shards

Regional `--num_parts N --part_id K` assigns every Nth tile to part K. N must be
positive and K must be in `[0, N)`; an empty shard is rejected. Any N greater
than one is a partial inference result, even when overlap gives its pixels full
coverage.

Each shard saves normalized ink maps (and fiber, with a fiber head) and a float32
weight map. Unprocessed pixels stay zero. Metadata includes
`prediction_complete=false`, shard identity,
coverage fraction, tile counts, and `blend_weight_path`. The completion message
identifies the partial result. Submission validation rejects these records.

No automatic shard merger is supplied. Maps cannot be merged by averaging their
PNG values. A deliberate merger must verify common source, origin, dimensions,
members, and recipe, combine float maps using their saved weights, require all
tiles/coverage, and write a new complete result with provenance. Until then,
run without sharding for complete-region evidence. See
[Submission evidence](SUBMISSION_EVIDENCE.md) for the remaining evidence gates.

Boundary coverage and normalization were corrected in the October 4 review.
Future regional predictions can therefore differ numerically at boundaries;
existing measurements and published predictions were not regenerated. The
[review report](DESIGN_ARCHITECTURE_REVIEW_2026-10-04_VOLUME.md) lists repairs,
tests, and verification limits.
