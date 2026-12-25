#!/usr/bin/env bash
# Finding 158: villa's reconstructions of December 2026 against the first ones, read by the same two ink models on the
# same 26 published surfaces. Registration: docs/preregistration/2026-12-25_new_reconstruction_ink.md.
#
#   run.sh read   the registered run, once: for each surface, draw its layers from the new volume, read them with both
#                 models, keep the maps; then compare. A step that already has its output is not repeated.
#
# DATA holds villa's published maps and meshes (published/), the fitted mappings (align/), the models and `before.json`.
#   $DATA/env        python 3.12 with env_requirements.txt (vc-delta3d 0.3.2), to decode the new volume
#   $INK_PYTHON      villa's ink-detection environment at 0fb38c45, as finding 113 used it
# The new layers of all 26 surfaces are kept (about 10 GB, compressed); drawing stops if less than 15 GB would be free.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${NEWCT_DATA:?set NEWCT_DATA to the data folder}
INK=${INK_PYTHON:?set INK_PYTHON to the ink-detection environment}
PYW=${PYW:-$(cd "$HERE/../.." && pwd)/.venv/bin/python}
declare -A MODEL=([ink9um]="$DATA/models/ink9um-s43-020000.pth" [reader_v3]="$DATA/models/reader-v3.pth")
declare -A SHA=([ink9um]=b89b2ebcf49d71712c6c38631eec2306966c1602e80aa6f32a1d6123b0bdf1c9
  [reader_v3]=ea405417450abd8ace1b8ff79ebce3adb646c5e48ab95da46844d77efe984d8a)
mkdir -p "$DATA/logs" "$DATA/layers" "$DATA/maps/ink9um" "$DATA/maps/reader_v3" "$DATA/tmp"
unset PYTHONPATH

read_one() {  # LAYERS.zarr READER OUT.tif: villa's own settings for its published maps
  (cd "$DATA/tmp" && PYTHONNOUSERSITE=1 TMPDIR="$DATA/tmp" "$INK" -m vesuvius.ink_detection.inference.infer \
    "$1" "${MODEL[$2]}" "$3.part.tif" --overlap 0.5 --blend-mode hann --batch-size 8 --direction forward) && mv "$3.part.tif" "$3"
}

[ "${1:-}" = read ] || { echo "usage: run.sh read" >&2; exit 2; }
[ -e "$DATA/run.json" ] && { echo "finding 158 is read once" >&2; exit 2; }
for r in ink9um reader_v3; do echo "${SHA[$r]}  ${MODEL[$r]}" | sha256sum -c --quiet || exit 1; done
(cd "$DATA" && sha256sum -c --quiet REGISTERED.sha256) || { echo "a registered file has changed"; exit 1; }
SURFACES=()  # SCROLL/SURFACE, the small piece first
for folder in "$DATA"/published/PHerc0343P/segments/*/ "$DATA"/published/PHerc0009B/segments/*/; do
  SURFACES+=("$(basename "$(dirname "$(dirname "$folder")")")/$(basename "$folder")")
done
have_maps() { [ -s "$DATA/maps/ink9um/$1.tif" ] && [ -s "$DATA/maps/reader_v3/$1.tif" ]; }

draw_all() {  # ahead of the reading, so that the network and the GPU work at the same time
  local s name
  for s in "${SURFACES[@]}"; do
    name=${s#*/}
    [ -d "$DATA/layers/$name.zarr" ] && continue
    [ "$(df --output=avail -B1G "$DATA" | tail -1)" -ge 15 ] || { echo "disk"; touch "$DATA/layers/FAILED"; return 1; }
    "$DATA/env/bin/python" "$HERE/render.py" "${s%%/*}" "$name" "$DATA/layers/$name.zarr" --data "$DATA" \
      --align "$DATA/align/${s%%/*}.json" > "$DATA/logs/render_$name.log" 2>&1 || { touch "$DATA/layers/FAILED"; return 1; }
  done
}

# what an interrupted run left half drawn
find "$DATA/layers" -mindepth 1 -maxdepth 1 \( -name '*.zarr.part' -o -name FAILED \) -exec rm -r {} +
draw_all &
DRAW=$!
trap 'kill "$DRAW" 2>/dev/null' EXIT
for s in "${SURFACES[@]}"; do
  name=${s#*/}
  have_maps "$name" && continue
  layers=$DATA/layers/$name.zarr
  until [ -d "$layers" ]; do
    [ -e "$DATA/layers/FAILED" ] && { echo "FAILED to draw a surface, see logs/render_*"; exit 1; }
    kill -0 "$DRAW" 2>/dev/null || [ -d "$layers" ] || { echo "the drawing stopped before $name"; exit 1; }
    sleep 5
  done
  for r in ink9um reader_v3; do
    [ -s "$DATA/maps/$r/$name.tif" ] && continue
    read_one "$layers" "$r" "$DATA/maps/$r/$name.tif" > "$DATA/logs/${r}_$name.log" 2>&1 || { echo "FAILED $r $name"; exit 1; }
  done
  echo "DONE $s $(date -Is)"
done
"$PYW" -I "$HERE/compare.py" run "$DATA/run.json" --data "$DATA" --maps "$DATA/maps" --align "$DATA/align" --before "$DATA/before.json" \
  > "$DATA/logs/compare.log" 2>&1 || { echo "FAILED compare"; exit 1; }
echo "ALL_DONE $(date -Is)"
