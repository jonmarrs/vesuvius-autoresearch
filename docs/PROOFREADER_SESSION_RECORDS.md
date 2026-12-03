# Record and check a 3D proofreading session

Use the existing [3D categorical-label launcher](CHECKPOINT_ANALYSIS.md#launch-the-3d-label-proofreader)
with `--record-session` to retain the configured input identity before opening
the GUI:

```sh
uv run --no-sync python scripts/launch_proofreader.py \
  --volume /path/to/ct.zarr --predictions /path/to/categorical_labels.zarr \
  --patch-size 64 --out-dir local_data/new_proofreading_session --record-session

# After closing the GUI; this command only reads files:
uv run --no-sync python scripts/check_proofreader_session.py \
  --session local_data/new_proofreading_session
```

The launch still requires a new or empty output directory and matching 3D CT and
integer labels in `0..255`. Independently establish their physical alignment.
One-plane regional uncertainty and probability maps are not volumetric labels.
The default launcher behavior is unchanged when the flag is absent. Both tools'
`--help` works without scientific or GUI dependencies. Launch requires Villa and
its GUI dependencies; verification requires NumPy/Zarr but does not import Napari.

## What is recorded

The new session contains an `autoresearch_session.json` initial-input receipt.
It stores the full initial configuration, CT shape, pinned proofreader source
digest, source paths, resource limits, and a content fingerprint for each selected
local array directory. An OME group's level-0 directory is selected before recording,
as it is for the actual GUI inputs. The complete selected directories are hashed,
including every encoded chunk and metadata file, not only Zarr metadata.

The tree fingerprint hashes sorted records of relative filename, encoded byte
count and SHA-256. The byte count and digest come from the same bounded read,
which processes each source file in blocks of at most 1 MiB. Source files
must be regular and have no symlinks or hard links within the selected tree.
Inventory and stat checks before and after capture detect ordinary mutation.
Each source recheck walks the tree within the same limits and compares entries
against the saved inventory one at a time. The walk validates files as they
are discovered and queues only directories. Keep inputs stable and serialize
launch, GUI use and verification.
For a recorded launch, the source limits and fingerprints are checked before
opening the Zarr arrays for grid and label-range checks. The launcher rechecks
the input inventories and pinned proofreader source before publishing the
receipt and opening the GUI.

Recorded launches explicitly select `progress.json` and `edited_labels.zarr`
inside the session directory. Initial sampling is sequential with `min_z=0`,
the requested cubic patch size, a 1% nonzero-label threshold and no target-label
filter. These explicit destinations avoid Villa's filename-based selection of
old progress/output stores. The record is published before the child starts;
it remains an initial-input receipt if launch fails or the GUI exits without
saving progress. It is not a success, completion or approval receipt.

## What verification establishes

The checker exits zero with JSON only when the recorded configuration is
supported, the current pinned proofreader source matches, and both source
directories still match their complete file fingerprints and shapes. It uses
the stricter of its own and the recorded resource limits. Source changes, missing
files, malformed records and mismatched progress context fail with exit 1.
The checker repeats both source inventories after checking progress, including
in the default mode, to detect ordinary changes after either source was hashed.
It also rechecks the input receipt and pinned proofreader source before
reporting success.

When `progress.json` exists, the checker validates its CT/label paths, shape,
patch size, output directories and coordinate system against the receipt. It
checks logged status names, bounds, indices and percentages and reports counts
for `approved`, `skipped`, `auto-skipped` and `pending`. If progress is absent,
it reports `present: false`; unchanged inputs do not imply that work was saved.
The JSON includes hashes of the receipt and present progress file, calculated
from the same captured bytes that were parsed.
The default checker reports approval counts from the log and sets
`approved_patch_files_verified: false`.

## Verify saved TIFF pairs

Close the proofreader before running this check. Keep the source stores and
session stable until it finishes.

```sh
uv run --no-sync python scripts/check_proofreader_session.py \
  --session local_data/new_proofreading_session --verify-approved-patches
```

The optional check requires a saved progress log. It derives the expected
`imagesTr` and `labelsTr` filenames from the approved ZYX coordinates and
matches the export list and count against the log. It reports missing or
unlisted files and refuses repeated approvals at the same coordinates because
Villa uses the same filenames for both saves.
Villa's **Previous Patch** control can rewind the log while leaving a saved
pair on disk. If a rewound patch is later skipped, the checker reports the
leftover files as unlisted. Review those files before using the exports.

Each TIFF must be a complete uncompressed cube of the recorded patch size.
Every page must declare exactly the offsets and byte counts required by its
strip layout, including a shorter final strip and packed Boolean row padding
where applicable. If present, the `RowsPerStrip` tag must contain one value.
The image must match the recorded CT crop voxel for voxel. The checker
compares the captured TIFF's dtype with the recorded CT dtype before
decoding either volume, accepting either byte order. If the CT fill is
undefined, the checker confirms that each approved crop has all its CT
chunks before it decodes any TIFF or CT voxels. It checks
each required chunk before reading it for comparison. The Zarr v2 reader also
rejects a chunk missing at fetch time. Labels must be integers or booleans in
`0..255`. Boolean and uint8 TIFFs satisfy that range by dtype. The checker
tests the lower bound for signed labels and the upper bound for integers wider
than one byte.
On success, `progress.approved_exports` reports the pair count, coordinates,
relative paths, sizes and SHA-256 digests of the bytes decoded. Encoded TIFF snapshots
larger than 8 MiB use temporary disk space for one file at a time. A large crop
that needs decoding can use additional temporary disk space for the decoded
values. A saved log with zero approvals reports zero pairs.
NumPy, Zarr and tifffile are sufficient for the array checks alongside the pinned
Villa source file.

This verifies file and CT consistency. Assess the edited categorical labels
with a separate review.

## Compare approved labels with the edited Zarr

Use this check before handing off the edited-label array. It includes the
approved TIFF pair checks above.

```sh
uv run --no-sync python scripts/check_proofreader_session.py \
  --session local_data/new_proofreading_session --verify-edited-labels
```

Villa can save both TIFFs and log approval even when writing
`edited_labels.zarr` fails. This check requires the recorded output directory
to hold a bare uint8 Zarr v2 array with the CT shape, positive 3D chunk sizes,
a dot or slash chunk separator, `C` or `F` storage order, and zero fill. It
compares every voxel of each approved label TIFF to the stored crop at the
logged ZYX coordinates. It reports the coordinates of a mismatch and exits 1.
An all-zero approved crop can use Zarr's sparse zero fill. If approved crops
overlap, both TIFFs must agree with the stored values in the overlap.

On success, `progress.approved_exports.edited_labels` reports the array path,
shape, dtype and number of approved crops compared. A log with zero approvals
still requires a compatible array and reports zero compared crops. The
comparison covers approved crop contents. Values elsewhere in the edited
array and whether the categories are correct still require review. The report
retains `resume_supported: false` and `ink_training_ingestion_supported: false`.

Existing sessions without the initial receipt cannot be adopted by this checker.
Receipts are editable local provenance, not signed evidence or protection against
someone deliberately rewriting both the record and inputs. Unchanged readable
source bytes do not prove complete CT acquisition, correct labels, physical
registration or scientific quality.

## Why resume remains disabled

Pinned Villa can choose prior progress by filename and snap its last logged
coordinate to another patch grid. Its progress metadata does not retain the
complete GUI-setting history: sampling, minimum Z, label filter and interactive
jumps can change during a session. Pending entries can also be present when
progress is saved. An input fingerprint alone cannot define a safe resume
position or establish how each patch was selected. This launcher continues to
refuse nonempty sessions, even when their input check passes. A future resume
contract must address those upstream behaviors and approved patch contents.

## Resource limits

Both commands accept these positive integer limits:

| Flag | Default | Scope |
| --- | --- | --- |
| `--max-source-bytes` | 8 GiB | Sum of encoded file bytes per selected input directory. |
| `--max-file-bytes` | 64 MiB | Maximum captured bytes for one source file. |
| `--max-entries` | 100,000 | Files and directories per selected source tree, including its root. |

For a regular launch, pass `--max-file-bytes` to cap the decoded size of a
storage chunk before the wide or signed label range scan. This check uses
the declared chunk shape and dtype. The regular launch applies this cap
only when the flag is supplied, and retains its 64³-voxel read limit.
These limits apply to preflight. Villa manages memory during the GUI session.

For a recorded launch, the per-file limit also caps the decoded storage
chunk size before scanning wide or signed categorical labels. The check
uses the declared chunk shape and dtype, including for a partial edge
chunk. Both launch modes apply the decoded label limit before checking
chunk coverage when a range scan is required and the limit is configured.
The recorded scan reads one storage chunk per request and releases its
result before the next read. With a Zarr v2 label fill in range, the
scanner visits only canonical stored chunks from the captured inventory.
For a receipt configured with an OME group, it uses keys from the selected
level 0. Receipt creation rechecks the full inventory before publication.

Both launch modes require a canonical stored chunk file for every logical
label chunk when the declared fill is undefined or outside 0..255. Recorded
launches check the captured inventory when it is rooted at the selected
array. Regular setup and receipts that specify the enclosing OME group check
the expected files directly and name the first missing key. A complete
array can use an out-of-range fill as long as its stored labels are in range.
Boolean and uint8 labels satisfy the range by dtype and still require
complete chunk coverage when fill is undefined. During a range scan, the
Zarr v2 reader also checks at fetch time and names any missing key when fill
is undefined. Keep inputs stable during preflight and the Villa session.

CT arrays with undefined fill also require complete chunk coverage. The
launcher checks saved chunk files before starting Villa because missing CT
chunks with undefined fill have no reproducible voxel values. A defined
CT fill permits missing chunks.

The regular launch scans wide or signed label values one storage chunk
at a time when the chunk fits within 64³ voxels. With a fill value in
range, it walks the canonical stored chunks in directory order. It falls
back to checking expected paths if directory listing is denied. For slash
keys, a denied listing confines these probes to that directory, and the scan
continues through its accessible children. With undefined or out-of-range
fill, it scans the grid after confirming complete coverage.

All regular scans use the in-bounds extent of each chunk to decide
whether it fits in one read. For a larger chunk, the scan compares
one-axis splits within the 64³-voxel budget and uses the one that saves
the most reads. When no split saves reads, it uses blocks of up to
64 voxels per axis. A stored chunk can still be decoded more than once.
Both launch modes generate requests as needed.

With `--verify-approved-patches`, the checker also applies the effective limits
to the two export directories as a combined set. The per-file limit bounds the
decoded size of one TIFF, CT patch or CT chunk. The checker hashes a
seekable snapshot of each TIFF. For disk-backed snapshots with a contiguous
layout supported by tifffile, it reads voxels through a read-only mapping
of the same snapshot. For other layouts with more than 8 MiB of decoded
samples, the checker reserves room in a temporary file and decodes into
its mapping when the system supports that reservation. Smaller crops and
systems where the reservation fails or is unavailable decode into memory.
Both the encoded snapshot and the decoded mapping can occupy temporary
disk space during a decode. Mapped pages can contribute to process memory.
The checker compares the image with one overlapping CT storage chunk at a
time. It releases each CT read after comparison and releases the image
before opening the label TIFF. Image and edited-label comparisons operate
on blocks of up to 262,144 voxels. The checker releases the label after verification and checks
the CT, source labels and exports for ordinary changes during the reads.
The final TIFF inventory check compares each entry with its saved state during
the bounded directory walk.
With `--verify-edited-labels`, the same limits apply separately to the encoded
edited-label directory, and the decoded size of one edited-label chunk must
fit the per-file limit. The checker bounds and opens the metadata before
inventorying the edited directory. It checks that the inventory agrees with
the metadata's initial file state and saves the inventory for the final check.
It compares the label TIFF with one overlapping edited-label storage chunk
at a time and releases each read after comparison.

Record/progress JSON and the proofreader source file have a separate 2 MiB cap.
Hashing reads all source bytes each time; use a bounded crop or explicitly raise
limits on both commands after checking the host. Hash buffers, tree inventories,
pre-existing label-range scans, JSON and GUI allocations also consume resources.
These are acceptance limits, not total memory, free-space or runtime guarantees.
Publication uses the existing staged new-file writer; concurrent writers and
crash durability are not guaranteed. No existing receipt is overwritten.

### Measure launcher preflight resources

Add `--profile-resources` to a regular or recorded launch to emit one
JSON line on stderr after successful setup and before starting the GUI.
`elapsed_seconds` covers work after argument parsing through config
preparation and any initial receipt publication.
`process_lifetime_peak_rss_bytes` reports the launcher's high-water RSS
on Linux and macOS and is `null` elsewhere. The GUI can produce its own
stderr after this line. Use a fresh process for each comparison and keep
the inputs, mode, and resource limits fixed.

Use `--preflight-only` to run the same setup checks from a terminal
without opening Villa or writing to the session directory.

```sh
uv run --no-sync python scripts/launch_proofreader.py \
  --volume /path/to/ct.zarr --predictions /path/to/categorical_labels.zarr \
  --patch-size 64 --out-dir local_data/new_proofreading_session \
  --preflight-only --profile-resources --record-session
```

With `--record-session`, preflight-only runs the bounded source fingerprints,
label validation, and source rechecks, then serializes the proposed receipt.
Its timing excludes receipt publication. The output directory must still
be new or empty. Omit `--record-session` to measure regular setup.

### Measure verification resources

Run the checker as a fresh process to measure a particular session:

```sh
uv run --no-sync python scripts/check_proofreader_session.py \
  --session local_data/new_proofreading_session --verify-edited-labels \
  --profile-resources > verification.json 2> verification-resources.log
```

On success, the checker writes the verification JSON to stdout and appends
one JSON line with `elapsed_seconds` and `process_lifetime_peak_rss_bytes`
to stderr. Elapsed time covers verification through report serialization.
Peak RSS is the process lifetime high-water mark on Linux and macOS, including
startup and any earlier work in the process. Other platforms report `null`.
The measurement covers the checker process. A failed check reports its usual
error and exit status. Compare runs with the same inputs, verification flags
and limits.

CPU regression tests are in `tests/test_proofreader_session.py` and
`tests/test_proofreader_launcher.py`. They use small synthetic Zarrs and execute
the pinned `save_current_patch` writer and `update_progress` serializer in
isolation with fixture label edits and an injected Zarr write failure.
