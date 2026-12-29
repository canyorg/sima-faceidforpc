"""Encrypted per-user template storage and volatile lockout state."""
from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .files import USER_RE, write_atomic

MAGIC = b"SIMA1"


class StoreError(RuntimeError):
    pass


def load_key() -> bytes:
    """AES-256 key handed over by systemd, which unseals it with the TPM."""
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if not directory:
        raise StoreError("no CREDENTIALS_DIRECTORY; start the daemon through systemd")
    key = (Path(directory) / "sima.key").read_bytes()
    if len(key) != 32:
        raise StoreError("the template key must be 32 bytes")
    return key


@dataclass
class Template:
    vector: np.ndarray
    label: str
    added: float
    used: float = 0.0


@dataclass
class Profile:
    user: str
    model: str
    enrolled: list[Template] = field(default_factory=list)
    learned: list[Template] = field(default_factory=list)
    camera: str | None = None  # the camera it was recorded with
    extra: bool = False        # ask for random head turns

    @staticmethod
    def _best(templates: list[Template], v: np.ndarray) -> tuple[float, Template | None]:
        if not templates:
            return -1.0, None
        scores = np.stack([t.vector for t in templates]) @ v
        i = int(scores.argmax())
        return float(scores[i]), templates[i]

    def match(self, v: np.ndarray) -> tuple[float, Template | None]:
        return self._best(self.enrolled + self.learned, v)

    def anchor_score(self, v: np.ndarray) -> float:
        """Similarity to deliberately enrolled templates only."""
        return self._best(self.enrolled, v)[0]

    def learn(self, v: np.ndarray, floor: float, limit: int) -> bool:
        """Remember a new look.

        The vector has to resemble an *enrolled* template, not merely a learned
        one. Otherwise a chain of small steps could drift to somebody else.
        """
        if self.anchor_score(v) < floor:
            return False
        if self._best(self.learned, v)[0] > 0.90:
            return False
        now = time.time()
        self.learned.append(Template(v, "learned", now, now))
        self.learned.sort(key=lambda t: -t.used)
        del self.learned[limit:]
        return True


class Store:
    def __init__(self, directory: str | Path, key: bytes, model: str):
        self._dir, self._aes, self._model = Path(directory), AESGCM(key), model

    def _path(self, user: str) -> Path:
        if not USER_RE.fullmatch(user):
            raise StoreError("invalid user name")
        return self._dir / f"{user}.face"

    def load(self, user: str) -> Profile:
        """The user's profile; empty if absent or made with another recognizer."""
        path = self._path(user)
        empty = Profile(user, self._model)
        if not path.exists():
            return empty
        blob = path.read_bytes()
        if blob[:5] != MAGIC:
            raise StoreError(f"{path} is not a sima profile")
        try:
            data = json.loads(self._aes.decrypt(blob[5:17], blob[17:], MAGIC + user.encode()))
        except InvalidTag as e:
            raise StoreError(f"{path} was modified or belongs to another key") from e
        if data["model"] != self._model:
            return empty

        def unpack(items: list) -> list[Template]:
            return [Template(np.frombuffer(base64.b64decode(v), np.float32), label, added, used)
                    for v, label, added, used in items]
        return Profile(user, self._model, unpack(data["enrolled"]),
                       unpack(data["learned"]), data.get("camera"),
                       bool(data.get("extra")))

    def save(self, p: Profile) -> None:
        def pack(ts: list[Template]) -> list:
            return [[base64.b64encode(t.vector.astype(np.float32).tobytes()).decode(),
                     t.label, t.added, t.used] for t in ts]
        plain = json.dumps({"model": p.model, "camera": p.camera, "extra": p.extra,
                            "enrolled": pack(p.enrolled), "learned": pack(p.learned)}).encode()
        nonce = os.urandom(12)
        write_atomic(self._path(p.user), MAGIC + nonce + self._aes.encrypt(
            nonce, plain, MAGIC + p.user.encode()))

    def delete(self, user: str) -> None:
        self._path(user).unlink(missing_ok=True)


class Lockout:
    """Failure counters and last password time.

    Lives in /run, so a reboot clears it and face unlock starts out disabled
    until the first password. Survives daemon restarts. Uses the boot clock,
    which keeps counting in suspend and ignores wall-clock changes.
    """

    def __init__(self, run_dir: str | Path, max_failures: int, after_boot: bool, max_age_h: float):
        self._path = Path(run_dir) / "state.json"
        self._max, self._after_boot, self._max_age = max_failures, after_boot, max_age_h * 3600
        try:
            self._state = json.loads(self._path.read_text())
        except (OSError, ValueError):
            self._state = {}
        for s in self._state.values():
            if s.get("challenged"):  # the service died before the answer
                s["failures"] = max_failures

    @staticmethod
    def _now() -> float:
        return time.clock_gettime(time.CLOCK_BOOTTIME)

    def _user(self, user: str) -> dict:
        return self._state.setdefault(user, {"failures": 0, "password": None})

    def _save(self) -> None:
        write_atomic(self._path, json.dumps(self._state).encode())

    def reason(self, user: str) -> str | None:
        """Why face unlock is currently refused, or None if it is allowed."""
        s = self._user(user)
        if s["failures"] >= self._max:
            return "locked"
        if s["password"] is None:
            return "password_due" if self._after_boot else None
        return "password_due" if self._now() - s["password"] > self._max_age else None

    def challenged(self, user: str) -> None:
        """Noted on disk before a direction is shown, so that a crash cannot hide it."""
        self._user(user)["challenged"] = True
        self._save()

    def failed(self, user: str, lock: bool = False) -> None:
        s = self._user(user)
        s["failures"] = self._max if lock else s["failures"] + 1
        s.pop("challenged", None)
        self._save()

    def succeeded(self, user: str) -> None:
        s = self._user(user)
        s["failures"] = 0
        s.pop("challenged", None)
        self._save()

    def password_ok(self, user: str) -> None:
        self._state[user] = {"failures": 0, "password": self._now()}
        self._save()
