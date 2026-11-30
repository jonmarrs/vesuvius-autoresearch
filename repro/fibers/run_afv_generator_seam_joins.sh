#!/bin/bash
# Finding 140, addendum 4 (docs/preregistration/2026-11-27_afv_generator_seam_repair.md): main, the outcome-checked
# trim (c8c642293) and the joins-only trim (the owner's villa branch fiber-trim-outcome-check at a18fa07c1), all with
# villa #2434, on finding 140's cached per-block fiber fields, then finding 107's 1024³ zone, then the record, written
# once. A finished cube is skipped; a cube whose main or checked row does not reproduce addendum 3's stops the run.
#
#   OUT=DIR PIN=DIR bash repro/fibers/run_afv_generator_seam_joins.sh
#
# PIN holds the checked extend/stitch.py (stitch_c8c642293.py, 6f73a0f5…) and the joins-only one (stitch_a18fa07c1.py,
# 2b184716…: stitch_c8c642293.py with the stitch.py part of repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch
# applied). PKG is addendum 2's package: #1934's with repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${OUT:?an output directory}"
PIN="${PIN:?the directory of pinned stitch.py files}"
GEN=/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen
PY=$GEN/venv/bin/python
PR=$GEN/pr1934/vesuvius/src
PKG="${PKG:-$GEN/pr1934_2434/vesuvius/src}"
SCRIPT="$REPO/scripts/afv_generator_seam_repair.py"
A3="$REPO/reports/afv_generator_seam_outcome_check.json"
RUN=(env HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES="" nice -n 10 "$PY" -I "$SCRIPT")
JOINS=(--out "$OUT" --pr "$PKG" --pr1934 "$PR" --checked "$PIN/stitch_c8c642293.py"
       --joins "$PIN/stitch_a18fa07c1.py" --a3 "$A3")
reproduced() { "$PY" -I -c "import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))['reproduced'] else 1)" "$1"; }
echo "A4_START $(git -C "$REPO" rev-parse HEAD) $(date -Is)"
SPECS=$("$PY" -I -c "import sys; sys.path.insert(0, '$REPO/scripts'); import afv_generator_seam_repair as r; print(*[s + ':' + c for s, (cs, _k) in r.SETS.items() for c in cs])")
for spec in $SPECS; do
  set_=${spec%%:*}; cube=${spec##*:}
  result="$OUT/$set_/$cube/result.json"
  [ -f "$result" ] && { echo "SKIP $spec"; continue; }
  fields=$GEN/$([ "$set_" = scroll3 ] && echo block_seams || echo seam_confirmation)
  echo "RUN $spec $(date -Is)"
  "${RUN[@]}" joins "$set_" "$cube" --fields "$fields" "${JOINS[@]}" || echo "FAILED $spec"
  if [ -f "$result" ] && ! reproduced "$result"; then echo "GATE_FAILED $spec"; exit 1; fi
done
if [ ! -f "$OUT/zone/result.json" ]; then
  echo "RUN zone $(date -Is)"
  "${RUN[@]}" zonejoins --work "$GEN/default_zone" "${JOINS[@]}" || echo "FAILED zone"
fi
"$PY" -I "$SCRIPT" recordjoins --out "$OUT" --record "$REPO/reports/afv_generator_seam_joins.json"
echo "A4_DONE $(date -Is)"
