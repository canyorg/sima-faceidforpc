"""Whether the person asking sits at this computer. Fails closed."""
from __future__ import annotations

from pathlib import Path

PROC, SESSIONS = Path("/proc"), Path("/run/systemd/sessions")
# These ask on the screen itself, before or outside of a session.
SCREENS = ("gdm", "sddm", "lightdm")


def _session(path: Path) -> dict[str, str]:
    try:
        # Older versions of logind keep pipes in there too. Reading one would hang.
        lines = path.read_text().splitlines() if path.is_file() else []
    except OSError:
        return {}
    return dict(line.split("=", 1) for line in lines if "=" in line)


def at_the_console(service: str, uid: int, pid: int, proc: Path = PROC,
                   sessions: Path = SESSIONS) -> bool:
    """False for anything that could come from a remote login.

    Terminals started by the desktop belong to the user's service manager and
    not to a login session. A remote attacker can start programs there too, so
    in that case face unlock is refused while the user has any remote session.
    Everything is read from the kernel and logind, not from the environment.
    """
    if service.startswith(SCREENS):
        return True
    try:
        own = _session(sessions / (proc / str(pid) / "sessionid").read_text().strip())
    except OSError:
        own = {}
    if own.get("REMOTE") == "1":
        return False
    try:
        mine = [s for s in map(_session, sessions.iterdir()) if s.get("UID") == str(uid)]
    except OSError:
        return False
    people = [s for s in mine if s.get("CLASS", "user").startswith("user")]
    if not any(s.get("REMOTE") == "0" and s.get("ACTIVE") == "1" for s in people):
        return False
    if own.get("UID") == str(uid) and own.get("CLASS", "").startswith("user"):
        return own.get("REMOTE") == "0"
    return not any(s.get("REMOTE") != "0" for s in people)
