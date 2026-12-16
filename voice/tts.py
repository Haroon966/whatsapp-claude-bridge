#!/usr/bin/env python3
"""Text-to-speech worker for the WhatsApp bridge.

English (and Roman Urdu) goes through Kokoro-82M (lang "a", TTS_VOICE); text that is mostly
Devanagari goes through Kokoro-82M Hindi (lang "h", TTS_HINDI_VOICE, default hf_alpha); text that is
mostly Arabic script goes through facebook/mms-tts-urd-script_arabic. The Hindi and Urdu models are
loaded on first use. Output is a mono WAV file; index.js
converts it to OGG/Opus with ffmpeg.

Long-lived mode (used by index.js): `tts.py --worker`. Reads JSON lines on stdin,
{"id": 1, "text": "...", "out": "/tmp/x.wav"}, writes JSON lines on stdout:
{"id": 1, "ok": true, "seconds": 12.3, "engine": "kokoro", "secs": 8.1}.
One-shot mode for testing: `tts.py "some text" out.wav`.
Runs offline (HF_HUB_OFFLINE=1); models must already be in ~/.cache/huggingface/hub.
"""
import json
import os
import re
import sys
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
VOICE = os.environ.get("TTS_VOICE", "af_nova")  # cached voices: af_nova, af_alloy, am_puck
HINDI_VOICE = os.environ.get("TTS_HINDI_VOICE", "hf_alpha")
MAX_SECONDS = float(os.environ.get("TTS_MAX_SECONDS", "62"))

out = sys.stdout
sys.stdout = sys.stderr  # keep library prints off the protocol channel

import warnings  # noqa: E402
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
import torch  # noqa: E402
from kokoro import KPipeline  # noqa: E402

torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))
t0 = time.time()
kokoro = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
print(f"tts: loaded kokoro in {time.time() - t0:.1f}s, voice {VOICE}", file=sys.stderr, flush=True)
_urdu = None
_hindi = None

ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
LATIN = re.compile(r"[A-Za-z]")
DEVANAGARI = re.compile(r"[\u0900-\u097F\uA8E0-\uA8FF]")


def hindi_pipeline():
    global _hindi
    if _hindi is None:
        t = time.time()
        _hindi = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M", model=kokoro.model)
        print(f"tts: loaded kokoro hindi in {time.time() - t:.1f}s, voice {HINDI_VOICE}", file=sys.stderr, flush=True)
    return _hindi


def urdu_model():
    global _urdu
    if _urdu is None:
        from transformers import AutoTokenizer, VitsModel
        name = "facebook/mms-tts-urd-script_arabic"
        _urdu = (VitsModel.from_pretrained(name).eval(), AutoTokenizer.from_pretrained(name))
    return _urdu


def synth(text, path):
    t = time.time()
    arabic, latin = len(ARABIC.findall(text)), len(LATIN.findall(text))
    deva = len(DEVANAGARI.findall(text))
    if deva > arabic and deva > latin:
        pipe, voice, engine = hindi_pipeline(), HINDI_VOICE, "kokoro-hindi"
    else:
        pipe, voice, engine = kokoro, VOICE, "kokoro"
    if arabic > latin and arabic >= deva:
        model, tok = urdu_model()
        sr, engine, chunks, total = model.config.sampling_rate, "mms-urdu", [], 0
        # synthesize sentence by sentence so long text does not blow up memory
        for sent in [s for s in re.split(r"(?<=[۔؟!?.\n])\s*", text) if s.strip()]:
            ids = tok(sent, return_tensors="pt")
            if ids["input_ids"].shape[1] == 0:
                continue
            with torch.no_grad():
                w = model(**ids).waveform[0].numpy()
            chunks.append(w)
            total += len(w)
            if total / sr >= MAX_SECONDS:
                break
    else:
        sr, chunks, total = 24000, [], 0
        for _, _, audio in pipe(text, voice=voice, speed=1.0):
            if audio is None:
                continue
            a = audio.numpy() if hasattr(audio, "numpy") else np.asarray(audio)
            chunks.append(a)
            total += len(a)
            if total / sr >= MAX_SECONDS:
                break
    if not chunks:
        raise ValueError("nothing to say")
    audio = np.concatenate(chunks)[: int(MAX_SECONDS * sr)]
    sf.write(path, audio, sr)
    # 64-bar waveform (0-100) for the WhatsApp voice-note bubble
    bars = np.array([np.abs(c).mean() if len(c) else 0.0 for c in np.array_split(audio, 64)])
    peak = bars.max() or 1.0
    waveform = [int(round(100 * v / peak)) for v in bars]
    return {"seconds": round(len(audio) / sr, 2), "engine": engine, "secs": round(time.time() - t, 2),
            "waveform": waveform}


def reply(obj):
    out.write(json.dumps(obj, ensure_ascii=False) + "\n")
    out.flush()


if __name__ == "__main__":
    if len(sys.argv) > 2:
        reply({"ok": True, **synth(sys.argv[1], sys.argv[2])})
        sys.exit(0)
    reply({"ready": True})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = {}
        try:
            req = json.loads(line)
            reply({"id": req.get("id"), "ok": True, **synth(req["text"], req["out"])})
        except Exception as e:
            reply({"id": req.get("id"), "ok": False, "error": f"{type(e).__name__}: {e}"[:500]})
