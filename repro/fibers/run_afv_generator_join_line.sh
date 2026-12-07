#!/bin/bash
# Finding 140, addendum 10 (docs/preregistration/2026-11-27_afv_generator_seam_repair.md): main and the trim's join
# line at 0.8 voxels (the owner's villa branch fiber-trim-join-identity at a3ada154c, on the crossing gate), both with
# villa #2434, on finding 140's cached per-block fiber fields, then finding 107's 1024³ zone, then the record, written
# once. A finished cube is skipped; a cube whose main row does not reproduce addendum 9's stops the run.
#
#   OUT=DIR LINE=FILE bash repro/fibers/run_afv_generator_join_line.sh
#
# LINE is the line's pinned extend/stitch.py (stitch_a3ada154c.py, 12e1560b…). PKG is addendum 2's package: #1934's
# with repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${OUT:?an output directory}"
LINE="${LINE:?the pinned stitch.py of the line}"
GEN=/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen
PY=$GEN/venv/bin/python
PR=$GEN/pr1934/vesuvius/src
PKG="${PKG:-$GEN/pr1934_2434/vesuvius/src}"
SCRIPT="$REPO/scripts/afv_generator_join_line.py"
A9="$REPO/reports/afv_generator_join_identity_gate.json"
RUN=(env HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES="" nice -n 10 "$PY" -I "$SCRIPT")
ARGS=(--out "$OUT" --pr "$PKG" --pr1934 "$PR" --line "$LINE" --a9 "$A9")
reproduced() { "$PY" -I -c "import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))['reproduced'] else 1)" "$1"; }
echo "A10_START $(git -C "$REPO" rev-parse HEAD) $(date -Is)"
SPECS=$("$PY" -I -c "import sys; sys.path.insert(0, '$REPO/scripts'); import afv_generator_seam_repair as r; print(*[s + ':' + c for s, (cs, _k) in r.SETS.items() for c in cs])")
for spec in $SPECS; do
  set_=${spec%%:*}; cube=${spec##*:}
  result="$OUT/$set_/$cube/result.json"
  [ -f "$result" ] && { echo "SKIP $spec"; continue; }
  fields=$GEN/$([ "$set_" = scroll3 ] && echo block_seams || echo seam_confirmation)
  echo "RUN $spec $(date -Is)"
  "${RUN[@]}" cube "$set_" "$cube" --fields "$fields" "${ARGS[@]}" || echo "FAILED $spec"
  if [ -f "$result" ] && ! reproduced "$result"; then echo "GATE_FAILED $spec"; exit 1; fi
done
if [ ! -f "$OUT/zone/result.json" ]; then
  echo "RUN zone $(date -Is)"
  "${RUN[@]}" zone --work "$GEN/default_zone" "${ARGS[@]}" || echo "FAILED zone"
fi
"$PY" -I "$SCRIPT" record --out "$OUT" --a9 "$A9" --record "$REPO/reports/afv_generator_join_line.json"
echo "A10_DONE $(date -Is)"
