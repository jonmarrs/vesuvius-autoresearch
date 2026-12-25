#!/usr/bin/env bash
# Finding 157: the edge-following surfaces of finding 119's windings w033 to w036, read at the place where PHerc.
# 211's First Letters prize was won. Registration: docs/preregistration/2026-12-25_first_letters_0211_face_following.md.
#
#   run_0211.sh surfaces  before the registration, and blind to the answer: sample, cuts, follow, export, offset,
#                         the controls' surfaces, and `before` (our own arm's score and the winner's surface's)
#   run_0211.sh read      the registered run, once, each step only if the one before exited 0: check, flatten, orient,
#                         render, planes, infer, compare
# Runs beside the training loop: Studio at batch 8 (4.6 GB of GPU memory). Its weights and outputs (CC BY-NC 4.0) and
# every surface, render and map stay on this machine.
# The cut's environment: uv venv --python 3.11 $FL_ROOT/face_follow_env, then PyMaxflow==1.3.2 and numpy==2.4.6 in it.
set -u
export FL_SCROLL=PHerc0211 FL_BAND=z7650 FL_Z_BEGIN=7650 FL_Z_END=9150
HERE=$(cd "$(dirname "$0")" && pwd)
CONTROL=$(cd "$HERE/../pherc0211_control" && pwd)
BAND=$(cd "$HERE/../eligible_band" && pwd)
. "$CONTROL/env.sh"
PYW=${PYW:-$(cd "$HERE/../../.." && pwd)/.venv/bin/python}
CUT=${FL_CUT_PYTHON:-$FL_ROOT/face_follow_env/bin/python}  # PyMaxflow 1.3.2, numpy 2.4.6
STUDIO=$C/work/studio_env/bin/python
WEIGHTS=$C/inputs/studio/studio-softloss-20261023-ema.safetensors
CODE=$WINNER/v9/inference
W_SHA=96b326286e38de99047f7cab36170c53749a18d5f43e5fde0c7c20f2980b0e90
CODE_SHA=09752cf7aa0b682c6ca9a46e41bf1f9f279e30d74d35eaab8fc0311504223ec0
OUT=$FL_ROOT/pherc0211_face_follow_f157
ARM=facefollow
WINDINGS=(w033 w034 w035 w036)
CONTROL_OF=w035
CT0=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0211/volumes/$CT_NAME/0
mkdir -p "$OUT/logs" "$OUT/gate" "$OUT/profiles" "$OUT/surfaces"
unset PYTHONPATH

step() {  # NAME COMMAND...: run, record the gate, stop on failure
  local name=$1 t0 rc
  shift
  t0=$(date +%s)
  echo "STEP_START $name $(date -Is)"
  "$@" > "$OUT/logs/$name.log" 2>&1
  rc=$?
  printf '{"exit": %d, "seconds": %d}\n' "$rc" "$(( $(date +%s) - t0 ))" > "$OUT/gate/$name.json"
  echo "STEP_EXIT $name $rc $(date -Is)"
  [ "$rc" -eq 0 ] || exit "$rc"
}

REFERENCE=(--winner-mesh "$SEG" --winner-maps "$MAPS" --winner-render "$RENDER"
  --studio "$WINNER/download/v9_studiosoft_probability_f32.tif" --studio-mask "$WINNER/v9/studiosoft-mask.png"
  --ours-render-map "$C/work/studio_e2e/maps/v9.npy"
  --ours "$R/work/final_e2e" "$R/work/render_e2e_f141right" "$C/work/studio_e2e/maps" - "$C/work/axis_tolerance/right_windings.txt")

sample() {
  local w meshes
  meshes=$(fit_meshes full) || return 1
  for w in "${WINDINGS[@]}"; do
    [ -s "$OUT/profiles/$w.npz" ] && continue
    "$PYW" -I "$HERE/face_follow.py" sample "$OUT/profiles/$w.npz" "$meshes/$w" --umbilicus "$R/dataset/umbilicus.json" \
      --ct-url "$CT0" --ct-shape 19416 7948 7948 --ct-cache "$OUT/ct_l0" --z "$Z_BEGIN" "$Z_END" || return 1
  done
}
cuts() {
  local w files=()
  [ -s "$OUT/cuts.json" ] && return 0
  for w in "${WINDINGS[@]}"; do files+=("$OUT/profiles/$w.npz"); done
  "$PYW" -I "$HERE/face_follow.py" cuts "$OUT/cuts.json" "${files[@]}"
}
cut_levels() { "$PYW" -I -c 'import json, sys; d = json.load(open(sys.argv[1])); print("--air", d["air"], "--papyrus", d["papyrus"])' "$OUT/cuts.json"; }
follow() {  # NAME WINDING [CONTROL OPTIONS...]
  local name=$1 w=$2 levels
  shift 2
  levels=$(cut_levels) || return 1
  # shellcheck disable=SC2086
  "$CUT" -I "$HERE/face_follow.py" follow "$OUT/surfaces/$name.npz" "$OUT/profiles/$w.npz" $levels "$@"
}
export_all() {
  local w
  mkdir -p "$R/work/snap_$ARM"
  for w in "${WINDINGS[@]}"; do
    "$PYW" -I "$HERE/face_follow.py" export "$R/work/snap_$ARM/$w" "$OUT/surfaces/$w.npz" || return 1
  done
}
offset() {
  local w pairs=()
  for w in "${WINDINGS[@]}"; do pairs+=(--pair "$OUT/surfaces/$w.npz" "$R/work/snap_e2e/$w"); done
  "$PYW" -I "$HERE/face_follow.py" offset "$OUT/offset.json" "${pairs[@]}"
}
before() { [ -s "$OUT/before.json" ] || "$PYW" -I "$HERE/compare_0211.py" before "$OUT/before.json" "${REFERENCE[@]}"; }

