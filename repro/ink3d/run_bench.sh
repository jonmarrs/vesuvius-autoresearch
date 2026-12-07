#!/usr/bin/env bash
# Finding 143: villa #2877's held-out PHerc0841 benchmark (pinned file BENCH_PY at BENCH_REF, unedited) on the
# 9.366 um scan only, from the local copy of its chunks (chunks.py; plan from bench_points.py), default tiles,
# teacher (EMA) weights, bfloat16, batch 8: the settings #2877 reports. The same command scores stos (the harness
# check) and the student.
#
# usage: run_bench.sh CHECKPOINT OUT.json
set -u
. "$(dirname "$0")/env.sh"
CK=${1:?usage: run_bench.sh CHECKPOINT OUT.json}; OUT=${2:?usage: run_bench.sh CHECKPOINT OUT.json}
[ -s "$CK" ] || { echo "no checkpoint $CK" >&2; exit 2; }
[ -e "$OUT" ] && { echo "$OUT exists: a score is written once" >&2; exit 2; }
echo "0c4c0d8ad0cc96c62c5ac90625bd81306925c6956a54292ef80c003829bbffdc  $BENCH_PY" | sha256sum -c --quiet - \
  || { echo "benchmark file differs from the pinned one" >&2; exit 2; }
echo "BENCH_START $(date -Is) $CK"
t0=$(date +%s)
villa_py "$BENCH_PY" --checkpoint "$CK" --out "$OUT" --scans 9.366um \
  --volume "9.366um=$INK3D/volumes/PHerc0841_9.366um.zarr" --cache-dir "$INK3D/bench/cache" \
  --batch-size 8 --precision bfloat16
rc=$?
echo "BENCH_EXIT $rc $(( $(date +%s) - t0 ))s $(date -Is)"
exit $rc
