#!/usr/bin/env bash
# PROTOCOL_4.md: init_snap.json at villa 801e4cc82 from four seeds, each with villa's pred_dt builder (run2/data) and
# the fixed builder (run3/data). GPU. Logs and outputs under D/run4. A copy of run2.sh's environment and step().
# usage: run4.sh   (all eight steps in order; a step whose output folder exists is refused, never rerun)
set -u
D=/home/jon/openclaw-workspace/Neo-VM/spiral_out/init_snap_2880
R=$D/run4
PY=$D/venv/bin/python
AFTER=/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-init-snap
export CUDA_HOME=$D/venv/lib/python3.14/site-packages/nvidia/cu13 PATH=$D/venv/bin:$PATH TORCH_CUDA_ARCH_LIST=8.9 \
  MAX_JOBS=4 TORCH_EXTENSIONS_DIR=$D/torch_extensions
[ "$(git -C "$AFTER" rev-parse HEAD)" = 801e4cc82219847d8b44e7860317e9594b74e9c9 ] || { echo "$AFTER moved" >&2; exit 2; }
[ -z "$(git -C "$AFTER" status --porcelain)" ] || { echo "$AFTER has local changes" >&2; exit 2; }
cmp -s "$D/run2/data/PHerc0211.lasagna.json" "$D/run3/data/PHerc0211.lasagna.json" || { echo "manifests differ" >&2; exit 2; }
cmp -s "$D/run2/data/umbilicus.json" "$D/run3/data/umbilicus.json" || { echo "axis files differ" >&2; exit 2; }
mkdir -p "$R/logs"
for a in run2 run3; do  # the pred_dt arrays' identity: a digest of their chunk lists (path and size)
  (cd "$D/$a/data/PHerc0211_pred_dt.ome.zarr" && find . -type f -printf '%P %s\n' | LC_ALL=C sort | sha256sum \
    | sed "s#-\$#$a pred_dt chunk list#") >> "$R/logs/pred_dt_digests.txt"
done

loop_on_gpu() { pgrep -f 'scripts/training/train.py' >/dev/null; }

step() {  # NAME MANIFEST SEED_X SEED_Y SEED_Z
  local name=$1 m=$2 out=$R/$1; shift 2
  [ -e "$out" ] && { echo "$out exists: a step is run once" >&2; return 2; }
  if loop_on_gpu; then echo "STEP_REFUSED $name: a loop training run is on the GPU $(date -Is)"; return 3; fi
  mkdir -p "$out"
  echo "STEP_START $name $(date -Is)"
  nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 2 > "$R/logs/${name}_gpu.csv" &
  local smi=$! t0; t0=$(date +%s)
  ( cd "$AFTER/lasagna" && PYTHONPATH=$AFTER/vesuvius/src PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
      /usr/bin/time -v "$PY" fit.py configs/init_snap.json --input "$m" --seed "$@" --model-w 2048 --model-h 1024 \
      --init-shell-dir "$D/run/shells" --device cuda --out-dir "$out" ) > "$R/logs/$name.log" 2>&1
  local rc=$?
  kill "$smi" 2>/dev/null
  local peak; peak=$(cut -d, -f2 "$R/logs/${name}_gpu.csv" | tr -dc '0-9\n' | sort -n | tail -1)
  printf '{"step": "%s", "exit": %s, "seconds": %s, "gpu_peak_mib_all_processes": %s}\n' \
    "$name" "$rc" "$(( $(date +%s) - t0 ))" "${peak:-null}" > "$R/logs/$name.json"
  echo "STEP_EXIT $name $rc $(date -Is)"
  return 0
}

declare -A SEEDS=([s1]="3335 4056 8471" [s2]="2953 3963 8443" [s3]="3329 4061 8551" [s4]="2945 3969 8522")
for s in s1 s2 s3 s4; do
  for arm in villa fixed; do
    case $arm in villa) m=$D/run2/data/PHerc0211.lasagna.json ;; fixed) m=$D/run3/data/PHerc0211.lasagna.json ;; esac
    # shellcheck disable=SC2086
    step "${s}_$arm" "$m" ${SEEDS[$s]}
    rc=$?
    [ "$rc" -eq 3 ] && { echo "RUN_STOPPED $(date -Is)"; exit 3; }
  done
done
echo "RUN_DONE $(date -Is)"
