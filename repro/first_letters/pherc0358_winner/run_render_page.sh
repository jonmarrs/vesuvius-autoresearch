#!/usr/bin/env bash
# Finding 152: our render of one traced page (trace_pages.py), with the image, volume and settings of the band renders
# (eligible_band/run_render.sh): the centred 18 layers, CT streamed from the public bucket into a cache under O. Pages'
# normals point away from the scroll's axis, so they are rendered unflipped and their layers run as the flipped band
# renders' do.
#
# usage: run_render_page.sh O NAME
set -u
O=${1:?usage: run_render_page.sh O NAME}; W=${2:?usage: run_render_page.sh O NAME}
FL_SCROLL=PHerc0358 . "$(dirname "$0")/../eligible_band/env.sh"
SEG=$(readlink -f "$O/pages/$W.tifxyz"); OUT=$O/page_renders/${W}_18.zarr
[ -f "$SEG/x.tif" ] || { echo "no page for $W" >&2; exit 2; }
[ -e "$OUT" ] && { echo "$OUT exists: the render is made once" >&2; exit 2; }
IMG_SHA=$(docker run --rm --entrypoint cat "$RENDER_IMG" /opt/vcsrc/SAMPLER_SHA)
[ "$IMG_SHA" = "$RENDER_SHA" ] || { echo "image sampler sha $IMG_SHA != $RENDER_SHA" >&2; exit 2; }
mkdir -p "$B/vchome" "$O/ctcache" "$O/page_renders" "$O/logs"
THREADS=${THREADS:-2}
t0=$(date +%s)
/usr/bin/time -v docker run --rm --name "fl-render-pherc0358-$W" --user "$(id -u):$(id -g)" \
  --memory "${MEM_CAP:-8g}" --cpus "$THREADS" \
  -e HOME="$B/vchome" -e QT_QPA_PLATFORM=offscreen -e OMP_NUM_THREADS="$THREADS" \
  -v "$B:$B" -v "$O:$O" --entrypoint vc_render_tifxyz "$RENDER_IMG" \
  --volume "$O/ctcache" --remote-url "$CT_URL" --group-idx 0 --scale 1 \
  --segmentation "$SEG" --num-slices 18 --slice-step 1 \
  --cache-gb "${CACHE_GB:-3}" --zarr-output "$OUT" > "$O/logs/render_$W.log" 2>&1
rc=$?
if [ $rc -eq 0 ] && [ ! -d "$OUT/2" ]; then echo "no level 2 in $OUT" >&2; rc=1; fi
echo "RENDER_EXIT $W $rc $(date -Is) seconds=$(( $(date +%s) - t0 ))"
exit $rc
