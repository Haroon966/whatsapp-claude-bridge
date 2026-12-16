#!/bin/sh
# Send an existing OGG/Opus file under the bridge folder to the owner as a WhatsApp voice note.
# Usage: ./notify-audio.sh /abs/path/under/whatsapp-bridge/file.ogg
[ -n "$1" ] || { echo 'usage: notify-audio.sh /abs/path.ogg' >&2; exit 2; }
payload=$(node -e 'process.stdout.write(JSON.stringify({path: process.argv[1]}))' "$1")
curl -sS --max-time 120 -X POST -H 'content-type: application/json' --data-binary "$payload" http://127.0.0.1:8790/notify-audio
echo
