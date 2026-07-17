"""SentinelOS theme definitions and JSON-backed overrides."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

THEME_PATH = Path(__file__).resolve().parents[2] / "config" / "theme.json"
DEFAULT_THEME: Dict[str, str] = {
    "BG_DARK": "#081724",
    "BG_CARD": "#0d1f2f",
    "BG_PANEL": "#122438",
    "ACCENT1": "#5ccfe6",
    "ACCENT2": "#f76a8c",
    "ACCENT3": "#ffd166",
    "TEXT_PRI": "#e5eef8",
    "TEXT_SEC": "#7ca4bd",
    "BORDER": "rgba(92,207,230,0.18)",
    "RED": "#ff6b6b",
    "ORANGE": "#fb923c",
    "YELLOW": "#facc15",
}


def _load_theme() -> Dict[str, str]:
    if not THEME_PATH.exists():
        return DEFAULT_THEME.copy()
    try:
        with THEME_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            merged = DEFAULT_THEME.copy()
            for key, value in data.items():
                if isinstance(value, str) and key in merged:
                    merged[key] = value
            return merged
    except Exception:
        pass
    return DEFAULT_THEME.copy()

THEME = _load_theme()

BG_DARK = THEME["BG_DARK"]
BG_CARD = THEME["BG_CARD"]
BG_PANEL = THEME["BG_PANEL"]
ACCENT1 = THEME["ACCENT1"]
ACCENT2 = THEME["ACCENT2"]
ACCENT3 = THEME["ACCENT3"]
TEXT_PRI = THEME["TEXT_PRI"]
TEXT_SEC = THEME["TEXT_SEC"]
BORDER = THEME["BORDER"]
RED = THEME["RED"]
ORANGE = THEME["ORANGE"]
YELLOW = THEME["YELLOW"]

NEON_GREEN = ACCENT1
NEON_CYAN = ACCENT2
NEON_PURPLE = ACCENT3

THEMES = {
    "focus": {
        "accent": NEON_PURPLE,
        "bg_glass": "rgba(168, 85, 247, 0.03)",
        "border": "rgba(168, 85, 247, 0.16)",
        "title": "FOCUS CORE"
    },
    "calm": {
        "accent": NEON_GREEN,
        "bg_glass": "rgba(0, 255, 136, 0.03)",
        "border": "rgba(0, 255, 136, 0.16)",
        "title": "CALM CORE"
    },
    "dark": {
        "accent": NEON_CYAN,
        "bg_glass": "rgba(0, 240, 255, 0.03)",
        "border": "rgba(0, 240, 255, 0.16)",
        "title": "DARK OVERLAY"
    },
    "energy": {
        "accent": "#f43f5e", # Rose
        "bg_glass": "rgba(244, 63, 94, 0.03)",
        "border": "rgba(244, 63, 94, 0.16)",
        "title": "ENERGY SPECTRUM"
    }
}
