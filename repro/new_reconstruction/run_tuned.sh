#!/usr/bin/env bash
# Finding 161: Reader V5 tuned on the new volumes, against itself and against the same tuning on the old volumes.
# Registration: docs/preregistration/2026-12-26_tuned_reader.md.
#
#   run_tuned.sh pilot RATE:STEPS ...   the old volume only, seed 0, scored on the winding kept for this choice (w035)
#   run_tuned.sh train RATE STEPS       both arms, seeds 1 to 3
#   run_tuned.sh test                   every reading of the two test places, then their scores, once
#   run_tuned.sh after                  once the verdicts exist: the mean of the new arm's three readers, and its mean with V5
#
# NEWCT_DATA   the data folder: old_layers/, layers/, labels/ (more_surfaces.py), p1447/ (finding 160), reader_v5/
# PYW          an environment with torch and OpenCV
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${NEWCT_DATA:?set NEWCT_DATA to the data folder}
PYW=${PYW:-$(cd "$HERE/../.." && pwd)/.venv/bin/python}
T=$DATA/tuning V5=$DATA/reader_v5/weights/reader-v5.pt
CHOICE=20260317000000 TEST=20260206000001 SEEDS="1 2 3"
mkdir -p "$T/logs" "$T/pilot" "$T/runs"
unset PYTHONPATH

step() {  # LOG_NAME COMMAND ...
  local log=$T/logs/$1.log; shift
  "$PYW" "$@" > "$log" 2>&1 || { echo "FAILED $log"; exit 1; }
  tail -1 "$log"
}
tune() { step "$1" "$HERE/tune_v5.py" train "$2" --data "$DATA" --arm "$3" --seed "$4" --rate "$5" --steps "$6"; }
read_surface() { step "$1" "$HERE/tune_v5.py" read "$2" --data "$DATA" --weights "$3" --surface "$4" --arm "$5"; }
read_1447() { step "$1" "$HERE/tune_v5.py" read "$2" --data "$DATA" --weights "$3" --layers "$DATA/p1447/layers/$5/$4.npy"; }

case "${1:-}" in
pilot)
  shift
  read_surface pilot_v5 "$T/pilot/v5/$CHOICE.npy" "$V5" $CHOICE old
  for setting in "$@"; do
    d=$T/pilot/$setting
    tune "pilot_$setting" "$d" old 0 "${setting%:*}" "${setting#*:}"
    read_surface "pilot_read_$setting" "$d/$CHOICE.npy" "$d/reader.pt" $CHOICE old
  done
  step pilot_scores "$HERE/compare_tuned.py" maps "$DATA" $CHOICE "$T"/pilot/*/$CHOICE.npy
  cat "$T/logs/pilot_scores.log"
  ;;
train)
  for s in $SEEDS; do for a in old new; do tune "train_${a}_$s" "$T/runs/${a}_$s" $a "$s" "${2:?rate}" "${3:?steps}"; done; done
  ;;
test)
  [ -e "$T/run_1447.json" ] && { echo "finding 161 is scored once" >&2; exit 2; }
  for a in old new; do
    read_surface "read_v5_${a}_w047" "$T/runs/v5_$a/$TEST.npy" "$V5" $TEST $a
    for s in $SEEDS; do
      r=$T/runs/${a}_$s
      read_surface "read_${a}_${s}_w047" "$r/$TEST.npy" "$r/reader.pt" $TEST $a
      for w in w058 w060; do read_1447 "read_${a}_${s}_$w" "$r/$w.npy" "$r/reader.pt" $w $a; done
    done
  done
  step score_1447 "$HERE/compare_tuned.py" verdict "$DATA" 1447 "$T/runs" "$T/run_1447.json"
  step score_w047 "$HERE/compare_tuned.py" verdict "$DATA" $TEST "$T/runs" "$T/run_w047.json"
  ;;
after)
  [ -e "$T/run_1447.json" ] && [ -e "$T/run_w047.json" ] || { echo "the verdicts come first" >&2; exit 2; }
  step mean_new3 "$HERE/tune_v5.py" mean "$T/after/new3.pt" --weights "$T/runs/new_1/reader.pt" "$T/runs/new_2/reader.pt" "$T/runs/new_3/reader.pt"
  step mean_new3_v5 "$HERE/tune_v5.py" mean "$T/after/new3_v5.pt" --weights "$V5" "$T/after/new3.pt"
  for r in new3 new3_v5; do for a in new old; do
    d=$T/after/${r}_on_$a
    read_surface "after_${r}_${a}_w047" "$d/$TEST.npy" "$T/after/$r.pt" $TEST $a
    for w in w058 w060; do read_1447 "after_${r}_${a}_$w" "$d/$w.npy" "$T/after/$r.pt" $w $a; done
  done; done
  step after_1447 "$HERE/compare_tuned.py" others "$DATA" 1447 "$T/runs" "$T/after_1447.json" "$T"/after/*_on_*/
  step after_w047 "$HERE/compare_tuned.py" others "$DATA" $TEST "$T/runs" "$T/after_w047.json" "$T"/after/*_on_*/
  ;;
*) echo "usage: run_tuned.sh pilot RATE:STEPS ... | train RATE STEPS | test | after" >&2; exit 2 ;;
esac
echo "ALL_DONE $(date -Is)"
