#!/usr/bin/env bash
# Finding 151: our render of the winners' PHerc. 0358 surface X5c, with the image, volume and settings of the band
# renders (eligible_band/run_render.sh), CT streamed from the public open-data bucket into a cache under O.
# 24 layers: layers 21 to 44 of the 66-layer frame (render_frame.py), so Reader V3's window fits at depths -4 to 3.
# `flip` or `keep` is the geometry's answer (v3_on_winner_surface.py before), never the ink's.
#
# usage: run_render_x5c.sh O X5C.tifxyz flip|keep
set -u
O=${1:?usage: run_render_x5c.sh O X5C.tifxyz flip|keep}
SEG=$(readlink -f "${2:?}")
FL_SCROLL=PHerc0358 . "$(dirname "$0")/../eligible_band/env.sh"
case "${3:?}" in
  flip) FLIP=(--flip-normals) ;;
  keep) FLIP=() ;;
  *) echo "the third argument is flip or keep, not '$3'" >&2; exit 2 ;;
esac
OUT=$O/render/X5c_24.zarr
[ -f "$SEG/x.tif" ] || { echo "no surface at $SEG" >&2; exit 2; }
[ -e "$OUT" ] && { echo "$OUT exists: the render is made once" >&2; exit 2; }
IMG_SHA=$(docker run --rm --entrypoint cat "$RENDER_IMG" /opt/vcsrc/SAMPLER_SHA)
[ "$IMG_SHA" = "$RENDER_SHA" ] || { echo "image sampler sha $IMG_SHA != $RENDER_SHA" >&2; exit 2; }
mkdir -p "$B/vchome" "$O/ctcache" "$O/render" "$O/logs"
THREADS=${THREADS:-2}
echo "RENDER_START $(date -Is) surface=X5c $3"
t0=$(date +%s)
/usr/bin/time -v docker run --rm --name fl-render-pherc0358-x5c --user "$(id -u):$(id -g)" \
  --memory "${MEM_CAP:-8g}" --cpus "$THREADS" \
  -e HOME="$B/vchome" -e QT_QPA_PLATFORM=offscreen -e OMP_NUM_THREADS="$THREADS" \
  -v "$B:$B" -v "$O:$O" -v "$SEG:$SEG:ro" --entrypoint vc_render_tifxyz "$RENDER_IMG" \
  --volume "$O/ctcache" --remote-url "$CT_URL" --group-idx 0 --scale 1 \
  --segmentation "$SEG" --num-slices 24 --slice-step 1 "${FLIP[@]}" \
  --cache-gb "${CACHE_GB:-3}" --zarr-output "$OUT" > "$O/logs/render.log" 2>&1
rc=$?
if [ $rc -eq 0 ] && [ ! -d "$OUT/2" ]; then echo "no level 2 in $OUT" >&2; rc=1; fi
echo "RENDER_EXIT $rc $(date -Is) seconds=$(( $(date +%s) - t0 ))"
exit $rc
