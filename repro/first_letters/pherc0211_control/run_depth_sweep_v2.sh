#!/usr/bin/env bash
# Cleanup wrapper for finding 135. The registered driver keeps its original
# inputs, checks, one-run guard, step statuses and normal GPU peak reporting.
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
  echo "Execute this launcher in its own shell." >&2
  return 2
fi

# The driver sets SMI=$! only after its input checks. Never use an inherited PID.
unset SMI
sampler_active() {
  local pid
  for pid in $(jobs -pr) $(jobs -ps); do
    [[ $pid == "$SMI" ]] && return 0
  done
  return 1
}

stop_sampler() {
  [[ -n ${SMI:-} ]] || return 0
  if sampler_active; then
    kill -TERM "$SMI" 2>/dev/null || :
    local attempt
    for ((attempt = 0; attempt < 20; attempt++)); do
      sampler_active || break
      sleep 0.05
    done
    if sampler_active; then
      kill -KILL "$SMI" 2>/dev/null || :
    fi
  fi
  wait "$SMI" 2>/dev/null || :
}

# Source the sibling so the EXIT handler owns the sampler and can reap it.
trap stop_sampler EXIT
. "$(dirname "$0")/run_depth_sweep.sh"
