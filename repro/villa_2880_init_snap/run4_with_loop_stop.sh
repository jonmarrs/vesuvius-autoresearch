#!/usr/bin/env bash
# PROTOCOL_4.md's run, with the owner's go (2026-12-19: stop the autoresearch loop when its current cycle ends, run
# the eight fits, restart it). 1 wait for the loop's training run to end; 2 ./stop.sh (the loop defers the stop until
# the cycle is recorded); 3 run4.sh; 4 remove .loop_paused so the cron watchdog (every 5 min) restarts the loop the
# usual way, in cron's cgroup. Step 4 also runs if anything after step 2 fails.
set -u
REPO=/home/jon/openclaw-workspace/Neo-VM/projects/vesuvius-autoresearch
D=/home/jon/openclaw-workspace/Neo-VM/spiral_out/init_snap_2880
log() { echo "$(date -Is) $*"; }
training() { pgrep -f 'scripts/training/train.py' >/dev/null; }
loop_status() { python3 "$REPO/scripts/loop_control.py" status; echo "(status rc $?)"; }

log "ORCH_START; $(loop_status | tr '\n' ' ')"
[ -e "$REPO/.loop_paused" ] && { log "loop already paused by someone else: not touching it"; exit 5; }
end=$(( $(date +%s) + 4500 ))
while training; do
  [ "$(date +%s)" -lt "$end" ] || { log "training run still going after 75 min; nothing stopped"; exit 4; }
  sleep 2
done
log "TRAINING_RUN_ENDED; stopping the loop"
resume() { rm -f "$REPO/.loop_paused"; log "LOOP_UNPAUSED (.loop_paused removed; the watchdog restarts it within 5 min)"; }
trap resume EXIT
bash "$REPO/stop.sh"
log "STOP_EXIT $?; $(loop_status | tr '\n' ' ')"
if training; then log "a training run is still going after stop.sh: no fits"; exit 6; fi
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader | sed "s/^/$(date -Is) GPU before fits: /"
timeout 3600 bash "$D/run4.sh"
log "RUN4_EXIT $?"
