import json
import os
from datetime import datetime


class MemoryEngine:

    def __init__(self, app_context, path="data/memory.json"):
        self.ctx = app_context
        self.path = path
        self._ensure_file()

    def _ensure_file(self):
        if not os.path.exists(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w") as f:
                json.dump({
                    "events": [],
                    "user_notes": [],
                    "system_state": {}
                }, f, indent=4)

    def _load(self):
        with open(self.path, "r") as f:
            return json.load(f)

    def _save(self, data):
        with open(self.path, "w") as f:
            json.dump(data, f, indent=4)

    # ─────────────────────────────
    # EVENT LOGGING
    # ─────────────────────────────
    def log_event(self, event_type, message):
        data = self._load()

        data["events"].append({
            "time": datetime.now().isoformat(),
            "type": event_type,
            "message": message
        })

        self._save(data)

    # ─────────────────────────────
    # USER NOTES
    # ─────────────────────────────
    def add_note(self, note):
        data = self._load()

        data["user_notes"].append({
            "time": datetime.now().isoformat(),
            "note": note
        })

        self._save(data)

    def get_notes(self):
        return self._load()["user_notes"]

    # ─────────────────────────────
    # SYSTEM STATE
    # ─────────────────────────────
    def set_state(self, key, value):
        data = self._load()

        data["system_state"][key] = value

        self._save(data)

    def get_state(self, key, default=None):
        return self._load()["system_state"].get(key, default)
