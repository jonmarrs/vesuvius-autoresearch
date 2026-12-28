#!/usr/bin/env bash
# Finding 162: Studio reads PHerc. 1447's labelled windings, then it is scored against Reader V5's maps of finding 160.
# Registration: docs/preregistration/2026-12-28_studio_vs_reader_v5.md.
#
#   NEWCT_DATA     the data folder of finding 160 (p1447/layers, p1447/data, p1447/maps/v5)
#   STUDIO_CODE    the winner's v9/inference folder;  STUDIO_WEIGHTS  studio-softloss-20261023-ema.safetensors
#   STUDIO_PYTHON  finding 123's environment;  PYW  an environment with NumPy, SciPy and OpenCV
#   BATCH          8 by default, about a third of the card, so that it can share it
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
: "${NEWCT_DATA:?}" "${STUDIO_CODE:?}" "${STUDIO_WEIGHTS:?}" "${STUDIO_PYTHON:?}" "${PYW:?}"
OUT=$NEWCT_DATA/p1447/studio
[ -e "$OUT/score.json" ] && { echo "finding 162 is scored once" >&2; exit 2; }
mkdir -p "$OUT/maps"
printf '%s  %s\n' 96b326286e38de99047f7cab36170c53749a18d5f43e5fde0c7c20f2980b0e90 "$STUDIO_WEIGHTS" \
  09752cf7aa0b682c6ca9a46e41bf1f9f279e30d74d35eaab8fc0311504223ec0 "$STUDIO_CODE/inference.py" | sha256sum -c
[ -d "$OUT/planes" ] || "$PYW" "$HERE/studio_1447.py" planes "$NEWCT_DATA" "$OUT/planes"
for input in "$OUT"/planes/*.npy; do
  name=$(basename "$input" .npy)
  [ -s "$OUT/maps/$name.npy" ] && continue
  rm -f "$OUT/part.npy"  # an interrupted reading of ours
  (cd "$STUDIO_CODE" && env -u PYTHONPATH PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 "$STUDIO_PYTHON" inference.py --input "$input" \
    --output "$OUT/part.npy" --checkpoint "$STUDIO_WEIGHTS" --stride 64 --blend hann --batch-size "${BATCH:-8}")
  mv "$OUT/part.npy" "$OUT/maps/$name.npy"
  echo "READ $name $(date -Is)"
done
"$PYW" "$HERE/studio_1447.py" score "$NEWCT_DATA" "$OUT/maps" "$OUT/score.json"
echo "ALL_DONE $(date -Is)"
