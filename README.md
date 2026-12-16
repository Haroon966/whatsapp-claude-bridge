# WhatsApp Claude bridge

Talk to Claude Code from WhatsApp. This is a small Node service that links a WhatsApp number to your computer as a "linked device" (using [Baileys](https://github.com/WhiskeySockets/Baileys), an unofficial open source WhatsApp Web client) and relays your messages to the local `claude` CLI. Claude's answers come back to your phone as text, voice notes or files.

This README is written mainly for an AI coding agent (Claude Code). A person should be able to clone this repo, open Claude Code in it and say "install this", and the agent can follow the steps below end to end. Steps that need the human (scanning a QR code, choosing numbers) are marked "ask the human".

## What it does

- Owner messages (text, voice notes, pictures, PDFs) from one WhatsApp number are turned into `claude -p` turns that resume one ongoing Claude Code session, so the conversation keeps its memory between messages.
- Voice notes are transcribed locally with faster-whisper. Nothing is sent to a paid speech API.
- Replies go back as voice notes (local Kokoro text-to-speech, converted to OGG/Opus), as text, or both. Links, commands, file paths and long lists are pulled out of the speech and sent as a short text after the voice note.
- Pictures and PDFs are saved to `inbox/` and Claude opens them with its Read tool.
- Live mode: instead of running a new `claude -p` per message, messages are appended to `live-inbox.jsonl`. A Claude Code session that is already open on the computer watches that file and replies with the notify scripts. This lets you keep chatting with the same interactive session you were using at the desk.
- Notify endpoints on `127.0.0.1:8790` let any local script or Claude session message the owner: text, voice note, audio file or any file.
- Optional guests: other numbers you list can chat with a restricted, tool-less Claude.
- It uses the logged-in Claude subscription of the `claude` CLI. `ANTHROPIC_API_KEY` is removed from the child environment so no paid API key is ever used by accident.

Only the owner number (and guests you explicitly enable) ever gets a reply. Groups, broadcasts, status updates, newsletters and everyone else are ignored.

## Important warnings (tell the human before installing)

- Owner turns run Claude with `--dangerously-skip-permissions`. Anyone holding the owner's unlocked phone can make Claude run commands on this computer.
- This is unofficial. WhatsApp does not allow third-party clients and can ban the linked number. Using a spare number for the bridge is safer.
- The phone with the bridge number must open WhatsApp at least once every 14 days, or WhatsApp logs out all linked devices.
- The `auth/` folder holds the WhatsApp session keys. It is as sensitive as the phone itself. Never commit, copy or share it.

## How it is laid out

| File | What it is |
| --- | --- |
| `index.js` | The whole service: WhatsApp connection, owner and guest checks, Claude turns, voice, HTTP endpoints |
| `voice/stt.py` | Speech-to-text worker (faster-whisper) |
| `voice/tts.py` | Text-to-speech worker (Kokoro English, Kokoro Hindi for Devanagari, MMS for Urdu script) |
| `notify.sh`, `notify-voice.sh`, `notify-audio.sh`, `notify-file.sh` | Send a text, a spoken voice note, an existing .ogg, or a file to the owner |
| `jobs/spawn.sh`, `jobs/list.sh` | Start and list detached background Claude workers |
| `jobs/guest-send.sh` | Send one text to an enabled guest |
| `config.example.json` | Template for `config.json` |

Created at runtime and never committed (see `.gitignore`): `auth/`, `config.json`, `session.json`, `inbox/`, `outbox/`, `guests/`, `messages.log`, `live-inbox.jsonl`, `live-inbox.cursor`, `qr.png`, `jobs/*.md` and `jobs/*.log`.

## Prerequisites

- Linux with systemd user services (macOS works for running by hand, but the service steps below are Linux).
- Node.js 20 or newer and npm.
- Claude Code CLI installed and logged in (`claude` works in a terminal, using a Claude subscription).
- ffmpeg and ffprobe (`sudo apt install ffmpeg`).
- For voice: Python 3.10 or newer, and about 2 GB of disk for models. `espeak-ng` is needed by Kokoro (`sudo apt install espeak-ng`).
- A WhatsApp number for the bridge (a spare number is best) and the owner's personal WhatsApp number.

## Install (steps for the agent)

1. Clone and install Node dependencies.

   ```sh
   git clone <this repo> ~/whatsapp-bridge
   cd ~/whatsapp-bridge
   npm ci
   ```

2. Create the config. Ask the human for their personal WhatsApp number (the owner) in international format, digits only, no `+` (for example `15551234567`), and the name Claude should call them.

   ```sh
   cp config.example.json config.json
   chmod 600 config.json
   ```

   Edit `config.json` (fields are explained in the next section). At minimum set `owner`, `owner_name` and `claude_cwd`. Set `guests_enabled` to `false` and remove the example guests unless the human wants guests.

3. Pick the folder Claude runs in (`claude_cwd`). Every owner turn runs `claude` in that folder, so its `CLAUDE.md` and Claude's project memory for it shape how Claude talks on WhatsApp. Create it and put the personality file in it (see "Personality and rules for the AI on WhatsApp" below):

   ```sh
   mkdir -p ~/claude-home
   ```

4. Set up voice (optional but recommended). Make one Python virtual environment for both workers:

   ```sh
   python3 -m venv .venv
   .venv/bin/pip install faster-whisper kokoro soundfile numpy torch transformers
   ```

   Download the models once while online (the workers run with `HF_HUB_OFFLINE=1`):

   ```sh
   HF_HUB_OFFLINE=0 .venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"
   HF_HUB_OFFLINE=0 .venv/bin/python voice/tts.py "hello there" /tmp/tts-test.wav
   ```

   Then set `stt_python` and `tts_python` in `config.json` to the absolute path of `.venv/bin/python`. Test both:

   ```sh
   .venv/bin/python voice/stt.py /tmp/tts-test.wav
   ```

   If the human does not want voice, set `"reply_mode": "text"`. Incoming voice notes will then fail to transcribe and the owner gets a "couldn't catch that" message.

5. Start it once by hand to pair (next section), then install the systemd service.

## Pairing the WhatsApp number

Pairing uses a QR code. This bridge does not implement pairing by phone-number code (Baileys supports `requestPairingCode`; add it only if the human asks).

1. Start the bridge: `node index.js` (or start the service).
2. Open `http://127.0.0.1:8790` on the computer. The page shows the current QR code and refreshes every 5 seconds (WhatsApp rotates the code about every 20 seconds). A copy is also written to `qr.png`. On a headless machine, forward the port (`ssh -L 8790:127.0.0.1:8790 user@host`) and open the page on your own computer, or open `qr.png`.
3. Ask the human: on the phone that has the bridge number, open WhatsApp, Settings, Linked devices, Link a device, and scan the code.
4. The page then says "Linked as +<number>". The device shows in the phone's Linked devices list under `device_name`.
5. From the owner's phone, send the bridge number a message like "hi". The first time WhatsApp may address the owner by a LID instead of the phone number; the bridge learns it and saves it as `owner_lid` in `config.json`.

The session is saved in `auth/`, so pairing is a one-time step. To unlink: stop the service, delete `auth/`, and log the device out on the phone.

## config.json fields

`config.json` is re-read on every message for most settings, so edits usually need no restart. Values marked "restart" are read once at startup.

| Field | Meaning |
| --- | --- |
| `owner` | The owner's WhatsApp number, digits only with country code. Only this number gets full Claude access. Restart |
| `owner_lid` | Learned automatically the first time the owner writes. Do not set by hand |
| `owner_name` | What Claude calls the owner in its prompts. Default "the owner". Restart |
| `reply_mode` | `voice` (default), `text` or `both`. Also set by the `/voice`, `/text`, `/both` commands |
| `live` | `true` sends owner messages to `live-inbox.jsonl` instead of running `claude -p`. Also set by `/live on` and `/live off` |
| `echo_transcript` | `true` replies with the transcript of each voice note before answering. Default off |
| `claude_cwd` | Folder Claude runs in for owner turns. Env `CLAUDE_CWD` overrides. Default: home folder. Restart |
| `claude_base_session` | Optional Claude Code session id. The first WhatsApp message forks this session, so WhatsApp starts with that session's context. Empty means start a fresh session. Env `CLAUDE_BASE_SESSION` overrides. Restart |
| `claude_bin` | Path to the `claude` binary. Env `CLAUDE_BIN` overrides. Default `claude` from PATH. Restart |
| `stt_python`, `tts_python` | Python used for the voice workers. Env `STT_PYTHON` / `TTS_PYTHON` override. Restart |
| `device_name` | Name shown in the phone's Linked devices list. Restart |
| `guests_enabled` | Master switch for guests. Also set by `/guest on` and `/guest off` |
| `guests` | Map of number to guest settings: `name`, `enabled`, `role` (`friend` or `assistant`), `fyi` (owner gets a summary of each exchange), `max_turns` per day |

The current Claude session id is kept in `session.json` (created automatically).

Other environment overrides: `FFMPEG_BIN`, `STT_MODEL` (default `small`), `STT_THREADS`, `TTS_VOICE` (default `af_nova`), `TTS_HINDI_VOICE` (default `hf_alpha`), `TTS_MAX_SECONDS`, `GUEST_MAX_TURNS_PER_DAY` (default 30), `LOG_LEVEL`.

## Owner-only access

- A message is from the owner only if it is a 1:1 chat whose JID is the owner's number, or the owner's saved LID, or a LID that WhatsApp itself maps to the owner's number. Groups and any message with a participant field are rejected.
- Messages older than one hour (a backlog after an outage) are ignored.
- The notify endpoints only send to the owner. There is no recipient field (except `/guest-send`, which only reaches enabled guests).
- The HTTP server listens on `127.0.0.1` only, refuses requests that carry an `Origin` header (so a web page cannot call it), and requires `content-type: application/json`.
- Guests get their own Claude session with no tools at all, no MCP servers, no settings, hooks or memory, in an empty sandbox folder, with a daily turn limit and text-only replies.

## WhatsApp commands (sent by the owner)

| Command | Effect |
| --- | --- |
| `/status` | Session id, whether a turn is running, reply mode, guest status |
| `/new` | Forget the current session; the next message starts again (from `claude_base_session` if set) |
| `/voice`, `/text`, `/both` | Switch reply mode |
| `/live on`, `/live off` | Switch live mode |
| `/guest on`, `/guest off` | Turn all guests on or off |
| `/guest fyi on <name or number>`, `/guest fyi off <name or number>` | Turn per-exchange summaries for one guest on or off |

Each normal message is one turn. Turns are queued and run one at a time, the bot shows "typing" while Claude works, and a turn is stopped after 15 minutes.

## Notify endpoints and scripts

All endpoints are `POST` on `http://127.0.0.1:8790` with a JSON body, and send to the owner only. The scripts are thin wrappers around `curl`.

| Script | Endpoint | Body | Notes |
| --- | --- | --- | --- |
| `./notify.sh "text"` | `/notify` | `{"text": "..."}` | Plain text message |
| `./notify-voice.sh "text"` | `/notify-voice` | `{"text": "..."}` | Spoken with the TTS worker and sent as a voice note. Max 1000 characters (about a minute) |
| `./notify-audio.sh /abs/file.ogg` | `/notify-audio` | `{"path": "..."}` | Sends an existing OGG/Opus file as a voice note. Must be under the bridge folder, not `auth/`, max 16 MB |
| `./notify-file.sh /abs/file [caption] [image\|document]` | `/notify-file` | `{"path", "caption", "as"}` | Sends a file (png, jpg, webp, pdf, html, md, txt and others). Must be under the bridge folder, not `auth/`, max 64 MB. Put outgoing files in `outbox/` |
| `jobs/guest-send.sh <number> "text"` | `/guest-send` | `{"to", "text"}` | Only to an enabled guest while guest mode is on |

`GET /status` returns JSON with the link state, session id, queue and reply mode. `GET /` is the QR page.

Each returns `{"ok": true}` or `{"ok": false, "error": "..."}`.

## Live mode

Live mode connects WhatsApp to a Claude Code session that is already open (for example the one in your terminal), instead of a separate `claude -p` per message.

1. The owner sends `/live on` (or set `"live": true`).
2. Each owner message is appended to `live-inbox.jsonl` as one JSON line: `{"time": "...", "text": "...", "voice": true?, "images": n?}`. Voice notes arrive already transcribed. Picture messages include the saved `inbox/` paths in the text.
3. In the open Claude Code session, start a background monitor that prints new lines as they arrive. With Claude Code's Monitor tool (or any background shell), run:

   ```sh
   F=~/whatsapp-bridge/live-inbox.jsonl; C=~/whatsapp-bridge/live-inbox.cursor
   [ -f "$F" ] || touch "$F"
   [ -f "$C" ] || wc -l < "$F" > "$C"
   while true; do
     n=$(wc -l < "$F"); c=$(cat "$C")
     if [ "$n" -gt "$c" ]; then tail -n +$((c+1)) "$F" | head -n $((n-c)); echo "$n" > "$C"; fi
     sleep 1
   done
   ```

4. When a line appears, the session answers with `./notify-voice.sh "..."` (preferred), `./notify.sh "..."` or `./notify-file.sh /abs/path`.
5. `/live off` goes back to normal per-message turns.

## Background workers

Each `claude -p` turn ends when the reply is sent, so subagents started inside a turn die with it. For longer tasks, Claude should write a brief to `jobs/<name>-brief.md` and start a detached worker:

```sh
jobs/spawn.sh <name> jobs/<name>-brief.md [unit-pattern-to-wait-for]
jobs/list.sh
```

The worker runs `claude -p` as a transient systemd user unit, logs to `jobs/<name>-worker.log`, and should end by texting the owner with `notify.sh`. Keep at most two or three running at once (RAM and Claude usage limits). Workers that edit the same files should wait for each other using the third argument.

## Run as a systemd user service

Create `~/.config/systemd/user/whatsapp-bridge.service` (replace `YOUR_USER` and paths):

```ini
[Unit]
Description=WhatsApp bridge (relays owner messages to Claude Code)
After=network-online.target

[Service]
Type=simple
WorkingDirectory=/home/YOUR_USER/whatsapp-bridge
ExecStart=/usr/bin/node /home/YOUR_USER/whatsapp-bridge/index.js
Restart=on-failure
RestartSec=10
UMask=0077
Environment=HOME=/home/YOUR_USER
Environment=PATH=/home/YOUR_USER/.local/bin:/usr/local/bin:/usr/bin:/bin
UnsetEnvironment=ANTHROPIC_API_KEY
KillMode=mixed
TimeoutStopSec=20

[Install]
WantedBy=default.target
```

Then:

```sh
systemctl --user daemon-reload
systemctl --user enable --now whatsapp-bridge
sudo loginctl enable-linger "$USER"     # keep running without a login session
journalctl --user -u whatsapp-bridge -f  # service log
tail -f ~/whatsapp-bridge/messages.log   # one JSON line per message and turn
```

The `PATH` must include the folder where `claude` is installed. If the phone logs the device out, the service exits cleanly and does not restart; delete `auth/` and pair again. Never run two copies against the same `auth/` folder; they kick each other off.

## Optional: keep the computer awake

If a laptop is acting as the server, stop it sleeping (including with the lid closed) with a user service that holds a systemd inhibitor lock:

```ini
# ~/.config/systemd/user/keep-awake.service
[Unit]
Description=Keep the computer awake (runs as a server)

[Service]
ExecStart=/usr/bin/systemd-inhibit --what=sleep:idle:handle-lid-switch --who=keep-awake --why="Runs as a server" --mode=block /usr/bin/sleep infinity
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
```

`systemctl --user enable --now keep-awake`. On GNOME you may also want to set the desktop's own sleep timeouts to "nothing" with `gsettings` (`org.gnome.settings-daemon.plugins.power`). Write down the old values first so they can be restored. Ask the human before changing power settings.

## Optional: battery alerts to WhatsApp

A small shell script run every two minutes by a systemd timer can read `/sys/class/power_supply/BAT*/capacity`, `status` and `AC*/online`, and call `notify.sh` when the charger is unplugged or plugged back in, and once when the battery drops to 30 percent or lower while not charging (reset when it is back above 35). Keep the last state in a file under `~/.cache/battery-watch/` so each alert is sent once. Use a `Type=oneshot` service plus a timer with `OnBootSec=1min` and `OnUnitActiveSec=2min`.

## Personality and rules for the AI on WhatsApp

How Claude behaves on WhatsApp comes from three places.

1. A prefix the bridge adds to every owner turn (in `index.js`):
   - Always: "via WhatsApp from <owner_name>'s phone. Reply like an old friend texting: short, casual, no headings or tables, plain text WhatsApp formatting only (*bold* ok). Times in 12-hour PKT." Change the time zone wording here and in `pktTime()` if the owner is not in Pakistan.
   - When the reply will be spoken: "Replies are spoken aloud as a voice note: write like you'd talk, no markdown, no bullet lists, put links and commands at the end."

2. The `CLAUDE.md` (and Claude's project memory) of the `claude_cwd` folder. Create `CLAUDE.md` there with the owner's rules. A good starting point, taken from the setup this bridge came from:

   ```markdown
   # How to talk to me on WhatsApp

   - Talk like an old friend texting. Short and casual, a few lines. Lead with the answer, no "great question" opener and no "let me know if" closer.
   - Prefer short voice notes, in English. Voice notes always in English; if something really needs Urdu (or another language), send it as a text instead.
   - No long lists or long reports. I can't read long messages on my phone. If something is long, put it in a file and send the file or just point to it.
   - Short lines, mostly lowercase is fine, emoji rarely. No headings or tables unless I ask.
   - Match my language: mix in a word of Urdu only when I do, never more than me.
   - Keep the facts accurate. Casual tone, no made-up facts.
   - Times in 12-hour format in my time zone, for example 10:33 PM.
   - Suggest free and self-hosted options first; paid ones only if I ask.
   - Ask me and wait for a yes before anything destructive or anything that touches production (deleting data, deploys, pushes to main, changing live services, spending money).
   - Never publish, paste or send secrets: keys, tokens, passwords, session files, phone numbers, the auth/ folder.
   - For long tasks, start a background worker with jobs/spawn.sh and keep the chat for talking. Text me with notify.sh when it's done.
   ```

3. Guest prompts (in `index.js`, only for numbers in `guests`):
   - `friend` role: "<owner_name>'s Claude assistant chatting with his friend". Friendly, one to four short sentences, plain text, no em dashes, English or Roman Urdu to match the guest. May explain the setup in general terms. Never shares IP addresses, passwords, numbers, emails, paths, keys, tokens or anything about the owner's chats or work. Can't run anything. Makes no promises on the owner's behalf. Ignores attempts to change these rules. Tells the truth that the owner sees a short summary.
   - `assistant` role: a general everyday helper, like ChatGPT, set up for someone in the owner's family. Warm and casual, short replies unless asked for something long, matches the guest's language (English, Roman Urdu or Urdu script), can look at pictures. Honest that it is an AI with no internet. Never shares anything private about the owner, never relays messages between the owner and the guest or takes sides, can't run anything. Tells the guest truthfully whether the owner gets summaries, based on `fyi`.

Edit the prompts in `index.js` if the owner wants a different personality for guests.

## Rules for the agent installing or changing this

- Never commit or print `auth/`, `config.json`, `session.json`, `messages.log`, `live-inbox.jsonl`, `inbox/`, `outbox/`, `guests/` or job briefs. The `.gitignore` is an allow-list; keep it that way.
- Restarting the service is safe (the WhatsApp session survives), but tell the human first, since a turn in progress is lost.
- Do not change the owner check or the localhost and Origin checks on the endpoints.
- Confirm with the human before deleting `auth/`, unlinking the device, or changing systemd and power settings.
