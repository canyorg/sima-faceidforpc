"""Decision logic, driven by a scripted stand-in for the camera and models."""
import numpy as np
import pytest

from sima import engine
from sima.config import Config
from sima.store import Profile, Template
from sima.vision import Face, _TEMPLATE

RNG = np.random.default_rng(1)


def unit(v):
    return (v / np.linalg.norm(v)).astype(np.float32)


ME, OTHER = (unit(RNG.normal(size=512)) for _ in range(2))


def similar(v, cos):
    r = RNG.normal(size=v.size)
    r = unit(r - (r @ v) * v)
    return unit(cos * v + np.sqrt(1 - cos ** 2) * r)


class Shot(dict):
    """One scripted frame."""


class FakeVision:
    current = None

    def detect(self, image):
        self.current = image.shot
        if image.shot.get("empty"):
            return []
        x, yaw = image.shot.get("x", 200), image.shot.get("yaw", 0.0)
        lm = _TEMPLATE + [x, 100]
        lm[2, 0] = lm[:2, 0].mean() + yaw * (lm[1, 0] - lm[0, 0])
        return [Face((x, 100, 120, 150), lm, 0.95)]

    def embed(self, crop):
        return self.current.get("who", ME)

    def liveness(self, image, face):
        return self.current.get("live", 0.95)


class Image(np.ndarray):
    pass


def film(shots, dt=0.05):
    for i, s in enumerate(shots):
        noise = np.random.default_rng(0).integers(60, 200, (480, 640, 3), np.uint8)
        im = noise.view(Image)
        im.shot = s
        yield 100 + i * dt, im


def run(shots, side="left", profile=None, **cfg):
    profile = profile or Profile("u", "arcface", [Template(ME, "default", 0)], extra=True)
    cfg = {"challenge_steps": 1} | cfg
    said = []
    r = engine.authenticate(film(shots), FakeVision(), profile, Config(**cfg), said.append,
                            choose=lambda _: side)
    return r, said


STILL = [Shot()] * 4
PAUSE = [Shot()] * 5  # nobody reacts at once
LONG = [Shot()] * 200


def test_right_turn_accepted():
    r, said = run(STILL + PAUSE + [Shot(yaw=0.35)] * 3)
    assert r.ok and said == ["left"]


def test_motionless_photo_times_out():
    r, _ = run(LONG)
    assert not r.ok and r.reason == "timeout" and r.counts


def test_wrong_direction_locks():
    r, _ = run(STILL + [Shot(yaw=-0.35)] * 3)
    assert not r.ok and r.reason == "wrongway" and r.lock


def test_stranger_never_gets_a_challenge():
    r, said = run([Shot(who=OTHER)] * 200)
    assert r.reason == "mismatch" and r.candidate is None and said == []


def test_swap_to_other_face_during_turn():
    r, _ = run(STILL + [Shot(yaw=0.35, who=OTHER)] * 200)
    assert not r.ok


def test_swap_to_other_place_during_turn():
    r, _ = run(STILL + [Shot(yaw=0.35, x=450)] * 40)
    assert r.reason == "lost"


def test_screen_texture_rejected():
    r, _ = run([Shot(live=0.1)] * 200)
    assert r.reason == "spoof" and r.candidate is None


def test_changed_look_offers_candidate():
    r, _ = run([Shot(who=similar(ME, 0.34))] * 200)
    assert not r.ok and r.reason == "learnable" and r.candidate is not None


def test_nobody_there_does_not_count():
    r, _ = run([Shot(empty=True)] * 200)
    assert r.reason == "noface" and not r.counts


def test_two_step_challenge():
    shots = STILL + PAUSE + [Shot(yaw=0.35)] * 3 + [Shot()] * 3 + PAUSE + [Shot(yaw=0.35)] * 3
    r, said = run(shots, challenge_steps=2)
    assert r.ok and said == ["left", "center", "left"]
    assert not run(shots[:-3], challenge_steps=2)[0].ok


def test_moving_head_is_not_used_as_neutral():
    shots = [Shot(yaw=0.2), Shot(yaw=0.1), Shot(yaw=0.0)] + STILL + PAUSE + [Shot(yaw=0.35)] * 3
    assert run(shots)[0].ok


@pytest.mark.parametrize("bad", [{"turn_threshold": 0.05}, {"match_threshold": 0.2},
                                 {"learn_floor": 0.1}, {"max_failures": 0},
                                 {"learn": "yes"}, {"recognizer": "x"}])
