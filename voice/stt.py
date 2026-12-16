#!/usr/bin/env python3
"""Speech-to-text worker for the WhatsApp bridge (faster-whisper, multilingual `small`, int8, CPU).

Long-lived mode (used by index.js): `stt.py --worker`. Reads one JSON object per line on stdin,
{"id": 1, "path": "/tmp/x.wav"}, and writes one JSON line per request on stdout:
{"id": 1, "ok": true, "text": "...", "language": "en", "duration": 6.2, "secs": 3.1}.
One-shot mode for testing: `stt.py file.wav` prints the transcript.
Runs offline (HF_HUB_OFFLINE=1); the model must already be in ~/.cache/huggingface/hub.
"""
import json
import os
import sys
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
MODEL = os.environ.get("STT_MODEL", "small")
THREADS = int(os.environ.get("STT_THREADS", max(1, (os.cpu_count() or 2) // 2)))

out = sys.stdout
sys.stdout = sys.stderr  # keep library prints off the protocol channel

from faster_whisper import WhisperModel  # noqa: E402

t0 = time.time()
model = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=THREADS)
print(f"stt: loaded {MODEL} in {time.time() - t0:.1f}s, {THREADS} threads", file=sys.stderr, flush=True)


def transcribe(path):
    t = time.time()
    segments, info = model.transcribe(path, language=None, beam_size=5, vad_filter=True,
                                      without_timestamps=True, condition_on_previous_text=False)
    text = " ".join(s.text.strip() for s in segments).strip()
    return {"text": text, "language": info.language, "duration": round(info.duration, 2),
            "secs": round(time.time() - t, 2)}


def reply(obj):
    out.write(json.dumps(obj, ensure_ascii=False) + "\n")
    out.flush()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "--worker":
        r = transcribe(sys.argv[1])
        print(f"[{r['language']}, {r['duration']}s audio, {r['secs']}s] ", file=sys.stderr)
        reply({"ok": True, **r})
        sys.exit(0)
    reply({"ready": True})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = {}
        try:
            req = json.loads(line)
            reply({"id": req.get("id"), "ok": True, **transcribe(req["path"])})
        except Exception as e:  # report and keep serving
            reply({"id": req.get("id"), "ok": False, "error": f"{type(e).__name__}: {e}"[:500]})
