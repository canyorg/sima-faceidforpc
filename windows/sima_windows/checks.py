"""What to check and when. No Windows calls, so it can be tested anywhere."""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from sima.files import write_atomic
from sima.posture import Pose


@dataclass
class Settings:
    away_on: bool = False
    away_minutes: int = 20
    posture_on: bool = False
    posture_minutes: int = 5
    upright: Pose | None = None
    camera: int = 0

    @classmethod
    def load(cls, path: Path) -> Settings:
        try:
            data = json.loads(path.read_text("utf-8"))
            data["upright"] = Pose(**data["upright"]) if data.get("upright") else None
            s = cls(**data)
            s.away_minutes = min(120, max(1, int(s.away_minutes)))
            s.posture_minutes = min(120, max(1, int(s.posture_minutes)))
            return s
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, json.dumps(asdict(self)).encode())


class Reminder:
    """Fires after two bad looks in a row, 20 seconds apart."""

    def __init__(self) -> None:
        self._due: float | None = None
        self._bad = 0

    def reset(self) -> None:
        self._due, self._bad = None, 0

    def step(self, now: float, minutes: float, is_bad: Callable[[], bool]) -> bool:
        if self._due is None:
            self._due = now + minutes * 60
        if now < min(self._due, now + minutes * 60):
            return False
        self._due = now + minutes * 60
        if not is_bad():
            self._bad = 0
            return False
        self._bad += 1
        if self._bad < 2:
            self._due = now + 20
            return False
        self._bad = 0
        return True
