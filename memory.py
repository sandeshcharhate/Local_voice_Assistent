"""
memory.py — Saves conversation history to disk as JSON.
"""

import json
import os
from datetime import datetime
from config import MEMORY_FILE


class Memory:
    def __init__(self, session_id: str = None):
        self.session_id = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.history: list[dict] = []
        self._load()

    def add(self, role: str, content: str) -> None:
        self.history.append({
            "role": role,
            "content": content,
            "time": datetime.now().strftime("%H:%M:%S"),
        })
        if len(self.history) > 40:
            self.history = self.history[-40:]
        self._save()

    def clear(self) -> None:
        self.history = []
        self._save()

    def summary(self) -> str:
        if not self.history:
            return "\n📭 No history yet.\n"
        lines = [f"\n📝 Session: {self.session_id}  ({len(self.history)} turns)\n"]
        for i, h in enumerate(self.history, 1):
            icon    = "🧑" if h["role"] == "user" else "🤖"
            snippet = h["content"][:80] + ("…" if len(h["content"]) > 80 else "")
            lines.append(f"  {i:>2}. [{h['time']}] {icon}  {snippet}")
        return "\n".join(lines) + "\n"

    def _save(self):
        data = self._load_raw()
        data[self.session_id] = self.history
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _load(self):
        self.history = self._load_raw().get(self.session_id, [])

    def _load_raw(self) -> dict:
        if not os.path.exists(MEMORY_FILE):
            return {}
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
