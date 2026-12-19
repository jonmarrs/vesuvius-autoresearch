#!/usr/bin/env bash
# villa #2880 with a pred_dt channel: the steps of PROTOCOL_2.md, each run once. GPU. Logs and outputs under D/run2.
#   1 before  villa 578541278 fit.py configs/init_snap.json (expected to stop at load)
#   2 after   villa 801e4cc82 fit.py configs/init_snap.json
# Needs prep_pred_dt.py's output (run2/data, PREP_DONE in run2/logs/prep.log) and run.sh's shells (run/shells).
# usage: run2.sh           (both steps; a step whose output folder exists is refused, never rerun)
set -u
D=/home/jon/openclaw-workspace/Neo-VM/spiral_out/init_snap_2880
R=$D/run2
PY=$D/venv/bin/python
AFTER=/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-init-snap
BEFORE=/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-init-snap-before
SEED="3139 4020 8499"
# As run.sh: CUDA 13.0's compiler from NVIDIA's PyPI wheels in D/venv, for lasagna's JIT-compiled kernels.
export CUDA_HOME=$D/venv/lib/python3.14/site-packages/nvidia/cu13 PATH=$D/venv/bin:$PATH TORCH_CUDA_ARCH_LIST=8.9 \
  MAX_JOBS=4 TORCH_EXTENSIONS_DIR=$D/torch_extensions
check_tree() {  # DIR SHA
  [ "$(git -C "$1" rev-parse HEAD)" = "$2" ] || { echo "$1 is not at $2" >&2; exit 2; }
  [ -z "$(git -C "$1" status --porcelain)" ] || { echo "$1 has local changes" >&2; exit 2; }
}
check_tree "$AFTER" 801e4cc82219847d8b44e7860317e9594b74e9c9
check_tree "$BEFORE" 578541278d2c9c50145eac49f2dcd7dce21536f8
grep -q '^PREP_DONE' "$R/logs/prep.log" || { echo "no PREP_DONE in $R/logs/prep.log" >&2; exit 2; }
M=$R/data/PHerc0211.lasagna.json
"$PY" -I -c "import json,sys; g=json.load(open(sys.argv[1]))['groups']; assert sorted(g)==['grad_mag','nx','ny','pred_dt'], g" "$M" \
  || exit 2

step() {  # NAME VILLA_DIR OUT -- COMMAND...
  local name=$1 dir=$2 out=$3; shift 4
  [ -e "$out" ] && { echo "$out exists: a step is run once" >&2; return 2; }
  mkdir -p "$out"
  echo "STEP_START $name $(date -Is)"
  nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 2 > "$R/logs/${name}_gpu.csv" &
  local smi=$! t0; t0=$(date +%s)
  ( cd "$dir/lasagna" && PYTHONPATH=$dir/vesuvius/src PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
      /usr/bin/time -v "$PY" "$@" ) > "$R/logs/$name.log" 2>&1
  local rc=$?
  kill "$smi" 2>/dev/null
  local peak; peak=$(cut -d, -f2 "$R/logs/${name}_gpu.csv" | tr -dc '0-9\n' | sort -n | tail -1)
  printf '{"step": "%s", "exit": %s, "seconds": %s, "gpu_peak_mib_all_processes": %s}\n' \
    "$name" "$rc" "$(( $(date +%s) - t0 ))" "${peak:-null}" > "$R/logs/$name.json"
  echo "STEP_EXIT $name $rc $(date -Is)"
  return $rc
}

FIT=(fit.py configs/init_snap.json --input "$M" --seed $SEED --model-w 2048 --model-h 1024
     --init-shell-dir "$D/run/shells" --device cuda)
step before "$BEFORE" "$R/before" -- "${FIT[@]}" --out-dir "$R/before"
step after "$AFTER" "$R/after" -- "${FIT[@]}" --out-dir "$R/after"
echo "RUN_DONE $(date -Is)"
