#!/usr/bin/env bash
# NOT REGISTERED AND NOT RUN. This is the run that finding 152's pilot was to lead to; the pilot missed its mark, and
# reports/first_letters_0358_local_trace_pilot.md says why it stopped there. In order:
#   1. the seeds of the look-first windows that hold the letters and rank in the first 5% (trace_seeds.py);
#   2. the scores of our windings and of X5c, from maps that already exist (trace_vs_winners.py before);
#   3. villa's patches from each seed (run_trace.sh; a seed that fails is tried once more, then left out);
#   4. ROUNDS times: villa's joined surfaces over the patches so far that do not contradict each other
#      (trace_filter.py, run_consensus.sh), new seeds from the surfaces
#      (trace_expand.py), their patches; then the joined surfaces once more. No new seeds ends the rounds early;
#   4b. the last round's surfaces as pages (trace_pages.py) and what each reaches (trace_vs_winners.py reach);
#   5. our render and Reader V3 of every page that reaches at least 1000 cells of the zone;
#   6. the comparison (trace_vs_winners.py run).
# Everything is written under FL_ROOT/pherc0358_winner_f152 and stays on this machine.
set -euo pipefail
{  # read whole before it runs (see run_trace.sh)
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
PY=${PY:-$ROOT/.venv/bin/python}
FL=${FL_ROOT:-/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters}
W=$FL/pherc0358_band/work
I=$FL/pherc0358_winner_f148/inputs
O=$FL/pherc0358_winner_f152
CK=$FL/pherc0211_control/inputs/reader_v3/reader-v3.pth
WINDOWS="w053:0 w053:1300 w054:1300"
GENERATIONS=11
ROUNDS=6
REF=(--winner "$I/PHerc0358_siteB_X5c.tifxyz" --zone "$I/PHerc0358_siteB_X5_signs_zone.json"
     --theirs "$FL/pherc0358_winner_f149/inputs/PHerc0358_X5c_reader_maps_whole_chart_uint8.npz")
OURS=(--read "$W/final_fulldense" --renders "$W/render_fulldense" --maps "$W/studio_fulldense/maps"
      --v3 "$FL/pherc0358_winner_f150/v3")
mkdir -p "$O/logs"
# shellcheck disable=SC2086
"$PY" -I "$HERE/trace_seeds.py" "$O/seeds_0.json" --order "$W/studio_fulldense/summary/look_first.json" \
  --finals "$W/final_fulldense" --cache "$O/prediction_l0" --windows $WINDOWS --pitch 6 --reach 2
"$PY" -I "$HERE/trace_vs_winners.py" before "$O/before.json" "${REF[@]}" "${OURS[@]}" \
  --x5c-maps "$FL/pherc0358_winner_f151/v3"
patches() {
  "$HERE/run_trace.sh" "$O" "$1" "$GENERATIONS" "${JOBS:-3}" || "$HERE/run_trace.sh" "$O" "$1" "$GENERATIONS" "${JOBS:-3}" \
    || echo "some seeds failed twice and are left out: $O/logs/traces.tsv"
}
patches "$O/seeds_0.json"
SEEDS=("$O/seeds_0.json")
for (( N = 0; N <= ROUNDS; N++ )); do
  "$HERE/run_consensus.sh" "$O" "$N"
  LAST=$O/round_$N/surfaces
  [ "$N" -lt "$ROUNDS" ] || break
  NEXT=$O/seeds_$(( N + 1 )).json
  "$PY" -I "$HERE/trace_expand.py" "$NEXT" --round $(( N + 1 )) --surfaces "$LAST" --seeds "${SEEDS[@]}" \
    --cache "$O/prediction_l0"
  [ "$("$PY" -I -c 'import json, sys; print(len(json.load(open(sys.argv[1]))["seeds"]))' "$NEXT")" -gt 0 ] || break
  SEEDS+=("$NEXT")
  patches "$NEXT"
done
"$PY" -I "$HERE/trace_pages.py" "$O/pages" "$LAST" --umbilicus "$FL/pherc0358_band/dataset/umbilicus.json"
"$PY" -I "$HERE/trace_vs_winners.py" reach "$O/reach.json" "${REF[@]}" --pages "$O/pages"
REACHING=$("$PY" -I -c 'import json, sys; print(*json.load(open(sys.argv[1]))["reaching"])' "$O/reach.json")
if [ -n "$REACHING" ]; then
  for N in $REACHING; do "$HERE/run_render_page.sh" "$O" "$N"; done
  # shellcheck disable=SC2086
  "$HERE/run_reader_v3_band.sh" "$O/v3" "$O/page_renders" "$CK" $REACHING
fi
"$PY" -I "$HERE/trace_vs_winners.py" run "$O/run/trace_vs_winners.json" "${REF[@]}" "${OURS[@]}" \
  --before "$O/before.json" --reach "$O/reach.json" --pages "$O/pages" --page-renders "$O/page_renders" \
  --page-v3 "$O/v3" --signs "$I/PHerc0358_siteB_X5_signdef.json" --images "$O/run/images"
exit 0
}
