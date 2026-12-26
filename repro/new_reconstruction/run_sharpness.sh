#!/usr/bin/env bash
# After finding 158's verdict: is the gain sharpness alone? On PHerc. 0343P's 8 surfaces and every third of 0009B's 18,
# `ink_9um` reads the old layers made as sharp as the new (S), and the new made as soft as the old (B).
# Needs run.sh's new layers and training_data.py's old ones. A filtered stack is deleted once it is read.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${NEWCT_DATA:?set NEWCT_DATA to the data folder}
INK=${INK_PYTHON:?set INK_PYTHON to the ink-detection environment}
OUT=$DATA/sharpness
mkdir -p "$OUT/S" "$OUT/B" "$DATA/tmp"
unset PYTHONPATH
NAMES=()
for f in "$DATA"/published/PHerc0343P/segments/*/; do NAMES+=("$(basename "$f")"); done
k=0
for f in "$DATA"/published/PHerc0009B/segments/*/; do [ $((k % 3)) -eq 0 ] && NAMES+=("$(basename "$f")"); k=$((k + 1)); done
pairs=()
for n in "${NAMES[@]}"; do
  until [ -d "$DATA/old_layers/$n.zarr" ]; do sleep 10; done
  pairs+=(--pair "$DATA/old_layers/$n.zarr" "$DATA/layers/$n.zarr")
done
cd "$DATA/tmp" || exit 1
[ -s "$OUT/filter.json" ] || PYTHONNOUSERSITE=1 "$INK" "$HERE/sharpness.py" measure "$OUT/filter.json" "${pairs[@]}" || exit 1
arm() {  # S|B NAME SOURCE [--undo]
  local map=$OUT/$1/$2.tif layers=$OUT/$1_$2.zarr
  [ -s "$map" ] && return 0
  rm -rf "$layers" "$layers.part"
  PYTHONNOUSERSITE=1 "$INK" "$HERE/sharpness.py" filter "$layers" "$3" --by "$OUT/filter.json" ${4:-} || return 1
  PYTHONNOUSERSITE=1 TMPDIR=$DATA/tmp "$INK" -m vesuvius.ink_detection.inference.infer "$layers" "$DATA/models/ink9um-s43-020000.pth" \
    "$map.part.tif" --overlap 0.5 --blend-mode hann --batch-size 8 --direction forward > "$DATA/logs/sharp_$1_$2.log" 2>&1 || return 1
  mv "$map.part.tif" "$map" && rm -r "$layers"
}
for n in "${NAMES[@]}"; do
  arm S "$n" "$DATA/old_layers/$n.zarr" || { echo "FAILED S $n"; exit 1; }
  arm B "$n" "$DATA/layers/$n.zarr" --undo || { echo "FAILED B $n"; exit 1; }
  echo "DONE $n $(date -Is)"
done
echo "ALL_DONE $(date -Is)"
