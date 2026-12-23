#!/usr/bin/env bash
# Finding 153, everything after a trace is frozen (corrected_trace.py freeze). The steps and files are finding 152's:
# page, reach, our render, Reader V3, the score over the whole letter zone.
#
#   run_corrected_trace.sh reach   what trace A reaches. Prints SECOND_START yes or no and nothing else: yes when it is
#                                  under a tenth of the zone. The numbers stay unread until every trace is frozen.
#   run_corrected_trace.sh score   the uncorrected twins; then pages, reach, renders, V3 and scores, for the corrected
#                                  traces (O/corrected) and for the twins (O/twins)
set -euo pipefail
{  # read whole before it runs
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
PY=${PY:-$ROOT/.venv/bin/python}
FL=${FL_ROOT:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters}
W=$FL/pherc0358_band/work
I=$FL/pherc0358_winner_f148/inputs
O=${F153_DIR:-$FL/pherc0358_winner_f153}
CK=$FL/pherc0211_control/inputs/reader_v3/reader-v3.pth
AXIS=$FL/pherc0358_band/dataset/umbilicus.json
REF=(--winner "$I/PHerc0358_siteB_X5c.tifxyz" --zone "$I/PHerc0358_siteB_X5_signs_zone.json"
     --theirs "$FL/pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz")
OURS=(--read "$W/final_fulldense" --renders "$W/render_fulldense" --maps "$W/studio_fulldense/maps"
      --v3 "$FL/pherc0358_winner_f150/v3")
[ -f "$O/trace_A/frozen/x.tif" ] || { echo "trace A is not frozen" >&2; exit 2; }
pages() {  # SET NAME=TRACE...: the set's surfaces, pages and reach
  local S=$O/$1; shift
  mkdir -p "$S/surfaces"
  for P in "$@"; do ln -s "${P#*=}" "$S/surfaces/${P%%=*}"; done
  "$PY" -I "$HERE/trace_pages.py" "$S/pages" "$S/surfaces" --umbilicus "$AXIS" > "$S/pages.log"
  "$PY" -I "$HERE/trace_vs_winners.py" reach "$S/reach.json" "${REF[@]}" --pages "$S/pages" > "$S/reach.log"
}
score() {  # SET: renders, maps and scores of the pages that reach at least 1000 cells
  local S=$O/$1 REACHING
  REACHING=$("$PY" -I -c 'import json, sys; print(*json.load(open(sys.argv[1]))["reaching"])' "$S/reach.json")
  if [ -n "$REACHING" ]; then
    for N in $REACHING; do "$HERE/run_render_page.sh" "$S" "$N"; done
    # shellcheck disable=SC2086
    "$HERE/run_reader_v3_band.sh" "$S/v3" "$S/page_renders" "$CK" $REACHING
  fi
  "$PY" -I "$HERE/trace_vs_winners.py" run "$S/run/trace_vs_winners.json" "${REF[@]}" "${OURS[@]}" \
    --before "$O/before.json" --reach "$S/reach.json" --pages "$S/pages" --page-renders "$S/page_renders" \
    --page-v3 "$S/v3" --signs "$I/PHerc0358_siteB_X5_signdef.json" --images "$S/run/images"
}
case ${1:?usage: run_corrected_trace.sh reach|score} in
reach)
  pages first_reach "corrected_A=$O/trace_A/frozen"
  "$PY" -I -c 'import json, sys; r = json.load(open(sys.argv[1]))["traces"]["corrected_A"]["reached"]; print("SECOND_START", "yes" if r < 0.1 else "no")' "$O/first_reach/reach.json" ;;
score)
  "$PY" -I "$HERE/trace_vs_winners.py" before "$O/before.json" "${REF[@]}" "${OURS[@]}" --x5c-maps "$FL/pherc0358_winner_f151/v3"
  C=(); T=()
  for K in A B; do
    [ -f "$O/trace_$K/frozen/x.tif" ] || continue
    "$PY" -I "$HERE/corrected_trace.py" twin "$O/trace_$K" "$O/twin_$K"
    LAST=$("$PY" -I -c 'import json, sys; print([e["surface"] for e in json.load(open(sys.argv[1])) if "surface" in e][-1])' "$O/twin_$K/log.json")
    C+=("corrected_$K=$O/trace_$K/frozen"); T+=("twin_$K=$O/twin_$K/$LAST")
  done
  pages corrected "${C[@]}"; score corrected
  pages twins "${T[@]}"; score twins ;;
*) echo "usage: run_corrected_trace.sh reach|score" >&2; exit 2 ;;
esac
exit 0
}
