#!/usr/bin/env bash
# Finding 160: PHerc. 1447's labelled windings read by Reader V5 as released (and by Reader V3 and ink_9um beside it), from
# the old volume and from the new. Registration: docs/preregistration/2026-12-25_reader_v5_on_1447.md.
#
#   run_labelled.sh read     every map; one that is there is not made again. Then the score, once.
#
# NEWCT_DATA   the data folder: p1447/layers/{old,new}/WINDING.npy (labelled.py), p1447/published, p1447/data, models/, reader_v5/
# INK_PYTHON   villa's ink-detection environment at 0fb38c45, for Reader V3 and ink_9um
# PYW          an environment with torch and OpenCV, for Reader V5 and the score
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${NEWCT_DATA:?set NEWCT_DATA to the data folder}
INK=${INK_PYTHON:?set INK_PYTHON to the ink-detection environment}
PYW=${PYW:-$(cd "$HERE/../.." && pwd)/.venv/bin/python}
B=$DATA/p1447
CODE=$(ls -d "$DATA"/reader_v5/code/*/src) || exit 1
declare -A MODEL=([ink9um]="$DATA/models/ink9um-s43-020000.pth" [reader_v3]="$DATA/models/reader-v3.pth")
[ "${1:-}" = read ] || { echo "usage: run_labelled.sh read" >&2; exit 2; }
[ -e "$B/run.json" ] && { echo "finding 160 is scored once" >&2; exit 2; }
mkdir -p "$B/maps/v5" "$B/maps/reader_v3" "$B/maps/ink9um" "$B/logs" "$B/tmp"
unset PYTHONPATH

v5() {  # OUT_NAME LAYERS [--reverse]
  local out=$B/maps/v5/$1.npy
  [ -s "$out" ] && return 0
  "$PYW" "$HERE/read_v5.py" "$CODE" "$DATA/reader_v5/weights/reader-v5.pt" "$2" "$out" ${3:+"$3"} > "$B/logs/v5_$1.log" 2>&1 \
    || { echo "FAILED v5 $1"; return 1; }
  tail -1 "$B/logs/v5_$1.log"
}
villa() {  # READER ARM WINDING: villa's own settings for its published maps
  local out=$B/maps/$1/$2_$3.npy pack=$B/tmp/$2_$3.zarr
  [ -s "$out" ] && return 0
  [ -d "$pack" ] || "$PYW" "$HERE/pack_layers.py" "$B/layers/$2/$3.npy" "$pack" > "$B/logs/pack_$2_$3.log" 2>&1 || { echo "FAILED pack $2 $3"; return 1; }
  (cd "$B/tmp" && PYTHONNOUSERSITE=1 TMPDIR="$B/tmp" "$INK" -m vesuvius.ink_detection.inference.infer "$pack" "${MODEL[$1]}" "$B/tmp/$1_$2_$3.tif" \
    --overlap 0.5 --blend-mode hann --batch-size 8 --direction forward) > "$B/logs/$1_$2_$3.log" 2>&1 || { echo "FAILED $1 $2 $3"; return 1; }
  "$PYW" -c 'import sys,numpy,tifffile; numpy.save(sys.argv[2], tifffile.imread(sys.argv[1]))' "$B/tmp/$1_$2_$3.tif" "$out" && echo "read $1 $2 $3"
}

for w in w058 w060; do v5 "published_$w" "$B/published/$w.npy" --reverse || exit 1; done
for a in old new; do for w in w058 w060; do v5 "${a}_$w" "$B/layers/$a/$w.npy" || exit 1; done; done
for r in reader_v3 ink9um; do for a in old new; do for w in w058 w060; do villa "$r" "$a" "$w" || exit 1; done; done; done
"$PYW" "$HERE/compare_labelled.py" "$DATA" "$B/run.json" --reader v5 --reader reader_v3 --reader ink9um > "$B/logs/compare.log" 2>&1 \
  || { echo "FAILED compare"; exit 1; }
echo "ALL_DONE $(date -Is)"
