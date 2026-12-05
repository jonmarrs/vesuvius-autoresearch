#!/bin/bash
# Finding 140, addendum 9, stage 2 (docs/preregistration/2026-11-27_afv_generator_seam_repair.md): main, the
# join-distance guard (cfd5ae0cf) and the identity gate (the owner's villa branch fiber-trim-join-identity), all with
# villa #2434, on finding 140's cached per-block fiber fields, then finding 107's 1024³ zone, then the record, written
# once. A finished cube is skipped; a cube whose main or guard row does not reproduce addendum 6's or 8's stops the run.
#
#   OUT=DIR PIN=DIR GATE=FILE bash repro/fibers/run_afv_generator_join_identity_gate.sh
#
# PIN holds the guard's extend/stitch.py (stitch_cfd5ae0cf.py, 7911b452…); GATE is the gate's. PKG is addendum 2's
# package: #1934's with repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${OUT:?an output directory}"
PIN="${PIN:?the directory of pinned stitch.py files}"
GATE="${GATE:?the pinned stitch.py of the gate}"
GEN=/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen
PY=$GEN/venv/bin/python
PR=$GEN/pr1934/vesuvius/src
PKG="${PKG:-$GEN/pr1934_2434/vesuvius/src}"
SCRIPT="$REPO/scripts/afv_generator_join_identity_gate.py"
A6="$REPO/reports/afv_generator_seam_copies.json"
A8="$REPO/reports/afv_generator_join_guard.json"
RUN=(env HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES="" nice -n 10 "$PY" -I "$SCRIPT")
ARGS=(--out "$OUT" --pr "$PKG" --pr1934 "$PR" --guard "$PIN/stitch_cfd5ae0cf.py" --gate "$GATE" --a6 "$A6" --a8 "$A8")
reproduced() { "$PY" -I -c "import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))['reproduced'] else 1)" "$1"; }
echo "A9_STAGE2_START $(git -C "$REPO" rev-parse HEAD) $(date -Is)"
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
"$PY" -I "$SCRIPT" record --out "$OUT" --a6 "$A6" --a8 "$A8" --record "$REPO/reports/afv_generator_join_identity_gate.json"
echo "A9_STAGE2_DONE $(date -Is)"
