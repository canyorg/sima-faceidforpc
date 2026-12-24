"""The recognition and liveness decision. Policy lives here, pixels in vision."""
from __future__ import annotations

import secrets
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np

from .config import Config
from .store import Profile, Template
from .vision import Face, align, quality

FRAMES_NEEDED = 3
MIN_SCORE = 0.86       # landmarks get unreliable below this (strong tilt)
MIN_FACE = 80          # pixels
MIN_LIGHT = 22
MIN_SHARPNESS = 12
FRONTAL = 0.24         # leaves room for a camera that sits beside the monitor
STILL = 0.10           # yaw spread allowed while the neutral pose is measured
SAME_FACE = 0.30       # a turned face against the frontal frames just seen

Tell = Callable[[str], None]


class Cancelled(Exception):
    pass


@dataclass
class Result:
    ok: bool
    reason: str
    score: float = -1.0
    liveness: float = -1.0
    counts: bool = False            # counts towards the lockout
    lock: bool = False              # locks immediately
    candidate: np.ndarray | None = None
    template: Template | None = None


def _mean(vectors: list[np.ndarray]) -> np.ndarray:
    v = np.mean(vectors, axis=0)
    return (v / np.linalg.norm(v)).astype(np.float32)


def _jumped(a: Face, b: Face) -> bool:
    """Whether two consecutive detections are too far apart to be one face."""
    size = max(a.box[2], b.box[2])
    ratio = a.box[3] / max(b.box[3], 1.0)
    return bool(np.linalg.norm(a.center - b.center) > 0.7 * size or not 0.6 < ratio < 1.67)


def usable(face: Face, crop: np.ndarray) -> str | None:
    """None if the frame can be used for identity, else what is wrong with it."""
    light, sharp = quality(crop)
    if light < MIN_LIGHT:
        return "dark"
    if face.score < MIN_SCORE or face.box[2] < MIN_FACE or sharp < MIN_SHARPNESS:
        return "poor"
    return None


def authenticate(frames: Iterable, vision, profile: Profile, cfg: Config, tell: Tell,
                 choose: Callable = secrets.choice) -> Result:
    it = iter(frames)
    seen, result = _identify(it, vision, profile, cfg)
    if not result.ok or cfg.challenge_steps == 0:
        return result
    baseline = float(np.median([s[3] for s in seen]))
    anchors = [s[2] for s in seen]
    last = seen[-1][4]
    for step in range(cfg.challenge_steps):
        if step:
            tell("center")
            last, failure = _recenter(it, vision, cfg, baseline, last)
            if failure:
                return failure
        side = choose(("left", "right"))
        tell(side)
        last, failure = _turn(it, vision, cfg, baseline, anchors, last, 1 if side == "left" else -1)
        if failure:
            return failure
    return result


def _identify(it, vision, profile: Profile, cfg: Config) -> tuple[list, Result]:
    start = first_face = previous = None
    seen: list[tuple[float, float, np.ndarray, float, Face]] = []
    best: list = []
    dark = 0
    for now, image in it:
        start = start or now
        if first_face is None and now - start > cfg.no_face_timeout:
            break
        if first_face is not None and now - first_face > cfg.scan_timeout:
            break
        faces = vision.detect(image)
        if not faces:
            dark += image.mean() < MIN_LIGHT
            continue
        face = faces[0]
        first_face = first_face or now
        if previous is not None and _jumped(previous, face):
            seen.clear()  # evidence must come from one continuous face
        previous = face
        crop = align(image, face.landmarks)
        problem = usable(face, crop)
        if problem or abs(face.yaw) > FRONTAL:
            dark += problem == "dark"
            continue
        v = vision.embed(crop)
        seen.append((profile.match(v)[0], vision.liveness(image, face), v, face.yaw, face))
        seen = seen[-5:]
        if len(seen) >= FRAMES_NEEDED:
            best = list(seen)
            still = np.ptp([s[3] for s in seen]) <= STILL
            if (still and _median(seen, 0) >= cfg.match_threshold
                    and _median(seen, 1) >= cfg.liveness_threshold):
                _, template = profile.match(_mean([s[2] for s in seen]))
                return seen, Result(True, "ok", _median(seen, 0), _median(seen, 1),
                                    template=template)
    if not best:
        return [], Result(False, "dark" if dark > 3 else "noface")
    score, live = _median(best, 0), _median(best, 1)
    if live < cfg.liveness_threshold:
        return [], Result(False, "spoof", score, live, counts=True)
    if score >= cfg.match_threshold:
        return [], Result(False, "timeout", score, live)  # right face, never held still
    v = _mean([s[2] for s in best])
    steady = min(float(s[2] @ v) for s in best) > 0.7
    if steady and profile.anchor_score(v) >= cfg.learn_floor:
        return [], Result(False, "learnable", score, live, counts=True, candidate=v)
    return [], Result(False, "mismatch", score, live, counts=True)


