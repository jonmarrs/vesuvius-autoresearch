#!/usr/bin/env bash
# Finding 141: does a fit whose scroll axis is 15 sheets off still read the text where PHerc. 211's prize was won?
# Registration: docs/preregistration/2026-11-29_first_letters_axis_tolerance.md. Runs once:
#   check         finding 123's weights and the winner's inference.py against their SHA-256 values
#   right_render  finding 121's four windings rendered again as finding 121 rendered them (66 layers, flipped):
#                 their renders were removed for disk on 2026-11-24; the compare's gate (finding 124's r 0.8247
#                 again) checks the rebuild
#   then for each arm, long (the published axis moved 520 voxels along the crush) and cross (340 voxels across
#   it), each step only if the one before exited 0:
#     shift       the published axis with every control point moved by the arm's (dy, dx)
#     between     described: sheets of the surface prediction crossed between the published axis and the arm's
#     fit         run_fit.sh full-axisARM: finding 119's fit of band z 7650-9150, only the axis replaced
#     quality     described: finding 112's sheet-following score of the fit's raw windings
#     choose      wrong_hand.py choose: the four raw windings with the most winner lattice points within 4 voxels
#     snap, flatten, orient, render, planes, infer   as finding 137
#     compare     axis_tolerance.py compare: finding 137's comparison against finding 124's windings and maps
#   summary       axis_tolerance.py summary: the registered verdict over both arms
# The weights and Studio's outputs (CC BY-NC 4.0) stay on this machine.
#
# usage: run_axis_tolerance.sh
set -u
export FL_SCROLL=PHerc0211 FL_BAND=z7650 FL_Z_BEGIN=7650 FL_Z_END=9150
HERE=$(cd "$(dirname "$0")" && pwd)
BAND=$(cd "$HERE/../eligible_band" && pwd)
. "$HERE/env.sh"  # the band's R, fit_meshes and finding 118's C, WINNER, SEG, RENDER, MAPS
ROOT=$(cd "$HERE/../../.." && pwd)
PYW=${PYW:-$ROOT/.venv/bin/python}
ENV=$C/work/studio_env
WEIGHTS=$C/inputs/studio/studio-softloss-20261023-ema.safetensors
CODE=$WINNER/v9/inference
W_SHA=96b326286e38de99047f7cab36170c53749a18d5f43e5fde0c7c20f2980b0e90
CODE_SHA=09752cf7aa0b682c6ca9a46e41bf1f9f279e30d74d35eaab8fc0311504223ec0
PLANES_ZARR=${FL_AXIS_PLANES:-$FL_ROOT/axis_tools/slab_PHerc0211.zarr}  # level-2 slabs of the surface prediction
BETWEEN_Z=(7700 8000 8400 8800 9100)
RIGHT=(w033 w034 w035 w036)
TOP=$C/work/axis_tolerance
[ -e "$TOP" ] && { echo "$TOP exists: finding 141 runs once" >&2; exit 2; }
[ -x "$ENV/bin/python" ] || { echo "finding 123's environment is missing" >&2; exit 2; }
[ -s "$R/dataset/umbilicus.json" ] || { echo "no published axis under $R/dataset" >&2; exit 2; }
for w in "${RIGHT[@]}"; do
  [ -d "$R/work/final_e2e/$w.tifxyz" ] && [ -f "$C/work/studio_e2e/maps/$w.npy" ] \
    && [ -f "$C/work/studio_e2e/maps/${w}_reversed.npy" ] || { echo "finding 121's or 124's $w is missing" >&2; exit 2; }
done
[ -f "$C/work/studio_e2e/maps/v9.npy" ] || { echo "finding 124's map of the winner's surface is missing" >&2; exit 2; }
for tag in long cross; do
  [ -e "$R/work/fit_full-axis$tag" ] && { echo "$R/work/fit_full-axis$tag exists" >&2; exit 2; }
done
mkdir -p "$TOP/logs" "$TOP/gate"
printf '%s\n' "${RIGHT[@]}" > "$TOP/right_windings.txt"

