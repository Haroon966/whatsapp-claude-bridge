#!/bin/sh
# Send a file under the bridge folder to the owner. Usage: ./notify-file.sh /abs/path [caption] [image|document]
[ -n "$1" ] || { echo 'usage: notify-file.sh /abs/path [caption] [image|document]' >&2; exit 2; }
payload=$(node -e 'process.stdout.write(JSON.stringify({path: process.argv[1], caption: process.argv[2] || undefined, as: process.argv[3] || "document"}))' "$1" "$2" "$3")
curl -sS --max-time 120 -X POST -H 'content-type: application/json' --data-binary "$payload" http://127.0.0.1:8790/notify-file
echo
