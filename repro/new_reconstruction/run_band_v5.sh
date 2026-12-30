#!/usr/bin/env bash
# Finding 163: one band's kept windings read again by Reader V5, from villa's new reconstruction.
# Registration: docs/preregistration/2026-12-28_band_reads_v5.md.
#
#   run_band_v5.sh PHerc0125 [PHerc0191 ...]     one scroll after the other; what is already made is not made again
#
# Per scroll: the placement check, the reading of every winding in both layer orders, the two pages, the glyph network's
# ranking of both, and the record; then the raw maps are removed. A scroll whose placement check misses its line is not
# read; the next one goes on.
#
# NEWCT_DATA   the data folder: harmos/, reader_v5/, env/ (Python with vc-delta3d, for the drawing)
# FL_ROOT      the band reads' folder: pherc0125_band/ and the others, triage_inputs/gA.pt
# PYW          an environment with torch, OpenCV and zarr
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
DATA=${NEWCT_DATA:?set NEWCT_DATA to the data folder}
FL=${FL_ROOT:?set FL_ROOT to the band reads folder}
PYW=${PYW:-$ROOT/.venv/bin/python}
PYD=${PYD:-$DATA/env/bin/python}
HARMOS=$(ls -d "$DATA"/harmos/vctomo-align-*) || exit 1
CODE=$(ls -d "$DATA"/reader_v5/code/*/src) || exit 1
export NUMPY_MADVISE_HUGEPAGE=0 OMP_NUM_THREADS=${OMP_NUM_THREADS:-1} MPLBACKEND=Agg
unset PYTHONPATH

pages() {  # SCROLL BAND OUT: the reading order's pages, the glyph scores of both orders, the record
  local scroll=$1 b=$2 o=$3 old=$2/work/studio_fulldense order near=()
  case "$scroll" in PHerc0191|PHerc0257) near=(--near-axis 1000) ;; esac  # their scroll axis is an estimate (finding 141)
  if [ ! -e "$o/reading/summary/index.html" ]; then
    rm -rf "$o/reading/summary"
    "$PYW" -I "$ROOT/repro/first_letters/eligible_band/studio_band.py" summarise "$o/reading/summary" "$o/reading/maps" "$o/sheet" || return 1
    "$PYW" -I "$ROOT/repro/first_letters/eligible_band/band_index.py" "$o/reading/summary" --finals "$b/work/final_fulldense" \
      --umbilicus "$b/dataset/umbilicus.json" --top-to-bottom false --left-handed false --quality "$b/work/quality_full.json" \
      --geometry "$old/geometry.json" "$old/trust_masks" "${near[@]}" || return 1
    sed -i 's/<title>Studio band read/<title>Reader V5 band read, new volume/; s/<p>Studio probability/<p>Reader V5 probability, new volume/' \
      "$o/reading/summary/index.html"
  fi
  for order in reading reversed; do
    [ -s "$o/$order/glyph.json" ] || "$PYW" -I "$ROOT/repro/first_letters/triage/glyph.py" score "$o/$order/glyph.json" "$o/$order/maps" \
      "$o/sheet" "$o/windings.txt" --slices 2 --weights "$FL/triage_inputs/gA.pt" --um 9.362 --no-rows || return 1
  done
  "$PYW" -I "$ROOT/repro/first_letters/triage/look_first.py" "$o/reading/summary" "$o/reading/glyph.json" || return 1
  [ -s "$o/record.json" ] || "$PYW" "$HERE/band_v5_record.py" "$o" "$old" || return 1
}

bad=0
for scroll in "$@"; do
  b=$FL/pherc${scroll#PHerc}_band o=$FL/pherc${scroll#PHerc}_band/work/v5_new_volume
  [ -s "$o/record.json" ] && { echo "ALREADY $scroll"; continue; }
  free=$(df -B1G --output=avail "$FL" | tail -1 | tr -dc '0-9')
  [ "$free" -ge "${MIN_FREE_GB:-35}" ] || { echo "NO_ROOM $scroll: $free GB free"; bad=1; continue; }
  mkdir -p "$o/logs" "$o/cache"
  echo "START $scroll $(date -Is)"
  if [ ! -s "$o/place.json" ]; then
    "$PYD" "$HERE/band_v5.py" place "$b" "$scroll" "$o/place.json" --harmos "$HARMOS" --cache "$o/cache" > "$o/logs/place.log" 2>&1 \
      || { echo "FAILED place $scroll"; bad=1; continue; }
  fi
  "$PYW" "$HERE/band_v5_record.py" --placed "$o/place.json" || { echo "NOT_PLACED $scroll: not read"; bad=1; continue; }
  "$PYD" "$HERE/band_v5.py" draw "$b" "$scroll" "$o" --harmos "$HARMOS" --cache "$o/cache" >> "$o/logs/draw.log" 2>&1 &
  drawer=$!
  until [ -s "$o/windings.txt" ] || ! kill -0 "$drawer" 2>/dev/null; do sleep 1; done
  "$PYW" "$HERE/band_v5.py" read "$o" "$CODE" "$DATA/reader_v5/weights/reader-v5.pt" --batch 2 >> "$o/logs/read.log" 2>&1
  rc=$?
  [ "$rc" = 0 ] || kill "$drawer" 2>/dev/null
  wait "$drawer"; drawn=$?
  [ "$rc" = 0 ] && [ "$drawn" = 0 ] || { echo "FAILED read $scroll (read $rc, draw $drawn): run again to go on"; bad=1; continue; }
  pages "$scroll" "$b" "$o" >> "$o/logs/pages.log" 2>&1 || { echo "FAILED pages $scroll"; bad=1; continue; }
  # the pages keep the reading order's maps at 8 bits (summary/images); the raw maps of four scrolls do not fit the disk
  [ -s "$o/record.json" ] && [ -s "$o/reading/summary/look_first.html" ] && rm -f "$o"/reading/maps/w???.npy "$o"/reversed/maps/w???.npy
  echo "DONE $scroll $(date -Is)"
done
echo "ALL_DONE bad=$bad $(date -Is)"
exit $bad