step() {  # GATE_DIR LOG_DIR NAME COMMAND...: run, record the gate, return its exit
  local gdir=$1 ldir=$2 name=$3 t0 rc
  shift 3
  t0=$(date +%s)
  echo "STEP_START $name $(date -Is)"
  "$@" > "$ldir/$name.log" 2>&1
  rc=$?
  printf '{"exit": %d, "seconds": %d}\n' "$rc" "$(( $(date +%s) - t0 ))" > "$gdir/$name.json"
  echo "STEP_EXIT $name $rc $(date -Is)"
  return "$rc"
}

check() {
  printf '%s  %s\n%s  %s\n' "$W_SHA" "$WEIGHTS" "$CODE_SHA" "$CODE/inference.py" | sha256sum -c
}
RIGHT_ARM=e2e_f141right  # finding 121's finals under their own arm name, so its gate records stay as they were
right_render() {
  local w
  mkdir -p "$R/work/final_$RIGHT_ARM"
  for w in "${RIGHT[@]}"; do
    # rebuilt before the registration as its reachability check; the compare's gate checks them either way
    if [ -d "$R/work/render_$RIGHT_ARM/${w}_66.zarr/2" ]; then echo "render_$RIGHT_ARM/$w present"; continue; fi
    ln -sfn "$(readlink -f "$R/work/final_e2e/$w.tifxyz")" "$R/work/final_$RIGHT_ARM/$w.tifxyz"
    bash "$BAND/run_render.sh" "$RIGHT_ARM" "$w" flip || return 1
  done
}

