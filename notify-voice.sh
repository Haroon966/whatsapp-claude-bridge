#!/bin/sh
# Send a WhatsApp voice note to the bridge owner (only the owner; no recipient can be given).
# The text is spoken with the bridge's TTS (Kokoro) and sent as OGG/Opus ptt. Max 1000 chars.
# Usage: ./notify-voice.sh "message text"
[ -n "$1" ] || { echo 'usage: notify-voice.sh "text"' >&2; exit 2; }
payload=$(node -e 'process.stdout.write(JSON.stringify({text: process.argv[1]}))' "$1")
curl -sS --max-time 300 -X POST -H 'content-type: application/json' --data-binary "$payload" http://127.0.0.1:8790/notify-voice
echo
