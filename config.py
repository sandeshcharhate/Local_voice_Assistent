"""
config.py — All settings for Aria (Offline Voice Assistant)
"""
import os

# ── Assistant ──────────────────────────────────────────────────────────────────
ASSISTANT_NAME: str = "Aria"          # ← Change name here

# ── Whisper Offline STT ────────────────────────────────────────────────────────
WHISPER_MODEL_SIZE: str = "small"     # tiny / base / small ✅ / medium
WHISPER_LANGUAGE:   str = "en"

# ── Microphone ─────────────────────────────────────────────────────────────────
MIC_SAMPLE_RATE:       int   = 16000
MIC_SILENCE_THRESHOLD: float = 0.01   # Lower=more sensitive, Higher=less sensitive
MIC_SILENCE_DURATION:  float = 1.2
MIC_MAX_DURATION:      int   = 12

# ── Offline TTS (pyttsx3) ──────────────────────────────────────────────────────
TTS_RATE: int         = 165
TTS_VOLUME: float     = 1.0
TTS_VOICE_GENDER: str = "female"

# ── WhatsApp contacts ──────────────────────────────────────────────────────────
WHATSAPP_CONTACTS: dict[str, str] = {
    "mom":    "+917517752033",
    "dad":    "+917038573558",
    "friend": "+919373146315",
}

# ── Folders — uses YOUR actual Windows user folder ─────────────────────────────
_home = os.path.expanduser("~")   # e.g. C:\Users\sande

MUSIC_FOLDER:       str = os.path.join(_home, "Music")
SCREENSHOTS_FOLDER: str = os.path.join(_home, "Pictures", "Screenshots")

# ── Memory ─────────────────────────────────────────────────────────────────────
MEMORY_FILE: str = "memory.json"

# ── Exit phrases ───────────────────────────────────────────────────────────────
EXIT_PHRASES: list[str] = ["goodbye", "bye", "exit", "quit", "stop assistant"]
