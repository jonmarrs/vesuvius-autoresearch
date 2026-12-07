#!/usr/bin/env bash
# Finding 143's teacher: Reader V3 on a band's 18-layer renders, as finding 120 ran it
# (repro/first_letters/pherc0211_control/run_reader_v3.sh): the PHerc. 343 recipe's venv (villa 0fb38c45),
# villa's flat inference, overlap 0.5, Hann blending, batch 4, both layer orders, at depth 0: layers 25 to 41 of
# the 66-layer frame, which are layers 1 to 17 of an 18-layer render (render_frame.py). Writes
# OUT/<winding>__reader_v3.tif and OUT/<winding>__reader_v3_reverse.tif (the reading side, finding 120).
# The maps stay on this machine.
#
# usage: run_teacher.sh WINDINGS.txt OUT_DIR
set -u
. "$(dirname "$0")/env.sh"
LIST=${1:?usage: run_teacher.sh WINDINGS.txt OUT_DIR}; OUT=${2:?usage: run_teacher.sh WINDINGS.txt OUT_DIR}
B=$FL/pherc343_repro
CK=$FL/pherc0211_control/inputs/reader_v3/reader-v3.pth
CK_SHA=ea405417450abd8ace1b8ff79ebce3adb646c5e48ab95da46844d77efe984d8a
echo "$CK_SHA  $CK" | sha256sum -c --quiet - || { echo "reader-v3.pth differs from finding 120's" >&2; exit 2; }
RENDERS=$BAND/work/render_fulldense
LAYER_START=1; LAYER_END=18  # 18-layer render index; end exclusive: frame layers 25..41
mkdir -p "$OUT/logs" "$INK3D/tmp"
echo "TEACHER_START $(date -Is) $(wc -l < "$LIST") windings"
t0=$(date +%s)
rc=0
while read -r W; do
  [ -n "$W" ] || continue
  if [ -s "$OUT/${W}__reader_v3_reverse.tif" ]; then continue; fi
  R=$(ls -d "$RENDERS/${W}"_18.zarr 2>/dev/null)
  [ -d "$R/0" ] || { echo "no 18-layer render of $W" >&2; rc=1; break; }
  T=$(mktemp -d "$INK3D/tmp/teacher.XXXXXX")
  mkdir -p "$T/l0.zarr"
  echo '{"zarr_format": 2}' > "$T/l0.zarr/.zgroup"
  ln -s "$R/0" "$T/l0.zarr/0"
  t1=$(date +%s)
  # The loop's training process can hold most of the GPU in PyTorch's cache, which only that process can release;
  # a winding that runs out of GPU memory is retried after a minute (at most 90 times), with the same command.
  for attempt in $(seq 1 90); do
    rm -f "$T/out.tif" "$T/out_reverse.tif"
    (cd "$T" && env -u PYTHONPATH PYTHONNOUSERSITE=1 TMPDIR="$T" "$B/venv/bin/python" \
        -m vesuvius.ink_detection.inference.infer "$T/l0.zarr" "$CK" "$T/out.tif" \
        --overlap 0.5 --blend-mode hann --batch-size 4 --direction both \
        --layer-start "$LAYER_START" --layer-end "$LAYER_END") > "$OUT/logs/$W.log" 2>&1
    grep -q 'OutOfMemoryError' "$OUT/logs/$W.log" || break
    echo "$W: out of GPU memory (attempt $attempt), retrying in 60 s" >> "$OUT/logs/oom.log"
    sleep 60
  done
  if [ -s "$T/out.tif" ] && [ -s "$T/out_reverse.tif" ]; then
    mv -f "$T/out.tif" "$OUT/${W}__reader_v3.tif"
    mv -f "$T/out_reverse.tif" "$OUT/${W}__reader_v3_reverse.tif"
    printf '%s\t%s\n' "$W" "$(( $(date +%s) - t1 ))" >> "$OUT/logs/timings.tsv"
  else
    echo "$W: no output (see $OUT/logs/$W.log)" >&2; rc=1
  fi
  rm -rf "$T"
  [ "$rc" -eq 0 ] || break
done < "$LIST"
echo "TEACHER_EXIT $rc $(( $(date +%s) - t0 ))s $(date -Is)"
exit $rc
