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
FRAMES_ALONE = 5       # without head turns the picture itself has to carry more
WORST_FRAME = 0.5      # and no single frame may look like a screen
MIN_SCORE = 0.86       # landmarks get unreliable below this (strong tilt)
MIN_FACE = 80          # pixels
MIN_LIGHT = 22
MIN_SHARPNESS = 12
FRONTAL = 0.24         # leaves room for a camera that sits beside the monitor
STILL = 0.10           # yaw spread allowed while the neutral pose is measured
SAME_FACE = 0.30       # a turned face against the frontal frames just seen
TURN_LIVENESS = 0.5    # texture check on the turned face; lower because it is seen sideways
REACTION = 0.2         # nobody turns their head this soon after being asked (seconds)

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
    seen, result = _identify(it, vision, profile, cfg, tell)
    if not result.ok or not profile.extra:
        return result
    baseline = float(np.median([s[3] for s in seen]))
    anchors = [s[2] for s in seen]
    last = seen[-1][4]
    for step in range(cfg.challenge_steps):
        if step:
            tell("center")
            last, failure = _recenter(it, vision, cfg, baseline, last)
            if failure:
                return _strict(failure)
        side = choose(("left", "right"))
        tell(side)
        last, failure = _turn(it, vision, cfg, baseline, anchors, last, 1 if side == "left" else -1)
        if failure:
            return _strict(failure)
    return result


def _strict(failure: Result) -> Result:
    """Whoever has seen a direction gets no second one.

    Otherwise a prepared clip could be tried until the right direction comes up.
    """
    failure.counts = failure.lock = True
    return failure


def _identify(it, vision, profile: Profile, cfg: Config, tell: Tell) -> tuple[list, Result]:
    start = first_face = previous = None
    seen: list[tuple[float, float, np.ndarray, float, Face]] = []
    best: list = []
    dark = 0
    limit, hinted = cfg.scan_timeout, False
    needed = FRAMES_NEEDED if profile.extra else FRAMES_ALONE

    def watched():
        # Not "yield from", which would close the frames that the head turns still need.
        while True:
            try:
                item = next(it)
            except StopIteration:
                return
            except Exception as e:
                # Hanging up must not hide that a picture was held up.
                e.spoofed = bool(best) and _median(best, 1) < cfg.liveness_threshold
                raise
            yield item
    for now, image in watched():
        start = start or now
        if first_face is None and now - start > cfg.no_face_timeout:
            break
        if first_face is not None and now - first_face > limit:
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
        if len(seen) >= needed:
            if not best or _median(seen, 0) >= _median(best, 0):
                best = list(seen)
            # A head turn is measured against a still start, the picture alone has to be flawless.
            good = (np.ptp([s[3] for s in seen]) <= STILL if profile.extra
                    else min(s[1] for s in seen) >= WORST_FRAME)
            if (good and _median(seen, 0) >= cfg.match_threshold
                    and _median(seen, 1) >= cfg.liveness_threshold):
                _, template = profile.match(_mean([s[2] for s in seen]))
                return seen, Result(True, "ok", _median(seen, 0), _median(seen, 1),
                                    template=template)
            # Probably the right person: one hint, and time to act on it.
            if (not hinted and now - first_face > cfg.scan_timeout / 2
                    and cfg.learn_floor <= _median(seen, 0) < cfg.match_threshold
                    and _median(seen, 1) >= cfg.liveness_threshold):
                hinted, limit = True, cfg.scan_timeout + 4.0
                tell("glasses_off")
    if not best:
        return [], Result(False, "dark" if dark > 3 else "noface")
    score, live = _median(best, 0), _median(best, 1)
    if live < cfg.liveness_threshold:
        return [], Result(False, "spoof", score, live, counts=True)
    if score >= cfg.match_threshold:
        return [], Result(False, "timeout", score, live)  # right face, but not steady enough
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
        yield now, image, face
    return Result(False, "timeout", counts=True)


def _turn(it, vision, cfg, baseline, anchors, last, sign) -> tuple[Face, Result | None]:
    right = wrong = 0
    asked = None
    live: list[float] = []
    track = _track(it, vision, cfg.challenge_timeout, last)
    while True:
        try:
            now, image, face = next(track)
        except StopIteration as stop:
            return last, stop.value
        asked = asked or now
        last = face
        delta = (face.yaw - baseline) * sign
        wrong = wrong + 1 if delta <= -cfg.turn_threshold else 0
        if wrong >= 2:
            return last, Result(False, "wrongway")
        if delta < cfg.turn_threshold:
            right = 0
            continue
        if now - asked < REACTION:
            return last, Result(False, "spoof")  # was already moving: a recording
        # The turned head must still be the person who was just recognized, and real.
        v = vision.embed(align(image, face.landmarks))
        if max(float(a @ v) for a in anchors) < SAME_FACE:
            right = 0
            continue
        right += 1
        live.append(vision.liveness(image, face))
        if right >= 2 and float(np.mean(live[-2:])) >= TURN_LIVENESS:
            return last, None


