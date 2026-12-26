import numpy as np
import pytest

from sima import posture
from sima.config import Config
from sima.daemon import Daemon
from sima.posture import Pose, Settings

UP = Pose(0.4, 0.3, 1.0)


@pytest.mark.parametrize("pose,want", [
    (UP, None),
    (Pose(0.45, 0.28, 3.0), None),           # ordinary fidgeting
    (Pose(0.53, 0.28, 1.0), "posture_low"),
    (Pose(0.42, 0.42, 1.0), "posture_close"),
    (Pose(0.40, 0.30, -18.0), "posture_tilt"),
    (Pose(0.30, 0.30, 1.0), None),           # taller than before is fine
])
def test_judge(pose, want):
    assert posture.judge(pose, UP, Config()) == want


def test_sessions():
    base = "Name=can\nRemote=no\nClass=user\nActive=yes\nIdleHint=no\nLockedHint="
    greeter = "Name=gdm\nClass=greeter\nActive=no\n"
    assert posture.parse_sessions(base + "no\n\n" + greeter) == {"can": False}
    assert posture.parse_sessions(base + "yes\n") == {}


def test_reminder_needs_two_bad_looks(tmp_path, monkeypatch):
    cfg = Config(state_dir=str(tmp_path), run_dir=str(tmp_path), language="en")
    d = Daemon(cfg, None, b"k" * 32)
    shown, looks = [], []
    monkeypatch.setattr(d.status, "show", lambda user, key, text: shown.append(key))
    monkeypatch.setattr(d, "_look", lambda user: looks.append(1) or pose)
    pose = Pose(0.55, 0.3, 1.0)
    d.posture_step(0, {"can"})
    assert not looks  # off unless switched on
    posture.save(cfg, "can", Settings(UP, 5))
    d.posture_step(0, {"can"})
    d.posture_step(299, {"can"})
    assert not looks
    d.posture_step(301, {"can"})
    assert len(looks) == 1 and not shown
    d.posture_step(322, {"can"})
    assert shown == ["posture_low"]
    d.posture_step(400, {"can"})
    assert len(looks) == 2  # quiet until the next interval
    pose = UP
    d.posture_step(700, {"can"})
    pose = Pose(0.55, 0.3, 1.0)
    d.posture_step(1001, {"can"})
    assert len(shown) == 1  # the good look in between started over
    d.posture_step(2000, set())
    assert len(looks) == 4  # nobody there, no camera


def test_look_ignores_other_people():
    class V:
        def detect(self, image):
            from sima.vision import _TEMPLATE, Face
            return [Face((0, 0, 100, 120), np.array(_TEMPLATE), 0.95)]
    frames = [(i / 10, np.zeros((480, 640, 3), np.uint8)) for i in range(1, 30)]
    assert posture.look(frames, V()) is not None
    assert posture.look(frames, V(), lambda *_: False) is None
    assert posture.look(frames, V(), stop=lambda: True) is None


def test_away_needs_two_empty_looks(tmp_path, monkeypatch):
    cfg = Config(state_dir=str(tmp_path), run_dir=str(tmp_path), language="en")
    d = Daemon(cfg, None, b"k" * 32)
    shown, looks = [], []
    monkeypatch.setattr(d.status, "show", lambda user, key, text, **_: shown.append(key))
    monkeypatch.setattr(d, "_somebody", lambda _user: looks.append(1) or seen)
    seen = "nobody"
    d.away_step(0, {"can"})
    d.away_step(9999, {"can"})
    assert not looks  # off unless switched on
    posture.away_path(cfg, "can").write_text("20")
    d.away_step(0, {"can"})
    d.away_step(1199, {"can"})
    assert not looks
    d.away_step(1201, {"can"})
    assert len(looks) == 1 and not shown
    d.away_step(1222, {"can"})
    assert shown == ["away"]
    d.away_step(1300, set())       # locked now
    d.away_step(1400, {"can"})     # back again: a full interval first
    d.away_step(2500, {"can"})
    assert len(looks) == 2
    seen = "unclear"               # dark room or a video call
    d.away_step(2700, {"can"})
    d.away_step(2721, {"can"})
    assert shown == ["away"]


def test_presence():
    class V:
        faces = []

        def detect(self, image):
            return self.faces

    def film(level):
        return [(i / 10, np.full((48, 64, 3), level, np.uint8)) for i in range(1, 40)]
    v = V()
    assert posture.presence(film(120), v) == "nobody"
    assert posture.presence(film(5), v) == "unclear"
    assert posture.presence(film(120), v, lambda: True) == "unclear"
    v.faces = [1]
    assert posture.presence(film(120), v) == "here"


def test_every_message_in_every_language():
    from sima.messages import _TEXT, LANGUAGES
    for key, texts in _TEXT.items():
        assert len(texts) == len(LANGUAGES) and all(texts), key


def test_window_commands_are_limited():
    from sima.cli import UI_COMMAND
    for good in ("scan default", "scan glasses", "posture on 5", "away off", "away on 20"):
        assert UI_COMMAND.fullmatch(good)
    for bad in ("scan x", "wipe", "away on 20 x", "away now", "posture on -1", "away on 20\nWIPE"):
        assert not UI_COMMAND.fullmatch(bad)
