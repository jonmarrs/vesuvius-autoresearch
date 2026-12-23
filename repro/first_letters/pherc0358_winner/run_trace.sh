#!/usr/bin/env bash
# Finding 152: villa's patch tracer (vc_grow_seg_from_seed at the renderer's villa commit, Dockerfile.tracer) from each seed of
# SEEDS.json.
# Settings are the ones VC3D writes for "grow patch from seed" (SegmentationCommandHandler.cpp: seed mode, step 20,
# one thread, the volume's normal grids), with min_area_cm 0 so that no trace is dropped, and CUDA off by name.
# Inputs are the published surface prediction and its normal grids, streamed from the public bucket and cached under O.
# Each trace is made once: O/traces/auto_grown_NAME (x, y, z, meta.json) and O/logs/trace_NAME.log. A trace whose log shows a
# failed normal-grid fetch is an error: the tracer only warns and goes on without that grid. What a failed trace left
# is moved to O/failed, so that a second call makes the failed ones again and leaves the finished ones alone.
#
# usage: run_trace.sh O SEEDS.json GENERATIONS [JOBS]
set -u
{  # read whole before it runs: bash reads a script as it goes, and an edit under a running one derails it
O=${1:?usage: run_trace.sh O SEEDS.json GENERATIONS [JOBS]}
SEEDS=$(readlink -f "${2:?}"); GEN=${3:?}; JOBS=${4:-2}
FL_SCROLL=PHerc0358 . "$(dirname "$0")/../eligible_band/env.sh"
PY3=${PY3:-python3}
URL=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/$BUCKET_SURF/$SURF_NAME
GRIDS=$O/grids
TRACER_IMG=vc-render:tracer-75c79ac5f
TRACER_SHA=75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb3
IMG_SHA=$(docker run --rm --entrypoint cat "$TRACER_IMG" /opt/vctracer/TRACER_SHA)
[ "$IMG_SHA" = "$TRACER_SHA" ] || { echo "image sha $IMG_SHA != $TRACER_SHA" >&2; exit 2; }
mkdir -p "$O/traces" "$O/logs" "$O/home" "$GRIDS"
printf '{"url": "%s"}\n' "${URL%.zarr}.normal-grids" > "$GRIDS/normal-grids-remote.json"
"$PY3" - "$O/trace_params.json" "$GEN" "$GRIDS" "$VOXEL_UM" <<'P' || exit 2
import json, sys
json.dump({"mode": "seed", "step_size": 20, "min_area_cm": 0, "generations": int(sys.argv[2]), "thread_limit": 1,
           "normal_grid_path": sys.argv[3], "voxelsize": float(sys.argv[4]), "use_cuda": False},
          open(sys.argv[1], "w"), indent=1)
P
one() {
  # auto_grown_: vc_grow_seg_from_segments loads no other folder, and says nothing of those it skips
  local name=auto_grown_$1 x=$2 y=$3 z=$4 t0 rc
  local out=$O/traces/$name log=$O/logs/trace_$1.log
  [ -s "$out/x.tif" ] && return 0
  t0=$(date +%s)
  /usr/bin/time -v docker run --rm --name "fl-trace-$name" --user "$(id -u):$(id -g)" --memory 6g --cpus 1 \
    -e HOME="$O/home" -e QT_QPA_PLATFORM=offscreen -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 \
    -e VC_GROWPATCH_RNG_SEED=152 \
    -e LD_LIBRARY_PATH=/opt/vctracer/lib \
    -v "$O:$O" --entrypoint /opt/vctracer/bin/vc_grow_seg_from_seed "$TRACER_IMG" \
    -v "$URL" -t "$out" -p "$O/trace_params.json" --segment-name "$name" --seed "$x" "$y" "$z" > "$log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && [ ! -s "$out/x.tif" ] && rc=3
  [ $rc -eq 0 ] && grep -qE 'normal-grid fetch' "$log" && rc=4
  if [ $rc -ne 0 ]; then
    mkdir -p "$O/failed"; cp "$log" "$O/failed/$name.$t0.log"
    [ -e "$out" ] && mv "$out" "$O/failed/$name.$t0"
  fi
  printf '%s\t%s\t%s\n' "$name" "$rc" "$(( $(date +%s) - t0 ))" >> "$O/logs/traces.tsv"
  return $rc
}
export -f one; export O URL TRACER_IMG
echo "TRACE_START $(date -Is) generations=$GEN jobs=$JOBS"
"$PY3" -c 'import json, sys
for s in json.load(open(sys.argv[1]))["seeds"]: print(s["name"], *s["xyz"])' "$SEEDS" \
  | xargs -P "$JOBS" -L 1 bash -c 'one "$@"' _
rc=$?
echo "TRACE_EXIT $rc $(date -Is)"
exit $rc
}
