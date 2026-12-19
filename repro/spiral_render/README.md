# Rendering ink from a spiral fit, using only published artifacts

**Status: this works.** `./setup_workdir.sh <work> <fitted_meshes>` then `./run_render.sh <work>`
renders legible Greek from our own 30k-step fit, ten windings, against the published ink-3d volume.
Lasagna flatten 1m34s on one 4090, render about 8 minutes streaming from S3.

**Read this first: use the LASAGNA path, not flatboi.** `run_single.py` passes no `--strips`, so
villa's real pipeline is the default full-scroll concat flattened by `lasagna/fit.py`. The
`--strips` path uses flatboi instead and is a dead end here: on a clean mesh (12,521 verts,
manifold, single component, zero degenerate faces) flatboi ran **9h12m without converging**, at both
`--flatten-keep 100` and the decimated default. Everything in section 2 below concerns tools only
the flatboi path needs, so it is real but not on the critical path.

What this directory is for: `render_ink.py` and `get_ink_metrics.py` turn a spiral fit into
`total_fg_pixels`, the number villa's spiral autoresearch loop optimises. Getting there from
published data alone takes four things that are not written down anywhere, recorded here so the
next person does not rediscover them.

## 0. Run `preflight.sh` first

Every obstacle in this README surfaced partway through a two-hour render. `./preflight.sh` checks
all of them in seconds and names what is missing: both interpreters, the villa checkout and the trees
renders extract from it, the rebuilt `vc_tifxyz2obj`, whether `serial_folds.patch` still applies, and
GPU/disk/RAM headroom. It exits non-zero, so it can gate a run.

**Environment, and the one trap worth stating twice:**

| variable | what it must point at | default |
|---|---|---|
| `RENDER_VENV` | python with **torch** — runs `render_ink.py` and the lasagna flatten | villa-spiral's `spiral-fitting/.venv` |
| `SCORE_VENV` | python with **huggingface_hub + nnunetv2** — runs `get_ink_metrics.py` | `data/ink_scorer_venv` |
| `VILLA` | a villa checkout; renders extract `VILLA_REF` (default `origin/main`), fits run the **working tree** | repository's `villa/` submodule |
| `VC_IMAGE` | container with the rebuilt VC tools | `vc-render:local` |

**`VENV` means different things in different scripts** — the fit/render one in `run_render.sh`, the
scoring one in `score_arms.sh`. Setting it globally satisfies one and breaks the other, and the
failure arrives *after* the render has already run, as `No module named huggingface_hub`. Preflight
checks the dependencies of each role; a shared interpreter is valid when it
satisfies both. The render and scoring launchers now honor `RENDER_VENV` and
`SCORE_VENV` respectively, with `VENV` retained as a legacy fallback.

The preflight checks the resolved `VILLA_REF` tree and its serial-fold patch, matching
setup. Frozen driver snapshots preserve the source checkout's `VILLA` path.
The preflight also prints both villa refs, because fits and renders genuinely use different ones
(worktree vs `origin/main`) and quoting a single ref for "the tooling" has been wrong here twice.

## 1. The native binaries come from the published container, not a source build

Building VC3D from source pulls Ceres, OpenCV, CGAL and Qt. The published image has the tools
already:

```
docker pull ghcr.io/scrollprize/villa/volume-cartographer:edge
```

It ships `vc_render_tifxyz`, `vc_tifxyz_trim`, `vc_tifxyz2obj`, `vc_obj2tifxyz` and `flatboi`.

## 2. That image cannot render, and `Dockerfile` here fixes it

`:edge` and `:main` are the same digest
(`sha256:bad516f66001abca759454cc43e4fd11e5b19aa55d36bdc2043817291c8083c4`, built 2026-05-13) and
are older than `render_ink.py`. Two tools are wrong:

* **`vc_obj_uv_lift` is absent.** `render_ink.py` invokes it whenever `--flatten-keep < 100` (the
  default is 6.25). It is 381 lines depending only on header-only libigl, Eigen and OpenMP, so it
  builds standalone in seconds.
* **`vc_tifxyz2obj` predates `--keep`**, and answers `error: unknown option '--keep=6.2500'`.

The second is the fatal one. Without `--keep` the only accepted setting is `--flatten-keep 100`,
which is the case the option's own help warns about ("smaller mesh is less prone to SLIM
divergence"), and it does not converge:

