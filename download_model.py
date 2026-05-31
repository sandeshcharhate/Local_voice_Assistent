"""
download_model.py — Run this ONCE to download the Vosk offline speech model.

Downloads vosk-model-small-en-us (~40MB) from alphacephei.com.
After this, the assistant works with ZERO internet forever.

Usage:
    python download_model.py
"""

import os
import sys
import zipfile
import shutil
import urllib.request

MODEL_URL    = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
ZIP_PATH     = "vosk-model.zip"
EXTRACT_DIR  = "."
MODEL_FOLDER = "vosk-model-small-en-us-0.15"
FINAL_NAME   = "vosk-model"       # Must match VOSK_MODEL_PATH in config.py


def download():
    print("📥 Downloading Vosk offline speech model (~40MB)…")
    print(f"   Source: {MODEL_URL}\n")

    def progress(count, block_size, total_size):
        pct = int(count * block_size * 100 / total_size)
        bar = "█" * (pct // 2) + "░" * (50 - pct // 2)
        sys.stdout.write(f"\r   [{bar}] {pct}%")
        sys.stdout.flush()

    urllib.request.urlretrieve(MODEL_URL, ZIP_PATH, reporthook=progress)
    print("\n\n✅ Download complete!")


def extract():
    print("📦 Extracting…")
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(EXTRACT_DIR)
    print("   Extracted.")


def rename():
    if os.path.exists(FINAL_NAME):
        shutil.rmtree(FINAL_NAME)
    os.rename(MODEL_FOLDER, FINAL_NAME)
    print(f"   Model ready at: {FINAL_NAME}/")


def cleanup():
    if os.path.exists(ZIP_PATH):
        os.remove(ZIP_PATH)
    print("   Cleaned up zip file.")


def main():
    if os.path.exists(FINAL_NAME):
        print(f"✅ Vosk model already exists at '{FINAL_NAME}'. Nothing to do!")
        print("   Run:  python main.py --text   to start the assistant.\n")
        return

    try:
        download()
        extract()
        rename()
        cleanup()
        print(
            "\n🎉 Setup complete!\n"
            "\nNow run:\n"
            "    python main.py --text    ← text mode (test first)\n"
            "    python main.py           ← full voice mode\n"
        )
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("   Check your internet connection and try again.")
        sys.exit(1)


if __name__ == "__main__":
    main()
