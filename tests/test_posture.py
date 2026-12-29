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
    monkeypatch.setattr(d, "_watch", lambda *_: "nobody")  # nobody comes during the countdown
    seen = "nobody"
    d.away_step(0, {"can"})
    d.away_step(9999, {"can"})
    assert not looks  # off unless switched on
    posture.away_path(cfg, "can").write_text("20")
    d.away_step(0, {"can"})
    assert len(looks) == 1  # learns the normal view
    looks.clear()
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
    seen = "moved"
    d.away_step(4000, {"can"})
    assert shown == ["away", "away_moved"]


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
    assert UI_COMMAND.fullmatch("extra on") and not UI_COMMAND.fullmatch("extra on 5")
    for good in ("scan default", "scan glasses", "posture on 5", "away off", "away on 20"):
        assert UI_COMMAND.fullmatch(good)
    for bad in ("scan x", "wipe", "away on 20 x", "away now", "posture on -1", "away on 20\nWIPE"):
        assert not UI_COMMAND.fullmatch(bad)


def room(seed, dark=1.0, noise=0):
    """A made-up room with enough corners to recognize it by."""
    rng = np.random.default_rng(seed)
    image = np.full((480, 640, 3), 150, np.uint8)
    for _ in range(160):
        x, y = int(rng.integers(0, 620)), int(rng.integers(0, 460))
        w, h = (int(v) for v in rng.integers(8, 70, 2))
        image[y:y + h, x:x + w] = rng.integers(30, 255, 3)
    grain = np.random.default_rng(noise).normal(0, 4, image.shape)
    return np.clip(image * dark + grain, 0, 255).astype(np.uint8)


def test_view():
    from sima.view import View
    view = View()
    assert not view.moved(room(1))  # nothing to compare with yet
    view.remember(np.full((480, 640, 3), 120, np.uint8))
    assert not view.known()  # a plain wall says nothing
    view.remember(room(1))
    assert not view.moved(room(1, 0.5, noise=2)) and view.moved(room(2))
    assert view.moved(np.full((480, 640, 3), 120, np.uint8))