| windings | vertices into flatboi | `--flatten-iters` | result |
|---:|---:|---:|---|
| 10 | 200,196 | 50 | killed at 1h51m, still running |
| 3 | ~60,000 | 10 | killed at 1h13m, still running |

`Dockerfile` rebuilds `vc_tifxyz2obj` from villa source pinned by `VILLA_SHA` and grafts it plus
its five shared libraries onto the published runtime image, shadowing the stale binary on PATH. The
key economy is building **one CMake target**, not VC3D: `--target vc_tifxyz2obj` pulls in
`libvc_core` and skips the Qt UI, flatboi, python bindings and tests, so configure takes seconds and
the compile a few minutes rather than the hour a full build costs. The `builder-ubuntu-24.04` image
supplies Ceres, OpenCV, CGAL and Boost, so no root and no apt on the host.

The build asserts `vc_tifxyz2obj` accepts `--keep` and fails if not, so it cannot silently revert to
the broken path.

With that in place `--keep` does what it exists to do, emitting the coarse/fine pair:

```
w010-019_coarse.obj    12,521 verts   <- flatboi flattens this
w010-019.obj          200,196 verts   <- vc_obj_uv_lift lifts the UVs back onto this
```

Reported upstream as ScrollPrize/villa#1660; a refreshed published image would make this whole
directory unnecessary.

## 3. The published mesh frame and the published ink volume differ by exactly 4x

```
spiral_datasets/PHercParis4/lasagna_inputs/las_008_*   level 0 = [18946,  8174,  8174]   9.6 um
representations/predictions/ink-3d/...v3-78k-fullsup   level 0 = [75784, 32693, 32693]   2.4 um
```

The ink volume's level 0 matches `volumes/20260411134726-2.400um-...-masked.zarr` exactly, so it
is the 2.4 um scroll frame. A fit run on the published lasagna inputs emits meshes in the 9.6 um
frame.

`render_ink.py` assumes the mesh is already in the volume's level-0 frame and offers no way to say
otherwise. **Unscaled, the render exits 0 and writes an entirely black strip**, reported only as
`p95=0.0` in passing. Verified by sampling the ink volume at the mesh's own vertices
(`scripts/probe_ink_volume_frame.py`):

```
 scale   in bounds  sampled   nonzero     mean   max
     1      100.0%      200      0.0%     0.00     0
     2      100.0%      200     66.5%    12.04   250
     4      100.0%      200     90.0%    19.64   250
```

Note scale 2 reads 66.5% nonzero: the scroll is dense enough that a wrong-but-close scale still
lands on papyrus often, so the nonzero fraction alone does not identify the scale. The array-shape
ratio does, and 4 agrees with it.

`vc_render_tifxyz` has `--scale-segmentation` for exactly this, but `render_ink.py` does not pass
it. Inject it with a wrapper via `--vc-render-bin`:

```sh
#!/bin/sh
exec vc_render_tifxyz --scale-segmentation 4 "$@"
```

## 4. ~~`lasagna/fit.py` imports a module that is not in `lasagna/`~~ — FIXED UPSTREAM

```
ModuleNotFoundError: No module named 'vc3d_fiber_format'
```

It lived in villa's `vesuvius/src/vc3d_fiber_format/`, so the flatten died on import unless
`vesuvius/src` was on `PYTHONPATH`. `setup_workdir.sh` extracts it alongside `lasagna`, which is why
this pipeline never hit it after the first time.

