"""The two optional helpers that look at the camera now and then.

Posture: compares the face position with a saved upright one. Away: notices
that nobody sits in front of an unlocked screen. Both are off until the user
turns them on. Only a few numbers are stored and no picture leaves the daemon.
"""
from __future__ import annotations

import json
import subprocess
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .config import Config
from .files import USER_RE, write_atomic
from .view import View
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


INPUT_COUNTS = 600  # seconds the last use of mouse or keyboard counts as somebody being there
DARK = 22  # mean brightness; a dark room or a covered lens says nothing about who is there


def presence(frames: Iterable, vision, stop=lambda: False, view: View | None = None) -> str:
    """"here", "nobody", "moved" or "unclear". Any face counts as somebody."""
    start, seen, light = None, 0, 0.0
    for now, image in frames:
        start = start or now
        if stop():
            return "unclear"
        faces = vision.detect(image)
        if faces:
            if view:
                view.remember(image, faces)
            return "here"
        seen, light = seen + 1, light + float(image.mean())
        if now - start > SECONDS:
            break
    if seen < 5 or light / seen < DARK:
        return "unclear"
    return "moved" if view and view.moved(image) else "nobody"


def guard(frames: Iterable, vision, view: View, seconds: float, stop=lambda: False) -> str:
    """Keeps looking during the countdown. Anything but "nobody" stops it."""
    start, looked, count = None, 0.0, dict.fromkeys(("here", "moved", "unclear"), 0)
    first = View()
    for now, image in frames:
        start = start or now
        if now - start > seconds or stop():
            break
        dark = image.mean() < DARK
        count["here"] = count["here"] + 1 if vision.detect(image) else 0
        count["unclear"] = count["unclear"] + 1 if dark else 0
        if not dark and now - looked >= 0.4:
            looked = now
            if not first.known():
                first.remember(image)
            count["moved"] = count["moved"] + 1 if view.moved(image) or first.moved(image) else 0
        for what, enough in (("here", 2), ("moved", 2), ("unclear", 8)):
            if count[what] >= enough:
                return what
    return "nobody"


def input_wait(idle: float | None, minutes: float) -> float:
    """Seconds until it is worth asking the camera, 0 for right now."""
    return 0 if idle is None else max(0, min(INPUT_COUNTS, minutes * 60) - idle)


def judge(now: Pose, upright: Pose, cfg: Config) -> str | None:
    """Message key of the worst problem, or None if the user sits well."""
    problems = {
        "posture_low": (now.y - upright.y) / upright.size / cfg.posture_drop,
        "posture_close": (now.size / upright.size - 1) / cfg.posture_closer,
        "posture_tilt": abs(now.roll - upright.roll) / cfg.posture_tilt,
    }
    worst = max(problems, key=problems.__getitem__)
    return worst if problems[worst] > 1 else None


def path(cfg: Config, user: str, kind: str = "posture") -> Path:
    if not USER_RE.fullmatch(user):
        raise ValueError("invalid user name")
    return Path(cfg.state_dir) / f"{user}.{kind}"


def save(cfg: Config, user: str, s: Settings) -> None:
    write_atomic(path(cfg, user), json.dumps(asdict(s)).encode())


def load(cfg: Config, user: str) -> Settings | None:
    try:
        data = json.loads(path(cfg, user).read_text())
        return Settings(Pose(**data["upright"]), float(data["minutes"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def away_path(cfg: Config, user: str) -> Path:
    return path(cfg, user, "away")


def load_away(cfg: Config, user: str) -> float | None:
    """Minutes between checks, or None when switched off."""
    try:
        return float(away_path(cfg, user).read_text())
    except (OSError, ValueError):
        return None


def present_users() -> dict[str, bool]:
    """Users with an active, unlocked local session, and whether it is idle."""
    try:
        ids = [p.name for p in Path("/run/systemd/sessions").iterdir() if p.name.isalnum()]
        if not ids:
            return {}
        out = subprocess.run(
            ["loginctl", "show-session", *ids, "-p", "Name", "-p", "Active", "-p", "Remote",
             "-p", "Class", "-p", "LockedHint", "-p", "IdleHint"],
            capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_sessions(out)


def parse_sessions(text: str) -> dict[str, bool]:
    wanted = {"Active": "yes", "Remote": "no", "Class": "user", "LockedHint": "no"}
    users = {}
    for block in text.split("\n\n"):
        s = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if s.get("Name") and all(s.get(k) == v for k, v in wanted.items()):
            users[s["Name"]] = s.get("IdleHint") == "yes"
    return users
