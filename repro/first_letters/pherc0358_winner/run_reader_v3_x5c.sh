#!/usr/bin/env bash
# Finding 151: Reader V3 (MIT; finding 120's checkpoint) on our 24-layer render of X5c, both layer orders, depths -4
# to 3. The call is finding 150's (run_reader_v3_band.sh): the same villa (pherc343_repro venv, villa 0fb38c45),
# flags and 17-layer window s..s+16 of the 66-layer frame with s = depth + 25. This render keeps the frame's layers
# 21 to 44, so zarr layer i is frame layer i + 21 and the window is --layer-start depth+4 --layer-end depth+21.
# Maps: X5c_24__reader_v3__L66s<s>{,_reverse}.tif.
#
# usage: run_reader_v3_x5c.sh OUT_DIR RENDER_ZARR CHECKPOINT
set -u
OUT=${1:?usage: run_reader_v3_x5c.sh OUT_DIR RENDER_ZARR CHECKPOINT}
RENDER=${2:?}; CK=${3:?}
B=${FL343_REPRO_DIR:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc343_repro}
[ -s "$CK" ] || { echo "no checkpoint at $CK" >&2; exit 2; }
[ -d "$RENDER/0" ] || { echo "no render at $RENDER" >&2; exit 2; }
[ -e "$OUT" ] && { echo "$OUT exists: the maps are made once" >&2; exit 2; }
mkdir -p "$OUT/logs"
T=$(mktemp -d "$OUT/tmp.XXXXXX") || exit 2
mkdir -p "$T/l0.zarr"
echo '{"zarr_format": 2}' > "$T/l0.zarr/.zgroup"
ln -s "$RENDER/0" "$T/l0.zarr/0"
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 5 > "$OUT/logs/gpu.csv" &
SMI=$!
trap 'kill "$SMI" 2>/dev/null' EXIT
echo "V3_START $(date -Is) depths=-4..3"
t0=$(date +%s)
rc=0
for d in -4 -3 -2 -1 0 1 2 3; do
  S=$(( d + 25 ))
  t1=$(date +%s)
  (cd "$T" && env -u PYTHONPATH PYTHONNOUSERSITE=1 TMPDIR="$T" "$B/venv/bin/python" \
      -m vesuvius.ink_detection.inference.infer "$T/l0.zarr" "$CK" "$T/out.tif" \
      --overlap 0.5 --blend-mode hann --batch-size "${VILLA_BATCH:-4}" --direction both \
      --layer-start "$(( d + 4 ))" --layer-end "$(( d + 21 ))") > "$OUT/logs/d$d.log" 2>&1 || rc=1
  if [ "$rc" -eq 0 ] && [ -s "$T/out.tif" ] && [ -s "$T/out_reverse.tif" ]; then
    mv -f "$T/out.tif" "$OUT/X5c_24__reader_v3__L66s${S}.tif"
    mv -f "$T/out_reverse.tif" "$OUT/X5c_24__reader_v3__L66s${S}_reverse.tif"
  else
    echo "depth $d: no output" >&2; rc=1
  fi
  printf '%s\t%s\t%s\n' "$d" "$(( $(date +%s) - t1 ))" "$rc" >> "$OUT/logs/timings.tsv"
  [ "$rc" -eq 0 ] || break
done
rm -r "$T"
PEAK=$(cut -d, -f2 "$OUT/logs/gpu.csv" | tr -dc '0-9\n' | sort -n | tail -1)
echo "V3_EXIT $rc $(date -Is) seconds=$(( $(date +%s) - t0 )) gpu_peak_mib_all_processes=${PEAK:-unknown}"
exit $rc
