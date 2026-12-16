#!/bin/sh
# Lists running background jobs/workers.
systemctl --user list-units --plain --no-legend 'job-*' 'voice-*' 'urdu-*' 'voicemail-*' | awk '{print $1, $4}'
