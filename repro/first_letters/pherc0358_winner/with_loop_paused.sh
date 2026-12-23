#!/usr/bin/env bash
# Runs a command with this machine's training loop paused: with_loop_paused.sh SECONDS COMMAND [ARGS...]
# 1 waits for the loop's current training run to end; 2 stop.sh; 3 the command, at most SECONDS; 4 removes .loop_paused, so
# that the cron watchdog restarts the loop within 5 minutes in cron's own cgroup. Step 4 also runs if the command fails.
set -u
REPO=/home/jon/openclaw-workspace/Neo-VM/projects/vesuvius-autoresearch
LIMIT=${1:?seconds}; shift
log() { echo "$(date -Is) $*"; }
training() { pgrep -f 'scripts/training/train.py' > /dev/null; }
[ -e "$REPO/.loop_paused" ] && { log "loop already paused by someone else: not touching it"; exit 5; }
end=$(($(date +%s) + 4500))
while training; do
    [ "$(date +%s)" -lt "$end" ] || { log "training run still going after 75 min; nothing stopped"; exit 4; }
    sleep 2
done
resume() { rm -f "$REPO/.loop_paused"; log "LOOP_UNPAUSED"; }
trap resume EXIT
bash "$REPO/stop.sh"; log "LOOP_STOPPED rc=$?"
training && { log "a training run is still going after stop.sh: not run"; exit 6; }
timeout "$LIMIT" "$@"; rc=$?
log "COMMAND_EXIT $rc"
exit $rc
