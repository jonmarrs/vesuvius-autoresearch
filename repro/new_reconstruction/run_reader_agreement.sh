#!/usr/bin/env bash
# Finding 165: PHerc. 358's band read by Reader V5 as findings 163 and 164 read theirs, then its agreement with Studio.
# Registration: docs/preregistration/2026-12-30_reader_agreement_0358.md.
#
#   run_reader_agreement.sh      what is already made is not made again
#
# NEWCT_DATA, FL_ROOT, PYW, PYD: as in run_band_v5.sh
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
S=PHerc0358 B=$FL/pherc0358_band PLACE=$FL/pherc0358_winner_f149/studio_vs_winners_place.json
O=$B/work/v5_new_volume
[ -s "$O/verdict.json" ] && { echo "ALREADY $S"; exit 0; }
free=$(df -B1G --output=avail "$FL" | tail -1 | tr -dc '0-9')
[ "$free" -ge "${MIN_FREE_GB:-25}" ] || { echo "NO_ROOM: $free GB free"; exit 1; }
mkdir -p "$O/logs" "$O/cache"
echo "START $S $(date -Is)"
if [ ! -s "$O/place.json" ]; then
  "$PYD" "$HERE/band_v5.py" place "$B" $S "$O/place.json" --harmos "$HARMOS" --cache "$O/cache" > "$O/logs/place.log" 2>&1 \
    || { echo "FAILED place"; exit 1; }
fi
"$PYW" "$HERE/band_v5_record.py" --placed "$O/place.json" || { echo "NOT_PLACED: not read"; exit 1; }
"$PYD" "$HERE/band_v5.py" draw "$B" $S "$O" --harmos "$HARMOS" --cache "$O/cache" >> "$O/logs/draw.log" 2>&1 &
drawer=$!
until [ -s "$O/windings.txt" ] || ! kill -0 "$drawer" 2>/dev/null; do sleep 1; done
"$PYW" "$HERE/band_v5.py" read "$O" "$CODE" "$DATA/reader_v5/weights/reader-v5.pt" --batch 2 >> "$O/logs/read.log" 2>&1
rc=$?
[ "$rc" = 0 ] || kill "$drawer" 2>/dev/null
wait "$drawer"; drawn=$?
[ "$rc" = 0 ] && [ "$drawn" = 0 ] || { echo "FAILED read (read $rc, draw $drawn): run again to go on"; exit 1; }
for order in reading reversed; do
  [ -s "$O/$order/glyph.json" ] || "$PYW" -I "$ROOT/repro/first_letters/triage/glyph.py" score "$O/$order/glyph.json" "$O/$order/maps" \
    "$O/sheet" "$O/windings.txt" --slices 2 --weights "$FL/triage_inputs/gA.pt" --um 9.362 --no-rows >> "$O/logs/glyph.log" 2>&1 \
    || { echo "FAILED glyph $order"; exit 1; }
done
mkdir -p "$O/studio" && ln -sfn "$B/work/studio_fulldense/maps" "$O/studio/maps" && ln -sfn "$B/work/studio_fulldense/glyph.json" "$O/studio/glyph.json"
[ -s "$O/record.json" ] || "$PYW" "$HERE/band_v5_record.py" "$O" "$O/studio" >> "$O/logs/record.log" 2>&1 || { echo "FAILED record"; exit 1; }
[ -s "$O/agreement.json" ] || "$PYW" "$HERE/reader_agreement.py" measure "$O" "$O/agreement.json" >> "$O/logs/agreement.log" 2>&1 || { echo "FAILED agreement"; exit 1; }
"$PYW" "$HERE/reader_agreement.py" judge "$O" "$PLACE" "$O/agreement.json" > "$O/verdict.part" 2>> "$O/logs/agreement.log" || { echo "FAILED verdict"; exit 1; }
mv "$O/verdict.part" "$O/verdict.json"
echo "DONE $S $(date -Is)"