def test_unsafe_config_refused(bad):
    with pytest.raises(ValueError):
        Config(**bad)


def test_learning_cannot_drift():
    p = Profile("u", "arcface", [Template(ME, "default", 0)])
    v = ME
    for _ in range(30):  # each step is close to the last one learned
        v = similar(v, 0.85)
        p.learn(v, 0.30, 8)
    assert len(p.learned) <= 8
    assert all(p.anchor_score(t.vector) >= 0.30 for t in p.learned)
    assert not p.learn(OTHER, 0.30, 8)


def sweep(*spans, step=0.02):
    """Yaw values for a slow head movement through the given points."""
    out = [spans[0]] * 12
    for a, b in zip(spans, spans[1:], strict=False):
        out += list(np.arange(a, b, step if b > a else -step))
    return [Shot(yaw=float(y)) for y in out]


def test_enroll_right_to_left():
    said, seen = [], []
    e = engine.enroll(film(sweep(0, -0.42, 0.42)), FakeVision(), said.append, seen.append)
    assert len(e.vectors) == 7
    assert said == ["enroll_front", "hold_still", "enroll_right", "enroll_left", "enroll_done"]
    assert seen[0] == [0, 0, 0, 1, 0, 0, 0] and seen[-1] == [1] * 7


def test_enroll_asks_again_when_too_fast():
    said = []
    shots = sweep(0, -0.6, 0.6, step=0.15) + sweep(0.42, -0.42, 0.42)[12:]
    assert len(engine.enroll(film(shots), FakeVision(), said.append).vectors) == 7
    assert "enroll_again" in said


def test_enroll_hints_and_other_face():
    said = []
    engine.enroll(film([Shot(empty=True)] * 30 + sweep(0, -0.42, 0.42)), FakeVision(), said.append)
    assert said[1] == "hint_noface"
    shots = sweep(0, -0.2) + [Shot(yaw=-0.3, who=OTHER)] * 5
    assert engine.enroll(film(shots), FakeVision(), said.append) == "lost"


def test_glasses_hint_then_success():
    shots = [Shot(who=similar(ME, 0.34))] * 60 + STILL + STILL + PAUSE + [Shot(yaw=0.35)] * 3
    r, said = run(shots)
    assert r.ok and said == ["glasses_off", "left"]
    # A stranger gets no such help.
    assert run([Shot(who=OTHER)] * 200)[1] == []


def test_turn_that_was_already_running_locks():
    r, _ = run(STILL + [Shot(yaw=0.35)] * 3)
    assert not r.ok and r.reason == "spoof" and r.lock


def test_screen_noticed_during_the_turn():
    r, _ = run(STILL + PAUSE + [Shot(yaw=0.35, live=0.2)] * 200)
    assert not r.ok and r.lock


@pytest.mark.parametrize("after", [LONG, [Shot(empty=True)] * 200, [Shot(yaw=-0.35)] * 9])
def test_an_unanswered_direction_locks(after):
    r, said = run(STILL + after)
    assert said == ["left"] and not r.ok and r.counts and r.lock


def fast():
    return Profile("u", "arcface", [Template(ME, "default", 0)])


def test_face_alone_is_enough_by_default():
    r, said = run([Shot()] * 5, profile=fast())
    assert r.ok and not said  # five frames, no head turn


@pytest.mark.parametrize("shots, reason", [
    ([Shot(live=0.1)] * 200, "spoof"),
    ([Shot(live=0.1), Shot(), Shot(), Shot(), Shot()] * 40, "timeout"),  # flickers like a screen
    ([Shot(who=OTHER)] * 200, "mismatch"),
    ([Shot()] * 4 + [Shot(empty=True)] * 200, None),
])
def test_face_alone_is_checked_more_closely(shots, reason):
    r, _ = run(shots, profile=fast())
    assert not r.ok and (reason is None or r.reason == reason)


def test_hanging_up_does_not_hide_a_picture():
    from sima.engine import Cancelled, authenticate

    def frames(live):
        yield from film([Shot(live=live, who=ME)] * 12)
        raise Cancelled
    for live, expected in ((0.1, True), (0.65, True)):
        with pytest.raises(Cancelled) as e:
            authenticate(frames(live), FakeVision(), fast(), Config(), lambda _key: None)
        assert e.value.spoofed is expected
