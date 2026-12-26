"""The platform-independent half of the Windows app."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "windows"))
from sima.messages import LANGUAGES
from sima.posture import Pose
from sima_windows.checks import Reminder, Settings


def test_reminder():
    r, looks = Reminder(), []

    def bad():
        looks.append(1)
        return True
    fired = [now for now in range(0, 1400, 5) if r.step(now, 5, bad)]
    assert fired == [320, 640, 960, 1280] and len(looks) == 8
    r.reset()
    assert not r.step(5000, 5, bad) and len(looks) == 8


def test_reminder_waits_for_input():
    r, looks, idle = Reminder(), [], 0

    def bad():
        looks.append(1)
        return True

    def step(now):
        return r.step(now, 20, bad, lambda: max(0, 600 - idle))
    assert not step(0) and not step(1200) and not looks  # typing right now
    idle = 599
    assert not step(1800) and not looks
    idle = 601
    assert not step(1802) and len(looks) == 1
    idle = 621
    assert step(1822) and len(looks) == 2


def test_settings(tmp_path):
    path = tmp_path / "a" / "settings.json"
    s = Settings.load(path)
    assert (s.away_on, s.away_minutes, s.posture_on, s.posture_minutes) == (True, 10, True, 5)
    s.away_on, s.upright = False, Pose(0.4, 0.3, 1.0)
    s.save(path)
    assert Settings.load(path) == s
    path.write_text("broken")
    assert Settings.load(path) == Settings()


def test_texts():
    from sima_windows.texts import TEXT
    assert set(TEXT) == set(LANGUAGES)
    assert all(t.keys() == TEXT["en"].keys() for t in TEXT.values())


def test_drawing(tmp_path):
    pytest.importorskip("PIL")
    from sima_windows.drawing import mark, pill
    for state in ("smile", "posture", "away", "ok"):
        assert mark(64, state).getbbox()
    assert pill("Dik otur", "posture", 1.0).width > 100
