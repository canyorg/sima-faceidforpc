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
ICONS = {"left": "left", "right": "right", "ok": "ok"}
SCANNING = {"look", "center", "glasses_off"}


class Status:
    def __init__(self, run_dir: str | Path):
        self._dir = Path(run_dir) / "ui"
        self._dir.mkdir(mode=0o755, exist_ok=True)
        self._dir.chmod(0o755)

    def show(self, user: str, key: str, text: str) -> None:
        state = ICONS.get(key, "scan" if key in SCANNING else "fail")
        try:
            uid = pwd.getpwnam(user).pw_uid
            fd, tmp = tempfile.mkstemp(dir=self._dir)
            with os.fdopen(fd, "w") as f:
                json.dump({"state": state, "text": text, "time": time.monotonic()}, f)
                f.flush()
                os.fchmod(f.fileno(), 0o400)
                os.fchown(f.fileno(), uid, -1)
            os.replace(tmp, self._dir / str(uid))
        except (KeyError, OSError) as e:
            log.warning("indicator: %s", e)  # cosmetic, never fail a login over it
