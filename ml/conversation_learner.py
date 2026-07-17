"""ConversationLearner — trains on operator interactions to improve responses.

Learns command patterns, auto-completions, and intent mappings from
persistent memory. Retrains incrementally after each session.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.logging.logger import get_logger

log = get_logger(__name__)

MODEL_PATH = Path.home() / ".sentinel" / "conversation_model.json"


class ConversationLearner:
    """Lightweight ML learner for command prediction and auto-completion."""

    def __init__(self) -> None:
        self._intents: Dict[str, Counter] = defaultdict(Counter)
        self._completions: Dict[str, Counter] = defaultdict(Counter)
        self._responses: Dict[str, str] = {}
        self._trained_count = 0
        self._load()

    def train_from_memory(self, conversations: List[Dict[str, Any]],
                          tasks: List[Dict[str, Any]]) -> int:
        """Train on conversation history and completed tasks.

        Args:
            conversations: List of {role, content} turns.
            tasks: List of {task, result} completed tasks.

        Returns:
            Number of new training examples processed.
        """
        new_examples = 0
        prev_user = ""

        for turn in conversations:
            role = turn.get("role", "")
            content = (turn.get("content") or "").strip()
            if not content:
                continue
            if role == "user":
                prev_user = content
                self._index_completion(content)
            elif role == "sentinel" and prev_user:
                intent = self._classify_intent(prev_user)
                self._intents[intent][prev_user.lower()] += 1
                self._responses[prev_user.lower()] = content[:300]
                new_examples += 1
                prev_user = ""

        for task in tasks:
            cmd = (task.get("task") or "").strip()
            if cmd:
                intent = self._classify_intent(cmd)
                self._intents[intent][cmd.lower()] += 1
                new_examples += 1

        self._trained_count += new_examples
        self._save()
        log.info("ConversationLearner trained on %d new examples (total: %d).",
                 new_examples, self._trained_count)
        return new_examples

    def predict_intent(self, text: str) -> str:
        """Predict the most likely intent for *text*.

        Returns:
            Intent category string.
        """
        t = text.lower().strip()
        direct = self._classify_intent(t)
        if direct != "general":
            return direct

        best_intent = "general"
        best_score = 0
        for intent, cmds in self._intents.items():
            for cmd, count in cmds.items():
                if cmd in t or t in cmd:
                    if count > best_score:
                        best_score = count
                        best_intent = intent
        return best_intent

    def auto_complete(self, partial: str, limit: int = 5) -> List[str]:
        """Suggest completions for partial operator input.

        Args:
            partial: Partial command string.
            limit: Max suggestions.

        Returns:
            List of completion strings.
        """
        p = partial.lower().strip()
        if not p:
            return []

        suggestions: List[Tuple[int, str]] = []
        seen = set()

        for prefix, counter in self._completions.items():
            if prefix.startswith(p) or p.startswith(prefix[:max(1, len(p) - 2)]):
                for cmd, count in counter.most_common(10):
                    if cmd not in seen:
                        seen.add(cmd)
                        suggestions.append((count, cmd))

        for intent_cmds in self._intents.values():
            for cmd, count in intent_cmds.items():
                if cmd.startswith(p) and cmd not in seen:
                    seen.add(cmd)
                    suggestions.append((count, cmd))

        suggestions.sort(key=lambda x: -x[0])
        return [s[1] for s in suggestions[:limit]]

    def suggest_response(self, text: str) -> Optional[str]:
        """Return a learned response for similar past commands."""
        t = text.lower().strip()
        if t in self._responses:
            return self._responses[t]
        for cmd, resp in self._responses.items():
            if cmd in t or t in cmd:
                return resp
        return None

    def _classify_intent(self, text: str) -> str:
        """Rule-based intent classification."""
        t = text.lower()
        if any(k in t for k in ("scan", "nmap", "recon", "enum", "pentest")):
            return "pentest"
        if any(k in t for k in ("run ", "execute", "shell", "bash", "install")):
            return "shell"
        if any(k in t for k in ("open ", "launch", "start ")):
            return "open_app"
        if any(k in t for k in ("ping", "curl", "wget", "traceroute", "dig")):
            return "network"
        if any(k in t for k in ("what is", "explain", "tell me", "how to")):
            return "query"
        if any(k in t for k in ("status", "cpu", "memory", "disk", "uptime")):
            return "system"
        if any(k in t for k in ("report", "export")):
            return "report"
        if any(k in t for k in ("hello", "hi", "hey", "good morning", "good evening")):
            return "greeting"
        return "general"

    def _index_completion(self, text: str) -> None:
        """Index command prefixes for auto-completion."""
        words = text.lower().split()
        for i in range(1, len(words) + 1):
            prefix = " ".join(words[:i])
            self._completions[prefix][text.lower()] += 1

    def _save(self) -> None:
        """Persist learned model to disk."""
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "intents": {k: dict(v) for k, v in self._intents.items()},
            "completions": {k: dict(v) for k, v in self._completions.items()},
            "responses": self._responses,
            "trained_count": self._trained_count,
        }
        MODEL_PATH.write_text(json.dumps(data, indent=2))

    def _load(self) -> None:
        """Load saved model from disk."""
        if not MODEL_PATH.exists():
            return
        try:
            data = json.loads(MODEL_PATH.read_text())
            for k, v in data.get("intents", {}).items():
                self._intents[k] = Counter(v)
            for k, v in data.get("completions", {}).items():
                self._completions[k] = Counter(v)
            self._responses = data.get("responses", {})
            self._trained_count = data.get("trained_count", 0)
            log.info("ConversationLearner loaded (%d examples).", self._trained_count)
        except Exception as e:
            log.warning("Could not load conversation model: %s", e)