def _median(seen: list, column: int) -> float:
    return float(np.median([s[column] for s in seen]))


def _track(it, vision, timeout: float, last: Face):
    """Yield (image, face) for one continuous face; return a Result on failure."""
    start = lost_since = None
    for now, image in it:
        start = start or now
        if now - start > timeout:
            return Result(False, "timeout", counts=True)
        faces = vision.detect(image)
        face = min(faces, key=lambda f: np.linalg.norm(f.center - last.center), default=None)
        if face is None or _jumped(last, face):
            lost_since = lost_since or now
            if now - lost_since > 0.7:
                return Result(False, "lost", counts=True)
            continue
        lost_since, last = None, face
        yield image, face
    return Result(False, "timeout", counts=True)


def _turn(it, vision, cfg, baseline, anchors, last, sign) -> tuple[Face, Result | None]:
    right = wrong = 0
    track = _track(it, vision, cfg.challenge_timeout, last)
    while True:
        try:
            image, face = next(track)
        except StopIteration as stop:
            return last, stop.value
        last = face
        delta = (face.yaw - baseline) * sign
        wrong = wrong + 1 if delta <= -cfg.turn_threshold else 0
        if wrong >= 2:
            return last, Result(False, "wrongway", counts=True, lock=True)
        if delta < cfg.turn_threshold:
            right = 0
            continue
        # The turned head must still be the person who was just recognized.
        v = vision.embed(align(image, face.landmarks))
        right = right + 1 if max(float(a @ v) for a in anchors) >= SAME_FACE else 0
        if right >= 2:
            return last, None


def _recenter(it, vision, cfg, baseline, last) -> tuple[Face, Result | None]:
    track = _track(it, vision, cfg.challenge_timeout, last)
    while True:
        try:
            _, last = next(track)
        except StopIteration as stop:
            return last, stop.value
        if abs(last.yaw - baseline) < cfg.turn_threshold / 2:
            return last, None


POSES = (("enroll_front", -FRONTAL, FRONTAL, 5), ("enroll_left", 0.10, 0.40, 3),
         ("enroll_right", -0.40, -0.10, 3), ("enroll_tilt", -0.14, 0.14, 5))


@dataclass
class Enrollment:
    vectors: list[np.ndarray]
    liveness: float
    light: float


def enroll(frames: Iterable, vision, tell: Tell, pose_timeout: float = 25.0) -> Enrollment | str:
    """Capture one averaged vector per pose. Returns a reason string on failure."""
    it = iter(frames)
    vectors, live, light = [], [], []
    baseline = 0.0
    for key, low, high, count in POSES:
        tell(key)
        got: list[np.ndarray] = []
        yaws: list[float] = []
        start = None
        for now, image in it:
            start = start or now
            if now - start > pose_timeout:
                return "noface"
            if now - start < 0.8:  # time to react to the instruction
                continue
            faces = vision.detect(image)
            if not faces:
                continue
            face, crop = faces[0], align(image, faces[0].landmarks)
            if usable(face, crop) or not low <= face.yaw - baseline <= high:
                continue
            v = vision.embed(crop)
            if vectors and max(float(a @ v) for a in vectors) < SAME_FACE:
                return "lost"
            got.append(v)
            yaws.append(face.yaw)
            if key == "enroll_front":
                live.append(vision.liveness(image, face))
                light.append(quality(crop)[0])
            if len(got) >= count:
                break
        if len(got) < count:
            return "noface"
        if key == "enroll_front":
            baseline = float(np.median(yaws))
        vectors.append(_mean(got))
    return Enrollment(vectors, float(np.median(live)), float(np.median(light)))
