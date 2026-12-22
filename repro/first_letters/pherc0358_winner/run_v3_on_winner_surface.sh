#!/usr/bin/env bash
# Finding 151 as registered (docs/preregistration/2026-12-22_first_letters_0358_v3_on_winner_surface.md), in order:
#   1. the before step again (geometry and the winners' maps), which fixes how X5c is rendered;
#   2. our render of X5c (run_render_x5c.sh; CT streamed from the public bucket);
#   3. Reader V3 on it at depths -4 to 3 (run_reader_v3_x5c.sh; GPU);
#   4. the comparison (v3_on_winner_surface.py run).
# Everything is written under FL_ROOT/pherc0358_winner_f151 and stays on this machine.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
PY=${PY:-$ROOT/.venv/bin/python}
FL=${FL_ROOT:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters}
W=$FL/pherc0358_band/work
I=$FL/pherc0358_winner_f148/inputs
O=$FL/pherc0358_winner_f151
CK=$FL/pherc0211_control/inputs/reader_v3/reader-v3.pth
X5C=$I/PHerc0358_siteB_X5c.tifxyz
COMMON=(--winner "$X5C" --zone "$I/PHerc0358_siteB_X5_signs_zone.json" --read "$W/final_fulldense"
        --renders "$W/render_fulldense" --maps "$W/studio_fulldense/maps"
        --theirs "$FL/pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz")
mkdir -p "$O/logs"
"$PY" -I "$HERE/v3_on_winner_surface.py" before "$O/before.json" "${COMMON[@]}" \
  --orient "$W/studio_fulldense/orient.json"
HOW=$("$PY" -I -c 'import json, sys
print({True: "flip", False: "keep"}[json.load(open(sys.argv[1]))["render_flip"]["flip"]])' "$O/before.json")
"$HERE/run_render_x5c.sh" "$O" "$X5C" "$HOW"
"$HERE/run_reader_v3_x5c.sh" "$O/v3" "$O/render/X5c_24.zarr" "$CK"
"$PY" -I "$HERE/v3_on_winner_surface.py" run "$O/run/v3_on_winner_surface.json" "${COMMON[@]}" \
  --before "$O/before.json" --v3 "$FL/pherc0358_winner_f150/v3" --x5c-maps "$O/v3" \
  --x5c-render "$O/render/X5c_24.zarr" --flipped "$HOW" \
  --signs "$I/PHerc0358_siteB_X5_signdef.json" --images "$O/run/images"
