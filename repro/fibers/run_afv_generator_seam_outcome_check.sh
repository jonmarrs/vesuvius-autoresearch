#!/bin/bash
# Finding 140, addendum 3 (docs/preregistration/2026-11-27_afv_generator_seam_repair.md): main, villa #2711's
# repaired trim and the outcome-checked trim (the owner's villa branch fiber-trim-outcome-check at c8c642293), all
# with villa #2434, on finding 140's cached per-block fiber fields, then finding 107's 1024³ zone, then the record,
# written once. A finished cube is skipped; a cube whose main or repaired row does not reproduce addendum 2's stops
# the run.
#
#   OUT=DIR PIN=DIR bash repro/fibers/run_afv_generator_seam_outcome_check.sh
#
# PIN holds #2711's head extend/stitch.py (stitch_8a7f76803.py, 60d4bc10…) and the checked one (stitch_c8c642293.py,
# 6f73a0f5…: stitch_8a7f76803.py with repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch applied). PKG is
# addendum 2's package: #1934's with repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch applied.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${OUT:?an output directory}"
PIN="${PIN:?the directory of pinned stitch.py files}"
GEN=/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen
PY=$GEN/venv/bin/python
PR=$GEN/pr1934/vesuvius/src
PKG="${PKG:-$GEN/pr1934_2434/vesuvius/src}"
SCRIPT="$REPO/scripts/afv_generator_seam_repair.py"
A2="$REPO/reports/afv_generator_seam_repair_after_2434.json"
RUN=(env HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES="" nice -n 10 "$PY" -I "$SCRIPT")
CHECKED=(--out "$OUT" --pr "$PKG" --pr1934 "$PR" --repaired "$PIN/stitch_8a7f76803.py"
         --checked "$PIN/stitch_c8c642293.py" --a2 "$A2")
reproduced() { "$PY" -I -c "import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))['reproduced'] else 1)" "$1"; }
echo "A3_START $(git -C "$REPO" rev-parse HEAD) $(date -Is)"
SPECS=$("$PY" -I -c "import sys; sys.path.insert(0, '$REPO/scripts'); import afv_generator_seam_repair as r; print(*[s + ':' + c for s, (cs, _k) in r.SETS.items() for c in cs])")
for spec in $SPECS; do
  set_=${spec%%:*}; cube=${spec##*:}
  result="$OUT/$set_/$cube/result.json"
  [ -f "$result" ] && { echo "SKIP $spec"; continue; }
  fields=$GEN/$([ "$set_" = scroll3 ] && echo block_seams || echo seam_confirmation)
  echo "RUN $spec $(date -Is)"
  "${RUN[@]}" checked "$set_" "$cube" --fields "$fields" "${CHECKED[@]}" || echo "FAILED $spec"
  if [ -f "$result" ] && ! reproduced "$result"; then echo "GATE_FAILED $spec"; exit 1; fi
done
if [ ! -f "$OUT/zone/result.json" ]; then
  echo "RUN zone $(date -Is)"
  "${RUN[@]}" zonechecked --work "$GEN/default_zone" "${CHECKED[@]}" || echo "FAILED zone"
fi
"$PY" -I "$SCRIPT" recordchecked --out "$OUT" --a2 "$A2" --record "$REPO/reports/afv_generator_seam_outcome_check.json"
echo "A3_DONE $(date -Is)"
