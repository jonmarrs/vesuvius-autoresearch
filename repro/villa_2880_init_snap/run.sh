#!/usr/bin/env bash
# villa #2880 on real data: the steps of PROTOCOL.md, each run once. GPU. Logs and outputs under D/run.
#   1 shells  villa 801e4cc82 cyl_init_tool.py configs/init_cyl.json
#   2 before  villa 578541278 fit.py configs/init_snap.json (expected to stop at load)
#   3 after   villa 801e4cc82 fit.py configs/init_snap.json
# usage: run.sh            (all steps; a step whose output folder exists is refused, never rerun)
set -u
D=/home/jon/openclaw-workspace/Neo-VM/spiral_out/init_snap_2880
R=$D/run
PY=$D/venv/bin/python
AFTER=/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-init-snap
BEFORE=/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-init-snap-before
BAND=/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc0211_band_z7650
SEED="3139 4020 8499"
# lasagna JIT-compiles its CUDA kernels (torch cpp_extension: ninja + nvcc). This machine has no CUDA toolkit, so
# CUDA 13.0's nvcc, CCCL, crt and nvvm come from NVIDIA's PyPI wheels in D/venv (13.0.x, as torch 2.12.1+cu130's
# runtime 13.0.96); the CUDA library headers torch includes are linked in from venv_spiral (build_env.log).
export CUDA_HOME=$D/venv/lib/python3.14/site-packages/nvidia/cu13 PATH=$D/venv/bin:$PATH TORCH_CUDA_ARCH_LIST=8.9 \
  MAX_JOBS=4 TORCH_EXTENSIONS_DIR=$D/torch_extensions
# cyl_init_tool's previous-shell field compiles against libigl and Eigen headers (none on this machine):
# libigl v2.5.0 (fdaac01b) and Eigen 3.4.0 (3147391d), shallow clones in D/deps.
export LIBIGL_INCLUDE_DIR=$D/deps/libigl-2.5.0/include EIGEN_INCLUDE_DIR=$D/deps/eigen-3.4.0
check_tree() {  # DIR SHA
  [ "$(git -C "$1" rev-parse HEAD)" = "$2" ] || { echo "$1 is not at $2" >&2; exit 2; }
  [ -z "$(git -C "$1" status --porcelain)" ] || { echo "$1 has local changes" >&2; exit 2; }
}
check_tree "$AFTER" 801e4cc82219847d8b44e7860317e9594b74e9c9
check_tree "$BEFORE" 578541278d2c9c50145eac49f2dcd7dce21536f8
mkdir -p "$R/data" "$R/logs"

# The band's published lasagna groups, linked so that any cache lasagna writes beside them lands here, not in the
# band's inputs. cos is left out: it is not on this machine, and lasagna skips it unless a stage needs it.
for g in nx ny grad_mag; do
  [ -e "$R/data/PHerc0211_$g.ome.zarr" ] || ln -s "$BAND/inputs/lasagna/PHerc0211_$g.ome.zarr" "$R/data/PHerc0211_$g.ome.zarr"
done
cp -n "$BAND/dataset/umbilicus.json" "$R/data/umbilicus.json"
M=$R/data/PHerc0211.lasagna.json
[ -f "$M" ] || "$PY" -I - "$BAND/inputs/lasagna/PHerc0211.lasagna.json" "$M" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
d["groups"].pop("cos")
d["umbilicus_json"] = "umbilicus.json"
json.dump(d, open(sys.argv[2], "w"), indent=1)
EOF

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

# PROTOCOL.md amendment 1: grown inward, 15 shells; a stop after some shells were written is reported, not fatal.
step shells "$AFTER" "$R/shells" -- cyl_init_tool.py configs/init_cyl.json --input "$M" --out-dir "$R/shells" \
  --z-range 7700 9100 --device cuda --inwards --shell-count 15 || echo "SHELLS_STEP_NONZERO"
ls -d "$R"/shells/shell_*.tifxyz >/dev/null 2>&1 || { echo "RUN_DONE no shells written"; exit 1; }
FIT=(fit.py configs/init_snap.json --input "$M" --seed $SEED --model-w 2048 --model-h 1024
     --init-shell-dir "$R/shells" --device cuda)
step before "$BEFORE" "$R/before" -- "${FIT[@]}" --out-dir "$R/before"
step after "$AFTER" "$R/after" -- "${FIT[@]}" --out-dir "$R/after"
echo "RUN_DONE $(date -Is)"
