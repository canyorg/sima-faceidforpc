"""Optional posture reminder: compares the face position with a saved upright one.

Nothing but five numbers per user is stored, and no picture leaves the daemon.
"""
from __future__ import annotations

import json
import subprocess
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .config import Config
from .store import USER_RE, write_atomic
from .vision import Face

FRAMES = 8
SECONDS = 2.5  # longest look at the camera once it delivers frames


@dataclass
class Pose:
    y: float       # eye height, 0 at the top of the picture, 1 at the bottom
    size: float    # face height as a fraction of the picture
    roll: float    # sideways tilt in degrees


@dataclass
class Settings:
    upright: Pose
    minutes: float


def measure(face: Face, height: int) -> Pose:
    right, left = face.landmarks[0], face.landmarks[1]
    dx, dy = left - right
    return Pose(float((right[1] + left[1]) / 2 / height), float(face.box[3] / height),
                float(np.degrees(np.arctan2(dy, dx))))


def look(frames: Iterable, vision, accept=lambda image, face: True,
         stop=lambda: False) -> Pose | None:
    """Median pose over a few frames, or None if the user is not facing the screen."""
    poses: list[Pose] = []
    start = None
    for now, image in frames:
        start = start or now
        if now - start > SECONDS or stop():
            break
        faces = vision.detect(image)
        # Turned away or half hidden: says nothing about how someone sits.
        if not faces or faces[0].score < 0.75 or abs(faces[0].yaw) > 0.3:
            continue
        if not poses and not accept(image, faces[0]):
            return None
        poses.append(measure(faces[0], image.shape[0]))
        if len(poses) == FRAMES:
            break
    if len(poses) < FRAMES // 2:
        return None
    return Pose(*(float(np.median([getattr(p, k) for p in poses])) for k in ("y", "size", "roll")))


def judge(now: Pose, upright: Pose, cfg: Config) -> str | None:
    """Message key of the worst problem, or None if the user sits well."""
    problems = {
        "posture_low": (now.y - upright.y) / upright.size / cfg.posture_drop,
        "posture_close": (now.size / upright.size - 1) / cfg.posture_closer,
        "posture_tilt": abs(now.roll - upright.roll) / cfg.posture_tilt,
    }
    worst = max(problems, key=problems.__getitem__)
    return worst if problems[worst] > 1 else None


def path(cfg: Config, user: str) -> Path:
    if not USER_RE.fullmatch(user):
        raise ValueError("invalid user name")
    return Path(cfg.state_dir) / f"{user}.posture"


def save(cfg: Config, user: str, s: Settings) -> None:
    write_atomic(path(cfg, user), json.dumps(asdict(s)).encode())


def load(cfg: Config, user: str) -> Settings | None:
    try:
        data = json.loads(path(cfg, user).read_text())
        return Settings(Pose(**data["upright"]), float(data["minutes"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def present_users() -> set[str]:
    """Users at an active, unlocked, non-idle local session, according to logind."""
    try:
        ids = [p.name for p in Path("/run/systemd/sessions").iterdir() if p.name.isalnum()]
        if not ids:
            return set()
        out = subprocess.run(
            ["loginctl", "show-session", *ids, "-p", "Name", "-p", "Active", "-p", "Remote",
             "-p", "Class", "-p", "LockedHint", "-p", "IdleHint"],
            capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return parse_sessions(out)


def parse_sessions(text: str) -> set[str]:
    wanted = {"Active": "yes", "Remote": "no", "Class": "user", "LockedHint": "no",
              "IdleHint": "no"}
    users = set()
    for block in text.split("\n\n"):
        s = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if all(s.get(k) == v for k, v in wanted.items()):
            users.add(s.get("Name", ""))
    return users - {""}
