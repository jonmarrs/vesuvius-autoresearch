#!/usr/bin/env bash
# Finding 150 as registered (docs/preregistration/2026-12-21_first_letters_0358_v3_vs_winners.md), in order:
#   1. Reader V3 on the nine windings that carry the winners' zone (run_reader_v3_band.sh; GPU);
#   2. the reading order, from our own maps outside the zone (v3_vs_winners.py order);
#   3. V3's maps in that order as wNNN.npy, and the glyph CNN's scores of their windows (glyph.py score);
#   4. questions 1 and 2 and what is described (v3_vs_winners.py run).
# Everything is written under FL_ROOT/pherc0358_winner_f150 and stays on this machine.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
PY=${PY:-$ROOT/.venv/bin/python}
FL=${FL_ROOT:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters}
W=$FL/pherc0358_band/work
I=$FL/pherc0358_winner_f148/inputs
O=$FL/pherc0358_winner_f150
CK=$FL/pherc0211_control/inputs/reader_v3/reader-v3.pth
WINDINGS="w051 w052 w053 w054 w055 w056 w057 w058 w059"
PLACE=(--winner "$I/PHerc0358_siteB_X5c.tifxyz" --zone "$I/PHerc0358_siteB_X5_signs_zone.json"
       --read "$W/final_fulldense" --renders "$W/render_fulldense" --maps "$W/studio_fulldense/maps" --v3 "$O/v3")
mkdir -p "$O/logs"
# shellcheck disable=SC2086
"$HERE/run_reader_v3_band.sh" "$O/v3" "$W/render_fulldense" "$CK" $WINDINGS
"$PY" -I "$HERE/v3_vs_winners.py" order "$O/order.json" "${PLACE[@]}"
"$PY" -I "$HERE/v3_vs_winners.py" npy "$O/order.json" "$O/v3_npy" --v3 "$O/v3"
"$PY" -I "$ROOT/repro/first_letters/triage/glyph.py" score "$O/glyph_v3.json" "$O/v3_npy" "$W/render_fulldense" \
  "$O/v3_npy/windings.txt" --weights "$FL/triage_inputs/gA.pt" --um 9.362
"$PY" -I "$HERE/v3_vs_winners.py" run "$O/run/v3_vs_winners.json" "${PLACE[@]}" --order "$O/order.json" \
  --theirs "$FL/pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz" \
  --signs "$I/PHerc0358_siteB_X5_signdef.json" --summary "$W/studio_fulldense/summary" \
  --glyph "$W/studio_fulldense/glyph.json" --glyph-v3 "$O/glyph_v3.json"
