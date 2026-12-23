#!/usr/bin/env bash
# Finding 152, second stage: villa's documented "tracer method" (scrollprize.org docs, 35_segmentation): surfaces grown
# where many overlapping patches agree (vc_grow_seg_from_segments), over the patches run_trace.sh made.
# trace_filter.py first leaves out patches until no two that touch also part (a jump between sheets); vc_seg_add_overlap
# then records which of the rest lie within 2 voxels of each other; trace_starts.py names one start patch after
# another, each on a sheet no surface has yet, until its rule stops.
# Settings are villa's evaluation example (scripts/evaluation/example_config.json) with three changes, made on a pilot
# window away from the letters: step 4 instead of 6 (step 6 leaves larger holes, step 10 stalls), consensus_default_th
# 3 and consensus_limit_th 1 instead of 10 and 2 (at most 8 of our patches agree anywhere; villa seeds by the
# thousand), and no flip_x (trace_pages.py turns the page). One thread, so that a run repeats. steps 5000: on some
# starts the tool grows and drops the same edge without end (9000 generations, until memory ran out); no start that
# ended by itself took more than 4053.
# The tool reads only the volume's shape and voxel size, so it gets a stub of the published prediction's level 0.
#
# usage: run_consensus.sh O ROUND      -> O/round_ROUND/surfaces/START (x, y, z, meta.json); the patches used are in O/round_ROUND/patches
set -u
{  # read whole before it runs (see run_trace.sh)
O=${1:?usage: run_consensus.sh O ROUND}; RD=$O/round_${2:?usage: run_consensus.sh O ROUND}
HERE=$(cd "$(dirname "$0")" && pwd)
FL_SCROLL=PHerc0358 . "$HERE/../eligible_band/env.sh"
VPY=${VPY:-$(cd "$HERE/../../.." && pwd)/.venv/bin/python}
URL=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/$BUCKET_SURF/$SURF_NAME
TRACER_IMG=vc-render:tracer-75c79ac5f
TRACER_SHA=75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb3
IMG_SHA=$(docker run --rm --entrypoint cat "$TRACER_IMG" /opt/vctracer/TRACER_SHA)
[ "$IMG_SHA" = "$TRACER_SHA" ] || { echo "image sha $IMG_SHA != $TRACER_SHA" >&2; exit 2; }
[ -e "$RD" ] && { echo "$RD exists: a round is made once" >&2; exit 2; }
mkdir -p "$RD/surfaces" "$RD/consensus" "$RD/logs" "$O/stub.zarr/0" "$O/home"
curl -sf "$URL/.zattrs" -o "$O/stub.zarr/.zattrs" && curl -sf "$URL/.zgroup" -o "$O/stub.zarr/.zgroup" \
  && curl -sf "$URL/0/.zarray" -o "$O/stub.zarr/0/.zarray" || { echo "cannot read the prediction's header" >&2; exit 2; }
printf '{"voxelsize": %s}\n' "$VOXEL_UM" > "$O/stub.zarr/meta.json"
cat > "$O/consensus_params.json" <<'P'
{"global_steps_per_window": 1, "step": 4, "consensus_default_th": 3, "consensus_limit_th": 1, "flip_x": false,
 "use_cuda": false, "steps": 5000}
P
run() {  # NAME-OF-LOG TOOL ARGS...
  local log=$RD/logs/$1.log tool=$2; shift 2
  /usr/bin/time -v docker run --rm --network none --user "$(id -u):$(id -g)" --memory 8g --cpus 1 \
    -e HOME="$O/home" -e QT_QPA_PLATFORM=offscreen -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 \
    -e LD_LIBRARY_PATH=/opt/vctracer/lib -v "$O:$O" --entrypoint "/opt/vctracer/bin/$tool" "$TRACER_IMG" "$@" \
    > "$log" 2>&1
}
"$VPY" -I "$HERE/trace_filter.py" "$O/traces" "$RD/patches" || { echo "trace_filter.py failed" >&2; exit 1; }
run overlaps vc_seg_add_overlap --target "$RD/patches" --source "$RD/patches" --workers 1 \
  || { echo "vc_seg_add_overlap failed" >&2; exit 1; }
PATCHES=$(find "$RD/patches" -mindepth 2 -maxdepth 2 -name x.tif | wc -l)
rc=0
while :; do
  S=$("$VPY" -I "$HERE/trace_starts.py" "$RD/patches" "$RD") || { rc=1; break; }
  [ -n "$S" ] || break
  t0=$(date +%s)
  mkdir -p "$RD/consensus/$S"
  run "consensus_$S" vc_grow_seg_from_segments --volume "$O/stub.zarr" --src-dir "$RD/patches" \
    --target-dir "$RD/consensus/$S" --params "$O/consensus_params.json" --src-segment "$RD/patches/$S"
  one=$?
  # the tool says how many patches it loaded; one it skipped would otherwise go unnoticed
  [ $one -eq 0 ] && ! grep -qx "total surface count: $PATCHES" "$RD/logs/consensus_$S.log" && one=4
  # it saves snapshots too: the last complete surface that is not an "_opt" copy (villa's own harness's rule)
  LAST=$(find "$RD/consensus/$S" -mindepth 2 -maxdepth 2 -name x.tif -printf '%h\n' | grep -v '_opt$' | sort | tail -1)
  [ $one -eq 0 ] && [ -z "$LAST" ] && one=3
  if [ $one -eq 0 ]; then ln -s "$LAST" "$RD/surfaces/$S"; else rc=1; fi
  printf '%s\t%s\t%s\n' "$S" "$one" "$(( $(date +%s) - t0 ))" >> "$RD/logs/consensus.tsv"
done
echo "CONSENSUS_EXIT $rc $(date -Is) round=$2 patches=$PATCHES surfaces=$(find "$RD/surfaces" -mindepth 1 | wc -l)"
exit $rc
}
