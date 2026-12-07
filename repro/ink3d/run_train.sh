#!/usr/bin/env bash
# Finding 143's student: villa's stos.train (villa 20d3626e9, this study's venv and vc_reader stand-in) on the training
# labels and the local copy of their CT chunks, initialised from the stos checkpoint, with the README's fine-tune
# settings except the GPU count (16 crops per update; registration).
#
# usage: run_train.sh smoke RUN_DIR B      20 updates at micro-batch B (16/B parts); writes RUN_DIR/smoke.json with
#                                         the update rate, this run's GPU memory peak and the other processes' peak
#        run_train.sh full RUN_DIR B U    U updates; warm-up 1,000, cooldown over the last 20%
set -u
. "$(dirname "$0")/env.sh"
MODE=${1:?}; RUN=${2:?}; BATCH=${3:?}
PARTS=$(( 16 / BATCH ))
[ $(( BATCH * PARTS )) -eq 16 ] || { echo "B must divide 16" >&2; exit 2; }
P=$INK3D/pilot
LABELS=$P/labels_train.parquet
VOL=$INK3D/volumes/PHerc0125_9.362um.zarr
ink3d_check_ckpt || exit 2
[ -s "$LABELS" ] || { echo "no training labels" >&2; exit 2; }
[ -e "$RUN" ] && { echo "$RUN exists: a run is made once" >&2; exit 2; }
mkdir -p "$RUN"
case "$MODE" in
  smoke) U=20; WARM=5; CD_FROM=16; CD_N=4; LOG=5 ;;
  full) U=${4:?}; WARM=1000; CD_FROM=$(( U * 8 / 10 )); CD_N=$(( U - U * 8 / 10 )); LOG=50 ;;
  *) echo "mode is smoke or full" >&2; exit 2 ;;
esac
ARGS=(--run "$RUN" --volume "$VOL" --labels "$LABELS" --scroll "$TRAIN_SCROLL" --init-from "$STOS_CKPT"
  --max-queries 8192 --tube-radius 0 --papyrus-threshold 0.25 --ink-anchor-share 0.40 --ink-loss-share 0.30
  --learning-rate 3e-4 --final-learning-rate 3e-5 --warmup "$WARM" --updates "$U"
  --cooldown-from "$CD_FROM" --cooldown-updates "$CD_N" --batch-size "$BATCH" --parts "$PARTS" --workers 3
  --checkpoint-every 2500 --log-every "$LOG" --seed 0 --precision bfloat16 --device cuda)
echo "TRAIN_START $(date -Is) mode=$MODE B=$BATCH parts=$PARTS updates=$U"
t0=$(date +%s)
villa_py -m vesuvius.ink_detection.stos.train "${ARGS[@]}" > "$RUN/train.log" 2>&1 &
JOB=$!
: > "$RUN/gpu.tsv"
while kill -0 "$JOB" 2>/dev/null; do
  nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits 2>/dev/null | while IFS=', ' read -r pid mib; do
    if tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q 'stos.train'; then echo -e "own\t$mib"; else echo -e "other\t$mib"; fi
  done | awk -v t="$(date +%s)" '{s[$1]+=$2} END {printf "%s\t%d\t%d\n", t, s["own"], s["other"]}' >> "$RUN/gpu.tsv"
  sleep 2
done
wait "$JOB"; rc=$?
secs=$(( $(date +%s) - t0 ))
echo "TRAIN_EXIT $rc ${secs}s $(date -Is)"
if [ "$MODE" = smoke ]; then
  "$PY" - "$RUN" "$BATCH" "$rc" <<'EOF'
import json, sys
from pathlib import Path
run, b, rc = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
recs = [json.loads(l) for l in (run / "log.jsonl").read_text().splitlines()] if (run / "log.jsonl").is_file() else []
gpu = [l.split("\t") for l in (run / "gpu.tsv").read_text().splitlines() if l.strip()]
by = {r["update"]: r["seconds"] for r in recs}
rate = (20 - 5) / (by[20] - by[5]) if 5 in by and 20 in by and by[20] > by[5] else None
out = {"batch_size": b, "parts": 16 // b, "completed": rc == 0 and rate is not None,
       "updates_per_second": rate, "own_peak_mib": max((int(g[1]) for g in gpu), default=0),
       "others_peak_mib": max((int(g[2]) for g in gpu), default=0), "log": recs}
(run / "smoke.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "log"}))
EOF
fi
exit $rc
