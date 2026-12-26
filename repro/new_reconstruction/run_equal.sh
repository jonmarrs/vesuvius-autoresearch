#!/usr/bin/env bash
# Finding 159: a fresh reader trained on each of the two volumes, alike in all but the CT, scored on unseen papyrus.
# Registration: docs/preregistration/2026-12-25_new_reconstruction_equal_training.md.
#
#   run_equal.sh pilot   before the registration, the OLD volume only: how many steps are enough, and how long they take
#   run_equal.sh train   the registered runs (2 volumes x 2 folds x 3 seeds), then the comparison, once
#
# A run that has its record is not repeated, so an interrupted `train` goes on where it stopped. The two volumes of a
# fold and seed train side by side, under the same conditions.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${NEWCT_DATA:?set NEWCT_DATA to the data folder}
INK=${INK_PYTHON:?set INK_PYTHON to the ink-detection environment}
PYW=${PYW:-$(cd "$HERE/../.." && pwd)/.venv/bin/python}
STEPS=15000  # as registered
RUNS=$DATA/equal
mkdir -p "$RUNS" "$DATA/logs" "$DATA/tmp"
unset PYTHONPATH

one() {  # NAME ARM FOLD SEED STEPS
  [ -s "$RUNS/$1/record.json" ] && return 0
  echo "START $1 $(date -Is)"
  (cd "$DATA/tmp" && PYTHONNOUSERSITE=1 TMPDIR="$DATA/tmp" "$INK" "$HERE/train_equal.py" "$RUNS/$1" --data "$DATA" \
    --arm "$2" --fold "$3" --seed "$4" --steps "$5") > "$DATA/logs/equal_$1.log" 2>&1 || { echo "FAILED $1"; return 1; }
  echo "DONE $1 $(date -Is)"
}

case "${1:-}" in
  pilot)
    for steps in ${PILOT_STEPS:-2000 6000 15000}; do one "pilot_old_low_$steps" old low 0 "$steps" || exit 1; done
    ;;
  train)
    [ -e "$DATA/equal.json" ] && { echo "finding 159 is measured once" >&2; exit 2; }
    for seed in 1 2 3; do
      for fold in low high; do
        one "old_${fold}_$seed" old "$fold" "$seed" "$STEPS" & a=$!
        one "new_${fold}_$seed" new "$fold" "$seed" "$STEPS" & b=$!
        wait "$a"; ra=$?
        wait "$b"; rb=$?
        [ "$ra" -eq 0 ] && [ "$rb" -eq 0 ] || exit 1
      done
    done
    "$PYW" -I "$HERE/compare_equal.py" "$DATA/equal.json" --data "$DATA" --runs "$RUNS" --seeds 1 2 3 \
      > "$DATA/logs/compare_equal.log" 2>&1 || { echo "FAILED compare"; exit 1; }
    ;;
  *) echo "usage: run_equal.sh pilot | train" >&2; exit 2 ;;
esac
echo "ALL_DONE $1 $(date -Is)"
