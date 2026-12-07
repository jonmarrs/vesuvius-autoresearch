#!/usr/bin/env bash
# Finding 143, end to end (docs/preregistration/2026-12-06_ink3d_v3_student.md). Each step writes its output once
# and is skipped when that output exists, so the script can be rerun after a stop; a failed step stops it.
#   boxes -> windings -> teacher -> labels -> CT chunks -> smoke runs -> budget -> training -> scores
# Run detached (systemd-run --user), beside the loop. Logs: $INK3D/logs/pilot.log.
set -u
. "$(dirname "$0")/env.sh"
H=$INK3D_HERE
P=$INK3D/pilot
W=$BAND/work
VOL=$INK3D/volumes/PHerc0125_9.362um.zarr
SHAPE="20840 8387 8387"
mkdir -p "$P"
ink3d_check_villa || exit 2
ink3d_check_ckpt || exit 2
step() { echo "STEP $1 $(date -Is)"; }
die() { echo "FAILED $1 $(date -Is)" >&2; exit 1; }

step boxes
[ -s "$P/boxes.json" ] || villa_py "$H/lift.py" boxes "$W" fulldense "$P/boxes.json" \
  --side 512 --z-centre 11000 --count 6 --seed 143 --min-points 15000 || die boxes
[ -s "$P/boxes_heldout.json" ] || villa_py "$H/pilot.py" split "$P/boxes.json" "$P/boxes_train.json" "$P/boxes_heldout.json" || die split

step windings
[ -s "$P/windings.txt" ] || villa_py "$H/pilot.py" windings "$W" fulldense "$P/boxes.json" "$P/windings.txt" || die windings

step teacher
bash "$H/run_teacher.sh" "$P/windings.txt" "$P/teacher" || die teacher

step labels
for part in train heldout; do
  [ -s "$P/labels_$part.parquet" ] || villa_py "$H/lift.py" labels "$W" fulldense "$P/teacher" \
    "$P/boxes_$part.json" "$P/labels_$part.parquet" --shift 0.5 --stride 4 || die "labels $part"
done

step ct
[ -s "$P/plan_train.json" ] || {
  villa_py "$H/pilot.py" points "$P/labels_train.parquet" "$P/points_train.npy" &&
  villa_py "$H/chunks.py" plan "$P/plan_train.json" --points "$P/points_train.npy" --margin 321 \
    --shape $SHAPE --below-z "$RESERVED_Z"; } || die "plan train"
[ -s "$P/plan_heldout.json" ] || {
  villa_py "$H/pilot.py" points "$P/labels_heldout.parquet" "$P/points_heldout.npy" &&
  villa_py "$H/chunks.py" plan "$P/plan_heldout.json" --points "$P/points_heldout.npy" --margin 136 \
    --shape $SHAPE --below-z "$RESERVED_Z"; } || die "plan heldout"
villa_py "$H/pilot.py" covered "$P/labels_train.parquet" "$P/plan_train.json" --shape $SHAPE || die covered
for part in train heldout; do
  villa_py "$H/chunks.py" fetch "$TRAIN_VOLUME_URL" "$VOL" "$P/plan_$part.json" --threads 16 || die "fetch $part"
done

step smoke
if [ ! -s "$P/budget.json" ]; then
  SMOKES=()
  for B in 8 4 2; do
    [ -s "$P/smoke_b$B/smoke.json" ] || bash "$H/run_train.sh" smoke "$P/smoke_b$B" "$B"
    [ -s "$P/smoke_b$B/smoke.json" ] && SMOKES+=("$P/smoke_b$B/smoke.json")
    villa_py "$H/pilot.py" budget "$P/budget.json" "${SMOKES[@]}" 2>/dev/null && break
  done
  [ -s "$P/budget.json" ] || die budget
fi
B=$("$PY" -c "import json; print(json.load(open('$P/budget.json'))['batch_size'])")
U=$("$PY" -c "import json; print(json.load(open('$P/budget.json'))['updates'])")

step train
[ -s "$P/run/checkpoint-$U.pt" ] || bash "$H/run_train.sh" full "$P/run" "$B" "$U" || die train

step score
[ -s "$P/student_9366.json" ] || bash "$H/run_bench.sh" "$P/run/checkpoint-$U.pt" "$P/student_9366.json" || die score
[ -s "$P/agree_student.json" ] || villa_py "$H/pilot.py" agree "$P/run/checkpoint-$U.pt" \
  "$P/labels_heldout.parquet" "$VOL" "$P/agree_student.json" || die "agree student"
[ -s "$P/agree_stos.json" ] || villa_py "$H/pilot.py" agree "$STOS_CKPT" \
  "$P/labels_heldout.parquet" "$VOL" "$P/agree_stos.json" || die "agree stos"
echo "PILOT_DONE $(date -Is)"
