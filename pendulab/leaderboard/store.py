"""Persistent per-preset leaderboard (JSON, atomic writes)."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any


def default_path() -> Path:
    return Path(os.environ.get("PENDULAB_LEADERBOARD", Path.home() / ".pendulab" / "leaderboard.json"))


class Leaderboard:
    """Top ``max_entries`` balance times per difficulty preset.

    Each entry also records the full parameter set the run used.
    """

    def __init__(self, path: str | os.PathLike | None = None, max_entries: int = 10) -> None:
        self.path = Path(path) if path else default_path()
        self.max_entries = max_entries
        self.scores: dict[str, list[dict[str, Any]]] = {}
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text())
            self.scores = {k: list(v) for k, v in data["scores"].items()}
        except FileNotFoundError:
            self.scores = {}
        except (ValueError, KeyError, TypeError, AttributeError):
            self.path.rename(self.path.with_suffix(".bak"))  # keep the corrupt file, start fresh
            self.scores = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w") as fh:
            json.dump({"version": 1, "scores": self.scores}, fh, indent=2)
        os.replace(tmp, self.path)

    def top(self, preset: str, n: int | None = None) -> list[dict[str, Any]]:
        return list(self.scores.get(preset, []))[: n or self.max_entries]

    def qualifies(self, seconds: float, preset: str) -> bool:
        board = self.scores.get(preset, [])
        return seconds > 0 and (len(board) < self.max_entries or seconds > board[-1]["time"])

    def add(self, name: str, seconds: float, preset: str, params: dict[str, float] | None = None) -> int | None:
        """Insert a score; return its 1-based rank, or ``None`` if it didn't make the board."""
        if not self.qualifies(seconds, preset):
            return None
        entry = {"name": (name.strip().upper() or "???")[:3], "time": round(float(seconds), 3),
                 "params": {k: round(v, 4) for k, v in (params or {}).items()},
                 "date": time.strftime("%Y-%m-%d")}
        board = self.scores.setdefault(preset, [])
        board.append(entry)
        board.sort(key=lambda e: -e["time"])  # stable: earlier score wins ties
        del board[self.max_entries:]
        self._save()
        return board.index(entry) + 1 if entry in board else None