arm() {  # TAG DY DX
  local tag=$1 dy=$2 dx=$3
  local OUT=$TOP/$tag FIT=full-axis$tag ARM=e2e_axis$tag
  mkdir -p "$OUT/planes" "$OUT/maps" "$OUT/logs" "$OUT/gate"
  local -a WINDINGS=()
  s() { step "$OUT/gate" "$OUT/logs" "$@"; }
  choose() {
    local meshes
    meshes=$(fit_meshes "$FIT") || return 1
    "$PYW" -I "$HERE/wrong_hand.py" choose "$meshes" "$SEG" "$OUT/choose.json" "$R/work/windings_$ARM.txt"
  }
  flatten() {
    local w
    for w in "${WINDINGS[@]}"; do bash "$BAND/run_flatten.sh" "$ARM" "$w" || return 1; done
  }
  orient() {
    local finals=() w
    for w in "${WINDINGS[@]}"; do finals+=("$R/work/final_$ARM/$w.tifxyz"); done
    "$PYW" -I "$HERE/end_to_end.py" orient "$OUT/orient.json" "$SEG" "${finals[@]}"
  }
  render() {
    local w how
    for w in "${WINDINGS[@]}"; do
      how=$("$PYW" -I -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2] + ".tifxyz"]["render"])' \
        "$OUT/orient.json" "$w") || return 1
      case "$how" in
        flip) bash "$BAND/run_render.sh" "$ARM" "$w" flip || return 1 ;;
        keep) bash "$BAND/run_render.sh" "$ARM" "$w" || return 1 ;;
        *) echo "no orientation for $w" >&2; return 2 ;;
      esac
    done
  }
  planes() {
    local w
    for w in "${WINDINGS[@]}"; do
      "$PYW" -I "$HERE/studio_e2e.py" planes "$R/work/render_$ARM/${w}_66.zarr" "$OUT/planes/$w.npy" || return 1
      "$PYW" -I "$HERE/studio_e2e.py" planes "$R/work/render_$ARM/${w}_66.zarr" "$OUT/planes/${w}_reversed.npy" \
        --reverse || return 1
    done
  }
  infer() {
    local smi rc=0 peak name w
    nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 2 > "$OUT/gpu.csv" &
    smi=$!
    for w in "${WINDINGS[@]}"; do
      for name in "$w" "${w}_reversed"; do
        echo "infer $name $(date -Is)"
        (cd "$CODE" && env -u PYTHONPATH PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 "$ENV/bin/python" inference.py \
           --input "$OUT/planes/$name.npy" --output "$OUT/maps/$name.npy" --checkpoint "$WEIGHTS" --stride 64 \
           --blend hann --batch-size 32) || { rc=1; break 2; }
        rm -f "$OUT/planes/$name.npy"
      done
    done
    kill "$smi" 2>/dev/null
    peak=$(cut -d, -f2 "$OUT/gpu.csv" | tr -dc '0-9\n' | sort -n | tail -1)
    printf '{"gpu_peak_mib_all_processes": %s}\n' "${peak:-null}" > "$OUT/gpu_peak.json"
    return $rc
  }
  s shift "$PYW" -I "$HERE/axis_tolerance.py" shift "$R/dataset/umbilicus.json" "$OUT/axis.json" "$dy" "$dx" || return 1
  s between "$PYW" -I "$HERE/axis_tolerance.py" between "$PLANES_ZARR" "$R/dataset/umbilicus.json" "$OUT/axis.json" \
    "$OUT/between.json" --z "${BETWEEN_Z[@]}" || return 1
  s fit env FL_AXIS="$OUT/axis.json" bash "$BAND/run_fit.sh" "$FIT" || return 1
  s quality bash "$BAND/run_quality.sh" "$FIT" || return 1
  geometry() {
    local published shifted
    published=$(fit_meshes full) || return 1
    shifted=$(fit_meshes "$FIT") || return 1
    "$PYW" -I "$HERE/axis_tolerance.py" geometry "$OUT/geometry.json" "$R/dataset/umbilicus.json" \
      "$R/work/quality_full.json" "$published" "$R/work/quality_$FIT.json" "$shifted"
  }
  s geometry geometry || return 1
  s choose choose || return 1
  if [ ! -s "$R/work/windings_$ARM.txt" ]; then  # finding 137's amendment 1: nothing reaches the winner's surface
    s compare "$PYW" -I "$HERE/axis_tolerance.py" unreached "$OUT/compare.json" "$OUT/choose.json"
    return 0
  fi
  ln -sfn "fit_$FIT" "$R/work/fit_$ARM"  # fit_meshes reads the fit under the read's arm name, as finding 121
  mapfile -t WINDINGS < "$R/work/windings_$ARM.txt"
  s snap bash "$BAND/run_snap.sh" "$ARM" || return 1
  s flatten flatten || return 1
  s orient orient || return 1
  s render render || return 1
  s planes planes || return 1
  s infer infer || return 1
  s compare "$PYW" -I "$HERE/axis_tolerance.py" compare "$OUT/compare.json" \
    --winner-mesh "$SEG" --winner-maps "$MAPS" --winner-render "$RENDER" \
    --studio "$WINNER/download/v9_studiosoft_probability_f32.tif" --studio-mask "$WINNER/v9/studiosoft-mask.png" \
    --ours-render-map "$C/work/studio_e2e/maps/v9.npy" \
    --arm right "$R/work/final_e2e" "$R/work/render_$RIGHT_ARM" "$C/work/studio_e2e/maps" - "$TOP/right_windings.txt" \
    --arm wrong "$R/work/final_$ARM" "$R/work/render_$ARM" "$OUT/maps" "$OUT/orient.json" "$R/work/windings_$ARM.txt"
}

step "$TOP/gate" "$TOP/logs" check check || exit 1
step "$TOP/gate" "$TOP/logs" right_render right_render || exit 1
arm long 104 509
echo "ARM_EXIT long $? $(date -Is)"
arm cross 333 -68
echo "ARM_EXIT cross $? $(date -Is)"
for tag in long cross; do
  [ -s "$TOP/$tag/compare.json" ] || printf '{"verdict": "DOES_NOT_RUN", "why": "the arm did not reach its comparison"}\n' \
    > "$TOP/$tag/compare.json"
done
step "$TOP/gate" "$TOP/logs" summary "$PYW" -I "$HERE/axis_tolerance.py" summary "$TOP/summary.json" \
  "$TOP/long/compare.json" "$TOP/cross/compare.json" --geometry "$TOP/long/geometry.json" "$TOP/cross/geometry.json"
cat "$TOP/summary.json"