**Re-checked against upstream `76370e1a6` on 2026-09-14: villa fixed this.** `lasagna/fit.py` no
longer references the module at all, and `lasagna/vc3d_fiber_format_adapter.py` (added in
`99eb13150`, "Fiber 3d tracing", #1294) resolves the path itself before importing:

```python
_VESUVIUS_SRC = Path(__file__).resolve().parents[1] / "vesuvius" / "src"
if str(_VESUVIUS_SRC) not in sys.path:
    sys.path.insert(0, str(_VESUVIUS_SRC))
```

That works in our extracted work dir too, where `lasagna/` and `vesuvius/src/` are siblings under
`$W` — verified present in `outer_curbase_s1/`.

**Kept rather than deleted**, because a reader hitting this error on an older checkout still needs the
explanation, and because the correction is the point: this note was a live PR candidate until it was
checked against current upstream. **Verify an obstacle still exists before proposing a fix for it.**

## 5. GPU: split host and container

There is no nvidia container runtime here, so lasagna cannot use the GPU from inside the image.
`run_render.sh` runs the python on the HOST (its venv has torch 2.11.0+cu128 on a 4090) and calls
the native binaries in the container through `bin/` wrappers. Those mount the workspace at an
**identical** path so absolute arguments need no translation, and pass `--user` so outputs are not
root owned.

## 6. The ink volume is streamable, no bulk download

`--volume <empty local cache dir> --remote-url <the s3 zarr url>`. Level 0 is 75784 x 32693 x
32693 uint8 in 256^3 chunks, so only the chunks under the mesh are fetched.

## Putting it together

```sh
docker build -t vc-render:local .            # ~5 min: one CMake target, not all of VC3D
docker run --rm -v "$WORK":/work --entrypoint sh vc-render:local -c "
  cd /work/sf_main && python3 -u render_ink.py /work/meshes \
    --volume /work/inkcache --remote-url '$INK_URL' \
    --vc-render-bin /work/bin/vc_render_scaled \
    --strips --no-full-scroll --num-processes 1"
```

`--flatten-keep` is left at its documented default, which the rebuilt `vc_tifxyz2obj` accepts.
`sf_main` must be a `spiral-fitting` tree recent enough to have `--remote-url`; the checkout in
`villa-spiral` was 13 commits behind and did not.

Two costs worth knowing before starting. flatboi is single threaded and still slow even on the
decimated mesh, so a full 120 winding fit is a long job on a 4 core box. And `vc_render_scaled` must
be on a path visible inside the container.

## 7. Scoring an OUTER-winding strip OOMs the stock scorer

The four obstacles above are about getting a render at all. A fifth appears only at the outer
windings, because those strips are an order of magnitude bigger:

| arm | flat grid | rendered strip |
|---|---|---|
| w010-w019 (inner) | 881 x 304 | 8,810 x 3,040 = 26.8M px |
| w120-w129 (outer) | 8267 x 426 | 82,670 x 4,260 = 352M px |

`get_ink_metrics.py` launches one subprocess per fold and waits for all three, so at 352M px three
copies of the strip's logits are live at once. On a 32GB box that is fatal, and it is fatal in a way
the fold logs do not explain:

```
[mem] used= 8706MB avail=23386MB    <- before launch
[mem] used=30878MB avail= 1214MB    <- three folds live
  fold 0 (GPU 0) FAILED (rc=1)
  fold 1 (GPU 0) FAILED (rc=-9)     <- SIGKILL, the OOM killer
```

`serial_folds.patch` adds an opt-in `INK_METRIC_SERIAL_FOLDS=1`: folds run one at a time, and the
ensemble accumulates in place rather than stacking three arrays and calling `np.mean`. The default
path is untouched. `score_arms.sh` sets the variable and traces memory alongside, because an OOM is
otherwise silent.

**`setup_workdir.sh` applies the patch, and you should not do it by hand.** The script extracts a
fresh *stock* `spiral-fitting` tree from villa, so a work dir does not carry the gate unless
something puts it there. Two arms were scored with `INK_METRIC_SERIAL_FOLDS=1` exported and nothing
in the code reading it: the variable was set, the folds ran concurrently anyway, memory reached
30.6GB and nnU-Net's export workers were OOM-killed with

```
RuntimeError: Segmentation export worker died. It was likely killed by
your OS because of insufficient available CPU RAM.
```

which reads like a `--procs` problem and is not one. `--procs` stays at the scorer's default of 8;
once folds are serial, 8 fits in about 19-20GB. The diagnostic that distinguishes the two causes is
the launch line: serial mode prints `launching fold 0/1/2` minutes apart, concurrent mode prints
them together. Peak memory says it more reliably than the log ordering does, since those lines are
written at launch either way.

`setup_workdir.sh` now applies `serial_folds.patch` and then greps for the gate, failing if it is
absent, so a work dir cannot be built without it.

**Check the exit code, not just the log.** `get_ink_metrics.py` fails cleanly, but

```sh
echo "[exit] $(basename "$ARM") scoring rc=$?"     # WRONG
```

expands left to right: the command substitution runs and overwrites `$?` with *its* status before
`rc=$?` is read, printing `rc=0` over a run that had just lost two of three folds. Capture `rc=$?`
on its own line, and validate `metrics.json` as well. The shared `artifacts.py` check requires
positive pixel counts, bounded foreground counts, and strip totals matching the summary.
An empty, truncated, or inconsistent file is not completion; a coherent zero-ink result is.

**The scorer is not bit-deterministic, patched or not.** Three runs over one fixed strip:

| run | `total_fg_pixels` | `line_score` |
|---|---:|---|
| on record | 249,913 | 0.40331167445607574 |
| stock path, re-run | 249,905 | 0.40331167445607574 |
| serial path | 249,906 | 0.40331167445607574 |

The **stock** path also fails to reproduce its own earlier number, so the drift is nnU-Net run-to-run
nondeterminism on GPU and not the patch. The spread is 0.0032%, against a documented **1.42%**
floor for a full render+score re-run on identical meshes: essentially all of that 1.42% is the
render, and a re-score is close to free of noise. `line_score` is bit-identical across all three,
being computed the same way from the averaged probabilities.

**Careful where you run git.** The scratch output root used throughout this work,
`openclaw-workspace/Neo-VM/spiral_out`, sits *inside another git repository* -- the workspace repo,
which has a live remote. `spiral_out` is neither tracked nor gitignored there, so it shows up as
**33 GB of untracked content** (including eleven ~2 GB fit checkpoints).

Two consequences. A `git add -A` or a careless `git commit -a` from that directory would try to
commit tens of gigabytes of render output to an unrelated remote. And any `git` command run after
`cd`-ing there acts on the workspace repo, not on this one -- I ran `git add`/`commit`/`push` from
there by accident; the add failed on a non-matching pathspec so nothing happened, but the push was
aimed at the wrong remote and would not have been a no-op had that branch been ahead.

Check `git rev-parse --show-toplevel` before any git operation in a session that also touches
`spiral_out`, and never trust that a `cd` earlier in a compound command left you where you think.

**An outer render can be OOM-killed, and there is no resume.** One of five outer renders here died
that way: `vc_render_tifxyz` reached 26.9GB on a 32GB box and was SIGKILLed, surfacing as
`CalledProcessError ... returned non-zero exit status 137` from `render_ink.py`. Ninety-one minutes
of banding were lost, because nothing is checkpointed -- a failure costs the whole render, not the
remaining part. The four that succeeded peaked around 26GB, so the margin is thin rather than
comfortable, and whether a given run survives depends on what else is resident.

Before starting one, get the box as empty as you can and keep it that way; the desktop applications
that were resident during the failure came to about 1.8GB, which is the same order as the margin.
Do not run the test suite, another render, or a scoring job alongside it.

Rendering an outer strip is also slow for the same reason. `vc_render_tifxyz` reached 26.1GB RSS and
the box began swapping, taking band times from 26s to 18m. Four ten-winding outer renders took
**1h55m, 2h00m, 2h02m and 2h32m**, against about 8 minutes for ten inner ones. Budget ~2h per outer
arm plus ~15 min to score it, and run them strictly one at a time.

## 8. The render step leaves about 1GB of headroom, so do not run anything else

Section 7 is about the *scoring* step OOMing. The *render* step has the same problem for a different
reason, and it is easy to miss because nothing fails:

```
total 31G  used 29G  available 1G
  25.3G vc_render_tifxyz
```

measured mid-render on 2026-09-04, with `serial_folds` already in force. `vc_render_tifxyz` holds
roughly 25GB for the whole ~3h45m outer render. `preflight.sh` reports `RAM: 31G` as **ok**, and by
its own rule that is correct -- the render fits. What it cannot know is that the margin is about a
gigabyte, so anything else memory-hungry started during that window is competing for it.

**Practical rule: while a render is in flight, do not start the test suite, a second arm, a
container build, or another render.**

**Amended 2026-09-11: the FIT phase is no longer safe either, on current villa.** The original rule
exempted fits because the old fit code left CPU free. A test-suite chunk that took **31 s** on an
idle machine exceeded **6m40s** beside a current-code fit and had to be abandoned. Nothing
substantial should run beside either phase now.

**What the profile actually is, measured over 30 samples rather than one.** This host is
**CPU-starved, not GPU-starved**:

| | measured during a fit |
|---|---|
| GPU utilisation | mean **35.8%**, max 86%, active in 27 of 30 samples |
| GPU power | 105 W of a 450 W limit |
| VRAM | 12 GB of 24 GB — never the constraint |
| fit process | 123% of 400% possible, 18 threads |
| system CPU | ~96% busy on 4 cores |

The fit alternates GPU kernels with CPU work and, on four cores, cannot keep the card fed — which is
why current villa runs 2.4 it/s here against the old tree's 5.3. **More cores would buy more
throughput than a better GPU**, and any wall-clock number quoted from this host should be read as a
CPU-limited figure.

*Correction: an earlier version of this section said "GPU at 0% utilisation". That came from single
instantaneous `nvidia-smi` samples landing in CPU phases. Sampled properly the GPU is active in 27 of
30 samples. Do not characterise utilisation from one sample.*

Also measured: `spice-vdagent` holds ~26.7% of a core continuously (27 days uptime), which is real
waste on a host where CPU is the binding constraint. A multi-arm study is running unattended for tens of hours, and
the cost of losing an arm is the arm plus everything queued behind it.

Two honesty notes, because the obvious inference here is wrong:

* **No OOM kill has actually occurred during a render.** `journalctl -k` over the whole
  patch-bootstrap study window reports zero `oom_kill` events. The risk above is inferred from the
  headroom number, not from a corpse.
* A full test-suite run launched during the first arm's render *was* killed, and it is tempting to
  present that as the OOM. It was not -- the kernel log is clean and the harness stopped it. Do not
  cite it as evidence.

The reason to write the rule down anyway is that 1GB of headroom is not a margin, and the failure it
would produce is the expensive kind: a dead arm partway through an unattended multi-day comparison.

## 10. Preflight and the current-code tree (2026-09-12)

`preflight.sh` defaults to the **pinned** `villa-spiral` paths. For a current-code study point it at
the tree the arms actually use:

```bash
RENDER_VENV=<...>/villa-spiral-current/spiral-fitting/.venv/bin/python \
VILLA=<repo>/villa ARMS_PER_STUDY=3 ./preflight.sh
```

**A submodule used to fail this check.** It tested `[ -d "$VILLA/.git" ]`, and a submodule's `.git` is
a *file* containing `gitdir: ...`. So the one checkout the current-code study reads was rejected while
every git command against it worked. It now asks `git rev-parse --git-dir` instead of inferring from
the filesystem. A preflight that cries wolf stops being run.

**Measured disk cost per complete arm: ~4.9 GB** (4.3 GB fit output + ~0.6 GB render/score), so a
3-arm study needs ~15 GB. `MIN_FREE_GB` defaults to 10 GB/arm, which is deliberately conservative —
it is a *guard*, not an estimate, and the margin covers render scratch.

## 11. The render's own ETA is not a schedule (2026-09-12)

`run_render.sh` prints `eta` by extrapolating from bands completed so far. **The early bands are much

**Schedule builds before the chain, not during it.** Mid-chain the box measures **~1 GB RAM
free with ~12 GB of swap in use** (2026-09-22): the render alone holds 26 GB. Building the
next study's arms — a few hundred MB of tif I/O plus a `git archive` — is not safe there, and
an OOM kill costs the arm in flight. Build everything while the machine is idle.

**Measured 2026-09-21, six outer-winding arms in one serial chain:** total wall time per arm was
80, 118, 109, 134 min (and counting), with the whole spread in bands 4→8 — 27, 49, 28, 59 min. The
variation is **not** monotone with time of day (`s6` was fast between two slow arms), so it is
per-band fetch variance from S3 rather than degradation. Budget **~2 h per outer arm**, treat 80 min
as the floor, and do not read a slow band as a stall: the process holds ~24 GB and writes files
throughout.
slower than the late ones, so that figure over-predicts by a factor of two and then falls.** Measured
across three arms:

| arm | elapsed at band 7/36 | ETA it printed there | actual total |
|---|---:|---:|---:|
| `curbase_s1` | 55m13s | 228m | **104m46s** |
| `nosamecur_s1` | 63m19s | 262m | **112m08s** |
| `anchor10cov_pilot` | 44m22s | 184m | — |

**To judge whether a render is healthy, compare its elapsed time at the same band against a previous
arm — not against its own ETA.** By that measure the anchor arm above is running *faster* than both
predecessors, while its ETA reads as if it were three times slower.

Budget renders at **~1h45m–2h**, not the ~3h the ETA suggests at band 7.

### Per-band cost varies ~15x, so one slow band is not a stall

Measured band durations, same render pipeline, two arms:

| band | `curbase_s1` | `anchor10cov_pilot` |
|---|---:|---:|
| 2 | 7.7 min | 1.7 min |
| 3 | 2.3 min | 1.5 min |
| 5 | **22.4 min** | **19.7 min** |
| 7 | 7.2 min | 8.8 min |
| 8 | 6.2 min | **23.6 min** |
| cumulative at band 8 | 61.5 min | 68.0 min |
| total | **104.8 min** | — |

Bands 9–36 of `curbase_s1` took only 43 min together, about 1.5 min each: **the late bands are
cheap and the early-middle ones are not.** Band 5 cost over 20 minutes in *both* arms.

**A band that has not advanced for 20 minutes is therefore normal.** Diagnose a suspected stall by
(a) checking `vc_render_tifxyz` is consuming CPU, and (b) comparing *cumulative* elapsed at the same
band against a previous arm — never by timing one band against the average, which is what made a
healthy render look 8x slow here on 2026-09-12.

### Memory pressure during a render is the box's normal state, not a fault

A render sits at **~29 GB of 31 GB RAM with swap essentially full** (7,995 MB of 8,191 MB). Both
earlier arms completed `rc=0` under comparable pressure, so this is the operating point rather than a
problem — but it is exactly why section 8's rule holds: **start nothing substantial beside a render**,
including the test suite. There is no headroom to give.

## 12. Retry history is NOT in the render log (2026-09-13)

`run_with_retry.sh` restarts a failed render, and **each attempt truncates and rewrites
`outer_<tag>_render.log`.** So the render log always looks like a single clean run, whatever happened
before it.

Counting `band 1/` occurrences in that log therefore proves nothing: one occurrence is what both a
first attempt and a third attempt look like. On 2026-09-13 that reasoning produced a confident "no
restart" for a render whose predecessor had been OOM-killed 20 minutes earlier.

**Retry history lives in `sequence_<tag>.log`:**

```
=========== attempt 1 of 3 ...
[render] anchor10cov_s3 rc=1 ...
[fail] no strips for anchor10cov_s3
[retry] arms still unscored after attempt 1
=========== attempt 2 of 3 ...
```

**And the kill itself is only in the kernel log**, because the OOM killer leaves nothing in the
render's own output — it dies mid-write:

```bash
journalctl -k --since "6 hours ago" | grep -i "oom-kill\|Killed process"
# Out of memory: Killed process ... (vc_render_tifxy) ... anon-rss:29722904kB
```

### The tell that a render restarted

The band count can change between attempts — 37 bands on one, 36 on the next, because the flatten
trims to a slightly different grid (`trim grid 9121x459 -> 8966x457`). **A changed denominator on the
same arm means a new attempt**, and it is a more reliable signal than anything inside the log body.

### Confirmed OOM budget

One attempt died at **29.7 GB anon-RSS on a 31 GB box** — above the ~26 GB steady state quoted in
section 11, so the peak is transient and higher than the number a `ps` sample usually shows. This is
the concrete reason for section 8's rule: the headroom that absorbs that spike is the same headroom
anything else you start would consume.

## 13. When villa moves: is a render from the new ref comparable? (2026-09-14)

The monitor answers whether the **hot path** changed. That is not the same as whether **our renders**
would differ, and on 2026-09-14 the two had different answers.

```bash
python scripts/check_render_equivalence.py --from-ref <what we rendered with> --to-ref origin/main
```

It narrows in the order that makes each step cheap:

| step | what it settles |
|---|---|
| 1. tree objects for the three extracted paths | identical hashes ⇒ byte-identical archive. Most moves stop here |
| 2. do `render_ink.py` / `get_ink_metrics.py` themselves differ | if not, the change can only arrive through an import |
| 3. which changed modules do those entry points import | a module nothing imports cannot affect output |
| 4. what remains | the two or three files a human must actually read |

**It does not judge whether the remaining change matters** — that needs knowing your inputs. On
`d9d70bef1` it reduced **43 changed files to one** (`tifxyz.py`), which turned out to be input
validation that all our `meta.json` files pass, so inert in practice.

Verdicts on the refs seen so far:

| ref | verdict |
|---|---|
| `38c2b4278`, `bfef6abe0`, `3b398f7cc`, `d82e13edf` | INTERCHANGEABLE |
| `d9d70bef1` | NEEDS A HUMAN → `tifxyz.py` → inert on our data |
| **`d8c5f488a` → `be09a8503`** (the 09-11 bump) | **NOT interchangeable** — `lasagna` and `vesuvius/src` both differ |

That last row is the point: **had this existed on 2026-09-11 it would have flagged the bump that split
the corpus**, instead of that being found weeks later by reconstructing render order from file mtimes.

## 14. Render cache size: why the sampler swaps, and the opt-in fix (2026-09-22)

> **DECISION 2026-09-24: `--cache-gb 8` is NOT ADOPTED.** Keep the default. Re-run on an **idle**
> box, the sampler at 8 GB held **27.2 GB**, against 27.8 GB at the default 16, so it saves no useful
> memory. It also ran **~3× slower**: band 7 took 234 min at 8 GB against ~80 min at 16, and the re-run
> had not finished band 5 after ~6.8 h, plausibly because the smaller cache forces re-fetches. The
> byte-identity check was stopped twice and never completed. Since nothing is adopted it is moot, **not
> a result** (both stops are logged in `spiral_out/cache_gb_check.log`). `set_cache_gb.sh` and the
> `VC_CACHE_GB` hook stay, inert, for any future size that the evidence supports. The rest of this
> section is history.

The sampler's remote path caches ink-volume chunks **only in memory**, sized by `--cache-gb`
(default **16**); the `--volume` dir only records the remote URL, so every render downloads its ROI
again (villa `5479453a`, `vc_render_tifxyz.cpp` ~L1344). With ~11 GB of other buffers, a render peaks
at **~27.8 GB** on this 31 GB box and faults its own cache back from swap: 2.79M major faults and
~32 GB of block reads in 70 min, against ~0.3 GB read through syscalls. That is the section 11
"slow band": memory, not the network.

> **Interim correction, 2026-09-23 10:45, while the check was still rendering:** the cache is **not**
> the main consumer. At `--cache-gb 8` the sampler still held **~23.7 GB** (peak ~25 GB, against 27.8 GB
> at 16), with 2.58M major faults and bands of ~75 min, the same as the default. Halving the cache
> saves ~3–4 GB of peak, not the thrash. The run also shared the box with another project's test suite
> and other agents, so its speed says little about the cache either way. **Adopt 8 GB, if at all, only
> on the byte-identity verdict, and do not expect it to fix render speed.**

**Test before adoption, with zero tolerance.** Given a fixed flattened surface the renderer is
bit-deterministic (6/6 strips and 5/5 slice TIFFs byte-identical across two renders), so a setting
that does not change the instrument reproduces every output byte.
`run_cache_gb_check_after_sweep.sh` re-renders `flat_study_zero` with `--cache-gb 8` and byte-compares
all 11 outputs. Its result lands in `reports/cache_gb_check.json` once the check has run.

**To adopt, only if that says IDENTICAL:** set `VC_CACHE_GB=8` when running `setup_workdir.sh`.
`set_cache_gb.sh` bakes `--cache-gb 8` into that work dir's wrapper and appends `cache_gb=8` to its
`RENDER_IMAGE`, so the setting travels with the arm and cannot drift with the environment. Unset, it
changes nothing. **Never mix settings within one study**, even if the check passes, because
`RENDER_IMAGE` must match across arms.

## 15. `run_render.sh` refuses a work dir that already has per-slice TIFFs (2026-09-27)

Given existing `meshes/concat/<name>_flat/ink/*.tif`, the published `vc_render_tifxyz` prints
`[tif] all slices exist, skipping.` and exits 0. So a work dir copied (`cp -a`) from a scored one
**re-scores the old slices under a new label**. Finding 65's withdrawn "~35× slower" comparison was
built that way (`smp_pub`, 2026-09-25): it "reproduced" its template to 0.0015% because it *was* the
template.

`run_render.sh` now exits 3 before starting if any such TIFF exists. Set
`RENDER_ALLOW_EXISTING_SLICES=1` only when re-scoring given slices is the point, as in scoring another
sampler's output through this path. Tested in `tests/test_run_render_slice_guard.py`, and checked to
discriminate: the unguarded script lets the same work dir through with exit 0.

A post-copy work dir must delete `concat/*_flat/ink`, not just `meshes/ink` and `ink_metric`.

## 16. Completion and failure contracts (2026-10-02)

`score_arms.sh`, `run_outer_arms.sh`, `run_with_retry.sh`, and `run_arm_sequence.sh`
share the metrics checks in `artifacts.py`. A new scoring attempt needs both a
successful command exit and valid metrics. Resuming an arm validates both its
metrics and the requested mesh range. Frozen driver snapshots include
the validator and need only the host's `python3` standard library for these checks.

Mesh checks require exactly one directory for each requested winding. The source
fit can contain additional windings; the render work directory must contain only
the requested set. The outer-arm drivers require access to the source fit even
when resuming a scored arm. Before skipping or rendering, and again before
scoring a render, they compare the copied mesh names and the bytes of every
requested `x.tif`, `y.tif` and `z.tif` against the fit. A missing, empty or
different plane fails the arm. Keep the original fit and work directory intact.
Use a fresh output directory for a changed fit. Ambiguous fitted directories
are rejected.

For new runs, `run_outer_arms.sh` writes `outer_<tag>/outer_score.json`.
It records SHA-256 hashes of the requested coordinate planes before
rendering. Version 2 includes the flattened x/y/z TIFFs alongside the
TIFF slices and JPEG strips before scoring. After scoring it records
the validated metrics and any `*mask*.png` and `*_flat*.jpg` files in
`ink_metric/predictions`. Each step rechecks the earlier inputs.
The `preexisting` list names flattened planes, slices and strips present
when the render started, including intentional reuse under section 15.
The record captures the observed files and cannot prove that a renderer
created every file it left behind.

Keep the record with the entire arm. The drivers, gap mechanism analysis
and shared `read_ink_count` reader check it on reuse. Analyses such as
`measure_noise_floor.py` need the copied meshes, slices and strips beside
recorded scores. Keep the flattened planes and prediction files too.
Adding, removing or changing any of these files after a version 2 score
invalidates the record. An empty prediction list records absence at scoring
time. It does not certify that a volume map can be computed.
Unversioned records retain their original checks and cannot verify the
flattened planes or predictions. The shared reader needs no original fit
directory. An incomplete or conflicting record stops reuse even with valid
metrics. Inspect failed runs and use a fresh work directory for a new
score. Historical arms without a record retain their previous checks.
Deleting a record makes an arm indistinguishable from one of those
historical arms.

Standalone `score_arms.sh` clears both metrics directories before
scoring an unrecorded arm. It refuses any arm containing
`outer_score.json`, including an incomplete record or a dangling link.
Other arms in the batch still run. Use a separate, fresh scoring directory
for an independent measurement and keep the original arm intact.

For an outer run, `run_outer_arms.sh` passes the SHA-256 digest of its
pending scoring record to the scorer. The scorer checks the stage and
digest immediately before clearing old metrics. This check does not lock
the work directory. Run only one writer per arm.

The end-to-end sequence returns nonzero if any arm fails setup, fit, mesh readiness,
render, or scoring. A failed fit exits that arm immediately. After a successful
fit, mesh readiness is bounded by `FIT_MESH_WAIT_SECONDS` (default 3600), allowing
fit wrappers that finish writing meshes asynchronously. Later arms still run.

The existing-slice guard remains in force during retries. A failed attempt that
leaves TIFFs needs deliberate recovery under section 15; retry does not silently
delete artifacts or authorize reuse of those slices.

## 17. Interpolation study input checks

The interpolation launchers keep the registered sampler revisions, surface,
windows, and scoring recipe. Set `SO` to relocate the study data; its default is
the original `spiral_out` directory. `run_snapshot.sh` preserves the repository
location for the frozen driver, and `PY` can select its Python interpreter.

`run_interp_windows.sh` copies its analysis module, shared TIFF reader, scoring
script, and artifact validator into the new output directory before work starts.
A selector that exits nonzero aborts even if it printed eight windows. The surface
hash is checked before each arm, and an existing output directory is never reused.

The smoke comparison and strip builder require all five named TIFFs (`00.tif`
through `04.tif`) with consistent dimensions and types. Analysis recomputes the
registered coverage choices and requires them to match the saved `WINDOWS` file;
it does not silently analyze a different or incomplete set. Scores must describe
one crop of the registered area with consistent pixel counts and finite metrics.

A zero linear foreground count makes the relative foreground change undefined.
Those rows retain JSON `null`, `n_fg_undefined` records their number, and the
all-windows foreground prediction is `null` if any denominator is zero. Median,
range, and sign counts use only defined relative changes. Line-score summaries
still include every window. Published reports are not regenerated automatically.
