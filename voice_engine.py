"""
voice_engine.py — 100% offline speech I/O.

STT : faster-whisper — OpenAI Whisper running locally (much more accurate,
                       works great with Indian English accents)
TTS : pyttsx3        — offline text-to-speech

How it works:
  1. sounddevice records mic audio in chunks
  2. Silence detection decides when you've stopped speaking
  3. faster-whisper transcribes the audio locally (no internet)
  4. pyttsx3 speaks the reply

First run: Whisper downloads its model automatically (~150MB for 'base').
After that, 100% offline forever.
"""

import io
import threading
import tempfile
import os
import numpy as np
import sounddevice as sd
import pyttsx3
from faster_whisper import WhisperModel

from config import (
    WHISPER_MODEL_SIZE, WHISPER_LANGUAGE,
    TTS_RATE, TTS_VOLUME, TTS_VOICE_GENDER,
    MIC_SAMPLE_RATE, MIC_SILENCE_THRESHOLD,
    MIC_SILENCE_DURATION, MIC_MAX_DURATION,
)


# ── TTS ────────────────────────────────────────────────────────────────────────

class TTSEngine:
    def __init__(self):
        self._engine = pyttsx3.init()
        self._lock   = threading.Lock()
        self._configure()

    def _configure(self):
        self._engine.setProperty("rate",   TTS_RATE)
        self._engine.setProperty("volume", TTS_VOLUME)
        voices = self._engine.getProperty("voices")
        target = TTS_VOICE_GENDER.lower()
        matched = next(
            (v for v in voices if target in v.name.lower() or target in v.id.lower()),
            voices[0] if voices else None,
        )
        if matched:
            self._engine.setProperty("voice", matched.id)

    def speak(self, text: str) -> None:
        if not text.strip():
            return
        with self._lock:
            self._engine.say(text)
            self._engine.runAndWait()


# ── STT ────────────────────────────────────────────────────────────────────────

class STTEngine:
    """
    Records mic audio until silence is detected,
    then transcribes with faster-whisper locally.
    """

    def __init__(self):
        print(f"   Loading Whisper '{WHISPER_MODEL_SIZE}' model…")
        print("   (Downloads ~150MB on first run, then always offline)\n")
        # cpu + int8 = runs on any PC without a GPU
        self._model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device="cpu",
            compute_type="int8",
        )

    def listen(self) -> str | None:
        """
        Record until silence, transcribe, return text.
        """
        sample_rate   = MIC_SAMPLE_RATE
        silence_limit = int(MIC_SILENCE_DURATION * sample_rate)   # frames of silence
        max_frames    = int(MIC_MAX_DURATION    * sample_rate)   # hard cap
        threshold     = MIC_SILENCE_THRESHOLD                     # RMS threshold

        audio_buffer  = []
        silent_frames = 0
        speech_started = False

        print("👂 Listening…  (speak now)")

        with sd.InputStream(samplerate=sample_rate, channels=1,
                             dtype="float32", blocksize=1024) as stream:
            while True:
                chunk, _ = stream.read(1024)
                chunk = chunk.flatten()
                rms   = float(np.sqrt(np.mean(chunk ** 2)))

                if rms > threshold:
                    speech_started = True
                    silent_frames  = 0
                    audio_buffer.append(chunk)
                elif speech_started:
                    audio_buffer.append(chunk)
                    silent_frames += len(chunk)
                    if silent_frames >= silence_limit:
                        break   # Enough silence — done speaking

                # Hard cap: stop even if no silence detected
                total = sum(len(c) for c in audio_buffer)
                if total >= max_frames:
                    break

        if not audio_buffer:
            return None

        # Concatenate and transcribe
        audio_np = np.concatenate(audio_buffer, axis=0)

        # Skip very short audio (just noise)
        if len(audio_np) < sample_rate * 0.3:
            return None

        segments, _ = self._model.transcribe(
            audio_np,
            language=WHISPER_LANGUAGE,
            beam_size=3,
            vad_filter=True,          # Built-in voice activity detection
            vad_parameters=dict(
                min_silence_duration_ms=400,
            ),
        )

        text = " ".join(s.text for s in segments).strip()

        # Strip common Whisper hallucinations on silence
        hallucinations = {"thank you", "thanks for watching", "you", "."}
        if text.lower() in hallucinations or len(text) < 2:
            return None

        print(f'   You said: "{text}"')
        return text


# ── Bundle ─────────────────────────────────────────────────────────────────────

class VoiceEngine:
    def __init__(self):
        print("🔊 Initialising TTS…")
        self.tts = TTSEngine()
        print("🎤 Initialising Whisper STT…")
        self.stt = STTEngine()
        print("✅ Voice engine ready!\n")

    def speak(self, text: str) -> None:
        self.tts.speak(text)

    def listen(self) -> str | None:
        return self.stt.listen()
