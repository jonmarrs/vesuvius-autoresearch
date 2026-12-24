#!/usr/bin/env bash
# Finding 154: surfaces grown by villa's winding surface model from finding 152's seeds, scored by finding 152's chain.
#
#   run_atlas_traces.sh grow    the seeds in order, then every surface (atlas_grow.py), with the training loop paused
#   run_atlas_traces.sh freeze  the SHA-256 of every surface, before anything is compared with the winners
#   run_atlas_traces.sh score   our windings' score again; then pages, reach, renders, Reader V3 and the verdict
set -euo pipefail
{  # read whole before it runs
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
PY=${PY:-$ROOT/.venv/bin/python}
FL=${FL_ROOT:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters}
A=$FL/villa_winding_surface  # its environment, model and CT cache
O=${F154_DIR:-$FL/pherc0358_winner_f154}
VILLA=${VILLA:-/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-no-growth-guard}
SEEDS=${F154_SEEDS:-$FL/pherc0358_winner_f152/pilot/place_seeds_preview.json}
W=$FL/pherc0358_band/work
I=$FL/pherc0358_winner_f148/inputs
CK=$FL/pherc0211_control/inputs/reader_v3/reader-v3.pth
AXIS=$FL/pherc0358_band/dataset/umbilicus.json
REF=(--winner "$I/PHerc0358_siteB_X5c.tifxyz" --zone "$I/PHerc0358_siteB_X5_signs_zone.json"
     --theirs "$FL/pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz")
OURS=(--read "$W/final_fulldense" --renders "$W/render_fulldense" --maps "$W/studio_fulldense/maps"
      --v3 "$FL/pherc0358_winner_f150/v3")
mkdir -p "$O"
case ${1:?usage: run_atlas_traces.sh grow|freeze|score} in
grow)
  [ -e "$O/frozen.json" ] && { echo "the surfaces are frozen" >&2; exit 2; }
  [ -e "$O/seeds.json" ] || "$PY" -I "$HERE/atlas_seeds.py" "$O/seeds.json" --seeds "$SEEDS"
  "$HERE/with_loop_paused.sh" "${LIMIT:-18000}" "$A/venv/bin/python" "$HERE/atlas_grow.py" "$O/grown" --seeds "$O/seeds.json" \
    --tiles "${TILES:-1300}" --radius "${RADIUS:-36}" --skip-within 4 --villa "$VILLA" \
    --model "$A/model/atlas_joint_192_v4_step9000.pt" --ct "$A/ct_l0" ;;
freeze)
  [ -e "$O/frozen.json" ] && { echo "already frozen" >&2; exit 2; }
  "$PY" -I -c 'import hashlib, json, sys
from pathlib import Path
g = Path(sys.argv[1])
files = sorted([*g.glob("*.json"), *g.glob("*/[xyz].tif"), *g.glob("thinned/*/[xyz].tif")])
print(json.dumps({str(f.relative_to(g)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}, indent=1))' "$O/grown" > "$O/frozen.part"
  mv "$O/frozen.part" "$O/frozen.json"; echo "$(grep -c x.tif "$O/frozen.json") x grids frozen, $(sha256sum < "$O/frozen.json" | cut -c1-64)" ;;
score)
  [ -s "$O/frozen.json" ] || { echo "freeze first" >&2; exit 2; }
  "$PY" -I "$HERE/trace_vs_winners.py" before "$O/before.json" "${REF[@]}" "${OURS[@]}" --x5c-maps "$FL/pherc0358_winner_f151/v3"
  "$PY" -I "$HERE/trace_pages.py" "$O/pages" "$O/grown/thinned" --umbilicus "$AXIS" > "$O/pages.log"
  "$PY" -I "$HERE/trace_vs_winners.py" reach "$O/reach.json" "${REF[@]}" --pages "$O/pages" > "$O/reach.log"
  REACHING=$("$PY" -I -c 'import json, sys; print(*json.load(open(sys.argv[1]))["reaching"])' "$O/reach.json")
  if [ -n "$REACHING" ]; then
    for N in $REACHING; do "$HERE/run_render_page.sh" "$O" "$N"; done
    # shellcheck disable=SC2086
    "$HERE/run_reader_v3_band.sh" "$O/v3" "$O/page_renders" "$CK" $REACHING
  fi
  "$PY" -I "$HERE/trace_vs_winners.py" run "$O/run/trace_vs_winners.json" "${REF[@]}" "${OURS[@]}" \
    --before "$O/before.json" --reach "$O/reach.json" --pages "$O/pages" --page-renders "$O/page_renders" \
    --page-v3 "$O/v3" --signs "$I/PHerc0358_siteB_X5_signdef.json" --images "$O/run/images" ;;
*) echo "usage: run_atlas_traces.sh grow|freeze|score" >&2; exit 2 ;;
esac
exit 0
}