def _recenter(it, vision, cfg, baseline, last) -> tuple[Face, Result | None]:
    track = _track(it, vision, cfg.challenge_timeout, last)
    while True:
        try:
            _, _, last = next(track)
        except StopIteration as stop:
            return last, stop.value
        if abs(last.yaw - baseline) < cfg.turn_threshold / 2:
            return last, None


BIN_WIDTH = 0.12       # yaw range covered by one enrollment sector
BINS = (-3, -2, -1, 0, 1, 2, 3)  # subject's right to subject's left
PER_BIN = 2


@dataclass
class Enrollment:
    vectors: list[np.ndarray]
    liveness: float
    light: float


class _Coach:
    """Turns per-frame problems into calm instructions.

    A hint appears only after the problem lasted a moment, and an instruction
    is sent only when it differs from the one on screen.
    """

    def __init__(self, tell: Tell):
        self._tell, self._shown, self._problem, self._since = tell, "", None, 0.0

    def show(self, key: str) -> None:
        if key != self._shown:
            self._shown = key
            self._tell(key)

    def update(self, now: float, problem: str | None, instruction: str) -> None:
        if problem != self._problem:
            self._problem, self._since = problem, now
        if problem is None:
            self.show(instruction)
        elif now - self._since > 0.6:
            self.show("hint_" + problem)


def enroll_problem(image: np.ndarray, face: Face | None, crop: np.ndarray | None) -> str | None:
    if face is None or crop is None:
        return "dark" if image.mean() < MIN_LIGHT else "noface"
    light, sharp = quality(crop)
    if light < MIN_LIGHT:
        return "dark"
    if face.box[2] < MIN_FACE:
        return "closer"
    if face.box[3] > 0.85 * image.shape[0]:
        return "farther"
    if sharp < MIN_SHARPNESS:
        return "blur"
    return "level" if face.score < MIN_SCORE else None


def enroll(frames: Iterable, vision, tell: Tell, progress: Callable = lambda _done: None,
           timeout: float = 90.0) -> Enrollment | str:
    """One continuous scan: hold still, turn right, then sweep over to the left.

    `progress` receives the fraction covered per sector, right to left. Returns
    a reason string on failure.
    """
    coach = _Coach(tell)
    coach.show("enroll_front")
    front: list[tuple[np.ndarray, float, float, float]] = []
    sectors: dict[int, list[np.ndarray]] = {b: [] for b in BINS}
    stage, baseline, start = "front", 0.0, None
    anchor = previous = None

    def report() -> None:
        progress([min(1.0, len(sectors[b]) / PER_BIN) for b in BINS])

    for now, image in frames:
        start = start or now
        if now - start > timeout:
            return "noface"
        faces = vision.detect(image)
        face = faces[0] if faces else None
        crop = align(image, face.landmarks) if face else None
        problem = enroll_problem(image, face, crop)
        moved = previous is not None and face is not None and _jumped(previous, face)
        previous = face or previous
        if stage == "front":
            if problem or abs(face.yaw) > FRONTAL or moved:
                front.clear()
                coach.update(now, problem, "enroll_front")
                continue
            coach.update(now, None, "hold_still")
            front.append((vision.embed(crop), face.yaw, vision.liveness(image, face),
                          quality(crop)[0]))
            if np.ptp([f[1] for f in front]) > STILL:
                front.clear()
            if len(front) >= 6:
                baseline = float(np.median([f[1] for f in front]))
                anchor = _mean([f[0] for f in front])
                sectors[0] = [anchor] * PER_BIN
                report()
                stage = "right"
                coach.show("enroll_right")
            continue

        coach.update(now, problem, "enroll_" + stage)
        if problem:
            continue
        sector = round((face.yaw - baseline) / BIN_WIDTH)
        if sector in sectors and len(sectors[sector]) < PER_BIN:
            v = vision.embed(crop)
            if max(float(v @ anchor), *(float(v @ o) for vs in sectors.values() for o in vs)) \
                    < SAME_FACE:
                return "lost"
            sectors[sector].append(v)
            report()
        # A direction ends when its outermost sector is full or overshot.
        if stage == "right" and (sector < BINS[0] or len(sectors[BINS[0]]) >= PER_BIN):
            stage = "left"
        elif stage == "left" and (sector > BINS[-1] or len(sectors[BINS[-1]]) >= PER_BIN):
            stage = "again"
        if all(len(vs) >= PER_BIN for vs in sectors.values()):
            coach.show("enroll_done")
            return Enrollment([_mean(sectors[b]) for b in sorted(BINS, key=abs)],
                              float(np.median([f[2] for f in front])),
                              float(np.median([f[3] for f in front])))
    return "noface"
