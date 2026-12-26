"""Publishes what the daemon is doing, for the on-screen indicator.

One small file per user, readable by that user only. It carries no
measurements. The daemon never reads it back, so it cannot influence who gets in.
The extension acts on one state only, "away", by locking the screen.
"""
from __future__ import annotations

import json
import logging
import os
import pwd
import tempfile
import time
from pathlib import Path

log = logging.getLogger("simad")
ICONS = {"left": "left", "right": "right", "ok": "ok", "posture_good": "ok",
         "posture_low": "posture", "posture_close": "posture", "posture_tilt": "posture",
         "away": "away", "away_here": "ok"}
SCANNING = {"look", "center", "glasses_off", "posture_learn"}

LOCK_IN = 10  # seconds the user has to move the mouse and keep the screen open


class Status:
    def __init__(self, run_dir: str | Path):
        self._dir = Path(run_dir) / "ui"
        self._dir.mkdir(mode=0o755, exist_ok=True)
        self._dir.chmod(0o755)

    def show(self, user: str, key: str, text: str, login: bool = False, **extra: object) -> None:
        """`login` also publishes to the login screen, which runs as another user.

        That copy is world-readable. It names nobody and says only what the
        login screen shows to anyone standing in front of it.
        """
        state = ICONS.get(key, "scan" if key in SCANNING else "fail")
        try:
            uid = pwd.getpwnam(user).pw_uid
            data = {"state": state, "text": text, "time": time.monotonic(), **extra}
            if state == "away":
                data["lock_in"] = LOCK_IN
            line = json.dumps(data)
            self._write(str(uid), line, 0o400, uid)
            if login:
                self._write("login", line, 0o444, None)
        except (KeyError, OSError) as e:
            log.warning("indicator: %s", e)  # cosmetic, never fail a login over it

    def settings(self, user: str, **data: object) -> None:
        """What is switched on, for the settings window. Readable by the user only."""
        try:
            uid = pwd.getpwnam(user).pw_uid
            self._write(f"{uid}.settings", json.dumps(data), 0o400, uid)
        except (KeyError, OSError) as e:
            log.warning("settings: %s", e)

    def watch_input(self, user: str) -> None:
        """A file whose date the user's extension sets to the last use of mouse or keyboard.

        Only that date is ever looked at. A user can only affect the locking of
        their own screen with it.
        """
        try:
            uid = pwd.getpwnam(user).pw_uid
            fd = os.open(self._dir / f"{uid}.input", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return
        except (KeyError, OSError) as e:
            return log.warning("input: %s", e)
        try:
            os.fchown(fd, uid, -1)
        finally:
            os.close(fd)

    def idle(self, user: str) -> float | None:
        """Seconds since the last use of mouse or keyboard, or None if that is not known."""
        try:
            path = self._dir / f"{pwd.getpwnam(user).pw_uid}.input"
            idle = time.time() - path.lstat().st_mtime
        except (KeyError, OSError):
            return None
        return idle if idle > -5 else None  # the clock was changed

    def _write(self, name: str, line: str, mode: int, owner: int | None) -> None:
        fd, tmp = tempfile.mkstemp(dir=self._dir)
        try:
            with os.fdopen(fd, "w") as f:
                f.write(line)
                f.flush()
                os.fchmod(f.fileno(), mode)
                if owner is not None:
                    os.fchown(f.fileno(), owner, -1)
            os.replace(tmp, self._dir / name)
        except BaseException:
            os.unlink(tmp)
            raise
