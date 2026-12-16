#!/bin/sh
# Send a WhatsApp text to the bridge owner (only the owner; no recipient can be given).
# Usage: ./notify.sh "message text"
[ -n "$1" ] || { echo 'usage: notify.sh "text"' >&2; exit 2; }
payload=$(node -e 'process.stdout.write(JSON.stringify({text: process.argv[1]}))' "$1")
curl -sS -X POST -H 'content-type: application/json' --data-binary "$payload" http://127.0.0.1:8790/notify
echo
