#!/usr/bin/env bash
# Finding 150: Reader V3 (MIT; finding 120's checkpoint) on finding 126's PHerc. 0358 band renders of the windings
# that carry the winners' letter zone (finding 149), both layer orders, at the two depths an 18-layer render holds.
#
# The call is finding 120's (run_reader_v3.sh): the same villa (pherc343_repro venv, villa 0fb38c45), checkpoint,
# flags and 17-layer window s..s+16 of the 66-layer frame with s = depth + 25. The band renders keep the frame's
# layers 24 to 41 only (run_render.sh, RENDER_SLICES=18), so zarr layer i is frame layer i + 24 and the window is
# --layer-start depth+1 --layer-end depth+18: depth -1 and 0 fit, depth +1 needs layer 42 and does not.
# Maps are named as finding 120 names them (frame layers): <wNNN_18>__reader_v3__L66s<s>{,_reverse}.tif.
#
# usage: run_reader_v3_band.sh OUT_DIR RENDERS_DIR CHECKPOINT wNNN...
set -u
OUT=${1:?usage: run_reader_v3_band.sh OUT_DIR RENDERS_DIR CHECKPOINT wNNN...}
RENDERS=${2:?}; CK=${3:?}; shift 3
B=${FL343_REPRO_DIR:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc343_repro}
DEPTHS="-1 0"
[ -s "$CK" ] || { echo "no checkpoint at $CK" >&2; exit 2; }
[ "$#" -gt 0 ] || { echo "no windings" >&2; exit 2; }
[ -e "$OUT" ] && { echo "$OUT exists: the maps are made once" >&2; exit 2; }
mkdir -p "$OUT/logs" "$OUT/tmp"
for W in "$@"; do
  [ -d "$RENDERS/${W}_18.zarr/0" ] || { echo "no 18-layer render for $W" >&2; exit 2; }
done
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 5 > "$OUT/logs/gpu.csv" &
SMI=$!
trap 'kill "$SMI" 2>/dev/null' EXIT
echo "V3_START $(date -Is) windings=$* depths=$DEPTHS"
t0=$(date +%s)
rc=0
for W in "$@"; do
  NAME=${W}_18
  T=$(mktemp -d "$OUT/tmp/$W.XXXXXX") || exit 2
  mkdir -p "$T/l0.zarr"
  echo '{"zarr_format": 2}' > "$T/l0.zarr/.zgroup"
  ln -s "$RENDERS/$NAME.zarr/0" "$T/l0.zarr/0"
  for d in $DEPTHS; do
    S=$(( d + 25 ))
    t1=$(date +%s)
    (cd "$T" && env -u PYTHONPATH PYTHONNOUSERSITE=1 TMPDIR="$T" "$B/venv/bin/python" \
        -m vesuvius.ink_detection.inference.infer "$T/l0.zarr" "$CK" "$T/out.tif" \
        --overlap 0.5 --blend-mode hann --batch-size "${VILLA_BATCH:-4}" --direction both \
        --layer-start "$(( d + 1 ))" --layer-end "$(( d + 18 ))") > "$OUT/logs/${W}_d$d.log" 2>&1 || rc=1
    if [ "$rc" -eq 0 ] && [ -s "$T/out.tif" ] && [ -s "$T/out_reverse.tif" ]; then
      mv -f "$T/out.tif" "$OUT/${NAME}__reader_v3__L66s${S}.tif"
      mv -f "$T/out_reverse.tif" "$OUT/${NAME}__reader_v3__L66s${S}_reverse.tif"
    else
      echo "$W depth $d: no output" >&2; rc=1
    fi
    printf '%s\t%s\t%s\t%s\n' "$W" "$d" "$(( $(date +%s) - t1 ))" "$rc" >> "$OUT/logs/timings.tsv"
    [ "$rc" -eq 0 ] || break
  done
  rm -r "$T"
  [ "$rc" -eq 0 ] || break
done
rmdir "$OUT/tmp" 2>/dev/null
PEAK=$(cut -d, -f2 "$OUT/logs/gpu.csv" | tr -dc '0-9\n' | sort -n | tail -1)
echo "V3_EXIT $rc $(date -Is) seconds=$(( $(date +%s) - t0 )) gpu_peak_mib_all_processes=${PEAK:-unknown}"
exit $rc