def test_countdown_is_stopped():
    from sima.view import View

    class V:
        def detect(self, image):
            return [1] if image[0, 0, 0] == 7 else []
    view = View()
    view.remember(room(1))
    person = room(1)
    person[0, 0] = 7
    empty, other = room(1, noise=3), room(2)
    empty[0, 0] = other[0, 0] = 9

    def guard(*parts, stop=lambda: False, view=view):
        images = [image for image, n in parts for _ in range(n)]
        return posture.guard(((1 + i / 10, x) for i, x in enumerate(images)), V(), view, 10, stop)
    assert guard((empty, 200)) == "nobody"
    assert guard((empty, 50), (person, 1), (empty, 100)) == "nobody"  # a single false alarm
    assert guard((empty, 90), (person, 5)) == "here"
    assert guard((empty, 105), (person, 5)) == "nobody"  # too late
    assert guard((empty, 50), (other, 20)) == "moved"
    assert guard((empty, 50), (other, 20), view=View()) == "moved"  # noticed without knowing it
    assert guard((empty, 50), (empty // 20, 20)) == "unclear"
    assert guard((other, 50), stop=lambda: True) == "nobody"


def test_countdown_messages(tmp_path, monkeypatch):
    cfg = Config(state_dir=str(tmp_path), run_dir=str(tmp_path), language="en")
    d = Daemon(cfg, None, b"k" * 32)
    shown = []
    monkeypatch.setattr(d.status, "show", lambda user, key, text, **x: shown.append((key, x)))
    for seen, key in (("here", "away_here"), ("moved", "away_moved"), ("nobody", None)):
        shown.clear()
        monkeypatch.setattr(d, "_watch", lambda *_, seen=seen: seen)
        assert d._lock_unless_somebody_comes("can", test=True) == key
        assert shown[0][0] == "away" and shown[0][1]["test"]
        assert shown[1:] == ([(key, {"stop": True})] if key else [])


def test_input_comes_before_the_camera(tmp_path, monkeypatch):
    cfg = Config(state_dir=str(tmp_path), run_dir=str(tmp_path), language="en")
    d = Daemon(cfg, None, b"k" * 32)
    looks, shown, idle = [], [], 0
    monkeypatch.setattr(d.status, "show", lambda user, key, text, **_: shown.append(key))
    monkeypatch.setattr(d.status, "idle", lambda _user: idle)
    monkeypatch.setattr(d, "_somebody", lambda _user: looks.append(1) or "nobody")
    monkeypatch.setattr(d, "_watch", lambda *_: "nobody")
    posture.away_path(cfg, "can").write_text("20")
    d.away_step(0, {"can"})
    looks.clear()
    idle = 5
    d.away_step(1201, {"can"})     # typing: the camera stays off
    idle = 550
    d.away_step(1801, {"can"})
    assert not looks and not shown
    idle = 601                     # ten quiet minutes, not another twenty
    d.away_step(1852, {"can"})
    assert len(looks) == 1 and not shown
    idle = 3                       # back before the second look
    d.away_step(1873, {"can"})
    assert len(looks) == 1 and not shown
    idle = 700
    d.away_step(2571, {"can"})
    d.away_step(2592, {"can"})
    assert len(looks) == 3 and shown == ["away"]


def test_input_wait():
    assert posture.input_wait(None, 20) == 0  # not known: ask the camera
    assert posture.input_wait(0, 20) == 600 and posture.input_wait(601, 20) == 0
    assert posture.input_wait(0, 5) == 300  # never longer than the chosen interval


def test_idle_file(tmp_path):
    import os
    import time

    from sima.status import Status
    s = Status(tmp_path)
    assert s.idle("root") is None
    if os.getuid() != 0:
        return
    s.watch_input("root")
    s.watch_input("root")
    path = tmp_path / "ui/0.input"
    assert path.stat().st_mode & 0o777 == 0o600 and s.idle("root") < 5
    os.utime(path, (time.time() - 900,) * 2)
    assert 895 < s.idle("root") < 905
    os.utime(path, (time.time() + 900,) * 2)
    assert s.idle("root") is None


def test_posture_check_locks_an_empty_chair(tmp_path, monkeypatch):
    cfg = Config(state_dir=str(tmp_path), run_dir=str(tmp_path), language="en")
    d = Daemon(cfg, None, b"k" * 32)
    counted, looks = [], []
    seen, idle, pose = "nobody", 400, None
    monkeypatch.setattr(d, "_look", lambda _user: looks.append(1) or pose)
    monkeypatch.setattr(d, "_somebody", lambda _user: seen)
    monkeypatch.setattr(d.status, "idle", lambda _user: idle)
    monkeypatch.setattr(d, "_lock_unless_somebody_comes", lambda user: counted.append(user))
    posture.save(cfg, "can", Settings(UP, 5))
    d.posture_step(0, {"can"})
    d.posture_step(301, {"can"})
    assert not counted  # automatic locking is off
    posture.away_path(cfg, "can").write_text("20")
    d.posture_step(602, {"can"})
    assert counted == ["can"]
    idle = 30                      # typing where the camera cannot see
    d.posture_step(903, {"can"})
    idle, seen = 400, "moved"
    d.posture_step(1204, {"can"})
    seen = "here"                  # a face, but turned away
    d.posture_step(1505, {"can"})
    seen, pose = "nobody", UP
    d.posture_step(1806, {"can"})
    assert len(counted) == 1
    looks.clear()
    d.posture_step(2107, set(), {"can"})  # GNOME calls the session idle: no reminders
    assert not looks and len(counted) == 2
    d.posture_step(9999, set())
    assert len(counted) == 2
