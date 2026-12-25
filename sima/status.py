"""Publishes what the daemon is doing, for the on-screen indicator.

One small file per user, readable by that user only. It carries no
measurements and nothing reads it back: it cannot influence a decision.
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
         "posture_low": "posture", "posture_close": "posture", "posture_tilt": "posture"}
SCANNING = {"look", "center", "glasses_off", "posture_learn"}


class Status:
    def __init__(self, run_dir: str | Path):
        self._dir = Path(run_dir) / "ui"
        self._dir.mkdir(mode=0o755, exist_ok=True)
        self._dir.chmod(0o755)

    def show(self, user: str, key: str, text: str, login: bool = False) -> None:
        """`login` also publishes to the login screen, which runs as another user.

        That copy is world-readable. It names nobody and says only what the
        login screen shows to anyone standing in front of it.
        """
        state = ICONS.get(key, "scan" if key in SCANNING else "fail")
        try:
            uid = pwd.getpwnam(user).pw_uid
            line = json.dumps({"state": state, "text": text, "time": time.monotonic()})
            self._write(str(uid), line, 0o400, uid)
            if login:
                self._write("login", line, 0o444, None)
        except (KeyError, OSError) as e:
            log.warning("indicator: %s", e)  # cosmetic, never fail a login over it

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
