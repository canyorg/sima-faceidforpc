"""Adds and removes the pam_sima lines in /etc/pam.d files."""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

PAM_DIR = Path("/etc/pam.d")
AUTH = "auth        sufficient    pam_sima.so"
ACCOUNT = "account     optional      pam_sima.so"
OFF = "#sima-off# "
ALLOWED = ("sudo", "gdm-password", "sddm", "lightdm")

_HOWDY = re.compile(r"^\s*-?auth\s.*howdy")
# "@include common-auth" is how Debian and Ubuntu write it.
_FIRST = {kind: re.compile(rf"^\s*(-?{kind}\s|@include\s+common-{kind}\b)")
          for kind in ("auth", "account")}
_PASSWORD = re.compile(
    r"^\s*(@include\s+common-auth\b|auth\s+(include|substack)\s+(password|system)-auth\b"
    r"|auth\s+(\S+|\[[^]]*\])\s+pam_unix\.so)")


def enabled(text: str) -> bool:
    return "pam_sima.so" in text


def add(text: str) -> str:
    """Insert both lines. Howdy lines are switched off.

    A leftover `sufficient pam_howdy.so` would let anyone skip every check that
    sima makes, so the two must never be active together.
    """
    lines = remove(text, restore_howdy=False).splitlines()
    lines = [OFF + line if _HOWDY.match(line) else line for line in lines]

    def password_step() -> int:
        """Right before the password. Checks ahead of it (nologin, no root) must still run."""
        for i, line in enumerate(lines):
            if _PASSWORD.match(line):
                return i
        return first("auth")

    def first(kind: str) -> int:
        for i, line in enumerate(lines):
            if _FIRST[kind].match(line) and "pam_selinux_permit" not in line:
                return i
        raise ValueError(f"no '{kind}' line found")
    # Account first in line order matters: an included stack may end early.
    lines.insert(first("account"), ACCOUNT)
    lines.insert(password_step(), AUTH)
    return "\n".join(lines) + "\n"


def remove(text: str, restore_howdy: bool = True) -> str:
    lines = [line for line in text.splitlines() if "pam_sima.so" not in line]
    if restore_howdy:
        lines = [line.removeprefix(OFF) for line in lines]
    return "\n".join(lines) + "\n"


def edit(service: str, enable: bool, directory: Path = PAM_DIR) -> bool:
    """Rewrite one service file. Returns False if nothing had to change."""
    if service not in ALLOWED:
        raise ValueError(f"unsupported service; choose from {', '.join(ALLOWED)}")
    path = directory / service
    old = path.read_text()
    new = add(old) if enable else remove(old)
    if new == old:
        return False
    backup = path.with_name(f".{service}.before-sima")
    if enable and not enabled(old):
        shutil.copy2(path, backup)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=f".{service}.")
    with os.fdopen(fd, "w") as f:
        f.write(new)
    shutil.copystat(path, tmp)
    os.replace(tmp, path)
    return True
