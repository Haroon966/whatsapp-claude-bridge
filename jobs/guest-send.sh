#!/bin/sh
# Send one WhatsApp text to an ENABLED guest (config.json "guests", guest mode on). Any other number is refused.
# Usage: jobs/guest-send.sh <number> "message text"     e.g. jobs/guest-send.sh 923001234567 "hi"
[ -n "$1" ] && [ -n "$2" ] || { echo 'usage: guest-send.sh <number> "text"' >&2; exit 2; }
payload=$(node -e 'process.stdout.write(JSON.stringify({to: process.argv[1], text: process.argv[2]}))' "$1" "$2")
curl -sS -X POST -H 'content-type: application/json' --data-binary "$payload" http://127.0.0.1:8790/guest-send
echo