check() {
  printf '%s  %s\n%s  %s\n' "$W_SHA" "$WEIGHTS" "$CODE_SHA" "$CODE/inference.py" | sha256sum -c || return 1
  (cd "$OUT/surfaces" && sha256sum -c "$OUT/SURFACES.sha256")
}
flatten() { local w; for w in "${WINDINGS[@]}"; do bash "$BAND/run_flatten.sh" "$ARM" "$w" || return 1; done; }
orient() {
  local w finals=()
  for w in "${WINDINGS[@]}"; do finals+=("$R/work/final_$ARM/$w.tifxyz"); done
  "$PYW" -I "$CONTROL/end_to_end.py" orient "$OUT/orient.json" "$SEG" "${finals[@]}"
}
render() {
  local w how
  for w in "${WINDINGS[@]}"; do
    how=$("$PYW" -I -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2] + ".tifxyz"]["render"])' "$OUT/orient.json" "$w") || return 1
    case "$how" in
      flip) bash "$BAND/run_render.sh" "$ARM" "$w" flip || return 1 ;;
      keep) bash "$BAND/run_render.sh" "$ARM" "$w" || return 1 ;;
      *) echo "no orientation for $w" >&2; return 2 ;;
    esac
  done
}
planes() {
  local w
  mkdir -p "$OUT/planes"
  for w in "${WINDINGS[@]}"; do
    "$PYW" -I "$CONTROL/studio_e2e.py" planes "$R/work/render_$ARM/${w}_66.zarr" "$OUT/planes/$w.npy" || return 1
    "$PYW" -I "$CONTROL/studio_e2e.py" planes "$R/work/render_$ARM/${w}_66.zarr" "$OUT/planes/${w}_reversed.npy" --reverse || return 1
  done
}
infer() {
  local w n
  mkdir -p "$OUT/maps"
  for w in "${WINDINGS[@]}"; do
    for n in "$w" "${w}_reversed"; do
      echo "infer $n $(date -Is)"
      (cd "$CODE" && PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 "$STUDIO" inference.py --input "$OUT/planes/$n.npy" \
        --output "$OUT/maps/$n.npy" --checkpoint "$WEIGHTS" --stride 64 --blend hann --batch-size 8) || return 1
    done
  done
}
compare() {
  "$PYW" -I "$HERE/compare_0211.py" run "$OUT/run.json" "${REFERENCE[@]}" --before "$OUT/before.json" --images "$OUT/images" \
    --new "$R/work/final_$ARM" "$R/work/render_$ARM" "$OUT/maps" "$OUT/orient.json" "$C/work/axis_tolerance/right_windings.txt"
}

case "${1:-}" in
  surfaces)
    [ -e "$OUT/SURFACES.sha256" ] && { echo "the surfaces are made" >&2; exit 2; }
    step sample sample
    step cuts cuts
    for w in "${WINDINGS[@]}"; do step "follow_$w" follow "$w" "$w"; done
    (cd "$OUT/surfaces" && sha256sum "${WINDINGS[@]/%/.npz}") > "$OUT/SURFACES.sha256"
    step export export_all
    step offset offset
    step before before
    step control_outer follow control_outer "$CONTROL_OF" --outer
    step control_plus8 follow control_plus8 "$CONTROL_OF" --start 8
    step control_minus8 follow control_minus8 "$CONTROL_OF" --start -8
    ;;
  read)
    [ -e "$OUT/run.json" ] || [ -e "$R/work/flatten_$ARM" ] && { echo "finding 157 is read once" >&2; exit 2; }
    step check check
    step flatten flatten
    step orient orient
    step render render
    step planes planes
    step infer infer
    step compare compare
    ;;
  *) echo "usage: run_0211.sh surfaces | read" >&2; exit 2 ;;
esac
echo "DONE $1 $(date -Is)"
