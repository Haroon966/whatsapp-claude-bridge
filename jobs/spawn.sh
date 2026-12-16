#!/bin/sh
# Usage: spawn.sh <job-name> <brief-file> [wait-for-unit-pattern]
# Starts a detached Claude worker for a background job. The worker should end by texting the owner with notify.sh.
name="$1"; brief="$2"; waitfor="$3"
[ -f "$brief" ] || { echo "brief not found: $brief"; exit 1; }
unit="job-$name-$(date +%s)"
dir=$(cd "$(dirname "$0")/.." && pwd)
log="$dir/jobs/$name-worker.log"
cmd="while [ -n \"$waitfor\" ] && systemctl --user list-units --plain --no-legend '$waitfor' | grep -q running; do sleep 20; done; exec ${CLAUDE_BIN:-claude} -p --dangerously-skip-permissions \"\$(cat '$brief')\" > '$log' 2>&1"
systemd-run --user --unit="$unit" --working-directory="$dir" \
  --setenv=HOME="$HOME" --setenv=PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin" \
  /bin/sh -c "$cmd" && echo "started $unit (log: $log)"
